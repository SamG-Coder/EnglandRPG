"""A workman's wool cote cut over the complete fitted linen shirt.

The two pieces are separate simulation surfaces. Keep the same underarm
landmarks, but leave linen visible at the wrists and at the neck. The
lower courses spread below the hips and can lift as either knee rises.
"""

import numpy as np
from exterior import village
from mesh import unit, write_item
from scipy.ndimage import map_coordinates

from . import cote_folds, girdle, shirt, shoulders, tailor, textile
from .panels import normals, ramp
from .weave import Weave

DYE = np.array([0.031, 0.058, 0.096])
# Four steps in the cutting grid to one row of the simulation mesh.
TRIM = 8
NECK = 4
SLIT = 28
EXTRA = 16


def dye(points, normal, uv, colour):
    """Broken dye lots and rubbed edges at the scale of each panel."""
    u, v = np.moveaxis(uv, -1, 0)
    x, h, front = np.moveaxis(points, -1, 0)
    batch = np.sin(0.042 * u + 0.008 * v) * np.sin(0.027 * v - 0.006 * u)
    # Nap flattens in short streaks along the bias. Sample it in millimetres
    # on the cut panels, at a scale that remains visible beyond the weave.
    rng = np.random.default_rng(1368 + u.shape[0])
    tufts = rng.normal(size=(192, 192))
    across = u - 0.55 * v + 3.0 * np.cos(0.031 * u + 0.01 * v)
    along = v + 0.55 * u + 2.2 * np.sin(0.033 * v)
    pile = map_coordinates(
        tufts, [across / 3.7, along / 8.8], order=1, mode="grid-wrap"
    )
    nep = map_coordinates(tufts, [v / 3.1, u / 3.2], order=1, mode="grid-wrap")
    slub = np.clip(0.087 * pile + 0.085 * nep, -0.21, 0.29)
    rub = np.abs(np.gradient(normal, axis=0)).sum(2)
    worn = np.clip(rub, 0.0, 0.28) + 0.21 * ramp(h, 721.0, 513.0)
    worn += 0.10 * ramp(abs(x), 240.0, 307.0) * ramp(h, 985.0, 838.0)
    wear = worn * (0.83 + 0.17 * np.cos(0.23 * x - 0.12 * front))
    base = colour * (1.0 + 0.059 * batch + slub)[..., None]
    return base + wear[..., None] * np.array([0.086, 0.069, 0.038])


def skirt(torso):
    """Add enough length to reach above the knee, easing out at each side."""
    edge = torso[0]
    t = np.linspace(1.0, 0.0, EXTRA + 1)[:-1, None]
    x, y, _ = edge.T
    angle = np.arctan2(y, x)
    lower = np.broadcast_to(edge, (EXTRA, *edge.shape)).copy()
    lower[:, :, 2] -= t * (87.0 + 5.0 * np.cos(4.0 * angle + 0.12))
    lower[:, :, 0] += t * 21.0 * np.cos(angle)
    lower[:, :, 1] += t * 17.0 * np.sin(angle)
    return np.concatenate((lower, torso))


def ease(pattern, support, height):
    """Clear the loose linen while preserving space inside the elbow."""
    x, h, front = pattern.base.T
    z = h - 0.674 * height
    pit = ramp(abs(x), 110.0, 170.0) * ramp(abs(x), 264.0, 197.0)
    pit *= (
        ramp(abs(front), 119.0, 57.0) * ramp(z, 920.0, 1030.0) * ramp(z, 1250.0, 1160.0)
    )
    cuff = ramp(z, 924.0, 867.0)
    sleeve = 7.1 + 2.1 * ramp(z, 920.0, 1120.0) + 6.1 * cuff
    # Let the skirt hang free below the waist. Avoid inflating the side
    # panels into the wearer's hands where the forearms swing past.
    angle = np.arctan2(front, x)
    swing = ramp(z, 949.0, 655.0) * (1.0 - 0.21 * np.cos(angle) ** 4)
    folds = 0.58 * np.cos(14 * angle + 0.0027 * z) + 0.42 * np.cos(
        9 * angle - 0.004 * z
    )
    slack = 8.2 + swing * (25.0 + 22.5 * folds)
    gap = slack + support * (sleeve - slack)
    gap *= 1.0 - 0.56 * pit
    # The inside of a sleeve compresses into a tight bend at full flexion.
    # Taper the thickness towards the bend, leaving the point of the elbow free.
    bend = ramp(abs(x), 170.0, 213.0) * ramp(front, -14.0, 26.0)
    bend *= ramp(z, 978.0, 1065.0) * ramp(z, 1200.0, 1140.0)
    gap *= 1.0 - 0.77 * bend
    width = ramp(abs(x), 126.0, 178.0) * ramp(abs(x), 257.0, 202.0)
    shoulder = ramp(z, 1108.0, 1193.0) * ramp(z, 1340.0, 1268.0)
    gap += 6.0 * width * shoulder * ramp(abs(front), 59.0, 107.0)
    gap += 2.4 * pit * support * ramp(z, 1120.0, 1060.0)
    # Keep a continuous fold allowance where the ribs and elbow close.
    crease = ramp(abs(x), 149.0, 174.0) * ramp(abs(x), 235.0, 203.0)
    crease *= ramp(z, 1038.0, 1076.0) * ramp(z, 1128.0, 1101.0)
    crease *= ramp(abs(front + 15.0), 76.0, 34.0)
    gap += crease * (9.2 - gap)
    # Cloth bunches against the neck but lies close on the outside of
    # the shoulder. Keep the underlying slope through both layers.
    crown = ramp(h - height, 1347.0, 1458.0) * ramp(abs(front + 11.0), 98.0, 44.0)
    gap += crown * (6.0 - 10.6 * ramp(abs(x), 102.0, 207.0))
    gap -= crown * 8.6 * ramp(h - height, 1401.0, 1481.0) * ramp(abs(x), 139.0, 90.0)
    return gap * (1.0 - 0.33 * ramp(h - height, 1420.0, 1500.0))


def neckline(upper):
    # A deeper slit in the wool shows linen below the neck. Open the two
    # edges before welding so that the binding can turn around each side.
    upper = upper[:-NECK].copy()
    t = np.linspace(0.0, 1.0, SLIT + 1)[:, None]
    fade = ramp(np.arange(23), 22.0, 0.0)
    for side, edge in [(1, upper[:, :23]), (-1, upper[:, :-24:-1])]:
        edge[-SLIT - 1 :, :, 0] += side * (8.5 * t + 1.2 * np.sin(3.1 * t)) * fade
    return upper


def cut(linen):
    # Register the cloth to the inner contact surface. The solver transports
    # the ease with the cell rotation, keeping both armholes aligned even
    # when a sharp bend changes the effective width of a forearm.
    body = village(linen.base)
    torso, left, right, upper = [body[p.nodes] for p in linen.cloth]
    return tailor.sew(
        [skirt(torso), left[TRIM:], right[TRIM:], neckline(upper)], layered=True
    )


def gather(points, delta):
    """Compress the wool under the strap and let it blouse above it."""
    x, height, front = points.T
    angle = np.arctan2(-front, x)
    y = height - girdle.level(angle, delta)
    face = ramp(abs(x), 223.0, 133.0)
    bias = np.sin(12.0 * angle + 0.008 * y + 1.3 * np.cos(angle * 3.0))
    wave = np.cos(19.0 * angle + 0.011 * y)
    fan = 0.69 * bias + 0.31 * wave
    above = ramp(y, 16.0, 42.0) * ramp(y, 174.0, 55.0)
    below = ramp(y, -18.0, -83.0) * ramp(y, -324.0, -102.0)
    ridge = 16.0 + 9.5 * fan + 5.3 * np.cos(0.085 * y - 2.7 * angle)
    # Long flutes with occasional sharper returns where the belt has
    # pinched two folds together. The sides stay clear of the swinging arms.
    flutes = np.cos(17.0 * angle - 0.0037 * y + 1.75 * np.sin(5.0 * angle))
    crests = 0.44 * (1 + fan) + 1.21 * (0.5 + 0.5 * flutes) ** 3
    return (above * ridge + below * 17.0 * crests) * face, y


def arm_support(points, sleeves, delta):
    """Distribute the ease between the hanging mesh and the sleeve support.

    The front of a bent arm carries the garment forward. The return side
    and the ribs need slack to let the underlying linen slide past the wool.
    Use the sewn landmarks to keep those opposing pulls continuous.
    """
    x, height, front = points.T
    z = height - delta * 0.674
    arm = ramp(abs(x), 110.0, 158.0) * ramp(abs(x), 283.0, 247.0)
    arm *= ramp(z, 990.0, 1045.0) * ramp(z, 1365.0, 1295.0)
    face = ramp(front, 37.0, 91.0)
    back = ramp(-front, 37.0, 91.0)
    sides = 0.17 * sleeves + 0.30 * (1.0 - sleeves)
    release = 0.53 - 1.055 * ramp(z, 1149.0, 1182.0)
    release += 0.26 * ramp(z, 1212.0, 1228.0)
    return arm * (0.4 * face + release * back + (1.0 - face - back) * sides)


def make(folder, linen, delta, *, belted=False):
    pattern, sleeves = cut(linen)
    travel = shirt.movement(pattern, sleeves)
    x, h, front = pattern.base.T
    z = h - delta * 0.674
    # Friction from the shirt limits slip inside the bent sleeves. The
    # lower courses beyond the linen still have full freedom to flutter.
    elbow = (
        ramp(abs(x), 121.0, 177.0) * ramp(z, 915.0, 1020.0) * ramp(z, 1400.0, 1300.0)
    )
    close = ramp(abs(x), 245.0, 190.0) * ramp(abs(front), 98.0, 48.0)
    limit = 6.5 - 4.5 * elbow - 1.45 * close * elbow + 16.0 * ramp(z, 638.0, 540.0)
    travel = np.minimum(travel, limit * (1.0 - 0.60 * elbow * ramp(front, -12.0, 23.0)))
    travel *= 1.0 - 0.56 * sleeves * ramp(z, 958.0, 904.0)
    travel *= 1.0 - 0.85 * ramp(h - delta, 1368.0, 1442.0)
    space = ease(pattern, sleeves, delta) + cote_folds.fall(pattern.base, z)
    space += sleeves * cote_folds.sleeve(pattern.base, z)
    top = pattern.cloth[3]
    space[top.nodes] += shoulders.roll(top)
    if belted:
        drape, distance = gather(pattern.base, delta)
        torso = 1.0 - sleeves
        snug = ramp(abs(distance), 34.0, 16.0) * torso
        space += drape * torso - 2.1 * snug
        travel *= 1.0 - 0.88 * snug
    # The lower hem hangs over any undergarment creases. Displacing each
    # point by its own surface normal here would fold a sharp crease over.
    loose = (1.0 - sleeves) * ramp(z, 936.0, 783.0)
    outward = unit(np.column_stack((x, np.zeros_like(h), front)))
    direction = pattern.normal + loose[:, None] * (outward - pattern.normal)
    offset = space[:, None] * unit(direction)
    support = pattern.base + arm_support(pattern.base, sleeves, delta)[:, None] * offset
    solver = Weave(pattern, support, travel, np.minimum(0.16 * travel, 1.75))
    pattern.base += offset
    pattern.normal = normals(pattern.base, pattern.faces)
    for piece in pattern.cloth:
        piece.reference = pattern.normal[piece.nodes]

    def panels():
        yield from shirt.panels(
            pattern, solver, DYE, slit=SLIT, thickness=2.16, finish_dye=dye
        )
        yield from solver.panel(3, shoulders.seams(pattern, DYE), 1)

    name = "blue-wool-cote"
    item = write_item(folder, "cote", name, panels())
    solver.write(folder / (name + ".cloth"), item["vertices"], sleeves)
    textile.wool(folder / "blue-twill.maps", seed=1368, coarse=True)
    yield dict(item, fabric="wool", swatch="blue-twill")
    if belted:
        torso = village(pattern.base)[pattern.cloth[0].nodes]
        yield from girdle.make(folder, torso, delta)
