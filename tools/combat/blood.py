"""Close pictures of chosen cuts while they bleed, run, drip and dry.

    python tools/combat/blood.py EXECUTABLE NEW_FOLDER --scene linen [--village]

A blade passes through the fitted men at the places below. The pictures come
from the live renderer at the listed seconds, with 28 frames for each. The
player (0) wears linen alone and the opponent (1) wool over linen. Places are
in the relaxed bind pose, where a man faces -Y and stands at the origin.
"""

import argparse
import json
import os
import subprocess
from pathlib import Path

from replay import PEOPLE, command

TIMES = [0.5, 2, 6, 14, 30]


def cut(actor, time, point, along, inward, **more):
    return dict(actor=actor, time=time, point=point, along=along, inward=inward, **more)


def shot(name, actor, point, offset, fov, times=TIMES, **more):
    return dict(name=name, actor=actor, point=point, offset=offset, fov=fov, times=times, **more)


def chest(actor, time=0.1, **more):
    return cut(actor, time, [0.03, -0.12, 1.25], [0.86, 0, 0.5], [0, 1, 0], **more)


def face(actor, time=0.1, **more):
    return cut(actor, time, [-0.05, -0.10, 1.64], [0.85, 0.2, -0.4], [0.35, 0.93, 0], **more)


def thigh(actor, time=0.1, **more):
    return cut(actor, time, [-0.09, -0.09, 0.66], [0.9, 0, 0.44], [0, 1, 0], **more)


def forearm(actor, time=0.1, **more):
    return cut(actor, time, [-0.27, -0.04, 1.02], [0.25, 0.35, 0.9], [0.5, 0.86, 0], **more)


def views(actor, *names, times=TIMES):
    every = {
        "chest": ([0.02, -0.12, 1.16], [0.12, -0.95, 0.12], 34, False),
        "close": ([-0.02, -0.12, 1.17], [-0.02, -0.46, 0.03], 26, False),
        # Over the other man's sword.
        "over": ([0.02, -0.12, 1.16], [0.55, -1.0, 1.05], 21, False),
        "whole": ([0, 0, 0.88], [1.9, -3.2, 0.35], 54, True),
        "face": ([-0.03, -0.09, 1.60], [-0.16, -0.62, 0.02], 32, False),
        "arm": ([-0.27, 0, 0.95], [-0.20, -0.78, 0.06], 36, False),
        "thigh": ([-0.09, -0.08, 0.52], [-0.15, -0.95, 0.15], 42, False),
        "ground": ([-0.02, -0.16, 0], [0.30, -0.62, 0.75], 42, True),
        "above": ([-0.02, -0.14, 0], [0.02, -0.06, 0.5], 46, True),
        # Under the elbow of the player's sword arm.
        "puddle": ([-0.38, -0.12, 0], [-0.22, -0.50, 0.24], 36, True),
        "drops": ([-0.38, -0.12, 0], [0.02, -0.10, 0.62], 40, True),
    }
    out = []
    for name in names:
        point, offset, fov, ground = every[name]
        out.append(shot(name, actor, point, offset, fov, times, ground=ground))
    return out


def film(name, actor, start, end, each):
    [s] = views(actor, name, times=[])
    return dict(s, name=f"{name}-moving", film=[start, end, each])


# Eight cuts of different depth on both men, for the cost of a bad fight.
EIGHT = [
    chest(0, 0.1), chest(1, 0.2), face(1, 0.3), thigh(1, 0.4), thigh(0, 0.5), forearm(0, 0.6),
    face(0, 0.7), forearm(1, 0.8),
]  # fmt: skip

SCENES = {
    "linen": lambda: (30, [chest(0)], views(0, "chest", "close", "whole", "ground")),
    "wool": lambda: (30, [chest(1)], views(1, "chest", "close", "whole", "ground")),
    "face": lambda: (30, [face(1)], views(1, "face", "chest")),
    "arm": lambda: (30, [forearm(0)], views(0, "arm", "puddle", "drops")),
    "thigh": lambda: (30, [thigh(1)], views(1, "thigh", "ground", "above")),
    # Both flats of the sword that cut him, where the blade went through.
    "blade": lambda: (
        30,
        [chest(1)],
        [shot(name, 0, [0, 0, 0.47], [0, y, 0], 40, blade=True)
         for name, y in (("near", -0.42), ("far", 0.42))],
    ),
    # A second blow makes him stagger, and his cloth moves with the stain.
    "moving": lambda: (
        7,
        [chest(1, 0.1), forearm(1, 4, hurt=True, speed=5)],
        [film("over", 1, 3.5, 7, 6)],
    ),
    "fall": lambda: (
        30,
        [chest(1, 0.1), cut(1, 4, [0, 0, 0], [1, 0, 0], [0, 1, 0], speed=0, fall=True)],
        [film("whole", 1, 4, 7, 10), *views(1, "whole", "above", times=[3.5, 8, 16, 30])],
    ),
    "none": lambda: (12, [], [film("whole", 1, 8, 12, 1000)]),
    "one": lambda: (12, EIGHT[1:2], [film("whole", 1, 8, 12, 1000)]),
    "eight": lambda: (12, EIGHT, [film("whole", 1, 8, 12, 1000), *views(1, "whole", times=[12])]),
}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("executable", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--scene", choices=SCENES, default="linen")
    p.add_argument("--script", type=Path, help="own cuts and shots in place of a named scene")
    p.add_argument("--project", type=Path, default=Path("."), help="checkout with the prepared out")
    p.add_argument("--resident", type=Path, default=PEOPLE / "duel-player/resident.json")
    p.add_argument("--opponent", type=Path, default=PEOPLE / "second/resident.json")
    p.add_argument("--village", action="store_true", help="outdoors, not in the showroom")
    p.add_argument("--start", type=float, nargs=4, metavar=("X", "Y", "TO_X", "TO_Y"),
                   help="where the player stands and a point he faces")  # fmt: skip
    p.add_argument("--neural", action="store_true")
    p.add_argument("--validate", action="store_true")
    p.add_argument("--width", type=int, default=2560)
    p.add_argument("--height", type=int, default=1440)
    p.add_argument("extra", nargs="*", help="further engine options after --")
    args = p.parse_args()
    if args.folder.exists():
        p.error(f"choose a new folder. {args.folder} already exists")
    args.folder.mkdir(parents=True)
    script = args.folder / "script.json"
    if args.script:
        plan = json.loads(args.script.read_text(encoding="utf8"))
    else:
        seconds, passes, shots = SCENES[args.scene]()
        plan = dict(seconds=seconds, passes=passes, shots=shots)
    if args.start:
        plan["start"] = [args.start[:2], args.start[2:]]
    script.write_text(json.dumps(plan, indent=1), encoding="utf8")
    env = dict(os.environ, ENGLANDRPG_BLOOD=str(script.resolve()))
    subprocess.run(command(args), cwd=args.project, env=env, check=True)
    print(args.folder.resolve())


if __name__ == "__main__":
    main()
