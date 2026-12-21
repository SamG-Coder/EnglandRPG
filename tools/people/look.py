"""Take matched stills of one fitted resident without opening a window.

    python tools/people/look.py EXECUTABLE RESIDENT_JSON NEW_FOLDER [--neural] [--views face hand]
    python tools/people/look.py --against BEFORE AFTER SHEET.png

Every view holds one camera until the temporal filter settles, then keeps a
single displayed frame. The same names, cameras, light and render settings
make two folders comparable at full size. Neural Rendering stays off unless
asked for, and look.json records which it was.
"""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from review import camera

HOLD = 72
# Aim in metres from the soles, turn from the front in degrees, distance,
# lift of the lens and horizontal field of view. Heights suit a 1.73 m wearer
# and follow the fitted stature.
VIEWS = {
    "front": ((0.0, 0.87, 0.0), 0, 3.30, 0.10, 58.0),
    "side": ((0.0, 0.87, 0.0), 90, 3.30, 0.10, 58.0),
    # Closer, to stay on this side of the yard fence.
    "back": ((0.0, 0.87, 0.0), 180, 2.30, 0.10, 77.0),
    "face": ((0.0, 1.585, 0.0), 0, 0.90, 0.01, 35.0),
    "three-quarter": ((0.0, 1.585, 0.0), -38, 0.90, 0.02, 35.0),
    "profile": ((0.0, 1.585, 0.0), 88, 0.92, 0.01, 35.0),
    "eyes": ((0.0, 1.588, 0.07), 0, 0.42, 0.0, 24.0),
    "hand": ((-0.245, 0.74, 0.03), -98, 0.55, 0.05, 40.0),
    "chest": ((0.0, 1.27, 0.08), -20, 0.62, 0.06, 36.0),
    "sleeve": ((-0.26, 1.06, 0.0), -60, 0.95, 0.05, 48.0),
    "hem": ((0.0, 0.62, 0.0), 30, 1.15, 0.12, 48.0),
    "boot": ((-0.09, 0.10, 0.05), -35, 0.80, 0.26, 36.0),
}


def shots(person, names, seconds=0.0, weather="fair"):
    """One held camera per view, in the order asked for."""
    rise = person["motion"]["stature"] if person.get("motion") else 0.0
    route = []
    for name in names:
        (x, y, z), angle, distance, lift, fov = VIEWS[name]
        shot = camera(person, (x, y + rise * min(1.0, y / 1.6), z), angle, distance, lift, fov)
        shot.update(weather=weather, time={"wind": seconds})
        route += [dict(shot, cut=i == 0) for i in range(HOLD)]
    return route, [HOLD * (i + 1) - 1 for i in range(len(names))]


def command(executable, resident, folder, keys, width, height, neural):
    """The gallery baseline from docs/running.md, rendered offscreen."""
    root = Path("out/holding")
    line = [
        executable, root / "village.json", "--plantings", root / "village.plants.json",
        "--resident", resident, "--leaf-normals", "surface", "--micromap", "auto",
        "--width", width, "--height", height, "--temporal", "--depth", 8, "--coverage", 4,
        "--nee", 2, "--bounce-nee", 1, "--filmic", "--exposure", 0.95,
        "--dlss", "quality", "--dlss-model", "m", "--ray-reconstruction", "off",
        "--dlss-nr", "on" if neural else "off",
        "--sequence", folder, "--route", folder.with_suffix(".route.json"),
        "--record", "movie", "--keyframes", ",".join(map(str, keys)),
    ]  # fmt: skip
    if neural:
        line += ["--nr-style", 0, "--nr-intensity", 50]
    return [str(v) for v in line]


def take(args):
    folder, resident = args.folder.resolve(), args.resident.resolve()
    executable = args.executable.resolve()
    if folder.exists():
        raise FileExistsError(f"Choose a new folder. {folder} already exists")
    person = json.loads(resident.read_text())
    route, keys = shots(person, args.views, args.seconds, args.weather)
    folder.parent.mkdir(parents=True, exist_ok=True)
    plan = folder.with_suffix(".route.json")
    plan.write_text(json.dumps(route, separators=(",", ":")))
    line = command(executable, resident, folder, keys, args.width, args.height, args.neural)
    try:
        # Relative scene and fixture paths resolve from the prepared checkout.
        subprocess.run(line, cwd=args.project, check=True)
    finally:
        plan.unlink()
    for name, key in zip(args.views, keys, strict=True):
        (folder / f"{key:05}.png").rename(folder / f"{name}.png")
    note = dict(
        executable=executable.name,
        sha256=hashlib.sha256(executable.read_bytes()).hexdigest(),
        resident=resident.parent.name,
        neural=args.neural,
        output=[args.width, args.height],
        weather=args.weather,
        seconds=args.seconds,
        views=args.views,
    )
    (folder / "look.json").write_text(json.dumps(note, indent=2) + "\n")
    print(folder)


def against(before, after, sheet):
    """Before on the left, after on the right, one row per shared view."""
    from PIL import Image

    shared = [n for n in VIEWS if (before / f"{n}.png").exists() and (after / f"{n}.png").exists()]
    if not shared:
        raise ValueError("The two folders share no views")
    rows = []
    for name in shared:
        pair = [Image.open(d / f"{name}.png").convert("RGB") for d in (before, after)]
        if pair[0].size != pair[1].size:
            raise ValueError(f"{name} was taken at two different sizes")
        rows.append(pair)
    width = max(a.width for a, _ in rows)
    page = Image.new("RGB", (2 * width + 8, sum(a.height + 8 for a, _ in rows) - 8))
    y = 0
    for a, b in rows:
        page.paste(a, (0, y))
        page.paste(b, (width + 8, y))
        y += a.height + 8
    page.save(sheet)
    print(sheet, ", ".join(shared))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--against", action="store_true", help="compare two finished folders")
    p.add_argument("executable", type=Path)
    p.add_argument("resident", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--project", type=Path, default=Path("."), help="checkout with out/holding")
    p.add_argument("--views", nargs="+", choices=VIEWS, default=list(VIEWS))
    p.add_argument("--neural", action="store_true", help="add Neural Rendering at 50%%")
    p.add_argument("--seconds", type=float, default=0.0, help="moment in the recorded walk")
    p.add_argument("--weather", default="fair")
    p.add_argument("--width", type=int, default=2560)
    p.add_argument("--height", type=int, default=1440)
    args = p.parse_args()
    if args.against:
        against(args.executable, args.resident, args.folder)
    else:
        take(args)


if __name__ == "__main__":
    main()
