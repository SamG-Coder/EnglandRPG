"""Iris, white and the wet edges around an eye.

Paints the two eyes of the atlas and closes the small gaps that the export
leaves between lid, globe and cornea.
"""

import numpy as np
from exterior import HEIGHT, SIDE
from grain import BLOOD, EYE_ROWS, HEAD, encoded, linear, meshed, noise, smooth
from mesh import unit
from scipy import ndimage, sparse
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree

# The film over the white begins at this radius of the iris chart. It laps
# over the cornea and returns to its place farther out, in millimetres.
RIM, LAP, REACH = 90, 0.12, 1.6


def vessels(seed):
    """Fine branching vessels that run in from the corners and thin out."""
    rng = np.random.default_rng(seed)
    ink = np.zeros((256, 512), "f4")
    for side in (-1, 1):
        for _ in range(13):
            y, x = rng.uniform(8, 248), side * rng.uniform(170, 256)
            runs = [(y, x, rng.normal(0, 0.2), rng.uniform(0.25, 0.85), rng.uniform(60, 150))]
            while runs:
                y, x, turn, weight, left = runs.pop()
                while left > 0 and weight > 0.10 and np.hypot(x, y - 128) > 92:
                    toward = np.arctan2(128 - y, abs(x)) * 0.55
                    turn = 0.90 * turn + rng.normal(0, 0.13)
                    y += np.sin(toward + turn) * 0.7
                    x -= side * np.cos(toward + turn) * 0.7
                    yi, xi = int(round(y)), int(round(x + 255.5))
                    if 0 <= yi < 256 and 0 <= xi < 512:
                        ink[yi, xi] = max(ink[yi, xi], weight)
                    weight *= 0.994
                    left -= 0.7
                    if rng.random() < 0.012:
                        fork = turn + rng.choice((-1, 1)) * rng.uniform(0.4, 0.9)
                        runs.append((y, x, fork, 0.7 * weight, 0.6 * left))
    return ndimage.gaussian_filter(ink, 0.7) * 1.7


def eye_paint(texels, seed):
    """An iris with depth and a used, off-white sclera in the same colours."""
    block = np.s_[HEAD:EYE_ROWS]
    out = texels[block].copy()
    old = 2 * linear(out[:, :, 0, :3])
    y, x = np.mgrid[0:256, 0:512].astype("f4")
    y -= 127.5
    x -= 255.5
    rho, phi = np.hypot(x, y), np.arctan2(y, x)
    fibre = np.stack((np.cos(phi) * 60, np.sin(phi) * 60, rho * 0.045), -1).reshape(-1, 3)
    round_ = np.stack((np.cos(phi) * 14, np.sin(phi) * 14, 0 * rho), -1).reshape(-1, 3)
    flat = np.stack((x, y, 0 * x), -1).reshape(-1, 3)
    for k in (0, 1):
        at = np.s_[:, 512 * k : 512 * (k + 1)]
        salt = seed + 40 * k

        def field(p, size, n, salt=salt):
            return noise(p.astype("f4"), size, salt + n).reshape(rho.shape)

        iris = old[at][(rho > 50) & (rho < 74)].mean(0), old[at][(rho > 26) & (rho < 40)].mean(0)
        calm = []
        for c in iris:
            grey = c @ np.array((0.2126, 0.7152, 0.0722), "f4")
            calm.append((grey + 0.93 * (c - grey)) * 0.82)
        wavy = rho + 2.6 * field(round_, 2.2, 1) + 1.3 * field(round_, 0.8, 2)
        strands = 0.55 * field(fibre, 2.6, 3) + 0.45 * field(fibre, 1.1, 4)
        # The warm ring round the pupil runs out along single strands.
        inner = 1 - smooth(35, 54, wavy + 4.5 * strands)
        c = calm[0] + (0.88 * inner)[..., None] * (calm[1] - calm[0])
        frill = np.exp(-np.square((wavy - 44) / 3.2))
        rings = 0.5 + 0.5 * np.cos(rho * 0.62 + 0.8 * field(round_, 3.0, 5))
        shade = 1 + 0.25 * strands + 0.22 * frill - 0.08 * rings * smooth(48, 56, rho)
        gaps = smooth(0.9, 1.7, field(fibre, 5.0, 6)) * smooth(30, 40, rho)
        shade *= 1 - 0.45 * gaps * (1 - smooth(62, 72, rho))
        shade *= 1 - 0.55 * (1 - smooth(24, 28, rho))
        shade *= 1 - 0.30 * smooth(66, 80, rho + 1.6 * field(round_, 1.6, 7))
        c = c * np.clip(shade, 0.05, 2.2)[..., None]

        vein = vessels(salt + 900)
        corner = smooth(120, 235, np.abs(x))
        white = np.array((0.452, 0.402, 0.350), "f4") * (
            1 + 0.035 * field(flat, 34, 8) + 0.02 * field(flat, 9, 9)
        )[..., None]
        aged = smooth(0.2, 1.4, field(flat, 46, 10)) * smooth(96, 140, np.abs(x))
        blush = 0.08 + 0.62 * corner + 0.45 * np.clip(ndimage.gaussian_filter(vein, 5), 0, 1)
        white = white * np.exp(-np.outer(blush.ravel(), (0.05, 0.36, 0.30)).reshape(256, 512, 3))
        white = white * (1 - 0.12 * aged[..., None] * np.array((0.2, 0.4, 1.0)))
        depth = np.outer(np.clip(vein, 0, 1.2).ravel(), (0.16, 0.85, 0.75)).reshape(256, 512, 3)
        white = white * np.exp(-0.62 * depth)
        # A soft dark ring closes the iris. From there the white thickens
        # over a millimetre, so no line marks the border. The rim of the iris
        # lies deep and gets less light, so its paint has to be paler.
        uneven = rho + 0.8 * field(round_, 2.4, 11)
        ring = np.array((0.105, 0.095, 0.082), "f4")
        thick = np.where(rho < RIM - 2, 0.30, smooth(RIM - 8, RIM + 17, uneven))
        veil = ring + (white - ring) * thick[..., None]
        c = c + (veil - c) * smooth(73, RIM - 2, uneven)[..., None]
        pupil = smooth(22.2, 24.6, rho + 0.3 * field(round_, 1.6, 12))[..., None]
        c = 0.0012 + (c - 0.0012) * pupil
        out[at][..., 0, :3] = encoded(c / 2)
    return out


def caruncle(p, n, faces, from_skin, from_globe):
    """Fill the hollow at the inner corner of each eye with its low, soft
    mound. The rim keeps its seam with the skin and its hold on the globe.
    Lengths in millimetres."""
    p, n = p.astype("f8"), n.astype("f8")
    soft = np.zeros(len(p))
    for side in (-1, 1):
        k = np.flatnonzero(p[:, 0] * side > 0)
        if not len(k):
            continue
        x, y = np.abs(p[k, 0]), p[k, 1]
        tip = x < x.min() + 1
        x, y = x - x.min() - 2.35, y - (y[tip].min() + y[tip].max()) / 2
        # Span the corner between the two lids, then rise a little over that.
        seam = (from_skin[k] < 0.05) & (x < 1.85)
        frame = np.column_stack((np.ones(len(k)), x, y))
        level = frame @ np.linalg.lstsq(frame[seam], p[k[seam], 2], rcond=None)[0] + 0.30
        w = np.clip(1 - np.square(x / 2.15) - np.square(y / 2.35), 0, 1) ** 1.2
        hold = np.clip(from_globe[k] / 1.7, 0, 1)
        soft[k] = w * smooth(0, 0.7, from_skin[k]) * hold * (1.5 - 0.5 * hold * hold)
        p[k, 2] += soft[k] * np.maximum(level - p[k, 2], 0)
    link, _ = meshed(faces, len(p))
    ease = 0.5 * smooth(0, 0.25, soft)[:, None]
    for _ in range(30):
        p += ease * (link @ p - p)
    return p, unit(n + (turned(p, faces, n) - n) * smooth(0, 0.08, soft)[:, None])


def turned(p, faces, like):
    """Normals of a mesh, on the same side as the ones given."""
    a, b, c = (p[faces[:, k]] for k in range(3))
    face = np.cross(b - a, c - a)
    n = np.column_stack(
        [np.bincount(faces.ravel(), np.repeat(f, 3), minlength=len(p)) for f in face.T]
    )
    return unit(n) * np.sign((unit(n) * like).sum(1).mean())


def heart(p):
    """Centre of the sphere that fits these points best."""
    fit = np.column_stack((2 * p, np.ones(len(p))))
    return np.linalg.lstsq(fit, (p * p).sum(1), rcond=None)[0][:3]


def film(v, t, rest):
    """The wet film over the white of one eye, as position in millimetres and
    normal. The export lets it climb to the lids in a step with a flat top,
    which shows as a pale upright band in the outer corner. Relax its height
    over the globe there up to the line where a lid rests, and let it shade
    like the globe."""
    p = v[:, :3].astype("f8") * 1000
    centre = heart(p)
    out = unit(p - centre)
    high = np.linalg.norm(p - centre, axis=1)
    link, _ = meshed(t, len(p))
    ease = 0.5 * smooth(8.8, 9.8, np.sign(centre[0]) * (p[:, 0] - centre[0]))
    ease *= smooth(0.05, 0.6, rest.query(p)[0])
    ease[np.concatenate(open_edges(v[:, :3], t))] = 0
    for _ in range(200):
        high += ease * (link @ high - high)
    return centre + out * high[:, None], unit(0.15 * unit(v[:, 4:7]) + 0.85 * out)


def wave(angle, values, order=6):
    """A smooth closed curve through values around a circle."""

    def basis(x):
        turns = [f(k * x) for k in range(1, order + 1) for f in (np.cos, np.sin)]
        return np.column_stack([np.ones_like(x), *turns])

    fit = np.linalg.lstsq(basis(angle), values, rcond=None)[0]
    return lambda x: basis(x) @ fit


def border(v, t, place, normal, cornea, white):
    """Carry the film of one eye over the rim of its cornea, as living tissue
    grows. The export ends the film outside, beside an upright rim of the
    white and an open groove. Both show as a black line around the iris, and
    the rim shades the iris behind it. Returns position, normal and chart of
    the film, then the white with its rim lowered under the film. Lengths in
    millimetres."""
    clear, faces = cornea
    # Its front ends where the faces turn down into the side wall. A frame
    # over the plane of that outline makes every height a function of place.
    one, two, three = (clear[faces[:, k]] for k in range(3))
    face = unit(np.cross(two - one, three - one))
    face = face * np.sign(face[np.argmax(one[:, 2]), 2])
    out = np.unique(open_edges(clear, faces[face[:, 2] > 0.35]))
    middle = clear[out].mean(0)
    axis = np.linalg.svd(clear[out] - middle)[2][2]
    axis = axis * np.sign(axis[2])
    east = unit(np.cross((0, 1, 0), axis))
    frame = np.stack((east, np.cross(axis, east), axis))
    flat, origin = clear @ frame.T, middle @ frame.T

    def polar(p):
        q = p @ frame.T - origin
        return np.hypot(q[:, 0], q[:, 1]), np.arctan2(q[:, 1], q[:, 0]), q[:, 2]

    def at(r, a, z=0.0):
        return np.column_stack((r * np.cos(a), r * np.sin(a), np.zeros_like(r) + z))

    # That edge, and the height and slope of the front just inside.
    r, a, _ = polar(clear[out])
    brim, a = wave(a, r), np.linspace(-np.pi, np.pi, 160, endpoint=False)
    r = brim(a) - LAP
    level, higher = (foremost(at(r - k, a), flat - origin, faces) for k in (0, 0.35))
    start, slope = wave(a, level), wave(a, (level - higher) / 0.35)
    lift = 0.02 + max(0, (level - start(a)).max())

    # The film from its open edge around the iris outwards.
    r, a, z = polar(place)
    one, two = open_edges(v[:, :3], t)
    link = sparse.coo_matrix((np.ones(len(one)), (one, two)), (len(v), len(v)))
    loop = sparse.csgraph.connected_components(link, directed=False)[1]
    rings = [np.unique(one[loop[one] == k]) for k in np.unique(loop[one])]
    ring = min(rings, key=lambda k: r[k].mean())
    ring = ring[np.argsort(a[ring])]
    turn, opening = a[ring], r[ring]
    half = np.array((0.25 if v[:, 12].mean() < 0.5 else 0.75, 1152 / HEIGHT))
    size = np.array((SIDE, HEIGHT))
    around = (v[:, 12:14] - half) * size

    def first(x):
        return np.interp(x, turn, opening, period=2 * np.pi)

    use = r < first(a) + REACH + 0.9
    known = LinearNDInterpolator(at(r, a)[use, :2], np.column_stack((z, around))[use])

    def section(r, a):
        """Share of the way from the cornea to where the film stays as it
        was, height over the plane of the iris, and the chart out there."""
        inner = brim(a) - LAP
        length = first(a) + REACH - inner
        s = np.clip((r - inner) / length, 0, 1)
        far, further = (known(at(first(a) + REACH + k, a)[:, :2]) for k in (0, 0.3))
        rise = (3 - 2 * s) * s * s
        bend = (1 - s) * slope(a) - s * (further - far)[:, 0] / 0.3
        high = (1 - rise) * (start(a) + lift) + rise * far[:, 0] + length * s * (1 - s) * bend
        return s, high, far[:, 1:]

    span = np.clip((r - first(a)) / REACH, 0, 1)
    drawn = r - np.maximum(first(a) - brim(a) + LAP, 0) * np.square(1 - span)
    k = np.flatnonzero(span < 1)
    s, high, far = section(drawn[k], a[k])
    place, chart = place.copy(), v[:, 12:14].astype("f8")
    place[k] = (at(drawn[k], a[k], high) + origin) @ frame
    fresh = turned(place, t, normal)
    normal = unit(normal + (fresh - normal) * (1 - smooth(0.4, 1, span))[:, None])
    # The painted border begins at the same radius of the chart all around.
    wide = np.hypot(far[:, 0], far[:, 1])
    chart[k] = half + far * ((RIM + (wide - RIM) * s) / wide)[:, None] / size

    r, a, z = polar(white)
    k = np.flatnonzero((r < first(a) + REACH) & (z > z.min() / 2))
    white = white.copy()
    low = np.minimum(z[k], section(r[k], a[k])[1] - 0.03)
    white[k] = (at(r[k], a[k], low) + origin) @ frame
    return place, normal, chart, white


def foremost(points, p, faces):
    """Depth of the front of a mesh behind or before each point, along Z."""
    a, b, c = (p[faces[:, k]] for k in range(3))
    e, f = b - a, c - a
    area = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    use = np.abs(area) > 1e-9
    a, e, f, area = a[use], e[use], f[use], area[use]
    deep = np.full(len(points), -np.inf)
    for k, q in enumerate(points):
        x, y = q[0] - a[:, 0], q[1] - a[:, 1]
        u, w = (x * f[:, 1] - y * f[:, 0]) / area, (y * e[:, 0] - x * e[:, 1]) / area
        hit = (u > -1e-7) & (w > -1e-7) & (u + w < 1 + 1e-7)
        if hit.any():
            deep[k] = (a[hit, 2] + u[hit] * e[hit, 2] + w[hit] * f[hit, 2]).max()
    return deep


def seated(p, n, faces, edge, from_skin, from_globe, globe):
    """Rest the inner edge of each lid on the globe. The export leaves it up
    to a quarter of a millimetre in front of the cornea, where no tears could
    hold. The seam with the skin stays. Lengths in millimetres."""
    front = np.max([foremost(p[edge], *mesh) for mesh in globe], axis=0)
    gap = p[edge, 2] - front + 0.14
    gap = np.where(np.isfinite(gap), np.clip(gap, 0, 0.6), 0)
    # Single points look into the seam between the cornea and the white.
    near = cKDTree(p[edge])
    gap = np.median(gap[near.query(p[edge], 5)[1]], axis=1)
    _, at = near.query(p)
    lower = gap[at] * (1 - smooth(0, 0.9, from_globe)) * smooth(0, 0.5, from_skin)
    p = p - lower[:, None] * (0, 0, 1)
    return p, unit(n + (turned(p, faces, n) - n) * smooth(0, 0.06, lower)[:, None])


def overhead(p, from_globe, globe):
    """Height of the lid lining over the globe, for the tears that stand
    between the two. Below zero where it reaches into the globe. Lengths in
    millimetres."""
    high = from_globe.astype("f8")
    k = np.flatnonzero(from_globe < 1.4)
    front = np.max([foremost(p[k], *mesh) for mesh in globe], axis=0)
    out = p[k, None] - np.array([heart(q) for q, _ in globe])
    out = out[np.arange(len(k)), np.linalg.norm(out, axis=2).argmin(1)]
    upright = (p[k, 2] - front) * unit(out)[:, 2]
    seen = np.isfinite(front)
    k, upright = k[seen], upright[seen]
    high[k] = upright + (high[k] - upright) * smooth(0.9, 1.4, from_globe[k])
    return high


def open_edges(place, t):
    """Both ends of every edge that only one triangle uses."""
    _, weld = np.unique(np.round(place * 1e6).astype(np.int64), axis=0, return_inverse=True)
    where = np.r_[t[:, :2], t[:, 1:], t[:, [2, 0]]]
    pairs = np.sort(weld.ravel()[where], axis=1)
    _, first, uses = np.unique(pairs, axis=0, return_index=True, return_counts=True)
    return where[first[uses == 1]].T


def lining(v, t, tint, eyes):
    """The moist rim between the skin of a lid and the globe, as position,
    normal, pigment, roughness and height over the globe. It leaves the skin
    in the skin's own colour, reddens and grows wet towards the fold. Then
    what it rests on: the film over each white as position, normal and chart,
    and the positions of the whites."""
    rim, faces = next(draw for draw in eyes if (draw[0][:, 3] == 255).all())
    p = (rim[:, :3] * 1000).astype("f4")
    # Open edges of the skin, sampled finely enough to measure against.
    k = np.linspace(0, 1, 25)[:, None, None]
    a, b = open_edges(v[:, :3], t)
    line = ((1 - k) * v[a, :3] + k * v[b, :3]).reshape(-1, 3) * 1000
    shade = ((1 - k) * tint[a] + k * tint[b]).reshape(-1, 3)
    from_skin, at = cKDTree(line).query(p, workers=-1)
    # The other edge of the rim rests on the globe.
    a, b = open_edges(rim[:, :3], faces)
    inner = np.minimum(from_skin[a], from_skin[b]) > 0.2
    line = cKDTree(((1 - k) * p[a[inner]] + k * p[b[inner]]).reshape(-1, 3))
    from_globe, _ = line.query(p, workers=-1)
    solid = [(m[:, 3], m[:, :3].astype("f8") * 1000, f) for m, f in eyes]
    globe = [(q, f) for tag, q, f in solid if (tag == 2).all()]
    white = next(((q, f) for tag, q, f in solid if (tag == 6).any()), None)
    corneas, films = list(globe), []
    for mesh, f in eyes:
        if (mesh[:, 3] == 5).all():
            place, normal = film(mesh, f, line)
            cornea = min(corneas, key=lambda q: abs(q[0][:, 0].mean() - place[:, 0].mean()))
            own = white[0][:, 0] * place[0, 0] > 0
            place, normal, chart, lowered = border(mesh, f, place, normal, cornea, white[0][own])
            white[0][own] = lowered
            films.append(np.column_stack((place / 1000, normal, chart)).astype("f4"))
            globe.append((place, f))
    if white:
        globe.append(white)
    p, n = caruncle(p, rim[:, 4:7], faces, from_skin, from_globe)
    edge = np.unique((a[inner], b[inner]))
    p, n = (x.astype("f4") for x in seated(p, n, faces, edge, from_skin, from_globe, globe))
    above = overhead(p, from_globe, globe)
    inward = np.abs(p[:, 0]) - np.abs(p[:, 0]).min()
    moist = np.array((0.48, 0.215, 0.170), "f4")
    flesh = np.array((0.49, 0.215, 0.165), "f4")
    fold = np.array((0.40, 0.140, 0.115), "f4")
    c = moist + (flesh - moist) * (1 - smooth(1.6, 3.6, inward))[:, None]
    c = c + (fold - c) * 0.7 * np.exp(-from_globe / 0.35)[:, None]
    c = shade[at] + (c - shade[at]) * smooth(0.1, 0.9, from_skin)[:, None]
    blood = 0.10 * noise(p, 0.5, 71) + 0.09 * noise(p, 1.4, 72)
    c = c * np.exp(-np.outer(blood, BLOOD))
    # Tears wet the rim as far as the glands behind the lashes.
    dry = smooth(0.7, 1.9, from_globe) * smooth(1.6, 3.6, inward)
    rough = 0.115 + 0.20 * dry
    rim = np.column_stack((p / 1000, n, c, rough, above)).astype("f4")
    return rim, films, white and (white[0] / 1000).astype("f4")
