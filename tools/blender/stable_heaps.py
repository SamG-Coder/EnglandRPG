"""The dunghill and the haystack of le Stable. World metres, z up."""
import numpy as np

import holding_rick as rick
import stable_ground as plan
from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_yard_forms import PALE, UP, stem
from holding_yard_surface import CORD, EARTH, METAL, STONE, STRAW, TIMBER, YardGroup as Group
from stable_straw import HAY

ROPE = np.array([.33, .245, .142])
# Iron that is never cleaned.
RUSTY = np.array([.105, .066, .044])
# The dunghill: along the wall from and to, and how far it reaches into the
# yard. Its north end is dug away up to a face.
HEAP = (4.05, 6.55, 1.5)
DUG = 4.50
FORK = (4.86, .50)
# The haystack: its middle, the two ways that its cut faces look, a quarter
# apart, how far from the middle the knife went and the bench that it left.
STACK = np.array([1.50, -66.5])
CUTS = np.array([-1.75, -1.75+.5*np.pi])
DEEP, BENCH = .15, .56
EAVES, TOP = 1.42, 2.34


def strip(boxes, a, b, half):
    """A slanted obstacle as a row of small boxes along the axes."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    count = max(1, int(np.ceil(np.linalg.norm(b-a)/.24)))
    d = np.abs(b-a)/count*.5
    for k in range(count):
        c = a+(b-a)*(k+.5)/count
        boxes.append([*(c-d-half).tolist(), *(c+d+half).tolist()])


class Dunghill:
    """Spent bedding thrown out against the wall, forkful upon forkful. The
    old side is black and wet, what was thrown last is still straw."""

    def __init__(self, land):
        self.land = land
        rng = np.random.default_rng(919)
        a, b, reach = HEAP
        n = 130
        big = np.clip(rng.lognormal(-2.15, .48, n), .055, .30)
        self.fork = np.column_stack((
            rng.uniform(DUG, b-.1, n), reach*rng.uniform(0., .95, n), big*rng.uniform(.9, 1.5, n), big,
            rng.uniform(0., np.pi, n), big*rng.uniform(.18, .42, n), rng.random(n)))

    def body(self, u, v):
        """The heap without its forkfuls."""
        a, b, reach = HEAP
        u, v = u+.12*noise(v*2.1, u*2.3, 2), v+.14*noise(u*2.4, v*1.7, 4)
        s, t = abs(u-.5*(a+b))/(.5*(b-a)), np.maximum(v/reach, 0.)
        z = .74*np.clip(1.-s**2.4, 0., 1.)*np.clip(1.-t**1.7, 0., 1.)
        z = z+.17*np.exp(-((u-5.25)/.50)**2-((v-.30)/.42)**2)*np.clip(1.-t, 0., 1.)
        face = ramp(u+.05*noise(v*5.3, 0.*v, 6)+.02*noise(v*17., z*30., 7), DUG-.05, DUG+.07)
        left = .035+.055*np.clip(noise(u*4., v*4., 8), 0., 1.)
        return z*face+(1.-face)*np.minimum(z, left)*ramp(u, a-.05, a+.2), face

    def at(self, u, v):
        """Height over the ground, how fresh it is and where it was dug."""
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        z, face = self.body(u, v)
        lift, fresh = np.zeros_like(z), np.full_like(z, .32)
        for u0, v0, ru, rv, turn, high, tone in self.fork:
            du, dv = u-u0, v-v0
            p = (du*cos(turn)+dv*sin(turn))/ru
            q = (dv*cos(turn)-du*sin(turn))/rv
            r = np.hypot(p, q)*(1.+.22*noise(2.1*p+9.*tone, 2.3*q, 11))
            dome = high*np.sqrt(np.clip(1.-r*r, 0., 1.))
            top = dome > lift
            lift, fresh = np.where(top, dome, lift), np.where(top, tone, fresh)
        rough = .5*noise(u*8.7, v*9.1, 5)+.3*noise(u*19., v*21., 6)+.2*noise(u*43., v*39., 7)
        inside = ramp(z, .03, .20)
        return z+inside*(.8*lift+.020*rough), fresh, face, rough

    def world(self, u, v, z):
        x, y = plan.xy(u, -plan.HALF+.06-v)
        return np.stack(np.broadcast_arrays(x, y, self.land.height(x, y)+z), axis=-1)


def dunghill(land, boxes, straw):
    heap = Dunghill(land)
    g = Group('Stable yard | dunghill', EARTH)
    a, b, reach = HEAP
    u = np.r_[np.linspace(a-.28, DUG-.09, 22)[:-1], np.linspace(DUG-.09, DUG+.11, 26)[:-1],
              np.linspace(DUG+.11, b+.34, 128)]
    v = np.linspace(0., reach+.42, 100)
    uu, vv = np.meshgrid(u, v, indexing='ij')
    z, fresh, face, rough = heap.at(uu, vv)
    xyz = heap.world(uu, vv, z)
    side = 4.*face*(1.-face)
    old = np.clip(.75-fresh+.55*ramp(z, .32, .05)+.25*rough, 0., 1.)
    tint = mix([.074, .051, .028], [.031, .022, .013], old)
    layer = .5+.5*noise(z*41., vv*2.3, 12)
    tint = mix(tint, mix([.028, .020, .012], [.074, .050, .027], layer), np.clip(1.3*side, 0., 1.))
    wet = np.clip(.8*old+.5*side-.35, 0., 1.)
    # The straw lies across the heap here and along it there.
    lie = np.stack((vv+.13*noise(uu*1.9, vv*1.9, 13), uu+z), axis=-1)
    lie = np.where((side > .3)[..., None], np.stack((z, vv), axis=-1), lie)
    # Beyond its foot the sheet goes under the ground.
    g.grid(xyz-.05*ramp(z, .05, .0)[..., None]*UP, colour(tint, 1.+.45*rough), .013+.020*wet, .92-.26*wet,
           uv=lie, material=STRAW)
    rng = np.random.default_rng(920)

    def armful(kind, u, v, size, proud=.0):
        d = .05
        h = [heap.at(np.array(q[0]), np.array(q[1]))[0] for q in ((u, v), (u+d, v), (u-d, v), (u, v+d), (u, v-d))]
        q = heap.world(np.array(u), np.array(v), h[0]+proud)
        along, away = (h[1]-h[2])/(2.*d), (h[3]-h[4])/(2.*d)
        slope = along*plan.SOUTH-away*plan.EAST
        slope *= min(1., 1.35/max(np.hypot(*slope), 1e-6))
        straw.lay(kind, rng, q, size=size, slope=slope)
    # No forkful lies far from the next, so that little shows of what is under
    # them. Over the edge of the face hangs what the fork did not take.
    for u in np.arange(DUG+.09, b+.36, .165):
        for v in np.arange(.05, reach+.36, .165):
            u1, v1 = u+rng.uniform(-.07, .07)*(u > DUG+.1), v+rng.uniform(-.07, .07)
            high, tone, _, _ = heap.at(np.array(u1), np.array(v1))
            if high > .035:
                kind = 'fresh' if tone > .88 else 'spent' if tone > .44 else 'rotten'
                armful(kind, u1, v1, rng.uniform(.55, 1.1))
            elif high > .002:
                armful(('spent', 'trodden')[rng.integers(2)], u1, v1, rng.uniform(.4, .7))
    # What fell off lies trodden round its foot and before the face.
    for k in range(30):
        s = rng.uniform(a-.25, b+.35) if k < 17 else rng.uniform(a-.05, DUG-.02)
        t = reach*(1.02+.13*rng.random()) if s > DUG else reach*rng.uniform(.05, 1.05)
        armful(('trodden', 'spent', 'rotten')[k % 3], s, t, rng.uniform(.5, .95))
    # Ends of straw stand out of the face.
    out = float(np.arctan2(-plan.SOUTH[1], -plan.SOUTH[0]))
    near = np.linspace(DUG-.16, DUG+.24, 90)
    for v in np.arange(.07, reach*.93, .15):
        for h in np.arange(.07, .80, .12):
            v1, h1 = v+rng.uniform(-.075, .075), h+rng.uniform(-.05, .05)
            rise = np.maximum.accumulate(heap.at(near, np.full_like(near, v1))[0])
            if rise[-1] > h1+.03:
                u = np.interp(h1, rise, near)
                straw.lay('dug', rng, heap.world(np.array(u), np.array(v1), h1), out+rng.normal(0., .35),
                          rng.uniform(.6, 1.15))
    # Nobody walks up on it.
    edges, deep = np.linspace(a+.05, b-.05, 9), np.linspace(0., reach, 80)
    whole = np.clip(1.-(abs(.5*(edges[:-1]+edges[1:])-.5*(a+b))/(.5*(b-a)))**2.7, 0., 1.)
    for s, e, w in zip(edges[:-1], edges[1:], whole):
        far = deep[.84*w*np.clip(1.-(deep/reach)**1.9, 0., 1.) > .05].max()-.12
        for d in np.append(np.arange(.12, far, .24), far):
            strip(boxes, plan.xy(s, -plan.HALF-d), plan.xy(e, -plan.HALF-d), .12)
    return g, *dung_fork(heap)


def dung_fork(heap):
    """A fork with three irons in a wooden head, driven into the top by its
    last user."""
    wood = Group('Stable yard | dung fork', TIMBER)
    iron = Group('Stable yard | irons of the dung fork', METAL)
    # The head is just above the straw.
    foot = heap.world(np.array(FORK[0]), np.array(FORK[1]), heap.at(np.array(FORK[0]), np.array(FORK[1]))[0]-.045)
    d = np.array([*(.16*plan.SOUTH+.13*plan.EAST), 1.])
    d /= np.linalg.norm(d)
    side = np.cross(d, np.r_[plan.EAST, 0.])
    side /= np.linalg.norm(side)
    t = np.linspace(0., 1., 23)[:, None]
    neck = foot+.10*d
    # Dark where the hands go, and thick where the head is.
    grip = 1.-.45*ramp(abs(t-.62), .26, .05)
    stem(wood, neck+1.31*t*d+.013*np.sin(np.pi*1.3*t)*side,
         .0172-.002*t[:, 0]+.007*ramp(t[:, 0], .10, .0), colour(PALE*.62, grip), sides=16, key=4)
    bar = np.linspace(-1., 1., 13)[:, None]
    stem(wood, neck+.118*bar*side+.006*UP, .0165-.004*abs(bar[:, 0])**3, PALE*.42, sides=14, key=1)
    for s in (-1., 0., 1.):
        stem(iron, neck+.103*s*side-.30*t*d, np.linspace(.0068, .003, len(t)), RUSTY, sides=9, key=5, rough=.66,
             gloss=.07)
    return wood, iron


def stack_radius(a, z, out=0.):
    """How far the stack reaches from its middle, whether the knife went there
    and how far it would reach if it had not."""
    c, s = cos(a), sin(a)
    body = np.interp(z, [0., .10, .45, 1., EAVES], [.84, .92, .97, 1., .99])
    # It was trodden down in courses. Each bulges a little by itself.
    part = z/.262+.16*noise(1.5*c+3., 1.5*s, 15)
    course = np.floor(part)
    part = part-course
    body = body+.034*noise(2.1*c+3.7*course, 2.1*s-1.9*course, 16)+.040*np.sin(np.pi*part)**.7
    cap = np.interp(z, [EAVES-.04, EAVES, 1.60, 1.86, 2.10, 2.25, TOP], [1.06, 1.075, .93, .66, .37, .17, .02])
    cap = cap+.028*noise(1.8*c, 1.8*s+2.3*z, 17)*ramp(z, TOP, TOP-.3)
    r = np.where(z < EAVES-.03, body, cap)+.028*noise(1.4*c+5., 1.4*s, 18)*ramp(z, TOP, TOP-.3)
    deep = np.where(z > BENCH, DEEP, 9.)
    # A quarter is gone. Its two faces meet in a corner near the middle.
    knife = np.zeros_like(r)
    for k, way in enumerate(CUTS):
        rough = .010*noise(7.*r*sin(a-way), 13.*z, 19+k)
        knife = np.maximum(knife, (deep+rough)/np.maximum(cos(a-way), 1e-3))
    return np.minimum(r, knife)+out, knife < r, r


def around():
    """Directions for the corners of the stack: evenly round what is whole, and
    evenly along either face."""
    turn = np.arctan2(DEEP, np.linspace(DEEP, 1.16, 26))
    rows = [CUTS[1]+np.linspace(0., 1.5*np.pi, 128), CUTS[1]-turn, CUTS[0]+turn]
    a = np.sort(np.mod(np.concatenate(rows)-CUTS[1], TAU))
    return CUTS[1]+a[np.diff(a, prepend=a[-1]-TAU) > .002]


def haystack(land, boxes, straw):
    """A stack of hay on a round stand of chalk, under a cap of straw that is
    held by ropes with stones. A quarter has been cut out of it for the
    horses, with a bench left to stand on."""
    rock = Group('Stable yard | stand of the haystack', STONE)
    bed = Group('Stable yard | bed of the haystack', EARTH)
    hay = Group('Stable yard | haystack', STRAW)
    rng = np.random.default_rng(626)
    a = TAU*np.arange(40)/40
    base = max(land.height(STACK[0]+.8*cos(t), STACK[1]+.8*sin(t)) for t in a)+.10

    def height(u, v):
        return land.height(STACK[0]+1.17*u, STACK[1]+1.17*v)-base
    rick.footing(rock, bed, height, rng)
    for g in (rock, bed):
        g.points = [p*[1.17, 1.17, 1.]+np.r_[STACK, base] for p in g.points]

    def lean(z):
        return np.stack(np.broadcast_arrays(.06*z*z/TOP, -.03*z, z+.06), axis=-1)+np.r_[STACK, base]

    def point(a, z, out=0.):
        r, _, _ = stack_radius(a, z, out)
        return np.stack(np.broadcast_arrays(r*cos(a), r*sin(a), 0.), axis=-1)+lean(z)
    z = np.r_[np.linspace(0., BENCH-.001, 17), np.linspace(BENCH+.001, EAVES-.035, 22),
              np.linspace(EAVES-.025, TOP, 26)][:, None]
    a = around()
    r, cut, whole = stack_radius(a[None], z)
    grain = noise(27.*cos(a)+.6*z, 27.*sin(a)+.6*z, 20)
    along = r*np.where(cos(a-CUTS[0]) > cos(a-CUTS[1]), sin(a-CUTS[1]), sin(a-CUTS[0]))
    layers = noise(z*47.+.5*along, 1.9*along, 21)+.6*noise(z*17., .8*along, 23)
    weathered = colour([.300, .245, .132], .66+.22*grain+.18*noise(4.*cos(a), 4.*sin(a)+3.*z, 22))
    inside = colour(HAY*[1.18, 1.16, 1.], .66+.24*layers)
    roof = colour([.330, .255, .142], .66+.26*grain)
    skin = np.where((z > EAVES-.03)[..., None], roof, weathered)
    # Behind the hay that hangs over the edge of the cut it is dark.
    beside = (stack_radius(a[None]-.13, z)[1] | stack_radius(a[None]+.13, z)[1]) & ~cut
    skin = skin*np.where(beside, .45, 1.)[..., None]
    core = np.where(((z > EAVES-.02) & (whole-r < .10))[..., None], roof*.8, inside)
    lie = np.stack(np.broadcast_arrays(np.where(cut, z*1.2, a*.95), np.where(cut, 1.3*along, z)), axis=-1)
    hay.grid(point(a[None], z), np.where(cut[..., None], core, skin), .012, .88, around=True, caps=True, uv=lie)
    dress(straw, point, rng)
    for k, way in enumerate(CUTS):
        out = np.array([cos(way), sin(way)])
        # Away from the corner where both faces meet.
        side = np.array([-sin(way), cos(way)])*(1. if k == 0 else -1.)
        for h in np.arange(BENCH+.12, 2.08, .195):
            far = float(stack_radius(np.array(way-np.arctan(5.)*(1. if k else -1.)), np.array(h))[2])
            for s in np.arange(DEEP+.13, far-.03, .255):
                p = np.r_[DEEP*out+s*side, 0.]+lean(h)
                straw.lay('cut hay', rng, p, way+rng.normal(0., .03), rng.uniform(.92, 1.06))
        ragged(straw, rng, lean, point, way, 1. if k == 0 else -1.)
    # On the bench and before it lies what fell from the fork.
    middle = CUTS.mean()
    for t in np.arange(CUTS[0]+.14, CUTS[1]-.08, .19):
        straw.lay('hanging hay', rng, point(np.array(t), np.array(BENCH-.04), -.004), t+rng.normal(0., .1),
                  rng.uniform(.42, .56))
    for r, count, fall in ((.34, 2, 0.), (.55, 4, 0.), (.74, 6, .15), (.88, 8, .7), (.96, 10, 1.25)):
        for t in middle+np.linspace(-.68, .68, count):
            t = t+rng.normal(0., .05)
            away = np.array([cos(t), sin(t)])
            straw.lay('hay', rng, np.r_[r*away, 0.]+lean(BENCH-.01-.04*fall), size=rng.uniform(.5, .75)-.12*fall,
                      slope=-fall*away)
    for k in range(26):
        t = middle+rng.normal(0., .55) if k < 18 else rng.uniform(-np.pi, np.pi)
        p = STACK+rng.uniform(.98, 1.42)*np.array([cos(t), sin(t)])
        if plan.uv(*p)[1] < -2.7:
            straw.lay('hay', rng, [*p, land.height(*p)-.004], size=rng.uniform(.5, .95))
    stones, rope = ropes(point, rng)
    for dy in (-.72, -.36, 0., .36, .72):
        w = np.sqrt(.96**2-dy*dy)-.1
        boxes.append([STACK[0]-w, STACK[1]+dy-.18, STACK[0]+w, STACK[1]+dy+.18])
    return rock, bed, hay, rope, stones


def ragged(straw, rng, lean, point, way, back):
    """The outer edge of a cut face. Hay hangs over it, and above it the ends
    of the straw of the cap show."""
    out, side = np.array([cos(way), sin(way)]), back*np.array([-sin(way), cos(way)])

    def end(h):
        """How far the face reaches there, and at which angle that is."""
        far = float(stack_radius(np.array(way+back*np.arctan2(1., DEEP)), np.array(h))[2])
        return far, way+back*np.arctan2(far, DEEP)
    for h in np.arange(BENCH+.10, EAVES-.02, .105):
        t = end(h)[1]+back*rng.uniform(.03, .08)
        straw.lay('hanging hay', rng, point(np.array(t), np.array(h), -.006), t+rng.normal(0., .1),
                  rng.uniform(.38, .5))
    for h in np.arange(EAVES, 2.06, .075):
        far = end(h)[0]
        straw.lay('dug', rng, np.r_[DEEP*out+(far-.06)*side, 0.]+lean(h), way+rng.normal(0., .06), rng.uniform(.4, .5))
    for more in (.03, .11):
        t = end(EAVES)[1]+back*more
        straw.lay('hanging straw', rng, point(np.array(t), np.array(EAVES+.01), -.03), t, .36)


def dress(straw, point, rng):
    """Hay hangs from the whole sides, and drawn straw lies on the cap."""
    def gone(t, high, far):
        _, cut, _ = stack_radius(t+np.array([-far, 0., far]), np.array(high))
        return cut.any()

    def facing(a, z):
        """A little outside the face, and the slope of the cap there."""
        d = .03
        lo, hi = stack_radius(a, z-d)[0], stack_radius(a, z+d)[0]
        steep = -2.*d/min(float(hi-lo), -.03)
        return point(a, z), -min(steep, 1.5)*np.array([cos(a), sin(a)])
    for row, high in enumerate(np.arange(.13, EAVES-.06, .262)):
        for t in (np.arange(18)+.5*(row % 2))*TAU/18:
            t = t+rng.normal(0., .06)
            if not gone(t, high, .08):
                size = .5 if gone(t, high, .24) else rng.uniform(.8, 1.05)
                straw.lay('hanging hay', rng, point(np.array(t), np.array(high+rng.normal(0., .02)), -.012),
                          t+rng.normal(0., .1), size)
    # Drawn straw keeps the rain out. The upper lies on the lower.
    for high, count, size in ((EAVES+.07, 27, .78), (1.60, 21, 1.), (1.77, 16, 1.), (1.94, 12, 1.), (2.09, 8, 1.),
                              (2.21, 5, 1.)):
        for t in (np.arange(count)+rng.random())*TAU/count:
            if gone(t, high, .10):
                continue
            p, slope = facing(np.array(t), np.array(high))
            r = float(stack_radius(np.array(t), np.array(high))[0])
            straw.lay('drawn straw', rng, p, t+rng.normal(0., .05), size*rng.uniform(.8, 1.)*min(1., .45+.6*r), slope)


def pebble(g, c, along, size, key):
    """A stone from the field, worn round, with a flat or two."""
    a, b = TAU*np.arange(18)/18, np.linspace(-1.40, 1.40, 11)[:, None]
    ball = np.stack(np.broadcast_arrays(cos(b)*cos(a), cos(b)*sin(a), sin(b)), axis=-1)
    away = np.random.default_rng(key).normal(size=(5, 3))
    away /= np.linalg.norm(away, axis=1)[:, None]
    # The flats are where it broke. Everywhere else it bulges unevenly.
    flat = np.minimum(1., (.80/np.maximum(ball @ away.T, .1)).min(axis=-1))
    bulge = 1.+.10*noise(1.7*ball[..., 0]+key, 1.7*ball[..., 1]+1.3*ball[..., 2], key)
    p = ball*(flat*bulge)[..., None]*size
    across = np.cross(UP, along)
    tint = 1.+.22*noise(4.*ball[..., 0], 4.*ball[..., 1]+3.*ball[..., 2], key+1)
    g.grid(c+p @ np.array([along, across, UP]), colour([.36, .31, .235], tint), .012, .88, around=True, caps=True)


def ropes(point, rng):
    """Ropes of bast over the cap, with a stone at either end. None lies where
    the hay is cut away."""
    rope = Group('Stable yard | ropes over the haystack', CORD)
    stones = Group('Stable yard | stones on the haystack', STONE)
    for k, turn in enumerate((.30, .80, 1.28)):
        ends = []
        for way in (0., np.pi):
            z = np.linspace(TOP-.015, EAVES+.01, 22)
            a = CUTS[1]+turn+way+.10*np.sin(2.6*(z-EAVES))*(-1)**k
            line = point(a, z, .050)
            low = EAVES-rng.uniform(.18, .56)
            a, z = np.full(9, a[-1]), np.linspace(EAVES-.05, low, 9)
            hang = point(a, z, .085)
            hang[:, :2] = line[-1, :2]+(hang[-1, :2]-line[-1, :2])*np.linspace(.1, 1., 9)[:, None]
            ends.append(np.vstack((line, hang)))
        path = np.vstack((ends[0][::-1], ends[1]))
        stem(rope, path, .0105, ROPE*rng.uniform(.62, .9), sides=9, key=k)
        for end in (path[0], path[-1]):
            away = end[:2]-STACK
            d = np.r_[-away[1], away[0], 0.]/np.linalg.norm(away)
            wide, deep, high = rng.uniform(.8, 1.15, 3)*[.085, .055, .078]
            pebble(stones, end-high*UP, d, (wide, deep, high), int(rng.integers(1, 200)))
            t = np.linspace(0., TAU, 30)
            loop = (end-high*UP+.95*high*cos(t)[:, None]*UP
                    + .95*deep*sin(t)[:, None]*np.r_[away, 0.]/np.linalg.norm(away))
            stem(rope, loop, .0088, ROPE*.7, sides=8, key=k+7)
    return stones, rope
