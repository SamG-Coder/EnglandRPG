"""Mixes a face for everybody in the crowd from the heads that were fitted.

python tools/people/mix.py LIGHT_FOLDERS [NAME ...]

Several people share one body, and nobody should meet his double. Stretching a
head makes lips and cheeks that no man has. So whoever shares a head gets a
mixture of all fitted heads here: the ways in which they differ most, each
within the range that they have themselves. That is always a face between real
ones. The result goes to `faces.npz`, and `crowd.py` gives it to them. With
names only those get a face, and all others keep theirs.

`seen.npz` holds for each name what a comparison with pictures of living men
says about the shape. An image generator made them after portraits from the
game, so they are a second opinion and no evidence. What they say of all men
counts whole, what they say of one man counts half.
"""

import json
import sys
import zlib
from pathlib import Path

import numpy as np
from face import COLUMNS, ROWS, TABLE, corners, on_map
from mouth import CORNER, LINE
from scipy.interpolate import LinearNDInterpolator, griddata
from scipy.ndimage import gaussian_filter
from skull import ramp

WAYS = 10  # in which heads differ, the greatest first
OWN = 0.45  # share of the head that belongs to his body
RANGE = 1.7  # standard deviations
MOST = 8.0  # millimetres
#: Breadth of a mouth in millimetres. Men of 20 to 30 have 51.1, SD 4.8 (PMC6714104).
MOUTH = 52.5, 2.8
SEEN = Path(__file__).with_name("seen.npz")
HALF = 0.5  # of what the comparison says of one man alone
FARTHEST = 3.5  # millimetres that the comparison moves a place

#: Under the chin and at the ears one place of the map lies on a fold on one
#: head and beside it on the next. There the mixture is a softer one.
EDGE = np.maximum(ramp(270, 200, ROWS)[:, None], ramp(340, 420, np.abs(COLUMNS))[None])[..., None]


def grid(folder):
    """Millimetres of the head in this folder at each place of the table."""

    man = json.loads((folder / "resident.json").read_text())
    item = next(i for i in man["items"] if i["asset"] == "body-near")
    _, v, t = corners(folder, item)
    own = on_map(v, item, t)
    p = v[own, :3].astype("f8") - [0.0, 0.0, man["motion"].get("stature", 0.0)]
    rows, columns = np.meshgrid(ROWS, COLUMNS, indexing="ij")
    at = LinearNDInterpolator(np.column_stack((v[own, 13] * 8192, v[own, 12] * 1024 - 512)), p)
    return 1000.0 * at(rows, columns), item["swatch"]


def whole(heads):
    """Heads without gaps: where a coif or the end of the skin leaves one, the others fill it."""
    rows, columns = np.meshgrid(ROWS, COLUMNS, indexing="ij")
    place = np.stack((rows, columns), -1).astype(float)

    def filled(a, bad):
        return griddata(place[~bad], a[~bad], place[bad], "nearest")

    with np.errstate(all="ignore"):
        middle = np.nanmedian(heads, 0)
    bad = np.isnan(middle[..., 0])
    middle[bad] = filled(middle, bad)
    out = []
    for head in heads:
        bad = np.isnan(head[..., 0])
        off = np.where(bad[..., None], 0.0, np.clip(head - middle, -9.0, 9.0))
        if bad.any():
            off[bad] = filled(off, bad)
            off = np.where(bad[..., None], gaussian_filter(off, (1.5, 1.5, 0)), off)
        out.append(middle + off)
    return np.stack(out)


def breadth(head):
    """Between the corners of the mouth."""
    row, column = abs(ROWS - LINE).argmin(), abs(COLUMNS - CORNER).argmin()
    return head[row, column, 0] - head[row, len(COLUMNS) - 1 - column, 0]


def narrower(mm):
    """Both corners of the mouth this much nearer to the middle, and the cheeks after them."""
    side = np.abs(COLUMNS)
    across = np.where(side <= CORNER, side / CORNER, 0.5 + 0.5 * np.cos(np.pi * np.clip((side - CORNER) / 200, 0, 1)))
    down = np.exp(-(((ROWS - LINE) / 62.0) ** 2))
    out = np.zeros((len(ROWS), len(COLUMNS), 3))
    out[..., 0] = -mm * np.outer(down, across * np.sign(COLUMNS))
    return out


def mixed(people, heads, charts):
    """Millimetres for each name. `heads` has the grid of each body, `charts` the map that it wears."""
    names = list(heads)
    every = dict(zip(names, whole(np.stack([heads[n] for n in names])), strict=True))
    first = {charts[n]: every[n] for n in reversed(names)}
    unlike = np.stack(list(first.values()))
    middle = unlike.mean(0)
    _, size, ways = np.linalg.svd((unlike - middle).reshape(len(unlike), -1), full_matrices=False)
    ways = ways[:WAYS] * size[:WAYS, None] / np.sqrt(len(unlike) - 1)
    back = np.linalg.pinv(ways)
    ends = (ramp(840, 740, ROWS) * ramp(60, 180, ROWS))[:, None, None]
    met, out = {}, {}
    for person in people:
        rng = np.random.default_rng(zlib.crc32(person.name.encode()))
        want = MOUTH[0] + rng.uniform(-MOUTH[1], MOUTH[1])
        head = every[person.body]
        mine = (head - middle).ravel() @ back
        others = met.setdefault(charts[person.body], [])
        by = np.zeros_like(head)
        if not person.own:
            tries = np.clip(OWN * mine + rng.normal(0.0, 1.0, (300, len(mine))), -RANGE, RANGE)
            near = [min((np.linalg.norm(t - o) for o in others), default=0.0) for t in tries]
            chosen = tries[int(np.argmax(near))]
            by = ((chosen - mine) @ ways).reshape(head.shape)
            by = gaussian_filter(by, (0.8, 0.8, 0)) * (1.0 - EDGE) + gaussian_filter(by, (2.6, 1.8, 0)) * EDGE
            # Both sides alike, or a jaw would sit askew.
            by = 0.5 * (by + by[:, ::-1] * [-1.0, 1.0, 1.0])
            far = np.linalg.norm(by, axis=-1, keepdims=True)
            by *= MOST * np.tanh(far / MOST) / np.maximum(far, 1e-6) * ends
            mine = chosen
        others.append(mine)
        out[person.name] = by + narrower((breadth(head + by) - want) / 2)
    return out


def advised(seen):
    """Millimetres for each name by the comparison, and for a name that it does not have."""
    soft = lambda a, by: gaussian_filter(a, (by, by, 0), mode="nearest")
    common = soft(np.median(np.stack(list(seen.values())), 0).astype(float), 0.7)
    side = np.abs(COLUMNS)
    near = (ramp(150, 215, ROWS) * ramp(720, 620, ROWS))[:, None] * ramp(460, 380, side)[None]

    def of(name):
        by = common + HALF * soft(seen[name] - common, 0.9) if name in seen else common
        far = np.linalg.norm(by, axis=-1, keepdims=True)
        return by * np.minimum(1.0, FARTHEST / np.maximum(far, 1e-9)) * near[..., None]

    return of


def main(lights, *names):
    from crowd import PEOPLE

    lights, heads, charts = Path(lights), {}, {}
    for name in sorted({p.body for p in PEOPLE}):
        heads[name], charts[name] = grid(lights / name)
    faces = mixed(PEOPLE, heads, charts)
    with np.load(SEEN) as seen:
        more = advised(dict(seen))
    faces = {name: by + more(name) for name, by in faces.items()}
    if names:
        with np.load(TABLE) as old:
            faces = dict(old) | {name: faces[name] for name in names}
    np.savez_compressed(TABLE, **{k: v.astype("f2") for k, v in faces.items()})
    print(f"{len(faces)} faces from {len(set(charts.values()))} heads")


if __name__ == "__main__":
    main(*sys.argv[1:])
