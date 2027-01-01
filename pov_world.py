"""Prepare a private Gazebo resource overlay. Never edit the PX4 checkout."""
from pathlib import Path
import math
import sys
import xml.etree.ElementTree as ET

ROOT = Path.home() / 'PX4-Autopilot/Tools/simulation/gz'


def write_boxes(path, boxes):
    """Batch equal-colour field visuals into a single flat-shaded OBJ."""
    faces = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    with path.open('w', encoding='ascii') as mesh:
        for i, (x, y, z, w, h, depth, angle) in enumerate(boxes):
            c, s = math.cos(angle), math.sin(angle)
            for dz in (-depth/2, depth/2):
                for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)):
                    mesh.write(f'v {x+c*dx-s*dy:.9f} {y+s*dx+c*dy:.9f} {z+dz:.9f}\n')
            for j, (normal, face) in enumerate(zip(
                    ((0, 0, -1), (0, 0, 1), (s, -c, 0), (c, s, 0),
                     (-s, c, 0), (-c, -s, 0)), faces)):
                mesh.write('vn %f %f %f\n' % normal)
                indices = [f'{8*i+k+1}//{6*i+j+1}' for k in face]
                a, b, d, e = indices
                mesh.write(f'f {a} {b} {d}\nf {a} {d} {e}\n')


def prepare(folder, preview=False):
    source = ROOT / 'models/x500_base'
    model = folder / 'x500_base'
    model.mkdir(exist_ok=True)
    for asset in source.iterdir():
        if asset.name != 'model.sdf' and not (model / asset.name).exists():
            (model / asset.name).symlink_to(asset)
    vehicle = ET.parse(source / 'model.sdf')
    body = vehicle.find(".//link[@name='base_link']")
    # Reserve visibility bit 15 for the vehicle's own detailed meshes.
    # External viewers still see them. The two onboard cameras skip them.
    for visual in vehicle.findall('.//link/visual'):
        flags = visual.find('visibility_flags')
        if flags is None:
            flags = ET.SubElement(visual, 'visibility_flags')
        flags.text = '32768'
    for view, pose in [('front', '.19 0 .04 0 0 0'), ('down', '0 0 -.137 0 1.570796327 0')]:
        body.append(ET.fromstring(f"""<sensor name="x500_{view}" type="camera">
            <pose>{pose}</pose><topic>/x500_live/{view}</topic>
            <always_on>false</always_on><update_rate>30</update_rate>
            <camera><horizontal_fov>{1.55 if view == "front" else 1.32}</horizontal_fov>
              <visibility_mask>32767</visibility_mask>
              <image><width>480</width><height>270</height><format>R8G8B8</format></image>
              <clip><near>0.025</near><far>350</far></clip>
            </camera></sensor>"""))
    vehicle.write(model / 'model.sdf')
    scene = ET.parse(ROOT / 'worlds/default.sdf')
    world = scene.find('world')
    world.find('scene/shadows').text = 'false'
    world.find('scene/background').text = '0.36 0.65 0.87 1'
    plane = world.find("model[@name='ground_plane']/link")
    for key in ('ambient', 'diffuse'):
        plane.find('visual/material/' + key).text = '.22 .36 .22 1'
    # Visual references only. Physics and collision geometry are unchanged.
    batches = {}
    def mark(x, y, z, w, h, colour, angle=0, depth=.001):
        batches.setdefault(colour, []).append((x, y, z, w, h, depth, angle))
    white, gold = 'edece2', 'ff9b16'
    mark(15, 0, .001, 55, 8, '313a40')
    for side in (-1,1):
        mark(15, side*3.7, .003, 55, .09, white)
        for i in range(-4, 15, 2):
            mark(i*3, side*3.25, .004, .14, .64, white)
        for i in range(3):
            x, y = 9+i*9, side*(10+i*1.2)
            mark(x, y, 1.5, 5, 4, '768996', depth=3)
            mark(x, y, 3, 5.3, 4.3, '344451', depth=.22)
            mark(x-2.51, y, 1.15, .04, 3, '203240', depth=2.3)
            mark(x-2.53, y, 2.6, .04, 4, gold, depth=.22)
        for i in range(0, 15, 3):
            x, y = 3+i*3, side*4.5
            mark(x, y, .36, .13, .13, 'c64414', depth=.72)
            mark(x, y, .5, .14, .14, white, depth=.14)
    for i in range(4, 41, 3):
        mark(i, 0, .004, 1.6, .12, white)
    for i in range(4):
        a = math.pi/2*i
        mark(1.32*math.cos(a),1.32*math.sin(a),.005,.045,2.68,white,a)
    for i in range(48):
        a = math.pi/24*i
        mark(.91*math.cos(a), .91*math.sin(a), .006, .085, .124, gold, a)
    for side in (-1,1):
        mark(0, side*.265, .007, .96, .14, white)
    mark(0, 0, .007, .14, .46, white)
    for colour, boxes in batches.items():
        mesh = folder / f'field_{colour}.obj'
        write_boxes(mesh, boxes)
        rgb = ' '.join(str(int(colour[i:i+2],16)/255) for i in (0,2,4))
        plane.append(ET.fromstring(f"""<visual name="field_{colour}">
          <cast_shadows>false</cast_shadows>
          <geometry><mesh><uri>{mesh.resolve().as_uri()}</uri></mesh></geometry>
          <material><ambient>{rgb} 1</ambient><diffuse>{rgb} 1</diffuse></material>
          </visual>"""))
    if preview:
        world.append(ET.fromstring("""<include><uri>model://x500</uri>
          <name>preview</name><static>true</static><pose>0 0 3.45 0 0 0</pose></include>"""))
    scene.write(folder/'field.sdf')


if __name__ == '__main__':
    prepare(Path(sys.argv[1]), '--preview' in sys.argv)
