"""The colour, the grain and the shine of the skin, by the place on the body.

Nothing here knows about a chart. The same places give the short coat its
direction, its length and its colour later on.
"""
import numpy as np
import torch
from scipy.spatial import cKDTree

import pony
import rig
from field import read


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def linear(rgb):
    """From the 0 to 255 of a picture to light."""
    c = np.asarray(rgb, np.float32) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def picture(light):
    c = np.clip(light, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def noise(p, size, seed):
    """Soft random numbers from -1 to 1 that change over `size` metres."""
    q = p / size + np.array([seed * 7.31 + 100, seed * 3.17 + 100, seed * 5.93 + 100])
    i = np.floor(q).astype(np.int64)
    f = (q - i).astype(np.float32)
    f = f * f * f * (f * (f * 6 - 15) + 10)
    out = np.zeros(len(p), np.float32)
    for k in range(8):
        c = np.array([k & 1, k >> 1 & 1, k >> 2])
        j = i + c
        h = (j[:, 0] * 73856093 ^ j[:, 1] * 19349663 ^ j[:, 2] * 83492791 ^ seed * 2654435761) & 0xFFFFFFFF
        h = (h ^ h >> 15) * 2246822519 & 0xFFFFFFFF
        h = (h ^ h >> 13) & 0xFFFF
        w = np.prod(np.where(c, f, 1 - f), axis=1)
        out += w * (h.astype(np.float32) / 32767.5 - 1)
    return out


class Place:
    """Where some places lie on the body, with soft borders between its parts."""

    def __init__(self, p, n):
        self.p, self.n = p, n
        self.x, self.y, self.z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
        self.s, self.d = rig.head_axes(p)
        front = (p[:, 1] + 0.945) * -0.970 + (p[:, 2] - 1.32) * -0.2425
        self.head = ramp(-0.05, 0.05, front) * ramp(0.90, 0.95, self.z)
        self.neck = ramp(-0.10, 0.10, (p[:, 1] + 0.60) * -0.82 + (p[:, 2] - 1.07) * 0.57) * (1 - self.head)
        self.rump = ramp(0.18, 0.42, self.y)
        self.low = 1 - ramp(0.62, 0.84, self.z)
        side = np.where(p[:, :1] < 0, -1, 1) * [1, 0, 0] + [0, 1, 1]
        q = pony.NAPE + (p * side - pony.NAPE) / pony.HEAD - pony.EAR
        up = q @ pony.EAR_WAY
        off = np.linalg.norm(q - up[:, None] * pony.EAR_WAY, axis=1)
        self.ear = ramp(0.000, 0.022, up) * (1 - ramp(0.040, 0.050, off)) * self.head
        self.ear_up = up
        # Inside the shell of the ear the skin looks at its axis.
        inward = (n * side) @ unit(pony.EAR_OPEN)
        self.shell = ramp(0.1, 0.5, inward) * (1 - ramp(0.018, 0.026, off)) * self.ear
        self.ear_deep = self.shell * np.maximum(0.8 * ramp(0.62, 0.95, inward), ramp(0.060, 0.025, up))
        tail = ramp(0.615, 0.655, self.y) * (1 - ramp(0.040, 0.055, self.x))
        self.tail = tail * ramp(0.78, 0.82, self.z) * (1 - ramp(1.10, 1.17, self.z))
        self.eye = np.linalg.norm(q + pony.EAR - pony.EYE, axis=1)
        self.rim = self.slit(q + pony.EAR - pony.EYE)
        self.horn, self.sole = np.zeros(len(p), np.float32), np.zeros(len(p), np.float32)
        self.crown = np.full(len(p), 1.0, np.float32)
        for toe, heel, slope in ((-0.597, -0.480, 52), (0.435, 0.548, 54)):
            front, rear = pony.crown(toe, heel, slope)
            m = np.array([(rear - front)[1], -(rear - front)[0]])
            m = m / np.linalg.norm(m)
            below = (self.y - front[0]) * m[0] + (self.z - front[1]) * m[1]
            here = (np.abs(self.y - (toe + heel) / 2) < 0.16) & (self.z < 0.14)
            self.crown = np.where(here, -below, self.crown)
        self.horn = ramp(0.0010, -0.0010, self.crown)
        self.sole = self.horn * ramp(-0.45, -0.75, n[:, 2]) * ramp(0.030, 0.024, self.z)


    def slit(self, q):
        """The bare rims of the lids: 1 at the slit between them, 0 a few millimetres from it."""
        out, near = np.zeros(len(q), np.float32), np.flatnonzero(self.eye < 0.036)
        g, a, u = q[near] @ pony.LIDS.g, q[near] @ pony.LIDS.a, q[near] @ pony.LIDS.u
        across = np.degrees(np.arctan2(a, g))
        high = np.degrees(np.arcsin(np.clip(u / self.eye[near], -1, 1)))
        top, low = (read(v) for v in pony.LIDS.edges(torch.tensor(across)))
        ends = ramp(-68, -56, across) * ramp(75, 63, across) * ramp(0.0345, 0.0305, self.eye[near])
        out[near] = ramp(15, 6, np.maximum(high - top, low - high)) * ends
        return out


def flow(b):
    """Which way the coat lies, along the skin."""
    way = np.tile(np.array([0, 0.88, -0.47]), (len(b.p), 1))
    side = np.where(b.p[:, 0] < 0, -1, 1)

    def mix(share, to):
        return way * (1 - share[:, None]) + np.asarray(to, float) * share[:, None]

    way = mix(b.rump, [0, 0.42, -0.90])
    way = mix(ramp(1.02, 1.22, b.z) * ramp(0.35, 0.85, b.n[:, 2]) * (1 - b.neck), [0, 1, 0])
    way = mix(b.neck, [0, 0.62, -0.78])
    way = mix(ramp(-0.42, -0.66, b.y) * ramp(1.05, 0.90, b.z), [0, 0.15, -1])
    way = mix(ramp(-0.35, -0.80, b.n[:, 2]) * ramp(0.60, 0.75, b.z), [0, 1, -0.1])
    way = mix(b.low, [0, 0.10, -1])
    face = np.zeros_like(way)
    face[:, 1:] = pony.ALONG + ramp(0.07, 0.20, b.d)[:, None] * 0.55 * pony.DEEP
    face[:, 0] = side * 0.10
    way = way * (1 - b.head[:, None]) + face * b.head[:, None]
    ear = pony.EAR_WAY * np.stack([side, np.ones_like(side), np.ones_like(side)], 1)
    way = way * (1 - b.ear[:, None]) + ear * b.ear[:, None]
    way = mix(b.tail, [0, 0.2, -1])
    # Nobody has combed him.
    stir = np.stack([noise(b.p, 0.07, 60 + i) for i in range(3)], 1)
    way = unit(way) + 0.16 * stir
    return unit(way - b.n * (way * b.n).sum(1, keepdims=True))


BAY = {
    "body": (96, 59, 36), "red": (108, 60, 33), "pale": (138, 100, 68), "dark": (52, 32, 23), "point": (23, 18, 16),
    "skin": (38, 32, 30), "horn": (80, 69, 57), "horn-dark": (40, 34, 30), "shell": (140, 113, 88),
}  # fmt: skip


def colours(b, kind=BAY):
    """Light that the skin gives back, how rough it is, and how strongly hairs show on it."""
    c = {name: linear(v) for name, v in kind.items()}
    out = np.tile(c["body"], (len(b.p), 1)).astype(np.float32)
    big, middle, small = noise(b.p, 0.22, 1), noise(b.p, 0.06, 2), noise(b.p, 0.018, 3)
    stain = 0.6 * big + 0.3 * middle + 0.1 * small

    def paint(share, name):
        out[:] = out + (c[name] - out) * np.clip(share, 0, 1)[:, None]

    paint(0.5 + 0.7 * stain, "red")
    # Dark along the back and the crest, pale where the sun never comes.
    paint(0.60 * ramp(1.05, 1.27, b.z + 0.05 * stain) * ramp(0.1, 0.8, b.n[:, 2]) * (1 - b.head), "dark")
    under = ramp(0.0, -0.8, b.n[:, 2]) * ramp(0.58, 0.68, b.z) * (1 - b.head) * (1 - 0.6 * b.neck)
    paint(0.55 * under, "pale")
    flank = np.exp(-((b.y - 0.20) / 0.10) ** 2 - ((b.z - 0.80) / 0.10) ** 2)
    paint(0.30 * flank, "pale")
    # Black legs. The border runs up in front and is uneven.
    edge = 0.055 * stain + 0.02 * small
    front, back = b.y < 0, b.y >= 0
    shin = np.where(front, ramp(0.54, 0.40, b.z + edge), ramp(0.63, 0.47, b.z + edge - 0.25 * (b.y - 0.55)))
    paint(0.45 * np.where(front, ramp(0.68, 0.44, b.z + edge), ramp(0.78, 0.52, b.z + edge)) * (b.z < 0.80), "dark")
    paint(shin * (b.z < 0.70), "point")
    # The head is a little darker towards the muzzle, which is nearly black.
    paint(b.head * 0.35 * ramp(0.20, 0.42, b.s + 0.03 * stain), "dark")
    paint(b.head * ramp(0.375, 0.470, b.s + 0.05 * stain + 0.10 * (b.d - 0.06)), "point")
    paint(b.head * 0.65 * ramp(0.052, 0.028, b.eye), "dark")
    paint(0.40 * ramp(0.0330, 0.0275, b.eye), "skin")
    paint(b.rim, "skin")
    paint(b.ear * ramp(0.10, 0.17, b.ear_up), "point")
    paint(0.85 * b.shell, "shell")
    paint(0.85 * b.ear_deep, "skin")
    paint(0.9 * b.tail, "point")
    # Bare skin on the nose and the lips.
    nose = b.head * ramp(0.478, 0.505, b.s + 0.03 * stain)
    paint(nose, "skin")
    # The horny warts on the inner side of each leg.
    for y, z, size in ((-0.450, 0.445, 0.017), (0.590, 0.395, 0.012)):
        far = np.hypot((b.y - y) / 0.6, b.z - z) / size
        paint(0.6 * ramp(1.15, 0.85, far) * (b.n[:, 0] * np.sign(b.p[:, 0]) < -0.3), "horn-dark")
    rough = np.full(len(b.p), 0.62, np.float32) + 0.05 * middle
    hair = 1 - 0.75 * nose
    rough += nose * -0.14
    # Horn grows in rings, and streaks run from the crown to the ground.
    ring = noise(np.stack([b.crown, b.p[:, 0] * 0.05, b.y * 0.05], 1), 0.0062, 8)
    angle = np.arctan2(b.p[:, 0] - np.sign(b.p[:, 0]) * 0.107, b.y - np.where(front, -0.52, 0.51))
    turn = np.stack([np.cos(angle) * 0.05, np.sin(angle) * 0.05, b.z * 0.06], 1)
    lines = 0.6 * noise(turn, 0.0075, 9) + 0.4 * noise(turn, 0.0034, 11)
    horn = c["horn-dark"] + (c["horn"] - c["horn-dark"]) * np.clip(0.40 + 0.25 * noise(b.p, 0.03, 10) + 0.45 * lines + 0.16 * ring, 0, 1)[:, None]
    # It is scuffed and pale near the ground.
    horn = horn * (1 + 0.55 * ramp(0.030, 0.008, b.z + 0.006 * middle)[:, None])
    out[:] = out + (horn - out) * b.horn[:, None]
    out[:] = out + (linear((82, 72, 62)) - out) * (0.8 * b.sole)[:, None]
    rough = rough + (0.46 + 0.10 * ramp(0.03, 0.01, b.z) - rough) * b.horn
    # The periople, a dull pale band below the hair.
    band = ramp(-0.010, -0.002, b.crown) * b.horn
    out[:] = out * (1 + 0.35 * band[:, None])
    hair = hair * (1 - b.horn)
    # Dust of the yard on the legs.
    dust = 0.20 * ramp(0.42, 0.02, b.z) * np.clip(0.5 + noise(b.p, 0.05, 12) + 0.5 * small, 0, 1)
    out[:] = out + (linear((122, 106, 84)) - out) * dust[:, None]
    return out, np.clip(rough, 0.05, 1), hair


def shine(b):
    """How much of the light comes straight back. Hair throws it about, wet skin and horn do not."""
    return 0.018 + 0.022 * np.maximum(b.horn, b.head * ramp(0.478, 0.505, b.s))


STEP = 0.00036


def tile(size=1024, seed=5):
    """A sheet of short hairs that all lie along its rows, and repeats: tone, and slope along and across."""
    r = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    turn = 2 * np.pi / size
    bow = 5.0 * np.sin(turn * (2 * x + 3 * y)) + 3.0 * np.sin(turn * (5 * x - 4 * y) + 1.3) + 1.6 * np.sin(turn * (11 * x + 7 * y) + 4)
    from scipy.ndimage import convolve1d, gaussian_filter1d, map_coordinates

    def strands(wide, long):
        a = gaussian_filter1d(r.standard_normal((size, size)), wide, axis=0, mode="wrap")
        k = np.hanning(int(long) * 2 + 1) * np.linspace(0.6, 1.4, int(long) * 2 + 1)
        a = convolve1d(a, k / k.sum(), axis=1, mode="wrap")
        a = map_coordinates(a, [y + bow, x], order=1, mode="grid-wrap")
        return a / a.std()

    fine, locks = strands(0.75, 26), strands(2.6, 44)
    tone = 0.72 * fine + 0.55 * locks
    height = 0.000040 * fine + 0.000085 * locks
    along = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * STEP)
    across = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * STEP)
    return np.stack([tone, along, across], 2).astype(np.float32)


class Grain:
    """Lays pieces of the sheet along the coat everywhere, softly over each other."""

    def __init__(self, p, n, count=9000, seed=3):
        r = np.random.default_rng(seed)
        pick = r.choice(len(p), count, replace=False)
        self.p, self.n = p[pick], n[pick]
        self.way = flow(Place(self.p, self.n))
        self.across = np.cross(self.n, self.way)
        self.start = r.random((count, 2)) * 1024
        self.tree = cKDTree(self.p)
        self.sheet = tile()

    def __call__(self, p, n):
        """Tone, and the slope of the relief as a direction in space."""
        far, who = self.tree.query(p, 5, workers=-1)
        # A place on the other side of a thin ear does not count.
        far = far + 0.05 * (np.einsum("ijk,ik->ij", self.n[who], n) < 0.2)
        last = far.max(1, keepdims=True)
        w = np.clip(last - far, 1e-9, None) ** 3
        w /= np.sqrt((w * w).sum(1, keepdims=True))
        tone, slope = np.zeros(len(p), np.float32), np.zeros((len(p), 3), np.float32)
        size = len(self.sheet)
        for k in range(5):
            i = who[:, k]
            q = p - self.p[i]
            a = (q * self.way[i]).sum(1) / STEP + self.start[i, 0]
            c = (q * self.across[i]).sum(1) / STEP + self.start[i, 1]
            ia, ic = np.floor(a).astype(np.int64), np.floor(c).astype(np.int64)
            fa, fc = (a - ia)[:, None], (c - ic)[:, None]
            get = lambda u, v: self.sheet[(ic + v) % size, (ia + u) % size]
            s = (get(0, 0) * (1 - fa) + get(1, 0) * fa) * (1 - fc) + (get(0, 1) * (1 - fa) + get(1, 1) * fa) * fc
            tone += w[:, k] * s[:, 0]
            slope += w[:, k : k + 1] * (s[:, 1:2] * self.way[i] + s[:, 2:3] * self.across[i])
        return tone, slope
