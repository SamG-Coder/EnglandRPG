"""Fractured chalk and close packing below the H01 and E1 wall plates.

The main fracture is a plane across the block. Narrow supporting rows on
both sides of an arris hold a sharp bright lip against a darker open joint.
"""
import numpy as np

from aperture_craft import colour, mix, noise, ramp, sin


def outline(shape, rng, chip):
    """A different break at each corner, retaining the long straight edges."""
    a = np.roll(shape, 1, axis=0)-shape
    b = np.roll(shape, -1, axis=0)-shape
    m = len(shape)
    before = np.linalg.norm(a, axis=1)[:, None]
    after = np.linalg.norm(b, axis=1)[:, None]
    fracture = rng.uniform(.003, .012 if chip else .042, (m, 1))
    fracture *= rng.uniform(.34, 1.24, (m, 1))
    p = np.minimum(.327, fracture/before)
    q = np.minimum(.293, rng.uniform(.49, 1.61, (m, 1))*fracture/after)
    if chip:
        return np.stack((shape+a*p, shape+b*q), axis=1).reshape(-1, 2)
    # Two very narrow edge supports and a longer unbroken facet. Carry
    # these across the shoulder instead of polishing it to a round pebble.
    before = np.minimum(.051, rng.uniform(.0021, .0062, (m, 1))/before)
    after = np.minimum(.055, rng.uniform(.0028, .0065, (m, 1))/after)
    return np.stack((shape+a*(p+before), shape+a*.946*p+b*.054*q,
                     shape+b*.957*q+a*.043*p, shape+b*(q+after)), axis=1).reshape(-1, 2)


def piece(w, g, shape, rng, key, depth=None):
    """Broken face, two separate arrises, irregular bedding and a rear face."""
    if not w.reverse:
        shape = shape[::-1]
    chip = depth is not None
    centre = shape.mean(axis=0)
    local = outline(shape, rng, chip)-centre
    # A broad projecting face beside a worn or missing corner. Use a second
    # smaller cut through the opposite edge on a few of the larger blocks.
    if chip:
        front, back = depth
        stations = np.array([front, front+.0021, front+.0092, back-.018, back])
        scale = np.array([.673, .829, .98, .868, .701])
        loss = .013
    else:
        front, back = rng.uniform(-.078, -.047), rng.uniform(.311, .336)
        loss = rng.uniform(.016, .057)
        stations = np.array([front, front+.00007, front+.00081, front+.0058,
                             front+.025, front+.051, back-.041, back-.014,
                             back-.0031, back-.00061, back])
        d = rng.uniform(.006, .068)
        scale = np.array([.781-d, .869-d, .889-d, .917-d*.71, .954, .969,
                          .962, .937, .913, .883, .757])
    delta = rng.uniform(-.071, .019, size=(1, len(shape)))
    rand = np.repeat(delta, 2 if chip else 4, axis=1)
    scale = scale[:, None]*(1.+rand)
    x = scale*local[:, 0]
    y = scale*local[:, 1]
    # On the broad faces let a real cleavage plane meet the cut arris.
    angle = rng.uniform(.0, 2.*np.pi)
    vec = x*np.cos(angle)+y*np.sin(angle)
    corner = np.maximum(.0, vec/max(.001, vec.max())-rng.uniform(.19, .64))
    broken = loss*corner
    if not chip:
        secondary = np.maximum(.0, vec/min(-.001, vec.min())-.64)
        broken += rng.uniform(.003, .026)*secondary
    u, z = centre[0]+x, centre[1]+y
    # Shared bedding traces preserve the mismatches between neighbouring
    # block sizes, including a few changes in level at a replaced support.
    sag = .012*sin(u*6.88+key)+.017*sin(u*2.6-key*.26)
    sag += .018*noise(u*2.17, z*2.12, key+310)
    z += sag
    u += .0052*sin(z*10.72+key)+.009*noise(u*5.75, z*5.12, key+73)
    tilt = rng.uniform(-.065, .061)*x+rng.uniform(-.101,.107)*y
    chipface = noise(u*29.7, z*51.38, key+228)
    d = stations[:, None]
    face = (ramp(d, front+.051, front)-.612*ramp(d, back-.045, back))
    d = d+tilt+face*(broken+.00451*chipface)
    d = np.clip(d, -.093, .349)
    # Mud lies in the bedding. A minority of warm darker fragments marks
    # a different stone without asserting the source of reused material.
    pick = rng.random()
    dye = ([.251, .157, .077] if pick < .074 else
           [.305, .269, .201] if pick < .24 else
           [.459, .437, .385] if pick > .79 else [.359, .332, .273])
    base = colour(dye, rng.uniform(.712, 1.164))
    loam = noise(u*1.741, z*4.977, key+17)
    crust = noise(u*18.412, z*23.4, key+23)
    salt = noise(u*8.42, z*10.13, key+29)
    wet = ramp(z+.059*sin(u*6.05+key)+.064*loam+.041*salt, .302, .003)
    bed = (1.-abs(face))*.355
    pitting = ramp(.67*crust+.46*salt+.223*loam, .416, .793)
    dark = mix(base, [.118, .082, .049], np.minimum(.869, wet*.692+bed))
    patina = mix(dark, [.098, .094, .038], (.49*wet+.26)*pitting)
    gain = 1.+.166*loam+.137*crust+.167*salt+.147*chipface+.266*corner
    xyz = w.p(u, d, z)
    g.grid(xyz, colour(patina, gain), .009+.018*wet, .871-.18*wet+.039*crust,
           around=True, caps=True)


def packing(w, g, rocks, rng, key, left, right, high):
    """Use spare tapered fragments to close the wider spaces between beds."""
    used = set()
    for rock in rocks:
        for u, z in rock:
            tag = round(u*13.), round(z*19.)
            if tag in used or not (.022 < z < high-.035 and left+.065 < u < right-.065):
                continue
            used.add(tag)
            if rng.random() < .392:
                continue
            l = rng.uniform(.024, .076)
            h = rng.uniform(.012, .033)
            slope = rng.uniform(-.37, .36)
            # Wide broken outer edge, narrow point driven into the gap.
            polygon = np.array([[-1., -.37], [.86, -.87], [1., .193],
                                [.32, .796], [-.86, .238]])
            polygon[:, 0] *= l
            polygon[:, 1] = h*polygon[:, 1]+slope*polygon[:, 0]
            piece(w, g, polygon+[u, z], rng, key,
                  (rng.uniform(-.061, -.041), .071))


def east(w, g, p, length, depth, high, hue, key):
    """Use the house facing within E1's graded beds, up to its timber sill."""
    from holding_oven_stone import Facing, faces
    rng = np.random.default_rng(key)
    sheet = Facing(g, p, w.t, w.d, depth, hue)
    sheet.reverse = w.reverse
    rocks = list(faces(rng, length, -.131, high, .266))
    for rock in rocks:
        piece(sheet, sheet, rock, rng, key)
    packing(sheet, sheet, rocks, rng, key, .0, length, high)
