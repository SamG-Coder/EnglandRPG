"""A collarless linen shirt over the short braies and individual hose."""

import numpy as np
from mesh import write_item

from . import cut, girdle, hang, sewn, textile
from . import wear as marks
from .fit import studio
from .motion import Motion, looseness
from .sewn import DETAIL, Panel, Surface

DYE = np.array([0.541, 0.403, 0.264])
THICKNESS = 1.5
ON = 2.4  # nearest that a crease comes to the body
NAME = "linen-shirt"
BELTED = "belted-shirt"
BLOUSE = 70.0  # so much of it he pulls up over a belt, for a raised arm


def pit(delta):
    """The armhole is small. Its lowest point hangs a finger below his own."""
    return 1228.0 + 0.75 * delta


def shape(h):
    """Roomy in the body, narrow at the wrist and a little long in the arm.

    The seam of the sleeve lies out on the arm and its head is low. That leaves
    more cloth below the arm, where he needs it when he lifts it."""
    return cut.Cut(
        chest=328.0,
        waist=326.0,
        hem=365.0,
        flare=225.0,
        length=595.0 + 0.37 * h,
        arm=549.0 + 0.48 * h,
        bicep=400.0,
        cuff=198.0,
        neck=88.0,
        scoop=157.0,
        nape=32.0,
        slit=50.0,
        front=329.0,
        back=355.0,
        slope=90.0,
        shoulder=296.0,
    )


def crushed(surface, name, h):
    """Where linen creases on a man who works in it, and which way.

    The cloth is pressed together inside the elbow, across the lap, in the
    small of the back and under the arm."""
    p = surface.point[name]
    front = 0.5 - 0.5 * surface.normal[name][..., 1]
    if name in cut.SLEEVES:
        pressed = front * np.exp(-(((p[..., 2] - 1111.0 - 0.674 * h) / 80.0) ** 2))
    else:
        lap = front * np.exp(-(((p[..., 2] - 925.0 - 0.5 * h) / 75.0) ** 2))
        back = (1.0 - front) * np.exp(-(((p[..., 2] - 1075.0 - 0.6 * h) / 70.0) ** 2))
        arm = np.exp(-(((p[..., 2] - pit(h)) / 60.0) ** 2) - ((np.abs(p[..., 0]) - 190.0) / 70.0) ** 2)
        pressed = np.maximum(np.maximum(lap, back), arm)
    return 0.55 + 2.2 * pressed, 0.0, 1.5 - 1.1 * pressed


def fit(man, waist=None):
    """The same shirt hangs loose, or is gathered under a belt at a height."""
    wear = hang.Wear(
        cloth=hang.LINEN,
        gap=3.0,
        slit=26.0,
        creases=(480, 850),
        sharp=(34.0, 80.0),
        span=(40.0, 170.0),
        crease=(36.0, 50.0),
        seed=5,
        firm=4.0,
    )
    cloth = shape(man.h)
    if waist is None:
        depth = cloth.flare
        folds = hang.Folds(man, pit(man.h) - depth, wear.gap, wear.seed)
    else:
        depth = pit(man.h) - waist + BLOUSE
        folds = hang.Belt(man, waist, 0.5 * girdle.WIDTH, wear.gap, wear.seed)
    fine, drape = hang.hang(cloth, man, wear, pit(man.h), folds, depth)
    surface = Surface(fine, drape.grids())
    height = sewn.tailoring(surface, 34, pucker=0.42, fold=0.62)
    for name, extra in sewn.crumple(surface, 298, 0.9, 60.0).items():
        height[name] += extra
    for name, extra in sewn.creases(surface, 1367, 2.6, lambda s, n: crushed(s, n, man.h)).items():
        # Cloth that lies on the body can only rise.
        room = np.maximum(man.over(surface.point[name]) - ON, 0.0)
        height[name] += np.maximum(extra, -room)
    surface.raise_by(surface.even(height))
    surface.ease(sewn.alone)
    return surface, wear


def linen(panel, *, rub=True):
    """Yarn colour and grain on one panel. Hems and seams are rubbed pale."""
    grain = textile.grain(panel.flat, 1.17)
    ends = (0,) if panel.name not in cut.YOKES and rub else ()
    tint = textile.handled(studio(panel.point), panel.flat, ends, (), DETAIL)
    return DYE * tint[..., None], grain


def stitches(panel, dye, *, hem=True, neck=True, pitch=4.2, radius=0.31):
    """Running stitches beside each felled seam, on the hems and the band."""
    for k, (name, side, felled) in enumerate(sewn.SEAMS):
        if name == panel.name and felled:
            line = panel.line(side, sewn.FELL - 1.0)
            yield from panel.thread(line, dye * 1.08, pitch, radius, 298 + k)
    if hem and panel.name not in cut.YOKES:
        yield from panel.thread(panel.line("bottom", sewn.TURN - 1.6), dye * 1.11, pitch, radius, 34)
    if neck and panel.name in cut.YOKES:
        yield from panel.thread(panel.band(sewn.BAND - 1.4), dye * 1.19, 3.3, radius, 19)


def edges(panel, dye, grain, thickness=THICKNESS):
    """The turned hem, cuff or neck band of one piece."""
    if panel.name in cut.YOKES:
        span = slice(sewn.opened(panel.name, panel.surface.layout), None)
        side = sewn.OPENING[panel.name]
        yield from panel.hem(dye, grain, thickness, side=side, span=span, depth=sewn.BAND)
    else:
        yield from panel.hem(dye, grain, thickness)


def worn(parts, name, h, mark=marks.shirt):
    """Marks of wear on one piece. The cut knows which ones are sleeves."""
    return marks.marked(parts, mark, h, float(name in cut.SLEEVES))


def sew(surface, motion, h):
    def piece(name):
        panel = Panel(surface, motion, name)
        colour, grain = linen(panel)
        yield from panel.face(colour, grain)
        yield from edges(panel, DYE, grain)
        yield from stitches(panel, DYE)

    for name in cut.NAMES:
        yield from worn(piece(name), name, h)


def make(folder, man, waist=None):
    """Return the shirt and its surface."""
    name = NAME if waist is None else BELTED
    surface, wear = fit(man, waist)
    motion = Motion(surface, man, looseness(surface, man, waist=waist), wear.gap + 1.0)
    item = write_item(folder, "shirt", name, sew(surface, motion, man.h))
    motion.write(folder / (name + ".cloth"), item["vertices"], cloth=wear.cloth, slit=wear.slit)
    return dict(item, fabric="linen", swatch="short-linen"), surface
