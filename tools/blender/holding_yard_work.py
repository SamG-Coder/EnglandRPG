"""Fuel, splitting place, wooden rake and grain still in the straw."""
import numpy as np

import holding_yard_surface as surface
from holding_yard_surface import YardGroup as Group
from aperture_craft import TAU, basis, colour, cos, ring, sin, timber
from holding_yard_forms import (IRON, OAK, PALE, RIND, RUST, STRAW, UP, X, Y,
                                cut_pole, foot, lump, rectangle, rod, stem, wrap)


def cord(ground, boxes):
    """A small raised supply. Cross sleepers on stobs bridge the grade."""
    g = Group("Fuel | ringed billets on two raised sleepers")
    rng = np.random.default_rng(40111)
    x, y = -20.93, 14.64
    ends = [x-1.064, x+1.064]
    top = max(ground.height(u, y+.264) for u in ends)+.138
    for k, j in enumerate((-.264, .264)):
        a, b = [np.array([u, y+j, top-.041]) for u in ends]
        timber(g, a, b, .084, .083, k+331, udir=UP, cuts=(28, 4, 4),
               weather=.49, bevel=.006, tint=OAK*.8)
        for ix, u in enumerate(ends):
            root = foot(ground, u+.048*(-1)**ix, y+j, .09)
            head = np.array([root[0]+.018*(-1)**ix, y+j, top+.705+.052*k])
            cut_pole(g, root, head, .059, 151+k*24+ix, sides=10)
            wrap(g, root+UP*(top-.049-root[2]), UP, .071, .069,
                 3., .006, .031, PALE*.54, 37+ix+2*k, True)
        mid = foot(ground, x, y+j, .046)
        cut_pole(g, mid, [x, y+j, top-.065], .092, 911+k, sides=10)
    # Centre distances are derived from the diameter. A new course
    # beds down between neighbours, losing one round at each end.
    pitch = .15
    for course in range(6):
        n = 12-course
        for m in range(n):
            u = x+pitch*(m-(n-1)*.5)
            j = y+rng.uniform(-.036, .043)
            z = top+.069+.1205*course
            left = np.array([u, j-rng.uniform(.341, .45), z])
            right = np.array([u+rng.uniform(-.011, .011), j+rng.uniform(.34, .411),
                              z+rng.uniform(-.007, .008)])
            cut_pole(g, left, right, rng.uniform(.074, .081), key=81+13*course+m,
                     bark=RIND*rng.uniform(.74, 1.32), sap=PALE*rng.uniform(.63, 1.21),
                     sides=14, split=course == 5 and m%2 == 0)
    # Thinner branch fuel is bundled separately for carrying.
    for row in (-1, 1):
        center = np.array([x, y+.191*row, top+.852])
        for j in range(19):
            az = j*TAU/6 if j <= 6 else (j+.5)*TAU/12
            r = 0. if j == 0 else (.05 if j <= 6 else .097)
            p = center+r*(Y*cos(az)+UP*sin(az))
            radius = rng.uniform(.027, .033)
            rod(g, p-rng.uniform(.42, .73)*X, p+rng.uniform(.45, .63)*X,
                radius, RIND*rng.uniform(.74, 1.33), key=66*j+row,
                end=radius*.82, steps=6, material=surface.BARK, bow=UP*rng.uniform(-.008, .008))
            g.colours[-1][:, :3] = PALE*.76
            g.colours[-2][:, :3] = PALE*.77
        for dx in (-.303, .281):
            wrap(g, center+X*dx, X, .121, .121, 2., .006, .022, PALE*.55, 4+row, True)
    boxes.append(rectangle([[ends[0], y-.43], [ends[1], y+.43]], .077))
    return g.object()


def axe(g, centre):
    """A short haft through an iron eye, the edge driven just into the block."""
    _, haft, z, _ = basis([.816, -.373, .363], UP)
    side = np.cross(z, haft)
    eye = centre+.129*z
    # A series of forged sections, flared along the edge at the heel.
    levels = np.array([-.144, -.137, -.121, -.079, -.038, -.023, -.012])
    half = np.array([.069, .069, .064, .046, .033, .029, .028])
    thick = np.array([.0014, .003, .006, .010, .015, .021, .024])
    t = np.arange(16)*TAU/16.
    position = (eye+z*levels[:, None]+haft*np.array([.011, .011, .01, .009, .006, .002, 0.])[:, None])
    offset = ((half[:, None]*cos(t))[:, :, None]*haft+
              (thick[:, None]*sin(t))[:, :, None]*side)
    # The edge rises very slightly at either end of its arc.
    xyz = position[:, None]+offset+.009*UP*cos(t)[:, None]**2
    polished = np.linspace(1., 0., len(levels))[:, None]
    rgb = colour(RUST, 1.-.18*cos(3*t)+.62*polished)
    g.grid(xyz, rgb, .24+.24*polished, .55-.26*polished, around=True, caps=True, material=surface.METAL)
    g.material = surface.METAL
    ring(g, eye, haft, .031, .063, .0182, IRON*1.35, sides=28)
    rod(g, eye+.02*z, eye+.055*z, .024, IRON*1.6, end=.022,
        sides=12, steps=4, rough=.5, gloss=.23, oval=1.13)
    g.material = surface.TIMBER
    t = np.array([-.044, -.041, -.025, .03, .065, .11, .21, .38, .47, .519, .543, .556])
    path = eye+t[:, None]*haft+(.011*sin(t*11.)-.009*sin(t*6.))[:, None]*z
    radii = [.016, .0188, .019, .0187, .021, .020, .018, .017, .018, .021, .019, .015]
    stem(g, path, radii, PALE*.69, sides=22, oval=.89, hint=z, rough=.57, key=139)
    rod(g, eye-.044*haft-.011*z, eye-.044*haft+.011*z, .002,
        RIND, sides=5, key=6)


def block(ground, boxes):
    g = Group("Splitting place | checked stump, axe and loose billets")
    waste = Group("Cleft wood | splinters, curls and bark offcuts", surface.END)
    rng = np.random.default_rng(54489)
    x, y = -20.56, 13.086
    p = foot(ground, x, y, .09)
    q = p+.539*UP
    cut_pole(g, p, q, .238, 369, sides=72, bark=RIND*.77, sap=PALE*.69)
    boxes.append(rectangle([p], .236))
    axe(g, q-.014*Y-.016*X)
    for j in range(17):
        # Slits follow the ragged end of the cut trunk.
        a = rng.uniform(-.34, .62)
        d = X*cos(a)+Y*sin(a)
        mid = q+rng.uniform(-.11, .093)*Y+rng.uniform(-.092, .072)*X
        p0 = mid-d*rng.uniform(.031, .082)
        p1 = mid+d*rng.uniform(.03, .069)
        stem(g, [p0, mid, p1], [.0006, .0026, .0005], RIND*.74, sides=5, key=214+j)
    for j, (dx, dy) in enumerate(((-.56, .143), (-.73, .2), (-.87, .26),
                                  (.52, .425), (.674, .44))):
        r = .051+.014*(j%3)
        p = foot(ground, x+dx, y+dy-.243, -.76*r)
        q = foot(ground, x+dx+.042, y+dy+.184, -.72*r)
        cut_pole(g, p, q, r, key=403+j, sides=10, split=True)
    for j in range(113):
        a = rng.uniform(0., TAU)
        r = .263+rng.random()**1.6*.75
        c = foot(ground, x+cos(a)*r, y+sin(a)*r*.813, .002)
        direction = X*cos(a+1.5)+Y*sin(a+1.5)
        width = rng.uniform(.004, .019)
        long = rng.uniform(.024, .136)
        t = np.linspace(-.5, .5, 5)
        path = c+t[:, None]*direction*long+UP*(.003+width*t*t*1.62)[:, None]
        stem(waste, path, width*np.array([.12, .73, 1., .77, .23]),
             (RIND if j%4 == 0 else PALE)*rng.uniform(.64, 1.14), sides=5,
             key=j, hint=np.cross(direction, UP), oval=.22)
    return [g.object(), waste.object()]


def rake(ground, boxes):
    """A long wooden rake on the outside end of the fuel rack."""
    g = Group("Rake | fitted head with ten worn wooden teeth")
    origin = foot(ground, -19.598, 14.203)
    head = origin+.088*UP
    direction = -.249*X+.138*Y+UP
    _, direction, across, normal = basis(direction, Y)
    tip = head+1.496*direction
    rod(g, head-.056*direction, tip, .0225, PALE*.78, sides=11,
        end=.017, key=717, steps=12, bow=.014*Y)
    timber(g, head-.336*across, head+.336*across, .061, .049, 39,
           udir=normal, tint=OAK, bevel=.004, cuts=(25, 4, 4), weather=.34)
    for j, t in enumerate(np.linspace(-.292, .292, 10)):
        p = head+across*t
        rod(g, p-.035*normal, p+.104*normal-.043*direction, .0083,
            OAK*1.28, sides=7, key=31+j, end=.0055)
    for sign in (-1, 1):
        p = head+direction*.31
        rod(g, p, head+across*(sign*.214), .009, OAK*.93,
            key=23+sign, sides=7, steps=5, bow=-normal*.022)
    wrap(g, head+.295*direction, direction, .029, .028, 3., .003, .021, RIND, 27)
    boxes.append(rectangle([tip, head+across*.34, head-.34*across], .041))
    return g.object()


def bundle(g, p, q, key, rng, stalks=66):
    """A bound mass of straw with distinct loose stalks and ears against the sky."""
    length, axis, x, y = basis(q-p)
    a = np.arange(22)*TAU/22.
    t = np.array([0., .034, .132, .29, .46, .522, .582, .722, .843, .904])
    width = np.array([.18, .17, .161, .145, .121, .103, .113, .142, .126, .088])
    wiggle = .04*sin(6*a+key)+.066*cos(a*5+key+t[:, None])
    shift = (.026*sin(t*np.pi+key)-.026*sin(key))[:, None]*x
    centre = p+axis*(t*length)[:, None]+shift
    radial = x*cos(a)[:, None]+y*sin(a)[:, None]
    xyz = centre[:, None]+radial*((1.+wiggle)*width[:, None])[:, :, None]
    xyz[:, :, 2] += (.031*cos(4*a+key))*ramp_ends(t)[:, None]
    shade = .87+.124*cos(8*a+key)-.1*sin(a*9+key+t[:, None])+.13*t[:, None]
    g.grid(xyz, colour(STRAW, shade), .018, .79, around=True, caps=True)
    wrap(g, centre[5], axis, .116, .117, 3., .0087, .045, STRAW*.67, key, True)
    for k in range(stalks):
        angle = k*2.39976
        r = rng.uniform(.92, 1.115) if k < stalks*.68 else rng.uniform(.24, .84)
        d = x*cos(angle)+y*sin(angle)
        tangent = x*sin(angle)-y*cos(angle)
        ray = centre+width[:, None]*r*d
        ray += (rng.uniform(-.018, .021)*(t-.51)**2*4)[:, None]*tangent
        ray[0] += rng.uniform(-.054, .044)*axis
        if stalks < 66:
            ray[0] -= .083*axis
        ray[-1] += rng.uniform(-.012, .133)*axis
        ray[-1] += rng.uniform(.013, .075)*d
        size = rng.uniform(.0028, .005)
        tint = STRAW*rng.uniform(.68, 1.29)
        stem(g, ray[[0, 2, 4, 5, 7, 8, 9]], size, tint, sides=4,
             key=key+k, hint=tangent)
        if k%2:
            top = ray[-1]+axis*rng.uniform(.048, .10)+d*.037
            stem(g, [ray[-1], ray[-1]*.73+top*.27, ray[-1]*.27+top*.73, top],
                 [.0027, .0089, .0078, .001], tint*.96, sides=5,
                 key=k, hint=tangent)


def ramp_ends(t):
    return np.maximum(0., 1.-np.minimum(t, .904-t)/.151)


def sheaves(ground, boxes):
    """A pair of small stooks still awaiting removal to cover."""
    g = Group("Barn side | two stooks of tied grain", surface.STRAW)
    rng = np.random.default_rng(9091)
    for j, x in enumerate((-17.925, -16.267)):
        points = []
        for k in range(3):
            for sign in (-1, 1):
                u = x+(k-1)*.391+rng.uniform(-.022, .028)
                y = 7.153+sign*rng.uniform(.267, .318)
                root = foot(ground, u, y, .023)
                top = root+UP*rng.uniform(1.061, 1.169)-sign*.196*Y+.049*(1-k)*X
                points.append(root)
                bundle(g, root, top, 3+12*j+2*k+sign, rng)
        boxes.append(rectangle(points, .205))
    for j in range(85):
        x = rng.uniform(-18.63, -15.48)
        y = rng.uniform(7.481, 7.914)
        offset = rng.uniform(-.204, .167)
        a = foot(ground, x, y)
        b = foot(ground, x+offset, y+rng.uniform(.029, .17))
        rod(g, a, b, .0024, STRAW*rng.uniform(.54, 1.13), sides=4,
            end=.0013, bow=.008*UP, key=j)
    return g.object()


def work(ground, boxes):
    return [cord(ground, boxes), *block(ground, boxes), rake(ground, boxes), sheaves(ground, boxes)]
