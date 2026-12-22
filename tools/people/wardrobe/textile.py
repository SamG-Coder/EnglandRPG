"""Metric linen tabby and wool twill. The material moves in pattern space."""

import numpy as np
from exterior import LOCAL_MAP, village
from mesh import vertex

from .swatch import Tile, halve, level, reflect, smooth, write

# A small material repeat at real yarn scale. Broad dye and handling variation
# belong to the piece, not the repeat. Seven samples across a linen thread.
REPEAT = 89.6
SIDE = 1024
# The shirt draws its cloth this much finer than the shared repeat.
LINEN = 1.17
# Linear colours the light bounces between inside each cloth, and the mean
# response of each approved swatch. New relief must not change either dye.
FLAX = np.array([0.541, 0.403, 0.264])
BLUE = np.array([0.031, 0.058, 0.096])
FLEECE = np.array([0.120, 0.090, 0.067])
MEAN_LINEN, MEAN_COTE, MEAN_HOSE = 0.6372, 0.6973, 0.6830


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


def linen(target, seed=1368):
    """Hand-spun flax tabby, 20 warps by 16 wefts to the centimetre as worn.

    York 1445 (Archaeology of York 17/5) counts 20 x 12 in the same weave.
    A washed shirt closes most of the gaps, but never all of them.
    """
    tile = Tile(seed, 2 * SIDE, REPEAT / LINEN)
    warp, weft = np.indices((154, 122))
    over = np.where((warp + weft) % 2, -1.0, 1.0).astype("f")
    a, _, ta = tile.yarns(over, half=0.46, thick=0.105, crimp=0.08, uneven=1.0, slub=0.5, lots=0.02)
    b, _, tb = tile.yarns(
        -over.T, half=0.47, thick=0.115, crimp=0.08, uneven=1.25, slub=0.7, lots=0.025
    )
    b, tb = b.T, tb.T
    face, nearest = a > b, np.maximum(a, b)
    height = np.maximum(nearest, -0.20)
    # The fibres lie almost along each yarn, turned a little by spinning.
    size, twist = (0.9, 0.03), 0.24
    fibre = np.where(face, tile.noise(size, np.pi / 2 + twist), tile.noise(size, twist))
    loose, _ = tile.strands(2600, 3.2, 1.3)
    loose = np.clip(1.6 * loose, 0.0, 1.0)
    height += 0.0045 * fibre + 0.018 * loose
    # A hole shows the dark inside of the shirt.
    hole = nearest < -5.0
    view = np.where(hole, 0.30, tile.openness(height, (0.10, 0.55), (0.25, 0.55), (0.6, 0.35)))
    shade = 1.0 + np.where(face, ta, tb) + 0.055 * fibre + 0.06 * loose
    shade = np.where(hole, 0.75, shade)
    rough = 0.90 - 0.17 * smooth((height - 0.02) / 0.15) + 0.01 * fibre
    height, view, shade, rough = map(halve, (height, view, shade, rough))
    colour = shade[..., None] * reflect(FLAX, view[..., None])
    # Many washes have pressed the round yarns flat.
    height = 0.7 * height
    write(target, height, level(colour, MEAN_LINEN, SIDE, SIDE / 18.0), rough, 2.0 * tile.texel)


def wool(target, seed=853, *, coarse=False):
    """Carded wool. A fulled 2/1 twill for the cote, a barer 2/2 for the hose.

    Bedern textile 14588 (Archaeology of York 17/15) has 15 x 10 yarns to
    the centimetre. The face is drawn from separate fibres, laid down in
    turn. Fulling hides most of the weave and gathers them into tufts.
    """
    tile = Tile(seed, SIDE, REPEAT)
    counts, repeat = ((135, 90), 3) if coarse else ((96, 88), 4)
    warp, weft = np.indices(counts)
    over = np.where((warp - weft) % repeat < 2, 1.0, -1.0).astype("f")
    shape = dict(half=0.60, crimp=0.11, uneven=1.1, lots=0.03)
    a, _, ta = tile.yarns(over, thick=0.15, **shape)
    b, _, tb = tile.yarns(-over.T, thick=0.16, **shape)
    b, tb = b.T, tb.T
    height = np.maximum(np.maximum(a, b), -0.25)
    shade = 1.0 + tile.blur(np.where(a > b, ta, tb), 0.12)
    felt = tile.blur(height, 0.23 if coarse else 0.10)
    height = felt if coarse else 0.4 * height + 0.6 * felt
    view = tile.openness(height, (0.12, 0.5), (0.3, 0.6), (0.7, 0.4))
    pale = np.zeros_like(height)
    layers = 8 if coarse else 6
    for k in range(layers):
        # The lowest fibres still run with the yarn, the last ones anywhere.
        rise = k / (layers - 1)
        angle = (k % 2) * np.pi / 2 if rise < 0.55 else None

        def tone(rng, n):
            return 0.20 * rng.standard_normal(n) + 2.0 * (rng.random(n) < 0.02)

        cover, value = tile.strands(
            4200 if coarse else 2600, 2.2, 1.0 + 0.9 * rise, angle, 0.4 + 0.6 * rise, tone
        )
        cover = 0.66 * np.clip(1.5 * cover, 0.0, 1.0)
        # A few undyed or kempy hairs stay visibly paler than the rest.
        hair = np.clip(value - 0.8, 0.0, 1.0)
        shade += cover * (0.88 + 0.30 * rise + np.minimum(value, 0.6) - shade)
        pale += cover * (hair - pale)
        view += cover * (1.0 - view) * (0.35 + 0.6 * rise)
        height += 0.030 * cover
    tuft = tile.noise(0.15) + 0.8 * tile.noise(0.40)
    # Fulling and wear gather them again into clumps of a few millimetres.
    clump = tile.noise(0.9) + 0.9 * tile.noise(2.2) + 0.6 * tile.noise(5.0)
    shade *= 1.0 + (0.075 if coarse else 0.045) * tuft + (0.060 if coarse else 0.045) * clump
    height += 0.012 * tuft + (0.022 if coarse else 0.012) * clump
    dye = BLUE if coarse else FLEECE
    colour = shade[..., None] * reflect(dye, view[..., None] ** 1.3)
    colour += pale[..., None] * np.array([0.62, 0.50, 0.38])
    # The loose nap over the cloth follows its roughness, see fabric.glsl.
    rough = 0.95 if coarse else 0.90
    rough = rough - 0.06 * smooth(0.5 + 3.0 * (height - height.mean()))
    mean = MEAN_COTE if coarse else MEAN_HOSE
    write(target, height, level(colour, mean, SIDE, SIDE / 18.0), rough, tile.texel)


def cloth(points, normals, colour, faces, st=None, gloss=0.028, roughness=1.0):
    # Source coordinates in mm. Both skin and wardrobe share the same bind frame.
    v = vertex(village(points * 0.001), village(normals), colour, roughness, gloss)
    if st is not None:
        v[:, 12:14] = st / REPEAT
        v[:, 14] = LOCAL_MAP
    return "cloth", v, faces
