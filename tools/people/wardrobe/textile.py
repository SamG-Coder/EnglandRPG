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


def wool(target, seed=853, *, coarse=False, dye=BLUE):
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
    colour = shade[..., None] * reflect(dye if coarse else FLEECE, view[..., None] ** 1.3)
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


# Silk of two colours. The ground is a satin whose long floats lie side by side
# and shine. The figure is bound more often, so it is paler and duller.
SILK_GROUND = np.array([0.190, 0.0085, 0.0180])
SILK_FIGURE = np.array([0.360, 0.205, 0.066])


def figure():
    """The drawing on the silk, from 0 on the ground to 1 on the figure. Two
    birds and a palmette take turns inside a net of pointed ovals."""
    t = (np.arange(SIDE) + 0.5) / SIDE
    x, y = np.meshgrid(t, t)
    soft = 1.4 / SIDE
    net = np.cos(2 * np.pi * x) + np.cos(2 * np.pi * y) + 0.22 * np.cos(4 * np.pi * y) - 0.22
    # Divided by its slope this is the distance from the line where it is zero.
    slope = np.hypot(np.sin(2 * np.pi * x), np.sin(2 * np.pi * y) + 0.44 * np.sin(4 * np.pi * y))
    away = np.abs(net) / (2 * np.pi * np.maximum(slope, 0.35))
    ink = smooth(0.5 + (0.013 - away) / (2 * soft))
    ink = np.maximum(ink, smooth(0.5 + (0.0045 - np.abs(away - 0.032)) / (2 * soft)))

    def near(centre, size, up):
        u, v = ((k - centre + 0.5) % 1.0 - 0.5 for k in (x, y))
        return u / size, v / size + up

    def oval(u, v, at, size, angle):
        c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
        p, q = u - at[0], v - at[1]
        r = np.hypot((c * p + s * q) / size[0], (c * q - s * p) / size[1])
        return smooth(0.5 + (1.0 - r) * min(size) / (1.3 * soft))

    u, v = near(0.0, 1.32, 0.012)
    leaf = np.zeros_like(u)
    for angle, long in ((90, 0.115), (52, 0.105), (128, 0.105), (14, 0.090), (166, 0.090)):
        way = np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))])
        at = np.array([0.0, -0.035]) + way * (long + 0.022)
        leaf = np.maximum(leaf, oval(u, v, at, (long, 0.026), angle))
        leaf = leaf * (1.0 - oval(u, v, at, (0.62 * long, 0.0055), angle))
    for side in (-1, 1):
        leaf = np.maximum(leaf, oval(side * u, v, (0.052, -0.125), (0.062, 0.017), -34))
    leaf = np.maximum(leaf, oval(u, v, (0.0, -0.115), (0.075, 0.0085), 90))
    leaf = np.maximum(leaf, oval(u, v, (0.0, -0.035), (0.019, 0.019), 0))
    u, v = near(0.5, 1.72, 0.012)
    bird = np.zeros_like(u)
    for side in (-1, 1):
        w = side * u
        one = oval(w, v, (0.098, -0.012), (0.076, 0.043), 128)
        one = np.maximum(one, oval(w, v, (0.057, 0.066), (0.052, 0.0205), 107))
        one = np.maximum(one, oval(w, v, (0.046, 0.120), (0.0240, 0.0210), 0))
        one = np.maximum(one, oval(w, v, (0.022, 0.121), (0.015, 0.0055), 8))
        one = np.maximum(one, oval(w, v, (0.146, -0.092), (0.066, 0.0215), 121))
        one = np.maximum(one, oval(w, v, (0.082, -0.080), (0.036, 0.0045), 95))
        one = one * (1.0 - oval(w, v, (0.108, -0.006), (0.050, 0.0050), 124))
        one = one * (1.0 - oval(w, v, (0.120, -0.020), (0.040, 0.0040), 120))
        one = one * (1.0 - oval(w, v, (0.044, 0.126), (0.0042, 0.0042), 0))
        bird = np.maximum(bird, one)
    bird = np.maximum(bird, oval(u, v, (0.0, -0.02), (0.150, 0.0060), 90))
    return np.clip(np.maximum(ink, np.maximum(leaf, bird)), 0.0, 1.0).astype("f")


def silk(target, seed=1364):
    """A figured silk, 40 warps to the centimetre, bound by fine wefts.

    The drawing is ours in the manner of the time, see docs/history/ranks.md."""
    tile = Tile(seed, SIDE, REPEAT)
    ink = figure()
    x, y = np.meshgrid(tile.positions(), tile.positions())
    # Threads of 0.25 mm run down the ground. The figure lies across them.
    warp = 0.5 + 0.5 * np.cos(2 * np.pi * 360 * x)
    weft = 0.5 + 0.5 * np.cos(2 * np.pi * (300 * y + 60 * x))
    streak = tile.noise((9.0, 0.16), np.pi / 2)
    cross = tile.noise((3.0, 0.20), 0.0)
    height = 0.010 * warp + 0.006 * streak
    height = height + ink * (0.050 + 0.018 * weft + 0.006 * cross - height)
    height = tile.blur(height.astype("f"), 0.05)
    shade = 1.0 + 0.05 * streak + 0.05 * (warp - 0.5)
    pale = 0.94 + 0.10 * (weft - 0.5) + 0.05 * cross
    colour = SILK_GROUND * (shade * (1.0 - ink))[..., None] + SILK_FIGURE * (pale * ink)[..., None]
    rough = 0.44 + 0.02 * streak + ink * 0.12
    write(target, height, colour.astype("f"), rough, tile.texel)
