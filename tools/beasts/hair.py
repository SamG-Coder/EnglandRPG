"""Mane, forelock, tail, the long hair at the fetlocks, lashes and whiskers, hair by hair.

Some dozen locks fall under their own weight and slide off the body, one over the other.
Each has its own length and its own wave. The single hairs leave the skin where they
grow, gather in their lock and thin out to its tip.
"""
import numpy as np
import torch

import coat
import pony
from field import read

UP = np.array([0, 0, 1.0])
# The faces between two rings of three corners, in the order that the engine asks for.
TUBE = np.array([0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3], np.uint32)
SPECULAR = 0.036


class Body:
    """How far a place is from the skin, and which way is out."""

    def __init__(self, sampler):
        self.s = sampler

    def far(self, p):
        return read(self.s(torch.tensor(p, dtype=torch.float32))).astype(float)

    def out(self, p):
        return read(self.s.normal(torch.tensor(p, dtype=torch.float32), 0.002)).astype(float)

    def clear(self, p, room, rounds=3):
        """Push places out until they have so much room above the skin."""
        p = p.copy()
        for _ in range(rounds):
            lack = room - self.far(p)
            low = np.flatnonzero(lack > 0)
            if len(low):
                p[low] += self.out(p[low]) * lack[low, None]
        return p

    def land(self, p, way):
        """Go on from `p` until the skin is there."""
        p = p.copy()
        for _ in range(60):
            p += way * np.clip(self.far(p), -0.01, 0.05)[:, None] * 0.9
        return p


def fall(body, root, way, length, steps, weight, room):
    """Where hairs lie that leave the skin this way. `weight` is how fast each piece turns down."""
    line, d, p = [root], coat.unit(way), root
    step = length / steps
    for i in range(steps):
        d = coat.unit(d - UP * weight[:, None] * (step / 0.02)[:, None])
        # A short lock would stand up if it had to clear the skin at once.
        off = np.minimum(room * min(1.0, 0.25 + 0.4 * i), 0.3 * step * (i + 1))
        q = body.clear(p + d * step[:, None], off)
        d = coat.unit(q - p)
        p = p + d * step[:, None]
        line.append(p)
    return np.stack(line, 1)


def along(line, share):
    """Places at these shares of the way along each line."""
    at = np.clip(share, 0, 1) * (line.shape[1] - 1)
    i = np.minimum(at.astype(int), line.shape[1] - 2)
    f = (at - i)[..., None]
    who = np.arange(len(line))[:, None]
    return line[who, i] * (1 - f) + line[who, i + 1] * f


def sway(r, line, size, turns=(0.5, 1.3), start=0.15):
    """Give each lock a wave of its own, that grows from its root to its tip."""
    n, k = line.shape[:2]
    s = np.linspace(0, 1, k)[None, :, None]
    phase, many = 2 * np.pi * r.random((n, 1, 3)), r.uniform(*turns, (n, 1, 1))
    wave = np.sin(phase + 2 * np.pi * many * s) - np.sin(phase)
    return line + wave * size * r.uniform(0.4, 1.3, (n, 1, 1)) * coat.ramp(start, 0.9, s)


def strands(body, r, lock, root, own, steps, length, wide, thick, room, gather=0.45, frizz=0.0016):
    """Hairs of locks: apart at the root, side by side in the lock, fewer and closer at its tip.

    `wide` and `thick` are half the measures of the lock where it is fullest, in metres.
    """
    n = len(root)
    s = np.linspace(0, 1, steps + 1)[None]
    line = along(lock[own], s * length[:, None])
    t = coat.unit(np.gradient(line, axis=1))
    # The flat side of a lock lies on the body.
    out = body.out(lock[:, lock.shape[1] // 2])[own][:, None]
    out = coat.unit(out - t * (out * t).sum(2, keepdims=True))
    side = np.cross(t, out)
    turn, far = 2 * np.pi * r.random((n, 1)), np.sqrt(r.random((n, 1)))
    full = coat.ramp(0.0, 0.40, s) * (1 - 0.72 * coat.ramp(0.55, 1.0, s * length[:, None]))
    # Within a lock the hairs turn slowly about each other.
    turn = turn + r.normal(0, 0.8, (n, 1)) * s
    across, up = np.cos(turn) * far * wide[own][:, None] * full, np.sin(turn) * far * thick[own][:, None] * full
    aside = (root - lock[own, 0])[:, None] * (1 - coat.ramp(0.0, gather, s))[..., None]
    line = line + aside + side * across[..., None] + out * up[..., None]
    phase, many = 2 * np.pi * r.random((n, 1, 3)), r.uniform(1.0, 2.8, (n, 1, 1))
    wave = np.sin(phase + 2 * np.pi * many * s[..., None]) - np.sin(phase)
    line = line + wave * np.abs(r.normal(0, 1, (n, 1, 1))) * frizz * coat.ramp(0.05, 0.6, s)[..., None]
    flat = line[:, 1:].reshape(-1, 3)
    line[:, 1:] = body.clear(flat, np.repeat(room, steps), 2).reshape(n, steps, 3)
    # What still runs below the skin would only come out in bits.
    between = 0.5 * (line[:, 2:] + line[:, 1:-1])
    deep = body.far(between.reshape(-1, 3)).reshape(n, -1).min(1)
    return line[deep > -0.0005], own[deep > -0.0005]


def nearest(root, locks, r, stray):
    """The lock beside each root. A few go with one farther away."""
    from scipy.spatial import cKDTree

    _, who = cKDTree(locks).query(root + r.normal(0, stray, root.shape), 1)
    return who


def crest(body, y):
    top = np.stack([np.zeros_like(y), y, np.full_like(y, 1.75)], 1)
    return body.land(top, np.array([0, 0, -1.0]))


def mane(body, r, count):
    """From the poll to the withers, most of it over his left side, and shorter hairs below."""

    def roots(n):
        # It grows thin towards the withers.
        y = -1.020 + 0.560 * np.minimum(r.random(n), 1 - 0.35 * r.random(n) * r.random(n))
        p = crest(body, y)
        p[:, 0] += r.normal(0.001, 0.0085, n).clip(-0.017, 0.019)
        return body.land(p + UP * 0.03, np.array([0, 0, -1.0]))

    n = 230
    lock = roots(n)
    share = (lock[:, 1] + 1.020) / 0.560
    # Thick in the middle of the neck, short and thin on the last hand before the withers.
    length = np.interp(share, [0, 0.12, 0.5, 0.76, 0.90, 1], [0.23, 0.29, 0.315, 0.26, 0.15, 0.05]) * r.uniform(0.70, 1.10, n)
    # In one or two places some of it has gone over to the right.
    stray = coat.noise(lock * [0, 1, 0], 0.10, 23) + r.normal(0, 0.18, n)
    side = np.where(stray > np.quantile(stray, 0.80), -1.0, 1.0)
    length *= np.where(side < 0, 0.80, 1)
    way = np.stack([side * r.uniform(0.45, 0.95, n), r.normal(0.02, 0.26, n), r.uniform(0.25, 0.70, n) * (1 - 0.75 * coat.ramp(0.70, 0.92, share)) * coat.ramp(-0.25, 0.12, share)], 1)
    # What grows on the far side of the crest lies on top of the rest.
    over = np.clip((0.017 - side * lock[:, 0]) / 0.034, 0, 1)
    room = 0.003 + 0.020 * over * r.uniform(0.5, 1.0, n) * (1 - 0.7 * coat.ramp(0.75, 0.95, share))
    line = fall(body, lock, way, length, 24, r.uniform(0.40, 0.80, n), room)
    line = sway(r, line, np.array([0.004, 0.012, 0.004]))
    flat = line[:, 1:].reshape(-1, 3)
    line[:, 1:] = body.clear(flat, np.repeat(0.7 * room, 24), 2).reshape(n, 24, 3)
    wide, thick = r.uniform(0.006, 0.017, n), r.uniform(0.0026, 0.0060, n)
    root = roots(count)
    own = nearest(root, lock, r, 0.006)
    top, own_top = strands(body, r, line, root, own, 12, 1 - 0.45 * r.random(count) ** 1.8, wide, thick, r.uniform(0.0010, 0.0045, count))
    # Below lie shorter hairs that nobody sees one by one. They close the gaps.
    few = count * 2 // 5
    root = roots(few)
    line = along(line, np.linspace(0, 0.72, 25)[None].repeat(n, 0))
    low, own_low = strands(body, r, line, root, nearest(root, lock, r, 0.016), 7, 1 - 0.40 * r.random(few), 2.2 * wide, 0.8 * thick, r.uniform(0.0006, 0.0022, few), 0.6)
    return [(top, own_top), (low, own_low)]


def forelock(body, r, count):
    """A thick tuft from between the ears down over the forehead to the brows."""

    def roots(n):
        p = np.stack([r.normal(0, 0.014, n).clip(-0.030, 0.030), r.uniform(-1.082, -1.018, n), np.full(n, 1.75)], 1)
        return body.land(p, np.array([0, 0, -1.0]))

    n = 56
    lock = roots(n)
    way = np.stack([lock[:, 0] * 11 + r.normal(0.03, 0.16, n), np.full(n, -0.75), r.uniform(0.25, 0.60, n)], 1)
    room = 0.002 + 0.014 * np.clip((lock[:, 1] + 1.082) / 0.064, 0, 1) * r.uniform(0.5, 1, n)
    line = fall(body, lock, way, r.uniform(0.17, 0.27, n), 22, r.uniform(0.26, 0.42, n), room)
    line = sway(r, line, np.array([0.010, 0.004, 0.003]))
    flat = line[:, 1:].reshape(-1, 3)
    line[:, 1:] = body.clear(flat, np.repeat(0.7 * room, 22), 2).reshape(n, 22, 3)
    root = roots(count)
    return [strands(body, r, line, root, nearest(root, lock, r, 0.005), 11, 1 - 0.45 * r.random(count) ** 1.6, r.uniform(0.005, 0.011, n), r.uniform(0.0026, 0.0055, n),
                    r.uniform(0.0008, 0.0040, count), 0.5)]  # fmt: skip


def tail(body, r, count):
    """From the whole of the dock, thick from its root on. It hangs to below the hocks."""
    line_y = np.array([0.560, 0.622, 0.645, 0.657, 0.667, 0.670])
    line_z = np.array([1.140, 1.108, 1.060, 1.000, 0.930, 0.840])

    def roots(n, far=1.0):
        t = far * r.random(n) ** 1.05
        y, z = np.interp(t, np.linspace(0, 1, 6), line_y), np.interp(t, np.linspace(0, 1, 6), line_z)
        turn = r.uniform(-1.9, 1.9, n) * (0.60 + 0.40 * t)
        way = np.stack([np.sin(turn), np.cos(turn) * 0.95, np.cos(turn) * 0.25 * (1 - t)], 1)
        way, middle = coat.unit(way), np.stack([np.zeros(n), y, z], 1)
        # Only the dock bears long hair, not the buttocks beside it. It begins in a point and thinly.
        wide = 0.036 + 0.022 * (1 - coat.ramp(0.0, 0.30, t))
        p = body.land(middle + way * wide[:, None], -way)
        own = np.linalg.norm(p - middle, axis=1) < wide
        own &= r.random(n) < coat.ramp(-0.10, 0.34, t - 0.16 * np.abs(turn) + r.normal(0, 0.03, n))
        return p[own], way[own], t[own]

    lock, out, t = roots(150)
    n = len(lock)
    end = np.where(r.random(n) < 0.3, r.uniform(0.42, 0.70, n), r.normal(0.33, 0.060, n)).clip(0.21, 0.75)
    length = (lock[:, 2] - end) * 1.04
    way = coat.unit(out * [1.0, 0.75, 0.3] + [0, 0.10, -0.60])
    # What grows at the top lies over the rest, so it stands off farther.
    room = 0.003 + 0.036 * (1 - t) * (0.35 + 0.65 * coat.ramp(0.0, 0.25, t)) * r.uniform(0.3, 1, n) + 0.006 * r.random(n)
    line = fall(body, lock, way, length, 28, np.full(n, 0.19), room)
    # The tips swing together below the buttocks.
    s = np.linspace(0, 1, line.shape[1])[None]
    middle = np.stack([0.010 * np.sin(4 * line[..., 2]), np.interp(line[..., 2], [0.2, 0.8, 1.1], [0.700, 0.690, 0.668])], 2)
    line[..., :2] += (middle - line[..., :2]) * (0.42 * coat.ramp(0.25, 0.95, s))[..., None]
    # But the tail is as thick as a thigh in the middle.
    apart = r.normal(0, 1, (n, 1, 2)).clip(-2, 2) * [0.032, 0.026]
    line[..., :2] += apart * (coat.ramp(0.02, 0.40, s) * (1 - 0.35 * coat.ramp(0.7, 1.0, s)))[..., None]
    line = sway(r, line, np.array([0.010, 0.010, 0.002]), (0.8, 2.0))
    root, _, _ = roots(count)
    count = len(root)
    long = strands(body, r, line, root, nearest(root, lock, r, 0.008), 14, 1 - 0.50 * r.random(count) ** 1.7, r.uniform(0.007, 0.015, n), r.uniform(0.004, 0.009, n),
                   r.uniform(0.0006, 0.010, count), 0.30, 0.0021)  # fmt: skip
    # Where it begins the hairs of the coat grow longer from place to place, and lie over the rest.
    root, out, t = roots(4_200, 0.42)
    n = len(root)
    length = (0.022 + 0.30 * coat.ramp(0.02, 0.50, t)) * r.uniform(0.45, 1.1, n)
    down = np.stack([np.zeros(n), np.interp(t, [0, 0.2, 0.4], [0.85, 0.55, 0.30]), np.interp(t, [0, 0.2, 0.4], [-0.45, -0.85, -0.95])], 1)
    way = down + out * r.uniform(0.10, 0.42, (n, 1)) + r.normal(0, 0.09, (n, 3))
    return [long, fall(body, root, way, length, 7, np.full(n, 0.10), 0.0008 + (0.004 + 0.022 * t) * r.random(n))]


def feather(body, r, count):
    """The tuft behind each fetlock, thinning out up the tendon, and the fringe over the horn."""
    out = []
    for toe, heel, wide, slope in (pony.FORE, pony.HIND):
        front, rear = pony.crown(toe, heel, slope)
        for side in (-1, 1):
            n = count // 8
            turn = r.uniform(-np.pi, np.pi, n)
            c, s = np.cos(turn), np.sin(turn)
            middle, half = (front + rear) / 2, (rear - front) / 2
            up = r.uniform(0.0015, 0.0120, n)
            p = np.stack([0.107 * side + 1.25 * wide * s, middle[0] + 1.25 * half[0] * c, middle[1] + half[1] * c + up], 1)
            way = coat.unit(np.stack([wide * s, half[0] * c, np.zeros(n)], 1))
            root = body.land(p, -way)
            line = fall(body, root, way * r.uniform(0.15, 0.60, (n, 1)) + r.normal(0, 0.22, (n, 3)) * [1, 1, 0] + [0, 0, -1], r.uniform(0.006, 0.019, n), 4, np.full(n, 0.05), 0.0003 + 0.0020 * r.random(n))
            out.append(line)
    count = count // 2
    for y in (-0.445, 0.622):
        for side in (-1, 1):
            n = count // 4
            z = 0.112 + 0.135 * r.random(n) ** 1.9
            turn = r.normal(0, 0.75, n).clip(-1.7, 1.7)
            way = np.stack([np.sin(turn), np.cos(turn), np.zeros(n)], 1)
            p = np.stack([np.full(n, 0.107 * side), np.full(n, y + 0.005), z], 1) + way * 0.075
            root = body.land(p, -way)
            fine = coat.ramp(0.245, 0.13, z)
            length = (0.018 + 0.042 * fine * np.cos(turn / 1.2).clip(0.1)) * r.uniform(0.6, 1.2, n)
            # The tuft hangs together in points.
            point = np.round(turn * 4) / 4 - turn
            way = way * [0.35, 0.55, 1] + [0, 0, -1] + np.stack([np.cos(turn), -np.sin(turn), np.zeros(n)], 1) * (0.9 * point * fine)[:, None]
            out.append(fall(body, root, way, length, 4, np.full(n, 0.12), 0.0006 + 0.004 * r.random(n)))
    return np.concatenate(out)


def lashes(r):
    """Long ones on the upper lid, hanging out and down, and a few short ones on the lower."""
    at, out = pony.LIDS.at, []
    edge = lambda across: [np.interp((across + pony.LIDS.rear) / (pony.LIDS.front + pony.LIDS.rear), np.linspace(0, 1, 256), pony.LIDS.table[:, k]) for k in (0, 1)]
    for upper, n in ((True, 170), (False, 34)):
        across = r.uniform(-40, 50, n) if upper else r.uniform(-34, 40, n)
        top, low = edge(across)
        high = top + r.uniform(1.0, 7.0, n) if upper else low - r.uniform(1.0, 5.0, n)
        root = pony.grown(np.stack([at(a, h, 0.0246) for a, h in zip(across, high)]))
        away = np.stack([at(a, h, 1.0) - pony.EYE for a, h in zip(across, high)])
        fan = pony.LIDS.a * (0.35 * across / 50 + r.normal(0, 0.10, n))[:, None]
        long = (r.uniform(0.014, 0.025, n) if upper else r.uniform(0.004, 0.009, n)) * (1 - 0.35 * np.abs(across / 50) ** 2)
        s = np.linspace(0, 1, 6)[None, :, None]
        first, last = (-0.16, -0.80) if upper else (-0.25, 0.05)
        bow = pony.LIDS.u * (first * s + last * s * s)
        line = root[:, None] + long[:, None, None] * (s * (away[:, None] * 0.85 + fan[:, None]) + bow)
        out.append(line)
    return np.concatenate(out)


def whiskers(body, r):
    """Stiff feelers on the lips and the chin and a few long ones about the eyes."""
    rows = []
    for n, s, d, long in ((58, (0.485, 0.556), (0.040, 0.106), (0.012, 0.035)), (64, (0.455, 0.545), (0.118, 0.148), (0.015, 0.048)), (22, (0.40, 0.49), (0.085, 0.140), (0.012, 0.030))):
        q = pony.head(0, 0, 0) + r.uniform(*s, n)[:, None] * np.array([0, *pony.ALONG]) + r.uniform(*d, n)[:, None] * np.array([0, *pony.DEEP])
        p = pony.grown(q)
        p[:, 0] = 0.075
        root = body.land(p, np.array([-1.0, 0, 0]))
        rows.append((root, body.out(root), r.uniform(*long, n)))
    for n, around, far, long in ((6, (-120, -55), 0.031, (0.035, 0.070)), (5, (50, 120), 0.033, (0.030, 0.055))):
        turn = np.radians(np.linspace(*around, n) + r.normal(0, 4, n))
        far = far + r.uniform(-0.002, 0.006, (n, 1))
        p = pony.grown(pony.EYE + far * (np.cos(turn)[:, None] * pony.LIDS.a + np.sin(turn)[:, None] * pony.LIDS.u) + 0.03 * pony.LIDS.g)
        root = body.land(p, -pony.LIDS.g)
        rows.append((root, body.out(root), r.uniform(*long, n)))
    root, out, long = (np.concatenate(v) for v in zip(*rows))
    # Some went past him.
    met = body.far(root) < 0.001
    root, out, long = root[met], out[met], long[met]
    way = coat.unit(out + r.normal(0, 0.28, out.shape) + [0, -0.15, -0.20])
    s = np.linspace(0, 1, 10)[None, :, None]
    return root[:, None] + long[:, None, None] * (way[:, None] * s - UP * (0.30 * s * s))


def ears(body, r, count):
    """Soft hair that fills the shell of each ear and stands over its edges."""
    way, open_way = pony.EAR_WAY, coat.unit(pony.EAR_OPEN - pony.EAR_WAY * (pony.EAR_OPEN @ pony.EAR_WAY))
    side = np.cross(way, open_way)
    up = 0.004 + 0.098 * r.random(count) ** 1.3
    turn = np.radians(r.uniform(-100, 100, count))
    middle = pony.EAR + up[:, None] * way + 0.003 * open_way
    go = -np.cos(turn)[:, None] * open_way + np.sin(turn)[:, None] * side
    root = pony.grown(middle)
    # From the middle of the shell to its wall.
    p = root.copy()
    for _ in range(24):
        p += go * np.clip(body.far(p), -0.002, 0.006)[:, None] * 0.8
    good = (body.far(p) < 0.001) & (np.linalg.norm(p - root, axis=1) < 0.034)
    p, go, up = p[good], go[good], up[good]
    long = r.uniform(0.012, 0.034, len(p)) * np.interp(up, [0, 0.03, 0.07, 0.10], [1.1, 1.0, 0.65, 0.35])
    first = coat.unit(-go * 0.40 + open_way * 0.95 + way * 0.60 + r.normal(0, 0.20, p.shape))
    s = np.linspace(0, 1, 5)[None, :, None]
    line = p[:, None] + long[:, None, None] * (first[:, None] * s + way * (0.25 * s * s))
    flat = line[:, 1:].reshape(-1, 3)
    line[:, 1:] = body.clear(flat, np.full(len(flat), 0.0006), 2).reshape(len(line), 4, 3)
    return line


def tubes(line, radius, rough):
    """Corners and faces of hairs that have a radius for each ring. Their colour comes later."""
    n, k = line.shape[:2]
    t = np.gradient(line, axis=1)
    t = coat.unit(t)
    u = np.zeros_like(line)
    first = np.cross(t[:, 0], np.where(np.abs(t[:, :1, 0]) < 0.8, [[1.0, 0, 0]], [[0, 1.0, 0]]))
    u[:, 0] = coat.unit(first)
    for i in range(1, k):
        u[:, i] = coat.unit(u[:, i - 1] - t[:, i] * (u[:, i - 1] * t[:, i]).sum(1, keepdims=True))
    v = np.cross(t, u)
    out = np.zeros((n, k, 3, 16), np.float32)
    for c in range(3):
        a = 2 * np.pi * c / 3
        radial = u * np.cos(a) + v * np.sin(a)
        out[:, :, c, 0:3] = line + radial * radius[..., None]
        out[:, :, c, 3] = rough[:, None]
        out[:, :, c, 4:7] = radial
        out[:, :, c, 7] = SPECULAR
        out[:, :, c, 14] = -1
    ring = (np.arange(n)[:, None] * k + np.arange(k - 1)[None]).reshape(-1, 1).astype(np.uint32)
    return out.reshape(-1, 16), (3 * ring + TUBE).reshape(-1, 3)
