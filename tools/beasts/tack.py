"""What a pony of 1368 wears, each thing by itself: halter, lead, bridle, reins, blanket and saddle.

Each lies on him and on what is below it already, along the lines of cord.py. What of it
is evidence and what is reconstruction stands in docs/engineering/people/horse.md.
"""
from typing import NamedTuple

import numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates
from scipy.spatial import cKDTree

import cord
import hair
import look
import pony
import rig
from coat import linear, noise, ramp, unit
from field import spline

X, Y, Z = np.eye(3)
# Out of the face, and down along it.
OUT, DOWN = pony.way(0, 0, -1), pony.way(0, 1, 0)


class Stuff(NamedTuple):
    """What a thing is made of. Its swatch covers `width` metres, gives back `mean` of the light and is `even` rough."""

    layer: str
    rough: float
    shine: float
    chart: str | None = None
    width: float = 1.0
    mean: float = 1.0
    even: float = 1.0


HIDE = Stuff("leather", 0.52, 0.039, "calfskin", 0.1024, 0.707, 0.584)
LINEN = Stuff("linen", 0.82, 0.028, "short-linen", 0.07658, 0.650, 0.816)
WOOL = Stuff("wool", 0.86, 0.028, "brown-twill", 0.0896, 0.690, 0.849)
WOOD = Stuff("wood", 0.60, 0.038, "ash", 0.32, 0.62, 0.62)
IRON = Stuff("metal", 0.42, 0.20)
HEMP = Stuff("other", 0.92, 0.028, "short-linen", 0.07658, 0.650, 0.816)


class Shop:
    """What the makers of all the things need to know of him."""

    def __init__(self, work):
        d = np.load(work / "body.npz")
        self.k = rig.Skeleton()
        self.skin = hair.Body(look.Sampler(pony.body(0.006, 0.0022)))
        self.tree, self.w = cKDTree(d["p"]), d["w"].astype(float)
        self.back = Back(self.skin)
        self.rand = np.random.default_rng(8)

    def on(self, s, d):
        """The place on the left of his head so far down the face and so far in from it."""
        return self.skin.land(pony.grown(pony.head(0.25, s, d))[None], -X)[0]

    def carried(self, p):
        """What carries the skin beside some places."""
        far, who = self.tree.query(p, 4)
        share = 1 / (far + 0.004) ** 2
        return (self.w[who] * (share / share.sum(1, keepdims=True))[..., None]).sum(1)

    def fixed(self, p, joint):
        out = np.zeros((len(p), len(self.k.names)))
        out[:, self.k[joint]] = 1
        return out

    def stiff(self, p):
        """Carried as a whole, as the skin is at the middle of it."""
        return np.repeat(self.carried(p.mean(0, keepdims=True)), len(p), 0)


class Back:
    """Places over his back: `y` along him, `s` down from the middle of the back over his left side, or right below zero."""

    def __init__(self, skin):
        self.y, self.s = np.arange(-0.460, 0.340, 0.006), np.arange(0, 0.60, 0.006)
        self.p = cord.drape(skin, self.y, self.s, 0.0)
        n = skin.out(self.p.reshape(-1, 3)).reshape(self.p.shape) * [1, 0, 1]
        n = gaussian_filter1d(gaussian_filter1d(n, 2, axis=0, mode="nearest"), 1.5, axis=1, mode="nearest")
        n[:, 0] = Z
        self.n = unit(n)

    def arc(self, p):
        """How far down from the middle of the back places beside the skin lie."""
        _, who = cKDTree(self.p[::3, ::2].reshape(-1, 3)).query(p * [1, 1, 1] * np.where(p[:, :1] < 0, [-1, 1, 1], 1))
        return np.tile(self.s[::2], len(self.y[::3]))[who]

    def rigid(self, low, high, clear):
        """The same for wood, which lies straight along him from one `y` to another and touches him where he is highest."""
        other = Back.__new__(Back)
        other.y, other.s, other.n = self.y, self.s, self.n
        here = (self.y >= low) & (self.y <= high)
        a = np.stack([np.ones(here.sum()), self.y[here]], 1)
        n = unit(np.repeat(gaussian_filter1d(self.n[here].mean(0), 3, axis=0, mode="nearest")[None], len(self.y), 0))
        p = np.stack([self.y * 0 + 1, self.y], 1) @ np.linalg.lstsq(a, self.p[here].reshape(here.sum(), -1), rcond=None)[0]
        p = p.reshape(self.p.shape)
        lack = ((self.p[here] - p[here]) * n[here]).sum(2).max(0)
        p[:, 0, 0] = 0
        other.p, other.n = p + n * (gaussian_filter1d(lack, 4, mode="nearest") + clear)[None, :, None], n
        return other

    def __call__(self, y, s, lift=0.0):
        y, s = np.broadcast_arrays(np.asarray(y, float), np.asarray(s, float))
        at = np.stack([(y - self.y[0]) / 0.006, np.abs(s) / 0.006]).reshape(2, -1)
        read = lambda v: np.stack([map_coordinates(v[..., i], at, order=1, mode="nearest") for i in range(3)], 1).reshape(*y.shape, 3)
        side = np.where(s < 0, -1.0, 1.0)[..., None] * X + Y + Z
        n = unit(read(self.n))
        return (read(self.p) + n * np.broadcast_to(lift, y.shape)[..., None]) * side, n * side


class Thing:
    """The parts of one thing, as the engine reads them."""

    def __init__(self, shop):
        self.shop, self.parts = shop, []

    def add(self, m, stuff, light, held, rough=0.0, dust=0.0, shine=None):
        row = np.zeros((len(m.p), 16), np.float32)
        row[:, 0:3], row[:, 4:7], row[:, 14] = m.p, m.n, -1
        row[:, 3] = np.clip((stuff.rough + rough) / stuff.even, 0.05, 1)
        row[:, 7] = (stuff.shine if shine is None else shine) * (1 - dust)
        row[:, 8:11] = np.clip(light / stuff.mean, 0, 0.95 if stuff.chart is None else 1.9)
        if stuff.chart:
            row[:, 12:14], row[:, 14] = m.uv / stuff.width, -3
        self.parts.append((stuff.layer, stuff.chart, row, m.t, rig.three(held)))

    def hide(self, m, held, tone=1.0, worn=0.0, uv=True):
        """Tanned leather, dark with grease, paler and smooth where it rubs."""
        if uv:
            # Not every strap is cut from the same place of the hide.
            m.uv = m.uv + self.shop.rand.random(2) * HIDE.width
        c = np.array([0.060, 0.023, 0.0105]) * tone
        n = 0.5 * noise(m.p, 0.05, 71) + 0.5 * noise(m.p, 0.012, 72)
        rub = np.clip(0.55 * m.edge + worn, 0, 1) * np.clip(0.7 + 0.6 * n, 0, 1)
        light = c * (1 + 0.22 * n)[:, None] * (1 + 0.75 * rub)[:, None]
        dust = np.clip(0.025 + 0.045 * noise(m.p, 0.03, 73), 0, 0.09) * (1 - rub)
        self.add(m, HIDE, light, held, -0.10 * rub + 0.03 * n, dust)

    def iron(self, m, held, bright=0.0, rough=0.0):
        """Forged iron: dark with scale and grease, bare where something rubs on it."""
        n = np.clip(0.5 + 0.6 * noise(m.p, 0.009, 74) + 0.35 * noise(m.p, 0.0028, 75), 0, 1)
        bare = np.clip(bright + 0.35 * n - 0.10, 0, 1)[:, None]
        light = linear((52, 47, 43)) * (1 - bare) + linear((96, 92, 88)) * bare
        rust = np.clip(1.6 * noise(m.p, 0.014, 76) - 0.75, 0, 0.6)[:, None] * (1 - bare)
        light = light * (1 - rust) + linear((92, 58, 38)) * rust
        self.add(m, IRON, light, held, rough + 0.16 * (1 - bare[:, 0]) + 0.25 * rust[:, 0] - 0.06 * bare[:, 0], 0.0, 0.09 + 0.25 * bare[:, 0])

    def rope(self, m, held, fuzz=0):
        """Hemp, grey from the weather, dark between its strands. Some fibres stand off."""
        deep = ramp(0.55, 1.0, m.edge) if m.edge.any() else np.full(len(m.p), 0.8)
        n = 0.6 * noise(m.p, 0.03, 77) + 0.4 * noise(m.p, 0.005, 78)
        light = linear((172, 152, 118)) * ((0.30 + 0.70 * deep) * (1 + 0.20 * n))[:, None]
        self.add(m, HEMP, light, held, 0.0, 0.0)
        if not fuzz:
            return
        r = self.shop.rand
        who = r.choice(np.flatnonzero(m.edge > 0.8), fuzz)
        s = np.linspace(0, 1, 4)[None, :, None]
        way = unit(m.n[who] + 0.9 * r.normal(0, 1, (fuzz, 3)))
        way = way + m.n[who] * np.maximum(0.2 - (way * m.n[who]).sum(1), 0)[:, None]
        bow = r.normal(0, 1, (fuzz, 3)) * 0.0035
        line = m.p[who][:, None] - 0.0004 * m.n[who][:, None] + way[:, None] * s * r.uniform(0.003, 0.010, (fuzz, 1, 1)) + bow[:, None] * s**2
        rows, t = hair.tubes(line, 0.00006 * r.uniform(0.7, 1.4, (fuzz, 1)) * np.ones((1, 4)), np.full(fuzz, 0.7))
        f = cord.Mesh(rows[:, 0:3].astype(float), rows[:, 4:7].astype(float), np.zeros((len(rows), 2)), t)
        self.add(f, HEMP, np.tile(linear((178, 160, 126)), (len(f.p), 1)), np.repeat(held[who], len(rows) // fuzz, 0))

    def cloth(self, m, stuff, light, held, dust=0.06):
        n = 0.6 * noise(m.p, 0.06, 79) + 0.4 * noise(m.p, 0.015, 80)
        self.add(m, stuff, light * (1 + 0.10 * n)[:, None], held, 0.0, np.clip(dust * (1 + 1.2 * n), 0, 0.5))

    def both(self, make):
        """The same on his left and on his right. `make` gets what turns a left mesh into the one for that side."""
        make(lambda m: m)
        make(lambda m: m.mirrored())

    def buckle(self, at, wide, held, turn=lambda m: m, wire=0.0019, long=0.62):
        """A frame of iron with a pin, on a strap at one place of its line."""
        p, t, n, b = at
        half = wide / 2 + 1.6 * wire
        a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
        r = (np.abs(np.cos(a)) ** 5 + np.abs(np.sin(a)) ** 5) ** (-1 / 5)
        ring = p + n * wire + b * (half * r * np.cos(a))[:, None] + t * (long * half * r * np.sin(a))[:, None]
        pin = p + n * (2.4 * wire) + t * np.linspace(-long * half, long * half * 1.12, 8)[:, None] + n * (0.6 * wire * np.sin(np.linspace(0, np.pi, 8)))[:, None]
        for m, bare in ((cord.rod(ring, wire, 8, True), 0.30), (cord.rod(pin, 0.72 * wire, 7), 0.45)):
            m = turn(m)
            self.iron(m, held(m.p), bare)

    def nails(self, places, normals, held, radius=0.0042, high=0.0022):
        for p, n in zip(places, normals):
            m = cord.dome(p, n, radius, high)
            self.iron(m, held(m.p), 0.35)

    def stitches(self, track, start, end, aside, high, held, turn=lambda m: m, apart=0.0052):
        """Waxed thread through a strap, in and out."""
        for s in np.arange(start, end, apart):
            p, t, n, b = track.at(s)
            a = np.linspace(-1, 1, 5)[:, None]
            line = p + b * aside + t * a * 0.36 * apart + n * (high + 0.0004 * (1 - 2.2 * a**4))
            m = turn(cord.rod(line, 0.00048, 5, caps=False))
            self.add(m, HEMP, np.tile(linear((150, 126, 92)), (len(m.p), 1)), held(m.p))


def mirrored(line):
    """The whole of a line that is given from his left to the middle."""
    return np.concatenate([line, line[-2::-1] * [-1, 1, 1]])


ROPE, RING, WIRE = 0.0055, 0.0190, 0.0029
LEAD = 0.0075


def noseband(shop):
    """It hangs a little loose under the jaw, for the ring lies between."""
    p = cord.girt(shop.skin, pony.grown(pony.head(0, 0.335, 0.095)), X, OUT, 0, 360, ROPE)
    deep = -(p - pony.grown(pony.head(0, 0.335, 0))) @ OUT
    return p - OUT * (0.013 * ramp(0.13, deep.max(), deep))[:, None]


def ring(shop):
    """The middle of the iron ring that hangs on the noseband."""
    p = noseband(shop)
    low = p[((p - pony.grown(pony.head(0, 0.335, 0))) @ OUT).argmin()] * [0, 1, 1]
    return low + Z * (ROPE - RING + WIRE)


def halter(shop):
    """Hemp rope: a noseband with a ring, and a cheek rope over the poll."""
    it, skin = Thing(shop), shop.skin
    nose = noseband(shop)
    it.rope(m := cord.rope(nose, ROPE, True, seed=2), shop.carried(m.p), 300)
    over = cord.Over(skin, ropes=[(nose, ROPE, True)])
    start = nose[np.abs(nose - shop.on(0.335, 0.108)).sum(1).argmin()]
    places = [start + DOWN * 0.014 - X * 0.004, start + X * 0.009, shop.on(0.30, 0.114), shop.on(0.26, 0.122), shop.on(0.19, 0.136), shop.on(0.13, 0.139),
              shop.on(0.085, 0.136), shop.on(0.045, 0.122), skin.land(np.array([[0.035, -0.976, 1.6]]), -Z)[0], skin.land(np.array([[0.0, -0.973, 1.6]]), -Z)[0]]  # fmt: skip
    line = cord.taut(over, mirrored(np.array(places)), ROPE, rounds=50)
    it.rope(m := cord.rope(line, ROPE, seed=3), shop.carried(m.p), 600)
    whole = cord.Track(over, line)
    end = whole.s[-1]
    for s in (0.034, end - 0.034):
        coil = cord.coil(whole, s, ROPE, 6, 0.0016)
        it.rope(m := cord.rod(coil, 0.0016, 7), shop.carried(m.p))
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    circle = ring(shop) + RING * (np.cos(a)[:, None] * Z + np.sin(a)[:, None] * Y)
    m = cord.rod(circle, WIRE, 10, True)
    held = shop.fixed(m.p, "jaw")
    it.iron(m, held, 0.40 * ramp(0.7, 1.0, np.abs(m.p[:, 2] - m.p[:, 2].mean()) / RING))
    return it


def hang(shop):
    """Where the lead rope goes through the ring: the middle of the rope when it hangs there."""
    return ring(shop) - Z * (RING - WIRE - LEAD)


def lead(shop):
    """A rope with an eye round the ring of the halter. It hangs down as if somebody had dropped it."""
    it, wire = Thing(shop), ring(shop) - Z * RING
    a = np.linspace(0, np.pi, 13)[:, None]
    far = WIRE + LEAD
    bow = wire + far * (np.cos(a) * X + np.sin(a) * Z)
    s = np.linspace(0, 1, 60)[1:, None]
    tail = wire + X * far * (1 - ramp(0.0, 0.10, s)) - Z * 0.62 * s
    tail = tail + X * 0.020 * np.sin(2.4 * s) * s + Y * 0.030 * s**2
    back = wire - X * far * (1 - ramp(0.0, 0.6, s[:9] * 9)) * 1.0 - Z * 0.62 * s[:9]
    line = cord.even(np.concatenate([tail[::-1], bow, back]), 0.004)
    held = lambda p: shop.fixed(p, "jaw")
    it.rope(m := cord.rope(line, LEAD, seed=4), held(m.p), 450)
    whole = cord.Track(cord.Air(), cord.even(tail, 0.004), out=Y)
    for s, turns in ((0.060, 7), (0.600, 6)):
        it.rope(m := cord.rod(cord.coil(whole, s, LEAD * (1.35 if s < 0.1 else 1.0), turns, 0.0018), 0.0018, 7), held(m.p))
    return it


STRAP, THICK = 0.0190, 0.0032
BIT, BAR = 0.0310, 0.0034
LIPS = 0.458, 0.110


def bit(shop):
    """The left ring of the snaffle: its middle, and the way out from the cheek."""
    n = unit(X + 0.20 * DOWN)
    # It hangs behind the corner of the lips, where the mouthpiece holds it.
    middle = shop.on(*LIPS) + BIT * unit(0.94 * -OUT + 0.34 * DOWN)
    a = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    u = unit(-DOWN - n * (-DOWN @ n))
    v = np.cross(n, u)
    circle = BIT * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * v)
    for _ in range(4):
        middle = middle + n * (BAR + 0.0010 - shop.skin.far(middle + circle).min())
    return middle, n, u, v, circle


def bridle(shop):
    """Leather: a headpiece with cheekpieces, browband and throatlatch, and a jointed snaffle."""
    it, skin = Thing(shop), shop.skin
    middle, n, u, v, circle = bit(shop)
    jaw = lambda p: shop.fixed(p, "jaw")
    corner = shop.on(*LIPS)
    top = middle + u * BIT
    places = [top - n * (BAR + 0.0035), shop.on(0.375, 0.106), shop.on(0.335, 0.104), shop.on(0.26, 0.106), shop.on(0.19, 0.110), shop.on(0.13, 0.112),
              shop.on(0.085, 0.108), shop.on(0.045, 0.098), skin.land(np.array([[0.035, -1.000, 1.6]]), -Z)[0], skin.land(np.array([[0.0, -0.997, 1.6]]), -Z)[0]]  # fmt: skip
    line = cord.taut(skin, mirrored(np.array(places)), 0.0002, rounds=40)
    whole = cord.Track(skin, line)
    end = whole.s[-1]
    it.hide(m := cord.strap(whole, STRAP, THICK), shop.carried(m.p))
    left = whole.part(0, 0.30)

    def side(turn):
        m, _ = cord.turned(left, BAR, 0.055, STRAP, THICK)
        it.hide(turn(m), shop.carried(m.p * (np.sign(turn(m).p[:, :1]) * X + Y + Z)))
        for aside in (-0.0065, 0.0065):
            it.stitches(left, 0.022, 0.050, aside, 2 * THICK + 0.0002, shop.stiff, turn)
        # The headpiece ends in a buckle on the cheek, and its point goes on below.
        p, t, m_, b = left.at(0.150)
        it.buckle((p + m_ * THICK, t, m_, b), STRAP, shop.stiff, turn)
        tip = left.part(0.085, 0.215)
        it.hide(turn(m := cord.strap(tip, STRAP * 0.94, THICK * 0.9, THICK, ends=(0.35, 1.0))), shop.carried(turn(m).p))
        low = cord.Track(cord.Air(), left.at(0.128)[0] + np.linspace(-0.55, 0.55, 9)[:, None] * STRAP * left.at(0.128)[3], out=left.at(0.128)[2])
        it.hide(turn(m := cord.strap(low, 0.0085, 0.0024, 2 * THICK)), shop.stiff(turn(m).p))
        m = turn(cord.rod(middle + circle, BAR, 10, True))
        it.iron(m, jaw(m.p), 0.45, -0.04)
        # The mouthpiece goes in at the corner of the lips.
        eye = middle + circle[np.linalg.norm(middle + circle - corner, axis=1).argmin()]
        m = turn(cord.rod(np.linspace(eye + n * 0.0060, eye - n * 0.0060, 7), [[0.0072, 0.0088]], 14, up=u))
        it.iron(m, jaw(m.p), 0.45)
        m = turn(cord.rod(np.linspace(eye - n * 0.003, corner * [0.35, 1, 1], 9), np.linspace(0.0068, 0.0050, 9), 12))
        it.iron(m, jaw(m.p), 0.7, -0.08)

    it.both(side)
    # The browband goes round the headpiece on both sides.
    over = cord.Over(skin, ropes=[(whole.p + whole.n * 0.0005, 0.0042, False)])
    brow = cord.girt(over, pony.grown(pony.head(0, 0.082, 0.112)), X, OUT, -5, 185, 0.0003)
    it.hide(m := cord.strap(cord.Track(over, brow), STRAP * 0.95, THICK, ends=(0.8, 0.8)), shop.carried(m.p))
    # The throatlatch hangs loose, so that he can bend his neck.
    throat = cord.girt(skin, np.array([0, -1.003, 1.270]), X, np.array([0, -0.030, 0.295]), -233, 53, 0.0003)
    slack = ramp(1.22, 1.09, throat[:, 2])[:, None]
    throat = throat - Z * 0.012 * slack + X * 0.004 * slack * np.sign(throat[:, :1])
    track = cord.Track(skin, throat)
    it.hide(m := cord.strap(track, 0.0125, 0.0026), shop.carried(m.p))
    p, t, m_, b = track.at(track.s[-1] - 0.095)
    it.buckle((p + m_ * 0.0026, t, m_, b), 0.0125, shop.stiff, wire=0.0016)
    return it


REIN, SOFT = 0.0160, 0.0030
# The left hand of a rider.
HANDS = np.array([0.030, -0.375, 1.430])


def reined(shop, places, rounds, body=None):
    """Both reins as one strap from ring to ring, and how far along each corner lies, from 0 at a ring to 1 in the middle."""
    middle, n, u, v, circle = bit(shop)
    v = v * np.sign(v @ -OUT)
    out = unit(n + 0.15 * u)
    half = spline(np.concatenate([[middle + v * BIT - n * (BAR + 0.0035)], places]), 80)
    line = cord.taut(body or shop.skin, mirrored(half), 0.0006, rounds=rounds)
    track = cord.Track(shop.skin, line, touch=0.02, soft=14)
    turn = ramp(0.16, 0.02, track.s)[:, None], ramp(track.s[-1] - 0.16, track.s[-1] - 0.02, track.s)[:, None]
    nn = track.n * (1 - turn[0] - turn[1]) + out * turn[0] + out * [-1, 1, 1] * turn[1]
    return cord.Track(shop.skin, line, out=unit(nn))


def reins(shop):
    """They lie over his neck in front of the withers, as when nobody holds them."""
    it, skin = Thing(shop), shop.skin
    top = skin.land(np.array([[0.0, -0.515, 1.6]]), -Z)[0]
    places = np.array([[0.108, -1.03, 0.985], [0.135, -0.86, 1.035], [0.142, -0.72, 1.115], [0.112, -0.60, 1.205], [0.060, -0.535, 1.27], top])
    track = reined(shop, places, 40)
    return strung(shop, it, track, lambda p: shop.carried(p))


def reins_held(shop):
    """They go to the hands of a rider, and the rest of them hangs down on his left."""
    it = Thing(shop)
    places = np.array([[0.100, -1.02, 1.085], [0.110, -0.80, 1.215], [0.075, -0.56, 1.345], HANDS, HANDS + [0.006, 0.020, -0.035]])
    track = reined(shop, places, 25)
    return strung(shop, it, track, lambda p: shop.fixed(p, "trunk"))


def strung(shop, it, track, rear):
    whole = track.s[-1]

    def held(p):
        # The skin of the neck carries them, except near the bit.
        s = track.s[cKDTree(track.p).query(p)[1]]
        near = ramp(0.30, 0.02, np.minimum(s, whole - s))[:, None]
        return shop.fixed(p, "jaw") * near + rear(p) * (1 - near)

    it.hide(m := cord.strap(track, REIN, SOFT), held(m.p), 0.9, 0.12)

    def side(turn):
        m, _ = cord.turned(track.part(0, 0.2), BAR, 0.060, REIN, SOFT)
        it.hide(turn(m), held(turn(m).p), 0.9)
        for aside in (-0.0052, 0.0052):
            it.stitches(track, 0.022, 0.055, aside, 2 * SOFT + 0.0002, held, turn)

    it.both(side)
    return it


# The blanket: how far it lies along him, how far down his sides, and how thick each of its layers is.
FRONT, REAR, DEEP, LAYER = -0.398, 0.238, 0.430, 0.0046


def covered(y, s, soft=0.012):
    """How high the blanket lies above the skin."""
    s = np.abs(s)
    return (2 * LAYER + 0.0012) * ramp(FRONT, FRONT + soft, y) * ramp(REAR, REAR - soft, y) * ramp(DEEP + 0.004, DEEP - soft, s)


def blanket(shop):
    """Undyed wool with two dark bands, folded once so that the fold lies in front."""
    it, r = Thing(shop), shop.rand
    s = np.linspace(-DEEP, DEEP, 147)
    back, half = np.linspace(REAR, FRONT + 0.006, 107), LAYER / 2
    # Down one layer, round the fold, and up the other.
    turn = np.linspace(0, np.pi, 9)[1:-1]
    y = np.concatenate([back, FRONT + 0.006 - (half + 0.0006) * np.sin(turn), back[::-1]])
    lift = np.concatenate([back * 0 + half + 0.0004, half + 0.0004 + (half + 0.0006) * (1 - np.cos(turn)), back * 0 + 3 * half + 0.0016])
    upper = np.concatenate([back * 0, 0.5 * (1 - np.cos(turn)), back * 0 + 1])
    face = np.concatenate([back * 0, turn, back * 0 + np.pi])
    yy, ss = np.meshgrid(y, s, indexing="ij")
    up = upper[:, None]
    # Its edges are not cut with a ruler, and the two layers do not lie exactly upon each other.
    free = ramp(FRONT + 0.10, REAR, yy)
    wave = lambda q, size, seed: noise(np.stack([q * 0 + seed, q, up * q * 0 + 3.1 * up], 2).reshape(-1, 3), size, 81).reshape(q.shape)
    yy = yy + free * (0.010 * wave(ss, 0.13, 0.2) - 0.012 * up)
    ss = ss * (1 + (0.016 * wave(yy, 0.16, 1.3) - 0.020 * up) * ramp(0.1, DEEP, np.abs(ss)))
    # Where no saddle holds it down, it lies in soft waves.
    loose = np.maximum(ramp(0.30, 0.42, np.abs(ss)), ramp(0.12, 0.22, yy)) * ramp(0.0, 0.03, REAR - yy + 0.03)
    q = np.stack([yy * 1.0, ss, 0 * yy], 2).reshape(-1, 3)
    soft = (0.5 + 0.5 * noise(q * [1, 0.55, 1], 0.075, 82).reshape(yy.shape)) ** 2
    p, n = shop.back(yy, ss, lift[:, None] + 0.0095 * loose * soft)
    out = n * -np.cos(face)[:, None, None] - Y * np.sin(face)[:, None, None]
    p = p + shop.back.n[0, 0] * 0
    m = cord.slab(p, out, half, np.stack([yy, ss], 2) + [0.013, 0.02]).smooth()
    # Of the lower layer and of what lies between the two one sees no more than the edges.
    rim = np.minimum(REAR - yy, DEEP - np.abs(ss))
    m = seen(m, (rim < 0.03) | (up > 0), rim < 0.03)
    ground, band = linear((150, 134, 110)), linear((62, 47, 38))
    a = np.abs(m.uv[:, 1] - 0.02)
    dark = np.maximum(ramp(0.004, 0.0, np.abs(a - 0.372) - 0.013), ramp(0.004, 0.0, np.abs(a - 0.335) - 0.004))[:, None]
    # Sweat and hair have darkened it where the horse has worn it longest.
    light = (ground * (1 - dark) + band * dark) * (1 - 0.12 * (0.5 + 0.5 * noise(m.p, 0.09, 83)))[:, None]
    under = ramp(0.34, 0.28, a) * ramp(0.20, 0.14, m.p[:, 1])
    held = shop.carried(m.p) * (1 - under[:, None]) + shop.fixed(m.p, "trunk") * under[:, None]
    it.cloth(m, WOOL, light, held, 0.08)
    return it


# The tree: how far its boards lie along him and down from his spine.
HEAD, TAIL, INNER, OUTER = -0.345, 0.165, 0.032, 0.150
PAD, BOARD = 0.0235, 0.0120
GIRTH, SLOT = -0.262, -0.190


def bow(back, y, lean, sides, low, high, thick, square=5.0):
    """An arch of wood over both boards. `low` and `high` are heights above the pads at places from the middle outwards."""
    s = np.linspace(-low[-1][0], low[-1][0], 131)
    a, b = (np.interp(np.abs(s), *zip(*rows)) for rows in (low, high))
    a, b = gaussian_filter1d(a, 3, mode="nearest"), gaussian_filter1d(b, 3, mode="nearest")
    y = y + sides * (s / 0.2) ** 2
    p, n = back(y, s, (a + b) / 2)
    up = unit(n + np.tan(np.radians(lean)) * Y * ramp(0.24, 0.08, np.abs(s))[:, None])
    p = p + Y * (np.tan(np.radians(lean)) * ((a + b) / 2 - 0.036) * ramp(0.24, 0.08, np.abs(s)))[:, None]
    size = np.stack([(b - a) / 2, np.interp(np.abs(s), *zip(*thick)) / 2], 1)
    return cord.rod(p, size, 28, up=up, square=square), p, up, size, s


def wooden(it, m, held, along, dark=1.0):
    """Ash wood that hands and grease have darkened. The grain runs with the first number of `uv`."""
    if along:
        m.uv = m.uv[:, ::-1].copy()
    n = 0.6 * noise(m.p, 0.07, 84) + 0.4 * noise(m.p, 0.02, 85)
    rub = ramp(0.2, 0.9, noise(m.p, 0.05, 86) + 0.4)
    light = linear((108, 76, 48)) * dark * (1 + 0.16 * n + 0.10 * rub)[:, None]
    it.add(m, WOOD, light, held, -0.10 * rub + 0.04 * n, 0.03)


def seen(m, above, below):
    """Without the faces that nobody can see: for each place of the sheet, whether its upper and its lower side stay."""
    # The sheet has two more rows and columns on each side, for its round edges.
    ok = np.concatenate([np.pad(side, 2, mode="edge").reshape(-1) for side in (above, below)])
    return cord.keep(m, ok[m.t].any(1))


def eased(a, b, count):
    """Numbers from one to the other that lie closer together at both ends."""
    v = np.linspace(-1, 1, count)
    return (a + b) / 2 + (b - a) / 2 * np.sign(v) * (1 - (1 - np.abs(v)) ** 1.7)


def saddle(shop):
    """A plain saddle to ride on: two bows and two boards of wood, pads of linen, a leather seat, girth, breast strap and irons."""
    it, back = Thing(shop), shop.back
    tree = back.rigid(HEAD, TAIL, 0.0)
    trunk = lambda p: shop.fixed(p, "trunk")
    front, frontal, up, size, s = bow(tree, -0.290, -8, 0.012, [(0, .052), (.030, .042), (.050, .0335), (.150, .0335), (.172, .028), (.222, .024)],
                                      [(0, .138), (.035, .134), (.066, .118), (.100, .086), (.135, .063), (.180, .050), (.222, .040)],
                                      [(0, .026), (.06, .030), (.15, .032), (.222, .026)])  # fmt: skip
    rear, reared, up2, size2, s2 = bow(tree, 0.098, 24, -0.042, [(0, .050), (.030, .042), (.050, .0335), (.150, .0335), (.172, .028), (.215, .024)],
                                       [(0, .172), (.045, .168), (.085, .148), (.120, .108), (.150, .072), (.185, .050), (.215, .040)],
                                       [(0, .020), (.08, .024), (.15, .028), (.215, .024)])  # fmt: skip
    for m in (front, rear):
        wooden(it, m, trunk(m.p), False)
    for line, way, half, at, side in ((frontal, up, size, s, -1), (reared, up2, size2, s2, 1), (reared, up2, size2, s2, -1)):
        # A line cut along the edge.
        keep = np.abs(at) < 0.165
        across = unit(np.cross(np.gradient(line, axis=0), way))
        across = across * np.sign(across[:, 1:2]) * side
        groove = line + way * (half[:, :1] - 0.010) + across * (half[:, 1:] * 0.985)
        m = cord.rod(groove[keep], 0.0011, 6)
        it.add(m, HEMP, np.tile(linear((46, 30, 20)), (len(m.p), 1)), trunk(m.p))

    def boards(turn):
        # The ends of a board are round.
        y, v = cord.corners(HEAD, TAIL, 0.042, 66), np.linspace(-1, 1, 25)
        yy, vv = np.meshgrid(y, v, indexing="ij")
        end, middle = np.minimum(yy - HEAD, TAIL - yy), (INNER + OUTER) / 2
        half = cord.cut_round(end, (OUTER - INNER) / 2, 0.042)
        aa = middle + vv * half
        p, n = tree(yy, aa, PAD + BOARD / 2)
        rim = np.minimum(end, half * (1 - np.abs(vv)))
        m = turn(seen(cord.slab(p, n, BOARD / 2, np.stack([yy, aa], 2)).smooth(), rim < 1, rim < 0.02))
        wooden(it, m, trunk(m.p), False, 0.8)
        # Linen stuffed with hair below them, down to the blanket. Its edge is round and its corners too.
        y, v = cord.corners(HEAD - 0.012, TAIL + 0.018, 0.050, 80), eased(-1, 1, 44)
        yy, vv = np.meshgrid(y, v, indexing="ij")
        end, middle = np.minimum(yy - y[0], y[-1] - yy), (INNER + OUTER) / 2 + 0.005
        half = cord.cut_round(end, (OUTER - INNER) / 2 + 0.015, 0.050)
        aa = middle + vv * half
        rim = np.minimum(end, half * (1 - np.abs(vv)))
        full = np.sqrt(np.clip(1 - (1 - np.clip(rim / 0.013, 0, 1)) ** 2, 0, 1))
        low, n = back(yy, aa, 0.0040)
        high, _ = tree(yy, aa, PAD + 0.0012)
        room = ((high - low) * n).sum(2)
        lump = 1 + 0.07 * noise(np.stack([yy, aa, 0 * yy], 2).reshape(-1, 3), 0.034, 87).reshape(yy.shape)
        m = cord.slab(low + n * room[..., None] * 0.5, n, np.maximum(0.5 * room * full * lump, 0.0006), np.stack([yy, aa], 2)).smooth()
        m = turn(seen(m, rim < 0.040, (rim < 0.020) & (aa < 0.06)))
        it.cloth(m, LINEN, np.tile(linear((158, 142, 114)), (len(m.p), 1)), trunk(m.p), 0.16)

    it.both(boards)
    seat(shop, it, tree, trunk)
    girth(shop, it, tree)
    it.both(lambda turn: flap(shop, it, tree, turn))
    it.both(lambda turn: leathers(shop, it, tree, turn))
    breast(shop, it, tree, trunk)
    return it


def seat(shop, it, tree, trunk):
    """Leather over straps and tow, from bow to bow, nailed to the boards on both sides."""
    a, v = np.linspace(-0.158, 0.158, 81), np.linspace(0, 1, 76)
    vv, aa = np.meshgrid(v, a, indexing="ij")
    y0, y1 = -0.283 + 0.010 * (aa / 0.2) ** 2, 0.108 - 0.045 * (aa / 0.2) ** 2
    yy = y0 + (y1 - y0) * vv
    high = np.interp(yy, [-.285, -.262, -.235, -.20, -.15, -.10, -.05, 0.0, .035, .062, .085, .108], [.106, .088, .073, .062, .0555, .053, .053, .058, .068, .082, .100, .122])
    high = gaussian_filter1d(high, 3, axis=0, mode="nearest")
    # Along the middle it is a little lower than on both sides of the spine.
    high = high - 0.004 * np.exp(-((aa / 0.020) ** 2)) * ramp(0.02, -0.04, yy) * ramp(-0.25, -0.18, yy)
    down = PAD + BOARD + 0.0022
    share = ramp(0.150, 0.035, np.abs(aa)) ** 0.8
    lift = down + (np.maximum(high, down) - down) * share
    crease = noise(np.stack([yy, aa * 0.35, 0 * yy], 2).reshape(-1, 3), 0.011, 88).reshape(yy.shape)
    lift = lift + 0.0006 * crease * ramp(0.02, 0.10, np.abs(aa)) * ramp(0.150, 0.12, np.abs(aa))
    p, n = tree(yy, aa, lift)
    # At the rear it leans back with the bow.
    p = p + Y * (np.tan(np.radians(18)) * np.maximum(lift - 0.050, 0) * ramp(0.03, 0.10, yy))[..., None]
    du, dv = np.gradient(p, axis=0), np.gradient(p, axis=1)
    n = np.cross(du, dv)
    n = unit(n * np.sign(n[..., 2:]))
    # One looks at it from below between the pads.
    m = seen(cord.slab(p, n, 0.0017, np.stack([aa, yy], 2)).smooth(), yy < 1, (np.abs(aa) < 0.10) | (np.abs(aa) > 0.145))
    rub = 0.55 * ramp(0.13, 0.04, np.abs(m.p[:, 0])) * ramp(-0.26, -0.18, m.p[:, 1]) * ramp(0.09, 0.02, m.p[:, 1])
    it.hide(m, trunk(m.p), 0.80, rub)
    rows = np.arange(-0.250, 0.070, 0.0235)
    for side in (1, -1):
        q, k = tree(rows, rows * 0 + side * 0.1470, down + 0.0016)
        it.nails(q, k, trunk)


def girded(y, s):
    """How high the band of the girth lies on what is below it."""
    return 0.0042 * ramp(0.038, 0.033, np.abs(y - GIRTH)) * ramp(0.12, 0.15, np.abs(s))


def flap(shop, it, tree, turn):
    """A sheet of leather between the rider's leg and the horse."""
    v, w = np.linspace(0, 1, 66), np.linspace(0, 1, 60)
    ww, vv = np.meshgrid(w, v, indexing="ij")
    ss = 0.128 + (0.335 - 0.128) * vv
    # Broader below, with round corners.
    y0, y1 = -0.283 - 0.030 * ramp(0.15, 0.8, vv), 0.020 + 0.012 * ramp(0.1, 0.8, vv)
    corner = 1 - np.sqrt(np.clip(1 - np.clip((vv - 0.70) / 0.30, 0, 1) ** 2.4, 0, 1))
    y0, y1 = y0 + 0.085 * corner, y1 - 0.105 * corner
    yy = y0 + (y1 - y0) * ww
    low, n = shop.back(yy, ss, covered(yy, ss) + girded(yy, ss) + 0.0030)
    high, _ = tree(yy, ss, PAD + BOARD + 0.0006)
    # It lies on the boards and bends down over their edge.
    share = ramp(0.215, 0.135, ss)[..., None]
    p = low * (1 - share) + high * share
    p = p + n * (0.0035 * ramp(0.2, 0.32, ss) * (0.5 + 0.5 * noise(np.stack([yy, ss * 0.5, 0 * yy], 2).reshape(-1, 3), 0.085, 89).reshape(yy.shape)))[..., None]
    p = gaussian_filter1d(gaussian_filter1d(p, 1.2, axis=0, mode="nearest"), 1.2, axis=1, mode="nearest")
    n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))
    n = unit(n * np.sign(n[..., :1]))
    rim = np.minimum(0.335 - ss, np.minimum(yy - y0, y1 - yy))
    m = turn(seen(cord.slab(p, n, 0.0019, np.stack([ss, yy], 2)).smooth(), rim < 1, rim < 0.05))
    free = (0.75 * ramp(0.18, 0.33, m.uv[:, 0] % 1))[:, None]
    held = shop.carried(m.p) * free + shop.fixed(m.p, "trunk") * (1 - free)
    it.hide(m, held, 0.95, 0.25 * ramp(0.18, 0.26, m.uv[:, 0]) * ramp(-0.05, -0.12, m.p[:, 1]))


def girth(shop, it, tree):
    """A band of hemp round his belly, with two straps and buckles on each side."""
    below = cord.Over(shop.skin, thick=[lambda p: covered(p[:, 1], shop.back.arc(p))])
    ends = np.degrees(np.arctan2(shop.back(GIRTH, 0.150, 0.012)[0][2] - 0.93, shop.back(GIRTH, 0.150, 0.012)[0][0]))
    line = cord.girt(below, np.array([0, GIRTH, 0.93]), X, Z, -180 - ends, ends, 0.0004)
    track = cord.Track(below, line)
    held = shop.carried
    band = track.part(0.245, track.s[-1] - 0.245)
    it.cloth(m := cord.strap(band, 0.066, 0.0036, 0.0002, 17, bend=0.9), LINEN, np.tile(linear((146, 126, 94)), (len(m.p), 1)), held(m.p), 0.20)

    def side(turn):
        half = track.part(track.s[-1] - 0.330, track.s[-1])
        half.p, half.t, half.n, half.b, half.s = half.p[::-1], -half.t[::-1], half.n[::-1], -half.b[::-1], half.s[-1] - half.s[::-1]
        for aside in (-0.0165, 0.0165):
            one = half.part(0, 0.330)
            one.p = one.p + Y * aside
            m = turn(cord.strap(one, 0.0225, 0.0032, 0.0050, ends=(1.0, 0.35)))
            it.hide(m, held(m.p))
            p, t, n, b = one.at(0.262)
            it.buckle((p + n * 0.0086, t, n, b), 0.0225, shop.stiff, turn, 0.0023)
            hold = one.at(0.286)
            loop = cord.Track(cord.Air(), hold[0] + np.linspace(-0.6, 0.6, 9)[:, None] * 0.0225 * hold[3], out=hold[2])
            it.hide(turn(m := cord.strap(loop, 0.010, 0.0024, 0.0072)), shop.stiff(turn(m).p))
        # The end of the band is held in a piece of leather.
        cap = half.part(0.240, 0.262)
        it.hide(turn(m := cord.strap(cap, 0.070, 0.0052, 0.0, 9, bend=0.9)), held(turn(m).p))

    it.both(side)


IRONS = 0.0600


def dropped(shop, tree):
    """How the leather of the stirrup hangs: over the flap, and straight down from where he is widest to the iron."""
    s = np.linspace(0.136, 0.41, 60)
    top = np.maximum(((tree(SLOT, s, PAD + BOARD + 0.0047 - 0.014 * ramp(0.156, 0.141, s))[0] - shop.back(SLOT, s)[0]) * shop.back(SLOT, s)[1]).sum(1) * ramp(0.215, 0.140, s), covered(SLOT + 0 * s, s) + 0.0115 * ramp(0.345, 0.325, s) * ramp(0.15, 0.17, s) + 0.002)
    p, n = shop.back(SLOT, s, gaussian_filter1d(top, 2, mode="nearest"))
    wide = p[:, 0].argmax()
    return p, n, wide, np.array([p[wide, 0] + 0.001, SLOT, FOOT + 0.1345])


def leathers(shop, it, tree, turn):
    """The stirrup: a double strap that comes out of the seat, and the iron."""
    joint = "stirrup-left" if turn_place(turn, X)[0] > 0 else "stirrup-right"
    held = lambda p: shop.fixed(p, joint)
    p, n, wide, low = dropped(shop, tree)
    line = np.concatenate([p[: wide + 1], np.linspace(p[wide], low, 40)[1:]])
    line = cord.even(line, 0.004, soft=3)
    out = np.concatenate([n[: wide + 1], np.repeat(X[None], 39, 0)])
    out = unit(gaussian_filter1d(np.stack([np.interp(np.linspace(0, 1, len(line)), np.linspace(0, 1, len(out)), out[:, i]) for i in range(3)], 1), 4, axis=0, mode="nearest"))
    # It is twisted below, so that the iron waits for the foot.
    far = np.append(np.linalg.norm(np.diff(line, axis=0), axis=1)[::-1].cumsum()[::-1], 0)
    a = np.radians(76) * ramp(0.200, 0.012, far)
    out = np.stack([out[:, 0] * np.cos(a) + out[:, 1] * np.sin(a), out[:, 1] * np.cos(a) - out[:, 0] * np.sin(a), out[:, 2]], 1)
    track = cord.Track(cord.Air(), line, out=out)
    wide_, thick, wire = 0.0265, 0.0032, 0.0032
    # Down, round the upper bar of the iron and up again behind itself.
    middle, flat = line + track.n * (thick + 0.0003), thick / 2 + 0.0003
    bar, round_ = middle[-1], wire + thick / 2 + 0.0002
    aside = (track.n * (flat + (round_ - flat) * ramp(0.026, 0.002, far))[:, None])[:-1]
    r = np.linspace(0, np.pi, 13)[:, None]
    ray = np.cos(r) * track.n[-1] - np.sin(r) * Z
    path = np.concatenate([middle[:-1] + aside, bar + round_ * ray, (middle[:-1] - aside)[::-1]])
    m = turn(cord.strap(cord.Track(cord.Air(), path, out=np.concatenate([track.n[:-1], ray, -track.n[-2::-1]])), wide_, thick, -thick / 2, bend=0.0))
    it.hide(m, held(m.p), 0.92, 0.10)
    q, t, m_, b = track.at(0.105)
    it.buckle((q + m_ * (2 * thick + 0.0006), t, m_, b), wide_, held, turn, 0.0024)
    tip = track.part(0.105, 0.215)
    it.hide(turn(m := cord.strap(tip, wide_ * 0.95, thick, 2 * thick + 0.0012, ends=(1.0, 0.35))), held(turn(m).p), 0.92)
    # The iron: an arch with an eye for the strap, and a tread.
    u, foot = unit(track.b[-1] * [1, 1, 0]), bar * [1, 1, 0] + Z * FOOT
    v = np.cross(Z, u)
    a = np.linspace(0, np.pi, 48)
    arch = foot + u * (IRONS * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.80)[:, None] + Z * (0.116 * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** 0.86)[:, None]
    m = turn(cord.rod(cord.even(arch, 0.004, soft=1), np.array([[0.0034, 0.0052]]).repeat(len(cord.even(arch, 0.004, soft=1)), 0), 12, up=v, square=3.0))
    it.iron(m, held(m.p), 0.25)
    c = np.linspace(-1, 1, 25)
    d = np.linspace(-1, 1, 9)
    cc, dd = np.meshgrid(c, d, indexing="ij")
    half = 0.0175 * (1 - 0.18 * np.abs(cc) ** 3)
    grid = foot + u * (cc * (IRONS + 0.002))[..., None] + v * (dd * half)[..., None] - Z * (0.004 * (1 - cc**2))[..., None]
    m = turn(cord.slab(grid, np.broadcast_to(Z, grid.shape), 0.0032, np.stack([cc, dd], 2) * 0.05))
    it.iron(m, held(m.p), 0.55 * ramp(0.95, 0.3, np.abs((m.p - turn_place(turn, foot)) @ u) / IRONS), -0.03)
    eye = bar - Z * 0.0100
    box = np.array([[-1, -1], [-1, 1], [1, 1], [1, -1]]) * [wide_ / 2 + 0.0045, 0.0100]
    ring_ = cord.even(eye + box[:, :1] * u + box[:, 1:] * Z, 0.0025, True, 1.2)
    m = turn(cord.rod(ring_, wire, 9, True))
    it.iron(m, held(m.p), 0.30)


def turn_place(turn, p):
    """Where a single place goes when a mesh is turned to the other side."""
    return turn(cord.Mesh(np.stack([p, p + X, p + Y]), np.array([Z, Z, Z]), np.zeros((3, 2)), np.array([[0, 1, 2]]))).p[0]


# How high the top of the tread hangs above the ground.
FOOT = 0.548


def breast(shop, it, tree, trunk):
    """A strap round his breast, so that the saddle does not slide back when he climbs."""
    skin, below = shop.skin, cord.Over(shop.skin, thick=[lambda p: covered(p[:, 1], shop.back.arc(p))])
    start = tree(-0.300, 0.196, 0.060)[0]
    places = [start, shop.back(-0.345, 0.225, 0.012)[0], skin.land(np.array([[0.4, -0.45, 1.045]]), -X)[0], skin.land(np.array([[0.4, -0.56, 0.995]]), -X)[0],
              skin.land(np.array([[0.150, -1.2, 0.965]]), Y)[0], skin.land(np.array([[0.09, -1.2, 0.952]]), Y)[0], skin.land(np.array([[0.0, -1.2, 0.950]]), Y)[0]]  # fmt: skip
    line = cord.taut(below, mirrored(np.array(places)), 0.0004, rounds=60)
    track = cord.Track(below, line, soft=8)
    free = lambda p: ramp(-0.36, -0.42, p[:, 1])[:, None]
    held = lambda p: shop.carried(p) * free(p) + trunk(p) * (1 - free(p))
    wide, thick = 0.0255, 0.0036
    it.hide(m := cord.strap(track, wide, thick), held(m.p))
    first = track.part(0, 0.3)

    def side(turn):
        m, bar = cord.turned(first, 0.0030, 0.060, wide, thick)
        it.hide(turn(m), held(turn(m).p))
        for aside in (-0.0085, 0.0085):
            it.stitches(first, 0.024, 0.054, aside, 2 * thick + 0.0002, held, turn)
        # A ring in a staple on the leg of the bow.
        n, t = first.n[0], first.t[0]
        a = np.linspace(0, 2 * np.pi, 32, endpoint=False)
        middle = bar - t * 0.0125
        m = turn(cord.rod(middle + (0.0125 * 1.25) * np.cos(a)[:, None] * np.cross(t, n) + 0.0125 * np.sin(a)[:, None] * t, 0.0029, 9, True))
        it.iron(m, trunk(m.p), 0.4)
        far = middle - t * 0.0125
        r = np.linspace(0, np.pi, 11)[:, None]
        m = turn(cord.rod(far + 0.0062 * (np.cos(r) * unit(np.cross(n, np.cross(t, n))) + np.sin(r) * n) - n * 0.0045, 0.0022, 8))
        it.iron(m, trunk(m.p), 0.25)
        p, t, n, b = first.at(0.150)
        it.buckle((p + n * thick, t, n, b), wide, shop.stiff, turn, 0.0023)
        tip = first.part(0.150, 0.262)
        it.hide(turn(m := cord.strap(tip, wide * 0.95, thick * 0.9, thick, ends=(1.0, 0.35))), held(turn(m).p))
        q = first.at(0.190)
        loop = cord.Track(cord.Air(), q[0] + np.linspace(-0.57, 0.57, 9)[:, None] * wide * q[3], out=q[2])
        it.hide(turn(m := cord.strap(loop, 0.0095, 0.0024, 2 * thick)), shop.stiff(turn(m).p))

    it.both(side)


THINGS = {"halter": halter, "lead": lead, "bridle": bridle, "reins": reins, "reins-held": reins_held, "blanket": blanket, "saddle": saddle}


def points(shop):
    """The places that a rider, a groom or a rope needs, on his left."""
    tree = shop.back.rigid(HEAD, TAIL, 0.0)
    return {"halter": hang(shop), "bit": bit(shop)[0], "seat": tree(-0.07, 0.0, 0.0510)[0], "tread": dropped(shop, tree)[3] * [1, 1, 0] + FOOT * Z, "hands": HANDS * [0, 1, 1]}


def sections(thing):
    """All the parts in one mesh, sorted by layer and swatch: corners, faces, what carries them, and the length of each section."""
    groups = {}
    for layer, chart, row, t, held in thing.parts:
        groups.setdefault((layer, chart), []).append((row, t, held))
    rows, faces, hold, out, first = [], [], [], [], 0
    for (layer, chart), parts in groups.items():
        count = 0
        for row, t, held in parts:
            # Some corners of a strap that ends have no face.
            used, t = np.unique(t, return_inverse=True)
            rows.append(row[used])
            hold.append(held[used])
            faces.append(t.reshape(-1, 3) + first)
            first += len(used)
            count += len(faces[-1])
        out.append({"layer": layer, "triangles": count} | ({"chart": chart} if chart else {}))
    return np.concatenate(rows), np.concatenate(faces), np.concatenate(hold), out


def ash(size=(1024, 512), seed=9):
    """A swatch of ash wood, sawn along the grain, that repeats: colour, relief and finish."""
    r = np.random.default_rng(seed)
    w, h = size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    turn = 2 * np.pi
    bow = 9 * np.sin(turn * (x / w + 0.2)) + 4 * np.sin(turn * (2 * x / w + 3 * y / h)) + 2 * np.sin(turn * (3 * x / w - 2 * y / h + 0.6))
    ring = np.sin(turn * (y + bow) / h * 13 + 1.8 * np.sin(turn * (y + bow) / h * 2) + 0.9 * np.sin(turn * (y + bow) / h * 5 + 2))
    early = ramp(0.35, 0.95, ring)

    def streaks(wide, long, count):
        a = r.standard_normal((h, w))
        a = gaussian_filter1d(gaussian_filter1d(a, wide, axis=0, mode="wrap"), long, axis=1, mode="wrap")
        a = map_coordinates(a, [(y + bow) % h, x], order=1, mode="grid-wrap")
        return a / a.std()

    fine, broad = streaks(0.7, 22, 0), streaks(5, 90, 0)
    # The pores of the early wood are open and dark.
    pore = ramp(1.1, 2.2, streaks(0.75, 9, 0)) * (0.25 + 0.75 * early)
    light = 0.62 * (1 + 0.055 * fine + 0.07 * broad - 0.13 * early) * (1 - 0.50 * pore)
    light = light * 0.62 / light.mean()
    warm = np.stack([1 + 0.02 * early, np.ones_like(early), 1 - 0.05 * early - 0.08 * pore], 2)
    high = 0.00003 * fine - 0.00012 * pore - 0.00004 * early
    step = WOOD.width / w
    du, dv = ((np.roll(high, -1, k) - np.roll(high, 1, k)) / (2 * step) for k in (1, 0))
    n = unit(np.stack([-du, -dv, np.ones_like(du)], 2))
    rough = 0.62 * (1 + 0.05 * fine * 0.5 + 0.18 * pore)
    code = lambda v: np.round(np.clip(v, 0, 1) * 255).astype(np.uint8)
    from coat import picture

    return [code(picture(light[..., None] * warm)), code(0.5 * n + 0.5), code(np.stack([np.ones_like(rough), rough, 0 * rough], 2))]
