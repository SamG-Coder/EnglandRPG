"""Mane, forelock, tail and the long hair at the fetlocks, hair by hair.

A few hundred locks fall under their own weight and slide off the body. The
single hairs go with the lock that they grow beside.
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


def strands(body, r, lock, root, own, steps, length, gather, room, curl=0.0024):
    """Hairs beside their locks: apart at the root, together towards the tip."""
    s = np.linspace(0, 1, steps + 1)[None]
    line = along(lock[own], s * length[:, None])
    aside = (root - lock[own, 0])[:, None]
    loose = 1 - gather[:, None] * coat.ramp(0.05, 0.75, s)
    # Some spread out again at the very tip.
    line = line + aside * (loose + 0.25 * coat.ramp(0.75, 1.0, s))[..., None]
    phase = r.random((len(root), 1, 3)) * 2 * np.pi
    turns = r.uniform(1.0, 2.6, (len(root), 1, 1))
    wave = np.sin(phase + 2 * np.pi * turns * s[..., None]) - np.sin(phase)
    size = np.abs(r.normal(0, 1, (len(root), 1, 1))) * curl
    line = line + wave * size * coat.ramp(0.0, 0.5, s)[..., None]
    flat = line[:, 1:].reshape(-1, 3)
    line[:, 1:] = body.clear(flat, np.repeat(room, steps), 2).reshape(len(root), steps, 3)
    # What still runs below the skin would only come out in bits.
    between = 0.5 * (line[:, 2:] + line[:, 1:-1])
    deep = body.far(between.reshape(-1, 3)).reshape(len(root), -1).min(1)
    return line[deep > -0.0005]


def nearest(root, locks, r, stray):
    """The lock beside each root. A few go with one farther away."""
    from scipy.spatial import cKDTree

    _, who = cKDTree(locks).query(root + r.normal(0, stray, root.shape), 1)
    return who


def crest(body, y):
    top = np.stack([np.zeros_like(y), y, np.full_like(y, 1.75)], 1)
    return body.land(top, np.array([0, 0, -1.0]))


def mane(body, r, count):
    """From the poll to the withers. Most of it falls to the right."""
    def roots(n):
        y = -1.018 + 0.575 * r.random(n) ** 0.94
        p = crest(body, y)
        p[:, 0] += r.normal(0, 0.0075, n).clip(-0.016, 0.016)
        return body.land(p + UP * 0.03, np.array([0, 0, -1.0]))

    n = 260
    lock = roots(n)
    share = (lock[:, 1] + 1.018) / 0.575
    # A few places of the crest let it fall to the left.
    left = coat.noise(lock * [0, 1, 0], 0.085, 23) + r.normal(0, 0.16, n)
    side = np.where(left > np.quantile(left, 0.80), 1.0, -1.0)
    # The last hand before the withers is short and thin.
    length = (0.235 + 0.075 * np.sin(np.pi * np.clip(share + 0.1, 0, 1))) * r.uniform(0.78, 1.18, n) * (1 - 0.55 * coat.ramp(0.86, 1.0, share))
    way = np.stack([side * r.uniform(0.45, 1.0, n), r.normal(0.10, 0.22, n), r.uniform(0.15, 0.62, n)], 1)
    # The withers are level, and a lock that rises there falls to no side.
    way[:, 1:] *= 1 - 0.8 * coat.ramp(0.76, 0.92, share)[:, None]
    line = fall(body, lock, way, length, 22, r.uniform(0.42, 0.75, n), r.uniform(0.002, 0.015, n))
    root = roots(count)
    own = nearest(root, lock, r, 0.006)
    keep = r.uniform(0.55, 1.08, count)
    return strands(body, r, line, root, own, 13, keep, r.uniform(0.45, 0.90, count), r.uniform(0.0006, 0.009, count))


def forelock(body, r, count):
    def roots(n):
        p = np.stack([r.normal(0, 0.012, n).clip(-0.027, 0.027), r.uniform(-1.075, -1.022, n), np.full(n, 1.75)], 1)
        return body.land(p, np.array([0, 0, -1.0]))

    n = 26
    lock = roots(n)
    way = np.stack([lock[:, 0] * 14 + r.normal(0, 0.12, n), np.full(n, -0.75), r.uniform(0.25, 0.60, n)], 1)
    line = fall(body, lock, way, r.uniform(0.17, 0.25, n), 20, r.uniform(0.26, 0.42, n), r.uniform(0.002, 0.012, n))
    root = roots(count)
    return strands(body, r, line, root, nearest(root, lock, r, 0.004), 11, r.uniform(0.55, 1.05, count),
                   r.uniform(0.40, 0.85, count), r.uniform(0.0006, 0.007, count))  # fmt: skip


def tail(body, r, count):
    """From the whole of the dock. It hangs to below the hocks."""
    line_y = np.array([0.575, 0.622, 0.645, 0.657, 0.667, 0.670])
    line_z = np.array([1.133, 1.108, 1.060, 1.000, 0.930, 0.840])

    def roots(n):
        t = r.random(n) ** 0.85
        y, z = np.interp(t, np.linspace(0, 1, 6), line_y), np.interp(t, np.linspace(0, 1, 6), line_z)
        turn = r.uniform(-1.9, 1.9, n) * (0.55 + 0.45 * t)
        way = np.stack([np.sin(turn), np.cos(turn) * 0.95, np.cos(turn) * 0.25 * (1 - t)], 1)
        way, middle = coat.unit(way), np.stack([np.zeros(n), y, z], 1)
        p = body.land(middle + way * 0.036, -way)
        # Only the dock bears long hair, not the buttocks beside it.
        own = np.linalg.norm(p - middle, axis=1) < 0.036
        return p[own], way[own], t[own]

    lock, out, t = roots(230)
    n = len(lock)
    end = r.normal(0.34, 0.075, n).clip(0.20, 0.55)
    length = (lock[:, 2] - end) * 1.03
    way = coat.unit(out * [0.45, 0.35, 0.3] + [0, 0.10, -1])
    # What grows at the top lies over the rest, so it stands off farther.
    room = 0.002 + 0.020 * (1 - t) * r.random(n) + 0.004 * r.random(n)
    line = fall(body, lock, way, length, 26, np.full(n, 0.30), room)
    # The tips swing together below the buttocks.
    s = np.linspace(0, 1, line.shape[1])[None]
    middle = np.stack([0.010 * np.sin(4 * line[..., 2]), np.interp(line[..., 2], [0.2, 0.8, 1.1], [0.695, 0.680, 0.660])], 2)
    line[..., :2] += (middle - line[..., :2]) * (0.45 * coat.ramp(0.25, 0.95, s))[..., None]
    # But the tail is as thick as a thigh in the middle.
    apart = r.normal(0, 1, (n, 1, 2)) * [0.027, 0.021]
    line[..., :2] += apart * (coat.ramp(0.04, 0.50, s) * (1 - 0.4 * coat.ramp(0.7, 1.0, s)))[..., None]
    root, _, _ = roots(count)
    count = len(root)
    return strands(body, r, line, root, nearest(root, lock, r, 0.006), 16, r.uniform(0.50, 1.04, count),
                   r.uniform(0.25, 0.80, count), r.uniform(0.0006, 0.010, count), 0.004)  # fmt: skip


def feather(body, r, count):
    """The tuft behind each fetlock, thinning out up the tendon, and the fringe over the horn."""
    out = []
    for toe, heel, slope, wide in ((-0.597, -0.480, 52, 0.058), (0.435, 0.548, 54, 0.054)):
        front, rear = pony.crown(toe, heel, slope)
        for side in (-1, 1):
            n = count // 12
            turn = r.uniform(-np.pi, np.pi, n)
            c, s = np.cos(turn), np.sin(turn)
            middle, half = (front + rear) / 2, (rear - front) / 2
            up = r.uniform(0.0015, 0.0090, n)
            p = np.stack([0.107 * side + 1.25 * wide * s, middle[0] + 1.25 * half[0] * c, middle[1] + half[1] * c + up], 1)
            way = coat.unit(np.stack([wide * s, half[0] * c, np.zeros(n)], 1))
            root = body.land(p, -way)
            line = fall(body, root, way * 0.55 + [0, 0, -1], r.uniform(0.011, 0.021, n), 4, np.full(n, 0.05), 0.0004 + 0.0016 * r.random(n))
            out.append(line)
    count = count * 2 // 3
    for y, heel in ((-0.445, -0.480), (0.575, 0.548)):
        for side in (-1, 1):
            n = count // 4
            z = 0.118 + 0.125 * r.random(n) ** 1.8
            turn = r.normal(0, 0.75, n).clip(-1.7, 1.7)
            way = np.stack([np.sin(turn), np.cos(turn), np.zeros(n)], 1)
            p = np.stack([np.full(n, 0.107 * side), np.full(n, y + 0.005), z], 1) + way * 0.075
            root = body.land(p, -way)
            fine = coat.ramp(0.245, 0.13, z)
            length = (0.018 + 0.034 * fine * np.cos(turn / 1.2).clip(0.1)) * r.uniform(0.7, 1.2, n)
            line = fall(body, root, way * [0.35, 0.55, 1] + [0, 0, -1], length, 4, np.full(n, 0.12), 0.0006 + 0.004 * r.random(n))
            out.append(line)
    return np.concatenate(out)


def tubes(line, radius, light, rough):
    """Corners and faces. `light` is a colour for each ring, `radius` one for each ring as well."""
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
        out[:, :, c, 8:11] = light
        out[:, :, c, 14] = -1
    ring = (np.arange(n)[:, None] * k + np.arange(k - 1)[None]).reshape(-1, 1).astype(np.uint32)
    return out.reshape(-1, 16), (3 * ring + TUBE).reshape(-1, 3)


def shades(r, line, root, tip, spread=0.25):
    """A colour for each ring: hairs differ, and the sun has bleached their ends."""
    n, k = line.shape[:2]
    s = np.linspace(0, 1, k)[None, :, None]
    bleach = np.clip(r.normal(0.45, 0.35, (n, 1, 1)), 0, 1.4)
    c = coat.linear(root) + (coat.linear(tip) - coat.linear(root)) * bleach * coat.ramp(0.25, 1.0, s)
    return (c * np.exp(r.normal(0, spread, (n, 1, 1)))).clip(0, 1)
