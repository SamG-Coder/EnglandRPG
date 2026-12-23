"""The building of le Stable: a cottage at the north end, closed, and three
stalls at the south end one step lower. U runs south and V east from the
party wall, z up from the floor of each end.
"""
from copy import copy

import numpy as np

import stable_ground as plan
from holding_buildings import Building
from holding_build_frame import opening, structure
from aperture_craft import mix
from holding_build_parts import (Parts, Piece, Wall, X, Y, Z, OAK, WALNUT, BLEACHED, SMOKED, IRON,
                                 colour, cos, sin, noise, ramp, stick)
from holding_build_apron import course
from holding_build_roof import covering
from holding_build_stone import masonry
from holding_east import House
from holding_rubble import PALE as CHALK, chalk
from holding_yard_forms import lump, stem
from holding_church_parts import row
from holding_craft_maps import HIDE
from holding_yard_surface import CORD, EARTH, STONE, STRAW, TIMBER
from stable_stone import block, ring
from stable_straw import FRESH, HAY, ROTTEN, SPENT

ROPE = np.array([.33, .245, .142])
LEATHER = np.array([.118, .067, .036])

COTTAGE = Building(
    'Stable cottage', (plan.COTTAGE, -plan.HALF, 0., plan.HALF), 0., (-5.26, -2.86, -.34),
    {'S': [('shut', -4.62, -3.72, 0., 1.95), ('shut', -2.38, -1.74, 1.10, 1.76)]},
    4711, spring=2.30, pitch=1.05, drip=.371, wash=(.462, .383, .281), straw=(.303, .212, .118),
    vent=-1.62, ageing=.44, stone_spacing=1.03, liggers=1, patch=('S', -1.03, 1.31, .72, .58))
STABLE = Building(
    'Stable', (0., -plan.HALF, plan.STABLE, plan.HALF), 0., (.34, 2.40, 5.52, 7.06),
    {'S': [('back', *plan.DOOR, 0., 2.10), ('open', 4.36, 5.02, 1.30, 1.92)],
     'E': [('open', -1.66, -.96, 1.28, 1.94)]},
    8123, spring=2.40, pitch=1., drip=.387, wash=(.352, .272, .182), straw=(.268, .186, .1),
    ageing=.82, stone_spacing=.93, liggers=1, spall=('S', 6.24, .96, .47, .31))


class Frame:
    """The axes of the building, with the floor level of one end."""

    def __init__(self, level, key):
        self.centre = np.r_[plan.CENTRE, level]
        self.key = key
        self.xy = plan.xy


def leaves(h):
    """Where the leaves hang and how far they turn until they are shut, as the
    gate of the village has it. Also what one walks against."""
    found = []
    for leaf in h.leaves:
        pivot, grip = (plan.world(p[0], p[1], p[2]+h.site.centre[2]) for p in (leaf['pivot'], leaf['grip']))
        first, last = leaf['boxes']
        shut = plan.ANGLE+np.arctan2(leaf['closed'][1], leaf['closed'][0])
        found.append(dict(id=h.spec.name.lower().replace('stable cottage', 'cottage')+' '+leaf['name'],
                          parts=leaf['parts'], pivot=pivot, horn=grip, turn=leaf['turn'], shut=[cos(shut), sin(shut)],
                          barriers=h.collisions[first:last]))
    return found


class End(House):
    """A house of the kit on its own axes. One of the two ends."""

    def __init__(self, land, spec, level):
        Parts.__init__(self, land, spec)
        self.site = Frame(level, 'le Stable')
        self.other = {}
        self.leaves = []


def plinth(w, land, level, parts=((-9., 9.),)):
    """Carry the sill down the slope in further beds of chalk."""
    low = copy(w)
    for a, b in parts:
        u = np.linspace(max(a, w.a), min(b, w.b), 90)
        front = w.p(u, -.05, 0.*u)
        grade = land.height(*plan.xy(front[:, 0], front[:, 1]))-level
        for k in range(1, 5):
            need = u[grade < -.345*(k-1)-.03]
            if len(need) < 4:
                break
            low.origin = w.origin-.345*k*Z
            masonry(low, max(u[0], need[0]-.35), min(u[-1], need[-1]+.35))


def hang(w, hole, name):
    """An opening whose leaf is a mesh of its own and can be moved. So are its
    irons. Pintles in the lining stay with the house."""
    h, (kind, a, b, lo, hi) = w.h, hole
    irons, wood = 'Straps and bearings', 'Hung leaves' if lo < .15 else 'Riven shutters'
    kept = {label: h.groups.pop(label) for label in (irons, wood) if label in h.groups}
    first = len(h.collisions)
    opening(w, *hole)
    leaf, metal = h.groups.pop(wood), h.groups.pop(irons)
    h.groups.update(kept)
    if wood == 'Riven shutters':
        # Two pintles of five bars. Each bar is its rings and two middles.
        fixed, n = h.group(irons), 2*5*3
        base = metal.first-sum(map(len, metal.points[-n:]))
        fixed.faces += [f-base+fixed.first for f in metal.faces[-n:]]
        fixed.points += metal.points[-n:]
        fixed.colours += metal.colours[-n:]
        fixed.first += metal.first-base
        for chunks in (metal.points, metal.faces, metal.colours):
            del chunks[-n:]
        metal.first = base
    for g, label in ((leaf, name), (metal, name+' irons')):
        g.name = h.spec.name+' | '+label
        h.groups[label] = g
    # A shut leaf hangs on the side that the kit prefers, an open one on the
    # side that it is turned back to.
    door = wood == 'Hung leaves'
    right = not door and w.reverse
    if kind != 'shut':
        reach = (np.concatenate(leaf.points)-w.p(0., 0., 0.)) @ w.t
        right = reach.min()+reach.max() > a+b
    hand = 1. if right else -1.
    beyond, out, foot, height = (.05, -.041, .058, hi-.083) if door else (.023, -.048, lo+.018, hi-lo-.034)
    pivot = w.p(b+beyond if right else a-beyond, out, foot)
    angle = dict(shut=0., back=np.pi-.17, open=2.924)[kind]
    along, closed = (-hand*w.t*cos(q)-w.d*sin(q) for q in (angle, 0.))
    grip = pivot+along*(b-a-.06)+.49*height*Z
    if door:
        grip = grip-.08*np.cross(Z, along)
    h.leaves.append(dict(name=name, parts=[leaf.name, metal.name], pivot=pivot, grip=grip, closed=closed,
                         turn=float(np.arctan2(np.cross(along, closed)[2], along @ closed)),
                         boxes=(first, len(h.collisions))))


def shell(land, spec, level, hidden=None):
    """Walls, frame and thatch. The hidden gable lies against the other end."""
    h = End(land, spec, level)
    structure(h)
    for side in 'SENW':
        w = Wall(h, side)
        w.build()
        for hole in w.holes:
            hang(w, hole, 'door' if hole[3] < .15 else 'gable shutter' if side == 'E' else 'front shutter')
        beds = ((-9., 9.),)
        if side == hidden:
            # Its two corners close the joint between the ends.
            beds = ((-9., -2.05), (2.05, 9.))
        elif w.holes and w.holes[0][0] == 'back':
            # The ground comes up to the threshold of the stable.
            beds = ((-9., plan.DOOR[0]), (plan.DOOR[1], 9.))
        plinth(w, land, level, beds)
    x0 = h.x0
    if hidden == 'W':
        # The lower roof runs in under the verge of the upper one.
        h.x0 = x0+.27
    covering(h)
    h.x0 = x0
    lighter(h)
    return h


def lighter(h):
    """Leave out what nobody can tell apart: half the sides of every loose culm,
    most culms of the slope away from the yard, and the finest steps in the
    round of the stones below it."""
    g = h.groups['Loose straw']
    xyz, paint = (np.concatenate(q).reshape(-1, 20, q[0].shape[1]) for q in (g.points, g.colours))
    keep = (xyz[:, :, 1].mean(axis=1) < 0.) | (np.random.default_rng(h.spec.seed).random(len(xyz)) < .34)
    rings, paint = xyz[keep, :18].reshape(-1, 3, 6, 3), paint[keep, :18].reshape(-1, 3, 6, 5)
    middle = rings.mean(axis=2, keepdims=True)
    g = h.groups['Loose straw'] = Piece(h.spec.name, 'Loose straw')
    row(g, middle+1.17*(rings-middle)[:, :, ::2], paint[:, :, ::2, :3], paint[:, :, ::2, 3], paint[:, :, ::2, 4])

    old, g = h.groups['Course work'], Piece(h.spec.name, 'Course work')
    # Each stone is a round of nine steps, or of four if it is small, and the
    # middles of its two ends.
    for k in range(0, len(old.points), 3):
        steps = 9 if len(old.points[k]) >= 81 else 4
        xyz, paint = old.points[k].reshape(steps, -1, 3), old.colours[k].reshape(steps, -1, 5)
        if steps == 9 and xyz[..., 1].mean() > 1.8:
            xyz, paint = (q[[0, 2, 4, 5, 7, 8]] for q in (xyz, paint))
        g.grid(xyz, paint[..., :3], paint[..., 3], paint[..., 4], around=True, caps=True)
    h.groups['Course work'] = g


def strew(h, straw, kind, rng, u, v, z, size=1., turn=None, slope=(0., 0.)):
    """An armful in the building. Turn and slope go by its axes."""
    straw.lay(kind, rng, plan.world(u, v, h.site.centre[2]+z), None if turn is None else turn+plan.ANGLE, size,
              slope[0]*plan.SOUTH+slope[1]*plan.EAST)


def foot(h, hidden):
    """Clay and chips washed off the wall. Grass covers the clay at the back."""
    chips = h.group('Pad stones')
    for k, side in enumerate('SENW'):
        if side == hidden:
            continue
        w = Wall(h, side)
        clay = h.group('Daub and washes') if side == 'S' else Piece(h.spec.name, 'under the grass')
        first = w.a
        for left, right in [(a, b) for _, a, b, z, _ in w.holes if z < .1]+[(w.b+.143, w.b)]:
            course(w, h.ground, first, left-.143, h.spec.seed+131*k, clay, chips, h.site.xy, h.site.centre[2])
            first = right+.143


def cottage(land):
    """Its collision boxes and its leaves."""
    h = shell(land, COTTAGE, plan.UPPER, 'E')
    foot(h, 'E')
    step(h, land)
    rods(h, land)
    return h.finish(), leaves(h)


def local(h, land):
    level = h.site.centre[2]

    def height(u, v):
        return land.height(*plan.xy(u, v))-level
    return height


def step(h, land):
    """A worn slab before the door of the cottage."""
    g = h.craft('Door slab', STONE)
    height = local(h, land)
    u, v = -4.17, -2.80
    low = min(height(u-.5, v), height(u+.5, v), height(u, v-.25))-.09
    block(g, np.array([u, v, low]), X, (1.12, .50, .13), 911, CHALK*.9)


def rods(h, land):
    """The thatcher keeps his hazel rods in bundles beside the door."""
    g = h.stock('Thatching rods', 'Frame pins')
    ties = h.craft('Withies round the rods', CORD)
    rng = np.random.default_rng(88)
    height = local(h, land)
    for u, v, lean in ((-3.28, -2.93, .10), (-2.94, -2.86, -.06), (-5.22, -2.88, .05)):
        base = np.array([u, v, height(u, v)-.01])
        top = base+np.array([lean, .27, 1.78])
        for j in range(34):
            a = j*2.399963
            r = .021*np.sqrt(j)
            off = r*cos(a)*X+r*sin(a)*Y
            p, q = base+off+rng.uniform(0., .05)*Z, top+.78*off+rng.uniform(-.16, .13)*Z
            stick(g, p, q, rng.uniform(.0075, .0125), colour(WALNUT, rng.uniform(.75, 1.5)),
                  end=.0065, sides=7, rough=.78)
        for t in (.24, .7):
            c = base+t*(top-base)
            a = np.linspace(0., 4.4*np.pi, 60)
            r = .128
            path = c+r*cos(a)[:, None]*X+r*sin(a)[:, None]*Y+(.004*a-.02)[:, None]*Z
            stem(ties, path, .0065, ROPE*.6, sides=7, key=int(10*u))
        h.block(base-.14*X-.13*Y, base+.14*X+.3*Y)


def joint(h):
    """A post on either side covers the seam between the two ends."""
    g = h.group('Door and window linings')
    foot = plan.UPPER-plan.LOWER+.31
    for v in (-plan.HALF+.045, plan.HALF-.045):
        h.beam(g, np.array([0., v, foot]), np.array([0., v, 2.42]), .19, .16, X, BLEACHED,
               21, .014, .5, knot=True, stain=True, faces=5)


def stable(land, straw):
    """Its collision boxes and its leaves."""
    h = shell(land, STABLE, plan.LOWER, 'W')
    foot(h, 'W')
    joint(h)

    def floor(u, v):
        return land.height(*plan.xy(u, v))-plan.LOWER
    paving(h, floor)
    for k, u in enumerate(plan.STALLS[:3]):
        partition(h, floor, u, k)
    for k, (a, b) in enumerate(zip(plan.STALLS[:-1], plan.STALLS[1:])):
        manger(h, floor, a, b, k, straw)
        rack(h, a, b, k, straw)
    litter(h, floor, straw)
    pegs(h)
    saddle(h, floor)
    lantern_hook(h)
    fodder(h, floor, straw)
    return h.finish(), leaves(h)


def paving(h, floor):
    """Worn chalk and cobbles in the bay and the aisle, with an open drain."""
    g = h.craft('Floor stones', STONE)
    rng = np.random.default_rng(3141)

    def slab(u, v, w, d, key):
        z = float(floor(u, v))
        slope = float(floor(u+.1, v)-floor(u-.1, v))/.2
        tone = rng.uniform(.52, .86)
        chalk(g, np.array([u, v, z-.055]), X, w, .055+plan.STONES+rng.uniform(-.004, .004), d,
              key, CHALK*np.array([1., .96, .88])*tone, slope)
    key = 1
    for row, v in enumerate(np.arange(-2.08, 2.2, .205)):
        u = .36+rng.uniform(0., .1)
        while u < 7.06:
            w = rng.uniform(.13, .30)
            mid = u+.5*w
            u += w+.012
            channel = abs(v-plan.DRAIN) < .4 and mid > 2.3
            stall = mid > 2.35 and v > -.30
            # The stalls have rammed chalk, with stones at the heels only.
            if channel or (stall and (v > .35 or rng.random() < .3)) or rng.random() < .10:
                continue
            slab(mid, v+rng.uniform(-.02, .02), w, rng.uniform(.16, .21), key)
            key += 1
    # Longer stones line the drain.
    for side in (-1, 1):
        u = 2.5
        while u < 7.1:
            w = rng.uniform(.3, .55)
            slab(u+.5*w, plan.DRAIN+side*.285, w, .13, 5000+key)
            key += 1
            u += w+.01
    # Their chart would run round the middle of each like the rings of a tree.
    points, first = np.concatenate(g.points), 0
    for k, chart in enumerate(g.charts):
        x, y, z = points[first:first+len(chart)].T
        first += len(chart)
        turn = 2.4*k
        x, y = x+.6*z, y+.6*z
        chart[:, 0], chart[:, 1] = x*cos(turn)-y*sin(turn), x*sin(turn)+y*cos(turn)


def partition(h, floor, u, k):
    """Boards between two posts, gnawed along the top and rubbed at the heel."""
    g = h.stock('Stall partitions', 'Door and window linings')
    pins = h.group('Frame pins')
    low = float(floor(u, -.3))
    heel = np.array([u, -.30, low-.22])
    head = np.array([u, 1.86, low-.2])
    h.beam(g, heel, heel+1.68*Z+.012*X, .124, .118, X, WALNUT, 27, .021, .2,
           knot=True, stain=True, faces=6)
    h.beam(g, head, head+1.93*Z, .108, .102, X, OAK, 27, .016, .16, knot=True, faces=5)
    sign = -1. if k == 1 else 1.
    z = low+.13
    for j in range(5):
        wide = h.rng.uniform(.205, .238)
        p = np.array([u+sign*.079, -.34-h.rng.uniform(0., .05), z+.5*wide])
        q = np.array([u+sign*.079, 2.16, z+.5*wide+.012*j])
        tint = OAK if j != 2 else BLEACHED
        h.beam(g, p, q, wide, .040, Z, tint, 31, .006+.004*(j == 4), .28,
               knot=True, stain=True, faces=5)
        for v, zz in ((-.30, p[2]), (1.86, q[2])):
            stick(pins, np.array([u-sign*.05, v, zz]), np.array([u+sign*.112, v, zz]), .011,
                  BLEACHED, sides=9)
        z += wide+h.rng.uniform(.008, .022)
    # A rail over the boards slopes down to the heel post.
    h.beam(g, (u, -.42, low+1.44), (u, 2.12, low+1.66), .086, .094, X, SMOKED, 25, .024, .1,
           bend=lambda t: -.022*np.sin(np.pi*t)*Z, knot=True, faces=5)
    h.block(np.array([u-.07, -.40, 0.]), np.array([u+.10, 2.2, 0.]))


def manger(h, floor, a, b, k, straw):
    """A board trough along the wall, its lip polished by necks and chewed."""
    g = h.stock('Mangers', 'Door and window linings')
    low = float(floor(.5*(a+b), 1.9))
    lip, bed = low+.80, low+.50
    l, r = a+.13, b-.085
    front, back = 1.69, 2.15
    h.beam(g, (l, front, .5*(lip+bed)), (r, front-.01, .5*(lip+bed)), .30, .044, Z, OAK, 27,
           .007, .3, knot=True, stain=True, faces=5)
    h.beam(g, (l, front-.004, lip+.012), (r, front-.008, lip+.004), .092, .062, Y, BLEACHED, 27,
           .024, .4, knot=True, faces=5, bend=lambda t: -.016*np.sin(np.pi*t)**2*Z)
    h.beam(g, (l, .5*(front+back), bed), (r, .5*(front+back), bed), .47, .042, Y, WALNUT, 21,
           .005, .1, faces=5)
    h.beam(g, (l, back, .5*(lip+bed)), (r, back, .5*(lip+bed)), .30, .036, Z, WALNUT, 21,
           .005, .1, faces=4)
    for u in (l+.03, r-.03):
        h.beam(g, (u, front, .5*(lip+bed)), (u, back, .5*(lip+bed)), .29, .04, Z, OAK, 9,
               .005, .2, faces=4)
        h.beam(g, (u, front+.075, low-.1), (u, front+.075, bed), .096, .088, X, WALNUT, 13, .014,
               .2, knot=True, faces=4)
    rng = np.random.default_rng(70+k)
    for u in np.linspace(l+.17, r-.17, 5):
        strew(h, straw, 'hay', rng, u+rng.normal(0., .03), 1.93, bed+.03, rng.uniform(.48, .60))
    h.block(np.array([a+.1, front-.03, 0.]), np.array([b-.06, 2.2, 0.]))
    # An iron ring in the front board holds the halter.
    iron = h.group('Straps and bearings')
    c = np.array([.5*(a+b)+.05, front-.036, low+.68])
    t = np.linspace(0., 2.*np.pi, 25)
    stick(iron, c+.05*Z+.05*Y, c+.05*Z-.012*Y, .007, IRON)
    ring_path = c+.036*cos(t)[:, None]*X+.036*sin(t)[:, None]*Z
    tube_path(iron, ring_path, .0052)


def tube_path(g, path, radius):
    """A bent iron rod."""
    for p, q in zip(path[:-1], path[1:]):
        stick(g, p, q+.12*(q-p), radius, IRON, sides=12, gloss=.24, rough=.42)


def rack(h, a, b, k, straw):
    """Two poles and rungs, leaning out from the wall over the manger."""
    g = h.stock('Hay racks', 'Frame pins')
    low = .02-float(plan.fall(.5*(a+b)))
    l, r = a+.12, b-.09
    foot, top = np.array([0., 2.11, low+1.20]), np.array([0., 1.79, low+1.80])
    for p, rad in ((foot, .026), (top, .029)):
        stick(g, p+(l-.03)*X, p+(r+.03)*X, rad, OAK, end=rad*.9, sides=14)
    for u in np.linspace(l+.07, r-.07, 11):
        u = u+h.rng.uniform(-.012, .012)
        stick(g, foot+u*X-.03*(top-foot), top+(u+h.rng.uniform(-.01, .01))*X+.05*(top-foot),
              .0115, colour(BLEACHED, h.rng.uniform(.6, 1.05)), end=.0105, sides=9)
    for u in (l+.16, r-.16):
        stick(g, top+u*X, np.array([u, 2.24, low+1.84]), .017, WALNUT, sides=10)
    rng = np.random.default_rng(170+k)
    # The horses have pulled more out of one than out of the others.
    for t in np.arange(.14, (1., .55, .8)[k], .24):
        for u in np.arange(l+.17, r-.08, .27):
            p = foot+t*(top-foot)
            strew(h, straw, 'hanging hay', rng, u+rng.normal(0., .03), p[1]+.05, p[2], rng.uniform(.62, .80),
                  -.5*np.pi+rng.normal(0., .1))
    for u in np.arange(l+.25, r-.15, .30):
        strew(h, straw, 'hay', rng, u, 2.05, foot[2]+.60*(1., .55, .8)[k]-.02, rng.uniform(.5, .65))


def litter(h, floor, straw):
    """Deep straw in the stalls, trodden and wet at the heels, and what the
    hooves have carried into the aisle."""
    g = h.craft('Bedding', STRAW)
    rng = np.random.default_rng(271)
    for k, (a, b) in enumerate(zip(plan.STALLS[:-1], plan.STALLS[1:])):
        u, v = np.meshgrid(np.linspace(a+.08, b-.04, 34), np.linspace(-.56, 1.82, 50))
        lumps = noise(u*2.3, v*2.3, 3)+.5*noise(u*6.1, v*6.1, 4)
        side = np.minimum(u-a, b-u)
        deep = ramp(v+.12*lumps, -.52, .25)*(.046+.022*lumps+.036*ramp(side, .30, .08)+.030*ramp(v, .9, 1.7))
        wet = ramp(v+.2*lumps, .45, -.25)
        tint = mix(FRESH*.42, mix(SPENT*.6, ROTTEN, .6*wet), np.clip(.35+.5*lumps+.6*wet, 0., 1.))
        g.grid(np.stack((u, v, floor(u, v)-.008+deep), axis=-1), colour(tint, 1.+.3*lumps), .014+.02*wet, .88-.2*wet,
               uv=np.stack((v+.2*lumps, u), axis=-1))
        for v in np.arange(-.38, 1.70, .225):
            for u in np.arange(a+.24, b-.16, .265):
                u1, v1 = u+rng.normal(0., .06), v+rng.normal(0., .06)
                kind = ('trodden', 'spent', 'rotten')[rng.integers(3)] if v < -.1 else (
                    'spent' if rng.random() < .3 else 'fresh')
                lift = .016+.034*(v > .2)
                strew(h, straw, kind, rng, u1, v1, float(floor(u1, v1))+lift, rng.uniform(.66, .98))
    count = 0
    while count < 13:
        u, v = rng.uniform(.6, 6.9), rng.uniform(-1.9, .5)
        if np.hypot(u-1.3, v+2.2) > 1.1 and (u < 2.2 or v < -.4):
            strew(h, straw, 'trodden', rng, u, v, float(floor(u, v))+plan.STONES, rng.uniform(.5, .9))
            count += 1
    # Dung where they stand.
    dung = h.craft('Dung', EARTH)
    for k in range(64):
        c = np.array([(3.1, 4.75, 6.25)[k % 3]+rng.normal(0., .25), rng.normal(-.38, .2), 0.])
        c[2] = floor(c[0], c[1])+.012
        droppings(dung, c, rng, k)


def droppings(g, c, rng, key):
    r = rng.uniform(.021, .034)
    lump(g, c, r*1.1, r, r*.72, np.array([.118, .081, .042])*rng.uniform(.7, 1.3), key, rough=.88)


def loop(g, c, wide, long, radius, tint, key, material=CORD, lean=.0):
    """A rope or strap that hangs from a peg in one bight."""
    a = np.linspace(-.5*np.pi, 1.5*np.pi, 41)
    x = .5*wide*cos(a)*(1.-.32*sin(a))
    z = -.5*long*(1.-sin(a))
    path = c+x[:, None]*Y+z[:, None]*Z+(.018+lean*(z/long)**2)[:, None]*X
    stem(g, path, radius, tint, sides=9, key=key, hint=X, material=material)


def pegs(h):
    """Halters, two collars, a bridle and a rope on the party wall."""
    rail = h.stock('Peg rail', 'Door and window linings')
    pins = h.group('Frame pins')
    rope = h.craft('Halters', CORD)
    hide = h.craft('Collars and straps', HIDE)
    wall = .30
    h.beam(rail, (wall+.022, -1.72, plan.HUNG), (wall+.022, 1.62, plan.HUNG+.012), .118, .036, Z, OAK, 31,
           .006, .22, knot=True, stain=True, faces=5)
    for k, v in enumerate((-1.55, -1.12, -.62, -.02, .62, 1.12, 1.46)):
        p = np.array([wall+.02, v, plan.HUNG-.005])
        stick(pins, p, p+.145*X+.036*Z, .0125, BLEACHED, end=.0115, sides=10)
        hook = p+.085*X+.032*Z
        if k in (0, 1, 5):
            for j in range(3):
                loop(rope, hook+(.012*j)*X, .13+.03*j, .52+.09*j+.05*k, .0062, ROPE*(.8+.1*j), 7*k+j)
        elif k in (2, 3):
            collar(hide, h.stock('Hames', 'Door and window linings'), hook+.055*X, k)
        elif k == 4:
            for j in range(2):
                loop(hide, hook+.014*j*X, .17+.05*j, .66+.08*j, .0075, LEATHER*(1.+.3*j), 40+j, HIDE)
            iron = h.group('Straps and bearings')
            t = np.linspace(-.5*np.pi, 1.5*np.pi, 21)
            for s in (-1, 1):
                c = hook+np.array([.025, s*.06, -.70])
                tube_path(iron, c+.024*cos(t)[:, None]*Y+.024*sin(t)[:, None]*Z, .0042)
            stick(iron, hook+np.array([.025, -.045, -.70]), hook+np.array([.025, .045, -.70]), .006, IRON)
        else:
            loop(rope, hook, .1, .8, .0085, ROPE*.75, 91)


def saddle(h, floor):
    """The cart saddle rests on the rail of the first stall: two stuffed pads
    under wooden bows, a groove for the chain, and the girth."""
    g, bows = h.craft('Collars and straps', HIDE), h.craft('Saddle bows', TIMBER)
    v = .10
    top = np.array([plan.STALLS[0], v, float(floor(plan.STALLS[0], -.3))+1.483+.0866*(v+.42)])
    s = np.linspace(-1., 1., 41)
    # Down over the rail and out over the flanks of a horse.
    path = np.stack((.205*np.sign(s)*abs(s)**.86, .035-.30*np.maximum(abs(s)-.16, 0.)**1.28), axis=1)
    d = np.gradient(path, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    out = np.stack((-d[:, 1], d[:, 0]), axis=1)
    edge = ring(1., 1., 40, 4.5)
    wide = .150+.030*abs(s)
    thick = .012+.026*np.sin(np.pi*np.clip((abs(s)-.10)/.90, 0., 1.))**.6
    quilt = 1.-.16*np.exp(-((np.mod(edge[:, 0]*3., 1.)-.5)/.16)**2)
    off = (edge[:, 1]*quilt)[None]*thick[:, None]+thick[:, None]
    xyz = np.stack((path[:, :1]+off*out[:, :1], edge[None, :, 0]*wide[:, None], path[:, 1:]+off*out[:, 1:]), axis=-1)
    tone = 1.+.20*noise(9.*s[:, None], 5.*edge[:, 0], 57)-.30*(quilt < .93)
    g.grid(top+xyz, colour(LEATHER*1.15, np.broadcast_to(tone, off.shape)), .045, .58, around=True, caps=True)
    for y in (-.095, .095):
        for k, (lift, r) in enumerate(((.050, .0145), (.085, .013))):
            t = np.linspace(-1., 1., 21)
            bow = np.stack((.112*t, y+0.*t, lift+.030-(.095+.01*k)*abs(t)**2.2), axis=1)
            stem(bows, top+bow, r*(1.-.25*abs(t)**3), colour(WALNUT, 1.2), sides=16, key=int(y > 0.)+2*k, hint=Y)
    for side, long in ((-1., .46), (1., .30)):
        t = np.linspace(0., 1., 14)[:, None]
        strap = np.array([side*.20, .02, -.20])+t*[side*.028, .015*side, -long]+.008*np.sin(5.*t)*X
        stem(g, top+strap, .013, LEATHER*.8, sides=12, key=5, oval=.22, hint=Y, material=HIDE)


def collar(g, wood, top, key):
    """A stuffed neck collar, narrower above, with a roll round its front and
    two wooden hames that take the pull."""
    a = np.linspace(0., 2.*np.pi, 57)[:-1]
    wide = .168*(1.-.27*cos(a))
    path = np.stack((0.*a, wide*sin(a), -.29+.285*cos(a)), axis=1)
    ring = np.linspace(0., 2.*np.pi, 33)[:-1]
    direction = np.gradient(np.vstack((path[-1], path, path[0])), axis=0)[1:-1]
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    out = np.cross(direction, np.tile(X, (len(a), 1)))
    dent = noise(4.*cos(a)[:, None]+key, 4.*sin(a)[:, None]+ring, key)
    seam = np.exp(-((ring-.9)/.22)**2)
    r = (.050-.014*cos(a))[:, None]*(1.+.045*dent-.10*seam)
    xyz = (top+path[:, None]+r[..., None]*(1.3*cos(ring)[None, :, None]*X+sin(ring)[None, :, None]*out[:, None]))
    xyz = np.concatenate((xyz, xyz[:1]))
    tone = 1.+.28*dent+.22*noise(17.*cos(a)[:, None], 17.*sin(a)[:, None]+3.*ring, key+1)-.4*seam
    hue = LEATHER*(1.5 if key == 2 else 1.05)
    g.grid(xyz, colour(hue, np.concatenate((tone, tone[:1]))), .04, .60, around=True)
    # The hames lie in the groove between the body and the roll.
    outward = np.where((out*(path-[0., 0., -.29])).sum(1)[:, None] > 0., out, -out)
    roll = top+path+.052*outward+.062*X
    stem(g, np.concatenate((roll, roll[:2])), .017, hue*.8, sides=10, key=key, hint=X, material=HIDE)
    for s in (-1., 1.):
        t = np.linspace(.10, .93, 22)*np.pi
        w = .168*(1.-.27*cos(t))+.085
        bar = top+np.stack((0.*t+.034, s*w*sin(t), -.29+.34*cos(t)), axis=1)
        bar[0] += np.array([.0, -s*.012, .055])
        for p, q in zip(bar[:-1], bar[1:]):
            stick(wood, p, q+.15*(q-p), .0135, colour(OAK, .9), sides=12, rough=.6)
        for z in (.2, .72):
            p = bar[int(z*21)]
            strap = p+np.stack((.022*cos(ring), 0.*ring, .022*sin(ring)), axis=1)
            stem(g, np.concatenate((strap, strap[:2])), .006, hue*.7, sides=8, key=3, hint=Y, material=HIDE)


def lantern_hook(h):
    """A small iron hook on a cord under the first tie, where the bay and the
    aisle meet. The smoke of the lantern has blackened it."""
    c = np.array([2.506, -1.18, h.spec.spring-.30])
    cord = h.craft('Halters', CORD)
    t = np.linspace(0., 2.*np.pi, 25)[:, None]
    stem(cord, c-.040*Z+.050*cos(t)*Z+.006*sin(t)*X, .0026, ROPE*.45, sides=8, key=3)
    # The map of the irons shines. This one is black with soot.
    iron = h.craft('Lantern hook', HIDE)
    eye, bend = np.linspace(1.5*np.pi, -.4*np.pi, 15)[:, None], np.linspace(.5*np.pi, 1.90*np.pi, 17)[:, None]
    path = np.vstack((c-.097*Z+.010*(cos(eye)*Y+sin(eye)*Z), c-.128*Z, c-.157*Z+.018*(cos(bend)*Y+sin(bend)*Z)))
    stem(iron, path, np.linspace(.0030, .0021, len(path)), np.array([.050, .036, .028]), sides=9, key=1, rough=.78,
         gloss=.04, hint=X)


def fodder(h, floor, straw):
    """Hay thrown down in the corner of the free bay, and two sheaves of straw."""
    g = h.craft('Hay in the corner', STRAW)
    rng = np.random.default_rng(505)
    centre = np.array([1.02, 1.86])

    def heap(u, v):
        a, b = (np.asarray(u)-centre[0])/1.05, (np.asarray(v)-centre[1])/1.02
        r = np.hypot(a, b)
        top = .82*np.clip(1.-r**1.7, 0., 1.)*(1.+.16*noise(np.asarray(u)*3.1, np.asarray(v)*3.1, 6))
        return floor(u, v)+top-.01
    u, v = np.linspace(.30, 2.08, 46), np.linspace(.86, 2.21, 36)
    uu, vv = np.meshgrid(u, v)
    zz = heap(uu, vv)+.018*noise(uu*13., vv*13., 9)
    shade = .62+.22*noise(uu*7., vv*7., 11)
    g.grid(np.stack((uu, vv, zz), axis=-1), colour(HAY, shade), .012, .87)
    count = 0
    while count < 30:
        u, v = rng.uniform(.40, 2.15), rng.uniform(.62, 2.10)
        if heap(u, v)-floor(u, v) < .04 and rng.random() < .6:
            continue
        slope = np.array([heap(u+.1, v)-heap(u-.1, v), heap(u, v+.1)-heap(u, v-.1)])/.2
        slope *= min(1., 1.4/max(np.hypot(*slope), 1e-6))
        strew(h, straw, 'hay', rng, u, v, float(max(heap(u, v), floor(u, v)))-.01, rng.uniform(.6, .95), None, slope)
        count += 1
    h.block(np.array([.3, 1.15, 0.]), np.array([1.75, 2.2, 0.]))


def rooms():
    """What the eye and the light need to know about the stable."""
    x, y, z = plan.world(.5*plan.STABLE, 0., plan.LOWER)
    holes = []
    for side, items in STABLE.holes.items():
        for _, a, b, lo, hi in items:
            mid, half = .5*(a+b), .5*(b-a)
            u, v = (mid, -plan.HALF+.14) if side == 'S' else (plan.STABLE-.14, mid)
            du, dv = (half, 0.) if side == 'S' else (0., half)
            p, q = plan.world(u, v, 0.), plan.world(u+du, v+dv, 0.)
            holes.append([p[0], p[1], z+.5*(lo+hi), q[0]-p[0], q[1]-p[1], .5*(hi-lo)])
    return [dict(center=[x, y, z+1.6], half=[.5*plan.STABLE-.29, plan.HALF-.27, 2.1],
                 angle=plan.ANGLE, stops=3.2, ends=[.2, .9],
                 openings=[[float(q) for q in row] for row in holes])]
