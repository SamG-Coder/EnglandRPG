"""Fit a harness to a finished man, beside the clothes that he has already.

Nothing of him changes. His arms are opened for the padding, every piece is
fitted on him like that, and then it is brought back to the rest pose that his
body and all his clothes share. He owns the harness and does not wear it yet,
unless --worn says so.

Usage: python tools/people/harness.py FINISHED_MAN NEW_FOLDER [--worn]
"""

import argparse
import json
import math
import shutil
import struct
import tempfile
from pathlib import Path

import numpy as np
from rig.arms import Arms, Turn
from wardrobe import coverage, dress
from wardrobe.fit import vertices
from wardrobe.hang import Man
from wardrobe.motion import PLACE, THREAD, TIE

WEAR = ("aketon", "mail", "girdle", "bascinet")
#: The strap round the mail belongs to it. His own girdle stays on his cote.
STRAP = {"leather-girdle": "mail-strap", "iron-buckle": "mail-buckle"}
#: What the padding lies over. Nobody sees it, and it cannot press through.
UNDER = ["shirt", "cote", "girdle", "buckle"]
BLOCK = 500_000


def opened(source, folder, body, arms):
    """His whole body with his arms farther out."""
    path = source / (body["asset"] + ".bin")
    with path.open("rb") as f, (folder / path.name).open("xb") as out:
        left = body["vertices"]
        while left:
            v = np.fromfile(f, "<f4", 16 * min(left, BLOCK)).reshape(-1, 16)
            left -= len(v)
            p, turn = arms.open(v[:, :3].astype(float))
            v[:, :3], v[:, 4:7] = p, turn.way(v[:, 4:7].astype(float))
            v.tofile(out)
        shutil.copyfileobj(f, out)
    return dict(body)


def parts(raw):
    """Nodes, attachments, threads and places of what motion.py has written, as
    views into its bytes. A layer that rides on another has no threads."""
    magic, n, cells, count = struct.unpack_from("<4sIII", raw)
    at = 16

    def take(kind, count):
        nonlocal at
        view = np.frombuffer(raw, kind, count, at)
        at += view.nbytes
        return view

    nodes = take("<f4", 8 * n).reshape(-1, 8)
    take("<u2", 4 * cells)
    maps = take("<u2", 6 * count).reshape(-1, 6)
    if magic == b"WVE4":
        return nodes, maps, None, None
    pieces, seams, ties, places = map(int, take("<u4", 4))
    take("<f4", 4)
    take("<u2", 2 * (pieces + seams))
    take(TIE, ties)
    return nodes, maps, take(THREAD, n), take(PLACE, places)


def between(maps, turn):
    """How points between four nodes turn with them, as in articulate.comp, and
    their shares of the four."""
    u, v = (maps[:, 4:] / 65535.0).T
    share = np.column_stack(((1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v))
    half = 0.5 * turn.angle[maps[:, :4]]
    angle = 2.0 * np.arctan2((share * np.sin(half)).sum(1), (share * np.cos(half)).sum(1))
    return share[..., None], Turn(turn.axis, angle, 0.0)


def close(folder, item, arms, turn):
    """Bring a piece from the opened arms to the rest pose. Returns how each of
    its nodes has turned, for the layer that rides on them."""
    path = folder / (item["asset"] + ".cloth")
    raw = bytearray(path.read_bytes())
    nodes, maps, threads, places = parts(raw)
    if threads is not None:
        # A node follows a place on his skin. Over the skirts that is none.
        spot = threads["place"]
        there, turn = arms.close(spot[:, :3].astype(float), spot[:, 3] == 0.0)
        spot[:, :3] = there
        there, back = arms.close(places["point"].astype(float), places["kind"] == 0)
        places["point"], places["normal"] = there, back.way(places["normal"].astype(float))
    before = nodes[:, :3].astype(float)
    after = turn.point(before)
    nodes[:, :3], nodes[:, 4:7] = after, turn.way(nodes[:, 4:7].astype(float))
    path.write_bytes(raw)

    mesh = np.memmap(folder / (item["asset"] + ".bin"), "<f4", "r+", shape=(item["vertices"], 16))
    share, back = between(maps, turn)
    corner = maps[:, :4]
    away = mesh[:, :3] - (share * before[corner]).sum(1)
    mesh[:, :3] = (share * after[corner]).sum(1) + back.way(away)
    mesh[:, 4:7] = back.way(mesh[:, 4:7].astype(float))
    mesh.flush()
    return turn


def renamed(folder, item):
    """The strap of the mail under a name of its own."""
    name = STRAP.get(item["asset"])
    if name is None:
        return item
    for path in folder.glob(item["asset"] + ".*"):
        path.rename(folder / (name + path.suffix))
    return dict(item, slot=name, asset=name)


def harness(folder, resident, work, on):
    """Fit all pieces in a folder of their own and give their items. He has
    them on, or only in reach."""
    motion = resident["motion"]
    h, wide = motion["stature"], math.radians(dress.ARMOUR)
    arms = Arms(h, wide - motion.get("spread", 0.0))
    worn = {item["slot"]: item for item in resident["items"] if item.get("worn", True)}
    body = opened(folder, work, worn["body"], arms)
    bare = dress.naked(work, body)
    legs = [vertices(folder, worn[slot]) for slot in ("braies", "hose-right", "hose-left") if slot in worn]
    pieces = [body]
    dress.armour(work, pieces, Man(*bare, legs, h * 1000.0, wide), bare, legs, WEAR)
    coverage.fit(work, pieces)
    (work / (body["asset"] + ".bin")).unlink()
    turn = None
    for item in pieces[1:]:
        item = dict(renamed(work, item), worn=on)
        if item["slot"] in ("aketon", "mail", "aventail"):
            turn = close(work, item, arms, turn)
            item["spread"] = wide
        if item["slot"] == "aketon":
            item["hides"] = UNDER
        yield item


def add(man, dest, on=False):
    if dest.exists():
        raise FileExistsError(f"Choose a new directory. {dest} already exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".harness-", dir=dest.parent) as tmp:
        folder, work = Path(tmp) / "man", Path(tmp) / "pieces"
        # The contact fields belong to one manifest. They have to be baked again.
        shutil.copytree(man, folder, ignore=shutil.ignore_patterns("*.hga"))
        work.mkdir()
        path = folder / "resident.json"
        resident = json.loads(path.read_text())
        resident["items"].extend(harness(folder, resident, work, on))
        for piece in work.iterdir():
            # He has the leather of the strap already if he wears boots.
            if not (folder / piece.name).exists():
                piece.rename(folder / piece.name)
        path.write_text(json.dumps(resident, indent=2) + "\n")
        folder.rename(dest)
    return resident


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("man", type=Path, help="folder of a man made by prepare.py")
    p.add_argument("output", type=Path, help="new fitting directory")
    p.add_argument("--worn", action="store_true", help="he has the harness on from the start")
    args = p.parse_args()
    try:
        resident = add(args.man, args.output, args.worn)
    except (OSError, ValueError, KeyError) as exc:
        p.error(str(exc))
    print(args.output / "resident.json")
    for item in resident["items"]:
        state = "worn" if item.get("worn", True) else "in reach"
        print(f"{item['slot']}  {item['vertices']:,} vertices  {item['triangles']:,} triangles  {state}")


if __name__ == "__main__":
    main()
