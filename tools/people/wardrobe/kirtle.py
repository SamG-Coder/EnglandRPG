"""A woman's ankle-long kirtle over her linen smock.

Both hang as one heavy cloth, as the cote of a man over his shirt. It lies
close at the breast and the waist and widens from there in gores, with long
narrow sleeves. The smock shows at the wrists, the neck and in the slit.
"""

import numpy as np
from mesh import write_item
from scipy.spatial import ConvexHull

from . import cote, cut, girdle, hang, shirt, textile, wear
from .fit import studio
from .motion import Motion
from .sewn import Surface

CLOTHS = cote.CLOTHS
HEM = 92.0  # over the bare sole, so that it clears her ankle bones
SMOCK = "linen-smock"
#: Room at the breast and at the waist, on each half of a panel.
ROOM = (22.0, 30.0)
WIDE = 560.0  # half a panel at the hem


def waist(h):
    """The narrowest place of her, above the hip bones."""
    return 1062.0 + 0.8 * h


def pit(h):
    return 1183.0 + 0.75 * h


def girth(man, level):
    """How far it is round her at a height, over the hollows."""
    ring = man.trunk[np.abs(man.trunk[:, 2] - level) < 8.0, :2]
    return ConvexHull(ring).area if len(ring) > 2 else 0.0


def size(man):
    """Half a panel at the armpit and at the waist, so that the flare also goes
    round her hips. Nobody has less cloth than the slender Ellen."""
    top = waist(man.h)
    narrow = [222.0, 0.25 * girth(man, top) + ROOM[1]]
    for down in (30.0, 60.0, 100.0, 150.0, 200.0):
        share = down / (top - HEM)
        around = 0.25 * girth(man, top - down) + 0.5 * ROOM[1]
        narrow.append((around - WIDE * share) / (1.0 - share))
    chest = 0.25 * girth(man, pit(man.h) - 12.0) + ROOM[0]
    return max(258.0, chest), max(narrow)


def shape(h, chest=258.0, narrow=222.0):
    """Cut for a woman whose shoulders lie nearer together than a man's."""
    drop = pit(h) - waist(h)
    return cut.Cut(
        chest=chest,
        waist=narrow,
        hem=WIDE + 0.7 * (narrow - 222.0),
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
        rise=26.0,
    )


def fit(man, belted=False):
    wool = hang.Wear(
        cloth=hang.WOOL,
        gap=6.0,
        slit=18.0,
        creases=(120, 180),
        sharp=(12.0, 16.0),
        span=(60.0, 240.0),
        crease=(32.0, 40.0),
        seed=26,
        cuff=cote.CUFF + 16.0,
        moves=(
            # Arms that go up high would bunch the wool at waist and hips, and
            # a long skirt winds round the wearer who turns. She does neither.
            (0.22, (0.0, 22.0, 0.0, 0.0), 6.0),
            (0.22, (3.0, 10.0, 0.0, 0.0), 6.0),
            (0.30, (0.0, 0.0, 0.0, 0.0), 4.0),
        ),
        rest=((0.55, 2.5), (0.45, 8.0)),
        # The flare of a girt skirt would fold up at one side.
        keep=0.12 if belted else 0.0,
    )
    if belted:
        folds = hang.Belt(man, waist(man.h), 0.5 * girdle.WIDTH, wool.gap, wool.seed)
    else:
        folds = hang.Folds(man, waist(man.h), wool.gap, wool.seed)
    fine, drape = hang.hang(shape(man.h, *size(man)), man, wool, pit(man.h), folds)
    return Surface(fine, drape.grids()), wool


def looseness(surface, man, belted=False):
    """How far it may hang away, in millimetres. The long skirt swings most, and
    a girdle holds it at the waist."""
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
            if belted:
                off = (p[..., 2] - waist(h)) / 45.0
                sag[name] = sag[name] * (1.0 - 0.8 * np.exp(-off * off))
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


def make(folder, man, cloth, belted=False):
    """The smock and the kirtle over it. Then its outside, the moving nodes and
    the cloth that lies under a girdle, for whatever is worn on it."""
    surface, worn = fit(man, belted)
    surface.ease(cote.stack)
    height, depth, shown = cote.layers(surface)
    motion = Motion(surface, man, looseness(surface, man, belted), worn.gap + 1.0)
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
    outside = [surface.list(k) for k in (cote.stack(surface)[0][0], surface.normal)]
    ring = cote.gathers(surface, waist(man.h)) if belted else None
    return items, outside, motion, ring
