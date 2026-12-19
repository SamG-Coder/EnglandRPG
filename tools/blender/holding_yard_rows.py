"""Two contextual West Row yards, each with an independent route to the lane."""
import numpy as np

import holding_yard_surface as surface
from holding_yard_surface import YardGroup as Group
from aperture_craft import TAU, basis, colour, cos, mix, noise, ramp, sin, timber
from holding_yard_forms import (OAK, PALE, RIND, STRAW, UP, X, Y, cut_pole,
                                foot, lump, rectangle, rod, stem, wrap)
from holding_yard_gate import hurdle

CHALK = np.array([.47, .402, .314])


def chalk(g, p, u, w, h, d, key, tint, slope, cope=False):
    # Broken corners, a narrow bearing, a broader shoulder and a chipped head.
    v = np.cross(UP, u)
    s = np.array([-.8, -.22, .76, .98, 1., .85, .21, -.63, -1., -.98])
    t = np.array([-.95, -1., -.98, -.62, .6, .96, 1., .94, .65, -.71])
    z = np.array([0., .103, .267, .743, .911, 1.])[:, None]
    dent = sin(4.31*key+s*7.+2.*t+z*3.)
    crag = cos(.89*key-t*5.+s*3.+z*4.)
    cross = .988+.039*crag+.069*dent-.095*(2.*z-1.)**6
    x = w*.5*s*cross
    y = d*.5*t*(cross+.062*crag)
    rise = z*h+.012*crag+.006*dent+slope*x
    if cope:
        rise += z*(.038*(1.-t*t)+.014*cos(key*.455)*t)
    xyz = p+u*x[:, :, None]+v*y[:, :, None]+UP*rise[:, :, None]
    rain = .18*cos(1.37*key+t*2.+s+z*2.)
    # Uneven chalk, chips at joints, and weathering of the exposed edge.
    pore = cos(83.*x+5.*crag+key)*sin(62.*y+3.*dent+key)
    wet = .10*ramp(z, .67, 1.) if cope else .12*ramp(z, .47, .0)
    rgb = colour(tint, .78+.18*z+.101*dent+.086*crag+rain+.137*pore-wet)
    g.grid(xyz, rgb, .012+.002*crag, .817+.049*dent, around=True, caps=True, material=surface.STONE)


def wall(g, ground, start, end, rng, boxes):
    """Two battered faces bedded against a rubble heart, tied by through stones."""
    length, along, _, _ = basis(end-start)
    transverse = np.cross(UP, along)
    count = round(length/.36)
    distance = np.linspace(0., length, count*2+1)
    lateral = .05*sin(distance*.97+start[1])+.021*sin(2.33*distance)
    centre = start+distance[:, None]*along+lateral[:, None]*transverse
    level = ground.height(centre[:, 0], centre[:, 1])
    # Let courses follow the hillside with modest local steps rather than
    # manufacturing a flat bench or retaining edge.
    bed = np.convolve(np.pad(level, 1, mode='edge'), [.21, .58, .21], mode='valid')
    seam = .021*sin(distance*1.68)
    heights = np.stack([bed+z+seam+.016*sin(distance*2.18+3*j)
                        for j, z in enumerate((-.097, .091, .239, .389, .538, .668))])
    core = np.array([[-.146, -.127], [.146, -.127], [.123, .552], [-.123, .552]])
    xyz = centre[:, None]+transverse*core[:, 0, None]+UP*(bed+seam)[:, None, None]+UP*core[:, 1, None]
    g.grid(xyz, [.187, .145, .108], .009, .864, around=True, caps=True)
    for row in range(5):
        coping = row == 4
        for side in ((0,) if coping else (-1, 1)):
            n = round(count*(1.17 if coping else rng.uniform(.91, 1.14)))
            run = np.r_[0., np.cumsum(rng.uniform(.729, 1.39, n))]
            run *= length/run[-1]
            for j, (a, b) in enumerate(zip(run, run[1:])):
                k = int(rng.integers(1, 8000))
                u = (a+b)*.5
                lo = np.interp(u, distance, heights[row])
                hi = np.interp(u, distance, heights[row+1])
                gradient = np.diff(np.interp([a, b], distance, bed))[0]/(b-a)
                off = np.interp(u, distance, lateral)+side*(.154-.009*row)
                p = start+u*along+(off+rng.uniform(-.016, .016))*transverse+(lo-.013)*UP
                colour_shift = rng.uniform(.714, 1.148)
                tint = CHALK*colour_shift
                if k%11 == 0:
                    tint = np.array([.261, .171, .095])
                if row == 0:
                    tint *= .75
                chalk(g, p, along, b-a+.022, hi-lo+.027,
                      rng.uniform(.492, .59) if coping else rng.uniform(.209, .255),
                      k, tint, gradient, coping)
    for j in (0, -1):
        # A bonded terminal face covers the ends of both wythes.
        p = centre[j]+along*(.031 if j else -.031)
        for k in range(4):
            chalk(g, p+(heights[k, j]-.008)*UP, along, .148, .19,
                  .499-.016*k, 953+k+17*j, CHALK*(.81+.108*cos(k)), 0.)
    for p, q in zip(centre[:-1:14], list(centre[14::14])+[centre[-1]]):
        boxes.append(rectangle([p, q], .335))
    for j in range(count//2):
        side = 1 if j%4 else -1
        p = start+rng.uniform(.0, length)*along+transverse*side*rng.uniform(.251, .48)
        r = rng.uniform(.032, .095)
        lump(g, foot(ground, *p[:2], .012), r, r*.74, r*.67, CHALK*rng.uniform(.48, .89), 129+j)


def repair(ground, boxes):
    """Working stone and a three-legged low stool beside the southern house."""
    g = Group("South tools | three-legged stool, maul and spare wall stone")
    x, y = -6.92, -7.917
    centre = foot(ground, x, y)+.433*UP
    cut_pole(g, centre-.053*UP, centre, .193, 625, sides=18)
    for j in range(3):
        a = TAU*j/3+.084
        d = X*cos(a)+Y*sin(a)
        p = foot(ground, x+.206*d[0], y+.206*d[1], .022)
        rod(g, p, centre+.112*d+.003*UP, .026, OAK, 8, end=.02, key=803+j, steps=4)
    a = centre+.042*X-.036*Y+.057*UP
    cut_pole(g, a-.105*Y, a+.115*Y, .063, 376, bark=OAK*.73, sides=11)
    rod(g, a+.021*X, a-.37*X-.023*Y-.052*UP, .018, PALE*.78, 9,
        end=.015, key=72, steps=6)
    rng = np.random.default_rng(2705)
    for k in range(9):
        p = foot(ground, -6.15+.365*(k%3), -7.49-.273*(k//3), .021)
        chalk(g, p, X, rng.uniform(.28, .37), rng.uniform(.14, .27), .219, 730+k,
              CHALK*rng.uniform(.73, 1.13), -.036)
    boxes.extend([rectangle([centre], .23), [-6.34, -8.188, -5.205, -7.336]])
    return g.object()


def hood(g, low, high, x0, x1, y0, y1):
    """A light single-pitch covering carried on the rack. Cut fringe at the drip."""
    # Close a thin irregular section over the purlins. The face runs
    # down the slope, the pale cut ends turn under a smoke-dark soffit.
    x = np.linspace(x0, x1, 139)[:, None]
    t = np.r_[np.linspace(0., 1., 9), 1., 1., np.linspace(1., 0., 28), 0., 0.][None]
    lift = np.r_[np.zeros(9), .31, .84, np.ones(28), .82, .29][None]
    lumpiness = noise(x*4.8, t*2.4, 830)
    fibre = noise(47.*x+.54*t, t*8., 831)
    wear = noise(9.6*x, t*5.5, 832)
    jog = .017*lumpiness+.012*wear+.009*fibre
    edge = ramp(t, .094, .017)
    y = y0+(y1-y0)*t+jog+.016*lift-edge*(.054*lift+.021*fibre)
    z = (low+(high-low)*(y-y0)/(y1-y0)+.238*lift+.015*lumpiness+
         lift*(.025*wear+.014*fibre+.023*cos(t*23.+.52*lumpiness)))
    coords = np.stack((x+.011*wear, y, z), axis=-1)
    stain = ramp(.53*lumpiness+.48*wear+.16*fibre, -.44, .57)
    tint = mix([.366, .241, .116], [.139, .088, .042], stain*.82)
    tint = mix([.117, .065, .029], tint, lift)
    tint = mix(tint, [.482, .319, .139], edge*(.69-.49*lift))
    g.grid(coords, colour(tint, 1.+.168*fibre+.119*wear),
           .014, .876, around=True, caps=True, material=surface.STRAW)
    # Loose straws along the cut lower margin and bleached ends on the face.
    pitch = Y+UP*(high-low)/(y1-y0)
    rng = np.random.default_rng(832)
    for k in range(287):
        u = rng.uniform(x0, x1)
        t = rng.uniform(-.068, .014)
        root = np.array([u, y0+t, low+.103+rng.uniform(-.068, .073)])
        toe = root-pitch*rng.uniform(.059, .157)
        tip = root+pitch*rng.uniform(.29, .777)
        rod(g, toe, tip, rng.uniform(.0029, .0068), STRAW*rng.uniform(.58, .963),
            end=.002, key=k, sides=4, steps=5, material=surface.STRAW, bow=.024*UP)
    for j, w in enumerate((.198, .749)):
        a = np.array([x0-.019, y0+w*(y1-y0), low+w*(high-low)+.209])
        path = np.linspace(a, a+X*(x1-x0+.038), 20)
        path[:, 2] += .017*sin(np.arange(20)*1.34+j)
        stem(g, path, .016, OAK*.63, sides=7, key=993+j)
        for k in (1, 9, 18):
            pos = path[k]
            wrap(g, pos, X, .019, .019, 2., .0037, .016, PALE*.66, k)
            rod(g, pos+.019*Y, pos+.019*Y-.308*UP, .0036, PALE*.53, sides=5)


def shelter(ground, boxes):
    """Open freestanding rack for rods kept dry. The south edge sheds into bare ground."""
    g = Group("North shelter | straw over spars and forked posts")
    stored = Group("North stores | spare rods and a tied bundle")
    x0, x1 = -15.004, -12.336
    y0, y1 = 31.216, 32.186
    low = max(ground.height(u, y0) for u in (x0, x1))+1.226
    high = low+.623
    for k, (y, z) in enumerate(((y0, low), (y1, high))):
        for j, x in enumerate((x0, x1)):
            foot_point = foot(ground, x, y, .081)
            tip = np.array([x, y, z])
            cut_pole(g, foot_point, tip+.031*UP, .065, 44+k*4+j, sides=11)
            rod(g, tip-.306*UP, tip+.08*Y+.112*UP, .034, RIND,
                end=.024, sides=8, key=719+j)
            wrap(g, tip, UP, .073, .079, 3., .0067, .046, PALE*.53, 87+k+j, True)
        cut_pole(g, np.array([x0-.144, y, z+.045]), np.array([x1+.144, y, z+.045]),
                 .057, key=338+k, sides=12)
    for j, x in enumerate(np.linspace(x0-.035, x1+.031, 8)):
        p = np.array([x, y0, low+.132])
        q = np.array([x, y1, high+.132])
        rod(g, p-.157*(q-p), q+.174*(q-p), .034, OAK*.75, key=902+j, steps=5,
            sides=8, bow=-.012*UP)
    drop = (high-low)/(y1-y0)
    for k, t in enumerate(np.linspace(-.05, 1.113, 6)):
        p = np.array([x0-.131, y0+(y1-y0)*t, low+.19+(high-low)*t])
        rod(g, p, p+(x1-x0+.261)*X, .024, OAK*.72, sides=8, key=693+k, steps=7)
    hood(g, low+.211-.256*drop, high+.211+.224*drop, x0-.223, x1+.223,
         y0-.256, y1+.224)
    # Sway braces sit clear of the open face and the stored length of wood.
    for x, sign in ((x0, 1), (x1, -1)):
        rod(g, [x, y1-.039, high-.537], [x+.613*sign, y1-.039, high+.019],
            .041, OAK*.81, key=41, sides=8, end=.035)
    rng = np.random.default_rng(758)
    for x in (x0+.414, x1-.414):
        a = foot(ground, x, y0+.133, -.057)
        b = foot(ground, x, y1-.116, -.039)
        cut_pole(stored, a, b, .071, 927, sides=9)
    for j in range(4):
        for k in range(6-j):
            p = np.array([x0+.167, y0+.217+.115*k+.057*j, 0.])
            q = np.array([x1-.182, p[1]+rng.uniform(-.031, .031), 0.])
            p[2] = ground.height(x0+.414, p[1])+.153+.09*j
            q[2] = ground.height(x1-.414, q[1])+.151+.09*j
            cut_pole(stored, p, q, rng.uniform(.056, .067), 440+7*j+k,
                     bark=RIND*rng.uniform(.86, 1.359), sides=9)
    for t in (.31, .69):
        x = x0+t*(x1-x0)
        middle = np.array([x, (y0+y1)*.5, ground.height(x, (y0+y1)*.5)+.296])
        # A band across the store, with tied, hanging tails against the front.
        wrap(stored, middle, X, .351, .189, 1.97, .0067, .029, STRAW*.57,
             594+int(10*t), True)
    boxes.append([x0-.178, y0-.14, x1+.18, y1+.137])
    return [g.object(), stored.object()]


def neighbours(ground, boxes):
    rng = np.random.default_rng(136809)
    chalkwork = Group("South return | capped chalk and packed rubble", surface.STONE)
    for start, end in (((-.14, -19.63), (-.14, -12.408)),
                       ((-.14, -8.186), (-.14, -.114)),
                       ((-.361, -19.62), (-21.055, -19.62))):
        wall(chalkwork, ground, np.r_[start, 0.], np.r_[end, 0.], rng, boxes)
    north = Group("North hurdles | a lower return beside the opening", surface.WICKER)
    for start, end, n in (((-.074, 20.031), (-.09, 27.798), 4),
                          ((-.107, 31.623), (-.297, 39.71), 4),
                          ((-.298, 39.71), (-11.765, 39.685), 6)):
        points = np.linspace(np.r_[start, 0.], np.r_[end, 0.], n+1)
        points[1:-1, :2] += rng.uniform(-.091, .091, (n-1, 2))
        for j, (p, q) in enumerate(zip(points, points[1:])):
            hurdle(north, ground, p, q, rng.uniform(.683, .922), rng, 802+7*j, False)
            boxes.append(rectangle([p, q], .103))
    return [chalkwork.object(), repair(ground, boxes), north.object(), *shelter(ground, boxes)]
