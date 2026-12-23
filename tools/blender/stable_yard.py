"""What stands in the yard of le Stable and round its close. World metres, z up."""
import numpy as np

import stable_ground as plan
from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin, timber
from holding_rubble import PALE as CHALK
from holding_yard_forms import IRON, OAK, PALE, RIND, UP, X, Y, cut_pole, lump, rod, stem
from holding_yard_gate import hurdle
from holding_yard_surface import BARK, CORD, EARTH, METAL, STONE, TIMBER, WICKER, YardGroup as Group
from stable_heaps import ROPE, dunghill, haystack, strip
from stable_stone import Rubble, Wall, block, ring
from stable_straw import stalks

# Cut ends that have stood in the rain for years.
GREY = np.array([.205, .172, .132])
POSTS = np.array([[-.62, -70.25], [-1.62, -73.5]])
TROUGH = np.array([-1.42, -75.0])
LEVEL = .335
RAIL = np.array([[-1.35, -78.05], [1.6, -78.35]])
STEP = np.array([-.02, -69.92])
SLEDGE = np.array([.42, -68.35])
# Walls of dry chalk to the lane, left and right of the entrance, and south.
WALLS = (([.22, -65.25], [-.5, -69.95]), ([-1.74, -73.8], [-2.68, -78.45]), ([-2.45, -79.0], [1.75, -79.42]))
# The fence of the close, from the cottage round to its gate.
FENCE = np.array([[10.07, -63.12], [11.9, -62.5], [17.2, -64.4], [18.9, -71.6], [16.7, -80.6],
                  [9.3, -82.4], plan.GATE[1]])
STOP = np.array([[4.4, -80.2], [7.74, -79.84]])
PANEL = 2.
LEAF = 'Stable yard | leaf of the gate'
HURDLES = tuple('Stable close | '+kind+' hurdle' for kind in ('straight', 'leaning', 'patched'))


def at(land, p, lift=0.):
    return np.array([p[0], p[1], land.height(p[0], p[1])+lift], float)


def unit(d):
    d = np.asarray(d, float)
    return d/np.linalg.norm(d)


def grade(land, x, y):
    """The slope of the ground over the breadth of an armful."""
    return ((land.height(x+.2, y)-land.height(x-.2, y))/.4, (land.height(x, y+.2)-land.height(x, y-.2))/.4)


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


def swung(land):
    """Hinge and free end of the gate to the close as it stands, and how high."""
    north, south = plan.GATE
    way = unit([1., -.22])
    hang = south+.15*way+np.array([0., .06])
    toe = hang+(np.linalg.norm(south-north)-.24)*way
    return hang, toe, max(at(land, hang)[2], at(land, toe)[2])+.10


def gate(land):
    """The leaf of that gate in the words of `stable_house.leaves`."""
    hang, toe, foot = swung(land)
    now, shut = unit(toe-hang), unit(plan.GATE[0]-hang)
    boxes = []
    strip(boxes, hang, toe, .07)
    return dict(id='gate of the close', parts=[LEAF], pivot=np.r_[hang, foot], horn=np.r_[toe-.05*now, foot+1.],
                turn=float(np.arctan2(now[0]*shut[1]-now[1]*shut[0], now @ shut)), shut=shut, barriers=boxes)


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
    leaf = Group(LEAF, TIMBER)
    hang, toe, foot = swung(land)
    length = np.linalg.norm(toe-hang)
    a, b = np.r_[hang, foot], np.r_[toe, foot]
    along = (b-a)/length
    for k, t in enumerate((0., .5, 1.)):
        p = a+t*length*along
        timber(leaf, p-.05*UP, p+1.12*UP, .085, .07, 430+k, udir=along, cuts=(19, 5, 4), tint=OAK*.8,
               weather=.45, knot=True, outside=True)
    across = np.cross(UP, along)
    for k, z in enumerate((.10, .36, .64, 1.00)):
        off = .055*across
        timber(leaf, a+off+z*UP-.05*along, b+off+z*UP+.05*along, .10-.012*(k % 2), .034, 440+k, udir=UP,
               cuts=(34, 5, 4), tint=OAK*(.75+.08*k), weather=.45, knot=True, outside=True)
    timber(leaf, a-.05*across+.14*UP, b-.05*across+.98*UP, .08, .034, 451, udir=UP, cuts=(34, 5, 4),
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
    return g, iron, leaf


def trough_frame(land):
    d = unit(np.array([-2.68, -78.45])-[-1.74, -73.8])
    e = np.array([-d[1], d[0]])
    corners = [TROUGH+s*.8*d+t*.25*e for s in (-1, 1) for t in (-1, 1)]
    z = max(land.height(*c) for c in corners)+.05
    return d, e, z


def scoops(a, b, key):
    """The shallow cuts of an adze, one beside the other: 0 in the middle of a
    cut, 1 where it meets the next."""
    place = np.random.default_rng(key).random((64, 64, 2))
    i, j = np.floor(a).astype(int), np.floor(b).astype(int)
    best = np.ones(np.shape(a))
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            c = place[(i+di) % 64, (j+dj) % 64]
            best = np.minimum(best, (a-i-di-c[..., 0])**2+(b-j-dj-c[..., 1])**2)
    return best


def trough(land, boxes):
    """A trough hewn from one trunk, on two stones, full nearly to the lip."""
    g = Group('Stable yard | hewn trough', TIMBER)
    stones = Group('Stable yard | trough stones', STONE)
    d, e, z = trough_frame(land)
    levels = [(.80, .20, .0), (.835, .245, .035), (.85, .268, .17), (.852, .276, .34), (.848, .274, .43),
              (.838, .262, .452), (.80, .226, .45), (.772, .20, .425), (.762, .19, .30),
              (.735, .165, .15), (.68, .115, .105)]
    # Close rows, with the corners between those levels worn round.
    t = np.r_[np.linspace(0., 4., 34), np.linspace(4.15, 8., 22), np.linspace(8.2, 10., 12)]
    a, b, k = (np.interp(t, np.arange(len(levels)), q) for q in np.transpose(levels))
    for _ in range(3):
        for q in (a, b, k):
            q[1:-1] = .25*q[:-2]+.5*q[1:-1]+.25*q[2:]
    # The corners of a ring lie close together at its bends. Here they are to
    # be evenly spread.
    unit_ring = ring(1., 1., 40000)
    rim = unit_ring*[.85, .27]
    way = np.cumsum(np.linalg.norm(np.diff(rim, axis=0, prepend=rim[:1]), axis=1))
    round_ = way[-1]*np.arange(216)/216
    outline = unit_ring[np.searchsorted(way, round_)]*np.stack((a, b), axis=1)[:, None]
    k = k[:, None]
    wave = noise(outline[..., 0]*2.7, k*5.+outline[..., 1]*4., 3)
    chop = noise(outline[..., 0]*9., k*11.+outline[..., 1]*9., 4)
    cut = scoops(round_/.115+k*3.1, k/.062+.4*np.sin(round_), 5)
    # The heads show the end of the trunk. The cuts lie along the sides.
    side = ramp(abs(outline[..., 0]), .80, .70)
    out = outline*(1.+(.018*wave+.007*chop)[..., None])
    out[..., 1] += np.sign(outline[..., 1])*side*.0085*(cut-.45)
    height = k+.012*wave+.006*chop-.014*ramp(abs(outline[..., 0]), .5, 0.)*(k > .4)
    xyz = (np.r_[TROUGH, z]+out[..., :1]*np.r_[d, 0.]+out[..., 1:]*np.r_[e, 0.]+height[..., None]*UP)
    inner = (t > 5.)[:, None]
    damp = np.where(inner, ramp(k, .45, .36), .75*ramp(k, .2, .02))
    # Sun and rain have turned it grey.
    dry = mix([.225, .180, .130], [.290, .256, .208], ramp(wave+.6*chop+1.6*k, .1, 1.1))
    tint = colour(dry+(np.array([.082, .068, .042])-dry)*damp[..., None], .92+.17*wave+.14*chop+.22*side*(cut-.4))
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


def sledge(land, boxes, straw):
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
    rng = np.random.default_rng(12)
    for t in (-.42, -.05, .22):
        straw.lay('trodden' if t > 0. else 'spent', rng, p(t, rng.normal(0., .06), .262), size=rng.uniform(.6, .85),
                  slope=plane[0]*d+plane[1]*e)
    strip(boxes, SLEDGE-.70*d, SLEDGE+.76*d, .34)
    return (g,)


def dropping(g, c, r, tone, key):
    """One of the balls that a horse leaves. Chewed straw shows in it."""
    a, b = TAU*np.arange(14)/14, np.linspace(-1.38, 1.38, 9)[:, None]
    x, y, z = cos(b)*cos(a+key), cos(b)*sin(a+key), sin(b)+0.*a
    size = 1.+.09*noise(1.6*x+key, 1.6*y+1.4*z, key)+.035*noise(7.*x, 7.*y+6.*z, key+1)
    xyz = np.stack((1.12*x, y, .82*z), axis=-1)*(r*size)[..., None]
    turn = 2.4*key
    xyz = xyz @ np.array([[cos(turn), sin(turn), 0.], [-sin(turn), cos(turn), 0.], [0., 0., 1.]])
    shade = tone*(1.+.34*noise(9.*x, 9.*y+8.*z, key+2))
    g.grid(np.asarray(c)+xyz, colour([.150, .108, .050], shade), .013, .86, around=True, caps=True)


def loose(land, straw):
    """Straw and droppings on the ways of the yard."""
    dung = Group('Stable yard | droppings', EARTH)
    rng = np.random.default_rng(4242)
    count = 0
    while count < 150:
        x, y = rng.uniform(-2.6, 7.), rng.uniform(-79., -63.5)
        u, v = plan.uv(x, y)
        if plan.depth_within(plan.OUTLINE, x, y) < .5 or (-5.8 < u < 7.7 and abs(v) < 2.8):
            continue
        door, heap = np.hypot(u-1.3, v+3.2), np.hypot((u-5.2)/1.6, (v+3.5)/1.3)
        rail, pools = np.hypot((x-.2)/1.8, (y+77.3)/.9), min(plan.pool(k, x, y) for k in range(len(plan.POOLS)))
        if pools > 1.3 and rng.random() < (.07+.8*ramp(door, 2.4, .5)+.6*ramp(heap, 1.9, .9)
                                           + .5*ramp(rail, 1.3, .5)):
            straw.lay('trodden', rng, [x, y, land.height(x, y)-.001], size=rng.uniform(.6, 1.1),
                      slope=grade(land, x, y))
            count += 1
    for k in range(9):
        c = (np.array([[.2, -75.5], [1.1, -76.5], [.4, -72.1], [2.3, -70.6], [.6, -74.4], [3.9, -77.7],
                       [.3, -77.3], [7.1, -78.2], [12.6, -72.4]])[k]+rng.normal(0., .12, 2))
        for j in range(rng.integers(8, 16)):
            # The last ones lie on the others.
            above = j > 8
            q = c+rng.normal(0., .028 if above else .062, 2)
            r = rng.uniform(.021, .033)
            dropping(dung, at(land, q, r*(.55+1.05*above)), r, rng.uniform(.75, 1.25), 16*k+j)
    return (dung,)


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


def make(land, straw):
    boxes = []
    groups = walls(land, boxes)
    for build in (posts, trough, rail, mounting_stone, tools):
        groups.extend(build(land, boxes))
    for build in (dunghill, haystack, sledge):
        groups.extend(build(land, boxes, straw))
    d, e, _ = trough_frame(land)
    for key, p in enumerate((np.array(plan.xy(-.22, -2.86)), TROUGH-1.12*d+.05*e)):
        groups.append(bucket(land, p, .7+key, key))
        boxes.append([p[0]-.13, p[1]-.13, p[0]+.13, p[1]+.13])
    groups.extend(loose(land, straw))
    hurdles, rows = close(land, boxes)
    for g in groups+hurdles:
        g.object()
    return boxes, rows
