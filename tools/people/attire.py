"""Dress a fitted man anew in other clothes, as wardrobe/dress.py makes them.

His body, his skin and his hair stay as they are and are linked, not copied.
So the clothes of a rank are tried in some minutes instead of a whole fitting,
and several men can share one body on the drive.

Usage: python tools/people/attire.py FITTED_MAN NEW_FOLDER --wear PIECES...
"""

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

from wardrobe import coverage, dress

#: What belongs to the body itself. Everything else is made again.
KEPT = ("body", "braies")


def link(source, target):
    """The same file under a second name. Another drive needs a copy."""
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def base(man, folder, resident):
    """Bring his body and his braies into the new folder."""
    kept = [dict(item) for item in resident["items"] if item["slot"] in KEPT]
    for item in kept:
        names = {item["asset"] + end for end in (".bin", ".maps", ".cloth", ".cover")}
        names |= {item["swatch"] + ".maps"} if "swatch" in item else set()
        for name in names:
            if (man / name).exists():
                link(man / name, folder / name)
    for name in ("MODEL-CREDIT.txt", "anatomy.hga", "flesh.hgf"):
        if (man / name).exists():
            link(man / name, folder / name)
    return kept


def clothe(man, dest, wear):
    """Give the resident in a new folder. His stance is that of the old one, so
    the old one must have been fitted with soles of the same height."""
    if dest.exists():
        raise FileExistsError(f"Choose a new directory. {dest} already exists")
    resident = json.loads((man / "resident.json").read_text())
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".attire-", dir=dest.parent) as tmp:
        folder = Path(tmp) / "man"
        folder.mkdir()
        items = base(man, folder, resident)
        skin = dress.naked(folder, items[0])[0]
        done = len(items)
        inset = [1000.0 * k for k in resident["motion"].get("inset", (0.0, 0.0))]
        dress.fit(folder, items, skin, resident["motion"]["stature"] * 1000.0, wear, inset)
        coverage.fit(folder, [items[0], *items[done:]])
        resident["items"] = items
        (folder / "resident.json").write_text(json.dumps(resident, indent=2) + "\n", newline="\n")
        folder.rename(dest)
    return resident


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("man", type=Path, help="folder of a man made by prepare.py")
    p.add_argument("output", type=Path, help="new fitting directory")
    p.add_argument("--wear", nargs="+", choices=dress.CHOICES, required=True)
    args = p.parse_args()
    try:
        resident = clothe(args.man, args.output, args.wear)
    except (OSError, ValueError, KeyError) as exc:
        p.error(str(exc))
    print(args.output / "resident.json")
    for item in resident["items"]:
        print(f"{item['slot']}  {item['vertices']:,} vertices  {item['triangles']:,} triangles")


if __name__ == "__main__":
    main()
