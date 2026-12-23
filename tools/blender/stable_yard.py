"""What stands in the yard of le Stable and round its close. World metres, z up."""
import numpy as np

import holding_rick as rick
import stable_ground as plan
from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin, timber
from holding_rubble import PALE as CHALK
from holding_yard_forms import IRON, OAK, PALE, RIND, UP, X, Y, cut_pole, lump, rod, stem
from holding_yard_gate import hurdle
from holding_yard_surface import (BARK, CORD, EARTH, METAL, STONE, STRAW, TIMBER, WICKER,
                                  YardGroup as Group)
from stable_stone import Rubble, Wall, block, ring
from stable_straw import HAY, pile, scattered, stalks

ROPE = np.array([.33, .245, .142])
# Cut ends that have stood in the rain for years, hay and straw a summer long.
GREY = np.array([.205, .172, .132])
FADED = np.array([.405, .335, .175])
CAP = np.array([.42, .315, .165])
POSTS = np.array([[-.62, -70.25], [-1.62, -73.5]])
STACK = np.array([1.50, -66.5])
TROUGH = np.array([-1.42, -75.0])
LEVEL = .335
RAIL = np.array([[-1.35, -78.05], [1.6, -78.35]])
STEP = np.array([-.02, -69.92])
SLEDGE = np.array([.42, -68.35])
HEAP = (4.05, 6.55, 1.5)
# Walls of dry chalk to the lane, left and right of the entrance, and south.
WALLS = (([.22, -65.25], [-.5, -69.95]), ([-1.74, -73.8], [-2.68, -78.45]), ([-2.45, -79.0], [1.75, -79.42]))
# The fence of the close, from the cottage round to its gate.
FENCE = np.array([[10.07, -63.12], [11.9, -62.5], [17.2, -64.4], [18.9, -71.6], [16.7, -80.6],
                  [9.3, -82.4], plan.GATE[1]])
STOP = np.array([[4.4, -80.2], [7.74, -79.84]])
PANEL = 2.
HURDLES = tuple('Stable close | '+kind+' hurdle' for kind in ('straight', 'leaning', 'patched'))


def at(land, p, lift=0.):
    return np.array([p[0], p[1], land.height(p[0], p[1])+lift], float)


def unit(d):
    d = np.asarray(d, float)
    return d/np.linalg.norm(d)


def strip(boxes, a, b, half):
    """A slanted obstacle as a row of small boxes along the axes."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    count = max(1, int(np.ceil(np.linalg.norm(b-a)/.24)))
    d = np.abs(b-a)/count*.5
    for k in range(count):
        c = a+(b-a)*(k+.5)/count
        boxes.append([*(c-d-half).tolist(), *(c+d+half).tolist()])


def walls(land, boxes):
    h = Rubble('Stable yard', 77, 1.08)
    g = Group('Stable yard | chalk off the walls', STONE)
    rng = np.random.default_rng(78)
    for a, b in WALLS:
        wall = Wall(land, a, b)
        wall.lay(h)
        wall.spill(g, land, rng)
        strip(boxes, a, b, .25)
    for part in h.groups.values():
        part.remember()
    return [*h.groups.values(), g]


def posts(land, boxes):
    """Two stout posts where the carts turn in, and the gate of the close."""
    g = Group('Stable yard | gate posts and rails', TIMBER)
    iron = Group('Stable yard | gate irons', METAL)
    for k, p in enumerate(POSTS):
        root, top = at(land, p, -.5), at(land, p, 1.34-.1*k)
        cut_pole(g, root, top, .105, 311+k, bark=RIND*1.2, sap=GREY, sides=26)
        boxes.append([p[0]-.13, p[1]-.13, p[0]+.13, p[1]+.13])
    north, south = plan.GATE
    for k, p in enumerate((north, south)):
        root, top = at(land, p, -.5), at(land, p, 1.42)
        timber(g, root, top, .17, .16, 411+k, udir=X, bevel=.014, cuts=(26, 7, 6), tint=OAK*.8,
               weather=.4, knot=True, outside=True, segments=3)
        boxes.append([p[0]-.11, p[1]-.11, p[0]+.11, p[1]+.11])
    # The leaf stands open into the close, its toe on the grass.
    length = np.linalg.norm(south-north)-.24
    way = unit([1., -.22])
    hang = south+.15*way+np.array([0., .06])
    toe = hang+length*way
    foot = max(at(land, hang)[2], at(land, toe)[2])+.10
    a, b = np.r_[hang, foot], np.r_[toe, foot]
    along = (b-a)/length
    for k, t in enumerate((0., .5, 1.)):
        p = a+t*length*along
        timber(g, p-.05*UP, p+1.12*UP, .085, .07, 430+k, udir=along, cuts=(19, 5, 4), tint=OAK*.8,
               weather=.45, knot=True, outside=True)
    across = np.cross(UP, along)
    for k, z in enumerate((.10, .36, .64, 1.00)):
        off = .055*across
        timber(g, a+off+z*UP-.05*along, b+off+z*UP+.05*along, .10-.012*(k % 2), .034, 440+k, udir=UP,
               cuts=(34, 5, 4), tint=OAK*(.75+.08*k), weather=.45, knot=True, outside=True)
    timber(g, a-.05*across+.14*UP, b-.05*across+.98*UP, .08, .034, 451, udir=UP, cuts=(34, 5, 4),
           tint=OAK*.8, weather=.45, outside=True)
    for z in (.22, .94):
        c = a+z*UP
        rod(iron, np.r_[south, c[2]], c, .011, IRON*1.4, 10, rough=.5, gloss=.2)
    strip(boxes, hang, toe, .07)
    # A short rail closes the corner between the building and the gate.
    corner = np.array(plan.xy(7.38, 2.46))
    for z in (.45, .95):
        rod(g, np.r_[corner, land.height(*north)+z], np.r_[north, land.height(*north)+z+.03], .035,
            RIND*1.3, 12, end=.03, key=17, steps=5, material=BARK)
    strip(boxes, corner, north, .06)
    return g, iron


def dunghill(land, boxes):
    """Dung and spent straw thrown out against the wall, wet at the foot."""
    g = Group('Stable yard | dunghill', EARTH)
    straw = Group('Stable yard | spent straw', STRAW)
    rng = np.random.default_rng(919)
    a, b, reach = HEAP

    def swell(u, v):
        s, t = abs(u-.5*(a+b))/(.5*(b-a)), np.maximum(v/reach, 0.)
        return .84*np.clip(1.-s**2.7, 0., 1.)*np.clip(1.-t**1.9, 0., 1.)

    def heap(u, v):
        """Points of the heap itself, how high it is there and how rough."""
        body = swell(u+.10*noise(v*2.1, u*2.3, 2), v+.12*noise(u*2.4, v*1.7, 4))
        rough = noise(u*4.3, v*4.1, 5)+.6*noise(u*9.7, v*9.3, 6)+.45*noise(u*21., v*19., 7)
        x, y = plan.xy(u, -plan.HALF+.08-v)
        z = land.height(x, y)+body+.052*rough*ramp(body, .02, .3)
        return np.stack((x, y, z), axis=-1), body, rough
    uu, vv = np.meshgrid(np.linspace(a-.32, b+.32, 120), np.linspace(0., reach+.40, 84), indexing='ij')
    xyz, body, rough = heap(uu, vv)
    wet = ramp(body+.05*rough, .24, .04)
    tint = mix([.092, .064, .038], [.150, .104, .056], ramp(body+.2*rough, .4, .9))
    # Beyond its foot the sheet goes under the ground.
    g.grid(xyz-.05*UP, colour(tint, (1.+.24*rough)*(1.-.3*wet)), .015+.01*wet, .88-.12*wet)

    # Forkfuls of bedding lie over each other, each with its straws its own way.
    s = np.linspace(-1., 1., 15)
    p, q = np.meshgrid(s, s, indexing='ij')
    p, q = p*np.sqrt(1.-.5*q*q), q*np.sqrt(1.-.5*p*p)
    edge = np.hypot(p, q)
    skins, outs, ways = [], [], []
    for k in range(150):
        u, v = rng.uniform(a+.18, b-.18), reach*rng.uniform(0., .93)
        high = float(swell(u, v))
        size, turn = rng.uniform(.13, .27)*np.array([1.25, .85]), rng.uniform(0., TAU)
        px, py = size[0]*p, size[1]*q*(1.+.3*noise(2.*p+k, 2.*q, 3))
        # The wall stops them.
        skin, _, _ = heap(u+px*cos(turn)-py*sin(turn), np.maximum(v+px*sin(turn)+py*cos(turn), -.04))
        lumps = .5*noise(3.*p+k, 3.*q, 8)+.3*noise(7.*p, 7.*q+k, 9)
        skin[..., 2] += rng.uniform(.035, .085)*(1.+lumps)*(1.-edge**2.4)-.035*edge**4-.012
        fresh = np.clip(high+rng.normal(-.12, .24), 0., 1.)
        tint = mix([.082, .054, .030], [.172, .118, .060], fresh)*rng.uniform(.8, 1.15)
        g.grid(skin, colour(tint, .9+.4*lumps-.3*edge**3), .014, .88)
        out = np.cross(np.gradient(skin, axis=0), np.gradient(skin, axis=1))
        out *= np.sign(out[..., 2:])/np.linalg.norm(out, axis=2, keepdims=True)
        inner = edge < .93
        skins.append(skin[inner])
        outs.append(out[inner])
        way = np.gradient(skin, axis=k % 2)
        ways.append((way/np.linalg.norm(way, axis=2, keepdims=True))[inner])
    p, q, way = np.concatenate(skins), np.concatenate(outs), np.concatenate(ways)
    pile(straw, rng, land.height, 11500, p, q, .17, dark=.40, radius=(.0014, .0030), way=way, proud=.12)
    pile(straw, rng, land.height, 5200, p, q, .22, dark=.72, radius=(.0014, .0030), way=way, proud=.2)
    # Nobody walks up on it.
    edges, deep = np.linspace(a+.05, b-.05, 9), np.linspace(0., reach, 80)
    for s, e in zip(edges[:-1], edges[1:]):
        far = deep[swell(.5*(s+e), deep) > .05].max()-.12
        for d in np.append(np.arange(.12, far, .24), far):
            strip(boxes, plan.xy(s, -plan.HALF-d), plan.xy(e, -plan.HALF-d), .12)
    return g, straw


def trough_frame(land):
    d = unit(np.array([-2.68, -78.45])-[-1.74, -73.8])
    e = np.array([-d[1], d[0]])
    corners = [TROUGH+s*.8*d+t*.25*e for s in (-1, 1) for t in (-1, 1)]
    z = max(land.height(*c) for c in corners)+.05
    return d, e, z


def trough(land, boxes):
    """A trough hewn from one trunk, on two stones, full nearly to the lip."""
    g = Group('Stable yard | hewn trough', TIMBER)
    stones = Group('Stable yard | trough stones', STONE)
    d, e, z = trough_frame(land)
    levels = [(.80, .20, .0), (.835, .245, .035), (.85, .268, .17), (.852, .276, .34), (.848, .274, .43),
              (.838, .262, .452), (.80, .226, .45), (.772, .20, .425), (.762, .19, .30),
              (.735, .165, .15), (.68, .115, .105)]
    outline = np.stack([ring(a, b) for a, b, _ in levels])
    k = np.array([q[2] for q in levels])[:, None]
    wave = noise(outline[..., 0]*2.7, k*5.+outline[..., 1]*4., 3)
    chop = noise(outline[..., 0]*9., k*11.+outline[..., 1]*9., 4)
    out = outline*(1.+(.018*wave+.007*chop)[..., None])
    height = k+.012*wave+.006*chop-.014*ramp(abs(outline[..., 0]), .5, 0.)*(k > .4)
    xyz = (np.r_[TROUGH, z]+out[..., :1]*np.r_[d, 0.]+out[..., 1:]*np.r_[e, 0.]+height[..., None]*UP)
    inner = (np.arange(len(levels)) > 5)[:, None]
    damp = np.where(inner, ramp(k, .45, .36), .75*ramp(k, .2, .02))
    tint = colour(mix([.247, .196, .139], [.082, .068, .042], damp), 1.+.17*wave+.14*chop)
    uv = np.stack((outline[..., 1]+k*1.1, outline[..., 0]), axis=-1)
    g.grid(xyz, tint, .02+.03*damp, .78-.3*damp, around=True, caps=True, uv=uv, cap_material=TIMBER)
    for s in (-.55, .55):
        p = TROUGH+s*d
        low = land.height(*p)-.07
        block(stones, np.r_[p, low], np.r_[e, 0.], (.66, .25, z-low+.012), 60+int(s*10), CHALK*.8)
    strip(boxes, TROUGH-.86*d, TROUGH+.86*d, .25)
    return g, stones


def water(land):
    """The surface in the trough, in the layout of the native export."""
    d, e, z = trough_frame(land)
    rim = ring(.762, .19)
    flat = np.vstack(([[0., 0.]], rim*.5, rim))
    n = len(rim)
    p = TROUGH+flat[:, :1]*d+flat[:, 1:]*e
    v = np.zeros((len(p), 16), '<f4')
    v[:, :2], v[:, 2] = p, z+LEVEL
    v[:, 6] = 1.
    # The look of the pond, from holding_pond. It calls so little water calm.
    v[:, 7] = (.30-.05)/.40
    v[:, 8:11] = [.96, .71, 1.19]
    v[:, 12:14] = p/2.14
    v[:, 15] = 1.333
    i = np.arange(n)
    j = np.roll(i, -1)
    faces = np.vstack((np.stack((0*i, i+1, j+1), axis=1), np.stack((i+1, i+1+n, j+1+n), axis=1),
                       np.stack((i+1, j+1+n, j+1), axis=1)))
    return v, faces.astype('<u4')


def rail(land, boxes):
    """A pole on three posts, rubbed bright where the halters go round."""
    g = Group('Stable yard | tie rail', BARK)
    rope = Group('Stable yard | tied halters', CORD)
    a, b = RAIL
    d = unit(b-a)
    tops = [at(land, a+t*(b-a)) for t in (.03, .5, .97)]
    level = np.polyfit([.03, .5, .97], [p[2]+1.06 for p in tops], 1)
    for k, (t, p) in enumerate(zip((.03, .5, .97), tops)):
        top = np.r_[p[:2], np.polyval(level, t)-.03]
        cut_pole(g, p-.45*UP, top, .066, 520+k, bark=RIND*1.25, sap=GREY, sides=22)
        boxes.append([p[0]-.09, p[1]-.09, p[0]+.09, p[1]+.09])
    p = np.r_[a-.12*d, np.polyval(level, -.04)]
    q = np.r_[b+.12*d, np.polyval(level, 1.04)]
    timber(g, p, q, .092, .088, 533, udir=UP, bevel=.036, cuts=(61, 4, 4), tint=OAK*1.05,
           weather=.35, knot=True, segments=4, crook=lambda t: -.02*np.sin(np.pi*t)*UP)
    strip(boxes, a, b, .07)
    for k, t in enumerate((.27, .74)):
        c = np.r_[a+t*(b-a), np.polyval(level, t)]
        s = np.linspace(0., 2.6*TAU, 70)
        coil = c+.054*sin(s)[:, None]*UP+.054*cos(s)[:, None]*np.r_[-d[1], d[0], 0.]
        coil += (.013*s/TAU-.02)[:, None]*np.r_[d, 0.]
        stem(rope, coil, .0068, ROPE*.8, sides=9, key=k)
        t = np.linspace(0., 1., 24)[:, None]
        end = coil[-1]+np.array([.05, .06, -.62-.2*k])
        hang = coil[-1]+(end-coil[-1])*t+.05*np.sin(3.*np.pi*t)*X
        stem(rope, hang, .0068, ROPE*.75, sides=9, key=k+4)
    return g, rope


def mounting_stone(land, boxes):
    g = Group('Stable yard | mounting stone', STONE)
    d = unit([-.15, -.99])
    p = at(land, STEP, -.07)
    block(g, p, np.r_[d, 0.], (.94, .62, .31), 9041, CHALK*.78)
    block(g, p+.295*UP+np.r_[.17*d, 0.], np.r_[d, 0.], (.56, .53, .24), 9042, CHALK*.86)
    for k in range(9):
        a = 2.4*k
        q = STEP+.55*np.array([cos(a), sin(a)*.8])
        lump(g, at(land, q, .008), .05, .04, .03, CHALK*.7, k, material=STONE)
    strip(boxes, STEP-.36*d, STEP+.36*d, .24)
    return (g,)


def haystack(land, boxes):
    """A small stack on a round stand of chalk under a cap of straw."""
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

    def face(a, t, out=0.):
        r = np.interp(t, [0., .05, .18, .36, .52, .66, .78, .88, .95, 1.],
                      [.80, .90, .99, 1.02, .97, .84, .65, .42, .22, .04])
        lumps = .055*noise(1.6*cos(a)+4., 1.6*sin(a)+2.1*t, 3)+.028*noise(5.*cos(a), 5.*sin(a)+7.*t, 4)
        r = r+lumps*ramp(t, 1., .85)
        # A knife has taken hay off the side towards the stable, straight down.
        side = np.maximum(cos(a+.75), .05)
        r = r+(np.minimum(r, (.60+.02*noise(9.*sin(a), 14.*t, 6))/side)-r)*ramp(t, .60, .53)+out
        z = .04+2.12*t+.03*noise(2.*cos(a), 2.*sin(a), 8)+.45*np.asarray(out)
        return np.stack((r*cos(a)+.09*t*t, r*sin(a)-.06*t*t, z), axis=-1)+np.r_[STACK, base]

    def lay(count, low, high, sizes, out, tint, radius):
        """Stems that run down over the face, their feet a little proud of it."""
        a, t = rng.uniform(0., TAU, (count, 1)), rng.uniform(low, high, (count, 1))
        s = np.array([[0., .35, .7, 1.]])
        t = np.clip(t-rng.uniform(*sizes, (count, 1))*s, 0., 1.)
        paths = face(a+rng.normal(0., .11, (count, 1))*s, t,
                     out[0]+out[1]*(s-.25)*rng.uniform(.4, 1.9, (count, 1)))
        stalks(hay, paths, rng.uniform(*radius, count), tint*rng.uniform(.62, 1.3, (count, 1)))
    ring_a, t = TAU*np.arange(150)/150, np.linspace(0., .72, 42)[:, None]
    shade = .62+.18*noise(9.*cos(ring_a)+3.*t, 9.*sin(ring_a)+6.*t, 5)+.12*t
    hay.grid(face(ring_a[None], t), colour(FADED, shade), .012, .88, around=True, caps=True)
    lay(9000, .02, .68, (.05, .17), (0., .03), FADED, (.0012, .0026))
    # Drawn straw keeps the rain out. Its foot stands clear of the hay.
    t = np.r_[.60, .585, np.linspace(.59, 1., 24)][:, None]
    out = np.r_[-.03, .02, np.linspace(.062, .03, 24)][:, None]
    ragged = .012*noise(13.*cos(ring_a), 13.*sin(ring_a), 9)*ramp(t, .7, .6)
    streak = noise(23.*cos(ring_a)+t, 23.*sin(ring_a)+t, 10)
    hay.grid(face(ring_a[None], t+ragged, out), colour(CAP, .66+.24*streak), .013, .86, around=True, caps=True)
    lay(4200, .64, 1., (.07, .16), (.05, .022), CAP, (.0016, .0032))
    x, y = STACK[0]+rng.normal(.25, .75, 1500), STACK[1]+rng.normal(-.35, .8, 1500)
    ok = (np.hypot(x-STACK[0], y-STACK[1]) > .75) & (plan.uv(x, y)[1] < -2.6)
    scattered(hay, rng, land.height, x[ok], y[ok], .27, base=HAY, lift=.03)
    # A band of twisted straw holds the cap down, with pegs of hazel in it.
    rope = Group('Stable yard | band of the haystack', CORD)
    a = np.linspace(0., TAU, 90)
    stem(rope, face(a, .735+.012*sin(3.*a), .075), .0125, CAP*.75, sides=10)
    for k in range(9):
        p = face(np.array([TAU*(k+.3*rng.random())/9]), .75, np.array([.10, -.12])[:, None])[:, 0]
        rod(rope, p[0]+.05*UP, p[1]-.02*UP, .009, RIND*1.8, 10, end=.006, key=k)
    for dy in (-.72, -.36, 0., .36, .72):
        w = np.sqrt(.96**2-dy*dy)-.1
        boxes.append([STACK[0]-w, STACK[1]+dy-.18, STACK[0]+w, STACK[1]+dy+.18])
    return rock, bed, hay, rope


def lean(land, u, reach, top, tilt=0.):
    """Foot and head of a tool that leans against the front of the cottage."""
    foot = np.array(plan.xy(u, -plan.HALF-reach))
    head = np.array(plan.xy(u+tilt, -plan.HALF-.035))
    p = at(land, foot, .006)
    return p, np.r_[head, p[2]+top]


def tools(land, boxes):
    g = Group('Stable yard | fork, shovel and broom', TIMBER)
    iron = Group('Stable yard | shoe of the shovel', METAL)
    twigs = Group('Stable yard | broom twigs', WICKER)
    out = np.r_[plan.EAST, 0.]
    along = np.r_[plan.SOUTH, 0.]
    # A fork cut from one forked branch.
    p, q = lean(land, -.72, .42, 1.62, .05)
    d = unit(p-q)
    neck = q+.34*(p-q)
    # The tines stand uppermost, as one leans it.
    t = np.linspace(0., 1., 12)[:, None]
    stem(g, p+(neck-p)*t+.012*np.sin(np.pi*t)*along, .0165, PALE*.72, sides=16, key=5)
    for s in (-1., 1.):
        curve = neck-d*(.02+.46*t)+s*along*(.085*np.sin(t*np.pi*.5)**.8)+out*.05*t*t-out*.02*np.sin(np.pi*t)
        stem(g, curve, np.linspace(.0135, .006, 12), PALE*.68, sides=14, key=9+int(s))
    # A wooden shovel shod with iron.
    p, q = lean(land, -1.16, .36, 1.42, -.04)
    d = unit(q-p)
    face = unit(np.cross(along, d))
    timber(g, p+.05*d, p+.36*d, .205, .021, 71, udir=along, bevel=.006, cuts=(13, 8, 3), tint=OAK*1.1,
           weather=.4, outside=True)
    stem(g, p+(.30+(np.linalg.norm(q-p)-.30)*t)*d+.012*face, .0168, PALE*.66, sides=16, key=15)
    timber(iron, p+.0*d, p+.075*d, .216, .027, 72, udir=along, bevel=.004, cuts=(6, 6, 3), tint=IRON*1.4,
           weather=0.)
    # A birch broom, head down.
    p, q = lean(land, -1.52, .30, 1.30, .07)
    d = unit(q-p)
    stem(g, p+(.24+(np.linalg.norm(q-p)-.24)*t)*d, .0135, RIND*1.7, sides=14, key=25)
    rng = np.random.default_rng(31)
    n = 260
    a, r = rng.uniform(0., TAU, n), .034*np.sqrt(rng.random(n))
    side = np.cross(d, along)
    off = r[:, None]*(cos(a)[:, None]*along+sin(a)[:, None]*side)
    s = np.array([0., .3, .7, 1.])[None, :, None]
    end = off*rng.uniform(1.6, 3.2, (n, 1))-d*rng.uniform(.02, .12, (n, 1))
    paths = (p+.46*d+off)[:, None]+(end-off-.40*d)[:, None]*s
    paths[..., 2] = np.maximum(paths[..., 2], land.height(paths[..., 0], paths[..., 1])+.004)
    stalks(twigs, paths, rng.uniform(.0011, .0024, n), RIND*rng.uniform(.8, 1.9, (n, 1)), material=WICKER)
    for z in (.33, .40):
        s = np.linspace(0., 2.4*TAU, 50)
        stem(twigs, p+z*d+.041*(cos(s)[:, None]*along+sin(s)[:, None]*side)+(.004*s/TAU)[:, None]*d, .0032,
             PALE*.6, sides=7, key=3)
    strip(boxes, plan.xy(-1.62, -2.72), plan.xy(-.62, -2.72), .10)
    return g, iron, twigs


def bucket(land, p, turn, key):
    """Oak staves with two split hoops and a rope handle."""
    g = Group('Stable yard | bucket'+(' at the trough' if key else ' at the door'), TIMBER)
    c = at(land, p, -.004)
    a = TAU*np.arange(84)/84
    seam = 1.-.012*(np.abs(cos(7.*a)) < .12)
    rows = [(.112, 0.), (.118, .006), (.124, .10), (.134, .22), (.139, .268), (.137, .273), (.123, .271),
            (.119, .22), (.108, .05), (.104, .035)]
    xyz = np.stack([c+r*seam[:, None]*(cos(a+turn)[:, None]*X+sin(a+turn)[:, None]*Y)+z*UP for r, z in rows])
    stave = .86+.24*noise(np.floor(a*14./TAU+.5)*3.7, 0.*a, key)
    dark = np.array([.6, .7, .95, 1., 1., 1., .9, .6, .4, .4])[:, None]
    g.grid(xyz, colour(OAK*1.12, stave*dark), .02, .74, around=True, caps=True,
           uv=np.stack(np.broadcast_arrays(a*.125, np.array([z for _, z in rows])[:, None]), axis=-1),
           cap_material=TIMBER)
    s = np.linspace(0., TAU*1.03, 60)
    for z, r in ((.055, .1225), (.215, .1355)):
        stem(g, c+z*UP+r*(cos(s)[:, None]*X+sin(s)[:, None]*Y), .0062, PALE*.62, sides=9, key=key,
             material=WICKER)
    t = np.linspace(0., 1., 30)
    arc = c+.27*UP+.13*cos(np.pi*t)[:, None]*unit([cos(turn), sin(turn), 0.])
    arc = arc+(.13*np.sin(np.pi*t)*(1. if key else .25))[:, None]*UP
    arc += (.09*np.sin(np.pi*t)*(0. if key else 1.))[:, None]*unit([-sin(turn), cos(turn), 0.])
    stem(g, arc, .007, ROPE*.8, sides=9, key=key, material=CORD)
    return g


def sledge(land, boxes):
    """Two runners with four bars and boards. It carries dung to the strips."""
    g = Group('Stable yard | sledge', TIMBER)
    d = unit(np.array([.22, -65.25])-[-.5, -69.95])
    e = np.array([-d[1], d[0]])
    grid = [SLEDGE+s*.75*d+t*.31*e for s in (-1., 0., 1.) for t in (-1, 1)]
    z = np.array([land.height(*p) for p in grid])
    plane = np.linalg.lstsq(np.array([[s, t, 1.] for s in (-.75, 0., .75) for t in (-.31, .31)]), z, None)[0]

    def p(s, t, h):
        return np.r_[SLEDGE+s*d+t*e, plane[0]*s+plane[1]*t+plane[2]+.012+h]
    for k, t in enumerate((-.31, .31)):
        def nose(q):
            return .20*np.clip((q-.72)/.28, 0., 1.)**2*UP
        timber(g, p(-.78, t, .045), p(.80, t, .045), .066, .088, 610+k, udir=np.r_[e, 0.], bevel=.012,
               cuts=(41, 5, 5), tint=OAK*.86, weather=.4, knot=True, outside=True, crook=nose)
        for j, s in enumerate((-.6, -.18, .24)):
            timber(g, p(s, t, .07), p(s, t, .185), .05, .05, 620+4*k+j, udir=np.r_[d, 0.], cuts=(6, 3, 3),
                   tint=OAK*.9)
    for j, s in enumerate((-.6, -.18, .24, .60)):
        h = .205 if j < 3 else .21
        timber(g, p(s, -.37, h), p(s, .37, h), .07, .05, 640+j, udir=np.r_[d, 0.], cuts=(13, 4, 4),
               tint=OAK*.85, weather=.35, knot=True)
    for j, t in enumerate((-.27, -.09, .09, .27)):
        timber(g, p(-.70, t, .245), p(.38+.03*(j % 2), t, .245), .168, .028, 650+j, udir=np.r_[e, 0.],
               bevel=.004, cuts=(23, 7, 3), tint=OAK*(.9+.1*(j % 3)), weather=.55, knot=True, outside=True)
    straw = Group('Stable yard | straw on the sledge', STRAW)
    rng = np.random.default_rng(12)
    s, t = rng.uniform(-.68, .36, 420), rng.uniform(-.34, .34, 420)
    q = SLEDGE+s[:, None]*d+t[:, None]*e

    def deck(x, y):
        dx, dy = x-SLEDGE[0], y-SLEDGE[1]
        return plane[0]*(dx*d[0]+dy*d[1])+plane[1]*(dx*e[0]+dy*e[1])+plane[2]+.272
    scattered(straw, rng, deck, q[:, 0], q[:, 1], .26, dark=.7, lift=.03)
    strip(boxes, SLEDGE-.70*d, SLEDGE+.76*d, .34)
    return g, straw


def loose(land):
    """Straw and droppings on the ways of the yard."""
    g = Group('Stable yard | straw underfoot', STRAW)
    dung = Group('Stable yard | droppings', EARTH)
    rng = np.random.default_rng(4242)
    n = 9000
    x, y = rng.uniform(-3., 7.5, n), rng.uniform(-79.5, -63., n)
    u, v = plan.uv(x, y)
    keep = plan.depth_within(plan.OUTLINE, x, y) > .3
    keep &= ~((u > -5.7) & (u < 7.5) & (abs(v) < 2.62))
    door = np.hypot(u-1.3, v+3.2)
    heap = np.hypot((u-5.2)/1.6, (v+3.5)/1.3)
    chance = .05+.75*ramp(door, 2.4, .3)+.45*ramp(heap, 1.7, .8)+.18*ramp(noise(x*1.3, y*1.3, 3), .1, .6)
    keep &= rng.random(n) < chance
    scattered(g, rng, land.height, x[keep], y[keep], .25, dark=.72, lift=.012)
    for k in range(9):
        c = (np.array([[-.7, -75.9], [.9, -76.4], [.4, -72.1], [2.3, -70.6], [.6, -74.4], [3.9, -77.7],
                       [-.2, -76.5], [7.1, -78.2], [12.6, -72.4]])[k]+rng.normal(0., .12, 2))
        for j in range(rng.integers(6, 12)):
            q = c+rng.normal(0., .075, 2)
            r = rng.uniform(.021, .033)
            lump(dung, at(land, q, r*(.55+.5*(j > 6))), r*1.12, r, r*.8,
                 np.array([.135, .098, .046])*rng.uniform(.75, 1.25), 9*k+j, rough=.86)
    return g, dung


class Flat:
    @staticmethod
    def height(x, y):
        return 0.*np.asarray(x, float)


def close(land, boxes):
    """Three woven hurdles, each set up several times round the close."""
    groups = []
    for k, name in enumerate(HURDLES):
        g = Group(name, WICKER)
        hurdle(g, Flat, np.array([-.5*PANEL, 0., 0.]), np.array([.5*PANEL, 0., 0.]), (1.02, .95, 1.06)[k],
               np.random.default_rng(1300+k), 21+7*k, True)
        groups.append(g)
    rows = {name: [] for name in HURDLES}
    rng = np.random.default_rng(44)
    lines = [(a, b) for a, b in zip(FENCE[:-1], FENCE[1:])]+[tuple(STOP)]
    count = 0
    for a, b in lines:
        length = np.linalg.norm(b-a)
        n = max(1, round(length/(.97*PANEL)))
        d = (b-a)/length
        for j in range(n):
            p, q = a+(b-a)*j/n, a+(b-a)*(j+1)/n
            zp, zq = land.height(*p), land.height(*q)
            c = .5*(p+q)
            slope = (zq-zp)/np.linalg.norm(q-p)
            z = min(.5*(zp+zq), land.height(*c))-.03
            scale = np.linalg.norm(q-p)/PANEL*1.02
            turn = np.arctan2(d[1], d[0])+rng.normal(0., .012)+(np.pi if count % 2 else 0.)
            rows[HURDLES[count % 3]].append([float(w) for w in (*c, z, turn, scale, *(slope*d))])
            count += 1
        strip(boxes, a, b, .09)
    return groups, rows


def make(land):
    boxes = []
    groups = walls(land, boxes)
    for build in (posts, dunghill, trough, rail, mounting_stone, haystack, tools, sledge):
        groups.extend(build(land, boxes))
    d, e, _ = trough_frame(land)
    for key, p in enumerate((np.array(plan.xy(-.22, -2.86)), TROUGH-1.12*d+.05*e)):
        groups.append(bucket(land, p, .7+key, key))
        boxes.append([p[0]-.13, p[1]-.13, p[0]+.13, p[1]+.13])
    groups.extend(loose(land))
    hurdles, rows = close(land, boxes)
    for g in groups+hurdles:
        g.object()
    return boxes, rows
