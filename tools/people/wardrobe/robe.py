"""Long gowns of men: that of a merchant to the calf, with fur at its edges, and
the habit of a grey friar down to the ankle.

The merchant wears his gown over a shirt, as a cote is worn, and both hang as
one cloth. The habit is a single wide layer, because a friar went without
linen. Both are cut like the cote, only wider and longer, and open from the
waist in the same gores. What is known about them stands in
docs/history/ranks.md. Lengths are millimetres on the Village axes.
"""

from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
from mesh import write_item

from . import cote, cotehardie, cut, fur, gilt, girdle, hang, sash, sewn, shirt, textile
from . import motion as binding
from . import wear as marks
from .fit import studio
from .motion import Motion
from .panels import ramp
from .sewn import DETAIL, Panel, Surface


@dataclass(frozen=True)
class Kind:
    name: str
    tint: tuple
    hem: float  # over the bare sole
    lined: bool  # with a shirt below it
    seed: int


GOWN = Kind("murrey-gown", (0.080, 0.017, 0.025), 268.0, True, 31)
HABIT = Kind("grey-habit", (0.090, 0.083, 0.073), 118.0, False, 33)
CUFF = 9.0  # so little of the shirt shows at the wrist of a gown
HEM, WRIST, NECK = 44.0, 30.0, 27.0  # width of the fur at each edge
PILE = 4.2  # it stands so much higher than the wool
STUD = 5.6  # radius of a button
PITCH = 43.0  # from one to the next


def coney(flat):
    """The colour of rabbit fur, from skin to skin a little different."""
    row = np.floor(flat[..., 1] / 78.0)
    skin = np.floor(flat[..., 0] / 58.0 + 0.5 * np.mod(row, 2.0))
    lot = 0.5 + 0.5 * np.sin(12.9898 * skin + 78.233 * row)
    x = np.mod(flat[..., 0] / 58.0 + 0.5 * np.mod(row, 2.0), 1.0) - 0.5
    back = np.exp(-((x / 0.22) ** 2))
    grey, brown = np.array([0.150, 0.118, 0.088]), np.array([0.092, 0.062, 0.040])
    base = grey + (brown - grey) * (0.35 + 0.45 * back + 0.2 * lot)[..., None]
    return base


def shape(kind, h):
    drop = cote.pit(h) - cote.level(h)
    blouse = 30.0
    wide = kind is HABIT
    return cut.Cut(
        chest=372.0 if wide else 342.0,
        waist=378.0 if wide else 340.0,
        hem=600.0 if wide else 640.0,
        flare=drop + blouse,
        length=cote.pit(h) - kind.hem + blouse,
        arm=(612.0 if wide else 606.0) + 0.48 * h,
        bicep=500.0 if wide else 452.0,
        cuff=330.0 if wide else 232.0,
        neck=90.0,
        scoop=132.0 if wide else 150.0,
        nape=30.0,
        slit=60.0 if wide else 74.0,
        front=392.0,
        back=406.0,
    )


def fit(kind, man):
    wear = hang.Wear(
        cloth=hang.WOOL,
        gap=5.0 if kind is HABIT else 7.5,
        slit=18.0,
        creases=(130, 190),
        sharp=(13.0, 17.0),
        span=(60.0, 240.0),
        crease=(32.0, 40.0),
        seed=kind.seed,
        firm=12.0,
        cuff=CUFF + 30.0,
        moves=(
            # A long skirt would wind round a wearer who turns.
            (0.22, (0.0, 34.0, 0.0, 0.0), 6.0),
            (0.22, (3.0, 14.0, 0.0, 0.0), 6.0),
            (0.30, (0.0, 0.0, 0.0, 0.0), 4.0),
        ),
        rest=((0.45, 3.0), (0.45, 8.0)),
    )
    folds = hang.Belt(man, cote.level(man.h), 0.5 * girdle.WIDTH, wear.gap, wear.seed)
    fine, drape = hang.hang(shape(kind, man.h), man, wear, cote.pit(man.h), folds)
    return Surface(fine, drape.grids()), wear


def looseness(kind, surface, man):
    """As for a cote, and the longer skirt swings farther below the knee."""
    waist = cote.level(man.h)
    sag = binding.looseness(surface, man, waist=waist, share=0.85)
    for name in cut.NAMES[:2]:
        z = surface.point[name][..., 2]
        sag[name] = np.where(z < 541.0, np.interp(z, [kind.hem, 541.0], [200.0, 140.0]), sag[name])
    return sag


def raised(points, hem, h):
    """Dust and rubbing go by the hem. Those of a cote end at the knee."""
    p = points.copy()
    waist = cote.level(h)
    p[..., 2] = np.interp(p[..., 2], [hem, waist, 2000.0], [541.0 + 0.2 * h, waist, 2000.0])
    return p


def trimmed(surface):
    """Where fur covers the edge of a gown, from nothing to one."""
    mask = {}
    for name in cut.NAMES:
        if name in cut.YOKES:
            d, wide = np.minimum(surface.neck[name], sewn.slit_distance(surface, name)) - cote.COLLAR, NECK
        else:
            d = surface.edge[name]["bottom"] - (CUFF if name in cut.SLEEVES else 0.0)
            wide = WRIST if name in cut.SLEEVES else HEM
        mask[name] = ramp(d, wide + 3.0, wide - 3.0)
    return mask


def furred(panel, mask, rng):
    """The hairs of the edge on one piece."""
    near = panel.take(mask[panel.name])
    if near.max() < 0.5:
        return
    piece = SimpleNamespace(flat=panel.flat, outer=panel.point, inner=panel.point, normal=panel.normal)
    draw, chart = fur.hairs(piece, False, 0.42, rng, near=near, tint=coney)
    rows, cols = np.moveaxis(chart, -1, 0)
    i, j = np.clip(rows, 0, near.shape[0] - 1.001), np.clip(cols, 0, near.shape[1] - 1.001)
    yield panel.emit(draw, sewn.take(panel.chart, np.stack((i, j), -1)))


def buttons(surface, height, motion):
    """Silver buttons from the neck down to the belt."""
    outer = SimpleNamespace(layout=surface.layout, flat=surface.flat, normal=surface.normal)
    outer.point = {n: p + height[n][..., None] * surface.normal[n] for n, p in surface.point.items()}
    spot = cotehardie.middle(outer)
    top = surface.flat["front-left"][surface.layout.slit()[0], 0, 1] - 8.0
    for y in np.arange(top, -shape(GOWN, 0.0).flare + 40.0, -PITCH):
        name, chart, p, n = spot(0.0, y)
        draw = gilt.button(p + 0.5 * n, gilt.frame(n, [0.0, 0.0, 1.0]), STUD)
        draw[1][:, 8:11] = gilt.SILVER
        motion.attach(name, np.broadcast_to(chart, (len(draw[1]), 2)) / DETAIL)
        yield draw


def lined(folder, kind, surface, man, wear, motion):
    """The shirt and the gown over it, both on one hung surface."""
    height, depth, shown = cote.layers(surface, CUFF)
    mask = trimmed(surface)
    height = surface.even({n: k + PILE * mask[n] for n, k in height.items()})
    lining = surface.within(height, depth, shown)

    def under():
        yield from cote.linen(lining, motion, man.h)
        yield from shirt.worn(cote.breast(lining, motion), "front", man.h)

    item = write_item(folder, "shirt", shirt.NAME, under())
    motion.write(folder / (shirt.NAME + ".cloth"), item["vertices"], cloth=wear.cloth, slit=wear.slit)
    yield dict(item, fabric="linen", swatch="short-linen")
    rng = np.random.default_rng(kind.seed)

    def whole():
        for panel in cote.panels(surface, motion, height, CUFF):
            cover = panel.take(mask[panel.name])[..., None]
            yield from shirt.worn(wool(panel, kind, man.h, cover), panel.name, man.h, clean(kind))
            yield from furred(panel, mask, rng)
        yield from buttons(surface, height, motion)

    yield write(folder, kind, whole(), motion, wear, True)


def write(folder, kind, parts, motion, wear, rides):
    item = write_item(folder, "cote", kind.name, parts)
    path = folder / (kind.name + ".cloth")
    motion.write(path, item["vertices"], cloth=wear.cloth, slit=wear.slit, rides=rides)
    swatch = kind.name.replace("gown", "twill").replace("habit", "twill")
    textile.wool(folder / (swatch + ".maps"), seed=1368, coarse=kind is HABIT, dye=np.array(kind.tint))
    return dict(item, fabric="wool", swatch=swatch)


def wool(panel, kind, h, cover=0.0):
    """One piece with its hem and stitches. Fur hides the wool below it."""
    grain = textile.grain(panel.flat, 1.0)
    tint = np.array(kind.tint)
    base = np.broadcast_to(tint, panel.point.shape)
    colour = cote.dye(studio(raised(panel.point, kind.hem, h)), studio(panel.normal), panel.flat, base)
    colour = colour + cover * (0.62 * coney(panel.flat) - colour)
    yield from panel.face(colour, grain)
    yield from shirt.edges(panel, tint, grain, cote.THICKNESS)
    yield from shirt.stitches(panel, tint, hem=not kind.lined, neck=False, pitch=4.6)


def clean(kind):
    """The marks of a cote at the heights of a longer garment. A merchant has
    his gown brushed, a friar sleeps in his habit."""

    def mark(v, h, arm):
        seen = v.copy()
        seen[:, :3] = raised(v[:, :3].astype(float) * 1000.0, kind.hem, h) * 0.001
        (marks.tended(marks.cote, 0.35) if kind.lined else marks.cote)(seen, h, arm)
        v[:, 3:] = seen[:, 3:]

    return mark


def single(folder, kind, surface, man, wear, motion):
    """The habit as one layer of thick wool."""
    height = single_height(surface)

    def whole():
        for name in cut.NAMES:
            panel = Panel(surface, motion, name, None, height[name])
            yield from shirt.worn(wool(panel, kind, man.h), name, man.h, clean(kind))

    yield write(folder, kind, whole(), motion, wear, False)


def single_height(surface):
    height = sewn.tailoring(surface, 57, pucker=0.30, fold=0.85)
    for name, extra in sewn.crumple(surface, 1224, 0.6, 34.0).items():
        height[name] += extra
    return surface.even({n: k * surface.pressed[n] for n, k in height.items()})


def make(folder, man, kind, tied=None):
    """The garment with its belt, then the outside of the wool with its
    directions and the moving nodes, for whatever lies on it."""
    surface, wear = fit(kind, man)
    if kind.lined:
        surface.ease(lambda s: cote.stack(s, CUFF))
    else:
        surface.ease(sewn.alone)
    motion = Motion(surface, man, looseness(kind, surface, man), wear.gap + 1.0)
    motion.make_room()
    height = cote.layers(surface, CUFF)[0] if kind.lined else single_height(surface)
    items = list((lined if kind.lined else single)(folder, kind, surface, man, wear, motion))
    over = {n: p + height[n][..., None] * surface.normal[n] for n, p in surface.point.items()}
    outside = [surface.list(k) for k in (over, surface.normal)]
    ring = cote.gathers(surface, cote.level(man.h))
    if tied:
        items.extend(sash.make(folder, ring, man.h, outside, motion, tied))
    else:
        items.extend(girdle.make(folder, ring, man.h))
    return items, outside, motion, ring
