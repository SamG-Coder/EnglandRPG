"""Reproducible 60 Hz village routes for the lighting and depth diagnostics.

The two turns include a hold at either end, with the same start and end
pose. Threshold walks through the open doorway, looks toward the hearth
and turns to walk out. Use --freeze-wind on a hold to isolate sampling noise.
"""
import argparse
import json
from math import cos, pi, radians, sin
from pathlib import Path

# Eye in metres, yaw and pitch in degrees, displacement at the half turn.
VIEWS = {
    "approach": (-3.95, 9.66, 1.0274, 135, -1, .4, -.23, .18),
    "nave": (-53.0885, -222.3965, -11.5, -15, 2, 1.4, .16, 0),
    "barn": (-47.6737, 118.5976, 5.69, 91, 2, .05, 1.2, 0),
    "gate": (2.59085, 10.28782, .62872, 216, 2, -1.05, .3, -.22),
    "cart": (-5.39, -10.092, 1.427, 233, -26, -.29, -.73, -.17),
    "slope": (-2.31, -42.1, -2.069, 274, -33, .31, -1.64, -.33),
    "hearth": (-7, 15.3, 1.55, 182, -12, -.55, .19, 0),
    "byre": (-13.5, 4.25, 1.35, 180, 9, -.8, .22, 0),
    "gable": (-13.01, 35.5, 2.2, 180, 9, -.5, -.31, 0),
    "sward": (-6.9, -11.51, .687, 296, -37, .65, -.18, -.07),
    "verge": (-4, -48, -2.746, 222, -40, -.72, -.55, -.055),
}


def step(k, eye, yaw, pitch, frozen):
    a, p = radians(yaw), radians(pitch)
    direction = (cos(a)*cos(p), sin(a)*cos(p), sin(p))
    aim = [c+4.*d for c, d in zip(eye, direction)]
    return dict(eye=eye, aim=aim, fov=80., cut=k == 0,
                time=dict(wind=15. if frozen else 15.+k/60.))


def turn(view, fast=False, hold=False, frozen=False):
    x, y, z, yaw, pitch, dx, dy, dz = VIEWS[view]
    start, travel, frames = (32, 96, 160) if fast else (48, 144, 228)
    for k in range(frames):
        phase = 2*pi*min(1., max(0., (k-start)/travel))
        t = 0. if hold else .5*(1.-cos(phase))
        eye = (x+dx*t, y+dy*t, z+(dz+.033*sin(phase*5))*t)
        yield step(k, eye, yaw+180*t+.16*sin(phase*11)*t,
                   pitch-8*t+.5*cos(phase*5)*t, frozen)


def threshold(frozen=False):
    def ease(t):
        return .5-.5*cos(pi*min(1., max(0., t)))

    for k in range(360):
        walk = ease((k-24)/112.) - ease((k-224)/112.)
        y = 10.75+4.6*walk
        rise = .26*min(1., max(0., (y-10.75)/2.5))
        bob = .027*sin((y-10.75)*7.2)*sin(pi*walk)
        yaw = 90.+92.*ease((k-102)/56.)+88.*ease((k-182)/48.)
        eye = (-7.35, y, 1.30+rise+bob)
        yield step(k, eye, yaw, -5.-7.*walk, frozen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=("turn", "fast", "hold", "threshold"), default="turn")
    parser.add_argument("--views", nargs="+", choices=VIEWS)
    parser.add_argument("--freeze-wind", action="store_true")
    args = parser.parse_args()
    if args.mode == "threshold":
        if args.views:
            parser.error("threshold follows one continuous path, omit --views")
        steps = list(threshold(args.freeze_wind))
    else:
        views = args.views or list(VIEWS)
        steps = [s for v in views for s in turn(v, args.mode == "fast", args.mode == "hold",
                                                 args.freeze_wind)]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(steps, stream, allow_nan=False)
    print(f"Wrote {len(steps)} frames at 60 Hz to {args.output}")


if __name__ == "__main__":
    main()
