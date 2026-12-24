"""Hang the shirts of a finished man anew, as wardrobe/shirt.py cuts them now.

Nothing else of him changes. He gets his loose shirt again and, if he owns
one, the shirt that a sword belt gathers, with the strap and the buckle that
lie on it. The strands that they hide and his contact fields follow from them
and are made again too.

Usage: python tools/people/reshirt.py FINISHED_MAN NEW_FOLDER
"""

import argparse
import contextlib
import json
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import belt
from wardrobe import coverage, shirt

sys.path.append(str(Path(__file__).resolve().parents[1] / "combat"))
import anatomy  # noqa: E402


def owned(resident):
    """The names of all that has to be made again."""
    items = resident["items"]
    if any(item["slot"] == "cote" for item in items):
        raise ValueError(
            "This man owns a cote. His shirt and his cote hang as one cloth, so he needs a new fitting by prepare.py"
        )
    names = {item["asset"] for item in items}
    if shirt.NAME not in names:
        raise ValueError("This man owns no loose linen shirt")
    more = (shirt.BELTED, *belt.STRAP.values()) if shirt.BELTED in names else ()
    return (shirt.NAME, *more)


def loose(folder, resident):
    body, man = belt.wearer(folder, resident)
    item, _ = shirt.make(folder, man)
    coverage.fit(folder, [body, item])
    return [item]


def gathered(folder, resident):
    return list(belt.gathered(folder, resident))


def anew(folder, resident, belted):
    """Fit both shirts at once, each in a process of its own. Give the items."""
    with ProcessPoolExecutor(2) as pool:
        first = pool.submit(loose, folder, resident)
        second = pool.submit(gathered, folder, resident) if belted else None
        items = first.result()
        if belted:
            items += second.result()
            belt.trim(folder, items[1], items[0])
    return items


def swapped(items, new):
    """His list with the new items in the old places. He wears what he wore."""
    new = {item["asset"]: item for item in new}
    for item in items:
        state = {"worn": item["worn"]} if "worn" in item else {}
        yield dict(new[item["asset"]], **state) if item["asset"] in new else item


def add(man, dest):
    if dest.exists():
        raise FileExistsError(f"Choose a new directory. {dest} already exists")
    if man.resolve() in dest.resolve().parents:
        raise ValueError(f"Choose a directory outside {man}. Nothing is written there")
    source = man / "resident.json"
    resident = json.loads(source.read_text())
    names = owned(resident)
    fights = (man / "anatomy.hga").exists()
    inside = anatomy.inside(source) if fights else None
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".shirt-", dir=dest.parent) as tmp:
        folder = Path(tmp) / "man"
        old = ("resident.json", "*.hga", *(name + ".*" for name in names))
        shutil.copytree(man, folder, ignore=shutil.ignore_patterns(*old))
        new = anew(folder, resident, shirt.BELTED in names)
        resident["items"] = list(swapped(resident["items"], new))
        path = folder / source.name
        path.write_text(json.dumps(resident, indent=2) + "\n", newline="\n")
        if fights:
            # What it prints are names in this folder, which is not the last.
            with contextlib.redirect_stdout(None):
                anatomy.finish(path, inside)
        folder.rename(dest)
    return resident


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("man", type=Path, help="folder of a man made by prepare.py")
    p.add_argument("output", type=Path, help="new fitting directory")
    args = p.parse_args()
    try:
        resident = add(args.man, args.output)
    except (OSError, ValueError, KeyError) as exc:
        p.error(str(exc))
    print(args.output / "resident.json")
    for item in resident["items"]:
        state = "worn" if item.get("worn", True) else "in reach"
        print(f"{item['slot']}  {item['vertices']:,} vertices  {item['triangles']:,} triangles  {state}")
    if not (args.output / "anatomy.hga").exists():
        print("He has no contact fields and cannot fight. tools/combat/anatomy.py bakes them")


if __name__ == "__main__":
    main()
