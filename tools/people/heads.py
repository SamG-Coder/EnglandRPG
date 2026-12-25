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
import tresses
import tuck
from scipy.interpolate import LinearNDInterpolator, griddata
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from skull import ramp

TABLE = Path(__file__).with_name("heads.npz")
SHAPE = len(face.ROWS), len(face.COLUMNS), 3
AT = np.stack(np.meshgrid(face.ROWS, face.COLUMNS, indexing="ij"), axis=-1).astype("f8")
#: A finer grid for the small shapes of lips and nose.
FINE = np.stack(np.meshgrid(np.arange(60, 901, 8), np.arange(-480, 481, 8), indexing="ij"), axis=-1).astype("f8")
PARTS = 10
#: Shares of each part, in standard deviations, for the young and for the old.
WIDE = 1.35, 1.8
#: No place of her head lies farther from the mean than this, in millimetres.
MOST = 6.5, 9.0
YOUNG, OLD = 32.0, 66.0
TRIES = 300
#: Row and column of the map where the generator folds the skin of the brow over
#: itself on both sides, and millimetres of a step there.
FOLD, STEP = (683.0, 212.0), (0.345, 0.52)
#: A corner of the skin times this is its colour under the map.
NEUTRAL = 0.503
#: The scalp is a little darker than the hair on it, and this much of its colour.
SHADE, TINT = 0.75, 0.9
UNDER = 234, 192  # rows of the map between the front of the chin and its underside


def mirrored(head):
    """The head seen in a mirror."""
    return head[..., ::-1, :] * np.array([-1.0, 1.0, 1.0])


def even(head, own=0.0):
    """Left and right alike, up to a share of what they differ."""
    return head + 0.5 * (1.0 - own) * (mirrored(head) - head)


def filled(change, gone):
    """What is known goes on into the places that a cloth has cut away."""
    if gone.any():
        change = change.copy()
        change[gone] = griddata(AT[~gone], change[~gone], AT[gone], "nearest")
        soft = np.stack([gaussian_filter(change[..., i], 1.5) for i in range(3)], axis=-1)
        change[gone] = soft[gone]
    return change


def calm(change):
    """Without small bumps below the edge of the jaw. The skin turns inwards
    there between two places of the grid, on each head at another row."""
    soft = np.stack([gaussian_filter(change[..., i], (1.6, 1.4), mode="nearest") for i in range(3)], axis=-1)
    return change + ramp(*UNDER, face.ROWS)[:, None, None] * (soft - change)


def small(grid, fine):
    """What the fine grid of a head shows beyond the coarse one."""
    r, c = FINE.reshape(-1, 2).T
    return fine - face.field(grid)(r, c).reshape(fine.shape)


def features():
    """Where the small shapes count: from the chin to the bridge of the nose."""
    r, c = FINE[..., 0], np.abs(FINE[..., 1])
    return (ramp(200, 232, r) * ramp(520, 470, r) * ramp(220, 170, c))[..., None]


def fitted(folder):
    """The head of a light person on both grids, in millimetres over the sole of
    the first resident, and where it has no place of its own."""
    folder = Path(folder)
    person = json.loads((folder / "resident.json").read_text())
    item = next(item for item in person["items"] if item["asset"] == "body-near")
    _, v, t = face.corners(folder, item)
    own = face.on_map(v, item, t)
    p = 1000.0 * (v[own, :3].astype("f8") - [0.0, 0.0, person["motion"].get("stature", 0.0)])
    at = LinearNDInterpolator(np.column_stack((v[own, 13] * face.HEIGHT, v[own, 12] * face.SIDE - face.SIDE // 2)), p)
    grid, fine = at(AT), at(FINE)
    return grid, fine, np.isnan(grid[..., 0])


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


def unfolded(v, own):
    """The brow without the small fold that the generator leaves on both sides."""
    r, c = v[:, 13] * face.HEIGHT, v[:, 12] * face.SIDE - face.SIDE // 2
    out = v.copy()
    for side in (-1, 1):
        a, b = (r - FOLD[0]) * STEP[0], (c - side * FOLD[1]) * STEP[1]
        away = np.where(own, np.hypot(a, b), 99.0)
        inside, around = np.flatnonzero(away < 8.0), np.flatnonzero((away > 5.0) & (away < 15.0))
        if len(around) < 12 or not len(inside):
            continue
        terms = np.column_stack((np.ones(len(v)), a, b, a * a, a * b, b * b))
        flat = np.linalg.lstsq(terms[around], v[around][:, [0, 1, 2, 4, 5, 6]].astype("f8"), rcond=None)[0]
        new = terms[inside] @ flat
        new[:, 3:] /= np.linalg.norm(new[:, 3:], axis=1, keepdims=True)
        share = ramp(8.0, 5.0, away[inside])[:, None]
        old = v[inside][:, [0, 1, 2, 4, 5, 6]]
        out[np.ix_(inside, [0, 1, 2, 4, 5, 6])] = old + share * (new - old)
    return out


def unfold(folder):
    for item in json.loads((Path(folder) / "resident.json").read_text())["items"]:
        if item["slot"] == "body":
            _, v, t = face.corners(Path(folder), item)
            tuck.stored(Path(folder), item, unfolded(v, face.on_map(v, item, t)), t)


def give(folder, head):
    """Bring the light woman in this folder to that head. The small shapes of
    lips and nose come from the mean of the real heads."""
    unfold(folder)
    now, fine, gone = fitted(folder)
    broad = calm(filled(head - now, gone))
    r, c = FINE.reshape(-1, 2).T
    own = features()
    with np.load(TABLE) as table:
        less = np.nan_to_num(table["small"] - small(filled(now, gone), fine))
    by = face.change(folder, face.field(broad)(r, c).reshape(FINE.shape[:2] + (3,)) + own * less, False)
    return f"the skin moves {by.mean():.1f} mm, at most {by.max():.1f}"

def scalp(v, skin, hair):
    """The body with the scalp in the colour of the long hair that grows from it.
    `skin` and `hair` are the faces of both, as they lie in the file."""
    first = hair[::6, 0]
    begins = np.r_[True, first[1:] != first[:-1] + 3]
    ends = np.r_[np.flatnonzero(begins)[1:], len(first)] - 1
    root, tip = first[begins], first[ends] + 3
    grown = np.linalg.norm(v[root, :3] - v[tip, :3], axis=1) > 0.4 * tresses.CAP
    if grown.sum() < 100:
        return v
    roots = v[root[grown], :3].astype("f8")
    tree = cKDTree(roots)
    apart = np.median(tree.query(roots, 7)[0][:, -1])
    own = np.unique(skin)
    near = tree.query(v[own, :3], 6)[0][:, -1]
    share = np.clip((2.6 * apart - near) / (1.4 * apart), 0, 1)
    share = TINT * (share * share * (3 - 2 * share))[:, None]
    colour = SHADE * np.median(v[root[grown], 8:11], axis=0) / NEUTRAL
    v = v.copy()
    v[own, 8:11] += share * (colour - v[own, 8:11])
    return v


def make(men, women, stout):
    """The table from the light men in a folder and from the women on the grid.
    `stout` is the chart of the stoutest man."""
    charts = {}
    for folder in sorted(Path(men).iterdir()):
        person = json.loads((folder / "resident.json").read_text())
        chart = next(item["swatch"] for item in person["items"] if item["slot"] == "body")
        if chart not in charts:
            charts[chart] = fitted(folder)
    tiny = [np.nan_to_num(small(filled(head, gone), fine)) for head, fine, gone in charts.values()]
    middle = np.nanmedian([head for head, _, _ in charts.values()], axis=0)
    middle = filled(middle, np.isnan(middle[..., 0]))
    heads = np.array([middle + filled(head - middle, gone) for head, _, gone in charts.values()])
    man = even(heads.mean(0))
    tiny = even(np.mean(tiny, 0)) * features()
    young, old = (even(np.array(women[k]).mean(0)) for k in ("young", "old"))
    apart = even(heads - man, 0.2).reshape(len(heads), -1)
    male = (man - 0.5 * (young + old)).ravel()
    male /= np.linalg.norm(male)
    apart -= np.outer(apart @ male, male)
    full = apart[list(charts).index(stout)].copy()
    apart -= np.outer(apart @ full, full) / (full @ full)
    _, size, parts = np.linalg.svd(apart - apart.mean(0), full_matrices=False)
    parts = parts[:PARTS] * size[:PARTS, None] / np.sqrt(len(heads) - 1)
    return dict(young=young, old=old, parts=parts.reshape(-1, *SHAPE), stout=full.reshape(SHAPE), small=tiny)


def main(folder, name, age, full=0.0):
    share = shares([(name, float(age))])[name]
    print(f"{name}: {give(folder, mixed(share, float(age), float(full)))}")


if __name__ == "__main__":
    main(*sys.argv[1:])
