"""The dunghill and the haystack of le Stable. World metres, z up."""
import numpy as np

import holding_rick as rick
import stable_ground as plan
from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_yard_forms import IRON, PALE, UP, stem
from holding_yard_surface import CORD, EARTH, METAL, STONE, STRAW, TIMBER, YardGroup as Group
from stable_stone import block
from stable_straw import HAY

ROPE = np.array([.33, .245, .142])
# The dunghill: along the wall from and to, and how far it reaches into the
# yard. Its north end is dug away up to a face.
HEAP = (4.05, 6.55, 1.5)
DUG = 4.50
FORK = (4.86, .50)
# The haystack: its middle, the side where hay is cut and how far from the
# middle the knife went, less deep below the bench.
STACK = np.array([1.50, -66.5])
SIDE = -.75
NEAR, DEEP, BENCH = .76, .36, .60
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
    tint = mix([.196, .138, .068], [.050, .034, .020], old)
    layer = .5+.5*noise(z*41., vv*2.3, 12)
    tint = mix(tint, mix([.040, .027, .017], [.150, .098, .045], layer**2), np.clip(1.3*side, 0., 1.))
    wet = np.clip(.8*old+side-.35, 0., 1.)
    # The straw lies across the heap here and along it there.
    lie = np.stack((vv+.13*noise(uu*1.9, vv*1.9, 13), uu+z), axis=-1)
    # Beyond its foot the sheet goes under the ground.
    g.grid(xyz-.05*ramp(z, .05, .0)[..., None]*UP, colour(tint, 1.+.45*rough), .015+.035*wet, .90-.38*wet,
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
    count = 0
    while count < 92:
        u, v = rng.uniform(DUG+.10, b+.05), reach*rng.uniform(.02, 1.04)
        high, tone, _, _ = heap.at(np.array(u), np.array(v))
        if high < .03:
            continue
        kind = 'fresh' if tone > .86 else 'spent' if tone > .30 else 'rotten'
        armful(kind, u, v, rng.uniform(.55, 1.15))
        count += 1
    # What fell off lies trodden round its foot and before the face.
    for k in range(17):
        s = rng.uniform(a-.25, b+.35)
        t = reach*(1.02+.13*rng.random()) if s > DUG else reach*rng.uniform(.1, 1.05)
        armful('spent' if k % 3 else 'trodden', s, t, rng.uniform(.6, 1.))
    # Ends of straw stand out of the face.
    out = float(np.arctan2(-plan.SOUTH[1], -plan.SOUTH[0]))
    for v in np.arange(.10, reach*.86, .21):
        for h in np.arange(.13, .66, .17):
            if heap.at(np.array(DUG+.16), np.array(v))[0] > h+.05:
                u = DUG+.005+.02*rng.random()
                straw.lay('dug', rng, heap.world(np.array(u), np.array(v), h), out+rng.normal(0., .12),
                          rng.uniform(.75, 1.))
    # Nobody walks up on it.
    edges, deep = np.linspace(a+.05, b-.05, 9), np.linspace(0., reach, 80)
    whole = np.clip(1.-(abs(.5*(edges[:-1]+edges[1:])-.5*(a+b))/(.5*(b-a)))**2.7, 0., 1.)
    for s, e, w in zip(edges[:-1], edges[1:], whole):
        far = deep[.84*w*np.clip(1.-(deep/reach)**1.9, 0., 1.) > .05].max()-.12
        for d in np.append(np.arange(.12, far, .24), far):
            strip(boxes, plan.xy(s, -plan.HALF-d), plan.xy(e, -plan.HALF-d), .12)
    return g, *dung_fork(heap)


def dung_fork(heap):
    """A fork with three irons, driven into the top by its last user."""
    wood = Group('Stable yard | dung fork', TIMBER)
    iron = Group('Stable yard | irons of the dung fork', METAL)
    foot = heap.world(np.array(FORK[0]), np.array(FORK[1]), heap.at(np.array(FORK[0]), np.array(FORK[1]))[0])
    d = np.array([*(.16*plan.SOUTH+.13*plan.EAST), 1.])
    d /= np.linalg.norm(d)
    side = np.cross(d, np.r_[plan.EAST, 0.])
    side /= np.linalg.norm(side)
    t = np.linspace(0., 1., 15)[:, None]
    neck = foot+.10*d
    grip = 1.+.55*ramp(abs(t-.62), .22, .05)
    stem(wood, neck+1.29*t*d+.013*np.sin(np.pi*1.3*t)*side, .0172-.002*t[:, 0], colour(PALE*.62, grip), sides=16, key=4)
    bar = np.linspace(-1., 1., 13)[:, None]
    stem(iron, neck+.103*bar*side-.012*(bar**2)*d, .0085, IRON*1.35, sides=10, key=1, rough=.6, gloss=.12)
    stem(iron, neck+(-.02+.17*t)*d, .0215-.003*t[:, 0], IRON*1.25, sides=14, key=2, rough=.62, gloss=.1)
    for s in (-1., 0., 1.):
        stem(iron, neck+.103*s*side-(.0+.30*t)*d, np.linspace(.0075, .003, 15), IRON*1.5, sides=9, key=5, rough=.45,
             gloss=.2)
    return wood, iron


def stack_radius(a, z, out=0.):
    """How far the stack reaches from its middle, and where the knife went."""
    c, s = cos(a), sin(a)
    body = np.interp(z, [0., .10, .45, 1., EAVES], [.84, .92, .97, 1., .99])
    # It was trodden down in courses. Each bulges a little by itself.
    course = np.floor(z/.158+.12*noise(1.5*c+3., 1.5*s, 15))
    part = z/.158+.12*noise(1.5*c+3., 1.5*s, 15)-course
    body = body+.030*noise(2.1*c+3.7*course, 2.1*s-1.9*course, 16)+.022*np.sin(np.pi*part)
    body = body-.030*np.exp(-(np.minimum(part, 1.-part)/.10)**2)
    cap = np.interp(z, [EAVES-.04, EAVES, 1.60, 1.86, 2.10, 2.25, TOP], [1.06, 1.075, .93, .66, .37, .17, .02])
    cap = cap+.028*noise(1.8*c, 1.8*s+2.3*z, 17)*ramp(z, TOP, TOP-.3)
    r = np.where(z < EAVES-.03, body, cap)+.028*noise(1.4*c+5., 1.4*s, 18)*ramp(z, TOP, TOP-.3)
    deep = np.where(z > BENCH, DEEP, NEAR)+.016*noise(9.*sin(a-SIDE), 11.*z, 19)
    facing = cos(a-SIDE)
    knife = deep/np.maximum(facing, .05)
    return np.minimum(r, knife)+out, knife < r, r


def haystack(land, boxes, straw):
    """A stack of hay on a round stand of chalk, under a cap of straw that is
    held by ropes with stones. The side towards the stable is cut down."""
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

    def point(a, z, out=0.):
        r, _, _ = stack_radius(a, z, out)
        return np.stack(np.broadcast_arrays(r*cos(a)+.06*z*z/TOP, r*sin(a)-.03*z, z+.06), axis=-1)+np.r_[STACK, base]
    # The knife leaves two flat faces and a bench between them.
    z = np.r_[np.linspace(0., BENCH-.001, 17), np.linspace(BENCH+.001, EAVES-.035, 20),
              np.linspace(EAVES-.025, TOP, 26)][:, None]
    a = SIDE+TAU*np.arange(168)/168
    _, cut, whole = stack_radius(a[None], z)
    r, _, _ = stack_radius(a[None], z)
    grain = noise(27.*cos(a)+.6*z, 27.*sin(a)+.6*z, 20)
    layers = noise(z*39.+.3*sin(3.*a), 1.7*sin(a-SIDE)+0.*z, 21)
    weathered = colour([.300, .245, .132], .66+.22*grain+.18*noise(4.*cos(a), 4.*sin(a)+3.*z, 22))
    inside = colour(HAY*[.80, .84, .72], .62+.34*layers)
    roof = colour([.330, .255, .142], .66+.26*grain)
    skin = np.where((z > EAVES-.03)[..., None], roof, weathered)
    core = np.where(((z > EAVES-.02) & (whole-r < .10))[..., None], roof*.8, inside)
    lie = np.stack(np.broadcast_arrays(np.where(cut, z*1.2, a*.95), np.where(cut, 1.3*sin(a-SIDE), z)), axis=-1)
    hay.grid(point(a[None], z), np.where(cut[..., None], core, skin), .012, .88, around=True, caps=True, uv=lie)

    def facing(a, z):
        """A little outside the face, and the slope of the cap there."""
        d = .03
        lo, hi = stack_radius(a, z-d)[0], stack_radius(a, z+d)[0]
        steep = -2.*d/min(float(hi-lo), -.03)
        return point(a, z), -min(steep, 1.5)*np.array([cos(a), sin(a)])
    for high in np.arange(.13, EAVES-.06, .235):
        for t in SIDE+(np.arange(17)+.5*((high/.235) % 2 > 1.))*TAU/17:
            t = t+rng.normal(0., .06)
            r, gone, whole = stack_radius(np.array(t), np.array(high))
            if gone and whole-r > .05:
                continue
            straw.lay('hanging hay', rng, point(np.array(t), np.array(high+rng.normal(0., .03))),
                      t+rng.normal(0., .1), rng.uniform(.8, 1.05))
    # Drawn straw keeps the rain out. The upper lies on the lower.
    for high, count in ((EAVES+.02, 25), (1.56, 21), (1.74, 16), (1.92, 12), (2.08, 8), (2.21, 5)):
        for t in (np.arange(count)+rng.random())*TAU/count:
            r = float(stack_radius(np.array(t), np.array(high))[2])
            if (r-.12)*cos(t-SIDE) > DEEP-.03:
                continue
            p, slope = facing(np.array(t), np.array(high))
            straw.lay('drawn straw', rng, p, t+rng.normal(0., .05), rng.uniform(.8, 1.)*min(1., .45+.6*r), slope)
    face, across = np.array([cos(SIDE), sin(SIDE)]), np.array([-sin(SIDE), cos(SIDE)])
    for deep, lo, hi in ((NEAR, .10, BENCH-.09), (DEEP, BENCH+.13, 2.05)):
        for h in np.arange(lo, hi, .215):
            half = np.sqrt(max(np.interp(h, [0., EAVES, 1.6, 1.86, 2.1], [.98, 1.03, .92, .65, .36])**2-deep**2, 0.))
            for s in np.arange(-half+.15, half-.10, .285):
                p = STACK+deep*face+s*across+[.06*h*h/TOP, -.03*h]
                straw.lay('cut hay', rng, [*p, base+.06+h], SIDE+rng.normal(0., .03), rng.uniform(.95, 1.1))
    # On the bench and before it lies what fell from the fork.
    for k in range(7):
        p = STACK+rng.uniform(DEEP+.08, NEAR-.10)*face+rng.uniform(-.5, .5)*across
        straw.lay('hay', rng, [*p, base+.06+BENCH], size=rng.uniform(.45, .75))
    for k in range(21):
        t = SIDE+rng.normal(0., .5) if k < 13 else rng.uniform(-np.pi, np.pi)
        p = STACK+rng.uniform(.98, 1.42)*np.array([cos(t), sin(t)])
        if plan.uv(*p)[1] < -2.7:
            straw.lay('hay', rng, [*p, land.height(*p)-.004], size=rng.uniform(.5, .95))
    stones, rope = ropes(point, rng)
    for dy in (-.72, -.36, 0., .36, .72):
        w = np.sqrt(.96**2-dy*dy)-.1
        boxes.append([STACK[0]-w, STACK[1]+dy-.18, STACK[0]+w, STACK[1]+dy+.18])
    return rock, bed, hay, rope, stones


def ropes(point, rng):
    """Ropes of bast over the cap, with a stone at either end."""
    rope = Group('Stable yard | ropes over the haystack', CORD)
    stones = Group('Stable yard | stones on the haystack', STONE)
    for k, turn in enumerate((1.02, 1.62, 2.24)):
        ends = []
        for way in (0., np.pi):
            z = np.linspace(TOP-.015, EAVES+.01, 22)
            a = SIDE+turn+way+.10*np.sin(2.6*(z-EAVES))*(-1)**k
            line = point(a, z, .034)
            low = EAVES-rng.uniform(.30, .52)
            a, z = np.full(9, a[-1]), np.linspace(EAVES-.05, low, 9)
            hang = point(a, z, .060)
            hang[:, :2] = line[-1, :2]+(hang[-1, :2]-line[-1, :2])*np.linspace(.1, 1., 9)[:, None]
            ends.append(np.vstack((line, hang)))
        path = np.vstack((ends[0][::-1], ends[1]))
        stem(rope, path, .0105, ROPE*rng.uniform(.62, .9), sides=9, key=k)
        for end in (path[0], path[-1]):
            away = end[:2]-STACK
            d = np.r_[-away[1], away[0], 0.]/np.linalg.norm(away)
            size = rng.uniform(.85, 1.2)*np.array([.17, .105, .15])
            block(stones, end-(size[2]-.012)*UP, d, size, int(rng.integers(1, 900)), np.array([.42, .37, .28]))
            t = np.linspace(0., TAU, 30)
            loop = (end-.5*size[2]*UP+(.5*size[2]+.012)*cos(t)[:, None]*UP
                    + (.5*size[1]+.010)*sin(t)[:, None]*np.r_[away, 0.]/np.linalg.norm(away))
            stem(rope, loop, .0088, ROPE*.7, sides=8, key=k+7)
    return stones, rope
