"""Give a finished man a belt over his shirt, for a sword to hang from.

Nothing of him changes. The same shirt is hung on him once more, gathered
under a strap. He owns both shapes of it and wears one at a time. The engine
shows the gathered one while he has a belt on.

Usage: python tools/people/belt.py FINISHED_MAN NEW_FOLDER
"""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np
from wardrobe import cote, coverage, dress, girdle, shirt
from wardrobe.fit import vertices
from wardrobe.hang import Man

#: The girdle of a cote goes round the cote. This one has a name of its own.
STRAP = {"leather-girdle": "sword-belt", "iron-buckle": "sword-buckle"}


def worn(resident):
    """What he has on at the start, by its slot."""
    return {item["slot"]: item for item in resident["items"] if item.get("worn", True)}


def renamed(folder, item):
    name = STRAP[item["asset"]]
    for path in folder.glob(item["asset"] + ".*"):
        path.rename(folder / (name + path.suffix))
    return dict(item, slot=name, asset=name)


def both(first, second):
    """The strands that two lists of runs have in common."""
    marks = [np.concatenate((runs, [[0, 0]])) for runs in (first, second)]
    size = max(int(m.max()) for m in marks)
    count = np.zeros(size + 1, np.int8)
    for runs in (first, second):
        step = np.zeros(size + 1, np.int8)
        step[runs[:, 0]] = 1
        np.subtract.at(step, runs[:, 1], 1)
        count += np.cumsum(step, dtype=np.int8)
    edge = np.flatnonzero(np.diff(np.r_[0, count == 2, 0]))
    return edge.reshape(-1, 2)


def wearer(folder, resident):
    """His body, and the man in braies and hose whom a shirt is hung on."""
    has, motion = worn(resident), resident["motion"]
    legs = [vertices(folder, has[slot]) for slot in ("braies", "hose-right", "hose-left") if slot in has]
    h = motion["stature"] * 1000.0
    return has["body"], Man(*dress.naked(folder, has["body"]), legs, h, motion.get("spread", 0.0))


def gathered(folder, resident):
    """Fit shirt, strap and buckle into the folder and give their items."""
    body, man = wearer(folder, resident)
    waist = cote.level(man.h)
    item, surface = shirt.make(folder, man, waist)
    coverage.fit(folder, [body, item])
    yield item
    with tempfile.TemporaryDirectory(prefix=".strap-", dir=folder) as tmp:
        work = Path(tmp)
        for item in girdle.make(work, cote.gathers(surface, waist), man.h):
            item = renamed(work, item)
            for path in work.glob(item["asset"] + ".*"):
                path.rename(folder / path.name)
            yield item


def trim(folder, item, loose):
    """Leave out what the gathered shirt hides alone. Where the loose one shows
    a strand it stays, so that there are few kinds of hidden strands."""
    path = folder / (item["asset"] + ".cover")
    runs = [np.fromfile(folder / (asset + ".cover"), "<u4").reshape(-1, 2) for asset in (loose["asset"], item["asset"])]
    path.unlink()
    with path.open("xb") as f:
        both(*runs).astype("<u4").tofile(f)


def belt(folder, resident):
    """The gathered shirt with its strap for a man who has the loose one."""
    items = list(gathered(folder, resident))
    trim(folder, items[0], worn(resident)["shirt"])
    return items


def add(man, dest):
    if dest.exists():
        raise FileExistsError(f"Choose a new directory. {dest} already exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".belt-", dir=dest.parent) as tmp:
        folder = Path(tmp) / "man"
        # The contact fields belong to one manifest. They have to be baked again.
        shutil.copytree(man, folder, ignore=shutil.ignore_patterns("*.hga"))
        path = folder / "resident.json"
        resident = json.loads(path.read_text())
        for item in resident["items"]:
            # A coat that covers his girdle covers this one too.
            if "girdle" in item.get("hides", ()):
                item["hides"] += STRAP.values()
        resident["items"].extend([dict(item, worn=False) for item in belt(folder, resident)])
        path.write_text(json.dumps(resident, indent=2) + "\n")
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


if __name__ == "__main__":
    main()
