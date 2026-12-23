"""The village pillory, for the living village.

    blender.exe tools/blender/pillory.py fixtures/life/pillory.bin

A man stands behind it, on the side of -Y, and leans his head and both hands
through a board. The origin lies on the ground between the posts, +Y is the
way that his face looks and +Z is up. His right hand is at +X.

E: lords of leets had to keep a pillory and a tumbrel (51 Hen. 3, after the
Encyclopaedia Britannica, 9th ed.), and Thomas de Chaworth claimed "a gallows,
tumbrel, and pillory" at Alfreton under Edward III (Andrews, Bygone
Punishments, 1899). No English pillory of the 14th century is known to me.
R: two posts with a board between them that is divided through the holes and
opens on a hinge, after the one of Rye (Andrews, pp. 154 and 155) and that of
Tregynon (Museum Wales). Both are much later. C: all measures, the grooves
that hold the boards, the straps, and the hasp with its staple and pin.

Surfaces of the file: 0 posts and lower plank, 1 fixed iron, 2 upper plank,
3 iron on the upper plank. To open it, turn 2 and 3 about the pin of the
hinge, which runs along Y through HINGE: x = -0.640, z = 1.465. The end at +X
goes up. At 95 degrees the plank leans on the post and stays there. The pin of
the hasp belongs to the staple below it.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
from aperture_craft import noise
from hewn import TAU, across, along, ease, lines, mix
from holding_yard_hewing import marks

# The pose of the man decides these. The rest follows from them.
H = 1.30  # the seam between the planks, through the middle of every hole
NECK = (0.145, 0.185)  # width and height
WRIST, APART = 0.085, 0.46  # across the hole, and from its middle to that of the neck

POST, DEEP, TOP = 0.16, 0.45, H + 0.44
# At least 0.10 m of the planks lies between a hole and the post.
STAND = max(0.70, APART + WRIST / 2 + 0.10 + POST / 2)
HIGH, THICK = 0.21, 0.055  # of one plank
HINGE = (0.06 - STAND, H + 0.165)  # x and z of its pin
CATCH = STAND - 0.136  # x of the hasp
NAILS = tuple(HINGE[0] + d for d in (0.066, 0.150, 0.255, 0.322))  # along the straps

OLIVE = np.array([0.62, 0.74, 0.52])
EARTH = np.array([1.28, 1.05, 0.82])  # dried on the wood
SOIL = np.array([0.66, 0.54, 0.42])  # and damp, next to the ground
STAIN = np.array([0.36, 0.36, 0.42])
GREASE = np.array([0.56, 0.46, 0.36])
LICHEN = np.array([1.36, 1.55, 1.36])
BROWN = np.array([1.14, 0.90, 0.66])  # where rain does not reach, or the grey has gone


def patches(x, y, seed, low, high):
    """Spots with a clear edge."""
    return ease(low, high, noise(x, y, seed) + 0.45 * noise(2.7 * x, 2.7 * y, seed + 1))


def runs(tone, x, z, nails, seed):
    """Oak turns black below iron, where the rain runs down."""
    for k, (at, height, length) in enumerate(nails):
        fall = height - z
        path = at + 0.004 * noise(fall * 30, 0.0 * fall + 0.5, seed + k)
        wide = 0.0065 + 0.004 * ease(0, 0.05, fall)
        dark = np.exp(-(((x - path) / wide) ** 2)) * ease(length, 0.02, fall) * (fall > -0.006)
        halo = np.exp(-((np.hypot(x - at, z - height) / 0.013) ** 2))
        tone = mix(tone, STAIN, np.clip(0.78 * dark + 0.6 * halo, 0, 0.85))
    return tone


def open_check(stock, way, axis, at, depth, wander):
    """A check along the grain, on the line that was laid for it. depth and
    wander are functions of the place along the grain."""
    side, sign = "xyz".index(way[1]), 1 if way[0] == "+" else -1
    face = stock.on(way)
    off = stock.lattice[:, axis] - at
    long = stock.lattice[:, 0 if axis == 2 else 2]
    move = wander(long) * (1 - ease(0.004, 0.018, np.abs(off)))
    stock.points[face, axis] += move[face]
    line = np.abs(off) < 1e-5
    lips = face & ~line & (np.abs(off) < 0.0023)
    # Where it ends, its lips close.
    deep = depth(long)
    open_ = ease(0.0, 0.008, deep)
    stock.points[lips, axis] -= (0.75 * off * (1 - open_) * (deep > 0))[lips]
    stock.points[:, side] -= sign * np.where(face & line, deep, 0)
    return open_ * (face & line) + 0.45 * open_ * lips


def post(side):
    """One post. It goes on below the ground, so that a slope shows no gap."""
    left = side < 0
    x0, seed = STAND * side, 40 if left else 10
    half = POST / 2
    inner, outer = x0 - side * half, x0 + side * half
    wide = 0.0375 if left else 0.030  # half of the groove, with room for the straps
    floor = inner + side * (0.070 if left else 0.045)
    split = x0 + side * (0.012 if left else -0.017)
    deep_split = 0.021 if left else -0.018
    s = 0.0022

    def faces(a, b, crack, more):
        fixed = [a, a + 0.004, a + 0.011, crack - s, crack, crack + s, b - 0.011, b - 0.004, b, *more]
        fixed = np.unique(np.round(fixed, 6))
        return lines(*((p, q, 0.012) for p, q in zip(fixed, fixed[1:])))

    x = faces(min(inner, outer), max(inner, outer), split, [floor])
    y = faces(-half, half, deep_split, [-wide, wide, -0.030, 0.030])
    rest, step = H - HIGH, H + 0.004
    z = lines((-DEEP, -0.05, 0.13), (-0.05, 0, 0.025), (0, rest, 0.013), (rest, step, 0.013),
              (step, TOP - 0.013, 0.013), (TOP - 0.013, TOP - 0.005, 0.008), (TOP - 0.005, TOP, 0.005))  # fmt: skip
    a, b = sorted((inner - side, floor))
    gone = [((a, -0.030, rest), (b, 0.030, 9.0))]
    if left:
        gone.append(((a, -wide, step), (b, wide, 9.0)))
    stock = hewn.Stock(x, y, z, gone)
    p, first = stock.points, stock.lattice
    height = first[:, 2]
    in_groove = (np.abs(first[:, 1]) < wide + 1e-6) & (height > rest - 1e-6)
    in_groove &= side * (first[:, 0] - floor) < 1e-6
    if left:
        # Room for the open plank to lean back.
        back = in_groove & (np.abs(first[:, 0] - floor) < 1e-6)
        p[back, 0] -= 0.026 * ease(H + 0.18, TOP, height[back])
    tone = np.ones((len(p), 3))
    # The iron of the hinge lies on a flat place.
    bed = ease(0.026, 0.048, np.hypot(first[:, 0] - HINGE[0], height - HINGE[1])) if left else 1.0
    # The butt of the tree is at the foot, and no side is quite flat.
    for k, (axis, sign) in enumerate(((1, 1), (1, -1), (0, side), (0, -side))):
        plane = np.abs(first[:, axis] - (x0 if axis == 0 else 0) - sign * half) < 1e-6
        v = first[:, 0] - x0 if axis else first[:, 1]
        cut, shade = marks(v, height + 3.1 * k, seed + 7 * k, False)
        bow = 0.0030 * noise(height * 1.7 + 5 * k, v * 4, seed + k) - 0.0045 * ease(1.1, 0.0, height)
        depth = (0.95 * np.maximum(cut, 0) + bow) * (bed if axis else 1.0) + 0.0015
        p[plane, axis] -= sign * depth[plane]
        tone[plane] *= (1 + 0.40 * shade[plane])[:, None]
    # On one corner the round of the tree is left.
    turn = 1 if left else -1
    wane = 0.030 + 0.022 * noise(height * 2.3, 0.0 * height + 0.3, seed + 5) - 0.018 * ease(0.9, 1.5, height)
    corner = side * (outer - p[:, 0]) + turn * (turn * half - p[:, 1])
    cut = np.where(~in_groove, np.maximum(wane - corner, 0), 0) * (0.5 - 2.0 * np.clip(corner, 0, 0.05))
    p[:, 0] -= side * cut
    p[:, 1] -= turn * cut
    bare = ease(0.0, 0.006, cut)

    def wander(h):
        return 0.005 * np.sin(4.1 * h + seed) + 0.002 * np.sin(13 * h)

    # Heartwood opens when it dries: two checks from the top and one between.
    up = height - TOP
    dark = open_check(stock, "+y", 0, split, lambda h: 0.019 * ease(-1.0, -0.17, h - TOP), wander)
    low = open_check(stock, "-y", 0, split, lambda h: 0.015 * ease(0.35, 0.60, h) * ease(1.15, 0.95, h), wander)
    out = open_check(stock, "+x" if side > 0 else "-x", 1, deep_split,
                     lambda h: 0.016 * ease(-0.60, -0.12, h - TOP), wander)  # fmt: skip
    dark = np.maximum(np.maximum(dark, low), out)
    # The top was cut with a fall for the rain, and the checks run into it.
    fall = 0.0075 + 0.055 * side * (first[:, 0] - x0) + 0.035 * turn * first[:, 1]
    fall += 0.0016 * noise(first[:, 0] * 90, first[:, 1] * 35, seed)
    top = up > -1e-6
    ray = top & (np.abs(first[:, 0] - split) < 1e-5) & (first[:, 1] > 0)
    ray |= top & (np.abs(first[:, 1] - deep_split) < 1e-5) & (side * (first[:, 0] - x0) > 0.01)
    p[:, 2] -= ease(-0.10, 0, up) * np.maximum(fall + 0.009 * ray, 0)
    dark = np.maximum(dark, 0.9 * ray)
    beside = top & (np.minimum(np.abs(first[:, 0] - split), np.abs(first[:, 1] - deep_split)) < 0.0023)
    stock.wear(5, np.where(in_groove, 0.25, 1.0) * (1 - ease(0, 0.4, dark)) * ~beside)

    # Silver above and brown where the rain does not reach.
    u, w = p[:, 0] * 9 + seed, p[:, 1] * 9
    cloud = noise(u + w, height * 5, seed + 3)
    streak = ease(0.0, 1.1, noise(4.5 * u + 3 * w, height * 0.9, seed + 21))
    tone *= ((1.02 + 0.13 * cloud) * (1 - 0.30 * streak))[:, None]
    tone = mix(tone, tone * BROWN, 0.7 * ease(0.2, 1.0, noise(2.2 * u + 2.2 * w, height * 1.8, seed + 31)))
    tone = mix(tone, 0.8 * BROWN, 0.75 * in_groove)
    tone = mix(tone, tone * [0.84, 0.76, 0.66], 0.8 * bare)
    under = ease(rest - 0.16, rest - 0.01, height) * ease(rest + 0.03, rest, height) * (side * (first[:, 0] - x0) < 0)
    tone = mix(tone, tone * [0.80, 0.72, 0.62], 0.6 * under)
    if left:
        tone = runs(tone, p[:, 0], height, [(HINGE[0], HINGE[1] - 0.012, 0.42)], seed)
    # Damp and green at the foot, with earth that the rain has thrown up.
    spots = patches(u * 9 + w * 9, height * 60, seed + 9, 0.05, 0.42)
    above = height + 0.045 * cloud + 0.020 * noise(5 * u + 5 * w, height * 9, seed + 8)
    tone = mix(tone, OLIVE * (0.9 + 0.2 * cloud)[:, None], 0.65 * ease(0.52, 0.12, above))
    dry = np.clip(ease(0.42, 0.08, above) * (0.15 + 0.9 * spots), 0, 0.85)
    tone = mix(tone, EARTH * (0.92 + 0.12 * cloud)[:, None], dry)
    tone = mix(tone, SOIL * (1 + 0.2 * cloud)[:, None], 0.9 * ease(0.15, 0.05, above))
    grey = patches(u * 3.1 + w * 3.1, height * 27, seed + 14, 0.30, 0.50) * ease(-0.34, -0.04, up + 0.08 * cloud)
    tone = mix(tone, LICHEN * (0.95 + 0.15 * cloud)[:, None], 0.65 * grey * ~in_groove)
    tone *= (1 - 0.93 * dark)[:, None]
    turned = -1 if left else 1

    starts = {"+x": 0.31, "-x": 0.94, "+y": 0.05, "-y": 0.62}

    def place(q, way):
        if way[1] == "z":
            return across(0.85 * (q[:, 0] - x0) * side + 0.010, 0.9 * q[:, 1] * turn)
        v = q[:, 1] if way[1] == "x" else q[:, 0] - x0
        return along(turned * q[:, 2], turned * v * (1 if way[0] == "+" else -1), starts[way])

    return hewn.packed(*stock.shell("Post", place, 1.0, np.clip(tone, 0.02, 1.95)))


def bored(p, holes):
    """Bend the square cuts of the lattice into round holes. Gives how far
    from a rim each point lies, as 1 on the rim itself."""
    near = np.full(len(p), 9.0)
    for x, a, b in holes:
        d = np.stack([(p[:, 0] - x) / a, (p[:, 2] - H) / b], axis=1)
        box = np.abs(d).max(axis=1)
        oval = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
        pull = 1 + (box / oval - 1) * (1 - ease(1.0, 1.75, box))
        p[:, 0] = x + (p[:, 0] - x) * pull
        p[:, 2] = H + (p[:, 2] - H) * pull
        near = np.minimum(near, box)
    return near


def rounded(p, holes, skin=0.012):
    """Both edges of every hole are as round as skin has made them."""
    outside = THICK / 2 - np.abs(p[:, 1])
    for x, a, b in holes:
        d = np.stack([p[:, 0] - x, p[:, 2] - H], axis=1)
        far = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
        oval = np.maximum(np.hypot(d[:, 0] / a, d[:, 1] / b), 1e-9)
        out = far * (1 - 1 / oval)  # from the rim into the wood
        way = d / far[:, None]
        face = (outside < 1e-6) & (out > -1e-6) & (out < skin)
        wall = (out < 1e-6) & (out > -1e-6) & (outside < skin)
        turn = TAU / 8 * (1 - np.where(face, out, outside) / skin)
        both = face & wall
        slide, sink = skin * (1 - np.sin(turn)), skin * (1 - np.cos(turn))
        move = np.where(both, sink, np.where(face, slide - out, np.where(wall, sink, 0)))
        deep = np.where(both, sink, np.where(face, sink, np.where(wall, slide - outside, 0)))
        p[:, [0, 2]] += move[:, None] * way
        p[:, 1] -= np.sign(p[:, 1]) * deep


def plank(upper):
    """One of the two planks. Each has half of every hole."""
    sign, seed = (1, 70) if upper else (-1, 90)
    x0, x1 = (0.035 - STAND, STAND - 0.055) if upper else (0.041 - STAND, STAND - 0.041)
    holes = [(at, 0.5 * WRIST, 0.5 * WRIST) for at in (-APART, APART)] + [(0.0, 0.5 * NECK[0], 0.5 * NECK[1])]
    spans, at = [(x0, x0 + 0.004, 0.004), (x1 - 0.004, x1, 0.004)], x0 + 0.004
    for x, a, _ in sorted(holes):
        spans += [(at, x - a - 0.045, 0.0125), (x - a - 0.045, x - a - 0.013, 0.009),
                  (x - a - 0.013, x - a - 0.005, 0.008), (x - a - 0.005, x - a, 0.005),
                  (x - a, x + a, 0.0055), (x + a, x + a + 0.005, 0.005),
                  (x + a + 0.005, x + a + 0.013, 0.008), (x + a + 0.013, x + a + 0.045, 0.009)]  # fmt: skip
        at = x + a + 0.045
    x = lines(*spans, (at, x1 - 0.004, 0.0125))
    d = THICK / 2
    y = lines((-d, 0.004 - d, 0.004), (0.004 - d, 0.011 - d, 0.007), (0.011 - d, d - 0.011, 0.011),
              (d - 0.011, d - 0.004, 0.007), (d - 0.004, d, 0.004))  # fmt: skip
    r, n = 0.5 * WRIST, 0.5 * NECK[1]
    check = n + 0.0245 if upper else 0.150
    fixed = sorted([0, 0.003, check - 0.002, check, check + 0.002, r, r + 0.005, r + 0.013, n, n + 0.005, n + 0.013,
                    HIGH - 0.011, HIGH - 0.004, HIGH])  # fmt: skip
    t = lines(*((p, q, 0.0090) for p, q in zip(fixed, fixed[1:])))
    gone = [((c - a, -1, H - b), (c + a, 1, H + b)) for c, a, b in holes]
    stock = hewn.Stock(x, y, np.unique(np.round(H + sign * t, 6)), gone)
    p, first = stock.points, stock.lattice
    near = bored(p, holes)
    stock.grown = p.copy()
    far = sign * (first[:, 2] - H)  # from the seam
    tone = np.ones((len(p), 3))
    for k, face_sign in enumerate((1, -1)):
        face = np.abs(first[:, 1] - face_sign * d) < 1e-6
        cut, shade = marks(first[:, 2] - H, first[:, 0] + 2.3 * k, seed + 5 * k, False)
        clear = ease(1.0, 1.5, near) * ease(STAND - 0.10, STAND - 0.15, np.abs(first[:, 0]))
        p[face, 1] -= face_sign * (0.55 * np.maximum(cut, 0) * clear)[face]
        tone[face] *= (1 + 0.32 * (shade * clear)[face])[:, None]
    # The outer edge is as the tree gave it, and the seam has a small gap.
    p[:, 2] -= sign * ease(0.13, HIGH, far) * (0.002 + 0.0022 * noise(first[:, 0] * 7, 0.0 * far + 0.4, seed))
    seam = far < 1e-6
    p[seam, 2] += sign * (0.0007 + 0.0005 * noise(first[seam, 0] * 11, 0.0 * far[seam], seed + 2))
    if upper:
        # These corners would touch the lower plank and the bottom of the
        # groove when the board opens.
        end = first[:, 0] - HINGE[0]
        p[:, 2] += 0.005 * ease(0.015, -0.015, end) * ease(0.02, 0.0, far)
        p[:, 2] -= 0.012 * ease(0.0, -0.025, end) * ease(HIGH - 0.05, HIGH, far)
        start, stop = -NECK[0], -APART - 0.05
    else:
        start, stop = NECK[0], APART + 0.10

    def long(x):
        t = (x - start) / (stop - start)
        return 0.012 * ease(0, 0.30, t) * ease(1.0, 0.45, t)

    def wander(x):
        return 0.004 * np.sin(17 * x + seed)

    dark = np.maximum(open_check(stock, "+y", 2, np.round(H + sign * check, 6), long, wander),
                      open_check(stock, "-y", 2, np.round(H + sign * check, 6), long, wander))  # fmt: skip
    stock.wear(4, np.where(near < 1.6, 0.25, 0.7) * (1 - ease(0, 0.4, dark)))
    rounded(p, holes)

    q = first[:, 0] * 8
    cloud = noise(q + seed, first[:, 2] * 22, seed + 3)
    streak = ease(0.0, 1.1, noise(first[:, 0] * 1.2, first[:, 2] * 52, seed + 21))
    tone *= ((1.00 + 0.14 * cloud) * (1 - 0.28 * streak))[:, None]
    tone = mix(tone, tone * BROWN, 0.7 * ease(0.2, 1.0, noise(q * 0.55, first[:, 2] * 30, seed + 31)))
    housed = ease(STAND - 0.088, STAND - 0.076, np.abs(first[:, 0]))
    tone = mix(tone, 0.8 * BROWN, 0.7 * housed)
    if upper:
        spots = patches(q * 3.4, first[:, 2] * 27 + first[:, 1] * 30, seed + 14, 0.36, 0.52) * ease(0.10, HIGH, far)
        tone = mix(tone, LICHEN * (0.93 + 0.15 * cloud)[:, None], 0.5 * spots * (1 - housed))
        nails = [(x, HINGE[1] - 0.010, 0.10 + 0.05 * (k % 2)) for k, x in enumerate(NAILS)]
        tone = runs(tone, p[:, 0], p[:, 2], nails, seed)
        tone = runs(tone, p[:, 0], p[:, 2], [(CATCH, H + 0.080, 0.08)], seed + 9)
    else:
        tone = runs(tone, p[:, 0], p[:, 2], [(CATCH, H - 0.052, 0.15)], seed + 9)
        # Water stands on the seam and runs out of it.
        wet = ease(0.05, 0.0, far + 0.02 * noise(q * 6, 0 * q, seed + 7)) * (1 - housed)
        tone = mix(tone, tone * [0.72, 0.70, 0.66], 0.5 * wet)
    # Hands and necks have made the holes dark and smooth.
    worn = 1 - ease(1.10, 1.70, near + 0.12 * cloud)
    tone = mix(tone, GREASE * (1 + 0.10 * cloud)[:, None], 0.90 * worn)
    tone *= (1 - 0.92 * dark)[:, None]
    middle = H + sign * HIGH / 2
    starts = {"+y": 0.20, "-y": 0.95, "+z": 0.55, "-z": 1.25}

    def place(q, way):
        if way[1] == "x":
            at = across(q[:, 1] + 0.02, 0.7 * (q[:, 2] - middle))
        else:
            v = q[:, 1] if way[1] == "z" else 0.86 * (q[:, 2] - middle)
            at = along(-sign * q[:, 0], -sign * v * (1 if way[0] == "+" else -1), starts[way])
        for k, (x, a, b) in enumerate(holes):
            u, w = (q[:, 0] - x) / a, np.abs(q[:, 2] - H) / b
            rim = (way[1] != "y") & (np.abs(np.hypot(u, w) - 1) < 1e-3) & ((way[1] == "x") | (w > 1e-6))
            inside = hewn.rubbed(0.01 + 0.15 * k + 0.5 * (a + b) * np.arctan2(w, u), q[:, 1])
            at = np.where(rim[:, None], inside, at)
        return at

    wall = np.abs(first[:, 1]) < d - 1e-6
    tone = np.where((wall & (near < 1 + 1e-6) & (far > 1e-6))[:, None], [0.86, 0.77, 0.66], tone)
    rough = np.clip(1 - 0.42 * worn, 0, 1)
    return hewn.packed(*stock.shell("Plank", place, rough, np.clip(tone, 0.02, 1.95)))


def pegs():
    """Oak pegs hold the lower plank in the posts. They stand out a little."""
    for k, (side, z) in enumerate((s, h) for s in (-1, 1) for h in (H - 0.165, H - 0.060)):
        for way in (1, -1):
            place = np.array([side * (STAND - 0.0575), way * 0.0745, z + 0.004 * (k % 2)])
            high = 0.0080 + 0.0015 * ((k + way) % 3)
            profile = [(-0.02, 0.0112), (0.0, 0.0112), (high - 0.002, 0.0108), (high, 0.0092), (high + 0.0003, 0.004)]
            shade = np.array([0.95, 0.88, 0.80]) * (1 - 0.1 * (k % 2))
            yield hewn.packed(*hewn.turned("Peg", place, [0.02 * side, way, 0.0], profile, 12, 0.035, k + way,
                                           (0.01 * k - 0.03, -0.03), shade, across))  # fmt: skip


def nail(place, out, seed, size=0.0085):
    """The head of a nail from the smith, with four or five blows on it."""
    high = 0.6 * size
    profile = [(-0.002, 0.7 * size), (0.0002, 0.93 * size), (0.18 * high, size), (0.55 * high, 0.72 * size),
               (0.86 * high, 0.36 * size), (high, 0.10 * size)]  # fmt: skip
    return hewn.turned("Nail", place, out, profile, 14, 0.07, 1.7 * seed, (0.02 * (seed % 15), 0.02 * (seed % 3)),
                       np.array([1.05, 0.96, 0.88]))  # fmt: skip


def clenched(place, out, way, seed):
    """Its point, bent over behind the board and driven back into it."""
    out, way = np.asarray(out, float), np.asarray(way, float)
    t = np.array([-0.006, -0.001, 0.0022, 0.0034, 0.0030, 0.0022, 0.0004, -0.003])
    s = np.array([0.0, 0.0, 0.001, 0.005, 0.012, 0.018, 0.023, 0.025])
    path = np.asarray(place) + t[:, None] * out + s[:, None] * way
    wide = np.array([5.0, 5.0, 5.2, 5.4, 5.0, 4.2, 3.0, 1.8]) / 1000
    return hewn.rod("Clench", path, np.cross(way, out), wide, 0.8 * wide, (0.3, 0.03 * (seed % 2)), 8, 0.6)


def staple(x, low, high, stand, thick, at):
    """A bow of iron with both legs in the wood, on the back of the board. It
    stands out so far."""
    r, foot = 0.5 * (high - low), -THICK / 2
    turn = np.linspace(0, np.pi, 13)
    straight = np.array([foot + 0.025, foot + 0.006, foot - 0.002])
    bend = foot - (stand - r) - r * np.sin(turn)
    y = np.concatenate([straight, [0.5 * (foot + bend[0])], bend, [0.5 * (foot + bend[0])], straight[::-1]])
    z = np.concatenate([np.full(4, low), 0.5 * (low + high) - r * np.cos(turn), np.full(4, high)])
    path = np.column_stack([np.full(len(y), x), y, z])
    return hewn.rod("Staple", path, [1.0, 0.0, 0.0], thick, thick, at, 12, 0.85)


def fixed_iron():
    """The pin of the hinge, the staple for the hasp and the pin through it."""
    x, z = HINGE
    y = np.linspace(-0.078, 0.078, 9)
    path = np.column_stack([np.full(9, x), y, np.full(9, z)])
    yield hewn.rod("Hinge pin", path, [1.0, 0.0, 0.0], 0.0158, 0.0158, (0.0, 0.0), 20)
    head = [(-0.004, 0.012), (0.0004, 0.0150), (0.002, 0.0163), (0.0050, 0.0156), (0.0078, 0.0118), (0.0092, 0.0050),
            (0.0094, 0.001)]  # fmt: skip
    plate = [(-0.004, 0.018), (0.0, 0.0205), (0.0008, 0.0212), (0.0026, 0.0209), (0.0032, 0.0198), (0.0033, 0.006)]
    rivet = [(0.0, 0.0085), (0.0035, 0.0098), (0.0052, 0.0092), (0.0068, 0.0062), (0.0073, 0.0015)]
    for way in (1, -1):
        place = np.array([x, way * 0.0783, z])
        yield hewn.turned("Rove", place, [0, way, 0], plate, 24, 0.018, 1.3 * way, (0.20, 0.02))
        yield hewn.turned("Head", place + [0, way * 0.003, 0], [0, way, 0], head if way > 0 else rivet, 20, 0.03, way,
                          (0.26, 0.03))  # fmt: skip
    yield staple(CATCH, H - 0.060, H - 0.030, 0.0245, 0.0072, (0.2, 0.0))
    # The pin of the hasp lies in the staple, with its bent end down.
    s = np.linspace(0, 1, 16)
    path = np.array([CATCH + 0.040, -0.0425, H - 0.041]) + np.column_stack([-0.078 * s, -0.001 + 0.002 * s, -0.004 * s])
    turn = np.linspace(TAU / 4, 0, 7)[:-1]
    hook = path[0] + np.column_stack([0.008 * np.cos(turn), 0 * turn, 0.008 * (np.sin(turn) - 1)])
    end = hook[-1] + np.linspace(1, 0, 4)[:-1, None] * [0, 0, -0.020]
    path = np.vstack([end, hook[::-1][:-1], path])
    thick = np.concatenate([[7.0, 8.5, 8.8], np.full(5, 9.0), np.interp(s, [0, 0.5, 0.95, 1], [9, 8.6, 5.6, 4])]) / 1000
    rub = np.array([1.25, 1.2, 1.15])
    yield hewn.rod("Pin", path, [0.0, 1.0, 0.0], thick, thick, (0.25, 0.05), 14, 0.9, rub, 0.03, 4)


def smooth_loop(points, rounds=3):
    """Cut the corners of a closed line until it is round."""
    p = np.asarray(points, dtype=float)
    for _ in range(rounds):
        after = np.roll(p, -1, axis=0)
        p = np.stack([0.75 * p + 0.25 * after, 0.25 * p + 0.75 * after], axis=1).reshape(-1, p.shape[1])
    return p


def moving_iron():
    """Straps with their nails on both sides, and the hasp on its staple."""
    turn = np.linspace(0.12, TAU / 4, 8)
    run = np.linspace(0.008, 0.330, 42)
    x = HINGE[0] + np.concatenate([-0.019 * np.cos(turn), run, [0.336, 0.341, 0.345, 0.3475]])
    wide = np.interp(run, [0, 0.04, 0.17, 0.29, 0.306, 0.322, 0.330], [19, 19.2, 16, 11.8, 11.2, 15, 13.8]) / 1000
    wide = np.concatenate([0.019 * np.sin(turn), wide, [0.0118, 0.0088, 0.0050, 0.0012]])
    for way, seed in ((1, 5), (-1, 8)):
        back = THICK / 2 + 0.0022 - 0.0009 * ease(0.04, 0.33, x - HINGE[0])
        path = np.column_stack([x, way * back, HINGE[1] + 0.0008 * np.sin(31 * x)])
        rub = 1 + 0.25 * ease(0.04, 0.02, x - HINGE[0])[:, None, None]
        yield hewn.rod("Strap", path, [0.0, 0.0, 1.0], 2 * wide, 0.0058, (0.004, 0.004), 24, 0.42, rub, 0.022, seed)
    for k, x in enumerate(NAILS):
        z = HINGE[1] + 0.003 * (-1) ** k
        yield nail(np.array([x, THICK / 2 + 0.005, z]), [0, 1, 0], k, 0.0085 + 0.0006 * (k % 2))
        yield clenched(np.array([x, -THICK / 2 - 0.005, z]), [0, -1, 0], [1 - 2 * (k % 2), 0, 0.2], k)
    # A rod that is bent into a long loop and an eye, and welded at its neck.
    side = np.array([[0.0125, -0.0860], [0.0145, -0.0700], [0.0145, 0.0000], [0.0046, 0.0190], [0.0042, 0.0330],
                     [0.0125, 0.0410], [0.0140, 0.0580], [0.0070, 0.0710]])  # fmt: skip
    outline = smooth_loop(np.vstack([side, side[::-1] * [-1, 1]]))
    neck = np.argmin(np.where(outline[:, 0] > 0, np.abs(outline[:, 1] - 0.026), 9))
    outline = np.roll(outline, -neck, axis=0)
    outline = np.vstack([outline, outline[:2]])
    path = np.column_stack([CATCH + outline[:, 0], np.full(len(outline), -THICK / 2 - 0.0046), H + outline[:, 1]])
    yield hewn.rod("Hasp", path, [0.0, 1.0, 0.0], 0.0080, 0.0080, (0.0, 0.05), 12, 0.8, 1.05, 0.03, 12)
    yield staple(CATCH, H + 0.054, H + 0.080, 0.0185, 0.0066, (0.25, 0.06))


def main():
    wood = [post(-1), post(1), plank(False), *pegs()]
    fixed = [hewn.packed(*it) for it in fixed_iron()]
    upper = [plank(True)]
    moving = [hewn.packed(*it) for it in moving_iron()]
    objects.write(Path(sys.argv[-1]), [("wood", hewn.atlas(948), wood), ("metal", None, fixed), ("wood", None, upper),
                                       ("metal", None, moving)])  # fmt: skip
    oak = 650 * objects.volume(*upper[0])
    iron = 7800 * sum(objects.volume(*it) for it in moving)
    print(f"Posts at x = {STAND:.3f}, tops at z = {TOP:.3f}, seam at z = {H:.3f}")
    print(f"The pin of the hinge runs along Y through x = {HINGE[0]:.3f}, z = {HINGE[1]:.3f}")
    print(f"The upper plank weighs {oak:.1f} kg and its iron {iron:.2f} kg")


if __name__ == "__main__":
    main()
