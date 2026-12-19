"""A working boundary for the E1 trial. Local metres U, V and up.

W1 pp. 315–317 support chalk boundaries, other forms of enclosure and one
socketed stone elsewhere at Wharram. The arrangement here is a hypothesis.
See docs/engineering/holding/east-yard.md. This module never alters terrain.
"""
import numpy as np

from aperture_craft import TAU, colour, noise, ramp, timber
from holding_yard_forms import OAK, PALE, RIND, UP, X, Y, cut_pole, lump, rod, stem, wrap
from holding_yard_gate import gatepost, hurdle
from holding_yard_surface import BARK, CORD, STONE, TIMBER, WICKER, YardGroup


CHALK = np.array([.415, .371, .287])
CORDAGE = np.array([.217, .151, .069])
PIVOT = np.array([-7.915, 4.675, 0.])
LENGTH = 2.098
FALL = .088
OPEN = np.pi/2.+.027


class Yard:
    """Build at the plot origin. Transform the actual points before export."""

    def __init__(self, ground):
        self.ground = ground
        self.site = ground.green.plots["E1"]
        if self.site not in ground.green.active or (self.site.length, self.site.width) != (11., 4.5):
            raise ValueError("The East Row yard needs E1 and its graded approaches")
        self.boxes = []

    def height(self, u, v):
        return self.ground.height(*self.site.xy(u, v))-self.site.centre[2]

    def foot(self, u, v, lift=0.):
        return np.array([u, v, self.height(u, v)+lift])

    def finish(self, *groups):
        for g in groups:
            xyz = np.concatenate(g.points)
            xyz[:, 0], xyz[:, 1] = self.site.xy(*xyz[:, :2].T)
            xyz[:, 2] += self.site.centre[2]
            g.points = [xyz]
            obj = g.object()
            obj["holding_plot"] = self.site.key

    def edge(self, a, b, radius):
        # A single box around an oblique panel would block the gate.
        a, b = np.asarray(a)[:2], np.asarray(b)[:2]
        n = max(1, int(np.ceil(np.linalg.norm(b-a)/.302)))
        xy = np.column_stack(self.site.xy(*np.linspace(a, b, n+1).T))
        lo = np.minimum(xy[1:], xy[:-1])-radius
        hi = np.maximum(xy[1:], xy[:-1])+radius
        self.boxes.extend(np.column_stack((lo, hi)).tolist())


def _packing(yard, g, u, v, radius, count, rng):
    for j in range(count):
        a = (j+rng.uniform(-.35, .35))*TAU/count
        d = radius*rng.uniform(.83, 1.29)
        x, y = u+d*np.cos(a), v+d*np.sin(a)
        r = radius*rng.uniform(.145, .418)
        p = yard.foot(x, y, -.085*r)
        lump(g, p, r, .83*r, .72*r, CHALK*rng.uniform(.41, .92),
             j+int(10*u), sides=9, material=STONE)


def sill(yard):
    """Low edge of the open leaf after sweeping the actual sloping entrance."""
    a = np.linspace(0., OPEN, 83)
    run = np.linspace(0., LENGTH+.06, 57)[:, None]
    x = PIVOT[0]+run*np.cos(a)
    y = PIVOT[1]-run*np.sin(a)
    return float(np.max(yard.height(x, y)+FALL*run))+.076


def _socket(g, yard, toe, rng):
    """One drilled pivot seat. Continue over its rim and down inside the cup."""
    a = np.arange(40)*TAU/40.
    ca, sa = np.cos(a), np.sin(a)
    # A water-rounded block with the stone surface worn smooth at the bore.
    base = yard.height(*PIVOT[:2])-.12
    row = np.array([base, .83*base+.17*toe, toe-.059, toe-.036,
                    toe-.026, toe-.023, toe-.025, toe-.030, toe-.042,
                    toe-.089, toe-.099, toe-.103])[:, None]
    size = np.array([.119, .161, .163, .148, .122, .085, .065, .049, .044,
                     .044, .038, .022])[:, None]
    chip = ramp(size, .056, .143)
    grain = .047*np.sin(3.*a)+.081*np.sin(5.*a+.31)+.029*np.cos(9.*a+12.*row)
    curve = (1.-.6*chip)*size*(1.+chip*grain)
    dx = curve*ca+size*.70*chip*np.sign(ca)*abs(ca)**.54
    dy = curve*sa+size*.82*chip*np.sign(sa)*abs(sa)**.54
    z = row+chip*(.011*np.sin(a+.22)+.005*np.cos(4.*a-16.*row))
    xyz = PIVOT+np.stack((dx, dy, z), axis=-1)
    grit = noise(48.*dx, 39.*dy+row*8., 652)
    rubbed = (1.-chip)*ramp(row, toe-.092, toe-.042)
    rgb = colour([.304, .236, .157], (.87+.09*grit+.21*grain)*
                 (.57+.43*ramp(row, base, toe-.051))*(1.-.48*rubbed))
    g.grid(xyz, rgb, .015+.039*rubbed, .816-.326*rubbed+.046*grit,
           around=True, caps=True, cap_material=STONE)
    _packing(yard, g, *PIVOT[:2], .193, 10, rng)


def _gate(yard, rng):
    leaf = YardGroup("E1 yard | pegs, rails and lifted heel", TIMBER)
    bed = YardGroup("E1 yard | hollowed socket and foot stones", STONE)
    knot = YardGroup("E1 yard | upper eye and latch bight", CORD)
    toe = sill(yard)
    _socket(bed, yard, toe, rng)
    pivot_post = PIVOT-.205*X+.038*Y
    latch = PIVOT+(LENGTH+.185)*X+.018*Y
    for j, p in enumerate((pivot_post, latch)):
        root = yard.foot(*p[:2], -.24)
        tip = p+(toe+1.29-.166*j)*UP+.017*Y-.007*X
        gatepost(leaf, root, tip, 816+21*j)
        _packing(yard, bed, *p[:2], .167, 11, rng)
        yard.edge(p, p, .14)
    yard.edge(PIVOT, PIVOT, .169)
    along = np.cos(OPEN)*X-np.sin(OPEN)*Y
    across = np.cross(UP, along)

    def rail(u, z, y=0.):
        return PIVOT+u*along+y*across+(toe+z-FALL*u)*UP

    # Round heel and head remain integral with the vertical hanging stile.
    rod(leaf, rail(0., -.102), rail(0., .048), .0345, OAK*.81,
        sides=20, key=811, steps=11, end=.041)
    rod(leaf, rail(0., .976), rail(0., 1.164), .041, OAK*.71,
        sides=20, key=813, steps=10, end=.037)
    for j, at in enumerate((0., LENGTH)):
        timber(leaf, rail(at, -.009), rail(at, 1.01-.023*j),
               .102-.016*j, .091-.012*j, 830+j, udir=along, tint=OAK*.72,
               cuts=(25, 7, 6), weather=.39, outside=True, knot=True, wander=.0016)
    for j, (at, width) in enumerate(((.09, .095), (.376, .064), (.599, .061), (.875, .091))):
        timber(leaf, rail(.041, at), rail(LENGTH-.034, at), width, .059, 859+j,
               udir=UP, cuts=(42, 6, 4), weather=.43, outside=True, knot=True,
               tint=OAK*(.674+.035*j), wander=.0024,
               crook=lambda t: -.009*np.sin(np.pi*t)*UP)
        for end in (0., LENGTH):
            rod(leaf, rail(end, at, -.054), rail(end, at, .054), .0097, PALE*.61,
                key=826+j, sides=12, end=.0092)
    timber(leaf, rail(.013, .084, .051), rail(LENGTH-.023, .887, .051),
           .073, .043, 864, udir=UP, tint=OAK*.68, cuts=(33, 5, 4),
           weather=.38, outside=True, knot=True)
    for end, at in ((.013, .084), (LENGTH-.023, .887)):
        rod(leaf, rail(end, at, .003), rail(end, at, .083), .011, PALE*.59,
            key=890, sides=12, end=.009)
    # The upper withy eye runs round the gudgeon and jamb below a short pin.
    pin = pivot_post+(toe+1.114)*UP
    rod(leaf, pin-.169*Y, pin+.149*Y, .017, OAK*.65, sides=16, end=.015, key=891)
    centre = (PIVOT+pivot_post)*.5+(toe+1.067)*UP
    a = np.linspace(0., 7.2*np.pi, 122)
    path = (centre+X*np.where(np.cos(a) > 0., .143, .224)[:, None]*np.cos(a)[:, None]
            +Y*.108*np.sin(a)[:, None]+UP*(.0022*a-.024)[:, None])
    stem(knot, path, .0082, CORDAGE*.81, sides=9, key=892, hint=UP)
    wrap(knot, centre+.107*Y, X, .037, .023, 2., .0042, .022, CORDAGE*.68, 893, True)
    p = latch+(toe+.62)*UP
    rod(leaf, p-.18*Y, p+.142*Y, .014, OAK*.81, sides=16, end=.011, key=894)
    horn = rail(LENGTH, .798, .11)
    rod(leaf, horn-.183*across, horn+.046*across+.015*UP, .016, OAK*.88,
        sides=16, end=.014, key=895)
    wrap(knot, horn, across, .018, .018, 3., .0046, .028, CORDAGE, 896)
    a = np.linspace(0., TAU, 63)
    bight = (horn-.001*UP+.012*np.sin(a*2.)[:, None]*across+
             .042*np.sin(a)[:, None]*along+.209*(np.cos(a)-1.)[:, None]*UP)
    stem(knot, bight, .0053, CORDAGE*.92, key=897, hint=across)
    yard.edge(PIVOT, rail(LENGTH+.04, 0.), .107)
    yard.finish(leaf, bed, knot)


def _stone(g, centre, normal, length, width, row, grade, tint, key):
    """Broken arrises over an uneven bedding plane with a slight inward batter."""
    angle = np.arange(16)*TAU/16.+.19
    along = np.array([normal[1], -normal[0]])
    a = np.cos(angle)
    b = np.sin(angle)
    a = np.sign(a)*abs(a)**.417
    b = np.sign(b)*abs(b)**.417
    t = np.array([0., .127, .35, .697, .89, 1.])[:, None]
    fracture = noise(a*.92+t*.24, b*1.85+t*.307, key)
    step = .5+.5*np.cos(3.6*a-4.7*b+key)
    chip = (.14+.21*step+.065*fracture)*ramp(t+.092*fracture, .76, .98)
    size = (1.-chip+.046*fracture-.147*(1.-t)**5)
    x = .5*(length+.036)*a*size
    y = .5*width*b*(size+.064*fracture)
    xy = centre+x[:, :, None]*along+y[:, :, None]*normal
    bottom = grade(x)+np.array([-.148, .057, .212, .382])[row]
    z = bottom+t*(.241 if row == 0 else .198)+.009*fracture+.005*np.sin(4.*a+key)
    xyz = np.concatenate((xy, z[:, :, None]), axis=2)
    patina = .75+.19*t+.156*fracture+.115*np.sin(6.*a+key*.63+2.*t)
    if row == 0:
        patina *= .69+.31*ramp(t, .41, .84)
    dark = .55*ramp(fracture+.4*step, .62, 1.14)
    rgb = colour(tint, patina)*(1.-dark[:, :, None]*[.85, .62, .88])
    g.grid(xyz, rgb, .009+.01*step, .824+.041*fracture,
           around=True, caps=True, cap_material=STONE)


def _bank(yard, rng):
    """A short return across the upper edge and down the exposed terrace break."""
    g = YardGroup("E1 yard | chalk cheeks above the scarp", STONE)
    rubble = YardGroup("E1 yard | spalls and fallen packing", STONE)
    outline = np.array([[2.98, 4.48], [4.03, 4.32], [6.74, 3.97],
                        [7.71, 3.55], [8.03, 2.72], [8.14, 1.14],
                        [8.103, -.92], [8.12, -2.39], [8.05, -4.83],
                        [8.15, -6.5], [8.025, -7.91]])
    ss = np.r_[0., np.cumsum(np.linalg.norm(np.diff(outline, axis=0), axis=1))]
    tangent = np.gradient(outline, ss, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    normals = np.stack((-tangent[:, 1], tangent[:, 0]), axis=1)
    for start, stop in zip(outline, outline[1:]):
        yard.edge(start, stop, .239)
    grades = np.linspace(0., ss[-1], 98)
    heights = yard.height(*(np.interp(grades, ss, v) for v in outline.T))
    heights = np.convolve(np.pad(heights, 2, mode="edge"), [.07, .21, .44, .21, .07], "valid")
    for row, span in enumerate((.471, .364, .412, .304)):
        n = int(np.ceil(ss[-1]/span))
        s = np.r_[0., np.cumsum(rng.uniform(.64, 1.27, n))]
        s *= ss[-1]/s[-1]
        for j, (left, right) in enumerate(zip(s, s[1:])):
            mid = .5*(left+right)
            if row >= 2 and (mid < .63 or mid > ss[-1]-.79):
                continue
            if row == 3 and not (3.6 < mid < 7.7 or 8.9 < mid < 13.78):
                continue
            centre = np.array([np.interp(mid, ss, v) for v in outline.T])
            normal = np.array([np.interp(mid, ss, v) for v in normals.T])
            normal /= np.linalg.norm(normal)
            # Through-stones bind the two faces at intervals. A narrow
            # outer face leans back against the thicker course below it.
            faces = (-1., 1.) if row in (0, 1, 2) and (j+row)%4 != 0 else (0.,)
            for side in faces:
                shift = -.018*row+side*(.137-.009*row)+rng.uniform(-.021, .021)
                width = .523-.031*row
                width *= rng.uniform(.88, 1.14)*(.511 if side else 1.)
                tint = CHALK*rng.uniform(.63, 1.12)
                if rng.random() < .088:
                    tint *= [.67, .56, .43]
                _stone(g, centre+shift*normal, normal, right-left, width, row,
                       lambda run: np.interp(run+mid, grades, heights), tint,
                       int(rng.integers(17, 1611)))
            if row == 0 and (j%3 == 1 or mid < .78 or mid > ss[-1]-.63):
                for _ in range(rng.integers(4, 11)):
                    d = rng.uniform(.19, .51)*rng.choice([-1., 1.])
                    x, y = centre+normal*d+rng.uniform(-.31, .31)*normal[::-1]*[1., -1.]
                    p = yard.foot(x, y)
                    size = rng.uniform(.017, .081)
                    lump(rubble, p, size*1.2, size, .71*size, CHALK*rng.uniform(.64, 1.23),
                         int(rng.integers(0, 812)), sides=9)
    yard.finish(g, rubble)


def _rails(yard, g, rng):
    """A lighter run of forked posts protects the drop beside the low bay."""
    line = np.array([[-8.48, .91], [-8.547, -.63], [-8.64, -2.49],
                     [-8.61, -4.41], [-8.566, -6.07]])
    roots = np.column_stack((line, yard.height(*line.T)))
    for j, p in enumerate(roots):
        sign = -1. if j%2 else 1.
        tip = p+rng.uniform(.68, .84)*UP+sign*.043*X
        cut_pole(g, p-.136*UP, tip, rng.uniform(.046, .061), 1151+j)
        fork = p+.335*UP
        rod(g, fork, tip-.113*X-.133*UP, .027, OAK*.64, end=.018,
            key=1164+j, bow=.013*Y, steps=5)
        if j:
            q = roots[j-1]
            yard.edge(q, p, .118)
            for k, at in enumerate((.312, .539)):
                shift = (.049 if not k else -.049)*X
                rod(g, q+at*UP+shift+.09*Y, p+at*UP+shift-.11*Y,
                    .034-.004*k, OAK*rng.uniform(.61, .81), key=1181+3*j+k,
                    bow=rng.uniform(.015, .050)*X-.033*UP, end=.027-.004*k, steps=13)
        wrap(g, p+.54*UP-.009*X, UP, .084, .062, 2.63, .0055, .037,
             CORDAGE*.67, 1214+j, True)


def _boundary(yard, rng):
    woven = YardGroup("E1 yard | renewed rods at the lane ends", WICKER)
    shade = YardGroup("E1 yard | low woven turn towards the croft", WICKER)
    poles = YardGroup("E1 yard | forked posts along the lower bay", BARK)

    def panels(line, height, near):
        for j, (a, b) in enumerate(zip(line, line[1:])):
            key = int(rng.integers(213, 1247))
            hurdle(woven if near else shade, yard, np.r_[a, 0.], np.r_[b, 0.],
                   height*rng.uniform(.91, 1.08), rng, key, near)
            yard.edge(a, b, .105)

    # Neither leaf nor rail intrudes on the second, direct approach.
    panels([(-5.52, 4.62), (-3.73, 4.75), (-2.14, 4.77)], .769, True)
    panels([(.048, 4.782), (1.55, 4.67), (3.015, 4.49)], .691, True)
    panels([(-8.204, 4.719), (-8.343, 2.908), (-8.463, .982)], .75, True)
    _rails(yard, poles, rng)
    panels([(-8.56, -6.13), (-8.37, -7.88), (-8.14, -9.493),
            (-6.38, -9.63), (-4.486, -9.529), (-2.481, -9.399)], .654, False)
    panels([(.409, -9.32), (2.264, -9.103), (4.08, -9.006), (5.89, -8.998),
            (7.629, -8.671), (8.081, -7.95)], .607, False)
    yard.finish(woven, shade, poles)


def _stock(yard, rng):
    """Coppice rods kept off the wet earth below the service bay eaves."""
    g = YardGroup("E1 yard | forked rest and pared repair rods", BARK)
    x, y = -3.947, -3.264
    left, right = x-.737, x+.737
    for j, u in enumerate((left, right)):
        base = yard.foot(u, y, -.118)
        top = np.array([u+.031*j, y+.177, .564-.039*j])
        cut_pole(g, base-.099*Y, top, .047, 1259+j)
        side = np.array([u-.027, y-.193, .524+.018*j])
        rod(g, .66*base+.34*top, side, .042, RIND*.92, 14,
            end=.032, key=1263+j, steps=7, bow=.021*Y)
    along = np.linspace(-1., 1., 13)
    for j in range(25):
        a = j*2.39996
        r = .0188*np.sqrt(j)
        u = 1.168*along+rng.uniform(-.182, .18)
        taper = rng.uniform(.013, .021)
        v = (r*np.cos(a)*(1.+.44*along**4)+.013*np.sin(3.*along+2.*a)
             +.044*along**3*np.sin(3.*a))
        z = (.357+r*np.sin(a)*(1.+.38*along**4)-.013*np.cos(4.*along+a)
             -.026*along**4+.015*along*np.sin(a*2.))
        line = np.column_stack([u+x, v+y, z])
        woody = PALE*.75 if j in (2, 11, 17) else RIND*rng.uniform(.76, 1.57)
        width = taper*(1.-.18*along*(-1.)**j)
        stem(g, line, width, woody, sides=10, key=1301+j, oval=.954, hint=UP)
        if j in (9, 15, 21, 24):
            p = line[11]
            rod(g, p, p+.168*X+.083*UP-.041*Y, .008, woody, key=1311+j, end=.002)
    for j, dx in enumerate((-.58, .435)):
        wrap(g, np.array([x+dx, y, .356]), X, .099, .102, 3.2, .0056,
             .045, CORDAGE*.76, 1326+j, True)
    yard.edge((left-.59, y), (right+.59, y), .204)
    yard.finish(g)


def make(ground):
    """Build E1’s working boundary after the terrain pass and before planting."""
    yard = Yard(ground)
    rng = np.random.default_rng(136894)
    _gate(yard, rng)
    _bank(yard, rng)
    _boundary(yard, rng)
    _stock(yard, rng)
    return yard.boxes
