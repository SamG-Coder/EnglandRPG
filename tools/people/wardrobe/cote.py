"""A workman's wool cote over the linen shirt, belted at the waist.

Wool and linen hang as one heavy cloth. The shirt lies inside the cote by a
few millimetres and shows at the wrists, at the neck and behind the slit.
"""

import numpy as np
from mesh import unit, write_item
from scipy.ndimage import map_coordinates

from . import cut, finish, girdle, hang, mending, purse, sash, sewn, shirt, textile
from . import wear as marks
from .fit import studio
from .hang import length
from .motion import Motion, looseness
from .panels import ramp
from .sewn import Panel, Surface

DYE = np.array([0.031, 0.058, 0.096])
#: Linear colour of each cloth. Woad is the blue. Russet was cheap country
#: cloth of brown and undyed wool, grey came off the sheep, madder cost more.
CLOTHS = {
    "blue": DYE,
    "russet": np.array([0.098, 0.057, 0.035]),
    "grey": np.array([0.112, 0.103, 0.089]),
    "madder": np.array([0.142, 0.036, 0.024]),
    "green": np.array([0.050, 0.070, 0.024]),
    # Two dyes for his right and his left half, the livery of a lord's men. The
    # bishop's household at Bishop Wilton bought sanguine and a mixed blue.
    "parted": np.array([[0.118, 0.020, 0.018], [0.044, 0.068, 0.094]]),
}
THICKNESS = 2.3
INSIDE = 2.1  # linen below the wool near an opening
CLOSE = 1.5  # and behind its face elsewhere, so that both fit into a sharp fold
FLAT = 0.7  # the same where a fold presses them together
CUFF = 42.0  # linen left showing at the wrist
COLLAR = 8.5  # and at the neck
OVER = 5.6  # the wool stands off the linen at its cuff
SHORT = 86.0  # the shirt ends above the hem of the cote


def dye(points, normal, uv, colour):
    """Broken dye lots and rubbed edges at the scale of each panel."""
    u, v = np.moveaxis(uv, -1, 0)
    x, h, front = np.moveaxis(points, -1, 0)
    batch = np.sin(0.042 * u + 0.008 * v) * np.sin(0.027 * v - 0.006 * u)
    # The swatch holds the nap itself. Add only the broader clouds left by
    # fulling, in millimetres on the uncut cloth.
    tufts = np.random.default_rng(1368).normal(size=(192, 192))
    across = u - 0.55 * v + 3.0 * np.cos(0.031 * u + 0.01 * v)
    along = v + 0.55 * u + 2.2 * np.sin(0.033 * v)
    pile = map_coordinates(tufts, [across / 6.1, along / 9.4], order=1, mode="grid-wrap")
    slub = np.clip(0.030 * pile, -0.09, 0.09)
    rub = np.abs(np.gradient(normal, axis=0)).sum(2)
    worn = np.clip(rub, 0.0, 0.28) + 0.11 * ramp(h, 721.0, 513.0)
    worn += 0.05 * ramp(abs(x), 240.0, 307.0) * ramp(h, 985.0, 838.0)
    wear = worn * (0.83 + 0.17 * np.cos(0.23 * x - 0.12 * front))
    base = colour * (1.0 + 0.059 * batch + slub)[..., None]
    return base + wear[..., None] * np.array([0.086, 0.069, 0.038])


def level(h):
    """The waist, where the girdle sits."""
    return 1001.0 + 0.674 * h


def pit(h):
    """The sewn armpit lies some fingers below the wearer's own."""
    return 1183.0 + 0.75 * h


def shape(h, belted):
    """A full cote, taken in to the belt, with a skirt that opens from it."""
    drop = pit(h) - level(h)
    blouse = 36.0 if belted else 0.0
    return cut.Cut(
        chest=326.0,
        waist=320.0,
        hem=446.0,
        flare=drop + blouse,
        length=drop + blouse + level(h) - 541.0 - 0.2 * h + 6.0,
        arm=610.0 + 0.48 * h,
        bicep=456.0,
        cuff=206.0,
        neck=90.0,
        scoop=165.0,
        nape=30.0,
        slit=74.0,
        front=390.0,
        back=404.0,
    )


def fit(man, belted):
    wear = hang.Wear(
        cloth=hang.WOOL,
        gap=7.5,
        slit=24.0,
        creases=(160, 220),
        sharp=(14.0, 18.0),
        span=(60.0, 220.0),
        crease=(32.0, 40.0),
        seed=9,
        firm=16.0,
        cuff=CUFF + 16.0,
        moves=(
            (0.22, (0.0, 72.0, 0.0, 0.0), 4.0),
            (0.24, (5.0, 40.0, 10.0, 5.0), 3.0),
            (0.28, (1.0, 60.0, -8.0, -4.0), 3.0),
            (0.22, (3.0, 20.0, 4.0, 2.0), 3.0),
            (0.18, (0.0, 0.0, 0.0, 0.0), 3.0),
        ),
        rest=((0.25, 4.0), (0.45, 8.0)),
    )
    waist = level(man.h)
    if belted:
        folds = hang.Belt(man, waist, 0.5 * girdle.WIDTH, wear.gap, wear.seed)
    else:
        folds = hang.Folds(man, waist, wear.gap, wear.seed)
    fine, drape = hang.hang(shape(man.h, belted), man, wear, pit(man.h), folds)
    return Surface(fine, drape.grids()), wear, waist if belted else None


def layers(surface, cuff=CUFF):
    """Height of the wool above the hung surface, depth of the linen below it
    and where the linen shows."""
    height = sewn.tailoring(surface, 51, pucker=0.30, fold=0.85, band=COLLAR)
    for name, extra in sewn.crumple(surface, 1368, 0.5, 34.0).items():
        height[name] += extra
    depth, shown = {}, {}
    for name in cut.SLEEVES:
        height[name] += OVER * ramp(surface.edge[name]["bottom"], cuff + 95.0, cuff)
    for name in cut.YOKES:
        height[name] += 1.6 * ramp(surface.neck[name], COLLAR + 26.0, COLLAR)
    height = surface.even({n: k * surface.pressed[n] for n, k in height.items()})
    for name in cut.NAMES:
        edge = surface.edge[name]
        depth[name] = np.full(height[name].shape, INSIDE)
        shown[name] = np.zeros(height[name].shape, bool)
        inner = 1.0
        if name in cut.SLEEVES:
            d = edge["bottom"]
            depth[name] = INSIDE * ramp(d, cuff - 4.0, cuff + 60.0)
            shown[name] = d < cuff
            inner = ramp(d, cuff + 60.0, cuff + 130.0)
        elif name in cut.YOKES:
            d = surface.neck[name]
            depth[name] -= 0.6 * ramp(d, COLLAR + 26.0, COLLAR)
            shown[name] = d < COLLAR
            inner = ramp(np.minimum(d, edge[sewn.OPENING[name]]), COLLAR + 26.0, COLLAR + 70.0)
        depth[name] += inner * (CLOSE - height[name] - depth[name])
        spare = np.maximum(depth[name] + height[name] - FLAT, 0.0)
        depth[name] -= (1.0 - surface.pressed[name]) * np.minimum(spare, np.maximum(depth[name], 0.0))
    return height, depth, shown


def stack(surface, cuff=CUFF):
    """Wool and linen, each where it is worn."""
    height, depth, shown = layers(surface, cuff)
    wool = {n: surface.point[n] + height[n][..., None] * surface.normal[n] for n in cut.NAMES}
    linen = surface.within(height, depth, shown).point
    under = {n: np.ones_like(shown[n]) for n in cut.NAMES}
    for name in cut.NAMES[:2]:
        under[name] = surface.edge[name]["bottom"] >= SHORT
    return (wool, linen), ({n: ~shown[n] for n in cut.NAMES}, under)


def panels(surface, motion, height, cuff=CUFF):
    """The pieces of the cote, cut back at the wrists and the neck."""
    for name in cut.NAMES:
        rows = (wrist(surface, cuff), surface.point[name].shape[0] - 1) if name in cut.SLEEVES else None
        # The linen shows all round the neck, but not beside the slit.
        trim = (COLLAR, 0.6 if name.startswith("front") else 0.0)
        yield Panel(surface, motion, name, rows, height[name], trim)


def wrist(surface, cuff=CUFF):
    return int(np.searchsorted(np.median(surface.edge["left"]["bottom"], axis=1), cuff))


def halves(panel, tint):
    """The columns of a piece that have one dye, with that dye. A parted cote
    changes it in the middle, before and behind."""
    if np.ndim(tint) == 1:
        yield slice(None), tint
    elif panel.name in ("front", "back"):
        middle = panel.point.shape[1] // 2
        first, second = tint if panel.name == "front" else tint[::-1]
        yield slice(None, middle + 1), first
        yield slice(middle, None), second
    else:
        yield slice(None), tint[1 if panel.name.endswith("left") else 0]


def wool(pieces, h, tint=DYE, more=None):
    """The faces of the pieces, their hems and seams, and what `more` sews on
    each of them."""

    def piece(panel):
        grain = textile.grain(panel.flat, 1.0)
        for own, one in halves(panel, tint):
            base = np.broadcast_to(one, panel.point.shape)
            colour = dye(studio(panel.point), studio(panel.normal), panel.flat, base)
            p, n = studio(panel.point), studio(panel.normal)
            face = finish.surface(p[:, own], n[:, own], colour[:, own], False, grain[:, own])
            yield panel.emit(face, panel.chart[:, own])
            if panel.name in cut.YOKES:
                yield from shirt.edges(panel, one, grain, THICKNESS)
            else:
                yield from panel.hem(one, grain, THICKNESS, span=own)
        yield from seams(panel, wrist(panel.surface), np.mean([one for _, one in halves(panel, tint)], 0))
        if more:
            yield from more(panel)

    for panel in pieces:
        yield from shirt.worn(piece(panel), panel.name, h, marks.cote)


def seams(panel, cuff, tint):
    yield from shirt.stitches(panel, tint, hem=panel.name not in cut.SLEEVES, neck=False, pitch=4.6)
    surface = panel.surface
    if panel.name in cut.SLEEVES:
        run = surface.edge[panel.name]["bottom"]
        line = panel.line("bottom", run[cuff].mean() + sewn.TURN - 1.6)
        yield from panel.thread(line, tint * 1.11, 4.6, 0.31, 47)
    elif panel.name in cut.YOKES:
        yield from panel.thread(panel.band(sewn.BAND - 1.4), tint * 1.2, 3.6, 0.31, 23)


def linen(surface, motion, h):
    """The shirt inside. Its thread shows only at the openings."""
    hem = int(np.searchsorted(np.median(surface.edge["front"]["bottom"], axis=1), SHORT))
    last = surface.point["front"].shape[0] - 1

    def piece(name):
        rows = (hem, last) if name in cut.NAMES[:2] else None
        panel = Panel(surface, motion, name, rows)
        colour, grain = shirt.linen(panel, rub=False)
        yield from panel.face(colour, grain)
        yield from shirt.edges(panel, shirt.DYE, grain)
        if rows is None:
            yield from shirt.stitches(panel, shirt.DYE)

    for name in cut.NAMES:
        yield from shirt.worn(piece(name), name, h)


def breast(surface, motion):
    """The front of the shirt behind the slit of the cote."""
    low, top = surface.layout.slit()
    rows = np.arange(low, top + 1)
    ends = (("front-left", 0), ("front-right", -1))
    sides = [surface.point[name][rows, k] for name, k in ends]
    u = np.linspace(0.0, 1.0, 9)
    p = sides[1][:, None] * (1 - u[:, None]) + sides[0][:, None] * u[:, None]
    n = unit(sum(surface.normal[name][rows, k] for name, k in ends))[:, None]
    p = p - n * (2.4 * np.sin(np.pi * u))[:, None]
    n = np.broadcast_to(n, p.shape)
    width = np.median(length(sides[0] - sides[1]))
    run = surface.flat["front-left"][rows, 0, 1]
    flat = np.stack(np.broadcast_arrays((u - 0.5) * width, run[:, None]), -1)
    grain = textile.grain(flat, 1.17)
    tint = shirt.DYE * 0.96
    layout = motion.layout
    first, last = layout.slit()
    nodes = [layout.grid(name)[first : last + 1, k] for name, k in reversed(ends)]
    along = np.repeat((rows - low) / (top - low) * (last - first), len(u))
    across = np.tile(u, len(rows))
    motion.bridge(*nodes, across, along)
    yield finish.surface(studio(p), studio(n), np.broadcast_to(tint, p.shape), False, grain)


def gathers(surface, waist):
    """The cloth under the strap, without the folds that rest on it."""
    rings = []
    for name in cut.NAMES[:2]:
        p = surface.point[name]
        rows = np.abs(np.median(p[..., 2], axis=1) - waist) < 0.4 * girdle.WIDTH
        rings.append(p[rows].reshape(-1, 3))
    ring = np.concatenate(rings)
    ring = ring[np.abs(ring[:, 2] - waist) < 0.5 * girdle.WIDTH]
    ring[:, 2] = waist
    return np.concatenate([ring + [0.0, 0.0, z] for z in np.arange(-36.0, 37.0, 6.0)])


def middle(surface):
    """The seam between the halves of a parted cote."""
    result = {}
    for name in cut.NAMES:
        x = np.abs(surface.flat[name][..., 0])
        groove = -0.7 * np.exp(-((x / 1.8) ** 2)) + 0.5 * ramp(x, 0.8, 2.6) * ramp(x, sewn.FELL + 2.4, sewn.FELL - 0.6)
        result[name] = groove if name in cut.NAMES[:2] else 0.0 * x
    return result


def make(folder, man, *, belted=False, pursed=False, cloth="blue", tied=None, mended=False):
    """The shirt, the cote and the girdle, then the outside of the wool with
    its directions and the moving nodes, for whatever lies on it. A band of
    linen or a rope can be `tied` round him instead of the leather girdle."""
    surface, wear, waist = fit(man, belted)
    surface.ease(stack)
    height, depth, shown = layers(surface)
    if cloth == "parted":
        height = {name: k + surface.pressed[name] * middle(surface)[name] for name, k in height.items()}
    motion = Motion(surface, man, looseness(surface, man, waist=waist, share=0.85), wear.gap + 1.0)
    motion.make_room()
    lining = surface.within(height, depth, shown)

    def under():
        yield from linen(lining, motion, man.h)
        yield from shirt.worn(breast(lining, motion), "front", man.h)

    item = write_item(folder, "shirt", shirt.NAME, under())
    path = folder / (shirt.NAME + ".cloth")
    motion.write(path, item["vertices"], cloth=wear.cloth, slit=wear.slit)
    items = [dict(item, fabric="linen", swatch="short-linen")]
    name, tint = f"{cloth}-wool-cote", CLOTHS[cloth]

    def patches(panel):
        for k, patch in enumerate(mending.WORN):
            if patch.piece == panel.name:
                yield from mending.sew(patch, surface, height, motion, man.h, 11 + k)

    pieces = wool(panels(surface, motion, height), man.h, tint, patches if mended else None)
    item = write_item(folder, "cote", name, pieces)
    path = folder / (name + ".cloth")
    motion.write(path, item["vertices"], cloth=wear.cloth, slit=wear.slit, rides=True)
    textile.wool(folder / f"{cloth}-twill.maps", seed=1368, coarse=True, dye=np.reshape(tint, (-1, 3)).mean(0))
    items.append(dict(item, fabric="wool", swatch=f"{cloth}-twill"))
    outside = [surface.list(k) for k in (stack(surface)[0][0], surface.normal)]
    if belted:
        ring = gathers(surface, waist)
        if tied:
            items.extend(sash.make(folder, ring, man.h, outside, motion, tied))
        else:
            items.extend(girdle.make(folder, ring, man.h))
        if pursed:
            front = girdle.Front(girdle.cut(ring, man.h))
            items.append(purse.make(folder, front, outside, motion))
    return items, outside, motion
