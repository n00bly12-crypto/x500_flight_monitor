"""Prepare a private Gazebo resource overlay. Never edit the PX4 checkout."""
from pathlib import Path
import math
import sys
import xml.etree.ElementTree as ET

ROOT = Path.home() / 'PX4-Autopilot/Tools/simulation/gz'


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
            <always_on>false</always_on><update_rate>20</update_rate>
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
    def mark(x, y, z, w, h, colour, angle=0, depth=.001):
        rgb = ' '.join(str(int(colour[i:i+2],16)/255) for i in (0,2,4))
        plane.append(ET.fromstring(f"""<visual name="field_{len(plane)}">
          <pose>{x} {y} {z} 0 0 {angle}</pose><cast_shadows>false</cast_shadows>
          <geometry><box><size>{w} {h} {depth}</size></box></geometry>
          <material><ambient>{rgb} 1</ambient><diffuse>{rgb} 1</diffuse></material>
          </visual>"""))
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
    if preview:
        world.append(ET.fromstring("""<include><uri>model://x500</uri>
          <name>preview</name><static>true</static><pose>0 0 3.45 0 0 0</pose></include>"""))
    scene.write(folder/'field.sdf')


if __name__ == '__main__':
    prepare(Path(sys.argv[1]), '--preview' in sys.argv)
