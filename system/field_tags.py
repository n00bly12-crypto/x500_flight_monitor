"""Visual-only fixtures for the X500 practice world (metres, ENU)."""
import math
import cv2 as cv

FLOOR_IDS = (1, 2, 3, 4)
UPRIGHT_HEIGHTS = {5: 2.0, 6: 4.0}
TAG_Z = .017
# X500 Vision estimated pinhole profile (no webcam calibration).
IMAGE_WIDTH, IMAGE_HEIGHT = 640, 480
HFOV = dict.fromkeys(('front', 'down'), math.radians(65))
OFFSETS = {'front': (.19, 0, .04), 'down': (0, 0, -.137)}


def dictionary():
    return cv.aruco.getPredefinedDictionary(cv.aruco.DICT_4X4_50)


def practice_field(mark):
    # A cyan grid permits colour segmentation
    # without reading waypoint positions or simulator poses.
    mark(0, 0, .010, 20, 16, '35383e')
    for n in (-8, -4, 0, 4, 8):
        mark(n, 0, .012, .10, 16, '00cdd5')
    for n in (-4, 0, 4):
        mark(0, n, .013, 20, .10, '00cdd5')

    def draw(tag, x, y, size, height=None):
        cells = cv.aruco.generateImageMarker(dictionary(), tag, 6)
        step = size / 6
        if height is not None:
            mark(x, y, height, .01, 8*step, 'ffffff', depth=8*step)
        else:
            mark(x, y, TAG_Z-.002, 8*step, 8*step, 'ffffff')
        # Vertical target faces west. Image right is south when looking east.
        for r in range(6):
            for c in range(6):
                if cells[r,c]:
                    continue
                a, b = (c-2.5)*step, (2.5-r)*step
                if height is not None:
                    mark(x-.007, y-a, height+b, .001, step+.0001, '040404', depth=step+.0001)
                else:
                    mark(x+a, y+b, TAG_Z, step+.0001, step+.0001, '040404')
    for tag, x, y in [(1,0,0), (3,0,4), (2,4,4), (4,4,0)]:
        draw(tag, x, y, .50)
    for tag, height in UPRIGHT_HEIGHTS.items():
        draw(tag, 6.0, -2.0, .70, height=height)
