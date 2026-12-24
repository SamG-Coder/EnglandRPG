"""A woman's ankle-long kirtle over her linen smock.

Both hang as one heavy cloth, as the cote of a man over his shirt. It lies
close at the breast and the waist and widens from there in gores, with long
narrow sleeves. The smock shows at the wrists, the neck and in the slit.
"""

import numpy as np
from mesh import write_item

from . import cote, cut, hang, shirt, textile, wear
from .fit import studio
from .motion import Motion
from .sewn import Surface

CLOTHS = cote.CLOTHS
HEM = 92.0  # over the bare sole, so that it clears her ankle bones
SMOCK = "linen-smock"


def waist(h):
    """The narrowest place of her, above the hip bones."""
    return 1062.0 + 0.8 * h


def pit(h):
    return 1183.0 + 0.75 * h


def shape(h):
    """Cut for a woman whose shoulders lie nearer together than a man's."""
    drop = pit(h) - waist(h)
    return cut.Cut(
        chest=258.0,
        waist=208.0,
        hem=590.0,
        flare=drop,
        length=pit(h) - HEM,
        arm=603.0 + 0.48 * h,
        bicep=326.0,
        cuff=184.0,
        front=374.0,
        back=374.0,
        slope=62.0,
        shoulder=175.0,
        neck=86.0,
        scoop=146.0,
        nape=28.0,
        slit=70.0,
    )


def fit(man):
    wool = hang.Wear(
        cloth=hang.WOOL,
        gap=6.0,
        slit=18.0,
        creases=(120, 180),
        sharp=(12.0, 16.0),
        span=(60.0, 240.0),
        crease=(32.0, 40.0),
        seed=26,
        firm=16.0,
        cuff=cote.CUFF + 16.0,
        moves=(
            # A long skirt winds round the wearer who turns, so she does not.
            (0.22, (0.0, 72.0, 0.0, 0.0), 6.0),
            (0.24, (5.0, 40.0, 0.0, 0.0), 6.0),
            (0.28, (1.0, 60.0, 0.0, 0.0), 6.0),
            (0.22, (3.0, 20.0, 0.0, 0.0), 6.0),
            (0.18, (0.0, 0.0, 0.0, 0.0), 6.0),
        ),
        rest=((0.25, 4.0), (0.45, 8.0)),
    )
    folds = hang.Folds(man, waist(man.h), wool.gap, wool.seed)
    fine, drape = hang.hang(shape(man.h), man, wool, pit(man.h), folds)
    return Surface(fine, drape.grids()), wool


def looseness(surface, man):
    """How far it may hang away, in millimetres. The long skirt swings most."""
    sag = {}
    h = man.h
    levels = [HEM, 541.0 + 0.2 * h, 700.0 + 0.5 * h, 860.0 + 0.6 * h, 1000.0 + 0.67 * h]
    levels += [1183.0 + 0.75 * h, 1330.0 + 0.9 * h, 1440.0 + h, 1500.0 + h]
    far = [215.0, 150.0, 105.0, 60.0, 24.0, 11.0, 6.0, 3.0, 2.0]
    for name, p in surface.point.items():
        if name in cut.SLEEVES:
            d = surface.edge[name]["top"]
            sag[name] = np.interp(d, [0.0, 60.0, 190.0, 330.0, 560.0, 640.0], [4.0, 7.0, 12.0, 15.0, 13.0, 9.0])
        else:
            sag[name] = np.interp(p[..., 2], levels, far)
    return sag


def raised(points, h):
    """Dust and rubbing go by the hem. Those of a cote end at the knee."""
    p = points.copy()
    p[..., 2] = np.interp(p[..., 2], [HEM, waist(h), 2000.0], [541.0 + 0.2 * h, waist(h), 2000.0])
    return p


def mark(v, h, arm):
    seen = v.copy()
    seen[:, :3] = raised(v[:, :3].astype(float) * 1000.0, h) * 0.001
    wear.cote(seen, h, arm)
    v[:, 3:] = seen[:, 3:]


def wool(pieces, h, tint):
    def piece(panel):
        grain = textile.grain(panel.flat, 1.0)
        base = np.broadcast_to(tint, panel.point.shape)
        colour = cote.dye(studio(raised(panel.point, h)), studio(panel.normal), panel.flat, base)
        yield from panel.face(colour, grain)
        yield from shirt.edges(panel, tint, grain, cote.THICKNESS)
        yield from cote.seams(panel, cote.wrist(panel.surface), tint)

    for panel in pieces:
        yield from shirt.worn(piece(panel), panel.name, h, mark)


def make(folder, man, cloth):
    """The smock and the kirtle over it."""
    surface, worn = fit(man)
    surface.ease(cote.stack)
    height, depth, shown = cote.layers(surface)
    motion = Motion(surface, man, looseness(surface, man), worn.gap + 1.0)
    motion.make_room()
    lining = surface.within(height, depth, shown)

    def under():
        yield from cote.linen(lining, motion, man.h)
        yield from shirt.worn(cote.breast(lining, motion), "front", man.h)

    item = write_item(folder, "shirt", SMOCK, under())
    motion.write(folder / (SMOCK + ".cloth"), item["vertices"], cloth=worn.cloth, slit=worn.slit)
    textile.linen(folder / "short-linen.maps")
    items = [dict(item, fabric="linen", swatch="short-linen")]
    name, tint = f"{cloth}-kirtle", CLOTHS[cloth]
    item = write_item(folder, "cote", name, wool(cote.panels(surface, motion, height), man.h, tint))
    path = folder / (name + ".cloth")
    motion.write(path, item["vertices"], cloth=worn.cloth, slit=worn.slit, rides=True)
    textile.wool(folder / f"{cloth}-twill.maps", seed=1368, coarse=True, dye=tint)
    items.append(dict(item, fabric="wool", swatch=f"{cloth}-twill"))
    return items
