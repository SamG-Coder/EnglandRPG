"""Cut the braies and the hose of a finished man anew, looser or closer.

Nothing else of him changes. The braies are cut over the lining that lies in
his body file, and the hose over his skin and the new braies. His contact
fields follow from what he wears and are made again too. Files that stay as
they are get linked, not copied.

How loose a garment sits goes from 0, as close as its cloth can lie, to 1, as
the first fittings were. Without a number it is the one in wardrobe/loose.py.

Usage: python tools/people/refit.py FINISHED_MAN NEW_FOLDER [--loose hose=0.3 ...]
"""

import argparse
import contextlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from attire import link
from reshirt import swapped
from wardrobe import braies, coverage, dress, fit, hose, loose

sys.path.append(str(Path(__file__).resolve().parents[1] / "combat"))
import anatomy  # noqa: E402

#: The hose that this makes, by the start of their names.
HOSE = {"wool-hose-": {}, "grey-wool-hose-": {"grey": True}}


def lining(folder, body):
    """The covered surface on which braies are cut, as the exporter gave it."""
    path = folder / (body["asset"] + ".bin")
    v = np.memmap(path, "<f4", "r", shape=(body["vertices"], 16))
    tri = np.memmap(path, "<u4", "r", offset=v.nbytes, shape=(body["triangles"], 3))
    first = 0
    for section in body["sections"]:
        if section["layer"] == "cloth":
            own = np.array(v[np.unique(tri[first : first + section["triangles"]])])
            own[:, :3], own[:, 4:7] = fit.studio(own[:, :3]), fit.studio(own[:, 4:7])
            own[:, 3] = 10
            return own
        first += section["triangles"]
    raise ValueError("His body has no lining")


def legs(items):
    """His hose: the item, the side it belongs to and how it is cut."""
    for item in items:
        for start, how in HOSE.items():
            if item["asset"].startswith(start):
                yield item, dress.SIDES[item["asset"][len(start) :]], how


def anew(folder, resident, fits):
    items = resident["items"]
    body = next(item for item in items if item["slot"] == "body")
    old = next(item for item in items if item["slot"] == "braies")
    linen = braies.make(folder, lining(folder, body), old["asset"], dynamic=True, loose=fits["braies"])
    under = fit.vertices(folder, linen)
    skin = dress.naked(folder, body)[0]
    h = resident["motion"]["stature"] * 1000.0
    new = [hose.make(folder, skin, under, sign, h, loose=fits["hose"], **how) for _, sign, how in legs(items)]
    coverage.fit(folder, [body, *new])
    return [linen, *new]


def add(man, dest, fits):
    if dest.exists():
        raise FileExistsError(f"Choose a new directory. {dest} already exists")
    source = man / "resident.json"
    resident = json.loads(source.read_text())
    names = {item["asset"] for item in resident["items"] if item["slot"] == "braies"}
    names |= {item["asset"] for item, _, _ in legs(resident["items"])}
    fights = (man / "anatomy.hga").exists()
    inside = anatomy.inside(source) if fights else None
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".refit-", dir=dest.parent) as tmp:
        folder = Path(tmp) / "man"
        folder.mkdir()
        for path in man.iterdir():
            made = path.suffix in (".bin", ".cloth", ".cover") and path.stem in names
            if path.is_file() and path.suffix != ".hga" and path.name != source.name and not made:
                link(path, folder / path.name)
        for item in resident["items"]:
            if item["slot"] == "braies":
                # Its map is written again.
                (folder / (item["asset"] + ".maps")).unlink(missing_ok=True)
        resident["items"] = list(swapped(resident["items"], anew(folder, resident, fits)))
        path = folder / source.name
        path.write_text(json.dumps(resident, indent=2) + "\n", newline="\n")
        if fights:
            with contextlib.redirect_stdout(None):
                anatomy.finish(path, inside)
        folder.rename(dest)
    return resident


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("man", type=Path, help="folder of a man made by prepare.py")
    p.add_argument("output", type=Path, help="new fitting directory")
    p.add_argument("--loose", nargs="+", default=[], metavar="GARMENT=SHARE")
    args = p.parse_args()
    try:
        resident = add(args.man, args.output, loose.fits(args.loose))
    except (OSError, ValueError, KeyError) as exc:
        p.error(str(exc))
    print(args.output / "resident.json")
    for item in resident["items"]:
        print(f"{item['slot']}  {item['vertices']:,} vertices  {item['triangles']:,} triangles")


if __name__ == "__main__":
    main()
