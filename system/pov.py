"""Latest-frame transport for Gazebo Harmonic. Never queue stale video."""
import threading
import time


class Cameras:
    def __init__(self, monitor=None):
        self.monitor = monitor
        self.survey = None
        self.frames = {}
        lock = threading.Lock()
        self.demand = threading.Condition(lock)
        self.ready = {view: threading.Condition(lock) for view in ('front', 'down')}
        self.error = None
        self.node = None
        self.until = {}

    def start(self):
        try:
            import cv2
            import numpy as np
            from gz.transport13 import Node
            from gz.msgs10.image_pb2 import Image
            from gz.msgs10.pose_v_pb2 import Pose_V
            from survey import Survey, stamp
            self.survey = Survey()
            cv2.setNumThreads(1)
            self.node = Node()
            self.callbacks = {}
            self.pose_callback = self.survey.on_pose
            self.node.subscribe(Pose_V, '/world/default/pose/info', self.pose_callback)

            def receiver(view):
                def receive(msg):
                    if not msg.width or not msg.height:
                        return
                    fmt = msg.DESCRIPTOR.fields_by_name['pixel_format_type'].enum_type
                    kind = fmt.values_by_number[msg.pixel_format_type].name
                    if kind not in ('RGB_INT8', 'BGR_INT8'):
                        self.error = 'Unsupported image format: ' + kind
                        return
                    stride = msg.step or msg.width * 3
                    raw = msg.data
                    if len(raw) != stride * msg.height or stride < msg.width * 3:
                        return
                    pixels = np.frombuffer(raw, np.uint8).reshape(msg.height, stride)
                    pixels = pixels[:, :msg.width*3].reshape(msg.height, msg.width, 3)
                    if kind == 'RGB_INT8':
                        pixels = cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR)
                    # Keep pristine JPEGs for independent observers; replay stores
                    # annotations with the exact image that was analysed.
                    options = [cv2.IMWRITE_JPEG_QUALITY, 84]
                    ok, jpg = cv2.imencode('.jpg', pixels, options)
                    if not ok:
                        return
                    raw_jpg = jpg.tobytes()
                    try:
                        overlay = self.survey.process(view, pixels, stamp(msg),
                                                      self.monitor.run if self.monitor else 0)
                        ok, jpg = cv2.imencode('.jpg', overlay, options)
                    except Exception as exc:
                        self.survey.error = str(exc)
                        ok, jpg = True, None
                    if ok:
                        with self.ready[view]:
                            t = msg.header.stamp
                            self.frames[view] = (time.monotonic_ns(), raw_jpg, t.sec * 10**9 + t.nsec,
                                                 jpg.tobytes() if jpg is not None else raw_jpg)
                            self.ready[view].notify_all()
                return receive

            for view in ('front', 'down'):
                self.callbacks[view] = receiver(view)

            def manage():
                # Keep transport operations outside the callback lock.
                active = set()
                while True:
                    with self.demand:
                        now = time.monotonic()
                        wanted = {v for v, end in self.until.items() if end > now}
                        if wanted == active:
                            # Renewals extend a lease. Only a new viewer needs
                            # to wake this thread before the earliest expiry.
                            delay = min((self.until[v] - now for v in active), default=None)
                            self.demand.wait(delay)
                            continue
                    for v in active - wanted:
                        if self.node.unsubscribe('/x500_live/' + v):
                            active.remove(v)
                            with self.demand:
                                self.frames.pop(v, None)
                    for v in wanted - active:
                        if self.node.subscribe(Image, '/x500_live/' + v, self.callbacks[v]):
                            active.add(v)
                    if active != wanted:
                        time.sleep(.25)

            threading.Thread(target=manage, daemon=True).start()
        except (ImportError, RuntimeError, OSError, AttributeError) as exc:
            self.error = str(exc)
            print('Camera backend unavailable:', exc)

    def next_frame(self, view, after, overlay=False):
        with self.ready[view]:
            now = time.monotonic()
            if self.until.get(view, 0) <= now:
                self.demand.notify()
            self.until[view] = now + 1.5
            def fresh():
                stamp = self.frames.get(view, (0,))[0]
                return stamp != after and time.monotonic_ns() - stamp < 1_000_000_000
            if self.ready[view].wait_for(fresh, 1.0):
                seq, raw, sim, annotated = self.frames[view]
                return seq, (annotated if overlay else raw), sim
        return None
