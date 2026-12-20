"""Uneven daub, local repairs and the fractured surfaces of exposed chalk."""
import numpy as np

from holding_build_maps import smooth
from holding_detail import sample, relief as relief_map


def checks(f, count, size, breadth):
    """Tapering, forked drying checks. Wrap each stroke across tile borders."""
    w, h = f.w, f.h
    rng = f.rng
    # Draw the paths in metres, then filter them through the sampling pitch.
    strokes = []
    for _ in range(count):
        length = size*rng.uniform(.18, 1.03)
        start = rng.uniform(.0, 1., 2)*np.array([w, h])
        angle = rng.uniform(.0, 2.*np.pi)
        width = breadth*rng.uniform(.4, 1.04)
        for twig in range(int(rng.integers(2, 6))):
            n = max(5, int(length/.014))
            turn = np.cumsum(rng.uniform(-.136, .136, n))
            theta = angle+turn+rng.uniform(-.581, .581, n)
            stride = length/(n*f.pitch[0])
            step = np.column_stack((np.cos(theta), np.sin(theta)))
            step *= stride*rng.uniform(.41, 1.609, (n, 1))
            knots = start+np.vstack(([.0, .0], np.cumsum(step, axis=0)))
            width_px = width/f.pitch[0]
            k = max(3, int(2.7*stride))
            t = np.arange(k)[:, None]/k
            pts = (knots[:-1, None]+step[:, None]*t).reshape(-1, 2)
            pts += rng.uniform(-.286, .286, pts.shape)
            fade = np.linspace(.0, 1., len(pts))
            opening = width_px*(1.-fade**1.7)*rng.uniform(.8, 1.17, len(pts))
            strokes.append(np.column_stack((pts, opening)))
            if not twig:
                p = knots
                base, a, b = length, angle, width
            start = p[int(rng.uniform(.12, .87)*len(p))]
            angle = a+(-1.)**twig*rng.uniform(.342, 1.34)
            length = base*rng.uniform(.091, .487)
            width = b*rng.uniform(.32, .732)
    p = np.vstack(strokes).astype('f')
    x, y, half = p.T
    out = np.zeros((h, w), dtype='f')
    dx, dy = np.meshgrid(np.arange(-3, 4), np.arange(-3, 4))
    i = np.floor(x).astype('i')[:, None]+dx.ravel()
    j = np.floor(y).astype('i')[:, None]+dy.ravel()
    r = np.hypot(i+.5-x[:, None], j+.5-y[:, None])
    value = smooth((half[:, None]+.79-r)*.913)*np.minimum(1., 1.64*half[:, None])
    np.maximum.at(out, (j % h, i % w), value)
    return out


def plaster(f):
    """Raised margins from successive handfuls over a rougher exposed mix."""
    slow = f(8, 10)
    push = f(14, 23)
    drift = .0171*slow+.0124*push+.0031*f(59, 71)
    # Long arcs of application broken by narrow tool skips, with coarse
    # particles and short straw concentrated in the poorer patches.
    swipe = f(21, 63, .24*drift, drift)
    lines = f(47, 321, .34*drift, drift)
    clay = f(49, 56, drift)
    clump = f(138, 130, .26*drift)
    lime = f(349, 329)
    sand = f(891, 862)
    aggregate = f(1394, 1354)
    exposed = smooth((.63*slow+.58*clay+.28*clump+.089*lime-.23)*3.9)
    edge = smooth((.102-abs(.63*slow+.58*clay+.28*clump+.089*lime-.395))*9.4)
    ridge = smooth((.135-abs(swipe+.093*clump-.35))*7.91)
    dent = smooth((-clump-.55*lime+.35*sand-.721)*5.7)
    straw = f.cuts(1734, .81, 10.23)*(.124+.861*exposed)
    chip = f.cuts(2146, 1.51, 1.63)*(.361+.639*exposed)
    fissure = checks(f, 45, .378, .00193)
    fissure *= smooth((1.03+.68*push+.59*swipe+.161*sand)*.82)
    # Thin wash over a friable surface. The boundary of the last coat
    # follows the substrate, so the light rim has a real change of slope.
    plaster, lift, sheen = sample('crust', slow.shape, warp=(.003*slow, .005*push))
    grain, rubble, drag = sample('wash', slow.shape, (2, 2), (.002*push, .003*slow))
    level = .57*lift+.24*rubble+.21*plaster-.73*exposed-.29*clay
    missing = smooth((-level-.85)*3.6)
    lip = smooth((.155-abs(level+.98))*6.6)
    relief = (.00113*slow+.001*push+.00134*swipe+.00044*lines+.00071*clay+
              .000397*clump+.000332*lime+.000214*sand+.000131*aggregate+
              .00103*ridge+.00138*edge-.00196*exposed-.00128*dent+
              .00096*chip+.0012*straw-.00213*fissure)
    relief = (.72*relief+.00055*lip-.00078*missing
              +relief_map(lift+.45*rubble, f.pitch, .207))
    intensity = (1.+.047*slow+.038*push+.059*swipe+.036*lines+.022*clay+
                 .035*clump+.036*lime+.029*sand+.043*aggregate+.04*ridge+
                 .06*edge-.099*exposed-.132*dent+.247*chip-.142*straw-.697*fissure+
                 .145*plaster+(.049+.093*missing)*grain+.15*lip-.173*missing)
    hue = .037*slow+.038*clay+.093*exposed+.121*straw-.085*chip+.073*missing+.026*plaster
    rough = .858+.056*swipe+.063*exposed+.069*lime+.079*dent-.069*chip+.036*sheen+.028*drag
    return relief, np.maximum(.115, intensity), hue, rough


def chalk(f):
    """Chalk in a broken bed with small angular chips, veins and powdery edges."""
    field = f(14, 6)
    matrix = f(32, 21)
    edge = f(86, 57)
    plane = f(12, 36, .0, .014*matrix+.008*edge)
    crush = f(286, 159)
    grit = f(874, 403)
    dust = f(1836, 926)
    ledge = smooth((plane-.081+.17*edge)*8.2)
    bank = smooth((.128-abs(plane-.131+.17*edge))*8.1)
    flake = smooth((.57*edge-.29*plane+.48*crush+.21*grit-.483)*4.94)
    nodule = smooth((-matrix+.38*plane+.245*edge+.109*grit-.803)*6.6)
    pore = smooth((-.63*crush-.73*grit+.46*dust-.617)*4.26)
    grain = f.cuts(1204, .944, 3.9)
    fissure = checks(f, 34, .179, .00102)
    broken = smooth((.5+field+.47*matrix)*1.14)
    fissure *= .36+.64*broken
    relief = (.00092*field+.000739*matrix+.000431*edge+.000523*plane+
              .000271*crush+.000147*grit+.000092*dust-.000478*pore+
              .000651*grain+.00072*ledge+.000545*bank-.00112*flake+
              .00046*nodule-.00151*fissure)
    intensity = (1.+.091*field+.089*matrix+.078*edge+.059*plane+.106*crush+
                 .102*grit+.079*dust-.267*pore+.221*grain+.051*bank+
                 .176*flake-.266*nodule-.546*fissure)
    hue = .048*field-.071*nodule-.067*flake+.067*matrix-.057*grain
    rough = .908+.054*crush-.073*nodule+.071*pore+.064*bank-.103*flake
    stone, cut, gloss = sample('stone', field.shape)
    rind, bed, dust = sample('wash', field.shape, warp=(.007*field, .009*matrix))
    # A fractured face exposes the white bed through the weathered skin.
    fresh = smooth((.77*stone+.31*rind+.48*matrix-.47*plane-.47)*2.65)
    # A broad mineral skin and chalky fracture planes, with a restrained
    # grain. Keep chips and seams in relief even on the pale weathered side.
    intensity = (.58+.42*intensity+.085*stone+.036*rind+.071*matrix+
                 .224*fresh-.116*broken-.32*fissure-.09*pore+.064*ledge)
    relief = .81*relief+relief_map(cut+.51*bed+.29*fresh, f.pitch, .146)
    return relief, np.maximum(.103, intensity), hue+.05*rind-.11*fresh, rough+.046*gloss+.023*dust


# Each renewal is placed at a different failure in the coat. Local metres
# along and up the wall, half spans, lean and age of the replacement.
PATCHES = {
    ("H01 House", "S"): (-5.762, .824, .451, .349, -.139, .23),
    ("H01 House", "W"): (15.982, 1.39, .836, .617, .097, .64),
    ("H01 Barn", "N"): (-14.07, .746, .439, .382, -.044, .47),
    ("E1 House", "E"): (1.261, .904, .511, .343, -.17, .36),
}


def surface(w, s, z, depth, d, wash, exposed, key):
    """Leave a frayed earth lip and carry water stains down from actual wood."""
    from aperture_craft import colour, mix, noise, ramp
    sky = 1.-depth
    old = noise(s*3.16, z*3.76, key+71)
    grit = noise(s*14.36, z*11.62, key+72)
    drag = noise(s*19.7+old, z*1.95, key+73)
    rain = noise(s*5.68+.243*grit, z*1.359, key+74)
    # Splash softens the foot unevenly, worn away further at the base of
    # an old wash. The inside stays comparatively dry.
    h = z+.074*rain+.061*old+.047*grit+.023*drag
    splash = ramp(h, .553, .412)*sky
    damp = ramp(h+.108*old+.048*drag, .719, .398)*sky
    ragged = ramp(.51*exposed+.32*old+.31*grit, .267, .546)*sky
    margin = 4.*exposed*(1.-exposed)*sky
    d = d+.009*splash+(.0058*ragged-.0046)*margin
    wash = mix(wash, [.106, .081, .04], splash*.46)
    wash = mix(wash, [.153, .141, .064], damp*ragged*.42)
    wash = mix(wash, [.176, .093, .048], margin*.536)
    for kind, a, b, lo, hi in w.holes:
        # The ends of a projecting sill discharge streaks below the
        # opening. Leave thumb-worn clay alongside the doorposts.
        if lo > .15:
            fall = ramp(z, lo-.035, lo-.112)*ramp(z+.053*old, lo-.806, lo-.301)
            spread = .051+.035*drag+.031*old+.073*np.maximum(.0, lo-z)
            edge = np.minimum(abs(s-a+.107), abs(s-b-.107))
            wet = ramp(edge+.036*grit-spread, .118, -.044)*fall
            wet = wet*ramp(drag+.48*rain, -.861, .212)*sky
            wash = mix(wash, [.141, .098, .049], wet*.482)
            d += .0043*wet
        else:
            edge = np.minimum(abs(s-a+.122), abs(s-b-.122))
            edge = ramp(edge+.039*grit+.07*old, .236, .022)
            touch = edge*ramp(abs(z-1.118)+.189*old+.107*grit, .757, .153)
            wash = mix(wash, [.193, .123, .067], touch*.469)
            d += .007*sky*touch
    patch = PATCHES.get((w.h.spec.name, w.side))
    if patch:
        x, y, a, b, lean, age = patch
        # Broad downward stroke, then a smaller fill at one end. Leave
        # portions of the old wash between and around the two handfuls.
        dx = s-x+.113*old+.064*grit
        dz = z-y-lean*dx+.061*rain+.063*old+.039*grit
        rx, ry = dx/a, dz/b
        first = abs(rx-.168*ry+.181)**2.91+abs(ry-.179)**2.27
        last = abs(1.487*rx-.953)**2.17+abs(1.617*ry+.323*rx+.426)**3.51
        stroke = np.minimum(first, last)+.31*grit+.168*drag
        coat = ramp(stroke, 1.34, .681)*sky
        rim = ramp(abs(stroke-1.)+.139*grit, .464, .073)*sky
        brush = noise((s-x)*3.71, (z-y)*16.32+3.886*dx**2+.351*old, key+76)
        ridge = ramp(brush+.26*grit, .273, .643)*coat
        d -= (.012+.0035*brush+.0048*old)*coat+.0064*rim+.004*ridge
        pigment = colour(w.h.spec.wash, 1.216-.329*age+.149*brush+.081*old)
        wash = mix(wash, pigment, (.687-.336*damp)*coat)
        wash = mix(wash, [.237, .16, .081], .372*rim*ramp(old+.71*grit, .218, -.327))
    return d, wash
