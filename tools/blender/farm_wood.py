"""Ash, hazel, birch, horn, leather and iron for the tools of a farm, on one
chart.

farm_tools.py, stable_tools.py and pail.py use it. One object is cheapest with one
chart, and the game keeps a chart that several files share only once. The ash
is that of the village's own rails, from holding_wood.py. Hands and dirt are
put on the shapes themselves, so that every tool is worn in its own places.
All lengths are in metres.
"""
import numpy as np

import hewn
import objects
from hewn import ease, mix
from holding_build_maps import Field
from holding_wood import hardwood

TAU = 2 * np.pi
WIDE, HIGH = 512, 1024  # texels of the chart
#: Ash fills the left half from top to bottom and repeats along the grain.
#: Its first and last columns are given twice, for the seam of a round stick.
ASH, EDGE = 256, 4
GRAIN, ROUND = 0.92, 0.106
#: The other fields: first column and row, size, and metres of one texel.
TWIGS = (264, 0, 120, 512, 0.0009, 0.0011)  # ten birch twigs side by side
HAZEL = (392, 0, 56, 512, 0.0006, 0.0015)
SPLIT = (456, 0, 56, 512, 0.0006, 0.0015)
LEATHER = (264, 520, 120, 248, 0.0006, 0.0011)
HORN = (392, 520, 56, 248, 0.0015, 0.0012)
IRON = (264, 776, 248, 184, 0.0005, 0.0005)
END = (456, 520, 56, 56, 0.0009, 0.0009)
CORD = (456, 584, 56, 184, 0.0004, 0.0004)
GRIME = (264, 968, 248, 56, 0.001, 0.001)


def ash(w, h):
    """A pole that was split from the stem and shaved round."""
    f = Field("carved", {"carved": (928, h, 0.380, GRAIN, 2731, 1)})
    height, tint, hue, _ = (field[:, 250 : 250 + w].astype(float) for field in hardwood(f, carved=True))
    # The two edges of the cut grow together where they meet round the stick.
    t = ease(0, 28, np.arange(w))
    across = [np.roll(field, 1, axis=1)[:, ::-1] for field in (height, tint, hue)]
    s = np.minimum(t, t[::-1])
    height, tint, hue = (0.5 * (a + b) * (1 - s) + a * s for a, b in zip((height, tint, hue), across, strict=True))
    fibre = objects.noise(162, h, w, (0.7, 9))
    pore = np.clip(objects.noise(163, h, w, (0.7, 4)) - 1.3, 0, 1)
    cloud = objects.noise(164, h, w, (40, 60))
    tint = tint + 0.12 * fibre - 0.40 * pore + 0.04 * cloud
    colour = np.array([171, 142, 104]) * np.clip(0.45 + 0.55 * tint, 0.3, 1.4)[..., None]
    colour *= 1 + hue[..., None] * np.array([0.10, 0.0, -0.16])
    height = 0.55 * height + 0.00002 * fibre - 0.00006 * pore
    return colour, 0.74 + 0.05 * pore, height, 0.0


def twigs(w, h):
    """Birch twigs, red brown with pale specks. Each has twelve columns."""
    tone = np.array(
        [
            (94, 70, 56), (108, 80, 62), (82, 64, 54), (100, 76, 62), (90, 66, 50), (120, 92, 70), (96, 74, 58),
            (78, 58, 47), (108, 84, 68), (88, 68, 58)
        ], dtype=float
    )
    long = objects.noise(501, h, w, (0.9, 26))
    cloud = objects.noise(502, h, w, (6, 50))
    speck = np.clip(objects.noise(503, h, w, (1.1, 0.8)) - 1.8, 0, 1)
    colour = tone[np.arange(w) // 12] * (1 + 0.09 * long + 0.10 * cloud)[..., None]
    colour = mix(colour, [168, 142, 116], 0.75 * speck)
    return colour, 0.60 + 0.05 * long, 0.00004 * long + 0.00010 * speck, 0.0


def bark(w, h):
    """Hazel with its bark on: brown and shining, with pale specks."""
    long = objects.noise(511, h, w, (1.6, 30))
    cloud = objects.noise(512, h, w, (14, 40))
    speck = np.clip(objects.noise(513, h, w, (2.2, 1.1)) - 1.7, 0, 1)
    fine = objects.noise(514, h, w, (0.7, 1.5))
    peel = ease(1.0, 1.6, objects.noise(515, h, w, (3, 16)))
    colour = np.array([92, 73, 53]) * (1 + 0.10 * long + 0.14 * cloud + 0.05 * fine)[..., None]
    colour = mix(colour, [150, 124, 92], 0.7 * speck)
    colour = mix(colour, np.array([158, 126, 86]) * (1 + 0.06 * long)[..., None], 0.7 * peel)
    return colour, 0.56 + 0.12 * peel + 0.05 * fine, 0.00006 * long + 0.00010 * speck - 0.00010 * peel, 0.0


def cleft(w, h):
    """The inner side of a split rod."""
    fibre = objects.noise(521, h, w, (0.9, 40))
    cloud = objects.noise(522, h, w, (12, 50))
    pore = np.clip(objects.noise(523, h, w, (0.7, 5)) - 1.4, 0, 1)
    colour = np.array([176, 143, 99]) * (1 + 0.09 * fibre + 0.08 * cloud - 0.25 * pore)[..., None]
    return colour, 0.74 + 0.03 * fibre, 0.00007 * fibre, 0.0


def leather(w, h):
    """Whitleather that has been greased and bent for years."""
    cloud = objects.noise(531, h, w, (16, 14))
    crease = np.abs(objects.noise(532, h, w, (5, 1.4)))
    fine = objects.noise(533, h, w, (0.8, 0.8))
    line = np.exp(-((crease / 0.16) ** 2))
    colour = np.array([116, 82, 53]) * (1 + 0.13 * cloud + 0.06 * fine - 0.26 * line)[..., None]
    return colour, 0.60 + 0.05 * fine + 0.08 * line, -0.00012 * line + 0.00002 * fine, 0.0


def horn(w, h):
    """Cow horn, streaked from honey to nearly black and worn smooth."""
    streak = objects.noise(541, h, w, (2.5, 45))
    fine = objects.noise(542, h, w, (0.7, 16))
    cloud = objects.noise(543, h, w, (12, 40))
    dark = ease(-0.9, 1.1, 0.7 * streak + 0.6 * cloud)
    colour = mix(
        np.array([138, 106, 66]) * (1 + 0.05 * fine)[..., None], np.array([48, 38, 30]) * (1 + 0.06 * fine)[..., None],
        dark
    )
    return colour, 0.36 + 0.05 * fine + 0.05 * dark, 0.00003 * fine, 0.0


def end(w, h):
    """A pole cut across."""
    y, x = (np.mgrid[0:h, 0:w] + 0.5) - 0.5 * w
    far, fine = np.hypot(x, 1.05 * y), objects.noise(551, h, w, (0.8, 0.8))
    ring = 0.5 + 0.5 * np.cos(TAU * (far / 4.2 + 0.12 * objects.noise(552, h, w, (9, 9))))
    colour = np.array([146, 118, 82]) * (0.80 + 0.22 * ring + 0.06 * fine)[..., None]
    return colour, 0.84 + 0.03 * fine, 0.00006 * ring, 0.0


def cord(w, h):
    """Hemp in two strands. It repeats across."""
    y, x = (np.mgrid[0:h, 0:w] + 0.5) / [[[h]], [[w]]]
    lay = (3 * x + 8 * y) % 1
    body = np.sqrt(np.clip(1 - (2 * lay - 1) ** 2, 0, 1))
    fine = objects.noise(561, h, w, (0.8, 2.0))
    colour = np.array([150, 126, 90]) * ((0.55 + 0.45 * body) * (1 + 0.09 * fine))[..., None]
    return colour, 0.86 + 0.02 * fine, 0.0006 * body, 0.0


def grime(w, h):
    """Dung and wet earth that has dried on a tool."""
    lump = objects.noise(571, h, w, (4, 4))
    fine = objects.noise(572, h, w, (0.9, 0.9))
    stalk = np.clip(objects.noise(573, h, w, (9, 0.8)) - 1.2, 0, 1)
    colour = np.array([82, 63, 41]) * (1 + 0.14 * lump + 0.10 * fine)[..., None]
    colour = mix(colour, [150, 122, 74], 0.6 * stalk)
    return colour, 0.88 + 0.04 * fine, 0.0004 * lump + 0.0001 * fine, 0.0


def atlas():
    planes = [np.full((HIGH, WIDE, 4), 255, dtype=np.uint8) for _ in range(3)]
    colour, rough, height, metal = ash(ASH - 2 * EDGE, HIGH)
    wood = objects.chart(colour, rough, height, (ROUND / (ASH - 2 * EDGE), GRAIN / HIGH), metal)
    for plane, part in zip(planes, wood, strict=True):
        plane[:, :ASH] = np.concatenate([part[:, -EDGE:], part, part[:, :EDGE]], axis=1)
    fields = [
        (TWIGS, twigs), (HAZEL, bark), (SPLIT, cleft), (LEATHER, leather), (HORN, horn), (IRON, hewn_iron), (END, end),
        (CORD, cord), (GRIME, grime)
    ]
    for (x, y, w, h, a, b), draw in fields:
        # Four texels more on every side, because the small pictures of a
        # chart mix what lies side by side.
        colour, rough, height, metal = draw(w, h)
        part = objects.chart(colour, rough, height, (a, b), metal)
        low, left = min(4, y), min(4, x)
        high, right = min(4, HIGH - y - h), min(4, WIDE - x - w)
        for plane, small in zip(planes, part, strict=True):
            plane[y - low : y + h + high, x - left : x + w + right] = np.pad(
                small, ((low, high), (left, right), (0, 0)), mode="edge"
            )
    return hewn.coarse(planes)


def hewn_iron(w, h):
    return hewn.forged(h, w)


def on(field, u, v):
    """The chart for metres inside one of the fields, from its middle."""
    x, y, w, h, a, b = field
    u, v = np.broadcast_arrays(np.asarray(u, dtype=float) / a, np.asarray(v, dtype=float) / b)
    if np.abs(u).max() > 0.5 * w - 0.5 or np.abs(v).max() > 0.5 * h - 0.5:
        raise ValueError(
            f"{np.abs(u).max():.0f} by {np.abs(v).max():.0f} texels from the middle do not fit in {w} by {h}"
        )
    return np.stack([(x + 0.5 * w + u) / WIDE, (y + 0.5 * h + v) / HIGH], axis=-1)


def along(field, run, at=0.0):
    """Metres along something that lies on the chart from top to bottom. If it
    is longer than the field, the chart goes there and back."""
    size = (field[3] - 2) * field[5]
    if run[-1] + 2 * abs(at) <= size:
        return at + run - 0.5 * run[-1]
    return np.abs(((run + at) / size) % 2 - 1) * size - 0.5 * size


def on_ash(turn, along):
    """The chart for a round stick: turn from 0 to 1 about it, and metres."""
    return np.stack(
        np.broadcast_arrays((EDGE + np.asarray(turn) * (ASH - 2 * EDGE)) / WIDE, np.asarray(along) / GRAIN), axis=-1
    )


def on_bark(turn, run):
    """The same for a hazel rod with its bark, which goes half way round and
    back, and from one end of its field to the other and back."""
    half = 0.5 * (HAZEL[2] - 2) * HAZEL[4]
    return on(HAZEL, half * (1 - 2 * np.abs(2 * np.asarray(turn) - 1)), back(run, 0.5 * (HAZEL[3] - 2) * HAZEL[5]))


def back(x, half):
    """Goes from -half to half and back again, for a field that is too short."""
    t = np.asarray(x, dtype=float) / (2 * half) % 2
    return (2 * np.minimum(t, 2 - t) - 1) * half


# Shapes


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def skin(rings, uv, rough=1.0, tint=1.0, ends=(True, True), closed=True, end_uv=None):
    """Skin over rings of points (rows, around, 3), seen from where the points
    run round to the right of the way on. uv has one more column if it is
    closed. Rows that lie on each other make an edge sharp. rough and tint are
    one number or a value at each point of uv."""
    rings, uv = np.asarray(rings, dtype=float), np.asarray(uv, dtype=float)
    rows, around, _ = rings.shape
    columns = around + 1 if closed else around
    p = np.concatenate([rings, rings[:, :1]], axis=1) if closed else rings
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(columns - 1), indexing="ij")
    a, b, c, d = i * columns + j, i * columns + j + 1, (i + 1) * columns + j + 1, (i + 1) * columns + j
    faces = np.stack([a, c, b, a, d, c], axis=-1).reshape(-1, 3)
    flat = p.reshape(-1, 3)
    face = np.cross(flat[faces[:, 1]] - flat[faces[:, 0]], flat[faces[:, 2]] - flat[faces[:, 0]])
    keep = np.linalg.norm(face, axis=1) > 1e-12
    faces, face = faces[keep], face[keep]
    n = np.zeros_like(flat)
    for corner in range(3):
        np.add.at(n, faces[:, corner], face)
    n = n.reshape(p.shape)
    if closed:
        n[:, 0] += n[:, -1]
        n[:, -1] = n[:, 0]
    v = np.zeros((rows, columns, 16))
    v[..., :3], v[..., 4:7], v[..., 12:14] = p, unit(n), uv
    v[..., 3], v[..., 7], v[..., 14] = np.minimum(rough, 1), 0.04, -1
    v[..., 8:11] = np.asarray(tint)[..., None] if np.ndim(tint) == 2 else tint
    shells = [(v.reshape(-1, 16), faces.astype("<u4"))]
    for which, wanted in zip((0, -1), ends, strict=True):
        if not wanted:
            continue
        # A lid of its own, so that the rim stays an edge.
        ring = rings[which]
        middle = ring.mean(axis=0)
        out = unit(np.cross(ring[around // 3] - ring[0], ring[2 * around // 3] - ring[0])) * (-1 if which else 1)
        lid = np.zeros((around + 1, 16))
        lid[:around, :3], lid[around, :3] = ring, middle
        lid[:, 4:7], lid[:, 7], lid[:, 14] = out, 0.04, -1
        side = unit(ring[0] - middle)
        flat = np.stack([(ring - middle) @ side, (ring - middle) @ np.cross(out, side)], axis=1)
        lid[:around, 12:14] = on(END, *(flat.T * min(1, 0.024 / np.abs(flat).max())))
        lid[around, 12:14] = on(END, 0, 0)
        if end_uv is not None:
            lid[:, 12:14] = end_uv
        lid[:, 3] = 1.0
        shade = np.asarray(v[which, :, 8:11]).mean(axis=0)
        lid[:, 8:11] = shade
        k = np.arange(around)
        turn = np.stack([k, (k + 1) % around, np.full(around, around)], axis=1)
        shells.append((lid, (turn[:, ::-1] if which else turn).astype("<u4")))
    return shells


def frame(path, up):
    """The way on, the side and the way up along a path."""
    path = np.asarray(path, dtype=float)
    ahead = unit(np.gradient(path, axis=0))
    up = np.broadcast_to(np.asarray(up, dtype=float), path.shape)
    side = unit(np.cross(ahead, up))
    return ahead, side, np.cross(side, ahead)


def pole(
    path, radius, around=20, up=(0, 1, 0), seed=1, flats=0.012, lumps=(), start=0.0, squash=1.0, rough=1.0, tint=1.0,
    ends=(True, True), edge=0.003, flat=None, skin_of=on_ash
):
    """A stick of ash. radius holds a number for every point of the path, and
    squash the share of it that the stick has along its way up. It is shaved
    with a knife, so it is never quite round. lumps are knots, as (metres along
    it, turn, how far it stands out). flat is a side that is worn away: its turn
    and at which share of the radius it lies. rough and tint are functions of
    metres along the stick and the angle round it, or numbers. Without another
    way up the angle begins at -X and goes on to +Y. skin_of is on_ash or
    on_bark."""
    path = np.asarray(path, dtype=float)
    ahead, side, up = frame(path, up)
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    radius = np.array(np.broadcast_to(radius, len(path)), dtype=float)
    squash = np.broadcast_to(squash, len(path))
    # The rim of each end is broken.
    if edge:
        near = np.minimum(1, np.minimum(run, run[-1] - run) / edge)
        round_ = np.sqrt(np.clip(1 - (1 - near) ** 2, 0, 1))
        radius = radius - edge * 0.8 * (1 - round_)
    angle = np.arange(around) * TAU / around
    cut = 1 + flats * objects.noise(seed, max(len(path), 8), around, (max(1.0, around / 14), 6))[: len(path)]
    for place, turn, high in lumps:
        off = (angle - turn + np.pi) % TAU - np.pi
        cut = cut + high * np.exp(-(((run[:, None] - place) / 0.011) ** 2) - (off / 0.42) ** 2)
    if flat:
        far = np.cos(angle - flat[0]) * cut
        cut = np.where(far > flat[1], cut * (flat[1] + 0.12 * (far - flat[1])) / np.maximum(far, 0.01), cut)
    a, b = np.cos(angle), np.sin(angle)
    rings = (
        path[:, None] + (radius[:, None] * cut * a)[..., None] * side[:, None]
        + ((squash * radius)[:, None] * cut * b)[..., None] * up[:, None]
    )
    turn = np.arange(around + 1) / around
    uv = skin_of(turn, (start + run)[:, None])
    at, wide = np.meshgrid(run, turn * TAU, indexing="ij")
    rough = rough(at, wide) if callable(rough) else rough
    tint = tint(at, wide) if callable(tint) else tint
    if np.ndim(tint) == 3:
        shells = skin(rings, uv, rough, 1.0, ends)
        v = shells[0][0]
        v[:, 8:11] = tint.reshape(-1, 3)
        for lid, _ in shells[1:]:
            lid[:, 8:11] = tint[0 if lid[0, 2] < path[:, 2].mean() else -1].mean(axis=0) * 0.92
        return shells
    return skin(rings, uv, rough, tint, ends)


def strip(
    path, out, wide, thick, field, at=(0.0, 0.0), tint=1.0, rough=1.0, corner=0.35, ends=(True, True), around=12,
    curl=0.0
):
    """A strap, a hoop or a flat iron along a path. out is the way that its
    broad face looks to, wide goes across and thick along out. curl bends its
    edges back round what it lies on, in metres at the edge."""
    path = np.asarray(path, dtype=float)
    ahead, side, out = frame(path, out)
    wide, thick = (0.5 * np.broadcast_to(v, len(path))[:, None] for v in (wide, thick))
    q = (np.arange(around) + 0.5) * TAU / around
    a, b = (np.sign(v) * np.abs(v) ** corner for v in (np.cos(q), np.sin(q)))
    across = wide * a
    rings = path[:, None] + across[..., None] * side[:, None] + (thick * b - curl * a**2)[..., None] * out[:, None]
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(rings, axis=1, append=rings[:, :1]), axis=2).max(axis=0)))
    uv = on(field, at[0] + far - 0.5 * far[-1], along(field, run, at[1])[:, None])
    middle = on(field, at[0] + 0.3 * (rings[0] - rings[0].mean(axis=0)) @ side[0], at[1])
    lid = np.concatenate([middle, on(field, at[0], at[1])[None]])
    return skin(rings, uv, rough, tint, ends, end_uv=lid)


def loop(path, out, wide, thick, field, at=(0.0, 0.0), tint=1.0, rough=1.0, corner=0.5, around=10):
    """A strap that comes back to where it began. The path does not repeat its
    first point."""
    path = np.asarray(path, dtype=float)
    count = len(path)
    ahead = unit(np.roll(path, -1, axis=0) - np.roll(path, 1, axis=0))
    side = unit(np.cross(ahead, np.broadcast_to(np.asarray(out, dtype=float), path.shape)))
    out = np.cross(side, ahead)
    wide, thick = (0.5 * np.broadcast_to(v, count)[:, None] for v in (wide, thick))
    q = (np.arange(around) + 0.5) * TAU / around
    a, b = (np.sign(v) * np.abs(v) ** corner for v in (np.cos(q), np.sin(q)))
    rings = path[:, None] + (wide * a)[..., None] * side[:, None] + (thick * b)[..., None] * out[:, None]
    rings = np.concatenate([rings, rings[:1]])
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(np.concatenate([path, path[:1]]), axis=0), axis=1)))
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(rings, axis=1, append=rings[:, :1]), axis=2).max(axis=0)))
    uv = on(field, at[0] + far - 0.5 * far[-1], along(field, run, at[1])[:, None])
    shells = skin(rings, uv, rough, tint, (False, False))
    v = shells[0][0].reshape(count + 1, around + 1, 16)
    n = unit(v[0, :, 4:7] + v[-1, :, 4:7])
    v[0, :, 4:7], v[-1, :, 4:7] = n, n
    return shells


def stud(place, out, radius, high, field, at=(0.0, 0.0), around=8, tint=1.0):
    """The head of a nail or a peg."""
    out = unit(np.asarray(out, dtype=float))
    side = unit(np.cross(out, [0.0, 0.0, 1.0] if abs(out[2]) < 0.7 else [1.0, 0.0, 0.0]))
    up = np.cross(side, out)
    q = np.arange(around) * TAU / around
    ring = np.cos(q)[:, None] * side + np.sin(q)[:, None] * up
    rows = np.array([[1.0, -0.2], [1.0, 0.45], [0.72, 0.85], [0.25, 1.0]])
    rings = (
        np.asarray(place) + (radius * rows[:, 0, None, None]) * ring[None] + (high * rows[:, 1])[:, None, None] * out
    )
    turn = np.append(q, TAU)
    uv = on(field, at[0] + radius * rows[:, 0, None] * np.cos(turn), at[1] + radius * rows[:, 0, None] * np.sin(turn))
    lid = np.concatenate(
        [on(field, at[0] + 0.2 * radius * np.cos(q), at[1] + 0.2 * radius * np.sin(q)), on(field, at[0], at[1])[None]]
    )
    return skin(rings, uv, 1.0, tint, (False, True), end_uv=lid)


def lace(path, radius, field=LEATHER, at=(0.0, 0.0), up=(0, 0, 1), around=6, tint=1.0, ends=(True, True)):
    """A thong or a cord along a path."""
    path = np.asarray(path, dtype=float)
    return strip(
        path, up, 2 * np.asarray(radius), 2 * np.asarray(radius) * 0.8, field, at, tint, 1.0, 1.0, ends, around
    )


def palms(z, *places):
    """Where hands have been: 1 in the middle of each (place, reach)."""
    total = np.zeros_like(z)
    for middle, reach in places:
        total = np.maximum(total, np.exp(-(np.abs((z - middle) / reach) ** 3)))
    return total


def worn(hands, dirt=0.0, bare=(0.56, 0.53, 0.48), held=(0.92, 0.76, 0.55)):
    """Tint and roughness for old wood that is touched by hands (0 to 1) and
    by dirt (0 to 1). What nobody touches turns grey and rough, what is held
    keeps its warm colour and shines."""
    hands, dirt = np.broadcast_arrays(hands, dirt)
    tint = mix(np.ones((*hands.shape, 3)) * bare, held, hands)
    tint = mix(tint, [0.42, 0.37, 0.30], dirt)
    return tint, 1 - 0.50 * hands * (1 - dirt)


def packed(shells):
    return [hewn.packed(np.asarray(v, dtype=float), t) for v, t in shells]


def count(shells):
    return sum(len(t) for _, t in shells)
