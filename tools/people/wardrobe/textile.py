"""Metric linen tabby and wool twill. The material moves in pattern space."""

import struct

import numpy as np
from exterior import LOCAL_MAP, village
from mesh import unit, vertex
from scipy.ndimage import gaussian_filter

# A small material repeat at real yarn scale. Broad dye and handling variation
# belong to the piece, not the repeat. Four samples across a typical thread.
REPEAT = 89.6


def grain(uv, scale):
    """Follow slight changes of yarn direction across the full pattern."""
    u, v = np.moveaxis(uv, -1, 0)
    # The offsets accumulate over many yarns. Keep the change in local
    # thread spacing small enough for undistorted collars and cuffs.
    du = 1.3 * np.sin(0.043 * v + 0.018 * u) + 2.7 * np.sin(0.016 * u - 0.012 * v)
    dv = 1.6 * np.sin(0.026 * u - 0.015 * v) + 2.2 * np.cos(0.012 * u + 0.008 * v)
    return (uv + np.stack((du, dv), -1)) * scale


def handled(p, uv, ends, seams, detail):
    """Uneven yarn lots and narrow rubbed areas on turned edges."""
    u, v = np.moveaxis(uv, -1, 0)
    pale = 0.026 * np.sin(0.079 * u + 0.43 * np.sin(0.012 * v))
    pale += 0.017 * np.sin(0.067 * v - 0.015 * u) + 0.023 * np.cos(0.018 * u - 0.019 * v)
    worn = np.zeros_like(u)
    for row in ends:
        d = np.linalg.norm(p - p[row], axis=2)
        worn += 0.108 * np.exp(-d / 8.0)
        if row == 0:
            # The return is caught by hand stitches just above the hem.
            line = p[2 * detail]
            seam = np.linalg.norm(p - line, axis=2)
            worn -= 0.22 * np.exp(-((seam / 3.4) ** 2))
    for col in seams:
        d = np.linalg.norm(p - p[:, col * detail, None], axis=2)
        worn -= 0.094 * np.exp(-((d / 3.2) ** 2))
    dust = np.clip((778.0 - p[:, :, 1]) / 168.0, 0.0, 1.0)
    return 1.0 + pale + worn - 0.15 * dust


def _thread(rng, x, y, count):
    # Narrow warp and weft lanes never change yarn identity. A hand-spun
    # slub has a finite length, so the broad lines don't form graph paper.
    t = y * (2 * np.pi)
    cycle = count * x + 0.12 * np.sin(4 * t) + 0.054 * np.sin(11 * t + 18 * np.pi * x)
    i = np.floor(cycle).astype(int) % count
    a, b, c, d, e = np.moveaxis(rng.normal(size=(count, 5)).clip(-2.35, 2.35)[i], -1, 0)
    slub = (
        np.exp(-38 * (1 - np.cos(t - 3 * a))) + 0.46 * np.maximum(0, np.cos(7 * t + e) - 0.82) * 5.0
    )
    radius = 0.48 + 0.052 * b + 0.14 * slub
    u = (cycle % 1 - 0.5) / radius
    arc = np.sqrt(np.maximum(0.0, 1 - u**2))
    fade = 0.5 + 0.5 * np.sin(3 * t + d)
    spun = 0.032 * np.sin(46 * t + 3 * e + u)
    pale = np.maximum(a - 1.1, 0.0) * np.exp(-1.7 * (1.0 - np.cos(2 * t + 3 * c)))
    tint = 1 + 0.103 * c * (0.3 + 0.94 * fade) + 0.21 * slub + 0.43 * pale + spun
    return i, arc * (1 + 0.36 * slub + 0.08 * d), tint


def _crimp(rng, u, v):
    """Low creases and uneven beating in the fabric plane. Repeat continuously."""
    w = u * 2 * np.pi
    h = v * 2 * np.pi
    field = 0.0
    for k in range(18):
        phase = rng.uniform(0.0, 2 * np.pi)
        x, y = (w, h) if k % 2 else (h, w)
        grain = rng.integers(3, 14) * x + rng.integers(-2, 3) * y
        wave = grain + phase + 0.46 * np.sin(y + 2 * phase) + 0.26 * np.sin(2 * x + 3 * y)
        field += np.sin(wave) * rng.uniform(0.12, 0.31)
    return field


def _crossing(x, y, warp, weft):
    """Round the transition between visible yarns so diagonals stay soft."""
    t = np.clip(0.5 + 1.35 * (x - y), 0.0, 1.0)
    return weft + t * t * (3.0 - 2.0 * t) * (warp - weft)


def _nap(rng, shape, width, length, slope):
    """Small, overlapping fibre bundles along the twill. Tile in both axes."""
    field = gaussian_filter(rng.normal(size=shape), width, mode="wrap")
    # Follow a warp rib for part of its length, then break up its direction.
    fleece = np.zeros_like(field)
    for i in range(-length, length + 1):
        fleece += np.roll(field, (i, round(i * slope)), axis=(0, 1))
    return (fleece - fleece.mean()) / fleece.std()


def linen(target, seed=1368):
    """Write Village V01 linear-response swatch, not prelit fibres."""
    side = 512
    rng = np.random.default_rng(seed)
    v, u = (np.mgrid[:side, :side] + 0.5) / side
    i, warp, a = _thread(rng, u, v, 124)
    j, weft, b = _thread(rng, v, u, 112)
    over = (i + j) % 2 == 0
    x, y = warp + 0.32 * over, weft + 0.32 * ~over
    crimp = _crimp(rng, u, v)
    h = 0.103 * np.maximum(x, y) + 0.053 * crimp + rng.normal(0.0, 0.006, size=u.shape)
    # Flax catches the light in short slubs, not long bright grid lines.
    yarn = _crossing(x, y, a, b)
    slub = _nap(rng, u.shape, 1.3, 8, 0.0)
    slub += 0.81 * _nap(rng, u.shape, 1.42, 10, 0.0).T
    h += 0.036 * slub
    albedo = (0.23 + 0.77 * yarn) * (0.56 + 0.37 * np.minimum(warp + weft, 1.0))
    albedo *= 1.0 + 0.047 * crimp + 0.087 * slub + rng.normal(0.0, 0.038, size=u.shape)
    rough = np.clip(0.94 - 0.13 * np.maximum(warp, weft) - 0.04 * crimp, 0.58, 0.96)
    _swatch(target, h, albedo, rough)


def wool(target, seed=853, *, coarse=False):
    """A slightly matted 2/1 face on the cote, finer 2/2 twill on the hose."""
    rng = np.random.default_rng(seed)
    side = 512
    v, u = (np.mgrid[:side, :side] + 0.5) / side
    # Bedern textile 14588 (Archaeology of York 17/15) has 15 x 10 yarns
    # per cm. Round each axis to a whole number of weave repeats.
    warp_count, weft_count, repeat = (135, 90, 3) if coarse else (96, 88, 4)
    i, warp, a = _thread(rng, u, v, warp_count)
    j, weft, b = _thread(rng, v, u, weft_count)
    over = (i - j) % repeat < 2
    x, y = warp + 0.56 * over, weft + 0.56 * (~over)
    crimp = _crimp(rng, u, v)
    direction = weft_count / warp_count
    nap = _nap(rng, u.shape, 0.94, 4, direction)
    fleck = _nap(rng, u.shape, 2.55, 9, direction)
    raised = np.maximum(x, y)
    yarn = _crossing(x, y, a, b)
    h = 0.075 * raised + 0.041 * crimp + 0.036 * nap
    albedo = 0.96 + 0.48 * (yarn - 1.0) + 0.12 * (raised - 1.1)
    albedo += 0.017 * crimp + 0.065 * nap + 0.031 * fleck
    if coarse:
        # A mottled, lightly fulled surface still carries the underlying rib.
        h += 0.032 * raised + 0.033 * fleck
        albedo += 0.090 * (raised - 1.1) + 0.023 * nap + 0.031 * fleck
    rough = np.clip(0.91 - 0.038 * raised - 0.028 * crimp + 0.028 * nap, 0.68, 0.99)
    _swatch(target, h, albedo, rough)


def _swatch(target, h, albedo, roughness):
    side = len(h)
    slope = [(np.roll(h, 1, k) - np.roll(h, -1, k)) * side / (2 * REPEAT) for k in (1, 0)]
    normal = unit(np.stack([*slope, np.ones_like(h)], axis=-1))
    # Leave room in the swatch for pale slubs. Item tints are linear RGB.
    paint = np.clip(albedo * 0.674, 0.045, 1)
    paint = np.rint(255 * (1.055 * paint ** (1 / 2.4) - 0.055))
    planes = np.full((3, side, side, 4), 255, np.uint8)
    planes[0, :, :, :3] = paint[:, :, None]
    planes[1, :, :, :3] = np.rint(127.5 * (1 + normal))
    planes[2, :, :, 1] = np.rint(255 * roughness)
    planes[2, :, :, 2] = 0
    with target.open("wb") as f:
        f.write(struct.pack("<2I", side, side))
        planes.tofile(f)


def cloth(points, normals, colour, faces, st=None, gloss=0.028, roughness=1.0):
    # Source coordinates in mm. Both skin and wardrobe share the same bind frame.
    v = vertex(village(points * 0.001), village(normals), colour, roughness, gloss)
    if st is not None:
        v[:, 12:14] = st / REPEAT
        v[:, 14] = LOCAL_MAP
    return "cloth", v, faces
