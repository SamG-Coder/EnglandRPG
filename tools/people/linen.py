"""Linen on the head of a light woman: a veil, a kerchief and a wimple.

python tools/people/linen.py FOLDER [SEED] [KERCHIEF]

Every piece is cut flat and laid on her by its own weight, with the solver that
hangs the coats. Hands hold the edge that is pinned or tied, the rest falls as
it will: beside the cheeks, down to the shoulders and into folds of its own.
FOLDER holds a light woman (light.py). What she wears on her head there is laid
anew and its files are replaced. With a 1 for KERCHIEF the veil is a small cloth
tied at the nape.

Lengths are millimetres on the Village axes, heights are those of the first
resident and move with the stature. What is known about the pieces stands in
docs/engineering/people/women.md.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from mesh import unit
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter, zoom
from scipy.spatial import cKDTree
from wardrobe import cut, hang
from wardrobe.headwear import MIDDLE, Shell, way
from wardrobe.panels import ramp
from wardrobe.tangle import Tangle

HERE = Path(__file__).resolve().parent
#: Washed linen, a good deal thinner than what a shirt is made of.
FINE = hang.Cloth(0.14, 6e-6, 3.0, 1.6, 2.2)
GAP = 2.6  # from the skin or the wool to the middle of the cloth
THICK = 0.55
HEM = 5.5  # width of the narrow fold along the edges
WEAVE = 0.0205  # of the chart of threads for a millimetre
#: Linen bleached on the grass, bleached less long, and as it came from the loom.
SHADES = {
    "white": (0.72, 0.665, 0.575),
    "cream": (0.70, 0.62, 0.49),
    "plain": (0.60, 0.52, 0.41),
    "half": (0.58, 0.525, 0.44),
    "flax": (0.47, 0.39, 0.285),
    "grey": (0.41, 0.375, 0.32),
}
WHITE, PLAIN = (np.array(SHADES[k]) for k in ("white", "plain"))
#: Turned from the middle of the brow round to the nape, and how far down from
#: the crown her hair begins there, in degrees.
HAIR = ((0.0, 28.0, 48.0, 62.0, 76.0, 92.0, 125.0, 180.0), (65.0, 67.0, 75.0, 87.0, 99.0, 112.0, 133.0, 134.0))
STILL = (0.0, 0.0, 0.0, 0.0)


def around(table, turn):
    """A table over the turn from the brow, alike on both sides."""
    return PchipInterpolator(*map(np.asarray, table))(np.abs(np.degrees(np.angle(np.exp(1j * np.asarray(turn))))))


@dataclass(frozen=True)
class Halves(cut.Pieces):
    """One cloth as a left and a right half that share the line over the crown.
    Rows run from the hem behind up to the edge at the face, columns to the
    right, seen from outside."""

    half: int = 48
    deep: int = 64
    names = ("left", "right")

    def shape(self, name):
        return self.deep + 1, self.half + 1

    def edges(self):
        left, right = (self.grid(name) for name in self.names)
        return {"middle": (left[:, -1], right[:, 0])}


def flat(layout, shape):
    """The uncut cloth. `shape` gives the place across and behind the front edge
    for shares from the middle to the side and from the front to the back."""
    a = np.linspace(1.0, 0.0, layout.half + 1)[None]
    b = np.linspace(1.0, 0.0, layout.deep + 1)[:, None]
    x, y = np.broadcast_arrays(*shape(a, b))
    left = np.stack((-x, -y), -1)
    return {"left": left, "right": left[:, ::-1] * [-1.0, 1.0]}


def veil(wide=372.0, deep=505.0):
    """An oblong with its two corners behind rounded."""

    def shape(a, b):
        return wide * a * np.sqrt(1.0 - 0.42 * b**4), deep * b * np.sqrt(1.0 - 0.42 * a**4)

    return shape


def square(wide=400.0, deep=430.0, end=62.0):
    """Half of a square, folded over from corner to corner and drawn a little
    narrower towards its two ends."""

    def shape(a, b):
        return wide * a, b * (end + (deep - end) * (1.0 - a) ** 1.3)

    return shape


# What the linen lies on.


def scatter(p, n, t, step):
    """Points on a surface, about so far from each other."""
    a, b, c = (p[t[:, k]] for k in range(3))
    area = 0.5 * hang.length(np.cross(b - a, c - a))
    many = np.maximum(1, np.ceil(area / (step * step))).astype(int)
    who = np.repeat(np.arange(len(t)), many)
    rng = np.random.default_rng(1)
    u, v = rng.random((2, len(who)))
    over = u + v > 1.0
    u, v = np.where(over, 1.0 - u, u), np.where(over, 1.0 - v, v)
    share = np.stack((1.0 - u - v, u, v), 1)[..., None]
    q, m = ((share * f[t[who]]).sum(1) for f in (p, n))
    some = hang.sparse(q, m, step)
    return q[some], unit(m[some])


def corners(folder, item):
    raw = np.fromfile(folder / (item["asset"] + ".bin"), "<u1")
    size = 64 * item["vertices"]
    return raw[:size].view("<f4").reshape(-1, 16), raw[size:].view("<u4").reshape(-1, 3)


class Woman:
    """Her head with the hair combed flat, her neck and what she wears there."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.man = json.loads((self.folder / "resident.json").read_text())
        self.h = 1000.0 * self.man["motion"].get("stature", 0.0)
        skull = Shell.__new__(Shell)
        skull.middle, skull.far = MIDDLE, np.load(HERE / "skull.npz")["far"] / 10.0
        self.skull = skull
        self.points, self.normals = [], []
        for item in self.man["items"]:
            if item.get("far") or item["slot"] not in ("body", "shirt", "cote", "apron", "mantle"):
                continue
            v, t = corners(self.folder, item)
            p, n = 1000.0 * v[:, :3].astype(float) - [0.0, 0.0, self.h], v[:, 4:7].astype(float)
            t = t[: item["sections"][0]["triangles"]]
            t = t[(p[t, 2] > 1280.0).all(1)]
            if not len(t):
                continue
            q, m = scatter(p, n, t, 5.0)
            if item["slot"] == "body":
                polar, turn, r = skull.see(q)
                self.raised(polar, turn, r)
                bare = np.degrees(polar) > around(HAIR, turn) - 1.5
                q, m = q[bare], m[bare]
            self.points.append(q)
            self.normals.append(m)
        self.hair()

    def raised(self, polar, turn, r):
        """Her own skull, where it is larger than that of the others."""
        far = self.skull.far
        rows, columns = far.shape[0] - 1, far.shape[1]
        own = np.zeros_like(far)
        at = np.rint(polar / np.pi * rows).astype(int), np.rint(turn / (2 * np.pi) * columns).astype(int) % columns
        np.maximum.at(own, at, r)
        more = maximum_filter(np.maximum(own - far, 0.0), 3, mode=("nearest", "wrap"))
        self.skull.far = far + gaussian_filter(more, 1.0, mode=("nearest", "wrap"))

    def reach(self, polar, turn):
        """The skull with flat hair on it and the coil of her plaits behind."""
        back = np.degrees(np.abs(np.angle(np.exp(1j * np.asarray(turn)))))
        coil = np.exp(-(((180.0 - back) / 44.0) ** 2) - ((np.degrees(polar) - 104.0) / 25.0) ** 2)
        front = ramp(back, 20.0, 80.0)
        return self.skull.reach(polar, turn) + 0.6 + 2.0 * front + 17.0 * coil

    def hair(self):
        polar, turn = np.meshgrid(np.radians(np.arange(1.0, 140.0, 2.6)), np.radians(np.arange(-180.0, 180.0, 3.2)), indexing="ij")
        p = MIDDLE + self.reach(polar, turn)[..., None] * way(polar, turn)
        n = unit(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)))
        n *= np.sign((n * way(polar, turn)).sum(-1))[..., None]
        own = np.degrees(polar) < around(HAIR, turn)
        # Near the crown the lines run together.
        own &= np.random.default_rng(2).random(own.shape) < np.sin(polar) + 0.08
        self.points.append(p[own])
        self.normals.append(n[own])

    def chin(self):
        """How low her chin goes."""
        import chins
        import heads

        return chins.marks(heads.woman(self.folder)[1][0]).lowest

    def on(self, polar, turn, lift=GAP):
        """A place on her hair."""
        polar, turn = np.broadcast_arrays(np.radians(polar), np.radians(turn))
        return MIDDLE + (self.reach(polar, turn) + lift)[..., None] * way(polar, turn)

    def side(self, z, turn):
        """How far she reaches from an upright line through her head."""
        if not hasattr(self, "tube"):
            p = np.concatenate(self.points)
            q = p - MIDDLE
            at = np.rint((p[:, 2] - 1300.0) / 4.0).astype(int), np.rint(np.degrees(np.arctan2(q[:, 0], -q[:, 1])) / 4.0).astype(int) % 90
            some = (at[0] >= 0) & (at[0] < 110)
            far = np.zeros((110, 90))
            np.maximum.at(far, tuple(k[some] for k in at), np.hypot(q[some, 0], q[some, 1]))
            for _ in range(30):
                far = np.where(far > 0, far, maximum_filter(far, 3, mode=("nearest", "wrap")))
            self.tube = np.pad(gaussian_filter(far, 0.7, mode=("nearest", "wrap")), ((0, 0), (0, 1)), mode="wrap")
        z, turn = np.broadcast_arrays(z, turn)
        return map_coordinates(self.tube, ((z - 1300.0) / 4.0, np.degrees(turn) / 4.0 % 90), order=1, mode="nearest")

    def ground(self, count, friction, more=()):
        p, n = (np.concatenate(k) for k in (self.points, self.normals))
        for q, m in more:
            p, n = np.concatenate((p, q)), np.concatenate((n, m))
        return Ground(p, n, GAP, friction, np.zeros(len(p), bool), np.zeros(count, bool))


class Ground(hang.Skin):
    """What lies under the linen. Cloth that hangs free beyond an edge of it, or
    far away from it, does not rest on it."""

    def search(self, drape):
        super().search(drape)
        d = drape.x[self.node] - self.at
        beside = d - np.einsum("ij,ij->i", d, self.out)[:, None] * self.out
        over = hang.length(beside) < 9.0
        self.node, self.near, self.share = (k[over] for k in (self.node, self.near, self.share))
        self.at, self.out, self.gone = (k[over] for k in (self.at, self.out, self.gone))


class Pins:
    """Hands that bring some places of the cloth where they belong and hold them
    there. They go round the head and not through it."""

    def __init__(self, drape, node, goal, wide=0.0, firm=0.6):
        self.node, self.wide, self.firm = np.asarray(node), wide, firm
        self.start, self.goal = (self.see(k) for k in (drape.x[self.node].astype(float), np.asarray(goal, float)))
        self.done = 0.0

    @staticmethod
    def see(p):
        return np.stack((np.arctan2(p[:, 0], 10.0 - p[:, 1]), np.hypot(p[:, 0], p[:, 1] - 10.0), p[:, 2]), 1)

    def search(self, drape):
        pass

    def project(self, drape):
        way_ = self.goal - self.start
        turn, far, z = (self.start + way_ * ramp(self.done, 0.0, 0.8)).T
        # An end that is tied behind goes outside of what hangs there.
        wide = 20.0 + self.wide * np.minimum(np.abs(way_[:, 0]), 1.0)
        far = far + wide * ramp(self.done, 0.0, 0.3) * ramp(self.done, 1.0, 0.75)
        aim = np.stack((far * np.sin(turn), 10.0 - far * np.cos(turn), z), 1)
        drape.x[self.node] += (self.firm * (aim - drape.x[self.node])).astype(hang.FLOAT)


class Even:
    """Hands stroke the cloth down on both sides alike."""

    def __init__(self, layout, firm):
        self.left, self.right = layout.grid("left").ravel(), layout.grid("right")[:, ::-1].ravel()
        self.firm = firm

    def search(self, drape):
        pass

    def project(self, drape):
        x, flip = drape.x, np.array([-1.0, 1.0, 1.0], hang.FLOAT)
        even = 0.5 * (x[self.left] + flip * x[self.right])
        x[self.left] += self.firm * (even - x[self.left])
        x[self.right] += self.firm * (flip * even - x[self.right])


class Snug:
    """The band that both ends make round the nape. It keeps what falls behind
    the ears near to her."""

    def __init__(self, her, firm=0.25):
        self.her, self.firm, self.on = her, firm, False

    def search(self, drape):
        pass

    def project(self, drape):
        if not self.on:
            return
        back = drape.x[:, 1] - MIDDLE[1]
        some = np.flatnonzero((back > 0.0) & (drape.x[:, 2] < SNUG[0][-1]))
        x, y, z = drape.x[some, 0], back[some], drape.x[some, 2]
        far = np.hypot(x, y)
        most = self.her.side(z, np.arctan2(x, -y)) + np.interp(z, *SNUG)
        most += 60.0 * ramp(y, 25.0, 0.0)
        by = self.firm * np.maximum(far - most, 0.0) / np.maximum(far, 1.0)
        drape.x[some, 0] -= (by * x).astype(hang.FLOAT)
        drape.x[some, 1] -= (by * y).astype(hang.FLOAT)


def finer(drape, fine):
    """The same surface with twice as many steps."""
    grids = []
    for name, sheet in drape.sheets.items():
        x = sheet.x.astype(float)
        for axis, n in enumerate(fine[name].shape[:2]):
            x = CubicSpline(np.arange(x.shape[axis]), x, axis=axis)(np.linspace(0, x.shape[axis] - 1, n))
        grids.append(x.reshape(-1, 3))
    return np.concatenate(grids)


def fall(drape, ground, tangle, plan, steps, sweeps=8, rounds=12, crease=(60.0, 0.1)):
    """Let it move for so many seconds each, with a weight and a drag."""
    apart = [c for c in drape.contacts if isinstance(c, hang.Layers)]

    def rest(pressed=None):
        ground.search(drape)
        ground.project(drape, pressed)

    for seconds, weight, drag, move in plan:
        count = max(1, round(seconds * steps / 6))
        for k in range(1, count + 1):
            if move:
                move(ramp(k / count, 0.0, 1.0))
            hang.run(drape, None, ground, STILL, [(6 / steps, STILL, weight, drag)], 1.0 / steps, sweeps, crease)
            before = drape.x.copy()
            tangle.free(drape.x, rest, rounds)
            if (drape.x != before).any():
                for a in apart:
                    a.forget()


def spread(her, chart, crown=128.0, folds=9, full=34.0):
    """The cloth held out over her head like a cover over a small round table: on
    the crown it is smooth, and from there it falls in even folds. `crown` is how
    far the crown lies behind the front edge."""
    x, y = -chart[:, 0], -chart[:, 1] - crown
    far, turn = np.hypot(x, y), np.arctan2(x, -y)
    polar = np.linspace(0.0, 100.0, 51)
    turns = np.linspace(-180.0, 180.0, 73)
    line = her.on(polar[:, None], turns, 9.0)
    run = np.r_[np.zeros((1, len(turns))), np.cumsum(hang.length(np.diff(line, axis=0)), axis=0)]
    at = (np.degrees(turn) + 180.0) / 5.0
    k = np.minimum(at.astype(int), len(turns) - 2)
    out = np.zeros((len(x), 3))
    for j, share in ((k, 1.0 - (at - k)), (k + 1, at - k)):
        for i in range(len(x)):
            place = np.array([np.interp(far[i], run[:, j[i]], c) for c in line[:, j[i]].T])
            place[2] -= max(0.0, far[i] - run[-1, j[i]])
            out[i] += share[i] * place
    wave = ramp(far, 120.0, 330.0) * full * (0.4 + np.cos(folds * turn + 0.5 * np.cos(2.0 * turn)))
    return out + (wave + 10.0 * ramp(far, 120.0, 330.0))[:, None] * np.stack((np.sin(turn), -np.cos(turn), 0.0 * turn), -1)


def along(line):
    return np.r_[0.0, np.cumsum(hang.length(np.diff(line, axis=0)))]


def held(layout, chart, line, aside=0.0):
    """The places of the front edge that lie on a line round her head, given from
    the middle of the brow to her left."""
    run, nodes, goals = along(line), [], []
    for name in layout.names:
        row = chart[name][-1, :, 0] + aside
        some = np.flatnonzero(np.abs(row) < run[-1])
        goal = np.stack([np.interp(np.abs(row[some]), run, k) for k in line.T], -1)
        # On the chart her left lies to the left, in the world it is +x.
        goal[:, 0] *= np.where(row[some] < 0.0, 1.0, -1.0)
        nodes.append(layout.grid(name)[-1, some])
        goals.append(goal)
    return np.concatenate(nodes), np.concatenate(goals)


def settled(her, cloth_, pins, seed, under, plan, start=None, wide=0.0, rounds=12, apart=(9.0, 5.8), more=()):
    """Lay the cloth in coarse steps after the hands have brought it into place,
    then in fine ones, where its small folds come. Its layers stay `apart` from
    each other in both."""
    whole = Halves()
    fine = flat(whole, cloth_)
    half = Halves(whole.half // 2, whole.deep // 2)
    rough = {k: g[::2, ::2] for k, g in fine.items()}

    def drape(layout, chart, start, gap, near, friction, creases, seed):
        d = hang.Drape(layout, chart, FINE, start)
        hang.rumple(d, chart, *creases, seed, (40.0, 180.0))
        lies = np.concatenate([np.c_[g.reshape(-1, 2), np.zeros(g[..., 0].size)] for g in chart.values()])
        ground = her.ground(layout.count(), friction, under)
        hands = Pins(d, *pins(layout, chart), wide)
        d.contacts = [hands, hang.Layers(lies, gap, near), *more, ground]
        return d, hands, ground

    start = (start or spread)(her, np.concatenate([g.reshape(-1, 2) for g in rough.values()]))
    d, hands, ground = drape(half, rough, start, apart[0], 40.0, 0.10, (90, 9.0), seed)
    d.contacts.insert(1, Even(half, 0.3))
    tangle = Tangle(half)

    def move(done):
        hands.done = done
        for m in more:
            m.on = done > 0.9

    bring, rest = plan
    fall(d, ground, tangle, [(bring, 0.6, 20.0, move), (rest, 1.2, 2.0, None)], 240, 8, rounds)
    ground.friction = 0.3
    fall(d, ground, tangle, [(0.6, 1.0, 5.0, None)], 240, 8, rounds)
    d, hands, ground = drape(whole, fine, finer(d, fine), apart[1], 22.0, 0.35, (160, 10.0), seed + 1)
    hands.start, hands.done = hands.goal, 0.0
    d.contacts.insert(1, Even(whole, 0.02))
    fall(d, ground, Tangle(whole), [(0.12, 1.0, 14.0, None), (0.30, 1.0, 5.0, None)], 360, 7, rounds)
    return fine, d.grids()


def fallen(her, seed, under=(), long=1.0):
    """The veil: pinned at the brow and the temples, and fallen from there."""
    turn = np.linspace(0.0, 76.0, 77)
    line = her.on(np.interp(turn, (0.0, 30.0, 52.0, 70.0, 76.0), (67.0, 69.0, 77.0, 90.0, 97.0)), turn, 1.6)
    aside = np.random.default_rng(seed).uniform(-5.0, 5.0)
    return settled(her, veil(372.0 * long, 505.0 * long), lambda *k: held(*k, line, aside), seed, under, (0.15, 1.4))


#: The upper edge of a wimple, from below the chin over the jaw to the temples.
CHIN = ((0.0, 18.0, 38.0, 54.0, 68.0, 80.0, 96.0), (1491.0, 1495.0, 1512.0, 1543.0, 1584.0, 1618.0, 1640.0))

UNDER = 7.0, 18.0, 12.0, 24.0  # millimetres that it runs below her chin, tried in this order
SMOOTH = 0.015  # of the places of a cloth that lies well are bent back on themselves at most


def folded(grids):
    """How much of a cloth is bent back on itself from one place to the next. On cloth
    that got tangled it is five to ten times as much as on any other."""

    def one(g):
        n = unit(np.cross(np.diff(g, axis=0)[:, :-1], np.diff(g, axis=1)[:-1]))
        return ((n[1:] * n[:-1]).sum(-1) < 0).mean() + ((n[:, 1:] * n[:, :-1]).sum(-1) < 0).mean()

    return max(one(np.asarray(g)) for g in grids.values())


def oblong(wide, deep=226.0):
    """A strip that hangs a little longer at its sides."""

    def shape(a, b):
        return wide * a * np.sqrt(1.0 - 0.3 * b**4), deep * b * (1.0 + 0.16 * a * a)

    return shape


def bound(her, seed):
    """The wimple: below the chin, up both sides of the face and pinned at the
    temples, where the veil goes over it. If it gets tangled it is held lower."""
    best = None
    for under in UNDER:
        chart, grids = strip(her, seed, under)
        bent = folded(grids)
        if best is None or bent < best[0]:
            best = bent, chart, grids
        if bent < SMOOTH:
            break
    return best[1:]


def strip(her, seed, under):
    turn = np.linspace(0.0, 96.0, 97)
    # A line across a long chin instead of below it, and the cloth gets tangled.
    high = PchipInterpolator(*CHIN)(turn) + min(her.chin() - under - CHIN[1][0], 0.0) * (1.0 - ramp(turn, 14.0, 58.0))
    a = np.radians(turn)
    line = np.stack((np.sin(a), -np.cos(a), 0.0 * a), 1) * gaussian_filter(her.side(high, a) + 2.0, 1.5)[:, None]
    line += np.stack((0.0 * a, 0.0 * a + MIDDLE[1], high), 1)
    run = along(line)

    def pins(layout, chart):
        node, goal = held(layout, chart, line)
        return node, goal * [-1.0, 1.0, 1.0]

    def start(her, chart):
        """Straight down from its edge, clear of the breast and the shoulders."""
        x = np.abs(chart[:, 0])
        top = np.stack([np.interp(x, run, k) for k in line.T], 1)
        z = top[:, 2] + chart[:, 1]
        turn = np.arctan2(top[:, 0], MIDDLE[1] - top[:, 1])
        far = np.maximum(np.hypot(top[:, 0], top[:, 1] - MIDDLE[1]), her.side(z, turn) + 8.0)
        return np.stack((np.sign(chart[:, 0]) * far * np.sin(turn), MIDDLE[1] - far * np.cos(turn), z), 1)

    return settled(her, oblong(run[-1] - 1.0), pins, seed, (), (0.05, 1.2), start=start)


#: How far cloth may stand off behind the ears, for heights.
SNUG = (1440.0, 1500.0, 1530.0, 1560.0, 1600.0, 1650.0), (34.0, 24.0, 14.0, 15.0, 24.0, 45.0)
#: The front edge of a kerchief, from the brow over the ears to the nape.
TIED = ((0.0, 30.0, 52.0, 66.0, 80.0, 96.0, 130.0, 180.0), (66.0, 68.0, 77.0, 91.0, 112.0, 128.0, 137.0, 135.0))


def tied(her, seed, under=()):
    """The kerchief: drawn along the hair and tied at the nape, below its own
    corner, which falls over the knot."""
    turn = np.linspace(0.0, 172.0, 173)
    line = her.on(around(TIED, np.radians(turn)), turn, GAP + 5.0 * ramp(turn, 120.0, 165.0))
    knot = line[-1]

    def pins(layout, chart):
        node, goal = held(layout, chart, line)
        nodes, goals = [node], [goal]
        for name in layout.names:
            # The whole width of each end goes into the knot.
            row = chart[name][-1, :, 0]
            k = int(np.argmin(np.abs(np.abs(row) - along(line)[-1])))
            share = np.linspace(-1.0, 1.0, layout.deep + 1)
            side = 1.0 if name == "left" else -1.0
            nodes.append(layout.grid(name)[:, k])
            goals.append(np.stack((side * (np.abs(knot[0]) + 0.0 * share), knot[1] + 2.0 * np.cos(9.0 * share), knot[2] + 5.0 * share), 1))
        return np.concatenate(nodes), np.concatenate(goals)

    fine, grids = settled(
        her,
        square(),
        pins,
        seed,
        under,
        (0.6, 1.8),
        start=lambda *k: spread(*k, folds=6, full=10.0),
        wide=44.0,
        rounds=3,
        apart=(5.0, 3.4),
        more=[Snug(her)],
    )
    return fine, grids, knot


# The finished piece.


def sheet(grids, chart):
    """Both halves as one grid, with the place on the uncut cloth."""
    p = np.concatenate((grids["left"][:, :-1], grids["right"]), 1)
    c = np.concatenate((chart["left"][:, :-1], chart["right"]), 1)
    return p, c


def hemmed(p, c):
    """The same grid with a narrow fold along its edges that stands up a little."""
    lift = np.zeros(p.shape[:2])
    for axis in (0, 1):
        p, c, lift = (np.moveaxis(k, axis, 0) for k in (p, c, lift))
        for _ in range(2):
            p, c, lift = p[::-1], c[::-1], lift[::-1]
            step = hang.length(c[1] - c[0]).mean()
            for wide in (HEM + 0.5, HEM):
                k = wide / step
                i = int(k)
                new = [f[i] + (f[i + 1] - f[i]) * (k - i) for f in (p, c, lift)]
                at = i + 1
                p, c, lift = (np.concatenate((f[:1], n[None], f[1:] if i == 0 else f[at:])) for f, n in zip((p, c, lift), new, strict=True))
                break
            lift = lift.copy()
            lift[:2] = 1.0
        p, c, lift = (np.moveaxis(k, 0, axis) for k in (p, c, lift))
    return p, c, lift


def smooth(p):
    """Directions of an open grid."""
    across, along = np.gradient(p, axis=1), np.gradient(p, axis=0)
    return unit(np.cross(across, along))


def cloth(p, c, n, dye, thin=1):
    """Corners and faces of a cloth with two sides and an edge round it."""
    pick = [np.unique(np.r_[0, 1, np.arange(1, k - 1, thin), k - 2, k - 1]) for k in p.shape[:2]]
    p, c, n, dye = (f[np.ix_(*pick)] for f in (p, c, n, dye))
    rows, columns = p.shape[:2]
    grid = np.arange(rows * columns).reshape(rows, columns)
    a, b, d, e = grid[:-1, :-1], grid[:-1, 1:], grid[1:, 1:], grid[1:, :-1]
    front = np.concatenate((np.stack((a, b, d), -1).reshape(-1, 3), np.stack((a, d, e), -1).reshape(-1, 3)))
    ring = np.r_[grid[0], grid[1:, -1], grid[-1, -2::-1], grid[-2::-1, 0]]
    edge = p.reshape(-1, 3)[ring], (p - THICK * n).reshape(-1, 3)[ring]
    out = unit(np.cross(np.gradient(edge[0], axis=0), n.reshape(-1, 3)[ring]))
    count = rows * columns
    k = len(ring)
    first, second = 2 * count + np.arange(k - 1), 2 * count + k + np.arange(k - 1)
    side = np.concatenate((np.stack((first, second, second + 1), -1), np.stack((first, second + 1, first + 1), -1)))
    q = np.concatenate((p.reshape(-1, 3), (p - THICK * n).reshape(-1, 3), *edge))
    m = np.concatenate((n.reshape(-1, 3), -n.reshape(-1, 3), out, out))
    uv = np.concatenate((c.reshape(-1, 2),) * 2 + (c.reshape(-1, 2)[ring],) * 2)
    tint = np.concatenate((dye.reshape(-1, 3), 0.86 * dye.reshape(-1, 3)) + (0.9 * dye.reshape(-1, 3)[ring],) * 2)
    v = np.zeros((len(q), 16), "<f4")
    v[:, :3], v[:, 3], v[:, 4:7], v[:, 7] = q, 1.0, m, 0.027
    v[:, 8:11], v[:, 12:14], v[:, 14] = tint, WEAVE * uv, -3.0
    return v, np.concatenate((front, front[:, ::-1] + count, side)).astype("<u4")


def written(her, slot, parts, far):
    """Put the piece into the folder in the place of the one before."""
    name = slot + ("-far" if far else "-near")
    v, t, at = [], [], 0
    for a, b in parts:
        v.append(a)
        t.append(b + at)
        at += len(a)
    v, t = np.concatenate(v), np.concatenate(t)
    v[:, :3] = (v[:, :3] + [0.0, 0.0, her.h]) / 1000.0
    path = her.folder / (name + ".bin")
    path.unlink(missing_ok=True)
    with path.open("xb") as f:
        v.astype("<f4").tofile(f)
        t.astype("<u4").tofile(f)
    item = {"slot": slot, "asset": name, "vertices": len(v), "triangles": len(t), "sections": [{"layer": "cloth", "triangles": len(t)}]}
    if far:
        item["far"] = True
    item |= {"fabric": "linen", "swatch": "short-linen"}
    items = her.man["items"]
    old = [k for k, i in enumerate(items) if i["asset"] == name]
    if old:
        items[old[0]] = item
    else:
        items.insert(next((k for k, i in enumerate(items) if i.get("far")), len(items)) if not far else len(items), item)


def sharp(p, least=0.35):
    """Which places of a grid lie on a crease that folds the cloth onto itself:
    the cells on both sides of it look different ways."""
    across, along = np.diff(p[:-1], axis=1), np.diff(p[:, :-1], axis=0)
    n = unit(np.cross(across, along))
    out = np.zeros(p.shape[:2], bool)
    for axis in (0, 1):
        a, b = (n[:-1], n[1:]) if axis == 0 else (n[:, :-1], n[:, 1:])
        i, j = np.nonzero((a * b).sum(-1) < least)
        i, j = (i + 1, j) if axis == 0 else (i, j + 1)
        out[i, j] = out[i + (axis == 1), j + (axis == 0)] = True
    return out


def eased(p, rounds=80):
    """Creases that would show the back of the hem open into small bows."""
    for k in range(rounds):
        there = sharp(p)
        if not there.any():
            break
        share = np.clip(2.0 * gaussian_filter(there.astype(float), 1.2), 0.0, 1.0)[..., None]
        soft = np.stack([gaussian_filter(p[..., j], 1.0 + k / 20, mode="nearest") for j in range(3)], -1)
        p = p + share * (soft - p)
    return p


def finished(grids, chart, dye, seed, fine=1):
    """The smooth surface with its hem, ready to be drawn from near and from afar.
    With `fine` it has so many times as many faces along each side, for somebody
    whose face is seen from very near."""
    p, c = sheet(grids, chart)
    p = eased(np.stack([gaussian_filter(p[..., k], 0.9) for k in range(3)], -1))
    if fine > 1:
        size = [(fine * (k - 1) + 1) / k for k in p.shape[:2]]
        p, c = (np.stack([zoom(f[..., k], size, order=3, mode="nearest", grid_mode=False) for k in range(f.shape[-1])], -1) for f in (p, c))
    p, c, lift = hemmed(p, c)
    n = smooth(p)
    p = p + 0.55 * lift[..., None] * n
    rng = np.random.default_rng(seed)
    cloud = gaussian_filter(rng.normal(size=p.shape[:2]), 5.0)
    tint = np.broadcast_to(dye, p.shape) * (1.0 + 0.03 * cloud / cloud.std())[..., None]
    return p, c, n, tint


def beneath(p, over, least=3.0, reach=16.0, rim=4):
    """Press a cloth under the one that lies over it, where its corners come
    through. Beside the edge of the upper one it keeps its place."""
    q, m = over[0].reshape(-1, 3), over[2].reshape(-1, 3)
    rows, columns = over[0].shape[:2]
    for _ in range(4):
        far, near = cKDTree(q).query(p.reshape(-1, 3))
        i, j = np.divmod(near, columns)
        inner = (i >= rim) & (i < rows - rim) & (j >= rim) & (j < columns - rim)
        out = ((p.reshape(-1, 3) - q[near]) * m[near]).sum(1)
        deep = np.where((far < reach) & inner & (out > 0), out + least, 0.0).reshape(p.shape[:2])
        if not deep.any():
            break
        share = np.maximum(deep, 0.9 * gaussian_filter(deep, 2.0))
        p = p - share[..., None] * m[near].reshape(p.shape)
    return p, smooth(p)


def lay(folder, seed=1, kerchief=False, shade="", long=1.0, fine=1):
    """Lay what she wears anew: a wimple first and a veil over it, longer or
    shorter, or only a kerchief. `fine` is for a full woman."""
    dye = np.array(SHADES[shade or ("plain" if kerchief else "white")])
    her = Woman(folder)
    worn = {i["slot"] for i in her.man["items"]}
    pieces, under = [], ()
    if "wimple" in worn:
        chart, grids = bound(her, seed)
        pieces.append(("wimple", finished(grids, chart, 0.5 * (WHITE + dye), seed, fine)))
        p, _, n, _ = pieces[0][1]
        under = [(p[::2, ::2].reshape(-1, 3), n[::2, ::2].reshape(-1, 3))]
    if "veil" in worn and not kerchief:
        chart, grids = fallen(her, seed, under, long)
        pieces.append(("veil", finished(grids, chart, dye, seed, fine)))
    elif "veil" in worn:
        chart, grids, _ = tied(her, seed)
        pieces.append(("veil", finished(grids, chart, dye, seed, fine)))
    if len(pieces) == 2:
        slot, (p, c, n, tint) = pieces[0]
        p, n = beneath(p, pieces[1][1])
        pieces[0] = slot, (p, c, n, tint)
    for slot, (p, c, n, tint) in pieces:
        for far in (False, True):
            written(her, slot, [cloth(p, c, n, tint, 4 * fine if far else 1)], far)
    path = her.folder / "resident.json"
    path.unlink()
    path.write_text(json.dumps(her.man))


if __name__ == "__main__":
    lay(sys.argv[1], *map(int, sys.argv[2:4]))
