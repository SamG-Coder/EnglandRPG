"""Short braies. Two side panels, a returned inseam and a tied waist casing.

Use the *evaluated, covered* fitting surface. The cut, seam allowance and
solver mesh belong to this item. Never infer or request hidden body points.
"""

import numpy as np
from mesh import unit

from .cord import tie
from .drape import settle
from .folds import bias_creases, gathers
from .panels import Pattern, accumulate, ramp, refine, refine_grid, resample
from .seams import running
from .textile import cloth

# Last six circular leg rows, shared seat, and fifty waist rows of the
# HumanGenProc short fitting shell. The five cap centres stay with the body.
HEM = 92
JOIN = 2 * 6 * HEM
HALF = 68
INNER = HEM - HALF
TOP = JOIN + 51 * 2 * HALF + INNER - 1
RISE = 10
LENGTH = 50
WIDTH = 112


def _panel(p, leg):
    ring = p[6 * leg * HEM : 6 * (leg + 1) * HEM].reshape(6, HEM, 3)
    side = np.arange(HALF + 1) * (1 if leg else -1) % (2 * HALF)
    joint = np.r_[p[JOIN + side], p[JOIN + 2 * HALF : JOIN + 2 * HALF + INNER - 1]]
    yoke = p[JOIN + 2 * HALF + INNER - 1 : TOP].reshape(50, HALF * 2, 3)[:, side]
    leg_rows = np.concatenate((ring, joint[None]))
    crotch = resample(leg_rows[:, np.r_[HALF:HEM, 0]], 32)
    main = np.concatenate((leg_rows[:, : HALF + 1], yoke))
    # Sample each side through the hip seam, then resample vertically.
    a = resample(main[:, : HALF // 2 + 1], WIDTH // 2)
    b = resample(main[:, HALF // 2 :], WIDTH // 2)
    outside = np.concatenate((a, b[:, 1:]), axis=1)
    low = resample(outside[:7].transpose(1, 0, 2), RISE)
    # Rows clustered at the original waistband are not an elastic treatment
    # on the cut linen. Re-space by the centreline of the panel.
    upper = outside[6:]
    arc = np.linalg.norm(np.diff(upper, axis=0), axis=-1)[:, 0]
    s = np.r_[0.0, np.cumsum(arc)]
    stations = np.interp(np.linspace(0, s[-1], LENGTH + 1), s, np.arange(len(s)))
    j = np.minimum(stations.astype(int), len(s) - 2)
    high = upper[j] + (stations - j)[:, None, None] * (upper[j + 1] - upper[j])
    panel = np.concatenate((low.transpose(1, 0, 2)[:-1], high))
    insert = resample(crotch.transpose(1, 0, 2), RISE).transpose(1, 0, 2)
    return panel, insert


def cut(liner):
    if len(liner) != TOP + 5 or (liner[:, 3] != 10).any():
        raise ValueError("Braies require the closed short fitting surface")
    p = liner[:, :3].astype(float) * 1000
    pattern = Pattern()
    for leg in range(2):
        outer, inner = _panel(p, leg)
        pattern.add(outer, 635, 294, not leg)
        pattern.add(inner, 191, 57, not leg)
    return pattern.sew()


def _ease(pattern, loose=1.0):
    """Seed irregular gathers, then release under gravity and panel constraints.
    How loose they sit: 1 hangs freely, 0 lies as close as the cloth can."""
    x, y, z = pattern.base.T
    angle = np.arctan2(x, z)
    top = np.zeros_like(y)
    hem = np.zeros_like(y)
    for piece in pattern.cloth:
        g = piece.nodes
        rows = np.arange(len(g))[:, None]
        hem[g] = rows / RISE
        if len(g) > RISE + 1:
            top[g] = (rows - RISE) / LENGTH
    below = 1 - top
    ease = np.maximum(ramp(abs(x), 3.0, 40.0), ramp(hem, 1.0, 1.9))
    outer = ramp(abs(x), 140.0, 195.0)
    face = ramp(z, 0.0, 130.0)
    bound = ramp(top, 0.866, 0.969)
    # Each gather originates at the cord. They widen, merge and die away.
    arc = angle / (2 * np.pi)
    gather = gathers(arc, below, 36.0, 895, 0.80)
    tuck = gathers(arc, below, 63.0, 762, 1.32)
    # Register the bias and turn-up to this person's cut. A world-space
    # cuff height pulls short legs inside out and leaves tall ones too low.
    lower_edge = y[pattern.cloth[0].nodes[0]].min()
    cuff = lower_edge - 2.4
    drag = bias_creases(x, y - cuff + 712.0, z)
    pleats = (9.2 * gather + 6.6 * tuck) * (0.8 + 0.2 * face)
    # Close linen has only the gathers of its waist, and those are shallow.
    free = 0.10 + 0.90 * loose
    seed = 9.3 * (0.22 + 0.78 * loose) + (3.6 * face + pleats + 3.3 * drag) * free
    amplitude = seed * (1 - bound) + bound * (5.6 + 3.1 * gather + 0.95 * tuck)
    amplitude *= 1 - 0.27 * outer
    # Keep the paired inner returns apart without pulling their shared seam open.
    # Allow two millimetres for the turned cloth and enough room
    # for its small radial gathers even at a tightly cinched waist.
    shell = 0.32 + 1.7 * ease + 2.4 * bound
    shell *= ease
    allowance = np.maximum(shell, amplitude * ease)
    # Smooth the support field across narrow band returns before adding ease.
    i, j = pattern.faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2).T
    direction = pattern.normal.copy()
    for _ in range(8):
        direction = unit(2 * direction + accumulate(i, direction[j], len(y)))
    q = pattern.base + allowance[:, None] * direction
    lift = ramp(hem, 1.4, 0.0)
    q[:, 1] -= lift * (7.2 + 23 * outer + 2.2 * np.sin(8 * angle)) * free
    q[:, 1] -= (1 - bound) * (4.4 + 1.6 * np.sin(6 * angle - below)) * free
    q[:, 1] += ramp(hem, 0.92, 0.0) * (cuff - y + 29 * outer * free) * 0.67 * ease
    q[:, 2] += face * (1 - ramp(hem, 1.0, 3.9)) * (1 - outer) * 3.8 * ease * free
    q[:, 1] += (5.8 + 1.8 * np.sin(6 * angle) + np.cos(13 * angle)) * bound
    q[:, 1] -= 4 * bound * np.exp(-((angle / 0.34) ** 2))
    # The narrow seam along the shared inner return must remain on its side.
    # Stocked seams at the narrowest point have no lateral space to spare.
    inner = 1 - ramp(abs(x), 6.0, 29.0)
    inner *= ramp(hem, 1.45, 0.58)
    q[:, 0] += inner * (x - q[:, 0])
    q[:, 1] += inner * (y - 14 + 6 * np.clip(hem, 0.0, 1.0) - q[:, 1])
    q[:, 2] += inner * (z - q[:, 2])
    # Material thickness plus a small clearance per leg. Both pieces meet
    # along one shared row. Offset only toward the interior of the cuff.
    for panel in pattern.cloth[1::2]:
        k = panel.nodes[:-1, 1:-1]
        sign = -1 if panel.reverse else 1
        gap = ramp(hem[k], 1.0, 0.72) * ramp(abs(x[k]), 4.0, 1.0) * 0.45
        q[k, 0] += sign * gap
    mass = (1 - ramp(top, 0.86, 0.97)) * (1 - inner) * ease
    slack = (0.095 + 0.086 * top) * ease * loose
    return q, slack, mass, shell, top, hem


def drape(pattern, steps=18, loose=1.0):
    q, slack, mass, shell, top, hem = _ease(pattern, loose)
    points = settle(pattern, q, slack, mass, shell, steps)
    return points


def _strip(g, reverse):
    a, b = np.gradient(g, axis=(1, 0))
    return unit(np.cross(b, a) if reverse else np.cross(a, b))


def _press(grid, offset, smooth, reference, reverse):
    """Pull in the turn-up where a thick fold would overlap its neighbour."""
    from .panels import triangles

    faces = triangles(np.arange(grid.size // 3).reshape(grid.shape[:2]), reverse)
    base = grid.reshape(-1, 3)
    normals = smooth.reshape(-1, 3)[faces].mean(1)
    outward = reference.reshape(-1, 3)[faces].mean(1)

    def areas(pos):
        a, b, c = pos[faces].transpose(1, 0, 2)
        cross = np.cross(b - a, c - a)
        return np.minimum(
            np.einsum("ij,ij->i", cross, normals), np.einsum("ij,ij->i", cross, outward)
        )

    margin = areas(base) * 0.21
    if (margin <= 0).any():
        raise ValueError("Inverted panel before applying trim")
    scale = np.ones(grid.shape[:2])
    for _ in range(12):
        folded = grid + scale[..., None] * offset
        poor = areas(folded.reshape(-1, 3)) < margin
        if not poor.any():
            return folded
        scale.flat[faces[poor].ravel()] *= 0.68
        # Extend the change one cell each way. A sharp change in the
        # allowance would introduce a second fold along the first.
        for axis in (0, 1):
            ends = np.swapaxes(scale, 0, axis)
            ends[1:] = np.minimum(ends[1:], ends[:-1] + 0.16)
            ends[:-1] = np.minimum(ends[:-1], ends[1:] + 0.16)
    raise ValueError("Trim cannot follow this panel without folding")


def _fine(piece, points, n):
    """Rolled hems, side seams and compressive wrinkles below solver pitch."""
    raw = points[piece.nodes]
    g = refine_grid(raw, n)
    if len(raw) > RISE + 1:
        # The trouser legs separate at this row. Interpolating through
        # that fork borrows the opposite leg's tangent and opens the seam.
        for column in (0, -1):
            g[: RISE * n + 1, column] = refine(raw[: RISE + 1, column], n, 0)
            g[RISE * n :, column] = refine(raw[RISE:, column], n, 0)
    st = refine_grid(piece.st, n)
    v, u = np.mgrid[: g.shape[0], : g.shape[1]] / n
    x, y, z = g.transpose(2, 0, 1)
    angle = np.arctan2(x, z)
    a = angle + 0.012 * np.sin(11 * angle) + 0.0011 * y
    side = ramp(abs(x), 5.0, 35.0)
    at_waist = RISE + LENGTH - v
    opening = v * 5.5
    # Upper rows are wider in the folded return. The drawstring compresses
    # the cloth between the two stitched lips of the casing.
    casing = ramp(at_waist, 4.05, 3.45)
    lower = ramp(opening, 15.0, 11.5)
    pinch = np.exp(-(((at_waist - 3.8) / 0.27) ** 2)) + np.exp(-(((opening - 13.6) / 1.18) ** 2))
    d = 0.4 + 1.05 * lower + 1.2 * casing - 1.05 * pinch
    d += (
        1.4 * np.exp(-(((at_waist - 1.85) / 0.78) ** 2))
        + 0.61 * np.cos(74 * angle + 0.32 * y * 0.04 + 1.6 * np.sin(11 * a))
    ) * casing
    d += 0.79 * np.exp(-(((opening - 2) / 1.65) ** 2))
    # Low-amplitude wrinkles follow the tension between gathers and seams.
    grain = 0.9 * np.sin(3.1 * angle + 0.059 * z) + 0.63 * np.sin(x * 0.11 - 0.073 * y)
    line = 0.25 * y + grain + 1.9 * np.sin(6 * angle + 0.02 * y)
    flicks = np.exp(-(np.sin(0.5 * line) ** 2) * 8.0) * np.maximum(
        0.0, np.sin(0.062 * x - 0.012 * y)
    )
    puckers = (
        0.36 * np.sin(53 * angle + 0.076 * y + 2.1 * grain)
        + 0.27 * np.sin(31 * a - 0.05 * y + 1.3 * grain)
        + 0.75 * flicks
    )
    # Fine pressure creases die away at the pressed returns. Their wavelength
    # follows the cut, so the laundering marks move with this piece.
    s, t = st.transpose(2, 0, 1)
    bias = 0.54 * np.sin(0.086 * s + 0.027 * t) + 0.35 * np.cos(0.137 * t - 0.061 * s)
    beat = np.sin(0.34 * t + 0.047 * s + bias + 1.12 * np.sin(0.024 * s + 0.031 * t))
    slack = 0.5 + 0.45 * np.sin(0.029 * s - 0.06 * t + grain)
    crimp = (
        0.66 * beat * slack
        + 0.46 * np.sin(0.28 * s + 0.054 * t + 2 * bias)
        + 0.85 * np.exp(-7 * (beat + 0.25) ** 2) * np.cos(0.087 * s + 0.042 * t)
    )
    d += (1.04 * puckers + 0.58 * crimp) * (1 - 0.76 * casing) * (1 - 0.68 * lower)
    d += 0.24 * np.cos(0.54 * s + 0.14 * t + 2 * bias) * lower
    if len(piece.nodes) > RISE + 1:
        fold = u - WIDTH / 2
        d += 0.94 * np.exp(-(((fold - 0.47) / 0.56) ** 2)) - 0.41 * np.exp(
            -(((fold + 0.36) / 0.39) ** 2)
        )
        d += casing * (
            0.86 * np.sin(0.36 * s + 0.16 * t + bias) + 0.69 * np.cos(0.24 * s + 1.3 * grain)
        )
        d += 0.32 * np.cos(95 * a + 2.1 * np.sin(9 * angle)) * ramp(v, 33.0, 57.0)
    # Adjacent panels must agree to the last bit on the sewn edges. Fade
    # fine displacement to zero there, leaving the draped fold continuous.
    seam = np.minimum(u, piece.nodes.shape[1] - 1 - u)
    fade = ramp(seam, 0.0, 1.2)
    if len(piece.nodes) == RISE + 1:
        fade *= ramp(v, RISE, RISE - 1.0)
    # Give the casing and hem a small irregular return. Keep shared nodes fixed.
    ruffle = 0.86 * np.sin(0.31 * s + 0.041 * t) + 0.62 * np.cos(0.51 * s + 0.28 * bias)
    smooth = _strip(g, piece.reverse)
    d *= 1 - 0.29 * ramp(opening, 8.0, 0.5)
    offset = smooth * (d * fade * side)[..., None]
    offset[..., 1] += fade * side * ruffle * (lower * 0.33 + casing * 0.92)
    g = _press(g, offset, smooth, refine_grid(piece.reference, n), piece.reverse)
    normal = _strip(g, piece.reverse)
    dye = (
        1
        + 0.019 * np.sin(12 * a + np.sin(y * 0.058))
        + 0.014 * np.sin(19 * angle - 0.069 * y)
        + 0.028 * crimp
        + 0.018 * bias
        - 0.26 * pinch
        - 0.104 * lower
        - 0.097 * casing
    )
    if len(piece.nodes) > RISE + 1:
        dye *= (
            1.0
            - 0.22 * np.exp(-(((fold + 0.22) / 0.43) ** 2))
            + 0.056 * np.exp(-(((fold - 0.51) / 0.5) ** 2))
        )
    colour = np.array([0.621, 0.468, 0.345]) * dye[..., None]
    return g, normal, colour, st


def _fabric(piece, points, n):
    from .panels import triangles

    g, normal, colour, st = _fine(piece, points, n)
    grid = np.arange(np.prod(g.shape[:2])).reshape(g.shape[:2])
    faces = triangles(grid, piece.reverse)
    chart = np.moveaxis(np.indices(grid.shape), 0, -1)
    yield (
        cloth(
            g.reshape(-1, 3), normal.reshape(-1, 3), colour.reshape(-1, 3), faces, st.reshape(-1, 2)
        ),
        chart,
    )
    trim = [0.51, 0.358, 0.237]
    seed = 623 if piece.reverse else 714
    # Running thread follows the sewn grid. Keep needle holes on the
    # face of each turned edge, clear of the joined inner seam.
    if len(piece.nodes) > RISE + 1:
        for h in (round(2.45 * n), -1 - round(3.82 * n)):
            yield running(g[h, 2:-2], normal[h, 2:-2], trim, seed=seed + h, chart=chart[h, 2:-2])
        j = round((WIDTH / 2 + 0.44) * n)
        yield running(
            g[3 * n : -4 * n, j],
            normal[3 * n : -4 * n, j],
            trim,
            seed=seed,
            chart=chart[3 * n : -4 * n, j],
        )
    for k in [0, -1] if len(piece.nodes) > RISE + 1 else [0]:
        # Real edge thickness, including the dark turn visible looking up a cuff.
        sign = 1 if k == 0 else -1
        edge, inward = g[k], unit(g[k + sign] - g[k])
        layers = [(0.0, 0.0), (0.62, -0.46), (1.35, -0.56), (1.86, 0.08), (2.0, 2.35)]
        rim = np.array([edge - normal[k] * d + inward * t for d, t in layers])
        indices = np.arange(np.prod(rim.shape[:2])).reshape(rim.shape[:2])
        reverse = piece.reverse != (k == 0)
        faces = triangles(indices, reverse)
        yield (
            cloth(
                rim.reshape(-1, 3),
                _strip(rim, reverse).reshape(-1, 3),
                [0.507, 0.446, 0.345],
                faces,
                roughness=0.83,
            ),
            np.tile(chart[k], (len(layers), 1)),
        )


def pieces(liner, subdivisions=3, loose=1.0):
    pattern = cut(liner)
    points = drape(pattern, loose=loose)
    for piece in pattern.cloth:
        for draw, _ in _fabric(piece, points, subdivisions):
            yield draw
    yield from tie(pattern, points)


def simulated(pattern, points, subdivisions, loose=1.0):
    from .weave import Weave

    _, _, mass, _, _, hem = _ease(pattern, loose)
    # Keep the hip seam and the inner return registered. Give the outer
    # panel extra freedom toward the bottom edge of the garment.
    contact = np.sum((points - pattern.base) * pattern.normal, axis=1)
    travel = mass * (7 + 18 * (1 - ramp(hem, 0.0, 3.5))) * (0.35 + 0.65 * loose)
    clearance = np.minimum(travel, np.maximum(0.0, contact - 4.4) * 0.28)
    weave = Weave(pattern, points, travel, clearance, joins=(RISE,))

    def layers():
        for i, piece in enumerate(pattern.cloth):
            yield from weave.panel(i, _fabric(piece, points, subdivisions), subdivisions)
        yield from weave.fixed(tie(pattern, points))

    return weave, layers()


def make(folder, liner, name="short-linen", *, dynamic=False, loose=1.0):
    from mesh import write_item

    from .textile import linen

    if dynamic:
        pattern = cut(liner)
        weave, layers = simulated(pattern, drape(pattern, loose=loose), 3, loose)
        item = write_item(folder, "braies", name, layers)
        weave.write(folder / (name + ".cloth"), item["vertices"])
        item["fabric"] = "linen"
    else:
        item = write_item(folder, "braies", name, pieces(liner, loose=loose))
    linen(folder / (name + ".maps"))
    item["surface"] = True
    return item
