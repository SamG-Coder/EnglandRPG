"""The head that all others are held against, and from which those of the women start.

For men it is the average of the undamaged heads of the generator. They are all men, so
for women it is the average of all casts of casts.py, with a quarter of the men in it for
the forms that MakeHuman is too plain for. Then the landmarks are brought to the means
that anthropometry.py knows for grown women, or for men, and the skin between them goes
along smoothly. Nobody looks like this average.
What sets one woman apart from another is added to it: how her cast in heads.npz
differs from the average of all casts. In the quarter of the men, the change
from a man to a woman is that between the grown man and the grown woman of MakeHuman.

The heads of the generator are not in the repository, therefore the average is made
anew from their folder. Lengths are millimetres on the Village axes.
"""

import json
from functools import lru_cache
from pathlib import Path

import anthropometry
import casts
import heads
import makehuman
import numpy as np
import traits
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import gaussian_filter
from scipy.optimize import least_squares
from skull import ramp

EYES = np.array([(x, -95.0, 1600.0) for x in (-43.7, -19.7, 19.7, 43.7)])  # as every head has them
FEW = 6  # so many heads must know a place
OWN = 4.0  # millimetres by which a face differs from the average at most
MEN = 0.25  # of the average comes from the men. More of them made women look like men
LIPS = 0.6  # spreads. Beyond that lips look blown up from the side
#: Landmarks that the skin follows.
USED = "g", "n", "prn", "sn", "ls", "sto", "li", "sl", "pg", "me", "ch", "al", "zy", "go"
FACES = "root", "base", "profile", "whole", "fold", "upper", "lower", "tip"


def mean(many):
    """The average of grids, the same on both sides."""
    many = np.stack(many)
    known = np.isfinite(many)
    out = np.where(known.sum(0) >= min(FEW, len(many)), np.where(known, many, 0.0).sum(0) / np.maximum(known.sum(0), 1), np.nan)
    return (out + out[:, ::-1] * [-1.0, 1.0, 1.0]) / 2


def grids(light):
    """One grid for each different head of the generator."""
    seen, out = set(), []
    for folder in sorted(Path(light).iterdir()):
        man = json.loads((folder / "resident.json").read_text())
        chart = next(i for i in man["items"] if i["slot"] == "body")["swatch"]
        if chart not in seen:
            seen.add(chart)
            out.append(heads.on_grid(heads.woman(folder)[1][0]))
    return out


class Bare:
    """A head from a grid of the map, as far as anthropometry.landmarks looks at it."""

    def __init__(self, grid):
        ok = np.isfinite(grid[..., 0])
        index = np.full(ok.size, -1)
        index[ok.ravel()] = np.arange(ok.sum())
        cells = np.arange(ok.size).reshape(ok.shape)
        cells = np.stack((cells[:-1, :-1], cells[:-1, 1:], cells[1:, 1:], cells[1:, :-1]), -1).reshape(-1, 4)
        cells = cells[ok.ravel()[cells].all(1)]
        t = index[np.concatenate((cells[:, :3], cells[:, [0, 2, 3]]))]
        # A cell that is drawn far apart lies over a gap in the map.
        self.skin = t[np.ptp(grid[ok][t], axis=1).max(1) < 14.0]
        rows, columns = np.meshgrid(heads.ROWS, heads.COLUMNS, indexing="ij")
        self.places = rows[ok], columns[ok]
        self.p = np.concatenate((grid[ok], EYES))
        self.mapped = np.arange(len(self.p)) < len(self.p) - 4

    def at(self):
        return self.places

    def turning(self):
        return ~self.mapped


def wanted(m, table):
    """Where the landmarks lie on somebody with these means. What the means leave open
    stays as near as possible to how it is."""
    out = {name: place.copy() for name, place in m.items()}
    k = {name: known.mean for name, known in table.items()}
    out["sn"][2] = m["n"][2] - k["bridge"]
    out["prn"][2] = out["sn"][2] + m["prn"][2] - m["sn"][2]
    out["sto"][2] = out["sn"][2] - k["nose"]
    out["sl"][2] = out["sto"][2] - k["lip"]
    out["me"][2] = out["sn"][2] - k["third"]
    out["pg"][2] = out["me"][2] + k["pad"]
    for lip in ("ls", "li"):
        out[lip][2] = out["sto"][2] + m[lip][2] - m["sto"][2]
    free = [("g", 1), ("prn", 1), ("prn", 2), ("sn", 1), ("ls", 1), ("li", 1), ("sl", 1), ("pg", 1)]
    start = np.array([out[name][axis] for name, axis in free])

    def put(x):
        for (name, axis), value in zip(free, x, strict=True):
            out[name][axis] = value

    def away(x):
        put(x)
        now = anthropometry.measured(out)
        return np.r_[[(now[name] - k[name]) / table[name].sd for name in FACES], (x - start) / 60.0]

    put(least_squares(away, start).x)
    out["sto"][1] += (out["ls"][1] - m["ls"][1] + out["li"][1] - m["li"][1]) / 2
    out["me"][1] += out["pg"][1] - m["pg"][1]
    for name, breadth in (("ch", "mouth"), ("al", "wings"), ("zy", "cheeks"), ("go", "jaw")):
        out[name][0] = k[breadth] / 2
    out["ch"][2] = out["sto"][2]
    out["al"][2] += out["sn"][2] - m["sn"][2]
    out["ch"][1] += out["sto"][1] - m["sto"][1]
    out["al"][1] += out["sn"][1] - m["sn"][1]
    out["go"][2] = out["sto"][2] - 5
    return out


def warp(m, goal, skull=()):
    """A smooth shift in space that brings the landmarks `m` to `goal`. The eyes and the
    neck stay."""
    a, b = [], []
    for name in USED:
        if not (np.isfinite(m[name]).all() and np.isfinite(goal[name]).all()):
            continue  # under a hood
        for side in (1, -1) if m[name][0] else (1,):
            a.append(m[name] * [side, 1, 1])
            b.append(goal[name] * [side, 1, 1])
    for q in ((14, -92, 1600), (31, -104, 1612), (31, -102, 1590), (48, -86, 1600), (45, -40, 1455), (0, -40, 1440)):
        for side in (-1, 1) if q[0] else (1,):
            a.append(np.array(q, float) * [side, 1, 1])
            b.append(a[-1])
    for q, to in skull:
        a.append(q)
        b.append(to)
    return RBFInterpolator(np.array(a), np.array(b) - np.array(a), kernel="thin_plate_spline", smoothing=0.5)


def beside(body, m):
    """How far to the side of the pad of the chin its skin has gone back by 8 mm."""
    q = anthropometry.cut(body.p, body.skin, 2, m["pg"][2])
    q = q[q[:, 1] < m["pg"][1] + 8]
    return float(np.ptp(q[:, 0]) / 2)


def corrected(grid, table):
    """The grid with the landmarks where `wanted` puts them."""
    goal = None
    for _ in range(3):
        # The places found on the new head are not quite those that were asked for.
        body = Bare(grid)
        m = anthropometry.landmarks(body)
        far = beside(body, m)
        if goal is None:
            goal = wanted(m, table)
            # The breadth of the soft chin is not known, but that of the bone is.
            chin = far if table is anthropometry.MEN else far * anthropometry.BONE[0] / anthropometry.BONE[1]
        more = []
        ratio = goal["zy"][0] / m["zy"][0]
        for side in (-1, 1):
            # The skull is as much narrower as the cheekbones.
            for y, z in ((-20, 1640), (30, 1640), (60, 1600), (10, 1680)):
                near = body.p[(abs(body.p[:, 1] - y) < 5) & (abs(body.p[:, 2] - z) < 5) & (body.p[:, 0] * side > 0)]
                if len(near):
                    q = near[np.argmax(abs(near[:, 0]))]
                    more.append((q, q * [ratio, 1, 1]))
            more.append((m["pg"] + [side * far, 8, 0], goal["pg"] + [side * chin, 8, 0]))
        if table is not anthropometry.MEN:
            # No measure of the ridge of her nose was found. It is taken as straight.
            line = anthropometry.cut(body.p, body.skin, 0, 0.4)
            line = line[line[:, 1] < -95]
            for share in (0.3, 0.55):
                z = m["n"][2] + share * (m["prn"][2] - m["n"][2])
                q = np.array((0.0, line[abs(line[:, 2] - z) < 1.0, 1].mean(), z))
                more.append((q, goal["n"] + share * (goal["prn"] - goal["n"])))
        ok = np.isfinite(grid[..., 0])
        grid = grid.copy()
        grid[ok] += warp(m, goal, more)(grid[ok])
    return grid


def within(body, asked, table=anthropometry.WOMEN, most=1.3, lips=LIPS):
    """A smooth shift in space after which no measure of this head is farther from the
    mean than `most` spreads, the lips not farther than `lips`, and none that lies nearer
    is changed. `asked` holds lengths that were drawn for somebody."""
    m = anthropometry.landmarks(body)
    now, goal = anthropometry.measured(m), {}
    for name, known in table.items():
        value, far = asked.get(name, now[name]), known.sd * (lips if name in ("upper", "lower") else most)
        value = value if np.isfinite(value) else known.mean
        goal[name] = anthropometry.Known(float(np.clip(value, known.mean - far, known.mean + far)), known.sd, "")
    move = warp(m, wanted(m, goal))
    return lambda p: p + (ramp(1440, 1482, p[:, 2]) * ramp(40, -10, p[:, 1]))[:, None] * move(p)


def of_front(grid):
    """1 on the front of the head and 0 at the neck, the ears and the crown."""
    row, side = np.meshgrid(heads.ROWS, abs(heads.COLUMNS), indexing="ij")
    return ramp(190, 230, row) * ramp(860, 700, row) * ramp(420, 230, side)


def browed(grid):
    """The casts with their forehead where MakeHuman has it. makehuman.py had set it back."""
    y, z = grid[..., 1], grid[..., 2]
    out = grid.copy()
    out[..., 1] -= makehuman.BROW * ramp(1594, 1616, z) * ramp(-60, -100, y - makehuman.BROW * ramp(1594, 1616, z))
    # The eyes of MakeHuman are larger, and the edge of their lower lids would leave a
    # ring on the cheek.
    row, side = np.meshgrid(heads.ROWS, abs(heads.COLUMNS), indexing="ij")
    share = ramp(405, 435, row) * ramp(520, 500, row) * ramp(62, 88, side) * ramp(262, 230, side)
    return out + share[..., None] * (gaussian_filter(out, (5.0, 3.0, 0), mode="nearest") - out)


@lru_cache
def head(light, men=False):
    """The grid of the measured average from the folder of the light men."""
    grid = mean(grids(light))
    if men:
        return corrected(grid, anthropometry.MEN)
    his = grid + of_front(grid)[..., None] * traits.sex()
    hers = browed(casted()[0])
    return corrected(np.where(np.isfinite(his), MEN * his + (1 - MEN) * hers, hers), anthropometry.WOMEN)


def reference(light, table):
    return Bare(head(str(light), table is anthropometry.MEN))


def of_face(p):
    """1 on the face and 0 on the neck, behind the ears and on the crown, where linen
    and hair lie and nothing was measured."""
    edge = np.interp(p[..., 1], (-112.0, -100.0, -25.0, 10.0), (1478.0, 1480.0, 1512.0, 1530.0))
    return ramp(edge - 9, edge + 1, p[..., 2]) * ramp(12, -12, p[..., 1]) * ramp(1682, 1655, p[..., 2])


@lru_cache
def casted():
    """The average of all casts, without a gap, and where it is replaced."""
    ours = heads.filled(mean([heads.shape(name) for name in casts.CASTS]))
    share = gaussian_filter(np.nan_to_num(of_face(ours)), 1.5, mode="nearest")
    return ours, share[..., None]


def shared(shape, light):
    """The head of a cast with the measured average below what is her own. Of that,
    nothing goes farther than OWN."""
    ours, share = casted()
    own = shape - ours
    far = np.linalg.norm(own, axis=-1, keepdims=True)
    less = OWN * np.tanh(far / OWN) / np.maximum(far, 1e-6)
    return shape + share * (heads.filled(head(light)) + less * own - shape)
