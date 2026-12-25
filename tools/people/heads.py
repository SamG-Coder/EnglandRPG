"""Gives a light woman a head of her own, mixed from real ones.

python tools/people/heads.py FOLDER NAME AGE [FULL]

Nothing is stretched by its height here. The generator maps the skin of every
head in the same way (`face.py`), so heads can be averaged and mixed place by
place. `heads.npz` holds the mean head of a young and of an old woman, and the
principal parts in which fifteen men of the generator differ from their mean.
What makes a man of a woman is taken out of those parts, for it is no trait of
her own. Each woman gets her share of each part by her name, and no two get
nearly the same. A stout woman gets a share of the full cheeks of the stoutest
of those men, and a thin one the opposite. The young stay nearer to the mean, for that is what makes a
face look even, and with the years the mean goes over into the old one.
"""

import json
import sys
import zlib
from pathlib import Path

import face
import numpy as np
from scipy.interpolate import LinearNDInterpolator, griddata
from scipy.ndimage import gaussian_filter
from skull import ramp

TABLE = Path(__file__).with_name("heads.npz")
SHAPE = len(face.ROWS), len(face.COLUMNS), 3
AT = np.stack(np.meshgrid(face.ROWS, face.COLUMNS, indexing="ij"), axis=-1).astype("f8")
PARTS = 10
#: Shares of each part, in standard deviations, for the young and for the old.
WIDE = 1.35, 1.8
#: No place of her head lies farther from the mean than this, in millimetres.
MOST = 6.5, 9.0
YOUNG, OLD = 32.0, 66.0
TRIES = 300


def mirrored(head):
    """The head seen in a mirror."""
    return head[..., ::-1, :] * np.array([-1.0, 1.0, 1.0])


def even(head, own=0.0):
    """Left and right alike, up to a share of what they differ."""
    return head + 0.5 * (1.0 - own) * (mirrored(head) - head)


def sampled(rows, columns, p):
    """The head at the places of the grid, and where it has none of its own."""
    grid = LinearNDInterpolator(np.column_stack((rows, columns)), p)(AT.reshape(-1, 2)).reshape(SHAPE)
    return grid, np.isnan(grid[..., 0])


def filled(change, gone):
    """What is known goes on into the places that a cloth has cut away."""
    if gone.any():
        change = change.copy()
        change[gone] = griddata(AT[~gone], change[~gone], AT[gone], "nearest")
        soft = np.stack([gaussian_filter(change[..., i], 1.5) for i in range(3)], axis=-1)
        change[gone] = soft[gone]
    return change


def fitted(folder):
    """The head of a light person on the grid, in millimetres over the sole of
    the first resident."""
    folder = Path(folder)
    person = json.loads((folder / "resident.json").read_text())
    item = next(item for item in person["items"] if item["asset"] == "body-near")
    _, v, t = face.corners(folder, item)
    own = face.on_map(v, item, t)
    p = 1000.0 * (v[own, :3].astype("f8") - [0.0, 0.0, person["motion"].get("stature", 0.0)])
    return sampled(v[own, 13] * face.HEIGHT, v[own, 12] * face.SIDE - face.SIDE // 2, p)


def years(age):
    """How far she is on the way from the young head to the old one."""
    return float(ramp(YOUNG, OLD, np.array(float(age))))


def shares(people):
    """What each of these women, name and age, has of every part."""
    done = {}
    for name, age in people:
        rng = np.random.default_rng(zlib.crc32(("head " + name).encode()))
        wide = np.interp(years(age), (0.0, 1.0), WIDE)
        some = rng.normal(0.0, 0.75 * wide, (TRIES, PARTS)).clip(-wide, wide)
        others = np.array(list(done.values())).reshape(-1, PARTS)
        away = np.linalg.norm(some[:, None] - others[None], axis=2).min(1, initial=9.0)
        done[name] = some[away.argmax()]
    return done


def mixed(share, age, full=0.0, table=None):
    """Her head on the grid. `full` is 1 for one as stout as the stoutest man."""
    table = table or np.load(TABLE)
    t = years(age)
    mean = (1.0 - t) * table["young"].astype("f8") + t * table["old"]
    own = np.tensordot(share, table["parts"].astype("f8"), 1) + full * table["stout"].astype("f8")
    size, most = np.linalg.norm(own, axis=-1, keepdims=True), np.interp(t, (0.0, 1.0), MOST)
    return mean + own * most * np.tanh(size / most) / np.maximum(size, 1e-6)


def give(folder, head):
    """Bring the light woman in this folder to that head."""
    now, gone = fitted(folder)
    by = face.change(folder, filled(head - now, gone))
    return f"the skin moves {by.mean():.1f} mm, at most {by.max():.1f}"


def make(men, women, stout):
    """The table from the light men in a folder and from the women on the grid.
    `stout` is the chart of the stoutest man."""
    charts = {}
    for folder in sorted(Path(men).iterdir()):
        person = json.loads((folder / "resident.json").read_text())
        chart = next(item["swatch"] for item in person["items"] if item["slot"] == "body")
        if chart not in charts:
            charts[chart] = fitted(folder)
    middle = np.nanmedian([head for head, _ in charts.values()], axis=0)
    middle = filled(middle, np.isnan(middle[..., 0]))
    heads = np.array([middle + filled(head - middle, gone) for head, gone in charts.values()])
    man = even(heads.mean(0))
    young, old = (even(np.array(women[k]).mean(0)) for k in ("young", "old"))
    apart = even(heads - man, 0.2).reshape(len(heads), -1)
    male = (man - 0.5 * (young + old)).ravel()
    male /= np.linalg.norm(male)
    apart -= np.outer(apart @ male, male)
    full = apart[list(charts).index(stout)].copy()
    apart -= np.outer(apart @ full, full) / (full @ full)
    _, size, parts = np.linalg.svd(apart - apart.mean(0), full_matrices=False)
    parts = parts[:PARTS] * size[:PARTS, None] / np.sqrt(len(heads) - 1)
    return dict(young=young, old=old, parts=parts.reshape(-1, *SHAPE), stout=full.reshape(SHAPE))


def main(folder, name, age, full=0.0):
    share = shares([(name, float(age))])[name]
    print(f"{name}: {give(folder, mixed(share, float(age), float(full)))}")


if __name__ == "__main__":
    main(*sys.argv[1:])
