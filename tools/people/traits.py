"""The traits in which the heads of men differ, as shifts on the map of the skin.

python tools/people/traits.py DATA WOMAN

The heads of the generator are cousins: the same eyes, the same nose, the same
mouth. MakeHuman (CC0, see README.md) has single shapes for a hump on the nose, a
long chin, a round head and so on. makehuman.py knows which place of its mesh
belongs to each place of our map, so each of those shapes becomes a shift of our
skin. Only what is broad in them is kept, for that mesh has faces 5 mm wide. The
lids, the lips and all that is fine stay those of an undamaged head.

DATA is the folder `data` of MakeHuman or of its add-on for Blender, and WOMAN a
light woman whose head is not covered, as for makehuman.py. The tool writes
traits.npz. men.py draws a person from it.
"""

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter
from skull import ramp

TABLE = Path(__file__).with_name("traits.npz")
UNIT = 0.05  # millimetres for one step of the table
MOST = 11.0  # millimetres that a place goes at most
FAR = 6.5  # and by one trait
WIDER = 3.5  # and outward
ROWS, COLUMNS = np.arange(60.0, 949.0, 6.0), np.arange(-504.0, 505.0, 6.0)  # as in heads.py

#: Every trait goes from one end to the other: what it is at -1 and at 1.
TRAITS = {
    "head": ("head/head-oval", "head/head-round"),
    "square": ("head/head-diamond", "head/head-square"),
    "long": ("head/head-scale-vert-decr", "head/head-scale-vert-incr"),
    "broad": ("head/head-scale-horiz-decr", "head/head-scale-horiz-incr"),
    "wedge": ("head/head-triangular", "head/head-invertedtriangular"),
    "fat": ("head/head-fat-decr", "head/head-fat-incr"),
    "forehead": ("forehead/forehead-trans-backward", "forehead/forehead-trans-forward"),
    "temples": ("forehead/forehead-temple-decr", "forehead/forehead-temple-incr"),
    "brow": ("eyebrows/eyebrows-trans-backward", "eyebrows/eyebrows-trans-forward"),
    "brow-high": ("eyebrows/eyebrows-trans-down", "eyebrows/eyebrows-trans-up"),
    "brow-angle": ("eyebrows/eyebrows-angle-down", "eyebrows/eyebrows-angle-up"),
    "cheekbones": ("cheek/cheek-bones-decr", "cheek/cheek-bones-incr"),
    "cheeks": ("cheek/cheek-volume-decr", "cheek/cheek-volume-incr"),
    "nose-long": ("nose/nose-scale-vert-decr", "nose/nose-scale-vert-incr"),
    "nose-wide": ("nose/nose-scale-horiz-decr", "nose/nose-scale-horiz-incr"),
    "nose-deep": ("nose/nose-scale-depth-decr", "nose/nose-scale-depth-incr"),
    "hump": ("nose/nose-hump-decr", "nose/nose-hump-incr"),
    "bow": ("nose/nose-curve-concave", "nose/nose-curve-convex"),
    "tip": ("nose/nose-point-down", "nose/nose-point-up"),
    "tip-wide": ("nose/nose-point-width-decr", "nose/nose-point-width-incr"),
    "mouth-wide": ("mouth/mouth-scale-horiz-decr", "mouth/mouth-scale-horiz-incr"),
    "mouth-high": ("mouth/mouth-trans-down", "mouth/mouth-trans-up"),
    "mouth-out": ("mouth/mouth-trans-backward", "mouth/mouth-trans-forward"),
    "lower-lip": ("mouth/mouth-lowerlip-volume-decr", "mouth/mouth-lowerlip-volume-incr"),
    "upper-lip": ("mouth/mouth-upperlip-volume-decr", "mouth/mouth-upperlip-volume-incr"),
    "chin-long": ("chin/chin-height-decr", "chin/chin-height-incr"),
    "chin-out": ("chin/chin-prominent-decr", "chin/chin-prominent-incr"),
    "chin-wide": ("chin/chin-width-decr", "chin/chin-width-incr"),
    "jaw": ("chin/chin-bones-decr", "chin/chin-bones-incr"),
    "jowls": ("chin/chin-jaw-drop-decr", "chin/chin-jaw-drop-incr"),
}


@lru_cache
def moves():
    """The shifts of every trait at -1 and at 1."""
    with np.load(TABLE) as f:
        table = np.cumsum(f["moves"], axis=2, dtype="<i2") * np.float32(UNIT)
        names = f["names"].tolist()
    # Some shapes of the other mesh are caricatures. In the face none goes farther
    # than FAR at its end.
    row, side = ROWS, abs(COLUMNS)
    front = np.linalg.norm(table, axis=-1)[:, (row > 210) & (row < 700)][:, :, side < 300].max((1, 2))
    table *= np.minimum(1.0, FAR / np.maximum(front, 1e-6))[:, None, None, None]
    return {name: (table[2 * i], table[2 * i + 1]) for i, name in enumerate(names)}


def shift(traits):
    """Millimetres at each place of the grid of heads.py for these shares of the traits."""
    by = np.zeros((len(ROWS), len(COLUMNS), 3))
    for name, much in traits.items():
        by += abs(much) * moves()[name][int(much > 0)]
    # The eyes are where they are for everybody, so the whole must not wander.
    row, column = abs(ROWS - 508).argmin(), [abs(COLUMNS - k).argmin() for k in (-150, 150)]
    by -= by[row - 2 : row + 3][:, column].mean((0, 1)) * (0, 1, 1)
    # Cheeks that grow far out round eyes that stay look blown up.
    side = np.sign(COLUMNS)
    out = by[..., 0] * side
    by[..., 0] = side * np.where(out > 0, WIDER * np.tanh(out / WIDER), out)
    far = np.linalg.norm(by, axis=-1, keepdims=True)
    by *= MOST * np.tanh(far / MOST) / np.maximum(far, 1e-6)
    return by * (ramp(840, 740, ROWS) * ramp(60, 180, ROWS))[:, None, None]


def unlike(a, b):
    """How the form of a differs from that of b, when b was brought to its size and
    place by the skin of the face."""
    row, side = np.meshgrid(ROWS, abs(COLUMNS), indexing="ij")
    face = (row > 215) & (row < 700) & (side < 300) & np.isfinite(a[..., 0]) & np.isfinite(b[..., 0])
    p, q = a[face], b[face]
    size = ((p - p.mean(0)) * (q - q.mean(0))).sum() / ((q - q.mean(0)) ** 2).sum()
    return a - ((b - q.mean(0)) * size + p.mean(0))


@lru_cache
def sex():
    """What is in the form of a grown woman and not in that of a grown man of the same
    kind and size, on the grid of heads.py."""
    with np.load(TABLE) as f:
        return np.cumsum(f["moves"][-1], axis=1, dtype="<i2") * UNIT


def even(grid):
    """Alike on both sides, broad, and without a gap."""
    gone = distance_transform_edt(np.isnan(grid[..., 0]), return_indices=True)[1]
    grid = grid[gone[0], gone[1]]
    grid = (grid + grid[:, ::-1] * [-1.0, 1.0, 1.0]) / 2
    return gaussian_filter(grid, (1.6, 1.6, 0), mode="nearest")


def main(data, woman):
    import makehuman

    shapes = makehuman.Shapes(data)
    match = makehuman.Match(shapes, woman)
    corner = match.t[match.face]
    out = []
    for name, ends in TRAITS.items():
        for end in ends:
            move = shapes.single(end)
            move = 100.0 * makehuman.SCALE * np.column_stack((move[:, 0], -move[:, 2], move[:, 1]))
            far = (match.share[..., None] * (match.fine @ move)[corner]).sum(1)
            out.append(even(match.grid(far)))
        print(f"{name}: {np.linalg.norm(out[-2], axis=-1).max():.1f} and {np.linalg.norm(out[-1], axis=-1).max():.1f} mm", flush=True)
    hers, his = ((match.share[..., None] * (match.fine @ shapes.placed(k))[corner]).sum(1) for k in (shapes.woman(), shapes.man()))
    out.append(even(match.grid(makehuman.SCALE * unlike(match.grid(hers), match.grid(his))[match.ok])))
    print(f"a woman and not a man: {np.linalg.norm(out[-1], axis=-1).max():.1f} mm", flush=True)
    table = np.round(np.stack(out) / UNIT)
    if abs(table).max() > 32_000:
        raise ValueError("a trait reaches beyond the table")
    table = np.diff(table.astype("<i2"), axis=2, prepend=np.zeros_like(table[:, :, :1], "<i2"))
    np.savez_compressed(TABLE, names=list(TRAITS), moves=table)


if __name__ == "__main__":
    main(*sys.argv[1:])
