"""The cart of le Stable and the open shed that it stands under, a helm in the
speech of this county. World metres, z up.

The cart has axes of its own: X along the shafts, Y to the left of the horse
and Z up, from the middle of the axle. Its body leans forward about the axle
until the shafts lie on their trestle. The wheels do not lean with it.
"""
import numpy as np

import stable_ground as plan
from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_cart_body import stock
from holding_cart_frame import RADIUS, WIDTH, axle, wheel
from holding_rubble import PALE as CHALK
from holding_yard_forms import OAK, PALE, RIND, RUST, UP, X, Y, cut_pole, rod, stem, wrap
from holding_yard_surface import (BARK, CORD, METAL, STONE, STRAW, TIMBER, WICKER,
                                  YardGroup as Group)
from stable_heaps import ROPE, strip
from stable_stone import block, ring
from stable_straw import WORN, heaped, stalks, tints

# The parts that move together: either wheel about the axle, and the body with
# the axle, which is made fast to it.
WHEELS = {name: (f'Stable cart | {name} wheel', f'Stable cart | {name} wheel irons') for name in ('left', 'right')}
BODY = tuple('Stable cart | '+kind for kind in ('body', 'axle', 'axle irons'))
# From the axle to the ends of the shafts and to where they lie on the trestle,
# and how high its bar is over the ground.
TIPS, REST = 3.05, 2.80
BAR = .56
# The uprights of the woven sides along the body. Four of them are stout.
UPRIGHTS = np.array([-1.16, -.91, -.66, -.42, -.14, .14, .42, .66, .90, 1.14])
STOUT = (0, 3, 6, 9)
# The posts of the helm before the axle and to its left, how high the plates
# lie over its floor, and the middle and the half sizes of its roof.
POSTS = [(2.02, -1.34), (.34, -1.36), (-1.52, -1.33), (1.98, 1.38), (.30, 1.35), (-1.55, 1.38)]
PLATE = 2.04
ROOF = (.30, .01, 2.22, 1.86)


class Frame:
    """Three axes, one to a row, and the point where they meet."""

    def __init__(self, centre, rows):
        self.centre, self.rows = centre, rows

    def world(self, local):
        return self.centre+np.asarray(local) @ self.rows

    def leaning(self, angle):
        """Turned about Y so that X points further down."""
        x, y, z = self.rows
        return Frame(self.centre, np.array([x*cos(angle)-z*sin(angle), y, z*cos(angle)+x*sin(angle)]))


class Part(Group):
    """Made along the axes of a frame."""

    def __init__(self, frame, name, material=TIMBER):
        super().__init__('Stable cart | '+name, material)
        self.frame = frame

    def object(self):
        self.points = [self.frame.world(p) for p in self.points]
        return super().object()


def standing(land):
    """Both wheels rest on the ground, however it slopes across the way."""
    ahead, left = np.r_[plan.AHEAD, 0.], np.array([-plan.AHEAD[1], plan.AHEAD[0], 0.])
    a = np.linspace(-.48, .48, 97)
    y = .5*plan.TRACK*np.array([-1., 1.])[:, None, None]+np.linspace(-.44, .44, 5)[:, None]*WIDTH
    x, h = RADIUS*sin(a), -RADIUS*cos(a)
    lean = 0.
    for _ in range(9):
        p = plan.beside(x+0.*y, y*cos(lean)-h*sin(lean))
        need = (land.height(p[..., 0], p[..., 1])-y*sin(lean)-h*cos(lean)).max(axis=(1, 2))
        lean += (need[1]-need[0])/plan.TRACK
    # They have sunk in a little since it was put there.
    centre = np.r_[plan.AXLE, need.mean()-.012]
    return Frame(centre, np.array([ahead, left*cos(lean)+UP*sin(lean), UP*cos(lean)-left*sin(lean)]))


def runner(x):
    """The middle of a side beam, which runs on as a shaft: to the side and up."""
    t = np.clip((np.asarray(x, float)-1.2)/(TIPS-1.2), 0., 1.)
    return .415+.045*sin(np.pi*t)-.035*t, .122-.050*sin(.9*np.pi*t)+.022*t**2


def lean(land, frame):
    """How far the body leans until the shafts lie on the bar of the trestle."""
    angle = 0.
    for _ in range(8):
        p = frame.leaning(angle).world([REST, 0., runner(REST)[1]-.036])
        angle += (p[2]-land.height(*p[:2])-BAR)/REST
    return angle


def beam(g, sign):
    """A side beam of ash, square under the body and worked round as a shaft."""
    x = np.r_[np.linspace(-1.31, 1.15, 26), np.linspace(1.22, TIPS-.03, 34), TIPS-.012, TIPS]
    y, z = runner(x)
    t = ramp(x, 1.12, 1.9)
    end = np.r_[.93, np.ones(len(x)-3), .86, .52]
    wide, high = (np.interp(x, [1.1, 1.6, TIPS], q)*end for q in ((.047, .041, .025), (.056, .045, .027)))
    a = TAU*(np.arange(28)+.5)/28
    c, s = cos(a), sin(a)
    power = (9.-7.*t)[:, None]
    r = (abs(c)**power+abs(s)**power)**(-1./power)
    grain = noise(a*1.9+3.*sign, x[:, None]*1.1, 31)+.5*noise(a*7., x[:, None]*4., 32)
    xyz = np.stack(np.broadcast_arrays(x[:, None], sign*y[:, None]+wide[:, None]*r*c*(1.+.02*grain),
                                       z[:, None]+high[:, None]*r*s*(1.+.02*grain)), axis=-1)
    # Harness and hands have rubbed the ends of the shafts dark and smooth.
    hand = ramp(x, 1.9, 2.5)[:, None]
    tint = mix(OAK*.84, OAK*[.80, .66, .52], hand)
    g.grid(xyz, colour(tint, 1.+.16*grain), .015+.045*hand, .80-.30*hand, around=True, caps=True)
    for u in (2.36, 2.90):
        y, z = runner(u)
        rod(g, [u, sign*y-.055, z+.004], [u, sign*y+.055, z+.004], .0105, PALE*.5, sides=12, key=int(90*u), steps=4)


def bed(g):
    """Four bars across the two beams, boards on them and an iron over the axle."""
    for j, u in enumerate(UPRIGHTS[list(STOUT)]):
        stock(g, [u, -.605, .214], [u, .605, .214], .078, .086, 142+j, OAK*(.78+.05*(j % 2)), cuts=16)
        for sign in (-1., 1.):
            rod(g, [u, sign*.415, .16], [u, sign*.415, .268], .010, PALE*.5, sides=11, key=j, steps=3)
    for j in range(5):
        y = .206*(j-2.)
        stock(g, [-1.235+.02*(j % 2), y, .270], [1.205-.03*(j % 3), y, .270], .196, .028, 153+j,
              OAK*(.78+.10*sin(2.7*j)), axis=Y, cuts=24, wear=.55)
    for sign in (-1., 1.):
        path = np.array([[.074, 0., .19], [.079, 0., .10], [.079, 0., -.062], [.058, 0., -.079], [-.058, 0., -.079],
                         [-.079, 0., -.062], [-.079, 0., .10], [-.074, 0., .19]])+sign*.415*Y
        stem(g, path, .0145, RUST, sides=12, hint=Y, rough=.62, gloss=.09, key=5, oval=.42, material=METAL)


def side(g, sign, rng):
    """A woven side between the bed and a rail that runs on behind."""
    def out(z):
        return sign*(.572+.115*(np.asarray(z, float)-.21))
    thick = np.where(np.isin(np.arange(10), STOUT), .029, .0135)
    for k, u in enumerate(UPRIGHTS):
        if k in STOUT:
            top = (.985, .90, .895, .975)[STOUT.index(k)]
            stock(g, [u, out(.165), .165], [u, out(top), top], .056, .050, 171+k+int(5*sign), OAK*.76,
                  axis=X, cuts=13)
        else:
            rod(g, [u, out(.27), .27], [u+.01*sin(k), out(.835), .835], .0135, RIND*1.25, sides=12, key=k, steps=4,
                end=.011)
    stock(g, [-1.50, out(.83), .826], [1.30, out(.83), .842], .060, .048, 187+int(sign), OAK*.82, cuts=28)
    # Each rod goes before one upright and behind the next.
    steps = 4
    at = np.r_[-.055, np.linspace(0., 9., 9*steps+1), 9.055]
    knots = np.arange(10)
    x = np.interp(at, knots, UPRIGHTS)+np.r_[-.035, np.zeros(9*steps+1), .035]
    near = np.clip(np.round(at), 0, 9).astype(int)
    swing = cos(np.pi*at)*thick[near]
    for j, z in enumerate(np.arange(.305, .792, .0195)):
        r = rng.uniform(.0085, .0112)
        way = (-1.)**j
        path = np.stack((x+rng.normal(0., .006), out(z)+way*(swing+np.sign(cos(np.pi*at))*.75*r),
                         z+.004*sin(at+j)+.003*sin(3.1*at+2*j)), axis=1)
        stem(g, path, r*np.linspace(1.10, .82, len(x))[::int(way)], RIND*rng.uniform(.85, 1.75), sides=10, key=j,
             material=WICKER)


def ladder(g, foot, head, half, rungs, key, tint=OAK*.86):
    """Two rails and the rungs between them. half is its breadth below and above."""
    foot, head = np.asarray(foot, float), np.asarray(head, float)
    for sign in (-1., 1.):
        stock(g, foot+sign*half[0]*Y, head+sign*half[1]*Y, .046, .040, key+int(sign), tint, axis=Y, cuts=13)
    for j, t in enumerate(np.linspace(.12, .90, rungs)):
        p, w = foot+t*(head-foot), half[0]+t*(half[1]-half[0])
        rod(g, p-(w+.028)*Y, p+(w+.028)*Y, .0145, PALE*(.55+.10*sin(3.*j)), sides=13, key=key+j, steps=5)


def coil(g, top, away, along, key):
    """A rope hung over an upright in three turns."""
    for k in range(3):
        t = np.linspace(0., TAU, 40)
        drop, wide = .19+.022*k, .062+.013*k
        path = (top-(drop-drop*cos(t))[:, None]*UP+(wide*sin(t))[:, None]*along
                + (.036+.013*k+.010*sin(2.*t+k))[:, None]*away)
        stem(g, path, .0085, ROPE*(.70+.08*k), sides=9, key=key+k, material=CORD)


def cart(land, boxes):
    """Its wheels, its body and what they stand on. Returns the boxes that go
    when a horse is put between the shafts."""
    rng = np.random.default_rng(77)
    frame = standing(land)
    tilted = frame.leaning(lean(land, frame))
    for sign, name in ((1, 'left'), (-1, 'right')):
        for o, part in zip(wheel(frame, sign), WHEELS[name]):
            o.name = part
    for o, part in zip(axle(tilted), BODY[1:]):
        o.name = part
    g = Part(tilted, 'body')
    bed(g)
    for sign in (-1., 1.):
        beam(g, sign)
        side(g, sign, rng)
    # A low ladder closes the front, a taller one hangs out at the back.
    ladder(g, [1.155, 0., .30], [1.20, 0., .80], (.50, .555), 4, 611)
    ladder(g, [-1.205, 0., .235], [-1.50, 0., .93], (.47, .50), 4, 621)
    for sign in (-1., 1.):
        a, b = np.array([-1.47, sign*.50, .865]), np.array([-1.42, sign*.644, .828])
        stem(g, [a, a+.02*UP, .5*(a+b)-.03*UP, b+.034*UP, b+.04*sign*Y, b-.034*UP, .5*(a+b)-.05*UP, a-.02*UP],
             .0062, ROPE*.75, sides=9, key=7, material=CORD)
    coil(g, np.array([1.14, .672, .945]), Y, X, 40)
    # What is left of the last load.
    for k, (x, y) in enumerate(((-.85, .22), (-.30, -.24), (.20, .28), (.62, -.20), (.98, .16), (-1.02, -.30))):
        heaped(g, rng, 190, .30, .035, .34, (.0013, .0025),
               tints(rng, 190, (WORN, 2.), (np.array([.40, .30, .155]), 3.)), lie=.9)
        g.points[-1] = g.points[-1]*[1., .8, 1.]+[x, y, .285]
    g.object()

    # The trestle: two pairs of crossed legs, bound, and a bar in the forks.
    rest = Part(frame, 'trestle', BARK)
    p = frame.world([REST, 0., 0.])
    bar = land.height(*p[:2])+BAR-p[2]-.040
    for sign in (-1., 1.):
        for way in (-1., 1.):
            foot = np.array([REST-.25*way, sign*(.56+.02*way), 0.])
            p = frame.world(foot)
            foot[2] = land.height(*p[:2])-p[2]-.03
            head = np.array([REST+.10*way, sign*(.52+.02*way), bar+.17])
            cut_pole(rest, foot, head, .030, 41+int(3*sign+way), bark=RIND*1.2, sides=16)
        wrap(rest, np.array([REST, sign*.535, bar-.045]), UP, .052, .050, 3., .0060, .05, ROPE*.7, 13+int(sign), True)
    cut_pole(rest, np.array([REST, -.66, bar]), np.array([REST, .67, bar]), .040, 47, bark=RIND*1.35, sides=20)
    rest.object()

    chocks = Group('Stable cart | chocks', STONE)
    for k, (x, y) in enumerate(((.47, .75), (.46, -.76), (-.49, .74))):
        p = plan.beside(x, y)
        block(chocks, np.r_[p, land.height(*p)-.03], np.r_[plan.AHEAD, 0.], (.17, .24, .15), 811+k, CHALK*.72)
    chocks.object()

    shafts = []

    def bar_box(to, a, b, half):
        strip(to, plan.beside(*a), plan.beside(*b), half)
    bar_box(boxes, (-.70, 0.), (.62, 0.), .72)
    bar_box(boxes, (0., -.96), (0., .96), .08)
    for sign in (-1., 1.):
        bar_box(boxes, (-.60, .77*sign), (.60, .77*sign), .06)
        bar_box(shafts, (1.4, .22*sign), (REST, .22*sign), .23)
    bar_box(shafts, (REST, -.56), (REST, .56), .13)
    return shafts


def roof_height(a, b):
    """How high the straw lies over the poles, at shares of its half sizes."""
    r = np.maximum((abs(a)**5+abs(b)**5)**.2, 1e-6)
    lumps = noise(a*2.6, b*2.3, 71)+.5*noise(a*6.1, b*5.7, 72)
    return .17+.40*np.clip(1.-r**2.3, 0., 1.)+.055*lumps*ramp(r, 1., .8), r


def helm(land, boxes, straw):
    """Forked posts, plates in the forks, poles across them, brushwood and the
    straw that is kept up there. It is the only roof that the shed has."""
    g = Group('Stable cart | posts and poles of the helm', BARK)
    rng = np.random.default_rng(909)
    floor = plan.SHED
    for k, (ahead, left) in enumerate(POSTS):
        x, y = plan.beside(ahead, left)
        fork = np.array([*(plan.beside(ahead+rng.normal(0., .03), left+rng.normal(0., .02))), floor+PLATE-.10])
        low = np.array([x, y, land.height(x, y)-.45])
        t = np.linspace(0., 1., 12)[:, None]
        bow = .022*sin(np.pi*t)*np.r_[rng.normal(0., 1., 2), 0.]
        path = low+(fork-low)*t+bow
        size = np.interp(t[:, 0], [0., .25, 1.], [.093, .084, .074])*rng.uniform(.93, 1.08)
        stem(g, path, size, RIND*rng.uniform(1.05, 1.4), sides=22, key=30+k, rough=.86)
        across = np.array([-plan.AHEAD[1], plan.AHEAD[0], 0.])
        for way in (-1., 1.):
            s = np.linspace(0., 1., 8)[:, None]
            prong = fork+(.170*way*s**.6)*across+(.24*s+.03*way*s)*UP
            stem(g, prong, np.linspace(.054, .036, 8), RIND*1.2, sides=18, key=50+2*k+int(way > 0.), rough=.86)
        boxes.append([x-.10, y-.10, x+.10, y+.10])

    def level(ahead, left, z):
        return np.r_[plan.beside(ahead, left), floor+z]
    for k, left in enumerate((-1.345, 1.37)):
        cut_pole(g, level(-1.86, left+.02, PLATE), level(2.46, left-.02, PLATE-.03), .064, 61+k, bark=RIND*1.3,
                 sides=22)
    for k, ahead in enumerate(np.linspace(-1.74, 2.36, 15)):
        a, b = rng.uniform(1.62, 1.86, 2)
        turn = rng.normal(0., .05)
        r = rng.uniform(.034, .049)
        cut_pole(g, level(ahead-turn, -a, PLATE+.062+r), level(ahead+turn, b, PLATE+.062+r), r, 70+k,
                 bark=RIND*rng.uniform(.9, 1.7), sides=16)
    brush = Group('Stable cart | brushwood of the helm', WICKER)
    n = 150
    size, turn = rng.uniform(.5, 1.15, n), rng.normal(0., .20, n)
    ahead, left = rng.uniform(-2.08+size, 2.68-size), rng.uniform(-1.76, 1.76, n)
    t = np.linspace(-1., 1., 5)
    reach = t*size[:, None]
    flat = plan.beside(ahead[:, None]+reach*cos(turn)[:, None], left[:, None]+reach*sin(turn)[:, None])
    paths = np.concatenate((flat, floor+PLATE+.150+.045*rng.random((n, 1, 1))+.012*rng.normal(size=(n, 5, 1))),
                           axis=-1)
    stalks(brush, paths, rng.uniform(.006, .012, n), RIND*rng.uniform(.8, 2., (n, 1)), sides=6, material=WICKER)

    # The straw in one piece, and on it armfuls that the weather has greyed.
    ca, cl, ha, hl = ROOF
    base = floor+PLATE+.185

    def spot(a, b, z):
        return np.concatenate((plan.beside(ca+a*ha, cl+b*hl), base+np.asarray(z, float)[..., None]), axis=-1)
    outline = ring(1., 1., 120, 5.)
    share = np.array([.55, .86, .97, 1., .995, .97, .90, .79, .65, .49, .32, .15, .03])[:, None]
    a, b = outline[:, 0]*share, outline[:, 1]*share
    wave = .020*noise(3.*a+5., 3.*b, 73)+.012*noise(9.*a, 9.*b, 74)
    a, b = a*(1.+wave), b*(1.+wave)
    top, _ = roof_height(a, b)
    z = np.where(np.arange(len(share))[:, None] < 4, np.array([.0, -.02, .0, .07]+[0.]*9)[:, None], top)
    mass = Group('Stable cart | straw on the helm', STRAW)
    tint = colour(WORN, .62+.28*noise(a*7., b*7., 75)-.25*(z < .05))
    mass.grid(spot(a, b, z), tint, .012, .9, around=True, caps=True, uv=np.stack((a*ha+.3*z, b*hl+z), axis=-1))

    def armful(kind, a, b, size, turn=None):
        d = .06
        h, _ = roof_height(a, b)
        da = (roof_height(a+d, b)[0]-roof_height(a-d, b)[0])/(2.*d*ha)
        db = (roof_height(a, b+d)[0]-roof_height(a, b-d)[0])/(2.*d*hl)
        slope = da*plan.AHEAD+db*np.array([-plan.AHEAD[1], plan.AHEAD[0]])
        slope *= min(1., 1.2/max(np.hypot(*slope), 1e-6))
        straw.lay(kind, rng, spot(np.array(a), np.array(b), h-.01), turn, size, slope)
    for a in np.arange(-.90, .91, .145):
        for b in np.arange(-.90, .91, .185):
            armful('old straw', a+rng.normal(0., .025), b+rng.normal(0., .03), rng.uniform(.75, 1.1))
    heading = np.arctan2(plan.AHEAD[1], plan.AHEAD[0])
    rim = ring(1., 1., 600, 5.)
    away = np.roll(rim, -1, axis=0)-np.roll(rim, 1, axis=0)
    # They hang as far apart along the sides as round the corners.
    length = np.cumsum(np.linalg.norm(away*[ha, hl], axis=1))
    pick = np.searchsorted(length, np.arange(0., length[-1], .40))
    for (a, b), (da, db) in zip(rim[pick], away[pick]):
        out = heading+np.arctan2(-da*ha, db*hl)
        for h in (.13, .02):
            straw.lay('hanging straw', rng, spot(np.array(.985*a), np.array(.985*b), h+rng.normal(0., .015)),
                      out+rng.normal(0., .15), rng.uniform(.75, 1.15))
    # Two long poles lie on it against the wind.
    for k, b in enumerate((-.52, .47)):
        a = np.linspace(-1.02, 1.05, 24)
        h, _ = roof_height(np.clip(a, -.93, .93), b+.05*a)
        path = spot(a, b+.05*a, h+.045)
        stem(g, path, np.linspace(.036, .024, 24), RIND*1.5, sides=16, key=90+k, rough=.86)
    return g, brush, mass


def stores(land, boxes):
    """What hangs and lies about the helm: a ladder on two pegs and poles."""
    g = Group('Stable cart | ladder and spare poles', TIMBER)
    rng = np.random.default_rng(31)

    def level(ahead, left, z):
        return np.r_[plan.beside(ahead, left), plan.SHED+z]
    for ahead in (2.0, -1.50):
        rod(g, level(ahead, -1.30, 1.34), level(ahead, -1.52, 1.37), .016, PALE*.6, sides=12, key=3, steps=4)
    for z in (1.40, 1.76):
        stock(g, level(-1.72, -1.475, z), level(2.18, -1.475, z-.02), .052, .042, 303+int(9*z), OAK*.88, cuts=34)
    for j, ahead in enumerate(np.linspace(-1.55, 2.0, 11)):
        rod(g, level(ahead, -1.475, 1.36), level(ahead+.01, -1.475, 1.79), .0150, PALE*(.58+.1*sin(2.*j)), sides=13,
            key=320+j, steps=4)
    # Poles for the next hovel lie dry along the south side.
    for j in range(9):
        layer = (0, 0, 0, 0, 1, 1, 1, 2, 2)[j]
        left = 1.63+.092*((0, 1, 2, 3, .5, 1.5, 2.5, 1., 2.)[j]-1.5)
        ends = [plan.beside(q, left+rng.normal(0., .012)) for q in rng.uniform(1.15, 1.45, 2)*[-1., 1.]]
        z = np.array([land.height(*p) for p in ends])+.035+.075*layer
        cut_pole(g, np.r_[ends[0], z[0]], np.r_[ends[1], z[1]], rng.uniform(.035, .043), 340+j,
                 bark=RIND*rng.uniform(.9, 1.5), sides=14, material=BARK)
    strip(boxes, plan.beside(-1.35, 1.63), plan.beside(1.35, 1.63), .15)
    return (g,)


def make(land, straw):
    """Cart and helm. Returns what one cannot walk through, first what stays
    and then what lies where the horse belongs."""
    boxes = []
    shafts = cart(land, boxes)
    for g in (*helm(land, boxes, straw), *stores(land, boxes)):
        g.object()
    return boxes, shafts

