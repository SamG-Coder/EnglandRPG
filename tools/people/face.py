"""Gives a light man the face that belongs to his name.

python tools/people/face.py FOLDER [NAME]

The generator maps the skin of every head in the same way, so a place in the
map is the same place on every face. `faces.npz` holds for each name how far
the skin lies from the fitted head at a grid of such places, in millimetres.
Skin moves by its place. Hair, beard, lids and whatever he wears on his head
follow the skin nearest to them, so nothing comes apart. The eyes stay, because
the game turns them about a fixed point, and below the throat nothing moves.
The lower lids slide a little up over the eyes. The generator leaves them so
low that everybody looks startled.
"""

import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import RectBivariateSpline
from scipy.sparse import coo_array
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from skull import EYE, ramp

TABLE = Path(__file__).with_name("faces.npz")
MAPPED = -3  # skin with a place in the map
SIDE, HEIGHT = 1024, 8192  # of the map before it was made smaller
#: Rows and columns of the grid. Column 0 is the middle of the face.
ROWS, COLUMNS = np.arange(60, 901, 24), np.arange(-480, 481, 24)
LAST = 1024  # the row where the head ends in the map
THROAT = 1.440, 1.482  # metres over the sole of the first resident
BEHIND = -0.095  # the middle of the eyes, metres behind the front
LID = 0.0010  # metres that a lower lid goes up
NEAR = 24  # corners of the skin that carry whatever lies on it
WORN = "body", "coif", "hat", "hood", "veil", "wimple"


def field(table):
    """Millimetres at any row and column, between the places of the grid. A table
    may have more places than the grid, as far from each other everywhere."""
    rows, columns = (np.linspace(k[0], k[-1], n) for k, n in zip((ROWS, COLUMNS), table.shape, strict=False))
    own = [RectBivariateSpline(rows, columns, table[..., i], kx=3, ky=3) for i in range(3)]

    def at(r, c):
        r, c = np.clip(r, ROWS[0], ROWS[-1]), np.clip(c, COLUMNS[0], COLUMNS[-1])
        return np.column_stack([f.ev(r, c) for f in own])

    return at


def share(p):
    """How much of its shift a place takes: nothing at the eyes and below the throat."""
    x, y, z = p.T
    away = np.hypot(np.abs(x) - EYE[0], z - EYE[1])
    lid = ramp(-0.060, -0.080, y) * (1.0 - ramp(0.014, 0.026, away))
    return ramp(*THROAT, z) * (1.0 - lid)


def lids(p):
    """How far lids and lashes go so that the lower lid lies higher. It slides around the eye."""
    x, y, z = p.T
    side, low = np.abs(x) - EYE[0], EYE[1] - z
    out = np.zeros_like(p)
    share = ramp(0.0195, 0.0110, np.abs(side)) * ramp(0.0015, 0.0045, low) * ramp(0.0200, 0.0090, low)
    share *= ramp(BEHIND, BEHIND - 0.006, y)
    angle = share * LID / 0.0155
    back, down = y - BEHIND, -low
    out[:, 1] = back * (np.cos(angle) - 1.0) + down * np.sin(angle)
    out[:, 2] = down * (np.cos(angle) - 1.0) - back * np.sin(angle)
    return out


def corners(folder, item):
    raw = np.fromfile(folder / (item["asset"] + ".bin"), "<u1")
    size = 64 * item["vertices"]
    return raw, raw[:size].view("<f4").reshape(-1, 16), raw[size:].view("<u4").reshape(-1, 3)


def eyes(v, item, t):
    """The corners of what lies between his lids."""
    own, first = np.zeros(len(v), bool), 0
    for part in item["sections"]:
        if part["layer"] == "eyes":
            own[t[first : first + part["triangles"]]] = True
        first += part["triangles"]
    return own


def on_map(v, item, t):
    """The corners of his head that have a place in the map."""
    own, first = np.zeros(len(v), bool), 0
    for part in item["sections"]:
        if part["layer"] == "skin":
            own[t[first : first + part["triangles"]]] = True
        first += part["triangles"]
    return own & (v[:, 14] == MAPPED) & (v[:, 13] * HEIGHT < LAST)


def skin_shift(v, own, stature, table):
    """Places of the skin over the sole of the first resident, and where they go."""
    p = v[own, :3].astype("f8") - [0.0, 0.0, stature]
    move = 0.001 * field(table)(v[own, 13] * HEIGHT, v[own, 12] * SIDE - SIDE // 2)
    return p, move * share(p)[:, None]


def upright(p, t):
    """The normals of the corners, by the areas around them."""
    a, b, c = (p[t[:, i]] for i in range(3))
    flat = np.cross(b - a, c - a)
    out = np.zeros_like(p)
    for i in range(3):
        np.add.at(out, t[:, i], flat)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-15)


def carried(p, tree, move):
    """The shift of the skin nearest to a place."""
    far, who = tree.query(p, NEAR)
    wide = np.maximum(0.6 * far[:, -1:], 0.002)
    weight = np.exp(-0.5 * ((far - far[:, :1]) / wide) ** 2)
    return (move[who] * weight[..., None]).sum(1) / weight.sum(1, keepdims=True)


def joined(p, move, sure):
    """The same shift for all corners that lie in one place, so that no seam opens.
    Those who are sure of theirs tell it to the others."""
    pairs = cKDTree(p).query_pairs(1e-6, output_type="ndarray")
    if not len(pairs):
        return move
    links = coo_array((np.ones(len(pairs)), pairs.T), shape=(len(p), len(p)))
    _, who = connected_components(links, directed=False)
    weight = np.where(sure, 1.0, 1e-9)
    total = np.bincount(who, weight)
    mean = np.column_stack([np.bincount(who, weight * m) / total for m in move.T])
    return mean[who]


def change(folder, table, higher=True):
    """Move the head of the man in this folder, near and far, and his lower lids
    if they are to be `higher`."""
    folder = Path(folder)
    man = json.loads((folder / "resident.json").read_text())
    stature = man["motion"].get("stature", 0.0)
    items = [item for item in man["items"] if item["slot"] in WORN]
    body = next(item for item in items if item["asset"] == "body-near")
    _, v, t = corners(folder, body)
    p, move = skin_shift(v, on_map(v, body, t), stature, table)
    tree = cKDTree(p)
    for item in items:
        raw, v, t = corners(folder, item)
        rows = np.flatnonzero(v[:, 2] - stature > THROAT[0])
        if not len(rows):
            continue
        at = v[rows, :3].astype("f8") - [0.0, 0.0, stature]
        by = carried(at, tree, move) * ramp(*THROAT, at[:, 2])[:, None]
        here = np.zeros(len(rows), bool)
        if item["slot"] == "body":
            own = on_map(v, item, t)
            here = own[rows]
            _, exact = skin_shift(v, own, stature, table)
            by[here] = exact[np.searchsorted(np.flatnonzero(own), rows[here])]
            if higher:
                by += lids(at) * (~eyes(v, item, t)[rows])[:, None]
        by = joined(at, by, here)
        solid = sum(q["triangles"] for q in item["sections"] if q["layer"] != "hair")
        before = v[:, :3].astype("f8")
        after = before.copy()
        after[rows] += by
        turn = upright(after, t[:solid]) - upright(before, t[:solid])
        n = v[:, 4:7] + turn
        size = np.linalg.norm(n, axis=1, keepdims=True)
        kept = (np.abs(turn).max(1) > 1e-6) & (size[:, 0] > 0.3)
        new = v.copy()
        new[:, :3] = after
        new[kept, 4:7] = (n / np.maximum(size, 1e-9))[kept]
        path = folder / (item["asset"] + ".bin")
        # Another man may share this file.
        fresh = path.with_suffix(".fresh")
        with fresh.open("wb") as f:
            new.astype("<f4").tofile(f)
            t.tofile(f)
        os.replace(fresh, path)
    return 1000.0 * np.linalg.norm(move, axis=1)


def main(folder, name=None):
    name = name or Path(folder).name
    with np.load(TABLE) as every:
        if name not in every:
            print(f"{name}: keeps the head that he was fitted with")
            return
        by = change(folder, every[name].astype("f8"))
    print(f"{name}: the skin moves {by.mean():.1f} mm, at most {by.max():.1f}")


if __name__ == "__main__":
    main(*sys.argv[1:])
