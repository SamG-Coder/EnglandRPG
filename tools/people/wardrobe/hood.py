"""A wool hood with a cape over the shoulders, pushed back off the head.

Two halves are sewn together over the crown and down the back. A cape hangs
from them, and a narrow tail ends the corner behind. The wearer has drawn the
edge over his brow backwards until the hood lay round his neck, or wears it.
Its folds are not modelled. The cut is hung on him with the solver of his cote
and comes to rest on that. Points are millimetres on the Village axes. What is
known about such hoods stands in docs/history/people.md.
"""

import math
from dataclasses import dataclass, replace

import numpy as np
from mesh import unit, write_item
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter
from scipy.spatial import ConvexHull, cKDTree

from . import cote, cut, finish, hang, robe, textile, tuck
from . import wear as marks
from .fit import studio
from .hang import FLOAT, length
from .panels import ramp
from .seams import running
from .sewn import FELL, TURN, Hung, crumple, noise, take
from .tangle import Tangle

#: Thick fulled wool without a lining.
WADMAL = hang.Cloth(0.50, 50e-6, 30.0, 5.0, 5.6)
GAP = 4.0  # the middle of the cloth over what it lies on
HAIR = 9.0  # more room over the head
ROOM = 210.0  # by which the edge of the cape is wider than the wearer there
TUBE = 3.1  # half the thickness of the tail, which is a flat tube with its seam inside
LIFT = 56.0  # the cape starts at least this much above the shoulders and sinks on them
TURNED = math.radians(104.0)  # how far the hand turns while it draws the hood back
BESIDE = 16.0  # cloth further beside its nearest support does not rest on that
THICKNESS = 2.3
LINING = 64.0  # how far up the inside of the cape is made
STUD = 8.0  # the buttons of a coat stand so far out of it
NECK = 20.0  # the axis of the neck lies so far behind that of the body
ROUND, STEP, DOWN = 32, 30.0, 480.0  # the net of the cote that carries the hood
STILL = (0.0, 0.0, 0.0, 0.0)
#: Length of the tail and the seed of the folds for each cloth.
DAG, LEAF = 46.0, 52.0  # depth and width of the leaves along a dagged edge
SEEDS = (11, 7, 5, 3)  # of the folds in a dagged hood, tried in turn
KINDS = {
    "madder": (290.0, 3),
    "russet": (250.0, 5),
    "grey": (330.0, 7),
    "blue": (360.0, 11),
    "green": (300.0, 13),
    "friar": (190.0, 9),
}
DYES = cote.CLOTHS | {"friar": np.array(robe.HABIT.tint)}


@dataclass(frozen=True)
class Cut:
    """Lengths on the uncut cloth."""

    neck: float = 620.0  # round the seam between hood and cape, wide enough for a head
    hem: float = 1600.0  # round the lower edge of the cape
    cape: float = 284.0  # its depth
    deep: float = 280.0  # from the edge at the face to the seam behind
    high: float = 330.0  # from the neck to the crown
    tail: float = 360.0
    tip: float = 26.0  # width of the tail at its end


@dataclass(frozen=True)
class Layout(cut.Pieces):
    """Steps along each piece. The cape is a ring that is closed in front."""

    half: int = 64  # from the face to the seam behind
    up: int = 64  # from the neck to the crown
    down: int = 48  # of the cape
    long: int = 80  # of the tail
    wide: int = 16  # across it
    throat: int = 12  # closed below the chin

    @property
    def names(self):
        return ("cape", "left", "right", "tail")[: 4 if self.long else 3]

    def shape(self, name):
        if name == "cape":
            return self.down + 1, 2 * self.half + 1
        if name == "tail":
            return self.wide + 1, self.long + 1
        return self.up + 1, self.half + 1

    def edges(self):
        """Rows run upwards and columns to the right, seen from outside. The
        tail goes on from the upper corner behind, between the two halves."""
        cape, left, right = (self.grid(name) for name in self.names[:3])
        low = self.throat + 1
        joined = {
            "breast": (cape[:, 0], cape[:, -1]),
            "neck-left": (cape[-1, : self.half + 1], left[0]),
            "neck-right": (cape[-1, self.half :], right[0]),
            "throat": (left[:low, 0], right[:low, -1]),
            "behind": (left[:, -1], right[:, 0]),
            "crown": (left[-1], right[-1, ::-1]),
        }
        if self.long:
            joined["root"] = (left[self.up - self.wide :, -1], self.grid("tail")[:, 0])
        return joined

    def coarse(self):
        return Layout(*(n // 2 for n in (self.half, self.up, self.down, self.long, self.wide, self.throat)))


def depth(c, v, low):
    """From the edge at the face to the seam behind, at shares of the height.
    The hood narrows from the neck to the end of the closed throat."""
    return c.deep + (0.5 * c.neck - c.deep) * ramp(v, low, 0.0)


def tail_width(c, layout):
    """The corner of the hood runs out into the tail in a hollow curve."""
    along = np.linspace(0.0, c.tail, layout.long + 1)
    root = layout.wide * c.high / layout.up
    return along, c.tip + (root - c.tip) * np.exp(-along / 34.0)


def pieces(c, layout):
    """The flat pieces. The cape is part of a wide ring, so it falls in folds."""
    turn = (c.hem - c.neck) / c.cape
    inner = c.neck / turn
    a = turn * np.linspace(-0.5, 0.5, 2 * layout.half + 1)
    r = inner + c.cape * np.linspace(1.0, 0.0, layout.down + 1)[:, None]
    cape = np.stack((r * np.sin(a), np.broadcast_to(-r * np.cos(a), (len(r), len(a)))), -1)
    v = np.linspace(0.0, 1.0, layout.up + 1)[:, None]
    wide = depth(c, v, v[layout.throat, 0])
    u = np.linspace(-1.0, 0.0, layout.half + 1)
    left = np.stack((wide * u, np.broadcast_to(c.high * v, (len(v), len(u)))), -1)
    along, wide = tail_width(c, layout)
    down = np.linspace(-1.0, 0.0, layout.wide + 1)[:, None] * wide
    tail = np.stack((np.broadcast_to(along, down.shape), c.high + down), -1)
    return {"cape": cape, "left": left, "right": left[:, ::-1] * [-1.0, 1.0], "tail": tail}


class Under:
    """What the hood lies on: the cote, the skin of the neck and the head."""

    def __init__(self, cloth, skin):
        p, n = cloth
        self.top = p[:, 2].max()
        high = p[:, 2] > self.top - 330.0
        p, n = p[high], n[high]
        ring = p[np.abs(p[:, 2] - self.top + 160.0) < 6.0, :2]
        self.girth = ConvexHull(ring).area  # round the upper arms and the chest
        # Thick cloth spans the ridges of the seams below it.
        fine, some = hang.sparse(p, n, 3.0), hang.sparse(p, n, 6.0)
        self.cloth, out = hang.level(p[some], p[fine], n[fine], 70, 14.0)
        q, m = (k[skin[0][:, 2] > self.top - 120.0] for k in skin)
        # The chin hangs before the neck at this height. Put a circle through
        # the back half.
        ring = q[(np.abs(q[:, 2] - self.top - 8.0) < 8.0) & (m[:, 1] > 0.5)]
        sides = np.column_stack((2.0 * ring[:, 1], np.ones(len(ring))))
        self.neck = np.linalg.lstsq(sides, (ring[:, :2] ** 2).sum(1), rcond=None)[0][0]
        # Only what stands out of the neck of the cote.
        away, k = cKDTree(self.cloth).query(q)
        free = (away > 14.0) & (((q - self.cloth[k]) * out[k]).sum(1) > 0.0) & (np.abs(q[:, 0]) < 130.0)
        free |= q[:, 2] > self.top + 15.0
        q, m = q[free], m[free]
        some = hang.sparse(q, m, 6.0)
        head, way = hang.level(q[some], q, m, 60)
        head = head + way * (HAIR * ramp(head[:, 2], self.top + 20.0, self.top + 90.0))[:, None]
        self.points = np.concatenate((self.cloth, head))
        self.normals = np.concatenate((out, way))
        # The neck alone, without the jaw above it.
        slim = np.hypot(head[:, 0], head[:, 1] - self.neck) < 78.0
        slim &= (head[:, 2] < self.top + 45.0) & (way[:, 2] > -0.3)
        self.low = np.r_[np.ones(len(self.cloth), bool), slim]

    def room(self, x):
        """How far the lowest point stays over the shoulders."""
        p, n = self.points[self.low], self.normals[self.low]
        away, k = cKDTree(p).query(x)
        high = np.einsum("ij,ij->i", x - p[k], n[k])
        return high[np.sqrt(np.maximum(away**2 - high**2, 0.0)) < BESIDE].min()

    def skin(self, friction, count, head):
        """The contact for so many nodes, with or without the head."""
        own = np.ones(len(self.points), bool) if head else self.low
        p, n = self.points[own], self.normals[own]
        return Ground(p, n, GAP, friction, np.zeros(len(p), bool), np.zeros(count, bool))


def around(curve, share):
    """Points at shares of the length of a line."""
    run = np.r_[0.0, np.cumsum(length(np.diff(curve, axis=0)))]
    return np.stack([np.interp(np.asarray(share) * run[-1], run, k) for k in curve.T], -1)


def seat(c, under, lift):
    """The seam between hood and cape round the root of the neck. It lies low
    in front and high behind. Its first point is in front, the next ones are
    on his left."""
    a = np.linspace(0.0, 2.0 * np.pi, 361)
    front = 0.5 + 0.5 * np.cos(a)
    r = 84.0 + 38.0 * front
    z = under.top + 14.0 - 78.0 * front**1.6
    line = np.stack((r * np.sin(a), -r * np.cos(a), z), -1)
    # The cloth has its own length. It lies as close to the neck as that allows.
    wide = 1.0
    for _ in range(12):
        size = length(np.diff(line * [wide, wide, 1.0], axis=0)).sum()
        wide *= 1.0 + 1.2 * (c.neck / size - 1.0)
    return line * [wide, wide, 1.0] + [0.0, under.neck, lift]


def bell(c, layout, ring):
    """The cape spread in the air above the shoulders. It reaches further out
    over them than in front and behind."""
    a = np.linspace(0.0, 2.0 * np.pi, len(ring))
    slope = np.radians(67.0 - 33.0 * np.sin(a) ** 2)
    way = np.stack((np.cos(slope) * np.sin(a), -np.cos(slope) * np.cos(a), -np.sin(slope)), -1)
    share = np.linspace(0.0, 1.0, 2 * layout.half + 1)
    down = np.linspace(c.cape, 0.0, layout.down + 1)
    return np.stack([around(ring + s * way, share) for s in down])


def raised(c, layout, under, lift=LIFT):
    """The hood on the head, loose and not yet settled."""
    ring = seat(c, under, lift)
    base = around(ring, np.linspace(0.0, 0.5, layout.half + 1))
    v = np.linspace(0.0, 1.0, layout.up + 1)[:, None]
    low = v[layout.throat, 0]
    t = np.linspace(0.0, 1.0, layout.half + 1)
    # Above the throat the front edges part at once and go round the face.
    face = 0.25 * np.pi * (1.0 - (1.0 - np.clip((v - low) / 0.6, 0.0, 1.0)) ** 2)
    a = face + (np.pi - face) * t
    r = depth(c, v, low) / (np.pi - face)
    body = np.stack((r * np.sin(a), under.neck - r * np.cos(a)), -1)
    share = ramp(v, 0.0, low)[..., None]
    flat = base[None, :, :2] * (1.0 - share) + body * share
    dome = np.clip((v - 0.62) / 0.38, 0.0, 1.0)
    x = flat[..., 0] * (1.0 - dome**1.1)
    # The seam over the crown runs straight to the corner, which stands off
    # behind the head.
    crown = under.neck - r[-1] * np.cos(face[-1]) + 0.95 * c.deep * t
    y = flat[..., 1] + ramp(dome, 0.0, 1.0) * (crown - flat[..., 1])
    # Every thread upwards keeps its length.
    aside = np.hypot(np.diff(x, axis=0), np.diff(y, axis=0))
    step = c.high / layout.up
    rise = np.sqrt(np.maximum(step**2 - aside**2, (0.2 * step) ** 2))
    z = base[:, 2] + np.concatenate((np.zeros((1, len(t))), np.cumsum(rise, axis=0)))
    left = np.stack((x, y, z), -1)
    along, wide = tail_width(c, layout)
    root = left[-1 - layout.wide :, -1]
    up = unit(root[-1] - root[0])
    tail = root[-1] + (root - root[-1])[:, None] * (wide / wide[0])[:, None]
    tail = tail + along[:, None] * unit(np.array([0.12, up[2], -up[1]]))
    right = left[:, ::-1] * [-1.0, 1.0, 1.0]
    return np.concatenate([g.reshape(-1, 3) for g in (bell(c, layout, ring), left, right, tail)])


class Ground(hang.Skin):
    """The cote and the skin under the hood. They end at the jaw, and cloth
    beyond that edge does not rest on them."""

    def search(self, drape):
        super().search(drape)
        d = drape.x[self.node] - self.at
        beside = d - np.einsum("ij,ij->i", d, self.out)[:, None] * self.out
        over = length(beside) < BESIDE
        self.node, self.near, self.share = (k[over] for k in (self.node, self.near, self.share))
        self.at, self.out, self.gone = (k[over] for k in (self.at, self.out, self.gone))


class Hand:
    """Holds the hood by the edge over the brow and draws it back."""

    def __init__(self, drape, layout, flat, goal, lift):
        left, right = layout.grid("left"), layout.grid("right")
        near = length(flat["left"] - flat["left"][-1, 0]) < 46.0
        self.node = np.r_[left[near], right[:, ::-1][near]]
        place = drape.x[self.node].astype(float)
        self.start = drape.x[left[-1, 0]].astype(float)
        self.held = place - self.start
        self.pivot = drape.x[left[layout.throat, 0]].astype(float)
        self.goal, self.lift = goal + [0.0, 0.0, lift], lift
        self.done = self.sunk = 0.0

    def search(self, drape):
        pass

    def project(self, drape):
        # The hand goes over the head in an arc round the throat.
        (r0, a0), (r1, a1) = (
            (math.hypot(d[1], d[2]), math.atan2(d[1], d[2])) for d in (self.start - self.pivot, self.goal - self.pivot)
        )
        t = self.done
        r, a, turn = r0 + (r1 - r0) * t, a0 + (a1 - a0) * t, TURNED * t
        c, s = math.cos(turn), math.sin(turn)
        x, y, z = self.held.T
        aim = self.pivot + np.stack((x + self.goal[0] * t, y * c + z * s, z * c - y * s), 1)
        aim += [0.0, r * math.sin(a), r * math.cos(a) - self.lift * self.sunk]
        now = drape.x
        now[self.node] += (0.5 * (aim - now[self.node])).astype(FLOAT)


class Face:
    """Keeps the edge round the face even on both sides, as the wearer does
    with his hand. Otherwise a hood turns on the smooth head and covers one
    eye."""

    def __init__(self, layout):
        self.left = layout.grid("left")[:, 0]
        self.right = layout.grid("right")[:, -1]

    def search(self, drape):
        pass

    def project(self, drape):
        x = drape.x
        flip = np.array([-1.0, 1.0, 1.0], FLOAT)
        even = 0.5 * (x[self.left] + flip * x[self.right])
        x[self.left] += 0.5 * (even - x[self.left])
        x[self.right] += 0.5 * (flip * even - x[self.right])


def hems(flat):
    """Turned edges are stiffer than plain cloth."""
    stiff = {name: np.ones(g.shape[:2]) for name, g in flat.items()}
    for name, side in (("cape", (0, slice(None))), ("left", (slice(None), 0)), ("right", (slice(None), -1))):
        edge = flat[name][side].reshape(-1, 2)
        away = cKDTree(edge).query(flat[name].reshape(-1, 2))[0].reshape(stiff[name].shape)
        stiff[name][away < 13.0] = 2.0
    return stiff


def cloth(layout, flat, start, seed, creases):
    """The hood as moving cloth with the creases of wear."""
    drape = hang.Drape(layout, flat, WADMAL, start, hems(flat))
    hang.rumple(drape, flat, *creases, seed, (50.0, 180.0))
    # A crease would curl the narrow tail.
    for *_, rest, _ in drape.sheets["tail"].bends:
        rest[:] = 0.0
    return drape


def layers(c, layout, start, gap, near):
    """Keeps parts of the hood apart that are further from each other along
    the cloth than near."""
    # Above the throat the way from one front edge to the other goes round.
    p = start.copy()
    high = c.high * np.linspace(0.0, 1.0, layout.up + 1)[:, None]
    aside = 40.0 * ramp(high - high[layout.throat], 0.0, 20.0)
    p[layout.grid("left"), 0] += aside
    p[layout.grid("right"), 0] -= aside
    return hang.Layers(p, gap, near)


def settle(c, under, seed=1, worn=False):
    """Raise the hood over his head, draw it back and let it fall. Worn, it
    stays on the head and only comes to rest there."""
    whole = Layout()
    half = whole.coarse()
    fine = pieces(c, whole)
    flat = {name: g[::2, ::2] for name, g in fine.items()}
    lift = LIFT
    while under.room(raised(c, half, under, lift)) < GAP - 0.5:
        lift += 8.0
    start = raised(c, half, under, lift)
    drape = cloth(half, flat, start, seed, (170, 13.0))
    side = 12.0 if seed % 4 == 3 else -12.0
    hand = Hand(drape, half, flat, np.array([side, under.neck + 112.0, under.top - 12.0]), lift)
    # The head would only catch the cloth that goes over it.
    ground = under.skin(0.25, half.count(), False)
    apart = layers(c, half, start, WADMAL.thick + 3.0, 16.0)
    drape.contacts = [hand, apart, ground]
    tangle = Tangle(half)
    dt = 1.0 / 240.0

    def rest(pressed=None):
        ground = drape.contacts[-1]
        ground.search(drape)
        ground.project(drape, pressed)

    def go(steps, weight, drag):
        """A few steps at a time. A fold that slips through is freed at once."""
        for _ in range(0, steps, 6):
            hang.run(drape, None, drape.contacts[-1], STILL, [(6 * dt, STILL, weight, drag)], dt, 7, (34.0, 0.2))
            before = drape.x.copy()
            tangle.free(drape.x, rest, 12)
            if (drape.x != before).any():
                apart.forget()

    go(12, 0.0, 40.0)
    for k in range(1, 15):
        hand.sunk = ramp(k / 14, 0.0, 1.0)
        go(6, 1.0, 8.0)
    steps = 0 if worn else 36
    for k in range(1, steps + 1):
        hand.done = ramp(k / steps, 0.0, 1.0)
        go(6, 1.0, 4.0)
    drape.contacts.remove(hand)
    if worn:
        drape.contacts.insert(0, Face(half))
    # Until he stands still the cape slips easily and finds its folds.
    drape.contacts[-1] = under.skin(0.06, half.count(), True)
    go(180, 1.0, 2.0)
    drape.contacts[-1].friction = 0.4
    go(120, 1.0, 5.0)
    # Twice as many nodes on the same smooth surface.
    grids = []
    for name, sheet in drape.sheets.items():
        x = sheet.x.astype(float)
        for axis, n in enumerate(fine[name].shape[:2]):
            x = CubicSpline(np.arange(x.shape[axis]), x, axis=axis)(np.linspace(0, x.shape[axis] - 1, n))
        grids.append(x.reshape(-1, 3))
    drape = cloth(whole, fine, np.concatenate(grids), seed + 1, (260, 18.0))
    ground = under.skin(0.4, whole.count(), True)
    apart = layers(c, whole, raised(c, whole, under), WADMAL.thick, 13.4)
    drape.contacts = [Face(whole), apart, ground] if worn else [apart, ground]
    tangle = Tangle(whole)
    tangle.free(drape.x, rest)
    for drag in (12.0, 8.0, 8.0, 8.0):
        hang.run(drape, None, ground, STILL, [(0.075, STILL, 1.0, drag)], 1.0 / 360.0, 7, (46.0, 0.2))
        clear = tangle.free(drape.x, rest)
        apart.forget()
    if not clear and not tangle.free(drape.x):
        lifted(drape, whole, under, tangle)
        now = drape.x.copy()
        hang.run(drape, None, ground, STILL, [(0.05, STILL, 1.0, 12.0)], 1.0 / 360.0, 7, (46.0, 0.2))
        if len(tangle.find(drape.x.astype(float))):
            drape.x[:] = now
    # A hood that slides down over an arm lies clear of itself as well.
    if not drape.x[whole.grid("cape")[-1], 2].min() > under.top - 160.0:
        raise ValueError("The hood has slipped off his neck")
    return whole, fine, drape


def lifted(drape, layout, under, tangle):
    """Lift the hood and its tail off a fold of the cape that has caught them.
    They lie on the outside of it, so that way is always free."""
    start = drape.x.copy()
    top = np.setdiff1d(np.arange(layout.count()), layout.grid("cape"))
    _, k = cKDTree(under.points).query(start[top])
    for reach in (25.0, 35.0):
        drape.x[:] = start
        for _ in range(16):
            caught = np.unique(tangle.find(drape.x.astype(float)))
            if not len(caught):
                return
            away, _ = cKDTree(drape.x[caught]).query(drape.x[top])
            drape.x[top] += 2.5 * np.exp(-((away / reach) ** 2))[:, None] * under.normals[k]
            tangle.weld(drape.x)
    raise ValueError("The hood passes through itself")


def borders(layout):
    """The seams and the hems along the edges of the pieces, each with the
    part of the edge that it takes."""
    low = layout.throat / layout.up
    whole = (0.0, 1.0)
    seams = {("cape", side): whole for side in ("left", "right", "top")}
    seams |= {(name, side): whole for name in ("left", "right") for side in ("bottom", "top")}
    seams |= {("left", "right"): whole, ("right", "left"): whole}
    seams |= {("left", "left"): (0.0, low), ("right", "right"): (0.0, low)}
    hems = {("cape", "bottom"): whole, ("left", "left"): (low, 1.0), ("right", "right"): (low, 1.0)}
    return seams, hems


def relief(surface, seed):
    """Seams, hems and the unevenness of thick cloth, in millimetres."""
    rng = np.random.default_rng(seed)
    height = {name: np.zeros(p.shape[:2]) for name, p in surface.point.items()}
    for hem, edges in enumerate(borders(surface.layout)):
        for (name, side), (first, last) in edges.items():
            d = surface.edge[name][side]
            upright = side in ("left", "right")
            run = np.linspace(0.0, 1.0, d.shape[0 if upright else 1])
            wave = noise(len(run), 2.4, 13.0, rng)
            here = np.ones(len(run))
            if first > 0.0:
                here *= ramp(run, first - 0.02, first + 0.02)
            if last < 1.0:
                here *= ramp(run, last + 0.02, last - 0.02)
            if upright:
                wave, here = wave[:, None], here[:, None]
            if hem:
                rise = 0.75 * ramp(d, TURN + 2.2, TURN - 0.8)
                rise += 0.35 * wave * np.exp(-(((d - TURN) / 9.0) ** 2))
            else:
                rise = 0.55 * ramp(d, 0.8, 3.0) * ramp(d, FELL + 3.4, FELL)
                rise += 0.35 * wave * np.exp(-((d / 7.0) ** 2)) * ramp(d, 0.0, 2.5)
                rise -= 0.8 * np.exp(-((d / 1.8) ** 2))
            height[name] += here * rise
    for name, extra in crumple(surface, seed, 0.6, 32.0).items():
        height[name] += extra
    return height


def both(surface):
    """The two sides of the cloth and where each of them is worn."""
    lift = {n: 0.5 * THICKNESS * k[..., None] * surface.normal[n] for n, k in surface.pressed.items()}
    sides = [{n: p + way * lift[n] for n, p in surface.point.items()} for way in (1.0, -1.0)]
    return sides, [{n: np.ones(k.shape, bool) for n, k in surface.pressed.items()}] * 2


class Side:
    """One piece of the hood, seen from outside, with its lining and hem."""

    def __init__(self, surface, name, tint, seed, lining=None, dagged=False):
        self.surface, self.name, self.tint, self.seed = surface, name, tint, seed
        self.lining, self.dagged = lining, dagged and name == "cape"
        self.normal = surface.normal[name]
        half = 0.5 * THICKNESS * surface.pressed[name][..., None]
        self.outer = surface.point[name] + half * self.normal
        self.inner = surface.point[name] - half * self.normal
        self.grain = textile.grain(surface.flat[name], 1.0)
        self.flat = surface.flat[name]
        self.run = np.median(surface.edge[name]["bottom"], axis=1)
        if self.dagged:
            chart = leaves(surface.edge[name]["bottom"], self.flat)
            self.run = np.interp(np.median(chart[..., 0], axis=1), np.arange(len(self.run)), self.run)
            for field in ("normal", "outer", "inner", "grain", "flat"):
                setattr(self, field, take(getattr(self, field), chart))
            self.normal = unit(self.normal)

    def faces(self):
        p, n = studio(self.outer), studio(self.normal)
        colour = cote.dye(p, n, self.flat, np.broadcast_to(self.tint, p.shape))
        yield finish.surface(p, n, colour, False, self.grain)
        # The inside of the cape shows only near its hem.
        deep = LINING + (DAG if self.dagged else 0.0)
        rows = slice(int(np.searchsorted(self.run, deep)) if self.name == "cape" else None)
        inside = 0.92 * colour if self.lining is None else cote.dye(p, n, self.flat, np.broadcast_to(self.lining, p.shape))
        yield finish.surface(studio(self.inner)[rows], -n[rows], inside[rows], True, self.grain[rows])

    def edge(self, side):
        """The cloth turned round its open edge."""
        p, n, st = studio(self.outer), studio(self.normal), self.grain
        if side in ("left", "right"):
            p, n, st = (a.swapaxes(0, 1) for a in (p, n, st))
        if side == "right":
            p, n, st = (a[::-1] for a in (p, n, st))
        chart = np.zeros((*p.shape[:2], 2))
        for draw, _ in finish.turn(p, n, chart, self.tint, side == "left", THICKNESS, (0,), grain=st):
            yield draw

    def thread(self, side, distance, part):
        """Stitches at one distance from a part of an edge."""
        chart = self.surface.line(self.name, side, distance)
        first, last = (int(round(k * (len(chart) - 1))) for k in part)
        chart = chart[first : last + 1]
        self.seed += 1
        p, n = take(self.outer, chart), unit(take(self.normal, chart))
        return running(studio(p), studio(n), 1.11 * self.tint, 4.6, 0.31, self.seed)

    def draw(self):
        yield from self.faces()
        seams, hems = borders(self.surface.layout)
        for (name, side), part in hems.items():
            if name == self.name:
                yield from self.edge(side)
                if not self.dagged:
                    yield self.thread(side, TURN - 1.6, part)
        for (name, side), part in seams.items():
            if name == self.name:
                yield self.thread(side, FELL - 1.0, part)


def leaves(depth, flat):
    """Rows and columns of a grid that ends in a row of round leaves. Between
    two of them the cloth is cut up in a narrow notch."""
    rows, cols = depth.shape
    fine = np.linspace(0.0, cols - 1.0, 3 * (cols - 1) + 1)
    along = np.r_[0.0, np.cumsum(length(np.diff(flat[0], axis=0)))]
    along = np.interp(fine, np.arange(cols), along)
    count = round(along[-1] / LEAF)
    away = np.abs(2.0 * ((along / along[-1] * count) % 1.0) - 1.0)
    notch = DAG * (1.0 - (1.0 - np.minimum(away, 1.0) ** 2.6) ** (1.0 / 2.6))
    chart = np.empty((rows, len(fine), 2))
    chart[..., 1] = fine
    # Only the cloth just above a notch gives way to it. Drawn up as far as the
    # neck, the long thin faces there would cut through the folds.
    share = np.linspace(0.0, 1.0, rows)
    for j, (c, d) in enumerate(zip(fine, notch, strict=True)):
        k = min(int(c), cols - 2)
        run = depth[:, k] + (c - k) * (depth[:, k + 1] - depth[:, k])
        up = share * run[-1]
        up = up + d * np.clip(1.0 - up / (2.5 * DAG), 0.0, 1.0) ** 2
        chart[:, j, 0] = np.interp(up, run, np.arange(rows))
    return chart


def tube(point, flat, tint, seed):
    """The tail, a flat tube that is turned in at its end."""
    n = finish.normal_at(point, loop=False)
    wide = length(flat[-1] - flat[0])
    share = np.linspace(0.0, 1.0, len(flat))[:, None]
    to_edge = np.minimum(share, 1.0 - share) * wide
    to_end = flat[-1, -1, 0] - flat[..., 0]
    bow = np.sqrt(ramp_round(to_edge / 7.0) * ramp_round(to_end / 5.0))
    thick = 0.5 * THICKNESS + 0.4 + (TUBE - 0.5 * THICKNESS - 0.4) * ramp(flat[..., 0], 0.0, 40.0)
    rng = np.random.default_rng(seed)
    for way in (1.0, -1.0):
        rough = 0.35 * gaussian_filter(rng.normal(size=flat.shape[:2]), 2.0) / 0.14
        p = studio(point + way * ((thick + rough) * bow)[..., None] * n)
        out = way * finish.normal_at(p, loop=False)
        colour = cote.dye(p, out, flat, np.broadcast_to(tint, p.shape))
        yield finish.surface(p, out, colour, way < 0.0, textile.grain(flat, 1.0))


def ramp_round(t):
    """A quarter of a circle from nothing to one."""
    t = np.clip(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 2


def net(motion, mantled=False):
    """Nodes of the cote at even angles round the neck and even heights, from
    the edge of its neck down. Above that edge the highest ones repeat.

    A mantle on his left shoulder follows the chest. A hood that lies on it has
    to do the same, and leaves the left sleeve alone."""
    x, y, z = (motion.points - [0.0, NECK, 0.0]).T
    use = ~(motion.sleeve & (x > 0.0)) if mantled else np.ones(len(x), bool)
    angle, far = np.arctan2(x, -y), np.hypot(x, y)
    turns = np.linspace(-np.pi, np.pi, ROUND + 1)[:-1]
    levels = np.arange(z.max(), z.max() - DOWN, -STEP)
    result = np.zeros((len(levels), ROUND), int)
    for j, a in enumerate(turns):
        aside = np.abs(np.angle(np.exp(1j * (angle - a)))) * far
        for i in range(len(levels))[::-1]:
            off = np.hypot(aside, z - levels[i])
            near = np.flatnonzero((off < 0.6 * STEP) & use)
            if len(near):
                # The outermost cloth there, not the ribs behind a sleeve.
                result[i, j] = near[np.argmax(far[near] - off[near])]
            elif i + 1 < len(levels):
                result[i, j] = result[i + 1, j]
            else:
                # Below a thin man's arm the cloth can be farther away.
                result[i, j] = np.argmin(np.where(use, off, np.inf))
    return levels, np.column_stack((result, result[:, 0]))


def riding(parts, motion, mantled=False):
    """Every point follows the net of the cote below it.

    The nearest place on the cote would jump from one side of the neck to the
    other, and the hood would tear there. Angle and height never jump."""
    levels, nodes = net(motion, mantled)
    for layer, v, t in parts:
        x, y, z = (v[:, :3] * 1000.0 - [0.0, NECK, 0.0]).T
        across = (np.arctan2(x, -y) / (2.0 * np.pi) + 0.5) * ROUND
        down = np.clip((levels[0] - z) / STEP, 0.0, len(levels) - 1.0)
        i = np.minimum(down.astype(int), len(levels) - 2)
        j = np.clip(across.astype(int), 0, ROUND - 1)
        share = np.rint(np.column_stack((across - j, down - i)) * 65535)
        corners = np.column_stack((nodes[i, j], nodes[i, j + 1], nodes[i + 1, j], nodes[i + 1, j + 1]))
        motion.maps.append(np.column_stack((corners, share)).astype("<u2"))
        yield layer, v, t


def over(coat, mantle):
    """What a hood lies on when a mantle covers part of the coat."""
    p, n = coat
    q, m = mantle
    away, k = cKDTree(q).query(p)
    up = np.einsum("ij,ij->i", q[k] - p, m[k])
    beside = np.sqrt(np.maximum(away**2 - up**2, 0.0))
    seen = (beside > 12.0) | (up < 0.0) | (np.einsum("ij,ij->i", n, m[k]) < 0.0)
    return np.concatenate((p[seen], q)), np.concatenate((n[seen], m))


def buttoned(coat, studs):
    """The coat with a low ridge along its buttons, which carry the hood."""
    p, n = coat
    away, _ = cKDTree(studs).query(p)
    return p + (STUD * np.exp(-((away / 17.0) ** 2)))[:, None] * n, n


def noble(folder, body, over, skin, motion, h, tint, lining, swatch, mantled):
    """A hood of fine wool with a lining of another colour and leaves cut along
    the edge of its cape. It can lie over a mantle."""
    under = Under(over, skin)
    cut = Cut(hem=under.girth + ROOM)
    seed, (surface, flat, tail, chart) = settled(cut, under, SEEDS)
    lay(folder, body, under, surface)

    def parts():
        for k, name in enumerate(flat):
            yield from Side(surface, name, np.array(tint), 100 * seed + 10 * k, np.array(lining), True).draw()
        yield from tube(tail, chart, np.array(tint), seed)

    worn = marks.marked(parts(), marks.tended(marks.hood, 0.3), h)
    item = write_item(folder, "hood", "dagged-hood", riding(worn, motion, mantled))
    motion.write(folder / "dagged-hood.cloth", item["vertices"], cloth=WADMAL, slit=0.0, rides=True)
    return dict(item, fabric="wool", swatch=swatch)


def lay(folder, body, under, surface):
    """Beard and hair lie behind the finished hood."""
    cloth = [surface.list(k) for k in (surface.point, surface.normal)]
    tuck.under(folder, body, cloth, under.top - 60.0)


def settled(cut, under, seeds, worn=False):
    """The first of these seeds with which the hood comes to rest. The cape can
    catch in the folds behind it or slide off."""
    for seed in seeds:
        try:
            return seed, hung(cut, under, seed, worn)
        except ValueError:
            continue
    raise ValueError("The hood does not settle on his shoulders")


def hung(cut, under, seed, worn=False):
    """The settled hood without its tail, the flat pieces, and the tail."""
    layout, flat, drape = settle(cut, under, seed, worn)
    grids = drape.grids()
    tail, chart = grids.pop("tail"), flat.pop("tail")
    surface = Hung(replace(layout, long=0), flat, grids)
    surface.raise_by(surface.even(relief(surface, seed)))
    surface.ease(both, least=0.35)
    return surface, flat, tail, chart


def make(folder, body, over, skin, motion, h, cloth, swatch, worn=False):
    """Hang a hood over a finished cote and bind it to the nodes of that.

    One that is worn on the head is for the light forms alone. There all cloth
    follows the joints, and here it would stay behind when the head turns.

    It shares the swatch of the cote. The same wool lies in both, the dye is in
    the colour of the points, and the game has room for four cloths on a man."""
    long, seed = KINDS[cloth]
    under = Under(over, skin)
    seed, whole = settled(Cut(hem=under.girth + ROOM, tail=long), under, (seed, *SEEDS), worn)
    surface, flat, tail, chart = whole
    lay(folder, body, under, surface)
    tint = DYES[cloth]

    def parts():
        for k, name in enumerate(flat):
            yield from Side(surface, name, tint, 100 * seed + 10 * k).draw()
        yield from tube(tail, chart, tint, seed)

    name = f"{cloth}-wool-hood"
    item = write_item(folder, "hood", name, riding(marks.marked(parts(), marks.hood, h), motion))
    motion.write(folder / (name + ".cloth"), item["vertices"], cloth=WADMAL, slit=0.0, rides=True)
    return dict(item, fabric="wool", swatch=swatch)
