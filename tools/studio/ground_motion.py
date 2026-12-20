"""Write a repeatable handheld terrain route for the native replay renderer.

Each view starts at rest. The camera then crosses the verge, turns and settles
back at the starting pose while the wind continues. Use --hold for temporal
noise at exactly the same views, with both camera and wind fixed.
"""
import argparse
import json
from math import cos, pi, sin
from pathlib import Path

import numpy as np


# eye, aim, horizontal field of view, lateral and forward travel in metres
VIEWS = {
    "cart": ((-5.39, -10.092, 1.427), (-7.73206, -13.18031, .43853), 71, .94, .79),
    "gate": ((2.59085, 10.28782, .62872), (-5.4201, 4.31565, 1.0261), 78, 1.14, .88),
    "descent": ((-2.31, -42.1, -2.068813), (-2.04317, -45.9159, -3.23830), 80, .93, 1.34),
    "field": ((-89.22, 127.33, 7.39981), (-328.481, 553.522, 5.79645), 78, .89, 1.11),
}
FRAMES, START, STOP = 240, 48, 204


def route(views, hold):
    for name in views:
        eye, aim, fov, side, advance = VIEWS[name]
        d = np.subtract(aim, eye)
        forward = d / np.linalg.norm(d)
        right = np.cross(forward, (0., 0., 1.))
        right /= np.linalg.norm(right)
        along = np.cross((0., 0., 1.), right)
        for k in range(FRAMES):
            offset, swing = np.zeros(3), np.zeros(3)
            if not hold and START < k < STOP:
                phase = 2.*pi*(k-START)/(STOP-START)
                envelope = .5*(1.-cos(phase))
                step = 5.*phase
                offset = envelope*(advance*along + side*sin(phase)*right)
                offset[2] = .031*envelope*sin(step)
                swing = right*envelope*(.244*sin(phase)+.008*sin(2.*step))
                swing[2] = envelope*(-.157+.012*cos(step))
            yield dict(eye=(eye+offset).tolist(), aim=(eye+offset+4.*(forward+swing)).tolist(),
                       fov=fov, time=dict(wind=15. if hold else 15.+k/60.), cut=k == 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--hold", action="store_true")
    parser.add_argument("--views", nargs="+", choices=VIEWS, default=list(VIEWS))
    args = parser.parse_args()
    steps = list(route(args.views, args.hold))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(steps, stream, allow_nan=False)
    print(f"Wrote {len(steps)} frames at 60 Hz for {', '.join(args.views)}")


if __name__ == "__main__":
    main()
