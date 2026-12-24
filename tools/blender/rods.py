"""Twelve hazel rods as they stand at a stool, what is left of them when they are
cut, and the faggot that they make.

    blender.exe tools/blender/rods.py -- TREES fixtures/life assets/life/rods.json

TREES is the folder with hazel.treegen, the bush of the village. The rods have
its bark and its leaves, as they grow beside it. All lengths are in metres.

A rod has its cut end at the origin and grows along +Z. The faggot is made of
the same twelve, so that nothing changes when the last of them goes into it. The
list of the places that they have at the stool and in the faggot goes to
assets/life/rods.json, which the game reads as well.

At the stool he looks along -Y and has his left at +X. A stroke comes down from
his right, so a cut looks up to his left. In the faggot +Z goes from the butts
to the tips, and the origin is where it balances on a shoulder.

R: rods of seven or eight years, 25 to 34 mm thick at the cut and a little over
two metres long. C: how each of them grew.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

import hewn
import objects

TAU = 2 * np.pi
SIZE = 512  # texels of both charts, each way
#: The bark goes round once and so far along before it goes back. Below it lie
#: the cut faces, eight of them side by side.
ROWS, ALONG = 440, 0.24
END, ENDS = 64, 448
SLANT = 0.78  # how steep a cut is
RODS = 12
BALANCE = 0.85  # from the butts of a faggot to the point where it balances
BONDS = (-0.42, 0.38)  # where it is bound, from there
GREEN = 900.0  # kilograms of a cubic metre of hazel with its sap

#: Where the cuts are at the stool, from the point of the ground in its middle,
#: in the order in which he takes them: the nearest first.
CUTS = np.array([
    (-0.150, 0.105, 0.235), (0.085, 0.112, 0.260), (-0.030, 0.090, 0.215), (0.170, 0.030, 0.245),
    (-0.205, 0.010, 0.270), (0.050, 0.005, 0.225), (-0.085, -0.010, 0.250), (0.215, -0.085, 0.280),
    (-0.150, -0.100, 0.230), (0.105, -0.105, 0.255), (-0.025, -0.115, 0.270), (0.030, -0.205, 0.240),
])  # fmt: skip

#: He takes them from the near side to the far one, to and fro, so that the next
#: one is never far from the last.
TAKEN = [0, 2, 1, 3, 5, 6, 4, 8, 10, 9, 7, 11]


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def turned(axis):
    """The turn as x, y, z, w that takes +Z to this way the short way round."""
    axis = unit(np.asarray(axis, dtype=float))
    q = np.array([-axis[1], axis[0], 0.0, 1.0 + axis[2]])
    return q / np.linalg.norm(q)


def rolled(q, angle):
    """The same after a turn about +Z."""
    x, y, z, w = q
    s, c = np.sin(angle / 2), np.cos(angle / 2)
    return np.array([x * c + y * s, y * c - x * s, z * c + w * s, w * c - z * s])


def moved(q, at, points):
    """Points and ways after a turn, and after a step if there is one."""
    v, w = np.asarray(q[:3]), q[3]
    twice = 2 * np.cross(v, points)
    return points + w * twice + np.cross(v, twice) + (0 if at is None else np.asarray(at))


def placed(shell, q, at):
    vertices, faces = shell
    vertices = vertices.copy()
    vertices[:, :3] = moved(q, at, vertices[:, :3].astype(float))
    vertices[:, 4:7] = moved(q, None, vertices[:, 4:7].astype(float))
    return vertices, faces


def bush(path):
    """The colours, slopes and gloss of the bark and of the leaves."""
    raw = Path(path).read_bytes()
    size = struct.unpack("<I", raw[4:8])[0]
    head, at = json.loads(raw[8 : 8 + size]), 8 + size
    maps = []
    for material in head["materials"]:
        w, h = (material["maps"][0][k] for k in ("width", "height"))
        if (w, h) != (SIZE, SIZE):
            raise ValueError(f"a chart of the bush is {w} by {h}")
        maps.append(np.frombuffer(raw, np.uint8, 12 * w * h, at).reshape(3, h, w, 4).copy())
        at += 12 * w * h
    return maps


def rings_of(rng, size):
    """A rod cut across: pale wood, seven or eight years of it, and its bark."""
    y, x = (np.mgrid[0:size, 0:size] + 0.5) - size / 2
    far = np.hypot(x * 1.03 + 1.2, y) / (0.46 * size)
    fine = objects.noise(int(rng.integers(1 << 30)), size, size, (0.9, 0.9))
    year = 0.5 + 0.5 * np.cos(TAU * (7.3 * far**0.85 + 0.06 * fine))
    colour = np.array([212, 186, 143]) * (0.90 + 0.10 * year + 0.03 * fine)[..., None]
    pith = np.exp(-((far / 0.07) ** 2))[..., None]
    colour = colour * (1 - 0.35 * pith)
    rim = np.clip((far - 0.90) / 0.05, 0, 1)[..., None]
    colour = colour * (1 - rim) + np.array([104, 78, 52]) * rim
    # The edge of the hatchet leaves fine lines across it.
    line = objects.noise(int(rng.integers(1 << 30)), size, size, (0.8, 14))
    return objects.chart(colour, 0.72 + 0.03 * fine, 0.00002 * line + 0.00002 * year, (0.0006, 0.0006))


def bark_chart(own):
    """The bark of the bush, and the cut faces below it."""
    colour = own[0][:, :, :3].astype(float)
    light = colour.mean(axis=2)
    pitch = (0.10 / SIZE, ALONG / ROWS)
    planes = objects.chart(colour, own[2][:, :, 1] / 255 * 0.95, 0.000004 * (light - light.mean()), pitch)
    rng = np.random.default_rng(1368)
    for k in range(SIZE // END):
        for plane, part in zip(planes, rings_of(rng, END), strict=True):
            plane[ENDS:, k * END : (k + 1) * END] = part
    return hewn.coarse(planes)


def leaf_chart(own):
    """The leaves of the bush. What is not leaf is left out by the renderer."""
    planes = [plane.copy() for plane in own]
    planes[1][:, :, 3] = 255
    planes[2][:, :, 0], planes[2][:, :, 2], planes[2][:, :, 3] = 255, 0, 255
    # Leaf or no leaf, with a soft edge of a few steps, packs better.
    planes[0][:, :, 3] = np.round(planes[0][:, :, 3] / 17.0) * 17
    # Nobody sees the colour of what is left out.
    bare = planes[0][:, :, 3] == 0
    for plane in planes:
        plane[bare, :3] = plane[~bare, :3].mean(axis=0)
    return hewn.coarse(planes)


def on_bark(turn, run):
    """The chart round a rod, and so far along it."""
    t = np.abs((np.asarray(run, dtype=float) / ALONG) % 2 - 1)
    return np.stack(np.broadcast_arrays(turn, (4 + t * (ROWS - 8)) / SIZE), axis=-1)


def on_end(which, x, y, radius):
    """The chart of a cut face, for points across the rod."""
    at = np.stack([x, y], axis=-1) / radius * 0.45 * END
    return (at + [(which % 8 + 0.5) * END, ENDS + 0.5 * END]) / SIZE


def tube(name, path, radius, around, start=0.0, uneven=None, tint=1.0, cut=None, which=0):
    """Wood along a path. cut is how steep its first face is, and which of the
    cut faces lies there. The other end is as thin as a bud."""
    path = np.asarray(path, dtype=float)
    ahead = unit(np.gradient(path, axis=0))
    side = np.empty_like(path)
    last = np.array([1.0, 0, 0])
    for i, way in enumerate(ahead):
        last = unit(last - way * (last @ way))
        side[i] = last
    up = np.cross(ahead, side)
    a = np.arange(around) * TAU / around
    c, s = np.cos(a), np.sin(a)
    radius = np.broadcast_to(radius, len(path))[:, None]
    wide = radius * (1 if uneven is None else uneven)
    rings = path[:, None] + (wide * c)[..., None] * side[:, None] + (wide * s)[..., None] * up[:, None]
    run = start + np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    along = np.repeat(run[:, None], around, axis=1)
    if cut is not None:
        # The rows close to a cut lean with it, less and less.
        off = np.linalg.norm(path - path[0], axis=1)
        lean = np.exp(-((off / 0.030) ** 2))[:, None] * -cut * (rings[:1, :, 0] - path[0, 0])
        rings[:, :, 2] += lean
        along = along + lean
    turn = np.arange(around + 1) / around
    uv = on_bark(turn[None], np.concatenate([along, along[:, :1]], axis=1))
    tint = np.asarray(tint, dtype=float)
    shade = np.broadcast_to(tint, (len(path), around, 3)).copy()
    rough = np.ones((len(path), around))
    if cut is not None:
        loop = np.append(np.arange(around), 0)
        face = on_end(which, (wide * c)[0][loop], (wide * s)[0][loop], wide.max())
        rings, uv = np.concatenate([rings[:1], rings]), np.concatenate([face[None], uv])
        shade, rough = np.concatenate([np.ones((1, around, 3)), shade]), np.concatenate([rough[:1], rough])
    return objects.shell(name, rings, uv, rough, shade)


#: What the bark of the bush is multiplied with, and its leaves.
BARK, LEAF = np.array([0.86, 1.00, 1.00]), np.array([0.30, 0.42, 0.20])
#: Where on the chart the leaves are: the middle of the stalk's end, and what
#: belongs to one across and along. Two single ones and two with three leaves.
SINGLE = ((127.0, 261.0, 122.0, 247.0), (386.0, 261.0, 122.0, 247.0))
SPRAY = ((136.0, 0.0, 112.0, 250.0), (366.0, 0.0, 108.0, 250.0))


def leaf(rng, at, way, up, long, chart):
    """A leaf from the end of its stalk, a little folded and hanging down."""
    way = unit(np.asarray(way, dtype=float))
    side = unit(np.cross(way, up))
    up = np.cross(side, way)
    u, v, wide, high = chart
    s, q = np.meshgrid([0, 0.5, 1.0], [-1.0, 0, 1.0], indexing="ij")
    half = long * wide / high
    fold, hang = rng.uniform(0.08, 0.26), rng.uniform(0.10, 0.34)
    lift = fold * half * q * q - hang * long * s * s
    p = at + (s * long)[..., None] * way + (q * half)[..., None] * side + lift[..., None] * up
    vertices = np.zeros((9, 16))
    vertices[:, :3] = p.reshape(-1, 3)
    faces = []
    for i in range(2):
        for j in range(2):
            a, b, c, d = 3 * i + j, 3 * i + j + 1, 3 * i + j + 4, 3 * i + j + 3
            faces += [(a, b, c), (a, c, d)]
    faces = np.array(faces)
    corner = vertices[faces, :3]
    face = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    normal = np.zeros((9, 3))
    for k in range(3):
        np.add.at(normal, faces[:, k], face)
    vertices[:, 4:7] = unit(normal)
    tone = LEAF * rng.uniform(0.75, 1.25)
    if rng.random() < 0.22:
        tone = tone * [2.0, 1.25, 0.8]
    vertices[:, 3], vertices[:, 7], vertices[:, 8:11] = 1.0, 0.036, tone
    vertices[:, 12] = ((u + q * wide) / SIZE).ravel()
    vertices[:, 13] = ((v + s * high) / SIZE).ravel()
    # The last number is the share of the light that goes through.
    vertices[:, 14], vertices[:, 15] = -1, 0.26
    return vertices, faces.astype("<u4")


def rod(k):
    """One of them: its wood, its leaves, its radius at the cut, what the cut looks
    like all round and the colour of its bark."""
    rng = np.random.default_rng(700 + k)
    long, thick = rng.uniform(2.06, 2.34), rng.uniform(0.0125, 0.0170)
    t = np.linspace(0, 1, 44) ** 1.15
    bend, way = rng.uniform(0.012, 0.045), rng.uniform(0, TAU)
    wave = [0.0035 * (1 - np.cos(TAU * n * t + p)) - 0.0035 * (1 - np.cos(p))
            for n, p in ((2, rng.uniform(0, TAU)), (3, rng.uniform(0, TAU)))]  # fmt: skip
    ease = np.minimum(1, t / 0.12) ** 2
    path = np.stack([bend * np.cos(way) * t**2 + ease * wave[0],
                     bend * np.sin(way) * t**2 + ease * wave[1], long * t], axis=1)  # fmt: skip
    radius = 0.0019 + (thick - 0.0019) * (1 - t) ** 0.92
    around = 18
    uneven = 1 + 0.035 * objects.noise(40 + k, len(t), around, (3.0, 6.0))
    uneven = np.clip(uneven, 0.93, 1.07)
    uneven[:4] = uneven[0]
    tone = BARK * rng.uniform(0.9, 1.12)
    wood = [tube("Rod", path, radius, around, start=k * 0.037, uneven=uneven, tint=tone, cut=SLANT, which=k)]
    leaves = []

    def at(share):
        return np.array([np.interp(share, t, path[:, i]) for i in range(3)])

    turn = rng.uniform(0, TAU)
    for share in np.linspace(0.50, 0.95, 7) + rng.uniform(-0.02, 0.02, 7):
        turn += TAU * 0.5 + rng.uniform(-0.5, 0.5)
        out = np.array([np.cos(turn), np.sin(turn), 0])
        size = (0.10 + 0.30 * (1 - share)) * rng.uniform(0.75, 1.25)
        s = np.linspace(0, 1, 7)[:, None]
        root, rise = at(share), rng.uniform(0.95, 1.25)
        twig = root + size * (out * (s - 0.25 * s**2) + np.array([0, 0, rise]) * (0.75 * s + 0.35 * s**2))
        wood.append(tube("Twig", twig, np.linspace(0.0026, 0.0009, 7), 7, start=share, tint=tone))
        for n, along in enumerate((0.45, 0.72)):
            flip = out if n else -out
            to = unit(np.cross(out, [0, 0, 1]) * (1 if n else -1) + 0.5 * flip + [0, 0, 0.15])
            here = twig[0] + (twig[-1] - twig[0]) * along
            leaves.append(leaf(rng, here, to, [0, 0, 1.0], rng.uniform(0.085, 0.120), SINGLE[n]))
        to = unit(twig[-1] - twig[-2] + [0, 0, -0.004])
        leaves.append(leaf(rng, twig[-2], to, unit([0, 0, 1.0] - out), rng.uniform(0.16, 0.21),
                           SPRAY[int(rng.integers(2))]))  # fmt: skip
    for share in np.linspace(0.58, 0.99, 9):
        turn += 2.4
        to = [np.cos(turn), np.sin(turn), 0.35]
        leaves.append(leaf(rng, at(share), to, [0, 0, 1.0], rng.uniform(0.075, 0.110), SINGLE[int(rng.integers(2))]))
    return wood, leaves, thick, uneven[0], tone


def stub(k, thick, rim, tone, q, at):
    """What stays of a rod: from its cut down into the ground."""
    rng = np.random.default_rng(900 + k)
    foot = np.array([0.72 * at[0], 0.72 * at[1], -0.07])
    down = moved(q, None, np.array([[0, 0, -1.0]]))[0]
    s = np.linspace(0, 1, 14)[:, None]
    reach = np.linalg.norm(foot - at)
    path = at * (1 - s) ** 2 + 2 * s * (1 - s) * (at + 0.45 * reach * down) + s**2 * foot
    grows = thick * (1 + 0.42 * s[:, 0] ** 2)
    around = len(rim)
    a = np.arange(around) * TAU / around
    # The first row is the rim of the rod that stood there.
    ahead = unit(np.gradient(path, axis=0))
    x = moved(q, None, np.array([[1.0, 0, 0]]))[0]
    side = unit(x - ahead * (ahead @ x)[:, None])
    up = np.cross(-ahead, side)
    wide = grows[:, None] * (rim + (1 - rim) * s)
    lift = np.exp(-((s[:, 0] * reach / 0.030) ** 2))[:, None] * -SLANT * wide * np.cos(a)
    rings = path[:, None] + (wide * np.cos(a))[..., None] * side[:, None] + (wide * np.sin(a))[..., None] * up[:, None]
    rings = rings - lift[..., None] * ahead[:, None]
    run = k * 0.037 - np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    along = run[:, None] + lift
    turn = np.arange(around + 1) / around
    uv = on_bark(turn[None], np.concatenate([along, along[:, :1]], axis=1))
    loop = np.append(np.arange(around), 0)
    face = on_end(k + 3, (wide * np.cos(a))[0][loop], (wide * np.sin(a))[0][loop], wide[0].max())
    dirt = 1 - 0.45 * s[:, 0, None] ** 3
    shade = np.repeat((dirt * np.ones((1, around)))[..., None] * tone, 1, axis=2)
    rings, uv = np.concatenate([rings[:1], rings]), np.concatenate([face[None], uv])
    shade = np.concatenate([np.ones((1, around, 3)) * rng.uniform(0.95, 1.05), shade])
    return objects.shell("Stub", rings, uv, 1.0, shade)


def old(k):
    """A stub from another year, grey and lower than the new ones."""
    rng = np.random.default_rng(1200 + k)
    turn, far = rng.uniform(0, TAU), 0.05 + 0.20 * np.sqrt(rng.random())
    foot = np.array([far * np.cos(turn), 0.8 * far * np.sin(turn) - 0.03, -0.06])
    high = rng.uniform(0.06, 0.13)
    head = foot + [0.25 * foot[0], 0.25 * foot[1], high + 0.06]
    path = head + np.linspace(0, 1, 7)[:, None] * (foot - head)
    # Its cut looks the other way round here, as the path goes down.
    thick = rng.uniform(0.012, 0.021)
    grey = np.array([0.62, 0.66, 0.66]) * rng.uniform(0.8, 1.1)
    vertices, faces = tube("Old stub", path, thick * np.linspace(1, 1.35, 7), 14, start=0.2 * k,
                           tint=grey, cut=0.35, which=k)  # fmt: skip
    vertices[:15, 8:11] = grey * [0.62, 0.55, 0.50]
    return vertices, faces


def bound(k):
    """Where a rod is in the faggot, and how it is turned there."""
    rng = np.random.default_rng(300 + k)
    inner = k < 3
    turn = TAU * k / 3 + 0.3 if inner else TAU * (k - 3) / 9
    far = 0.0185 if inner else 0.0480
    low = far * np.array([np.cos(turn), np.sin(turn)]) + rng.normal(0, 0.0012, 2)
    # They cross a little on their way up, where they are thinner.
    turn += rng.normal(0, 0.10)
    high = 0.62 * far * np.array([np.cos(turn), np.sin(turn)])
    at = np.array([*low, -BALANCE + rng.uniform(-0.045, 0.045)])
    ahead = np.array([*(high - low), 1.40])
    return rolled(turned(ahead), rng.uniform(0, TAU)), at


def bond(z, rods, seed):
    """A withy that was twisted and wound round the faggot twice. Its ends go
    under one another."""
    rng = np.random.default_rng(seed)
    thick = 0.0042
    n = 72
    a = np.linspace(0, 2 * TAU, 2 * n + 1)
    # So far out are the rods in each direction there.
    middle, reach = [], []
    for wood, q, at in rods:
        points = moved(q, at, wood[0][0][:, :3].astype(float))
        near = points[np.abs(points[:, 2] - z) < 0.05]
        middle.append(near[:, :2].mean(axis=0))
        reach.append(np.linalg.norm(near[:, :2] - middle[-1], axis=1).max())
    middle, reach = np.array(middle), np.array(reach)
    ways = np.stack([np.cos(a), np.sin(a)], axis=1)
    out = (ways @ middle.T + reach).max(axis=1)
    for _ in range(3):
        out = np.maximum(out, 0.25 * np.roll(out, 1) + 0.5 * out + 0.25 * np.roll(out, -1))
    out = out + thick
    lay = 0.0042 * np.tanh((a - TAU) / 0.5)
    ring = np.stack([out * ways[:, 0], out * ways[:, 1], z + lay], axis=1)
    s = np.linspace(0, 1, 12)[1:, None]
    tangent = np.array([-np.sin(a[0]), np.cos(a[0]), 0])
    first = ring[0] - 0.085 * s * tangent + s**2 * [0.020, 0, -0.012]
    last = ring[-1] + 0.070 * s * tangent + s**2 * [0.024, 0, 0.016]
    path = np.concatenate([first[::-1], ring, last])
    # Twisted, so that its bark has split along it.
    around = 10
    turn = np.arange(around) * TAU / around
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    lines = 1 + 0.16 * np.cos(2 * turn[None] + run[:, None] / 0.0042)
    thin = np.interp(run, [0, 0.03, run[-1] - 0.03, run[-1]], [0.55, 1, 1, 0.55])
    tone = BARK * np.array([1.15, 1.05, 0.9]) * rng.uniform(0.9, 1.05)
    return tube("Withy", path, thick * thin, around, uneven=lines, tint=tone)


def packed(shells):
    """No more digits than anybody could see."""
    return [hewn.packed(*shell) for shell in shells]


def main():
    trees, dest, table = map(Path, sys.argv[-3:])
    bark, leafy = bush(trees / "hazel.treegen")
    barks, leaves = bark_chart(bark), leaf_chart(leafy)
    rods = [rod(k) for k in range(RODS)]
    stands, bundle = [], []
    for k, at in enumerate(CUTS):
        rng = np.random.default_rng(500 + k)
        lean = [0.42 * at[0] + rng.normal(0, 0.02), -0.075 + 0.30 * at[1] + rng.normal(0, 0.015), 1.0]
        stands.append((turned(lean), at))
        bundle.append(bound(k))
    first, second = ([packed(it[part]) for it in rods] for part in (0, 1))
    objects.write(dest / "hazel-rods.bin",
                  [("bark", None if k else barks, it) for k, it in enumerate(first)]
                  + [("leaves", None if k else leaves, it) for k, it in enumerate(second)])  # fmt: skip
    stubs = [stub(k, it[2], it[3], it[4], *stands[k]) for k, it in enumerate(rods)]
    stubs += [old(k) for k in range(9)]
    objects.write(dest / "hazel-stool.bin", [("bark", barks, packed(stubs))])
    whole = [[placed(shell, *bundle[k]) for k, rod_ in enumerate(rods) for shell in rod_[part]] for part in (0, 1)]
    tied = [bond(z, [(it[0], *bundle[k]) for k, it in enumerate(rods)], 60 + n) for n, z in enumerate(BONDS)]
    objects.write(dest / "faggot.bin", [("bark", barks, packed(whole[0])),
                                        ("bark", None, packed(tied[:1])),
                                        ("bark", None, packed(tied[1:])),
                                        ("leaves", leaves, packed(whole[1]))])  # fmt: skip
    wood = GREEN * sum(objects.volume(*shell) for it in rods for shell in it[0])
    points = np.concatenate([v[:, :3] for v, _ in whole[0]])
    low = points[points[:, 2] < -0.4]
    print(f"The wood weighs {wood:.1f} kg. At the butts it is {2000 * np.hypot(low[:, 0], low[:, 1]).max():.0f} mm "
          f"thick, and it goes from {points[:, 2].min():.2f} to {points[:, 2].max():.2f} m")  # fmt: skip
    place = lambda it: {"turn": [round(float(x), 5) for x in it[0]], "at": [round(float(x), 5) for x in it[1]]}
    lines = [json.dumps({"part": k, "thick": round(2 * float(rods[k][2]), 4), "stands": place(stands[k]),
                         "bound": place(bundle[k])}) for k in TAKEN]  # fmt: skip
    table.write_text("[\n" + ",\n".join(f"  {line}" for line in lines) + "\n]\n", encoding="utf-8", newline="\n")
    print(table, table.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
