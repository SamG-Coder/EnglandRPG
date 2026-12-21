"""A repeatable, metric plain weave. The material moves in pattern space."""

import struct

import numpy as np
from exterior import LOCAL_MAP, village
from mesh import unit, vertex

# A small material repeat at real yarn scale. Broad dye and handling variation
# belong to the piece, not the repeat. Four samples across a typical thread.
REPEAT = 89.6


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
    albedo = np.where(x > y, a, b) * (0.56 + 0.37 * np.minimum(warp + weft, 1.0))
    albedo *= 1.0 + 0.054 * crimp + rng.normal(0.0, 0.052, size=u.shape)
    rough = np.clip(0.94 - 0.13 * np.maximum(warp, weft) - 0.04 * crimp, 0.58, 0.96)
    _swatch(target, h, albedo, rough)


def wool(target, seed=853):
    """Soft 2/2 twill with a broken nap over the alternating diagonal ribs."""
    rng = np.random.default_rng(seed)
    side = 512
    v, u = (np.mgrid[:side, :side] + 0.5) / side
    i, warp, a = _thread(rng, u, v, 96)
    j, weft, b = _thread(rng, v, u, 88)
    over = (i - j) % 4 < 2
    x, y = warp + 0.56 * over, weft + 0.56 * (~over)
    crimp = _crimp(rng, u, v)
    nap = np.zeros_like(u)
    for axis in (0, 1):
        fibre = rng.normal(size=u.shape)
        nap += sum(np.roll(fibre, k, axis) for k in range(-2, 3)) * 0.32
    raised = np.maximum(x, y)
    h = 0.072 * raised + 0.025 * crimp + 0.026 * nap
    yarn = np.where(x > y, a, b)
    albedo = 0.96 + 0.46 * (yarn - 1.0) + 0.12 * (raised - 1.1) + 0.017 * crimp + 0.065 * nap
    rough = np.clip(0.9 - 0.037 * raised - 0.045 * crimp + 0.032 * nap, 0.68, 0.99)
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
