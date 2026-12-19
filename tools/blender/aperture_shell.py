"""Roof and compacted ground for directional occlusion checks in the test bay."""

from math import pi

import numpy as np

from aperture_craft import Group, noise, ramp, cos, sin, mix, colour, timber, tube, quads, TAU
from aperture_board import surface

OAK = (.158, .082, .039)
CANE = (.196, .115, .047)
DARK = (.137, .071, .032)
FALL = .81


def ground():
    g = Group("Floor | trodden earth and chalk fines")
    x, y = np.meshgrid(np.linspace(-2.20, 2.20, 161), np.linspace(-4.46, .09, 167))
    large = noise(x*2.4, y*2.9, 73)
    wear = noise(x*7+large, y*8, 788)
    grit = noise(x*38, y*26, 109)
    dust = noise(x*32, y*54, 533)
    tread = ramp(abs(y+2.15+.08*wear+.23*sin(4*x)), .88, .22)
    dry = ramp(.64*wear-.48*grit+.73*large+.28*dust, .28, 1.)
    apron = ramp(y+.054*wear, -.93, -.19)
    d = .007*large+.005*wear+.004*grit-.012*tread+.015*apron
    tint = mix([.211, .143, .086], [.422, .352, .239], .66*dry+.17*apron)
    rgb = colour(tint, .93+.18*wear+.21*grit+.23*dust-.17*tread)
    g.grid(np.stack([x, y, d], axis=-1), rgb, .011+.014*tread, .77+.12*grit-.19*tread)
    earth = surface(g.object())

    def project(x, y):
        return earth.ray_cast((x, y, 1.), (0., 0., -1.))[0].z

    # Stubble and small angular chips concentrate near the wall and the two
    # feet, away from the swept approach. Roots of stems enter the tread.
    rng = np.random.default_rng(708)
    g = Group("Margins | short stems and embedded chalk chips")
    for x, y, count, radius in [
        (-1.30, -.94, 41, .39), (-.73, -1.12, 34, .41), (-.53, -1.403, 14, .21),
        (.339, -.99, 25, .22), (1.275, -.415, 50, .34), (1.58, -1.82, 37, .365),
        (.035, -2.437, 24, .46), (-1.37, -2.683, 28, .41)
    ]:
        for i in range(count):
            a = rng.uniform(0., TAU)
            r = radius*rng.uniform(.18, 1.)
            u, v = x+r*cos(a), y+r*sin(a)
            p = np.array([u, v, project(u, v)])
            if rng.random() < .46:
                w = rng.uniform(.003, .014)*(1.+.5*cos(a))
                t = np.array([-.4, .122, .645])[:, None]
                phi = np.arange(5)[None, :]*TAU/5
                b = w*rng.uniform(.81, 1.25, (3, 5))*(1.-1.74*t*t)
                h = w*t*(.76+.38*sin(phi*2+.5))
                g.grid(p+np.stack([b*cos(phi), b*.72*sin(phi), h], axis=-1),
                       colour([.397, .321, .225], rng.uniform(.58, 1.44)), around=True, caps=True)
            else:
                alpha = a+pi*.5+rng.uniform(-.42, .42)
                length = rng.uniform(.041, .143)
                uu, vv = u+length*cos(alpha), v+length*sin(alpha)
                q = np.array([uu, vv, project(uu, vv)])
                tube(g, p, q, rng.uniform(.0011, .0028), colour([.33, .199, .074], rng.uniform(.7, 1.36)),
                     sides=4, key=312+i, end=.00081, bend=(0., .003, rng.uniform(.001, .005)))
    g.object()


def trusses(g):
    """Two paired curved blades on the chalk base. Dimensions are test choices."""
    for i, x in enumerate([-1.834, 1.792]):
        side = 1-2*i
        for j in [-1, 1]:
            y = -2.20+j*2.082
            p = np.array([x, y, .382])
            q = np.array([x+.017*side, -2.20, 3.795])

            def bend(t):
                path = t*t*(1.59-.59*t)
                return (t-path)*(y+2.20)*np.array([0., 1., 0.])

            key = 79+24*i+j
            timber(g, p, q, .186, .222, key, udir=(1, 0, 0), bevel=.022,
                   tint=OAK, knot=True, wander=.006, crook=bend, cuts=(46, 6, 7))
            # Both ends of the tie carry wall plates. The collar closes the apex.
            for z in (1.977, 3.263):
                t = (z-p[2])/(q[2]-p[2])
                d = p+(q-p)*t+bend(t)
                tube(g, d-[.13, 0., 0.], d+[.13, 0., 0.], .016, CANE,
                     sides=8, key=key+8)
        for z, reach, width in [(1.977, 2.192, .16), (3.263, .88, .147)]:
            xb = x+.076*side
            timber(g, (xb, -2.2+reach, z), (xb, -2.2-reach, z+.002),
                   width, .155, 78+i, tint=DARK, bevel=.015, wander=.004, cuts=(24, 5, 6))
    timber(g, (-2.08, -2.20, 3.845), (2.09, -2.20, 3.847),
           .174, .171, 27, tint=DARK, bevel=.017, wander=.004, cuts=(31, 5, 4))


def binder(g, centre, along, up):
    """A bent withy encircling a lath and rafter, visible only on the near roof."""
    a = np.arange(15)[:, None]*TAU/15
    phi = np.arange(5)[None, :]*TAU/5
    across = np.array([1., 0., 0.])
    oblique = across+.65*along
    c = (centre+(.082*cos(a))[..., None]*oblique +
         (.038+.114*sin(a))[..., None]*up)
    radial = cos(a)[..., None]*oblique+sin(a)[..., None]*up
    cross = np.cross(oblique, up)
    xyz = c+.0046*(cos(phi)[..., None]*radial-sin(phi)[..., None]*cross)
    first = g.first
    g.grid(xyz, (.252, .146, .060), .011, .76, around=True)
    join = quads(2, 5, True)
    join[join < 5] += (len(a)-1)*5
    join[join < 10] -= 5
    g.faces.append(join+first)


def covering():
    g = Group("Canopy | smoke-darkened straw over battens")
    for side in [1, -1]:
        n = 188 if side == 1 else 58
        m = 41 if side == 1 else 24
        x, distance = np.meshgrid(np.linspace(-2.25, 2.24, n), np.linspace(-.10, 2.38, m))
        y = -2.20+distance*side
        courses = noise(x*5, distance*2, 129+side)
        fibres = noise(x*51+.6*courses, distance*3, 728+side)
        z = 4.138-FALL*distance+.019*fibres+.017*courses
        if side == 1:
            x, y, z = x[:, ::-1], y[:, ::-1], z[:, ::-1]
            fibres, courses = fibres[:, ::-1], courses[:, ::-1]
        tint = colour([.161, .084, .032], .89+.47*fibres+.31*courses)
        g.grid(np.stack((x, y, z), axis=-1), tint)
    # Sparse, distinct stems turn down through the laps of the coating. Each
    # enters the coat or crosses a batten. Keep slender tips on the room side.
    rng = np.random.default_rng(614)
    for i in range(29):
        x = rng.uniform(-1.96, 1.93)
        d = rng.integers(5)*.329+.162
        for _ in range(rng.integers(3, 8)):
            offset = rng.uniform(-.071, .066)
            u = d+rng.uniform(.104, .199)
            v = d-rng.uniform(.101, .225)
            a = (x+offset, -u, 2.412+u*FALL)
            b = (x+offset+rng.uniform(-.021, .021), -v, 2.292+v*FALL-rng.uniform(.005, .062))
            tube(g, a, b, rng.uniform(.0028, .0054), colour(CANE, rng.uniform(.72, 1.41)),
                 end=.0016, key=97+i, sides=4, bend=(0., -.017, -.034))
    g.object()


def rafters():
    covering()
    g = Group("Roof | cropped crucks, common rafters and purlins")
    trusses(g)
    for side in [1, -1]:
        y0 = -2.20+side*2.20
        y = y0-side*.059
        timber(g, (-2.08, y, 2.125), (2.09, y, 2.134), .194, .171, 197+side,
               bevel=.017, wander=.007, tint=OAK, cuts=(96, 8, 11))
        timber(g, (-2.08, y0-side*1.431, 3.168), (2.09, y0-side*1.426, 3.165),
               .171, .179, 437+side, bevel=.020, tint=OAK, wander=.006, cuts=(57, 7, 6))
        for i, x in enumerate(np.arange(-1.645, 1.673, .464)):
            timber(g, (x, y, 2.245), (x+.026*cos(i), -2.20, 3.98), .104, .115, 315+i,
                   tint=OAK, bevel=.023, wander=.010, cuts=(24, 3, 3))
            if side == 1:
                along = np.array([0., -1., FALL])/np.hypot(1., FALL)
                up = np.array([0., FALL, 1.])/np.hypot(1., FALL)
                for d in [.196, .854]:
                    binder(g, np.array([x+.026*cos(i)*d/2.20, -d, 2.20+FALL*d]), along, up)
        for i in range(7):
            d = i*.329+.162
            tube(g, (-2.08, y0-side*d, 2.311+d*FALL), (2.07, y0-side*d, 2.325+d*FALL),
                 .036, CANE, sides=9, key=182+i, bend=(0., -.011, -.012))
    g.object()
    upright()


def upright(segments=2):
    """Only the near post uses the optional fine section."""
    g = Group("Upright | near occlusion edge and prop")
    timber(g, (-.493, -1.429, -.02), (-.461, -1.433, 3.061), .076, .087, 135,
           bevel=.009, tint=OAK, cuts=(110, 12, 10), knot=True, wander=.0025,
           segments=segments)
    timber(g, (-.627, -1.432, 3.054), (-.296, -1.431, 3.057), .107, .062, 107,
           bevel=.006, tint=OAK, cuts=(13, 5, 4))
    timber(g, (-.483, -1.428, 2.478), (-1.082, -1.429, 3.091), .079, .074, 12,
           udir=(0., 1., 0.), bevel=.009, tint=OAK, wander=.003, cuts=(18, 5, 5),
           crook=lambda t: sin(pi*t)*np.array([.046, 0., .056]))
    tube(g, (-.485, -1.39, 2.503), (-.485, -1.49, 2.507), .010, CANE, sides=10)
    return g.object()
