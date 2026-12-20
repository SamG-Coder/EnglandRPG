"""Yarn-scale relief and colour for the York cloth comparisons.

U counts warp ends, V counts weft picks. The loom counts and structures
follow the catalogue in docs/engineering/holding/materials.md. The amount
of crimp, slubbing and wear are reconstruction choices. The mesh supplies
the garment's dye, seams, folds and larger marks of use.
"""
from copy import copy

import numpy as np

from holding_build_maps import smooth


# Tile repeats are 80 mm square for wool and 50 mm for flax.
THREADS = {
    'wool': (88, 72), 'faded_wool': (88, 72),  # 1421, 2/2 twill
    'striped': (72, 76), 'extended': (72, 136),  # 1417, single and paired picks
    'tabby': (108, 108),  # 1420
    'linen': (100, 60),  # 1445
}
TAU = 2.*np.pi


def _crimp(x, y, twill):
    """Interpolate the loom's lift at yarn centres so a float stays unbroken."""
    u, v = x-.5, y-.5
    i, j = np.floor(u), np.floor(v)
    s, t = smooth(u-i), smooth(v-j)
    length = 2 if twill else 1
    course = (i+j) % (2*length)
    a = (course < length).astype('f')
    b = ((course+1) % (2*length) < length).astype('f')
    c = 1.-a if twill else a
    return (1.-t)*(a+(b-a)*s)+t*(b+(c-b)*s)


def _yarn(f, count, warp):
    """Neighbouring threads wander together, retaining the number of courses."""
    drift = 1.12*f(5, 6)+.33*f(13, 14)+.086*f(37, 39)
    offset = (drift-.5)/count
    if warp:
        x = count*f.u+drift
        slub = .74*f(count, 8, offset)+.41*f(count, 29, offset)
        fibres = f(2*count, 42, offset)
    else:
        x = count*f.v+drift
        slub = .74*f(8, count, 0., offset)+.41*f(29, count, 0., offset)
        fibres = f(42, 2*count, 0., offset)
    # The cross section broadens and rises where the spun yarn thickens.
    section = .5-.5*np.cos(TAU*x)
    section *= 1.+(.36+.33*slub)*(1.-section)
    return x, section*(1.+.15*slub), slub, fibres


def textile(f, name):
    ends, picks = THREADS[name]
    twill = name in ('wool', 'faded_wool')
    linen = name == 'linen'
    warp = f
    if name in ('striped', 'extended'):
        # Preserve the warp across a change of weft, even though the paired
        # band has twice as many texel rows and its own seed for the picks.
        warp = copy(f)
        warp.rng = np.random.default_rng(1417)
    x, a, sx, fx = _yarn(warp, ends, True)
    y, b, sy, fy = _yarn(f, picks, False)
    lift = _crimp(x, .5*y if name == 'extended' else y, twill)
    # A rounded envelope of the two crimped surfaces. Its derivative with
    # respect to warp height gives a continuous coverage for the warp dye.
    delta = a-b+.64*(2.*lift-1.)
    gap = np.sqrt(delta*delta+.056)
    weight = .5+.5*delta/gap
    crown = .5*(a+b+gap)
    slub = sy+weight*(sx-sy)
    fibres = fy+weight*(fx-fy)
    # The same spin turns in the other image direction when the yarn is
    # laid across the loom. Both directions of the flax are Z-spun.
    # The warp's spin is continuous through bands of paired weft.
    turns = THREADS['striped'][1] if name == 'extended' else picks
    tx = np.sin(TAU*(x-.5*turns*f.v+.69*sx))
    ty = np.sin(TAU*(y+(.5 if linen else -.5)*ends*f.u+.69*sy))
    twist = ty+weight*(tx-ty)

    wear = .68*f(15, 12)+.47*f(31, 39)
    nap = f(193, 208)
    du, dv = f.w*f.pitch[0]/ends, f.h*f.pitch[1]/picks
    relief = (.155 if linen else .185)*min(du, dv)
    height = relief*(crown+.09*fibres+.071*nap+.038*twist+.106*wear)
    tone = .24*slub+.163*fibres+.077*twist+.14*wear+.112*nap
    warm = .086*slub-.046*wear
    if twill:
        # The green-blue warp alternates with a paler weft.
        fullness = 1.
        mix = (1.-2.*weight)*(.245+.085*wear)
        tone += mix
        warm += 1.14*mix
    else:
        # Use the warp pitch as a guide to the amount of slubbing visible
        # in undyed or uniformly dyed tabbies, relative to coarse wool.
        fullness = min(1., du/.0012)
        tone *= fullness
        warm *= np.sqrt(fullness)
    if name == 'faded_wool':
        # Local rubbing presses down the nap and mixes the two yarn colours.
        height = .76*height+.000016*wear
        tone = .538*tone+.071*wear+.052*fibres
        warm = .49*warm+.049*slub
    gain = 1.+.56*np.tanh(tone/.56)
    rough = .916+fullness*(.037*nap+.029*fibres-.044*wear-.017*slub)
    return height, gain, warm, np.minimum(.994, rough)
