"""Show wounds at chosen frames, from close by, in a hidden window.

    python tools/combat/wounds.py EXECUTABLE NEW_FOLDER --case cuts [--village] [--man 1]
    python tools/combat/wounds.py EXECUTABLE NEW_FOLDER --case my-case.json

Cases made here, for either man:
  cuts   forearm, chest, forehead and thigh
  limbs  the sword hand and the left lower leg come off, the left forearm breaks
  bones  the left forearm breaks inside the skin and the sword arm through it.
         A cut into the left shin breaks that too
  parts  the left forearm, the right foot and the head come off
  moving the first four cuts during the five swings of the standard review.
         Keeps runs of ten frames in a row, to look for flicker
  eight  eight cuts all over him, for measuring cost. none and one go with it

Places are measured on the fitted skin itself, in the bind pose and in metres.
A case is a JSON object with
  frames  how many to play at 60 Hz
  fight   whether the five swings of the standard review run too
  events  [frame, {"open": ...}], [frame, {"sever": ...}] or
          [frame, {"fracture": ...}], see src/combat/flesh/review.rs
  views   [frame, camera]. A camera stays with the bone below its point, or with
          the part that came off there when "loose" is true. It turns with either
          of them unless "fixed" is true
  save    frames to keep as wound-NNN.png
The engine prints one line per wound with its size and how long it took to make.
"""

import argparse
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import replay

CLAVICLE, ARM, FOREARM, HAND, THIGH, SHIN, FOOT, TOE = range(8)
NECK = 3


def limb(side, part):
    """Number of a joint. side is -1 for his right and 1 for his left."""
    return 5 + 8 * (side > 0) + part


class Skin:
    def __init__(self, manifest):
        item = next(i for i in json.loads(manifest.read_text(encoding="utf8"))["items"] if i["slot"] == "body")
        path, n = manifest.with_name(item["asset"] + ".bin"), item["vertices"]
        first = item["sections"][0]["triangles"]
        faces = np.memmap(path, "<u4", "r", offset=64 * n, shape=(first, 3))
        self.points = np.array(np.memmap(path, "<f4", "r", shape=(n, 16))[: faces.max() + 1, :3])

    def limb(self, z, side, arm):
        """Middle of a limb at a height."""
        x = self.points[:, 0] * side
        inside = x > 0.2 if arm else (x > 0) & (x < 0.19)
        p = self.points[inside & (np.abs(self.points[:, 2] - z) < 0.004)]
        return (p.min(0) + p.max(0)) / 2

    def seen(self, start, toward):
        """First point of the skin that a blow from outside meets."""
        toward = unit(toward)
        d = self.points - np.asarray(start, float)
        along = d @ toward
        off = np.linalg.norm(d - along[:, None] * toward, axis=1)
        near = np.flatnonzero(off < 0.006)
        return self.points[near[np.argmin(along[near])]]


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def clean(event):
    return {k: [round(float(x), 5) for x in v] if np.ndim(v) else v for k, v in event.items()}


class Case:
    def __init__(self, man, fight=False):
        self.man, self.frame = man, 0
        self.data = {"frames": 0, "fight": fight, "events": [], "views": [], "save": []}

    def event(self, kind, **details):
        self.data["events"].append([self.frame, {kind: clean({"man": self.man, **details})}])

    def look(self, point, toward, distance, frames, save=None, fov=26, loose=False, fixed=False):
        """Hold a camera. Keeps the last picture, or the ones in `save`."""
        view = {"man": self.man, "point": point, "toward": toward, "distance": distance}
        view |= {"fov": fov, "loose": loose, "fixed": fixed}
        self.data["views"].append([self.frame, clean(view)])
        self.data["save"] += [self.frame + k for k in save or [frames - 1]]
        self.frame += frames
        self.data["frames"] = self.frame


def places(skin):
    """Entry, direction along the edge, direction inwards, length and depth."""
    forearm = skin.limb(0.99, -1, True)
    return {
        "forearm": (forearm, (0, 1, 0.25), (1, 0, -0.1), 0.085, 0.018),
        "chest": ((-0.07, 0, 1.30), (0.8, 0, -0.6), (0, 1, 0), 0.13, 0.022),
        "forehead": ((0.030, 0, 1.660 + skin.points[:, 2].max() - 1.76), (0.6, 0, -0.8), (0, 1, 0), 0.06, 0.010),
        # Below the hem of the shirt, or that would hide it.
        "thigh": ((0.09, 0, 0.56), (1, 0, 0.3), (0, 1, 0), 0.11, 0.028),
        "shoulder": ((0.19, 0, 1.36), (0.7, 0, -0.7), (0, 1, 0), 0.09, 0.020),
        "belly": ((0.05, 0, 1.08), (1, 0, 0.25), (0, 1, 0), 0.12, 0.018),
        "upper-arm": (skin.limb(1.22, 1, True), (0, 1, 0.4), (-1, 0, 0), 0.08, 0.022),
        "shin": (skin.limb(0.33, -1, False), (1, 0, 0.35), (0, 1, 0), 0.07, 0.012),
    }  # fmt: skip


def strike(case, skin, name):
    point, along, inward, length, depth = places(skin)[name]
    inward = unit(inward)
    entry = skin.seen(np.asarray(point, float) - inward * 0.4, inward)
    case.event("open", entry=entry, along=along, inward=inward, length=length, depth=depth)
    return entry, inward


def cuts(skin, man):
    case = Case(man)
    for name in ("forearm", "chest", "forehead", "thigh"):
        entry, inward = strike(case, skin, name)
        toward = -inward + np.array([0.12, -0.25, 0.12])
        case.look(entry, toward, 0.44, 16)
    return case.data


def limbs(skin, man):
    case = Case(man)
    wrist = skin.limb(0.888, -1, True)
    through = unit((-0.30, 0.05, -0.95))
    out = (-1, -0.8, 0.35)
    case.look(wrist, out, 1.15, 14, fov=30)
    case.event("sever", joint=limb(-1, HAND), point=wrist, normal=through, push=(-1.3, -0.5, 0.4))
    case.look(wrist, out, 1.15, 26, [1, 5, 10, 16, 25], fov=30)
    case.look(wrist - through * 0.03, (-0.55, -0.75, -0.75), 0.42, 16)
    case.look(wrist + through * 0.06, (-0.8, -0.7, 0.9), 0.8, 36, loose=True, fixed=True)
    case.look(wrist + through * 0.02, unit((-0.5, -0.8, 0)) - 1.1 * through, 0.45, 14, loose=True)
    shin = skin.limb(0.30, 1, False)
    through = unit((0.22, -0.12, -0.97))
    # Above the grass of the Village.
    out = (0.6, -0.7, 0.9)
    case.look(shin, out, 1.3, 12, fov=30)
    case.event("sever", joint=limb(1, SHIN), point=shin, normal=through, push=(0.6, -0.4, 0.2))
    case.look(shin, out, 1.3, 60, [1, 8, 16, 26, 36, 59], fov=30)
    case.look(shin - through * 0.03, (0.5, -0.9, -0.35), 0.55, 16)
    case.look(shin + through * 0.1, (0.7, -0.5, 1), 1.0, 34, loose=True, fixed=True)
    case.look(shin + through * 0.02, unit((0.7, -0.6, 0)) - 1.1 * through, 0.55, 14, loose=True)
    arm = skin.limb(0.985, 1, True)
    case.look(arm, (1, -0.8, 0.2), 0.8, 12, fov=28)
    case.event("fracture", joint=limb(1, FOREARM), point=arm, inward=(-0.5, 0.86, 0), degrees=28)
    case.look(arm, (1, -0.8, 0.2), 0.8, 20, [1, 19], fov=28)
    case.look(arm, (0.2, -1, 0.1), 0.7, 16, fov=28)
    return case.data


def bones(skin, man):
    case = Case(man)
    arm = skin.limb(0.985, 1, True)
    case.look(arm, (1, -0.8, 0.2), 0.8, 10, fov=28)
    case.event("fracture", joint=limb(1, FOREARM), point=arm, inward=(-0.42, 0.91, 0), degrees=28)
    case.look(arm, (1, -0.8, 0.2), 0.8, 16, [1, 15], fov=28)
    case.look(arm, (0.1, -1, -0.2), 0.7, 14, fov=28)
    arm = skin.limb(0.985, -1, True)
    case.look(arm, (-1, -0.8, 0.2), 0.8, 10, fov=28)
    blow = {"inward": (0.47, 0.88, 0), "degrees": 34}
    case.event("fracture", joint=limb(-1, FOREARM), point=arm, through=True, **blow)
    case.look(arm, (-1, -0.8, 0.2), 0.8, 16, [1, 15], fov=28)
    case.look(arm, (-0.2, -1, 0.1), 0.5, 14, fov=26)
    case.look(arm, (-1, -0.9, 0.3), 1.9, 14, fov=36)
    middle, inward = skin.limb(0.29, 1, False), unit((0.1, 0.97, -0.2))
    entry = skin.seen(middle - (0.012, 0, 0) - inward * 0.4, inward)
    case.look(entry, (0.2, -1, 0.15), 0.7, 10)
    blow = {"inward": inward, "joint": limb(1, SHIN)}
    case.event("fracture", point=entry + inward * 0.026, degrees=20, **blow)
    case.event("open", entry=entry, along=(1, 0, 0.2), inward=inward, length=0.08, depth=0.026)
    case.look(entry, (0.2, -1, 0.15), 0.7, 14, [1, 13])
    case.look(entry, (0.9, -0.8, 0.1), 0.45, 14)
    case.look(entry, (0.5, -1, 0.3), 1.6, 14, fov=32)
    return case.data


def parts(skin, man):
    case = Case(man)
    top = skin.points[:, 2].max()
    # Name, joint, middle, plane, push and side to look from.
    neck = np.array([0.0, 0.01, top - 0.21])
    for joint, at, through, push, out in (
        (limb(1, FOREARM), skin.limb(1.0, 1, True), (0.35, 0.1, -0.93), (1.6, -0.4, 0.3), (1, -0.9, 0.2)),
        (limb(-1, SHIN), skin.limb(0.125, -1, False), (-0.15, -0.2, -0.97), (-0.6, -0.4, 0.2), (-0.6, -0.8, 0.9)),
        (NECK, neck, (0.15, -0.42, 0.9), (0.9, -0.4, 0.6), (0.7, -1, 0.35)),
    ):  # fmt: skip
        through = unit(through)
        case.look(at, out, 1.2, 10, fov=30)
        case.event("sever", joint=joint, point=at, normal=through, push=push)
        case.look(at, out, 1.2, 30, [1, 8, 16, 29], fov=30)
        case.look(at - through * 0.03, np.array(out) * 0.5 + through, 0.5, 14)
        case.look(at + through * 0.06, (0.6, -0.7, 1), 0.9, 40, loose=True, fixed=True)
        side = unit(np.cross(through, (0.3, 1, 0)))
        case.look(at + through * 0.02, 0.9 * side - through, 0.5, 14, loose=True)
    return case.data


def moving(skin, man):
    case = Case(man, fight=True)
    where = [strike(case, skin, name) for name in ("forearm", "chest", "forehead", "thigh")]
    # Neither man nor any sword gets in the way of these in the five swings.
    sides = (((-1, 0.3, 0.7), 0.55), ((0.3, -1, -0.6), 0.42), ((0.6, -1, -0.3), 0.45), ((0.3, -1, 0), 0.55))
    for (entry, _), (toward, distance) in zip(where, sides, strict=True):
        case.look(entry, toward, distance, 60, range(40, 50))
    return case.data


def several(count):
    def case(skin, man):
        case = Case(man)
        case.look((0, -0.1, 1.05), (0.25, -1, 0.05), 2.6, 8, fov=42)
        for name in list(places(skin))[:count]:
            strike(case, skin, name)
        case.look((0, -0.1, 1.05), (0.25, -1, 0.05), 2.6, 240, fov=42)
        return case.data

    return case


CASES = {
    "cuts": cuts,
    "limbs": limbs,
    "bones": bones,
    "parts": parts,
    "moving": moving,
    "none": several(0),
    "one": several(1),
    "eight": several(8),
}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("executable", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--case", default="cuts", help="one of the names above or a JSON file")
    p.add_argument("--man", type=int, choices=(0, 1), default=0, help="0 player, 1 opponent")
    p.add_argument("--project", type=Path, default=Path("."), help="checkout with the prepared out")
    p.add_argument("--resident", type=Path, default=replay.PEOPLE / "duel-player/resident.json")
    p.add_argument("--opponent", type=Path, default=replay.PEOPLE / "second/resident.json")
    p.add_argument("--fight", action="store_true", help="play the five swings of the review too")
    p.add_argument("--village", action="store_true", help="outdoors, not in the showroom")
    p.add_argument("--neural", action="store_true", help="add Neural Rendering at 50%%")
    p.add_argument("--validate", action="store_true", help="Vulkan validation. Never time this")
    p.add_argument("--width", type=int, default=2560)
    p.add_argument("--height", type=int, default=1440)
    p.add_argument("extra", nargs="*", help="further engine options after --")
    args = p.parse_args()
    if args.folder.exists():
        p.error(f"choose a new folder. {args.folder} already exists")
    args.folder.mkdir(parents=True)
    if args.case in CASES:
        wearer = args.project / (args.opponent if args.man else args.resident)
        data = CASES[args.case](Skin(wearer), args.man)
        data["fight"] |= args.fight
        path = args.folder / "case.json"
        path.write_text(json.dumps(data, indent=1), encoding="utf8")
    else:
        path = Path(args.case)
    env = dict(os.environ, ENGLANDRPG_FLESH_REVIEW=str(path.resolve()))
    done = subprocess.run(
        replay.command(args), cwd=args.project, env=env, capture_output=True, text=True, check=False
    )
    text = done.stdout + done.stderr
    (args.folder / "log.txt").write_text(text, encoding="utf-8")
    wanted = ("Wound", "A wound", "Combat", "Error", "error", "VUID", "thread")
    print("\n".join(line for line in text.splitlines() if line.lstrip().startswith(wanted)))
    print(args.folder.resolve())
    raise SystemExit(done.returncode)


if __name__ == "__main__":
    main()
