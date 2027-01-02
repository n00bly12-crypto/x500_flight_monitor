"""Read-only simulation observer. Never sends vehicle or navigation commands."""
from collections import deque
import math
import threading
import time

import cv2 as cv
import numpy as np
from field_tags import dictionary, FLOOR_IDS, UPRIGHT_HEIGHTS, HFOV, OFFSETS, TAG_Z


def stamp(msg):
    t = msg.header.stamp
    return t.sec + t.nsec * 1e-9


def center(corners):
    # Intersect the diagonals to avoid front-camera foreshortening bias.
    a, b, c, d = corners.astype(float)
    return a + (c-a) * np.linalg.solve(np.column_stack((c-a, b-d)), b-a)[0]


def project(view, tag, points, pixel, shape, pose):
    """Return camera XYZ and slant range in metres, plus field EN when located."""
    if tag not in (*FLOOR_IDS, *UPRIGHT_HEIGHTS):
        return {}
    h, w = shape[:2]
    f = w * .5 / math.tan(HFOV[view] / 2)
    u, v = (pixel - [(w-1)/2, (h-1)/2]) / f
    if pose is not None:
        _, origin, rotation = pose
        ray = rotation @ ([1, -u, -v] if view == 'front' else [-v, -u, -1])
        base = origin + rotation @ OFFSETS[view]
    if tag in FLOOR_IDS and pose is not None and ray[2] < -.07:
        depth = (TAG_Z - base[2]) / ray[2]
        source = 'floor'
    else:
        # Upright target or no synchronized pose. Use the physical black square.
        a = .35 if tag in UPRIGHT_HEIGHTS else .25
        K = np.array([[f,0,(w-1)/2],[0,f,(h-1)/2],[0,0,1.]])
        square = np.float64([[-a,a,0],[a,a,0],[a,-a,0],[-a,-a,0]])
        ok, _, trans = cv.solvePnP(square, points.astype(float), K, None,
                                   flags=cv.SOLVEPNP_IPPE_SQUARE)
        if not ok:
            return {}
        depth = float(trans[2,0])
        source = 'square'
    if not 0 < depth < 30:
        return {}
    xyz = depth * np.array([u,v,1.])
    result = dict(distance_m=round(float(np.linalg.norm(xyz)),3),
                  xyz_m=xyz.round(3).tolist(), source=source)
    if pose is not None:
        result['en'] = (base + depth * ray)[:2].round(3).tolist()
    return result


def grid(image, canvas):
    """Image-only cues. Fit two perpendicular families on the cyan practice mat."""
    mask = cv.inRange(cv.cvtColor(image, cv.COLOR_BGR2HSV), (81,120,70), (100,255,255))
    h,w = mask.shape
    if cv.countNonZero(mask) > .45*w*h:
        return None
    lines = cv.HoughLinesP(mask, 1, np.pi/180, 32, minLineLength=40, maxLineGap=15)
    if lines is None:
        return None
    groups = [[], []]
    for x,y,X,Y in lines.reshape(-1,4):
        dx,dy = float(X-x), float(Y-y)
        horizontal = abs(dx) > abs(dy)
        if horizontal:
            x,y,dx,dy = y,x,dy,dx
        mid = w/2 if horizontal else h/2
        slope = dx/dy
        offset = float(x + (mid-y)*slope - (h/2 if horizontal else w/2))
        groups[int(horizontal)].append((offset, slope, abs(dy)))
    fits = []
    for group in groups:
        if not group:
            fits.append(None)
            continue
        anchor = min(group, key=lambda r:abs(r[0]))
        near = [r for r in group if abs(r[0]-anchor[0])<36 and abs(r[1]-anchor[1])<.16]
        fit = np.average(np.array(near)[:,:2], axis=0, weights=[r[2] for r in near])
        fits.append(fit)
    along, across = fits
    result = dict(offset_px=None, heading_deg=None, crossing_px=None)
    if along is not None:
        d,m = along
        result.update(offset_px=round(float(d),1), heading_deg=round(math.degrees(math.atan(-m)),1))
        cv.line(canvas,(round(w/2+d-m*h/2),0),(round(w/2+d+m*h/2),h-1),(0,187,255),2)
    if across is not None:
        b,k = across
        cv.line(canvas,(0,round(h/2+b-k*w/2)),(w-1,round(h/2+b+k*w/2)),(0,187,255),2)
        if along is not None and abs(1-k*m)>.2 and abs(math.atan(m)+math.atan(k))<.25:
            dx = (d+m*b)/(1-m*k)
            pt = [round(w/2+dx),round(h/2+b+k*dx)]
            if 0<=pt[0]<w and 0<=pt[1]<h:
                result['crossing_px'] = pt
                cv.circle(canvas,pt,9,(0,140,255),2)
    return result


def annotate(frame, tag, corners, pixel, distance=None):
    x,y = (int(v+.5) for v in pixel)
    pts = np.rint(corners).astype(np.int32)
    cv.polylines(frame,[pts],True,(0,0,0),4,cv.LINE_AA)
    cv.polylines(frame,[pts],True,(88,245,114),2,cv.LINE_AA)
    cv.drawMarker(frame,(x,y),(0,48,249),cv.MARKER_CROSS,13,2)
    label = f'ID {tag}  ({x}, {y})'
    if distance is not None:
        label = f'ID {tag}  {distance:.2f} m  ({x}, {y})'
    font = cv.FONT_HERSHEY_SIMPLEX
    width = cv.getTextSize(label,font,.44,1)[0][0]+10
    left = max(0,min(frame.shape[1]-width,x-width//2))
    top = int(pts[:,1].min())-23
    if top<0:
        top = min(frame.shape[0]-21,int(pts[:,1].max())+3)
    cv.rectangle(frame,(left,top),(left+width,top+19),(24,37,28),-1)
    cv.putText(frame,label,(left+5,top+14),font,.44,(153,255,169),1,cv.LINE_AA)


class Survey:
    def __init__(self):
        self.lock = threading.RLock()
        self.detectors = {v:cv.aruco.ArucoDetector(dictionary()) for v in HFOV}
        self.poses = deque(maxlen=80)
        self.origin = [0.,0.]
        self.run = 0
        self.reset()

    def reset(self):
        with self.lock:
            self.current, self.found, self.tracks = {}, {}, {}
            self.events = deque(maxlen=250)
            self.error = ''

    def on_pose(self, msg):
        for p in msg.pose:
            if p.name not in ('x500_0','x500','preview'):
                continue
            q = p.orientation
            x,y,z,w = q.x,q.y,q.z,q.w
            R = np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                          [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                          [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
            pos = np.array([p.position.x,p.position.y,p.position.z])
            t = stamp(msg)
            with self.lock:
                if self.poses and t < self.poses[-1][0] - .5:
                    self.origin = [0.,0.]
                    self.poses.clear()
                    self.reset()
                self.poses.append((t,pos,R))
            break

    def new_run(self, run):
        with self.lock:
            if run > self.run:
                self.reset()
                self.run = run
                self.origin = self.poses[-1][1][:2].tolist() if self.poses else [0.,0.]

    def process(self, view, image, t, run):
        with self.lock:
            self.new_run(run)
            pose = min(self.poses, key=lambda p:abs(p[0]-t), default=None)
            if pose and abs(pose[0]-t)>.12:
                pose = None
        overlay = image.copy()
        cues = grid(image,overlay) if view=='down' else None
        boxes, ids, _ = self.detectors[view].detectMarkers(cv.cvtColor(image,cv.COLOR_BGR2GRAY))
        marks = []
        if ids is not None:
            for tag, corners in zip(ids.flatten().tolist(),boxes):
                pts = corners.reshape(4,2)
                try:
                    pixel = center(pts)
                except np.linalg.LinAlgError:
                    continue
                mark = dict(id=tag,px=np.round(pixel,1).tolist(),en=None,corners=pts.tolist())
                mark.update(project(view,tag,pts,pixel,image.shape,pose))
                marks.append(mark)
                annotate(overlay,tag,pts,pixel,mark.get('distance_m'))
        with self.lock:
            if run==self.run:
                self.record(view,t,marks,cues,pose is not None)
        return overlay

    def record(self, view, t, marks, cues, located):
        old = self.current.get(view)
        if old and t<=old['time']:
            return
        self.current[view] = dict(time=t,wall=time.monotonic(),markers=marks,grid=cues,pose=located)
        for key, track in list(self.tracks.items()):
            if key[0]==view and t-track['last']>.30:
                if track['count']>=3:
                    self.events.append(dict(view=view,time=round(t,3),event='Lost',id=key[1],en=track['en']))
                del self.tracks[key]
        for mark in marks:
            tag = mark['id']
            key = view,tag
            track = self.tracks.setdefault(key,dict(count=0,last=t,en=None))
            if track['count'] and track['last']==t:
                continue
            if track['count']<3 and (not old or old['time']!=track['last'] or t-track['last']>.15):
                track['count']=0
            track['count']+=1
            track['last']=t
            prev = track['en']
            if mark['en'] is not None:
                track['en']=mark['en']
            if track['count']<3:
                continue
            event = 'Seen' if track['count']==3 else ('Located' if prev is None and mark['en'] else '')
            if tag in FLOOR_IDS:
                found = self.found.setdefault(tag,dict(id=tag,first=round(t,3),en=None))
                if mark['en'] and (found['en'] is None or view=='down'):
                    found['en']=mark['en']
            if event:
                self.events.append(dict(view=view,time=round(t,3),event=event,**mark))

    def snapshot(self):
        with self.lock:
            now = time.monotonic()
            active = {v:{k:x for k,x in d.items() if k!='wall'} for v,d in self.current.items()
                      if now-d['wall']<1.2}
            return dict(cameras=active,found=[dict(f) for f in self.found.values()],
                        remaining=[i for i in FLOOR_IDS if i not in self.found],
                        events=list(self.events),run=self.run,error=self.error,origin=self.origin,
                        dictionary='DICT_4X4_50',coordinates='Gazebo east, north (m) from field origin',
                        clock='simulation seconds')
