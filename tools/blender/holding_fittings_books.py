"""Restrained reading desk. The service book remains closed and uninscribed."""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, section, sin
import holding_yard_surface as surface
from holding_yard_forms import OAK, PALE, RIND, UP, X, Y, rod, stem
from holding_craft_maps import HIDE, LINEN
from holding_neighbours_forms import ELM, Group, plank, stock, turn
from holding_fittings_forms import BRASS, LATTEN, OLD, PARCHMENT, Place, strip, stud

LEATHER = np.array([.155, .039, .021])
EDGE = np.array([.49, .364, .218])
RISE = 1.099


def pedestal(site, desk):
    g = Group(site, "Cross foot and moulded support")
    for j, d in enumerate((X, Y)):
        stock(g, -d*.343+.082*UP, d*.343+.082*UP, .088, .105, 542+j, OLD*.85)
        for sign in (-1, 1):
            foot = sign*d*.278
            stock(g, foot-.066*d+.022*UP, foot+.066*d+.022*UP,
                  .067, .113, 395+sign*14, OLD)
            rod(g, foot-.011*UP, foot+.127*UP, .011, ELM*.677, end=.01,
                key=873+sign, steps=5, sides=16)
            stock(g, sign*d*.246+.094*UP, sign*d*.046+.336*UP,
                  .065, .069, 99+j+sign, OLD, np.cross(UP, d))
    column = [(.125, .096), (.128, .104), (.128, .133), (.123, .142),
              (.111, .149), (.091, .166), (.086, .185), (.091, .19),
              (.087, .197), (.074, .207), (.066, .246), (.063, .348),
              (.064, .421), (.076, .429), (.079, .437), (.076, .446),
              (.067, .45), (.066, .459), (.059, .481), (.055, .793),
              (.058, .84), (.067, .855), (.072, .861), (.071, .872),
              (.064, .884), (.067, .893), (.081, .924), (.083, .942),
              (.101, .955), (.098, .987), (.087, 1.016), (.076, 1.065)]
    turn(g, np.zeros(3), UP, column, OAK*.724, surface.TIMBER, 168,
         sides=74, jitter=.014, rough=.631)
    for sign in (-1, 1):
        p = -.161*Y+sign*.228*X+.992*UP
        stock(g, sign*.047*X+.794*UP, p, .047, .044, 191+sign, OLD, Y)
    g.object()
    board = Group(desk, "Inclined boards, battens and retaining lip")
    for sign in (-1, 1):
        plank(board, sign*Y*.124, .728, .2472, .044, 490+sign, ELM*.681)
        stock(board, [sign*.224, -.222, -.048], [sign*.224, .224, -.048],
              .058, .062, 948+sign, OLD)
        for v in (-.201, .197):
            rod(board, [sign*.224, v, -.069], [sign*.224, v, .0222],
                .0072, ELM*.718, sides=16, key=936+sign)
    stock(board, [-.243, .0, -.054], [.242, .0, -.054], .061, .089, 223, OAK*.529)
    stock(board, [-.336, -.191, .039], [.336, -.191, .039], .043, .031, 981, OLD)
    for x in (-.294, .294):
        rod(board, [x, -.191, -.021], [x, -.191, .061], .0076, ELM*.59,
            key=919, sides=18)
    board.object()


def gatherings(site):
    g = Group(site, "Gathered parchment edges", PARCHMENT)
    # Thin steps between gatherings and slight cockling under the closed boards.
    base = section(.238, .317, .0022, 15, 21, 4)
    x, y = base.T
    h = np.linspace(.0096, .0571, 53)[:, None]
    dogear = ramp(y, -.111, -.161)*ramp(x, .067, .116)
    grain = noise(h*141., (x-y)*36., 812)
    saw = .00048*cos(2.*np.pi*h/.0037)+.00027*grain
    dx = x+.00073*sin(8.*h+17.*y)+saw*np.sign(x)-.002*dogear
    dy = y+.00035*cos(7.*h+56.*x)+saw*np.sign(y)
    dz = h+.00061*grain+.00038*sin(63.*x+y*34.)-.00036*dogear
    xyz = np.stack((dx, dy, dz), axis=-1)
    dark = ramp(x, -.052, -.117)+.451*dogear
    shade = 1.+.093*grain+.063*sin(1907.*h)-.286*dark
    g.grid(xyz, colour(EDGE, shade), .015, .748+.055*grain, around=True, caps=True,
           cap_material=PARCHMENT)
    return g.object()


def binding(site):
    g = Group(site, "Calfskin over boards with raised sewing supports", HIDE)
    shape = section(.252, .333, .0036, 23, 26, 5)
    x, y = shape.T
    turn_in = np.array([-.0039, -.0017, -.0006, .0, .0, -.00045, -.0017, -.0039])
    levels = np.array([0., .00031, .0011, .0029, .0075, .0092, .0099, .0104])
    for j, foot in enumerate((.0, .0567)):
        dx = x+turn_in[:, None]*np.clip(31.*x, -1., 1.)
        dy = y+turn_in[:, None]*np.clip(31.*y, -1., 1.)
        dz = np.broadcast_to(foot+levels[:, None], dx.shape)
        leather = np.stack((dx, dy, dz), axis=-1)
        n = 18 if j else 0
        if n:
            inward = np.linspace(.964, .063, n)[:, None]
            dx = np.vstack((dx, inward*dx[-1]))
            dy = np.vstack((dy, inward*dy[-1]))
            dz = np.vstack((dz, np.broadcast_to(dz[-1], (n, len(x)))))
            leather = np.stack((dx, dy, dz), axis=-1)
        stain = .836+.211*noise(dx*21., dy*14., 670+j)
        # Touch darkens the fore-edge. Scuff and oil have raised the nap at
        # two corners and along the older fold just inside the spine.
        thumb = ramp(dx, .071, .122)*np.exp(-((dy-.011)/.041)**2)
        scuff = ramp(abs(dx)+abs(dy), .236, .287)
        crease = np.exp(-((dx+.113)/.003)**2)
        stain *= 1.-.376*thumb+.284*scuff-.367*crease
        g.grid(leather, colour(LEATHER, stain), .039+.066*thumb,
               .612+.083*scuff-.123*thumb, around=True, caps=True,
               cap_material=HIDE, end_rows=(0, n))
    # Rounded spine, raised where the attached sewing supports cross the back.
    v = np.linspace(-.164, .164, 111)[:, None]
    a = np.linspace(-.156, np.pi+.156, 25)
    bands = np.exp(-((v-np.array([-.121, -.04, .04, .121]))/.0051)**2).sum(1)[:, None]
    dx = -.121-(.012+.0038*bands)*sin(a)
    dy = np.broadcast_to(v, dx.shape)
    dz = .03355+(.032+.00087*bands)*cos(a)
    xyz = np.stack((dx, dy, dz), axis=-1)
    dye = colour(LEATHER, 1.03+.126*bands+.051*sin(9*a))
    g.grid(xyz[:, ::-1], dye[:, ::-1], .037, .576)
    for sign in (-1, 1):
        p = np.array([-.12, sign*.161, .0335])
        a = np.linspace(-.164, np.pi+.164, 32)
        line = p-X*(.011*sin(a))[:, None]+UP*(.027*cos(a))[:, None]
        stem(g, line, .00238, [.354, .254, .161], sides=12, hint=Y, key=221,
             material=LINEN)
    # Narrow rubbed rules, without invented text or armorial attribution.
    for d in (.0, .004):
        x, y = .101-d, .139-d
        path = np.array([[-x, -y], [x, -y], [x, y], [-x, y], [-x, -y]])
        for a, b in zip(path, path[1:]):
            rod(g, np.r_[a, .067], np.r_[b, .067], .00074, LEATHER*.526,
                key=707, sides=8, steps=6, rough=.578)
    return g.object()


def closures(site):
    g = Group(site, "Leather clasps, latten mounts and studs", LATTEN)
    for sign in (-1, 1):
        p = sign*.086*Y
        path = p+np.array([[.067, 0., .068], [.077, 0., .068], [.107, 0., .068],
                           [.124, 0., .068], [.128, 0., .064], [.128, 0., .051],
                           [.128, 0., .022], [.128, 0., .009], [.126, 0., .007]])
        strip(g, path, Y, .014, .0028, LEATHER*.747, 782+sign, HIDE, .038, .59)
        join = p+np.array([[.069, .0, .0695], [.074, .0, .0695],
                           [.082, .0, .0695], [.087, .0, .0695]])
        strip(g, join, Y, [.009, .017, .017, .012], .00175,
              BRASS, 336+sign, LATTEN, .173, .586)
        for u in (.074, .082):
            stud(g, p+u*X+.0702*UP, UP, .00219, 734, True)
        catch = p+np.array([[.1258, .0, .004], [.129, .0, .005],
                            [.129, .0, .012], [.129, .0, .0195], [.128, .0, .023]])
        strip(g, catch, Y, [.013, .017, .017, .016, .009], .0023,
              BRASS*.818, 569+sign, LATTEN, .157, .574)
        stud(g, p+.1301*X+.0083*UP, X, .00268, 919, True)
        for side in (-1, 1):
            xy = np.array([.102*side, .14*sign, .0668])
            turn(g, xy, UP, [(.0074, -.0001), (.0076, .0006), (.0068, .0013),
                             (.0052, .0014), (.003, .0011)], BRASS*.828,
                 LATTEN, 914+side+sign, sides=31, rough=.601, gloss=.158)
            stud(g, xy+.0013*UP, UP, .0031, 786, True)
    return g.object()


def reading(boxes):
    site = Place("Reading desk", [7.746, 1.406, .055], (-Y, X, UP))
    angle = .422
    axes = [X, Y*cos(angle)+UP*sin(angle), UP*cos(angle)-Y*sin(angle)]
    desk = site.child(site.name, UP*RISE, axes)
    pedestal(site, desk)
    book = desk.child("Service book", np.array([-.041, -.0093, .02191]),
                      (X, Y, UP))
    gatherings(book)
    binding(book)
    closures(book)
    site.cover(boxes, .744, .701, 2)
