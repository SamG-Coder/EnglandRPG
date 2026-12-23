"""The colour, the grain and the shine of the skin, by the place on the body.

One chart holds what every pony of this shape has in common: the hairs one by one, the
shade between the muscles, bare skin and horn. It serves both halves of him. What makes
him a bay or a grey, his star and the mud of the yard lie on the corners of the mesh.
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


def beside(q, line):
    """How far places lie from a line in the same plane, and how far along it, from 0 to 1."""
    best, share = np.full(len(q), 9.0), np.zeros(len(q))
    steps = np.linalg.norm(np.diff(line, axis=0), axis=1)
    for k, (a, b) in enumerate(zip(line[:-1], line[1:])):
        t = np.clip((q - a) @ (b - a) / steps[k] ** 2, 0, 1)
        far = np.linalg.norm(q - a - t[:, None] * (b - a), axis=1)
        share = np.where(far < best, (steps[:k].sum() + t * steps[k]) / steps.sum(), share)
        best = np.minimum(best, far)
    return best, share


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
        self.rim, self.fold = self.slit(q + pony.EAR - pony.EYE)
        # The bare furrow from the front corner of the eye towards the nose.
        far, share = beside((q + pony.EAR)[:, 1:], pony.TEAR)
        self.tear = ramp(0.0050, 0.0022, far + 0.0015 * share) * (self.eye < 0.055) * self.head
        self.crown = np.full(len(p), 1.0, np.float32)
        for toe, heel, _, slope in (pony.FORE, pony.HIND):
            front, rear = pony.crown(toe, heel, slope)
            m = np.array([(rear - front)[1], -(rear - front)[0]])
            m = m / np.linalg.norm(m)
            below = (self.y - front[0]) * m[0] + (self.z - front[1]) * m[1]
            here = (np.abs(self.y - (toe + heel) / 2) < 0.16) & (self.z < 0.14)
            self.crown = np.where(here, -below, self.crown)
        self.horn = ramp(0.0010, -0.0010, self.crown)
        self.sole = self.horn * ramp(-0.45, -0.75, n[:, 2]) * ramp(0.030, 0.024, self.z)
        # Bare skin on the nose and the lips.
        self.nose = self.head * ramp(0.474, 0.505, self.s + 0.02 * noise(p, 0.05, 31))
        # Which way is outwards from the middle of him: 1 on the outer side of a leg, -1 on the inner one.
        self.outer = n[:, 0] * np.where(p[:, 0] < 0, -1, 1)

    def slit(self, q):
        """The bare rims of the lids: 1 at the slit between them, 0 some millimetres from it. And the fold of the upper lid."""
        out, fold, near = np.zeros(len(q), np.float32), np.zeros(len(q), np.float32), np.flatnonzero(self.eye < 0.038)
        g, a, u = q[near] @ pony.LIDS.g, q[near] @ pony.LIDS.a, q[near] @ pony.LIDS.u
        across = np.degrees(np.arctan2(a, g))
        high = np.degrees(np.arcsin(np.clip(u / self.eye[near], -1, 1)))
        top, low = (read(v) for v in pony.LIDS.edges(torch.tensor(across)))
        rear, front = pony.LIDS.rear, pony.LIDS.front
        ends = ramp(-rear - 14, -rear - 2, across) * ramp(front + 9, front - 3, across) * ramp(0.0345, 0.0305, self.eye[near])
        out[near] = np.where(high > 0.5 * (top + low), ramp(10, 4, high - top), ramp(19, 10, low - high)) * ends
        crease = np.interp(across, *zip(*pony.FOLD))
        fold[near] = np.exp(-(((high - crease) / 3.4) ** 2)) * ramp(-62, -30, across) * ramp(64, 40, across)
        return out, fold


# Where the hair turns about a point: the place on his left, how far it reaches, how much it swirls.
WHORLS = (
    (pony.grown(pony.head(0, 0.165, -0.006)), 0.050, 0.0),
    (np.array([0.225, 0.190, 0.955]), 0.075, 0.7),
    (np.array([0.075, -0.708, 0.815]), 0.032, -0.5),
)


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
    way = unit(way)
    left = np.stack([side, np.ones_like(side), np.ones_like(side)], 1)
    for centre, reach, swirl in WHORLS:
        q = b.p * left - centre
        far = np.linalg.norm(q, axis=1)
        m = b.n * left
        from_it = unit(q - m * (q * m).sum(1, keepdims=True))
        turn = unit(from_it + swirl * np.cross(m, from_it)) * left
        way = mix(np.exp(-((far / reach) ** 2)), turn)
    # Nobody has combed him.
    stir = np.stack([noise(b.p, 0.07, 60 + i) for i in range(3)], 1)
    way = unit(way) + 0.16 * stir
    return unit(way - b.n * (way * b.n).sum(1, keepdims=True))


# Sun and soil as they come from a picture, 0 to 255. `mane` goes from the root of a hair to its bleached end.
COATS = {
    "bay": {
        "body": (98, 57, 29), "red": (112, 66, 32), "pale": (142, 101, 63), "dark": (50, 31, 20), "point": (27, 21, 18),
        "nose": (42, 35, 32), "shell": (150, 118, 88), "mane": ((23, 19, 18), (92, 60, 38)),
    },
    "grey": {
        "body": (132, 130, 128), "red": (150, 147, 143), "pale": (186, 182, 175), "dark": (104, 102, 102), "point": (70, 68, 69),
        "nose": (72, 65, 65), "shell": (150, 142, 134), "mane": ((70, 67, 67), (196, 187, 170)),
    },
    "brown": {
        "body": (66, 40, 25), "red": (82, 49, 29), "pale": (130, 95, 64), "dark": (38, 25, 18), "point": (29, 22, 18),
        "nose": (48, 40, 37), "shell": (120, 92, 68), "mane": ((27, 21, 18), (84, 57, 38)),
    },
}  # fmt: skip
HORN = {"horn": (92, 80, 66), "horn-dark": (48, 41, 36), "sole": (96, 85, 73), "mud": (104, 88, 68), "star": (214, 208, 196)}
# The chart is this bright where nothing shades it, so that a grey can be paler than it.
EVEN = 0.70


def spots(p, apart, seed):
    """How far each place lies inside one of many cells of about this width, from 0 to 1."""
    r = np.random.default_rng(seed)
    left = np.arange(len(p))
    r.shuffle(left)
    grid = np.unique(np.floor(p[left] / apart + 0.5 * r.random(3)).astype(int), axis=0, return_index=True)[1]
    tree = cKDTree(p[left[grid]] + r.normal(0, 0.2 * apart, (len(grid), 3)))
    far, _ = tree.query(p, 2)
    return (far[:, 1] - far[:, 0]) / np.maximum(far[:, 1] + far[:, 0], 1e-6)


def coat(b, name):
    """What a coat has of its own at each corner: the light it gives back, how rough it is, how it shines."""
    c = {key: linear(v) for key, v in (COATS[name] | HORN).items() if key != "mane"}
    out = np.tile(c["body"], (len(b.p), 1)).astype(np.float32)
    big, middle, small = noise(b.p, 0.22, 1), noise(b.p, 0.06, 2), noise(b.p, 0.018, 3)
    stain = 0.6 * big + 0.3 * middle + 0.1 * small

    def paint(share, key):
        out[:] = out + (c[key] - out) * np.clip(share, 0, 1)[:, None]

    paint(0.5 + 0.7 * stain, "red")
    # A sound coat is faintly spotted. A grey of middle age is spotted all over.
    warp = np.stack([noise(b.p, 0.035, 50 + i) for i in range(3)], 1)
    spot = ramp(0.02, 0.62, spots(b.p + 0.009 * warp, 0.040, 7)) * ramp(0.70, 0.82, b.z) * (1 - b.head)
    if name == "grey":
        paint(0.78 * (1 - spot) * (1 - b.head) * ramp(-0.5, 0.2, 0.20 - b.neck + 0.5 * b.rump + 0.5 * big), "dark")
        paint(0.50 * spot * (1 - 0.6 * b.neck), "pale")
    else:
        out *= (1 + 0.10 * (spot - 0.5) * (1 - b.neck))[:, None]
    # Dark along the back and the crest, pale where the sun never comes.
    paint(0.70 * ramp(1.00, 1.26, b.z + 0.05 * stain) * ramp(0.05, 0.8, b.n[:, 2]) * (1 - b.head) * (0.4 if name == "grey" else 1), "dark")
    paint(0.55 * ramp(0.060, 0.020, b.x + 0.012 * middle) * ramp(0.4, 0.8, b.n[:, 2]) * (1 - b.head) * ramp(1.0, 1.1, b.z), "dark")
    under = ramp(0.05, -0.75, b.n[:, 2]) * ramp(0.56, 0.66, b.z) * (1 - b.head) * (1 - 0.5 * b.neck)
    paint(0.65 * under, "pale")
    near = lambda y, z, wide, high: np.exp(-(((b.y - y) / wide) ** 2) - ((b.z - z) / high) ** 2) * (1 - b.head)
    paint(0.42 * near(0.20, 0.80, 0.11, 0.13), "pale")
    paint(0.40 * near(-0.305, 0.735, 0.055, 0.09), "pale")
    paint(0.45 * ramp(0.0, -0.7, b.outer) * ramp(0.50, 0.62, b.z) * ramp(0.90, 0.75, b.z), "pale")
    # Between the locks of the mane one looks into the dark, on the side to which it falls.
    crest = np.interp(b.y, [-1.05, -0.97, -0.87, -0.76, -0.64, -0.52, -0.46], [1.470, 1.465, 1.438, 1.394, 1.338, 1.272, 1.268]) - b.z
    there = ramp(-1.04, -1.01, b.y) * ramp(-0.47, -0.55, b.y) * (1 - b.ear)
    paint(0.80 * there * np.where(b.p[:, 0] > 0, ramp(0.150, 0.060, crest + 0.03 * middle), ramp(0.030, 0.012, crest)), "point")
    # The legs are black from the knee and the hock down. The border runs up in front and is uneven.
    edge = 0.055 * stain + 0.02 * small
    front = b.y < 0
    if name == "grey":
        paint(0.75 * ramp(0.66, 0.36, b.z + edge) * (b.z < 0.80), "point")
        paint(0.35 * ramp(0.30, 0.10, b.z + edge), "pale")
    else:
        shin = np.where(front, ramp(0.54, 0.40, b.z + edge), ramp(0.63, 0.47, b.z + edge - 0.25 * (b.y - 0.60)))
        paint(0.45 * np.where(front, ramp(0.68, 0.44, b.z + edge), ramp(0.78, 0.52, b.z + edge)) * (b.z < 0.80), "dark")
        paint(shin * (b.z < 0.70), "point")
    # The face.
    down = b.s + 0.03 * stain
    if name == "bay":
        paint(b.head * 0.40 * ramp(0.20, 0.42, down), "dark")
        paint(b.head * ramp(0.385, 0.475, down + 0.08 * (b.d - 0.06)), "point")
        paint(b.head * 0.38 * ramp(0.052, 0.030, b.eye), "dark")
        paint(b.ear * ramp(0.075, 0.115, b.ear_up), "point")
    elif name == "grey":
        paint(b.head * (0.75 + 0.4 * stain), "pale")
        paint(b.head * 0.55 * ramp(0.40, 0.48, down), "point")
        paint(b.head * 0.45 * ramp(0.050, 0.030, b.eye), "point")
    else:
        # Pale rings round the eyes and a pale nose, as wild ponies have them.
        paint(b.head * 0.30 * ramp(0.10, 0.30, down), "dark")
        paint(b.head * 0.80 * ramp(0.375, 0.440, down - 0.05 * (b.d - 0.06)), "pale")
        paint(b.head * 0.30 * ramp(0.062, 0.032, b.eye + 0.006 * middle), "pale")
        star = np.hypot(b.x / 0.026, (b.s - 0.150) / np.where(b.s > 0.150, 0.048, 0.032)) + 0.30 * noise(b.p, 0.016, 41) + 0.16 * noise(b.p, 0.006, 42)
        star += 0.16 * np.sign(b.p[:, 0]) * ramp(0, 0.01, b.x)
        paint(b.head * ramp(1.10, 0.84, star) * ramp(0.05, 0.03, b.d), "star")
    paint(0.36 * ramp(0.0365, 0.0262, b.eye), "nose")
    paint(np.maximum(b.rim, 0.92 * b.tear), "nose")
    paint(0.85 * b.shell, "shell")
    paint(0.85 * b.ear_deep, "nose")
    paint(0.9 * b.tail, "point")
    paint(b.nose * (0.75 if name == "brown" else 0.95), "nose")
    # The horny warts on the inner side of each leg.
    for y, z, size in ((-0.450, 0.445, 0.017), (0.632, 0.395, 0.012)):
        far = np.hypot((b.y - y) / 0.6, b.z - z) / size
        paint(0.7 * ramp(1.15, 0.85, far) * (b.outer < -0.3), "horn-dark")
    # Horn: dark and pale bands, scuffed near the ground, with a dull band below the hair.
    horn = c["horn-dark"] + (c["horn"] - c["horn-dark"]) * np.clip(0.60 + 0.38 * noise(b.p, 0.03, 10) + 0.2 * middle, 0, 1)[:, None]
    horn = horn * (1 + 0.45 * ramp(0.030, 0.008, b.z + 0.006 * middle) + 0.35 * ramp(-0.010, -0.002, b.crown))[:, None]
    out[:] = out + (horn - out) * b.horn[:, None]
    paint(0.8 * b.sole, "sole")
    # Only the edge that lies on the ball is wet. Farther out a lid is bare skin like the nose.
    wet = b.rim * ramp(pony.EYE_RADIUS + 0.0022, pony.EYE_RADIUS + 0.0008, b.eye)
    rough = 0.84 + 0.04 * middle - 0.17 * b.nose - 0.16 * np.maximum(b.rim, b.tear) - 0.34 * wet - 0.24 * b.horn + 0.06 * b.shell
    rough += 0.03 * b.low * (1 - b.horn) * (1 - b.head)
    # Dry mud on the legs, thinner under the belly, and dust where he lay down.
    splash = 0.60 * noise(b.p * [1, 1, 0.30], 0.022, 12) + 0.25 * noise(b.p * [1, 1, 0.5], 0.0095, 13)
    high = np.interp(b.z, [0.0, 0.05, 0.14, 0.34, 0.55], [0.30, 0.06, -0.24, -0.46, -0.66])
    high = np.maximum(high, np.where(b.n[:, 2] < -0.3, -0.42, -9) + 0.20 * ramp(0.72, 0.58, b.z) * (b.z > 0.5))
    mud = ramp(-0.22, 0.70, splash + high) * (1 - 0.7 * b.horn) * (1 - b.head) * (1 - b.sole)
    paint(0.27 * mud, "mud")
    rough = rough + (1.0 - rough) * mud
    dust = 0.035 * ramp(0.50, 0.05, b.z) + 0.020 * ramp(0.0, 0.5, big + 0.4 * middle) * (1 - b.head) * ramp(0.55, 0.85, b.z)
    dust = np.maximum(dust * (0.6 + 0.6 * np.clip(middle + 0.5, 0, 1)), 0.07 * mud) * (1 - b.horn) * (1 - b.nose) * (1 - b.rim)
    return np.clip(out / EVEN, 0, 1.9), np.clip(rough / 0.92, 0.05, 1), 0.0395 * (1 - dust) + 0.008 * b.horn + 0.006 * b.nose


def strand_light(name, part, s, lock, one):
    """The light of long hairs. `s` runs from the root to the tip, `lock` and `one` are chance, for each lock and hair."""
    root, tip = (linear(v) for v in COATS[name]["mane"])
    if name == "grey":
        # White hairs among dark ones, more of them in some locks.
        white = np.clip(0.50 + 0.30 * lock + 0.38 * one, 0, 1) * (1 if part in ("mane", "forelock", "tail") else 0.8)
    else:
        # The sun has bleached the ends.
        white = np.clip(0.36 + 0.16 * lock + 0.24 * one, 0, 1.2) * ramp(0.25, 1.0, s)
    if part in ("lashes", "whiskers"):
        root, tip, white = linear((26, 22, 21)), linear((52, 42, 36)), s
    elif part == "ears":
        root, tip, white = linear(COATS[name]["shell"]) * 0.55, linear(COATS[name]["shell"]) * 1.45, np.clip(0.40 + 0.35 * one + 0.5 * s, 0, 1)
    elif part == "feather":
        white = 0.5 * white
    light = root + (tip - root) * white[:, None]
    return (light * np.exp(0.10 * lock + 0.20 * one)[:, None]).clip(0, 0.8)


def common(b, tone, hollow):
    """The chart: how each place differs from an even skin, how rough it is, and how much hair stands on it."""
    hair = (1 - 0.80 * b.nose) * (1 - 0.9 * np.maximum(b.rim, b.tear)) * (1 - b.horn)
    # On the black legs one sees it only by the dust on it. In the middle of the face both halves
    # are seen at once, and there it is fainter.
    twin = b.head * ramp(0.075, 0.020, np.abs(b.p[:, 0]))
    light = np.full(len(b.p), EVEN, np.float32) * np.exp((0.155 + 0.13 * b.low * (1 - b.head)) * (1 - 0.55 * twin) * hair * tone).clip(0, 1 / EVEN)
    # Dust and shade stay between the muscles, and the coat shines on top of them.
    light *= np.exp(-0.26 * np.minimum(4 * hair, 1) * hollow * (1 - 0.45 * b.head))
    light *= (1 - 0.40 * np.maximum(b.rim, b.tear)) * (1 - 0.38 * b.fold)
    light *= 1 - 0.55 * b.ear_deep
    light *= 1 - 0.55 * b.nose * np.clip(1.3 * hollow - 0.2, 0, 1)
    # Horn grows in rings, and streaks run from the crown to the ground.
    ring = noise(np.stack([b.crown, b.p[:, 0] * 0.05, b.y * 0.05], 1), 0.0062, 8)
    middle = np.where(b.y < 0, sum(pony.FORE[:2]) / 2, sum(pony.HIND[:2]) / 2)
    angle = np.arctan2(b.p[:, 0] - np.sign(b.p[:, 0]) * 0.107, b.y - middle)
    turn = np.stack([np.cos(angle) * 0.05, np.sin(angle) * 0.05, b.z * 0.06], 1)
    lines = 0.55 * noise(turn, 0.0075, 9) + 0.45 * noise(turn, 0.0030, 11)
    scuff = noise(b.p * [1, 1, 2.5], 0.0045, 16) * ramp(0.050, 0.015, b.z)
    light *= 1 + b.horn * (0.44 * lines + 0.20 * ring + 0.22 * scuff)
    # The nails come out of the wall a finger above the iron and are hammered down.
    toe = np.degrees(np.abs(np.arctan2(b.p[:, 0] - np.sign(b.p[:, 0]) * 0.107, middle - b.y)))
    nail = np.min([np.hypot((toe - at) / 3.2, (b.z - 0.026) / 0.0026) for at in (30, 47, 64)], axis=0)
    light *= 1 - 0.50 * b.horn * ramp(1.25, 0.80, nail)
    # Pores and fine wrinkles darken the bare skin.
    light *= 1 + 0.16 * b.nose * noise(b.p, 0.0022, 14)
    # The ends of the hairs are paler and warmer than what lies below them.
    warm = np.clip(hair * tone, -2, 2)[:, None] * np.array([0.020, 0, -0.030])
    rough = 0.92 * (1 + 0.05 * noise(b.p, 0.004, 15)) + 0.03 * np.clip(tone, -1, 1) * hair
    # Within the nostrils nothing shines.
    rough = rough + (1 - rough) * b.nose * np.clip(hollow, 0, 1)
    return light[:, None] * (1 + warm), rough, hair


def wrinkles(b):
    """How high the skin stands in the fine folds of the lids, the nose and the lips, in metres."""
    out = np.zeros(len(b.p), np.float32)
    lip = b.head * ramp(0.440, 0.480, b.s)
    near = np.flatnonzero(lip > 0)
    if len(near):
        p, s, d = b.p[near], b.s[near], b.d[near]
        mouth = np.interp(s, [0.452, 0.480, 0.512, 0.540, 0.580], [0.1090, 0.1125, 0.1135, 0.1125, 0.1085])
        fold = noise(np.stack([s, (d - mouth) * 0.16, b.x[near] * 0.16], 1), 0.0024, 21) * ramp(0.020, 0.006, np.abs(d - mouth))
        pore = noise(p, 0.0016, 22) * 0.00007 + noise(p, 0.0042, 23) * 0.00016
        out[near] = lip[near] * (pore + 0.00022 * fold)
    near = np.flatnonzero(b.horn > 0)
    if len(near):
        p, crown = b.p[near], b.crown[near]
        out[near] = b.horn[near] * 0.00016 * noise(np.stack([crown, p[:, 0] * 0.05, p[:, 1] * 0.05], 1), 0.0062, 8)
    near = np.flatnonzero(b.eye < 0.040)
    if len(near):
        q = b.p[near] * np.stack([np.where(b.p[near, 0] < 0, -1, 1), np.ones(len(near)), np.ones(len(near))], 1)
        q = pony.NAPE + (q - pony.NAPE) / pony.HEAD - pony.EYE
        g, a, u = q @ pony.LIDS.g, q @ pony.LIDS.a, q @ pony.LIDS.u
        far = b.eye[near]
        across, high = np.degrees(np.arctan2(a, g)), np.degrees(np.arcsin(np.clip(u / far, -1, 1)))
        top, low = (read(v) for v in pony.LIDS.edges(torch.tensor(across)))
        off = np.maximum(high - top, low - high)
        fold = noise(np.stack([off * 0.001, across * 0.00014, np.sign(high) * 0.01], 1), 0.0031, 24)
        out[near] += 0.00020 * fold * ramp(3, 9, off) * ramp(44, 22, off) * ramp(0.040, 0.032, far)
    return out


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

    fine, middle, locks = strands(0.62, 27), strands(1.2, 32), strands(3.2, 46)
    tone = 0.92 * fine + 0.40 * middle + 0.15 * locks
    height = 0.000036 * fine + 0.000030 * middle + 0.000028 * locks
    along = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * STEP)
    across = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * STEP)
    return np.stack([tone, along, across], 2).astype(np.float32)


class Grain:
    """Lays pieces of the sheet along the coat everywhere, softly over each other."""

    def __init__(self, p, n, count=9000, seed=3):
        r = np.random.default_rng(seed)
        pick = r.choice(len(p), count, replace=False)
        # Where it turns about a point, the pieces have to be small.
        for centre, reach, _ in WHORLS:
            near = np.flatnonzero(np.linalg.norm(p - centre, axis=1) < 1.8 * reach)
            pick = np.concatenate([pick, near])
        pick = np.unique(pick)
        count = len(pick)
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
