"""Build a 60 Hz listening route for the prepared Wharram Percy site.

Replay with --soundtrack. The route contains no audio or surface tags.
On each frame the renderer measures the listener and the ground itself.
"""
import argparse
import json
from math import cos, floor, pi
from pathlib import Path

from light_motion import step


def height_map(scene):
    # Match the triangle diagonal and footprint in src/footing.rs.
    site = json.loads(scene.read_bytes())['site']
    x0, y0 = site['lower']
    pitch = site['pitch']
    width, height = site['shape']
    z = site['height_mm']

    def sample(x, y):
        x, y = (x-x0)/pitch, (y-y0)/pitch
        col, row = floor(x), floor(y)
        if not (0 <= col < width-1 and 0 <= row < height-1):
            raise ValueError('Walk is outside the supplied site')
        i = row*width + col
        u, v = x-col, y-row
        return (z[i]*(1-max(u, v)) + z[i+1]*max(u-v, 0)
                + z[i+width]*max(v-u, 0) + z[i+width+1]*min(u, v)) * .001

    def eye(x, y):
        taps = (sample(x+.08*i, y+.08*j) for i in (-1, 0, 1) for j in (-1, 0, 1))
        return x, y, 1.6 + sum(taps)/9

    return eye


def progress(frame, start, duration):
    return max(0., min(1., (frame-start)/duration))


def smooth(*args):
    return .5 - .5*cos(pi*progress(*args))


def walk(eye):
    # The opening pair traverses the same ground at a walk and a run.
    # Changes of stance and holds exercise silent turns and stops.
    route = []

    def pose(k, x, y, yaw, pitch, weather):
        entry = step(len(route), eye(x, y), yaw, pitch, False)
        entry.update(cut=k == 0, weather=weather)
        route.append(entry)

    for k in range(300):
        t = progress(k, 11, 263)
        pose(k, -2.6+8.2*t, -42, -8+11*t, -26+8*t, 'fair')
    for k in range(360):
        t = progress(k, 110, 155)
        pose(k, -3.4+10.2*t, -42, -9+14*t, -24+10*t,
             'drizzle' if k < 86 else 'downpour')

    # Cross a wooden sill, face the hearth, then the open doorway.
    for k in range(600):
        y = 8.2+7.1*progress(k, 24, 231)-4.95*progress(k, 404, 160)
        turn = 91*smooth(k, 206, 65)+89*smooth(k, 319, 78)
        pose(k, -7.35, y, 90+turn, -10-4*smooth(k, 206, 65), 'rain')

    # Walk down the nave and listen to the last impact decay.
    for k in range(360):
        t = progress(k, 20, 242)
        pose(k, -55.8+7.2*t, -221.95-1.8*t, -14, -6+6*t, 'rain')

    # Turn through 180 degrees on the bank without moving the feet.
    # Then enter shallow water, wade deeper and run back out.
    for k in range(720):
        x = -66.75+3.25*progress(k, 13, 106)+3.7*progress(k, 309, 138)
        x -= 7.2*progress(k, 553, 111)
        yaw = 84-168*smooth(k, 90, 129)+84*smooth(k, 232, 70)
        yaw += 180*smooth(k, 457, 87)
        pitch = -14+7*smooth(k, 95, 40)-24*smooth(k, 244, 85)+11*smooth(k, 467, 99)
        pose(k, x, -300.5, yaw, pitch, 'rain' if k < 532 else 'downpour')

    for k in range(300):
        t = progress(k, 24, 205)
        pose(k, -4.1+6.3*t, -42, -11, -23+16*t, 'clearing')

    return route


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--scene', type=Path, default=Path('out/holding/village.json'))
    args = parser.parse_args()
    frames = walk(height_map(args.scene))
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(frames, stream, allow_nan=False, separators=(',', ':'))
    print(f'{len(frames)} frames, {len(frames)/60:g} seconds')
