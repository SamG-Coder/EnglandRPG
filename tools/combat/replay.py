"""Run a repeatable fight from any build, in a hidden window.

    python tools/combat/replay.py EXECUTABLE NEW_FOLDER [--village] [--neural]

The cuts are the ones in src/viewer/combat_review.rs, five quick ones, four
full swings, or one at a run between walking away and leaving. Selected frames,
combat.json and any requested poses or guides land in the new folder.
"""

import argparse
import json
import os
import subprocess
from pathlib import Path

PEOPLE = Path("out/people")
# Whose sword hand, and metres to his left, behind him and up.
CLOSE = {
    "outside": (0, (-0.42, -0.16, 0.10)),
    "inside": (0, (0.36, -0.26, 0.12)),
    "rival": (1, (-0.42, -0.16, 0.10)),
}


def command(args):
    holding = Path("out/holding")
    if args.village:
        line = [holding / "village.json", "--plantings", holding / "village.plants.json",
                "--view", "--animate", "--leaf-normals", "surface", "--micromap", "auto",
                "--coverage", 4, "--exposure", 0.95]  # fmt: skip
    else:
        line = ["fixtures/arms/showroom.json", "--view", "--exposure", 0.64]
    line = [args.executable.resolve(), *line, "--third-person", "--depth", 8, "--nee", 2,
            "--bounce-nee", 1, "--filmic", "--resident", args.resident, "--opponent", args.opponent,
            "--width", args.width, "--height", args.height, "--dlss", "quality",
            "--dlss-model", "m", "--ray-reconstruction", "off",
            "--dlss-nr", "on" if args.neural else "off", "--mute",
            "--smoke-village", args.folder.resolve()]  # fmt: skip
    if args.neural:
        line += ["--nr-style", 0, "--nr-intensity", 50]
    if args.validate:
        line.append("--validate")
    return [str(v) for v in line + args.extra]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("executable", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--project", type=Path, default=Path("."), help="checkout with the prepared out")
    p.add_argument("--resident", type=Path, default=PEOPLE / "duel-player/resident.json")
    p.add_argument("--opponent", type=Path, default=PEOPLE / "second/resident.json")
    p.add_argument("--village", action="store_true", help="fight outdoors, not in the showroom")
    p.add_argument("--neural", action="store_true", help="add Neural Rendering at 50%%")
    p.add_argument("--full", action="store_true", help="four swings with all he has, 8 seconds")
    p.add_argument("--roam", action="store_true", help="walk off, run back with a swing, leave")
    p.add_argument("--script", type=Path, help="a fight of your own, see the README")
    p.add_argument("--poses", action="store_true", help="also write poses.ndjson")
    p.add_argument("--guides", action="store_true", help="also write trace guides, about 1 GB")
    p.add_argument("--settle", action="store_true", help="three more seconds after the last swing")
    p.add_argument("--close", choices=CLOSE, help="keep the lens beside a sword hand")
    p.add_argument("--hz", type=int, default=60, help="images a second, 60 to 480")
    p.add_argument("--validate", action="store_true", help="Vulkan validation. Never time this")
    p.add_argument("--width", type=int, default=2560)
    p.add_argument("--height", type=int, default=1440)
    p.add_argument("extra", nargs="*", help="further engine options after --")
    args = p.parse_args()
    if args.folder.exists():
        p.error(f"choose a new folder. {args.folder} already exists")
    env = dict(os.environ)
    for name in ("FULL", "ROAM", "POSES", "GUIDES", "SETTLE"):
        env.pop(f"ENGLANDRPG_COMBAT_{name}", None)
        if getattr(args, name.lower()):
            env[f"ENGLANDRPG_COMBAT_{name}"] = "1"
    env["ENGLANDRPG_COMBAT_HZ"] = str(args.hz)
    env.pop("ENGLANDRPG_COMBAT_SCRIPT", None)
    if args.script:
        env["ENGLANDRPG_COMBAT_SCRIPT"] = str(args.script.resolve())
    env.pop("ENGLANDRPG_COMBAT_CLOSE", None)
    if args.close:
        env["ENGLANDRPG_COMBAT_CLOSE"] = json.dumps(CLOSE[args.close])
    args.folder.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(command(args), cwd=args.project, env=env, check=True)
    print(args.folder.resolve())


if __name__ == "__main__":
    main()
