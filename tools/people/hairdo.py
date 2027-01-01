"""The hair of a light woman: up to her own line of hair, over the crown and into
two plaits, or below a cloth.

The generator gave these bodies the head of a man, and light.py leaves few
strands. Here the hair gets fuller at the temples and on the crown, lies on the
new head and not in it, and hangs in plaits of three tresses. Hair that a cloth
covers stays below it. Lengths are millimetres on the Village axes over the sole
of the first resident.
"""

import numpy as np
import plaits
from front import rims
from makehuman import Near
from scipy.interpolate import CubicSpline
from scipy.ndimage import minimum_filter
from scipy.spatial import cKDTree
from skull import ramp

LONG, SHORT = 45.0, 22.0  # hairs of the head, and hairs of a face
#: Her line of hair as columns beside the middle of the face and rows.
LINE = (0, 60, 125, 180, 230, 280, 330, 380, 440), (752, 750, 742, 722, 688, 640, 590, 566, 600)
#: The way of a plait: from behind the ear over the shoulder onto the breast.
WAY = (59, 27, 1566), (62, 25, 1530), (71, -1, 1491), (79, -56, 1436), (80, -107, 1377), (70, -152, 1316), (71, -163, 1262), (72, -161, 1222)
BAND = 0.55, 0.50, 0.40  # linen thread round its end
#: Hair longer than CAP colours the scalp below it, a little darker than itself.
CAP, TINT, SHADE = 80.0, 0.9, 0.75
NEUTRAL = 0.503  # the grey of a map that leaves a colour as it is
#: Two rings of a strand joined to a tube of three sides.
TUBE = np.array(((0, 1, 3), (3, 1, 4), (1, 2, 4), (4, 2, 5), (2, 0, 5), (5, 0, 3)))


def line(columns):
    return np.interp(abs(columns), *LINE)


def strands(body):
    """The last hair of a form: first and last corner of each strand, and how far
    apart they are."""
    import heads

    lo, hi = heads.hairs(body.hair[-1])
    return lo, hi, np.linalg.norm(body.p[lo] - body.p[hi], axis=1)


def corners(lo, hi, which):
    """All corners of these strands, and to which of them each belongs."""
    own = np.concatenate([np.arange(lo[i], hi[i] + 1) for i in which])
    return own, np.repeat(np.arange(len(which)), (hi - lo + 1)[which])


def dyed(body, colour):
    """Hair of another colour, as light and dark as it was from one strand to
    the next."""
    if not len(colour):
        return
    for t in body.hair:
        k = np.unique(t)
        old = body.v[k, 8:11]
        body.v[k, 8:11] = np.clip(old * np.array(colour) / np.median(old, 0), 0, 1)


def more(body, lo, hi, which, shift):
    """Copies of these strands with their corners moved."""
    hair = body.hair[-1]
    size = (hi - lo + 1)[which]
    own, _ = corners(lo, hi, which)
    start = np.r_[0, np.cumsum(size)[:-1]]
    first = hair.min(1)
    order = np.argsort(first, kind="stable")
    a, b = np.searchsorted(first[order], lo[which]), np.searchsorted(first[order], hi[which], side="right")
    faces = [hair[order[i:j]] - lo[k] + len(body.v) + s for k, i, j, s in zip(which, a, b, start, strict=True)]
    v = np.concatenate((body.v, body.v[own]))
    p = np.concatenate((body.p, body.p[own] + shift))
    body.changed(p, v, np.concatenate((body.t, np.concatenate(faces).astype(body.t.dtype))))


def fuller(body):
    """More hair on the crown and the temples up to her line of hair, and more in
    the brows and lashes of the near form."""
    import features

    count, near = 600 if body.far else 1800, not body.far
    lo, hi, size = strands(body)
    p, rng = body.p, np.random.default_rng(9)
    long = np.flatnonzero(size > LONG)
    rows, columns = body.at()
    q = p[body.mapped]
    inside = (rows > line(columns) + rng.uniform(-3, 10, len(rows))) & (rows < 985)
    area = cKDTree(q).query(q, 7)[0][:, -1] ** 2
    weight = area * inside * (1 + 1.2 * (rows < line(columns) + 45) + 0.8 * (q[:, 2] > 1690))
    root = q[rng.choice(len(q), count, p=weight / weight.sum())] + rng.normal(0, 0.8, (count, 3))
    _, beside = cKDTree(p[lo[long]]).query(root, 8)
    like = long[beside[np.arange(count), rng.integers(0, 8, count)]]
    own, who = corners(lo, hi, like)
    far = np.linalg.norm(p[own] - p[lo[like]][who], axis=1)
    shift = (root - p[lo[like]])[who] * np.exp(-((far / 75) ** 2))[:, None]
    shift += rng.normal(0, 1.0, (count, 3))[who] * ramp(0, 20, far)[:, None]
    first, rim = p[lo], rims(p, body.skin)
    more(body, lo, hi, like, shift)
    brow = features.browed(first, size, rim)
    lash = np.flatnonzero((size < SHORT) & (first[:, 1] < -60) & (first[:, 2] < 1611.5) & (first[:, 2] > 1599.5) & ~brow)
    brow = np.flatnonzero(brow)
    if near:
        for _ in range(2):
            more(body, lo, hi, brow, np.zeros((len(corners(lo, hi, brow)[0]), 3)))
    for some in (lash, lash[first[lash][:, 2] > 1600] if near else lash[:0]):
        if len(some):
            by = rng.uniform(-0.35, 0.35, (len(some), 1)) * np.array((1, 0, 0))
            more(body, lo, hi, some, np.repeat(by, (hi - lo + 1)[some], 0))


def finer(body):
    """Long hair that begins on the crown bends over it in more and shorter
    pieces."""
    hair = body.hair[-1]
    lo, hi, size = strands(body)
    start = hair.min()
    rest = body.t[: len(body.t) - len(hair)]
    if rest.max() >= start:
        raise ValueError("corners of the hair lie among others")
    order = np.argsort(lo)
    lo, hi, size = lo[order], hi[order], size[order]
    bends = (size > LONG) & (body.p[lo, 2] > 1640) & (hi - lo + 1 == 18)
    own = hair[np.argsort(hair.min(1), kind="stable")]
    first = own.min(1)
    a, b = np.searchsorted(first, lo), np.searchsorted(first, hi, side="right")
    rings = 7 if body.far else 8
    tube = (3 * np.arange(rings - 1)[:, None, None] + TUBE).reshape(-1, 3)
    whole = np.column_stack((body.v, body.p))
    parts, faces, at = [whole[:start]], [rest], start
    for i in range(len(lo)):
        w = whole[lo[i] : hi[i] + 1]
        if bends[i]:
            w = w.reshape(6, 3, -1)
            middle = w[:, :, -3:].mean(1)
            run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(middle, axis=0), axis=1))] + np.arange(6) * 1e-6
            new = run[-1] * np.linspace(0, 1, rings) ** 1.15
            k = np.clip(np.searchsorted(run, new, side="right") - 1, 0, 4)
            share = ((new - run[k]) / (run[k + 1] - run[k]))[:, None, None]
            w = (1 - share) * w[k] + share * w[k + 1]
            w[:, :, -3:] += (CubicSpline(run, middle)(new) - w[:, :, -3:].mean(1))[:, None]
            w = w.reshape(-1, w.shape[2])
            faces.append(tube + at)
        else:
            faces.append(own[a[i] : b[i]] - lo[i] + at)
        parts.append(w)
        at += len(w)
    whole = np.concatenate(parts)
    body.changed(whole[:, -3:], whole[:, :-3].astype(body.v.dtype), np.concatenate(faces).astype(body.t.dtype))


# The hair on her new head.


def laid(folder, man, body):
    """Bring the hair onto the new head, and below a cloth if she wears one."""
    import features
    import heads

    cloth = heads.covered(man)
    lo, hi, size = strands(body)
    if cloth:
        combed(body.p, lo, hi, size)
    crown(body, lo, hi, 1575 if cloth else 1600)
    if cloth:
        beneath(folder, man, body, lo, hi)
    else:
        raised(body.p)
    # Short hairs beyond the brows would stand alone on brow and temples.
    root = body.p[lo]
    size = np.linalg.norm(root - body.p[hi], axis=1)
    stray = (size < LONG) & (root[:, 1] < -40) & (root[:, 2] > features.ABOVE)
    stray |= cloth & (size < LONG) & (root[:, 2] > 1600) & (abs(root[:, 0]) > 58)
    for i in np.flatnonzero(stray):
        features.hidden(body.p, lo[i], hi[i])


def combed(p, lo, hi, size):
    """Below a cloth the hair of the temples goes back and does not hang before
    the ear."""
    root = p[lo].copy()
    for i in np.flatnonzero((size > LONG) & (root[:, 2] < 1662) & (abs(root[:, 0]) > 34) & (root[:, 1] < 10)):
        w = p[lo[i] : hi[i] + 1]
        way = (w[-1] - root[i]) / size[i]
        want = np.array((way[0] * 0.5, 0.93, -0.30))
        want /= np.linalg.norm(want)
        w += np.linalg.norm(w - root[i], axis=1)[:, None] * (want - way) * np.clip((0.8 - way[1]) / 0.5, 0, 1)


def rings_of(lo, hi, which):
    """The corners of these strands, the number of the ring for each, and for the
    rings their strand and their place in it."""
    own, who = corners(lo, hi, which)
    ring = (own - lo[which][who]) // 3
    key, inverse = np.unique(who * 4096 + ring, return_inverse=True)
    return own, inverse, key // 4096, key % 4096


def middles(p, own, inverse):
    count = np.bincount(inverse)
    return np.stack([np.bincount(inverse, p[own][:, k]) / count for k in range(3)], 1)


def crown(body, lo, hi, floor):
    """Long hair lies on the head and not in it. Between two rings it goes
    straight, so it needs some more room there."""
    p = body.p
    skin = body.skin[(p[body.skin][:, :, 2] > 1560).all(1)]
    ids, t = np.unique(skin, return_inverse=True)
    near = Near(p[ids], t.reshape(-1, 3))
    long = np.flatnonzero(np.linalg.norm(p[lo] - p[hi], axis=1) > LONG)
    rng = np.random.default_rng(2)
    own, inverse, strand, ring = rings_of(lo, hi, long)
    c = middles(p, own, inverse)
    high = c[:, 2] > floor
    step = np.linalg.norm(np.diff(c, axis=0), axis=1) * (strand[1:] == strand[:-1])
    sag = np.maximum(np.r_[0, step], np.r_[step, 0] * (ring > 0)) ** 2 / (8 * 78)
    sag = np.minimum(sag * np.where(ring == 1, 2.0, 1.0) * (ring > 0), 7.0)
    f, w, _ = near(c[high], None, 3)
    base = (w[..., None] * near.p[near.t[f]]).sum(1)
    n = (w[..., None] * near.n[near.t[f]]).sum(1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    n *= np.sign((n * (base - [0, -10, 1600])).sum(1))[:, None]
    out = ((c[high] - base) * n).sum(1)
    far = np.linalg.norm(c - p[lo[long]][strand], axis=1)[high]
    want = (0.35 + 1.7 * rng.uniform(0, 1, len(long))[strand[high]]) * ramp(0, 12, far) - 0.1 + sag[high]
    add = np.zeros_like(c)
    add[high] = np.maximum(want - out, 0)[:, None] * n * (out > -12)[:, None]
    p[own] += add[inverse]


def raised(p, most=9.0):
    """Combed hair does not lie flat on the crown."""
    p[:, 2] += most * np.exp(-((p[:, 0] / 40) ** 2)) * ramp(1664, 1706, p[:, 2]) * ramp(110, 40, p[:, 1])


def beneath(folder, man, body, lo, hi):
    """Hair stays below the cloth on her head."""
    import heads

    end = body.item["asset"].split("-")[-1]
    middle, reach = np.array((0, -15.0, 1615)), np.full((181, 361), np.inf)
    a = np.linspace(0, 1, 7)
    share = np.array([(1 - x - y, x, y) for x in a for y in a if x + y <= 1.0001])

    def seen(q):
        far = np.linalg.norm(q, axis=1)
        row = np.degrees(np.arccos(q[:, 2] / far)).round().astype(int)
        return row, (np.degrees(np.arctan2(q[:, 1], q[:, 0])) + 180).round().astype(int), far

    for item in man["items"]:
        if item["slot"] in heads.CLOTHS and item["asset"].endswith(end):
            cloth = heads.Body(folder, item, body.stature)
            row, column, far = seen(np.einsum("sk,fkj->fsj", share, cloth.p[cloth.t] - middle).reshape(-1, 3))
            np.minimum.at(reach, (row, column), far)
    reach = minimum_filter(reach, (7, 7), mode=("nearest", "wrap"))
    own, inverse, _, _ = rings_of(lo, hi, np.arange(len(lo)))
    c = middles(body.p, own, inverse) - middle
    row, column, far = seen(c)
    most = reach[row, column] - 2.2 - 2.5 * ramp(-25, -40, c[:, 1])
    over = (far > most) & (c[:, 2] > -70)
    body.p[own] += (np.where(over, most - far, 0)[:, None] * c / far[:, None])[inverse]


# The plaits.


def middle_line(side, rng):
    way = np.array(WAY, float) * [side, 1, 1]
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]
    path = CubicSpline(run, way)(np.linspace(0, run[-1], 180))
    k = ramp(1500, 1400, path[:, 2])[:, None]
    out = np.array((side, 0.25, 0.0)) * (1 - k) + np.array((side * 0.35, -1.0, 0.25)) * k
    return plaits.Plait(path, out, rng)


def tubes(path, radius, like, colour):
    """Threads as tubes of three sides. `path` holds threads, rings and places."""
    n, m = path.shape[:2]
    way = np.gradient(path, axis=1)
    way /= np.maximum(np.linalg.norm(way, axis=2, keepdims=True), 1e-9)
    a = np.cross(way, np.array((0.3, 0.9, 0.2)))
    a /= np.maximum(np.linalg.norm(a, axis=2, keepdims=True), 1e-9)
    g = 2 * np.pi * np.arange(3) / 3
    side = np.cos(g)[:, None] * a[:, :, None] + np.sin(g)[:, None] * np.cross(way, a)[:, :, None]
    v = np.repeat(like[None], n * m * 3, 0).astype("f4")
    v[:, :3] = (path[:, :, None] + radius[..., None, None] * side).reshape(-1, 3)
    v[:, 4:7] = side.reshape(-1, 3)
    v[:, 8:11] = np.repeat(colour, m * 3, 0)
    tube = (3 * np.arange(m - 1)[:, None, None] + TUBE).reshape(-1, 3)
    return v, (np.arange(n)[:, None, None] * m * 3 + tube).reshape(-1, 3)


def spots(count, rng):
    """Where the threads lie in the round of a tress, most of them outside."""
    a = 2 * np.pi * (np.arange(count) + rng.uniform(-0.25, 0.25, count)) / count
    r = np.where(np.arange(count) % 5 == 4, 0.80, 0.97) + rng.uniform(-0.03, 0.03, count)
    return np.column_stack((r * np.cos(a), r * np.sin(a)))


def plaited(body, seed=6):
    """The few strands that hung down go. The hair of the head runs into the
    beginning of a plait of three tresses, and that hangs there."""
    lo, hi, size = strands(body)
    start = body.hair[-1].min()
    low = np.minimum.reduceat(body.p[start : hi.max() + 1, 2], lo - start)
    tail = low < 1440
    if tail.sum() < 50:
        return
    rng = np.random.default_rng(seed)
    p, v = body.p, body.v
    like, tint = v[lo[tail][0]].copy(), v[lo[tail], 8:11]
    both = [(side, middle_line(side, rng)) for side in (1, -1)]
    end = p[hi].copy()
    for side, plait in both:
        k = np.flatnonzero(~tail & (size > LONG) & (end[:, 2] < 1558) & (end[:, 0] * side > 0))
        goal = plait.at(rng.uniform(10, 40, len(k)), rng.integers(0, 3, len(k)), 0.9 * plaits.disc(len(k), rng))
        for i, g in zip(k, goal, strict=True):
            w = p[lo[i] : hi[i] + 1]
            tip = w[-3:].mean(0)
            far = np.linalg.norm(w - tip, axis=1)
            w += (g - tip) * np.exp(-((far / 42) ** 2))[:, None]
    keep = np.ones(len(v), bool)
    keep[corners(lo, hi, np.flatnonzero(tail))[0]] = False
    new = np.cumsum(keep) - 1
    parts, faces, at = [v[keep]], [new[body.t[keep[body.t[:, 0]]]]], keep.sum()
    count, step, thick = (9, 11.0, 2.3) if body.far else (42, 8.0, 0.72)

    def add(a, b):
        nonlocal at
        parts.append(a)
        faces.append(b + at)
        at += len(a)

    for _, plait in both:
        band = plait.long - plaits.TUFT
        for k in range(3):
            spot = spots(count, rng)
            stop = plait.long + rng.uniform(-26, 3, count)
            rings = int(plait.long / step) + 1
            run = np.linspace(0, 1, rings)[None] * stop[:, None]
            path = plait.at(run, k, np.repeat(spot[:, None], rings, 1))
            wide = thick * (1 - 0.40 * np.clip(run / band, 0, 1) ** 1.3) * np.where(run > band, 0.75, 1)
            colour = tint[rng.integers(0, len(tint), count)] * rng.uniform(0.85, 1.1, (count, 1))
            add(*tubes(path, wide * ramp(0, 14, stop[:, None] - run) + 0.05, like, colour))
        # Six turns of linen thread hold the end.
        g = np.linspace(0, 12 * np.pi, 24 if body.far else 72)
        path = plait.at(band - 3 + 6 * g / g[-1], 0, 1.13 * np.column_stack((np.cos(g), np.sin(g))))[None]
        add(*tubes(path, np.full((1, len(g)), 0.62), like, np.array(BAND, "f4")[None]))
    v = np.concatenate(parts)
    q = np.concatenate([p[keep]] + [k[:, :3].astype(float) for k in parts[1:]])
    body.changed(q, v, np.concatenate(faces).astype("<u4"))


def scalp(body):
    """The skin below long hair in the colour of the hair that grows from it, so
    that few strands seem to cover it, and dark up to her line of hair."""
    v = body.v
    lo, hi, size = strands(body)
    grown = size > CAP
    if grown.sum() >= 100:
        root = body.p[lo[grown]]
        tree = cKDTree(root)
        apart = np.median(tree.query(root, 7)[0][:, -1])
        own = np.unique(body.skin)
        near = tree.query(body.p[own], 6)[0][:, -1]
        share = TINT * ramp(2.6 * apart, 1.2 * apart, near)[:, None]
        colour = SHADE * np.median(v[lo[grown], 8:11], axis=0) / NEUTRAL
        v[own, 8:11] += share * (colour - v[own, 8:11])
    rows, columns = body.at()
    tint = SHADE * np.median(v[lo[size > 60], 8:11], 0) / NEUTRAL
    share = 0.85 * ramp(-2, 40, rows - line(columns))[:, None]
    v[body.mapped, 8:11] += share * np.minimum(tint - v[body.mapped, 8:11], 0)
