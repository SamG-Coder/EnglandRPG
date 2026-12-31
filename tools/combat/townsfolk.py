"""The inside of the light people of a crowd, so that a blow meets something.

Usage: python tools/combat/townsfolk.py BAKED_FOLDER RESIDENT_JSON [...] --keep POINTS

POINTS is a file that keeps the points of the full body for the next time. It
belongs to one baked folder.

A light form (tools/people/light.py) has only the skin that shows. Its bones,
muscles, organs and vessels are those of the full body, moved to his height
and to the way his arms hang, as anatomy.py does it for a man of the fight.
The skin under his clothes is laid closely round them. He gets the same fields
as they do, and nothing of this is ever drawn. What it says about anybody's
real body is no more than that: C.
"""
import argparse
import hashlib
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anatomy as full  # noqa: E402
from rig.stance import Stance  # noqa: E402

# The points that stand for the full body lie so close together, in metres,
# that no cell of the field is missed when they are moved.
FINE = 0.0035
INNER = (full.BONE, full.MUSCLE, full.ORGANS, full.VESSELS)
NEXT = ndimage.generate_binary_structure(3, 1)


def points(folder, keep):
    """One point for every place in the full body, for each of its layers.
    They are read once and kept."""
    if keep and keep.is_file():
        with np.load(keep) as old:
            return {bit: old[str(bit)] for bit in INNER}
    found = {bit: [] for bit in INNER}
    for bit, v, t in full.pages(folder, None):
        a, b, c = v[t].transpose(1, 0, 2)
        some = [v]
        for _ in range(12):
            sides = np.stack([((p - q) ** 2).sum(1) for p, q in ((a, b), (b, c), (c, a))])
            use = sides.max(0) > FINE**2
            if not use.any():
                break
            edge = sides[:, use].argmax(0)
            three = np.stack([a[use], b[use], c[use]])
            k = np.arange(len(edge))
            a, b, c = (three[(edge + i) % 3, k] for i in range(3))
            mid = (a + b) / 2
            some.append(mid)
            a, b, c = np.vstack([a, b]), np.vstack([mid, mid]), np.vstack([c, c])
        found[bit].append(thinned(np.concatenate(some)))
    found = {bit: thinned(np.concatenate(all_)) for bit, all_ in found.items()}
    if keep:
        # A stream gets no ending of its own, and half a file never the name.
        part = keep.with_name(keep.name + ".part")
        with part.open("wb") as out:
            np.savez(out, **{str(bit): p for bit, p in found.items()})
        part.replace(keep)
    return found


def thinned(p):
    """One of all the points that share a small cell."""
    cell = np.floor(p / FINE).astype(np.int64) + 2048
    _, first = np.unique(cell[:, 0] << 24 | cell[:, 1] << 12 | cell[:, 2], return_index=True)
    return p[first]


def splat(grid, p, bit):
    p = p[full.inside_field(p)]
    x, y, z = (np.floor(p / full.STEP).astype(np.int32) - full.START).T
    grid[z, y, x] |= bit


def wrapped(grid):
    """The skin: what shows of it, and round the rest a layer that is closed."""
    deep = grid & sum(INNER) != 0
    solid = ndimage.binary_dilation(deep, NEXT) | (grid & full.SKIN != 0)
    solid = ndimage.binary_closing(solid, NEXT, iterations=2) | solid
    solid = ndimage.binary_fill_holes(solid)
    return solid & ~ndimage.binary_erosion(solid, NEXT)


def forms(items):
    """Of each thing that he wears the form from near, and the numbers of both."""
    far = {item["slot"]: i for i, item in enumerate(items) if item.get("far")}
    for i, item in enumerate(items):
        if not item.get("far"):
            yield item, 1 << i | (1 << far[item["slot"]] if item["slot"] in far else 0)


def bake(path, inner):
    raw = path.read_bytes()
    doc = json.loads(raw)
    if not doc.get("light"):
        raise ValueError(f"{path} is a full body. tools/combat/anatomy.py bakes those")
    motion = doc["motion"]
    height, spread = motion["stature"], motion.get("spread", 0)
    inset = tuple(1000 * it for it in motion.get("inset", (0, 0)))
    pose = Stance(height * 1000, splay=Stance.splay + math.degrees(spread), inset=inset)
    grid = np.zeros(full.SHAPE, np.uint8)
    for bit, p in inner.items():
        splat(grid, full.fitted(p, pose), bit)
    armour, clothes = np.zeros(full.SHAPE, np.uint8), np.zeros(full.SHAPE, "<u4")
    for item, bits in forms(doc["items"]):
        v = np.fromfile(path.parent / f"{item['asset']}.bin", "<f4", 16 * item["vertices"]).reshape(-1, 16)
        t = np.fromfile(path.parent / f"{item['asset']}.bin", "<u4", offset=v.nbytes).reshape(-1, 3)
        at = 0
        own = np.zeros(full.SHAPE, np.uint8)
        for part in item["sections"]:
            faces, at = t[at : at + part["triangles"]], at + part["triangles"]
            if part["layer"] in ("skin", "cloth", "metal"):
                # Hems and veils that hang beyond the field matter to no blow.
                faces = faces[full.inside_field(v[:, :3])[faces].all(1)]
                full.raster(own, v[:, :3], faces, full.SKIN if item["slot"] == "body" else full.CLOTH)
        grid |= own
        cloth = own & full.CLOTH != 0
        clothes[cloth] |= np.uint32(bits)
        armour[cloth] |= full.ARMOUR.get(item["slot"], 0)
    skin = wrapped(grid)
    grid &= ~np.uint8(full.SKIN)
    grid[skin] |= full.SKIN
    counts = [int(np.count_nonzero(grid & 1 << k)) for k in range(6)]
    if not all(counts):
        raise ValueError(f"{path} has an empty layer: {counts}")
    seal = hashlib.sha256(raw).digest(), height, spread
    cells = np.flatnonzero(clothes).astype("<u4")
    fields = {
        "anatomy.hga": (b"HGA1", grid),
        "clothes.hga": (b"HGC1", np.column_stack((cells, clothes.ravel()[cells]))),
    }
    if armour.any():
        fields["armour.hga"] = b"HGW1", over(armour, skin)
    for name, (kind, field) in fields.items():
        out = path.with_name(name)
        # Bodies share their files by hard links, and each needs its own seal.
        out.unlink(missing_ok=True)
        full.write(out, kind, seal, field)
    return counts


def over(armour, skin):
    """Each place in him and on him has the pieces that lie over the skin next
    to it, looked for as far as a skirt of mail can hang from the thigh."""
    near = [ndimage.distance_transform_edt(armour & bit == 0) * full.STEP < full.REACH / 2
            for bit in full.ARMOUR.values()]
    on = np.zeros(full.SHAPE, np.uint8)
    for bit, lies in zip(full.ARMOUR.values(), near):
        if (armour & bit).any():
            on[lies & skin] |= bit
    nearest = ndimage.distance_transform_edt(~skin, return_distances=False, return_indices=True)
    return armour | on[tuple(nearest)]


def _one(job):
    path, inner = job
    start = time.perf_counter()
    return path, bake(path, points(None, inner)), time.perf_counter() - start


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("folder", type=Path, help="full registered bake, with all chunks unpacked")
    opts.add_argument("residents", nargs="+", type=Path)
    opts.add_argument("--keep", type=Path, required=True, help="where the points of the full body are kept")
    opts.add_argument("--jobs", type=int, default=6)
    args = opts.parse_args()
    points(args.folder, args.keep)
    with ProcessPoolExecutor(args.jobs) as pool:
        for path, counts, took in pool.map(_one, [(it, args.keep) for it in args.residents]):
            print(f"{path.parent.name}: {counts} in {took:.1f} s", flush=True)


if __name__ == "__main__":
    main()
