"""What two archers have with them in the camp, for the living village.

    blender.exe -b --factory-startup -P tools/blender/camp_kit.py -- [NAME ...] fixtures/life

  purse           a bag of leather on a cord. The origin is where the cord goes
                  over a belt, and it hangs down from there
  water-bottle    a bottle of leather with a strap. +Z runs from its bottom to the
                  stopper, the origin is the middle of its body, and the broad
                  sides look to +X and -X
  shoe            a man's left shoe that lies on its sole. The origin is under the
                  middle of it on the ground, and the toe points to +Y
  practice-blade  a wooden sword. The origin is in the closed hand, +Z runs to the
                  point and the edges look to +X and -X, as on the swords

Measures and sources stand in docs/history/story-things.md.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import farm_wood as wood  # noqa: E402
import objects  # noqa: E402
from farm_wood import TAU, unit  # noqa: E402
from hewn import ease, mix  # noqa: E402
from house_tools import rows  # noqa: E402
from court import hide  # noqa: E402
from tallies import curve, string  # noqa: E402


def leather(rings, u, v, tint, rough=1.0, ends=(False, False), at=(0.0, 0.0), closed=True):
    """A skin of leather. u and v are metres on the hide."""
    uv = hide(*np.broadcast_arrays(u, v), at)
    shells = wood.skin(rings, uv, rough, 1.0, ends, closed, end_uv=np.repeat(hide(0.0, 0.0)[None], rings.shape[1] + 1, axis=0) if any(ends) else None)
    shells[0][0][:, 8:11] = np.broadcast_to(tint, (*uv.shape[:2], 3)).reshape(-1, 3)
    for lid, _ in shells[1:]:
        lid[:, 8:11] = 0.5
    return wood.outward(shells)


def lengths(p):
    return np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1)))


def purse():
    """Ten shillings weigh 145 grams and pull it into the form of a drop."""
    around, rng = 96, np.random.default_rng(1001)
    q = np.arange(around) * TAU / around
    line = np.array([(0.0, -0.2080), (0.018, -0.2075), (0.034, -0.2020), (0.0435, -0.1890), (0.0445, -0.1720), (0.0400, -0.1520), (0.0310, -0.1330), (0.0200, -0.1180),
                     (0.0115, -0.1090), (0.0098, -0.1050), (0.0120, -0.1005), (0.0190, -0.0930), (0.0265, -0.0860), (0.0300, -0.0800), (0.0305, -0.0775)])
    t = np.linspace(0, len(line) - 1, 74)
    line = np.stack([np.interp(t, np.arange(len(line)), line[:, i]) for i in range(2)], axis=1)
    for _ in range(4):
        line[1:-1] = 0.25 * line[:-2] + 0.5 * line[1:-1] + 0.25 * line[2:]
    r, z = line.T
    near = np.exp(-(((z + 0.105) / 0.020) ** 2))
    phase = rng.uniform(0, TAU, 6)
    fold = np.cos(13 * (q + 0.08 * np.cos(2 * q + phase[0])) + phase[1]) + 0.45 * np.cos(7 * q + phase[2])
    # Coins press through at the bottom.
    coin = objects.noise(1002, len(r), around, (4.2, 4.0))
    full = ease(-0.150, -0.190, z)
    far = r[:, None] * (1 + 0.24 * near[:, None] * fold * np.where(z > -0.105, 1.25, 1.0)[:, None] + 0.05 * full[:, None] * np.tanh(1.4 * coin)) + 0.0011 * full[:, None] * coin
    far = np.maximum(far, 1e-4)
    flat = np.interp(z, [-0.208, -0.17, -0.12, -0.078], [0.66, 0.64, 0.95, 0.80])[:, None]
    up = z[:, None] + 0.0030 * np.cos(3 * q + phase[3]) * ease(-0.095, -0.078, z)[:, None]
    p = np.stack([far * np.cos(q), flat * far * np.sin(q), up * np.ones_like(far)], axis=-1)
    # The mouth is turned in.
    inner = p[-1] * [0.93, 0.93, 1.0] + [0, 0, -0.0005]
    p = np.concatenate([p, [p[-1] * [0.985, 0.985, 1] + [0, 0, 0.0012], inner, inner * [0.8, 0.8, 1] + [0, 0, -0.010]]])
    run = lengths(np.stack([np.hypot(p[:, 0, 0], p[:, 0, 1]), p[:, 0, 2]], axis=1))
    ring = np.arange(around + 1) / around
    pz = np.concatenate([p, p[:, :1]], axis=1)[..., 2]
    coin = np.concatenate([coin, np.zeros((3, around))])
    rub = np.clip(0.55 * np.concatenate([coin, coin[:, :1]], axis=1) * ease(-0.14, -0.18, pz) + 0.35 * ease(-0.15, -0.20, pz), 0, 1)
    dark = np.exp(-(((pz + 0.105) / 0.010) ** 2))
    tint = mix(np.ones((*pz.shape, 3)) * [0.86, 0.70, 0.58], [1.30, 1.10, 0.90], rub)
    tint = mix(tint, [0.30, 0.24, 0.20], 0.65 * dark)
    shells = leather(p, 0.26 * ring[None], run[:, None], tint, 1 - 0.20 * rub, at=(0.005, 0.01))
    # A seam goes down one side and round the bottom.
    for k in np.linspace(4, 60, 34).astype(int):
        here = p[k, 0]
        shells += string(here + np.array([[0.0002, -0.0022, -0.0010], [0.0012, 0.0, 0.0], [0.0002, 0.0022, 0.0010]]), 0.00045, (0.62, 0.52, 0.40), 5)
    # The cord goes twice round the neck and up to the belt.
    a = np.linspace(0.3, 0.3 + TAU * 2.2, 60)
    shells += string(np.stack([0.0128 * np.cos(a), 0.0122 * np.sin(a), -0.1085 + 0.0058 * (a - a[0]) / (a[-1] - a[0])], axis=1), 0.0014)
    for way in (-1, 1):
        line = [(way * 0.012, 0.003 * way, -0.105), (way * 0.0155, 0.001, -0.090), (way * 0.013, 0.0, -0.060), (way * 0.008, 0.001, -0.025), (way * 0.0045, 0.0, -0.006), (0.0, 0.0, 0.0)]
        shells += string(curve(line, 26), 0.0014)
        tail = [(way * 0.012, -0.004, -0.106), (way * 0.021, -0.012, -0.112), (way * 0.025, -0.019, -0.128), (way * 0.024, -0.022, -0.150 - 0.01 * way)]
        shells += string(curve(tail, 18), 0.0014)
        end = np.array(tail[-1])
        q = np.linspace(0, TAU * 1.2, 14)
        shells += string(end + np.stack([0.0020 * np.cos(q), 0.0020 * np.sin(q), 0.0018 * np.sin(2 * q)], axis=1), 0.0014)
    return shells


def bottle():
    """Two pieces of hide sewn at the sides, hardened over a form and waxed. The
    seams have loops that the strap goes through."""
    around, rng = 108, np.random.default_rng(1011)
    z = np.concatenate([[-0.0985, -0.0980, -0.0960, -0.0920], np.linspace(-0.085, 0.066, 34), np.linspace(0.071, 0.118, 16), [0.1205, 0.1215]])
    broad = np.interp(z, [-0.0985, -0.096, -0.085, -0.05, 0.0, 0.035, 0.060, 0.078, 0.092, 0.110, 0.1215], [0.052, 0.0565, 0.0610, 0.0655, 0.0660, 0.0610, 0.0480, 0.0290, 0.0190, 0.0180, 0.0195])
    deep = np.interp(z, [-0.0985, -0.096, -0.085, -0.05, 0.0, 0.035, 0.060, 0.078, 0.092, 0.110, 0.1215], [0.0330, 0.0370, 0.0420, 0.0465, 0.0460, 0.0410, 0.0320, 0.0215, 0.0165, 0.0160, 0.0172])
    for v in (broad, deep):
        v[4:-3] = np.convolve(np.pad(v, 2, mode="edge"), [0.1, 0.2, 0.4, 0.2, 0.1], mode="valid")[4:-3]
    q = np.arange(around) * TAU / around
    # The seam stands out as a ridge at both narrow sides.
    ridge = np.exp(-((np.abs(np.sin(q) ** 2 - 1) / 0.006) ** 1.0)) * np.interp(z, [-0.098, -0.09, 0.085, 0.10], [0.4, 1, 1, 0.2])[:, None]
    dent = objects.noise(1012, len(z), around, (11, 7))
    far = 1 + 0.022 * dent * np.interp(z, [-0.095, -0.07, 0.05, 0.08], [0.2, 1, 1, 0.1])[:, None]
    # One side is pressed in, where it lay against the ribs of its owner.
    push = 0.10 * np.exp(-(((q - 0.0 + np.pi) % TAU - np.pi) / 0.7) ** 2) * np.exp(-(((z + 0.02) / 0.05) ** 2))[:, None]
    x = deep[:, None] * np.cos(q) * (far - push)
    y = broad[:, None] * np.sin(q) * far + 0.0075 * ridge * np.sign(np.sin(q))
    p = np.stack([x, y, np.broadcast_to(z[:, None], x.shape)], axis=-1)
    run = lengths(np.stack([y[:, around // 4], z], axis=1))
    ring = np.append(q, TAU)
    cloud = np.concatenate([dent, dent[:, :1]], axis=1)
    fold = np.concatenate([ridge, ridge[:, :1]], axis=1)
    rub = np.clip(0.75 * np.maximum(fold, 0) + 0.25 * np.maximum(cloud - 0.5, 0), 0, 1)
    tint = mix(np.ones((*cloud.shape, 3)) * [0.46, 0.33, 0.25], [0.98, 0.78, 0.60], 0.55 * rub) * (1 + 0.10 * cloud)[..., None]
    tint = mix(tint, [0.20, 0.15, 0.12], 0.4 * ease(0.085, 0.120, np.broadcast_to(z[:, None], cloud.shape)))
    shells = leather(p, (0.062 * ring)[None], run[:, None], tint, 0.72 + 0.10 * np.clip(cloud, -1, 1), (True, True), (0.01, 0.03))
    # Two rows of stitches beside each seam.
    for way in (-1, 1):
        for h in np.arange(-0.086, 0.088, 0.0062):
            k = np.argmin(np.abs(z - h))
            for side in (-1, 1):
                c = np.pi / 2 * way + side * 0.105
                column = int(round((c % TAU) / TAU * around)) % around
                here = p[k, column]
                out = unit(here * [1 / 0.0021, 1 / 0.0042, 0] + 1e-9)
                shells += string(here + np.outer([-0.0002, 0.0006, -0.0002], out) + np.outer([-0.0021, 0, 0.0021], [0, 0, 1.0]), 0.0005, (0.55, 0.47, 0.36), 5)
    # A wooden stopper with a cord, so that nobody loses it.
    top = np.array([0.112, 0.1185, 0.1215, 0.1225, 0.1300, 0.1330, 0.1345])
    r = np.array([0.0140, 0.0148, 0.0150, 0.0172, 0.0178, 0.0160, 0.0120])
    shells += wood.pole(np.stack([0 * top, 0 * top, top], axis=1), r, 22, seed=1013, edge=0, tint=(0.62, 0.50, 0.37), flats=0.02, up=(1, 0, 0))
    a = np.linspace(0, TAU * 1.15, 26)
    shells += string(np.stack([0.0205 * np.cos(a), 0.0215 * np.sin(a), 0.1030 + 0.0012 * a / TAU], axis=1), 0.0012)
    shells += string(curve([(0.020, 0.004, 0.1035), (0.031, 0.006, 0.112), (0.029, 0.005, 0.130), (0.015, 0.002, 0.1345), (0.0, 0.0, 0.1350)], 20), 0.0012)
    # The strap goes through a loop on either side and hangs behind the bottle.
    for way in (-1, 1):
        for h in (0.050, -0.062):
            k = np.argmin(np.abs(z - h))
            base = broad[k] + 0.004
            a = np.linspace(-0.5 * np.pi, 0.5 * np.pi, 12)
            line = np.stack([0 * a, way * (base + 0.0135 * np.cos(a)), h + 0.0115 * np.sin(a)], axis=1)
            out = np.stack([0 * a, way * np.cos(a), np.sin(a)], axis=1)
            shells += band(line, out, 0.022, 0.0028, (0.55, 0.42, 0.33))
    low, high = -0.080, 0.062
    line = curve([(0.0, -0.0735, low), (0.0, -0.0760, -0.040), (0.0, -0.0745, 0.020), (-0.002, -0.0680, high), (-0.020, -0.080, 0.110), (-0.060, -0.085, 0.060), (-0.078, -0.055, -0.045),
                  (-0.074, 0.010, -0.105), (-0.066, 0.065, -0.050), (-0.040, 0.082, 0.060), (-0.012, 0.075, 0.095), (0.0, 0.0685, high), (0.0, 0.0745, 0.020), (0.0, 0.0760, -0.040), (0.0, 0.0735, low)], 120)  # fmt: skip
    middle = np.stack([0 * line[:, 0] - 0.02, 0 * line[:, 1], line[:, 2] * 0.0 + 0.0], axis=1)
    out = unit((line - middle) * [1, 1, 0.55])
    shells += band(line, out, 0.0175, 0.0024, (0.80, 0.64, 0.50))
    return shells


def band(path, out, wide, thick, tint, rough=1.0):
    """A strap of leather of any width along a path. Its face looks to out."""
    path = np.asarray(path, dtype=float)
    ahead = unit(np.gradient(path, axis=0))
    out = np.broadcast_to(np.asarray(out, dtype=float), path.shape)
    # Given out goes across the loops and along the strap, whichever is square to it.
    side = unit(np.cross(ahead, out))
    out = np.cross(side, ahead)
    around = 14
    q = (np.arange(around) + 0.5) * TAU / around
    a, b = (np.sign(v) * np.abs(v) ** 0.35 for v in (np.cos(q), np.sin(q)))
    rings = path[:, None] + (0.5 * np.asarray(wide) * np.ones(len(path)))[:, None, None] * a[:, None] * side[:, None] + 0.5 * thick * b[:, None] * out[:, None]
    run = lengths(path)
    return leather(rings, (0.5 * np.max(wide) * np.append(a, a[0]))[None], run[:, None], np.asarray(tint), rough, (True, True), (0.0, 0.01))


def shoe():
    """A turned shoe that comes up to the ankle, with a latchet over the foot, trodden
    down on the outer side of its heel. Nobody is in it, so it has sunk together."""
    around = 128
    # The sole, seen from above, for a left foot: half a turn from the heel on the
    # outside to the toe and back on the inside.
    outside = np.array([(0.0, -0.132), (-0.020, -0.130), (-0.032, -0.112), (-0.0335, -0.080), (-0.034, -0.030), (-0.0415, 0.025), (-0.0440, 0.060), (-0.0385, 0.092), (-0.0275, 0.118), (-0.0110, 0.1345), (0.006, 0.1400)])
    inside = np.array([(0.006, 0.1400), (0.0200, 0.1310), (0.0340, 0.103), (0.0405, 0.062), (0.0345, 0.025), (0.0240, -0.015), (0.0255, -0.060), (0.0300, -0.092), (0.0250, -0.122), (0.0, -0.132)])
    line = np.concatenate([curve(np.column_stack([outside, 0 * outside[:, 0]]), 90)[:-1], curve(np.column_stack([inside, 0 * inside[:, 0]]), 90)[:-1]])[:, :2]
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(np.concatenate([line, line[:1]]), axis=0), axis=1)))
    at = np.arange(around) / around * run[-1]
    line = np.stack([np.interp(at, run, np.append(line[:, i], line[0, i])) for i in range(2)], axis=1)
    x, y = line.T
    # Where each of these goes up to: the opening at the ankle, whose front lies far back.
    turn = np.arctan2(x - 0.0, y + 0.062)
    front = np.exp(-((turn / 0.60) ** 2))
    ox, oy = 0.0375 * np.sin(turn), -0.072 + 0.047 * np.cos(turn) + 0.010 * front
    oz = 0.092 - 0.012 * front + 0.006 * np.cos(2 * turn) - 0.004 * np.sin(turn)
    t = np.concatenate([np.linspace(0, 0.10, 4), np.linspace(0.16, 1, 26)])[:, None]
    bottom = np.stack([x, y, np.full(around, 0.0048)], axis=1)
    top = np.stack([ox, oy, oz], axis=1)
    out = unit(np.stack([np.gradient(np.append(y, y[0]))[:-1], -np.gradient(np.append(x, x[0]))[:-1], 0 * x], axis=1))
    out *= np.sign((out * (bottom - [0, 0, 0])).sum(axis=1).mean())
    toe = ease(0.02, 0.13, y)[:, None]
    long = np.linalg.norm(top - bottom, axis=1)[:, None]
    first = bottom + (0.0100 * (1 - 0.35 * toe)) * out + [0, 0, 1.0] * (0.040 - 0.004 * toe)
    # Over the toes the leather runs back nearly flat, at the heel it stands up.
    ahead = np.clip((y - oy) / 0.14, 0, 1)
    second = top + np.stack([0.55 * (x - ox) * ahead + 0.10 * (x - ox) * (1 - ahead), 0.50 * (y - oy) * (y > oy), -0.030 + 0.004 * ahead], axis=1)
    p = ((1 - t) ** 3)[..., None] * bottom + (3 * t * (1 - t) ** 2)[..., None] * first + (3 * t**2 * (1 - t))[..., None] * second + (t**3)[..., None] * top
    n, share = len(t), t[:, 0]
    # Creases go over the ball of the foot, and the shaft has folded in a little.
    ball = np.exp(-(((p[..., 1] - 0.048) / 0.024) ** 2)) * ease(0.25, 0.55, t)
    p[..., 2] -= 0.0022 * ball * (0.5 + 0.5 * np.cos((p[..., 1] - 0.045) / 0.0021 + 9 * p[..., 0]))
    shaft = ease(0.45, 0.8, t) * ease(-0.01, -0.05, p[..., 1])
    wrinkle = np.sin(p[..., 2] / 0.0036 + 2.0 * np.sin(2 * turn) + 1)
    p[..., :2] += (0.0014 * shaft * wrinkle)[..., None] * unit(np.stack([np.sin(turn), np.cos(turn)], axis=1))
    lump = objects.noise(1021, n, around, (8, 6))
    p[..., 2] += 0.0011 * lump * ease(0.1, 0.4, t)
    # It leans over to the side where nobody holds it.
    p[..., 0] -= 0.012 * ease(0.03, 0.10, p[..., 2]) * ease(0.02, -0.03, p[..., 1])
    # The leather is 2.2 mm thick. At the opening it goes over and down inside.
    grow = unit(np.cross(np.gradient(p, axis=0), np.roll(p, -1, axis=1) - np.roll(p, 1, axis=1)))
    if (grow[n // 2] * (p[n // 2] - [0, 0, 0.04])).sum() < 0:
        grow = -grow
    inner = p - 0.0022 * grow
    lip = 0.5 * (p[-1] + inner[-1]) + [0, 0, 0.0010]
    rings = np.concatenate([p, lip[None], inner[::-1][:-2]])
    up = np.append(0, np.cumsum(np.linalg.norm(np.diff(rings, axis=0), axis=2).mean(axis=1)))
    ring = np.append(at, run[-1])
    close = lambda v: np.concatenate([v, v[:, :1]], axis=1)
    inside_ = np.concatenate([np.zeros(n + 1), np.ones(n - 2)])[:, None] * np.ones(around + 1)
    height = close(rings[..., 2])
    scuff = np.clip(0.8 * ease(0.040, 0.012, height) * ease(0.05, 0.13, close(rings[..., 1])) + 0.35 * np.maximum(close(np.concatenate([lump, lump[-1:], lump[::-1][:-2]])), 0), 0, 1)
    dust = ease(0.050, 0.004, height)
    tint = mix(np.ones((*height.shape, 3)) * [0.56, 0.42, 0.33], [0.92, 0.74, 0.58], 0.65 * scuff)
    tint = mix(tint, [1.35, 1.35, 1.25], 0.42 * dust * (1 - inside_))
    tint = mix(tint, [0.52, 0.42, 0.34], 0.8 * inside_)
    shells = leather(rings, ring[None], up[:, None], tint, 1 - 0.15 * scuff, at=(0.002, 0.03))
    # The sole with the welt in its seam. A turned shoe has no heel.
    steps = np.array([(0.02, 0.0050), (0.5, 0.0046), (0.90, 0.0050), (0.985, 0.0056), (1.012, 0.0048), (1.018, 0.0030), (1.005, 0.0012), (0.97, 0.0002), (0.6, 0.0), (0.02, 0.0004)])
    middle = np.array([0.0, 0.004])
    base = np.stack([np.concatenate([middle + s * (line - middle), np.full((around, 1), h)], axis=1) for s, h in steps])
    # Its waist does not touch the ground, and the toe turns up a little.
    lift = 0.0022 * np.exp(-(((base[..., 1] + 0.035) / 0.030) ** 2)) + 0.010 * ease(0.095, 0.150, base[..., 1]) ** 1.5
    base[..., 2] += lift
    far = close(base)
    worn_ = np.exp(-(((far[..., 1] - 0.055) / 0.040) ** 2)) + np.exp(-(((far[..., 1] + 0.105) / 0.030) ** 2))
    shells += wood.outward(leather(base[::-1], far[::-1, :, 0], far[::-1, :, 1], (mix(np.ones((*worn_.shape, 3)) * [0.62, 0.50, 0.40], [0.34, 0.28, 0.23], 0.7 * np.clip(worn_, 0, 1)))[::-1], 1.0))
    for v, _ in shells[:1]:
        v[:, 2] += 0.010 * ease(0.095, 0.150, v[:, 1]) ** 1.5 * ease(0.05, 0.0, v[:, 2])
    # The latchet comes from the inner side over the foot and is tied through two holes.
    index = lambda px, py, h: np.argmin((x - px) ** 2 + (y - py) ** 2)
    a, b = index(0.030, 0.012, 0), index(-0.038, 0.008, 0)
    row = lambda h: np.argmin(np.abs(share - h))
    left, right = p[row(0.42), a], p[row(0.46), b]
    crest = p[row(0.80), index(0.004, 0.140, 0)]
    strap = curve([left + [0.002, 0, -0.006], left + [0.0015, 0.0, 0.010], crest + [0.013, -0.002, 0.0022], crest + [-0.011, -0.003, 0.0018], right + [-0.0020, 0.0, 0.006]], 36)
    up_ = unit(np.stack([strap[:, 0] * 1.0, 0 * strap[:, 0], 0.030 + 0 * strap[:, 0]], axis=1))
    shells += band(strap, up_, np.interp(np.linspace(0, 1, 36), [0, 0.3, 1], [0.024, 0.0165, 0.0125]), 0.0022, (0.50, 0.38, 0.30))
    end = strap[-3] + [-0.0022, 0, 0.0]
    q = np.linspace(0, TAU * 1.3, 16)
    shells += string(end + np.stack([-0.0015 - 0.001 * np.sin(2 * q), 0.0042 * np.cos(q), 0.0040 * np.sin(q)], axis=1), 0.0012, (0.50, 0.38, 0.29))
    for way, long_ in ((1, 0.052), (-1, 0.038)):
        t2 = np.linspace(0, 1, 12)
        tail = end + np.stack([-0.002 - 0.012 * t2, way * (0.004 + 0.022 * t2), 0.004 * np.sin(np.pi * t2) - long_ * t2**1.4 * 0.62], axis=1)
        shells += string(tail, 0.0012, (0.50, 0.38, 0.29))
    return shells


def blade():
    """Cut from one plank of ash and as long as a real one, with a cross-piece that
    is pushed over the grip and pegged."""
    tip, guard, butt = 0.752, 0.052, -0.118
    z = np.concatenate([[guard - 0.012], rows(guard, tip - 0.060, 0.020), [tip - 0.045, tip - 0.030, tip - 0.016, tip - 0.006, tip - 0.001, tip]])
    wide = np.interp(z, [guard - 0.012, guard, tip - 0.060, tip - 0.030, tip - 0.016, tip - 0.006, tip], [0.040, 0.041, 0.033, 0.030, 0.0245, 0.0150, 0.0060])
    thick = np.interp(z, [guard - 0.012, guard, 0.40, tip - 0.03, tip], [0.0175, 0.0170, 0.0140, 0.0115, 0.0085])
    around = 40
    q = np.arange(around) * TAU / around
    c, s = np.cos(q), np.sin(q)
    # Blades that met it have left nicks in both edges, most of them near the middle.
    rng = np.random.default_rng(1031)
    nick = np.zeros((len(z), around))
    fine = np.concatenate([z, []])
    for _ in range(26):
        h, side = np.clip(rng.normal(0.44, 0.15), 0.12, 0.72), rng.choice([0.0, np.pi])
        off = (q - side - rng.normal(0, 0.12) + np.pi) % TAU - np.pi
        nick += rng.uniform(0.0008, 0.0030) * np.exp(-(((fine[:, None] - h) / rng.uniform(0.004, 0.009)) ** 2) - (off / 0.35) ** 2)
    x = 0.5 * wide[:, None] * np.sign(c) * np.abs(c) ** 0.80 - np.sign(c) * nick
    y = 0.5 * thick[:, None] * np.sign(s) * np.abs(s) ** 1.05 * (1 + 0.012 * objects.noise(1032, len(z), around, (6, 3)))
    bow = 0.0035 * np.sin(np.pi * (z - guard) / (tip - guard))
    rings = np.stack([x, y + bow[:, None], np.broadcast_to(z[:, None], x.shape)], axis=-1)
    def grained(rings, z, start=0.0):
        far = np.concatenate([rings[..., 0], rings[:, :1, 0]], axis=1)
        side = np.where(np.append(s, s[0]) >= 0, 0.25, 0.75)
        return wood.on_ash(side + 0.90 * far * np.where(side < 0.5, 1, -1) / 0.106, (start + z)[:, None] + 0 * far)
    edge = np.append(np.abs(c), 1.0)[None] ** 6
    dirt = np.clip(0.30 + 0.12 * np.concatenate([(n := objects.noise(1033, len(z), around, (7, 5))), n[:, :1]], axis=1), 0, 1)
    tint = mix(np.ones((len(z), around + 1, 3)) * [0.74, 0.62, 0.48], [0.50, 0.43, 0.35], dirt)
    fresh = np.clip(np.concatenate([nick, nick[:, :1]], axis=1) / 0.0016, 0, 1)
    tint = mix(tint, [1.15, 1.02, 0.82], 0.55 * fresh)
    shells = wood.skin(rings, grained(rings, z), 1 - 0.12 * edge, 1.0, (True, True))
    shells[0][0][:, 8:11] = tint.reshape(-1, 3)
    shells = wood.outward(shells)
    # The grip has corners that two hands have rounded, and widens to a knob.
    z = np.concatenate([[butt, butt + 0.0008, butt + 0.003, butt + 0.008], rows(butt + 0.016, guard - 0.004, 0.008)])
    wide = np.interp(z, [butt, butt + 0.0008, butt + 0.003, butt + 0.012, butt + 0.024, butt + 0.036, -0.03, guard], [0.030, 0.0365, 0.0405, 0.0425, 0.0400, 0.0310, 0.0300, 0.0320])
    thick = np.interp(z, [butt, butt + 0.0008, butt + 0.003, butt + 0.012, butt + 0.030, -0.03, guard], [0.0170, 0.0205, 0.0225, 0.0235, 0.0220, 0.0225, 0.0230])
    rings = np.stack([0.5 * wide[:, None] * np.sign(c) * np.abs(c) ** 0.78, 0.5 * thick[:, None] * np.sign(s) * np.abs(s) ** 0.78, np.broadcast_to(z[:, None], (len(z), around))], axis=-1)
    hold = wood.palms(z, (0.0, 0.060))[:, None] * np.ones(around + 1)
    grip = wood.skin(rings, grained(rings, z, 0.0), 1 - 0.42 * hold, 1.0, (True, True))
    grip[0][0][:, 8:11] = mix(np.ones((*hold.shape, 3)) * [0.70, 0.58, 0.44], [0.62, 0.45, 0.30], hold).reshape(-1, 3)
    shells += wood.outward(grip)
    # The cross-piece.
    h = np.concatenate([[-0.0920, -0.0912, -0.0890], rows(-0.082, 0.082, 0.012), [0.0890, 0.0912, 0.0920]])
    end = np.interp(np.abs(h), [0.082, 0.0890, 0.0912, 0.0920], [1, 0.97, 0.88, 0.74])
    swell = np.interp(np.abs(h), [0, 0.022, 0.034, 0.092], [0.0315, 0.0310, 0.0240, 0.0205]) * end
    deep = np.interp(np.abs(h), [0, 0.022, 0.034, 0.092], [0.0340, 0.0335, 0.0245, 0.0200]) * end
    rings = np.stack([np.broadcast_to(h[:, None], (len(h), around)), 0.5 * deep[:, None] * np.sign(c) * np.abs(c) ** 0.55, guard - 0.006 + 0.5 * swell[:, None] * np.sign(s) * np.abs(s) ** 0.55], axis=-1)
    fold = 0.5 + 0.42 * np.append(c, c[0])
    guard_ = wood.skin(rings, wood.on_ash(fold[None], 0.5 + h[:, None]), 1.0, (0.66, 0.56, 0.44), (True, True))
    shells += wood.outward(guard_)
    for way in (-1, 1):
        shells += wood.stud((0.0, way * 0.0166, guard - 0.006), (0, way, 0), 0.0042, 0.0014, wood.SPLIT, (0, 0.1), tint=0.72, around=12)
    return shells


MODELS = {"purse": (purse, "leather"), "water-bottle": (bottle, "leather"), "shoe": (shoe, "leather"), "practice-blade": (blade, "wood")}


def main():
    folder, chart = Path(sys.argv[-1]), wood.atlas()
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        make, layer = MODELS[name]
        objects.write(folder / f"{name}.bin", [(layer, chart, wood.packed(make()))])


if __name__ == "__main__":
    main()
