"""The mill on the Derwent and the weir that feeds it.

Records name seven mills on one pond in 1258, and three for corn and two for
fulling in 1352. One building stands here for them. How it looked is not known.
An undershot wheel, a face gear on its shaft and a trundle under the stones are
what the mills of the fourteenth century in the Luttrell Psalter and from digs
at Bordesley and Chingley have in common. docs/history/stamford.md has more.

Its own axes: x up the river, y away from the land towards the water, z up from
the floor, which lies level with the land."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent/'city'))
import cottage  # noqa: E402
import furniture as made  # noqa: E402
import kit  # noqa: E402
import market  # noqa: E402
import stone  # noqa: E402
import street  # noqa: E402
import tackle  # noqa: E402
import wares  # noqa: E402
from furniture import board, leaning  # noqa: E402
from kit import UP, Mesh, unit  # noqa: E402
from stone import Opening  # noqa: E402
from weather import noise, smooth  # noqa: E402

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
LONG, DEEP, HIGH = 8.6, 6.2, 2.36
OAK, WET, GREY = np.array([.205, .165, .118]), np.array([.092, .078, .054]), np.array([.255, .232, .195])
ROCK = np.array([.33, .30, .235])
# the shaft: along the mill, and under the floor; the wheel and the gear on it
SHAFT, LOW = .55, -1.55
WHEEL, WIDE, WHEEL_AT = 2.02, .92, .5*DEEP+.68
GEAR, GEAR_AT = .88, 2.30
STONES = np.array([SHAFT, GEAR_AT-.27])
GATE = 3.05                      # the sluice, along the race
ABOVE, BELOW = 5.7, -3.2         # where the wall between race and river begins and ends
RACE = .5*DEEP+.10, .5*DEEP+1.32
DOOR, LIGHT, END_LIGHT = (-2.75, -1.65), (1.75, 2.55), (-.45, .45)
# the wall that holds the bank above the mill: from where to where away from the
# mill, and then along it with the height of its head
BANK = .5*DEEP-.36, .5*DEEP+.04
BANKED = (4.20, 6.05, -1.12), (6.05, 8.30, -1.66)
PIT_LIGHT = 1.30, 1.86, -1.42, -.70      # from where to where along the end wall, and up
HATCH = (-1.55, -.42), (1.42, 2.66)       # the hole in the floor beside the stones


def at(x, y, z):
    return np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(z, float)), -1)


def round_board(mesh, y, r0, r1, thick, rgb, rng, felloes=8, start=0.):
    """A rim of sawn pieces about the shaft, the ends of which meet."""
    for k in range(felloes):
        a = start+np.linspace(k, k+1., 6)*2*np.pi/felloes+np.array([.004, 0, 0, 0, 0, -.004])
        p = np.stack([np.cos(a), 0*a, np.sin(a)], 1)
        tone = kit.paint(rgb, rng, 1, .14, .02)[0]
        for side, n in ((y-.5*thick, -Y), (y+.5*thick, Y)):
            q = np.concatenate([p*r0, p[::-1]*r1])+Y*side
            f = [[i, i+1, 10-i] for i in range(5)]+[[i, 10-i, 11-i] for i in range(5)]
            f = np.array(f)
            if side < y:
                f = f[:, ::-1]
            if np.dot(np.cross(q[f[0][1]]-q[f[0][0]], q[f[0][2]]-q[f[0][0]]), n) < 0.:
                f = f[:, ::-1]
            along = np.concatenate([a, a[::-1]])*.5*(r0+r1)
            mesh.add(q, np.broadcast_to(n, q.shape), np.stack([along, np.repeat([0., r1-r0], 6)], 1), tone, 'timber', f, .84)
        for r, s in ((r0, -1.), (r1, 1.)):
            q = np.concatenate([p*r-Y*.5*thick, p*r+Y*.5*thick])+Y*y
            i = np.arange(5)
            f = np.concatenate([np.stack([i, i+1, i+7], 1), np.stack([i, i+7, i+6], 1)])
            if s*np.dot(np.cross(q[1]-q[0], q[7]-q[0]), p[0]) < 0.:
                f = f[:, ::-1]
            mesh.add(q, np.tile(p*s, (2, 1)), np.stack([np.tile(a*r, 2), np.repeat([0., thick], 6)], 1), tone*.9, 'timber', f, .84)


def wheel(rng):
    """The wheel, its shaft and the gear on it, all turning as one about the
    shaft, which is the zero of this mesh."""
    m = Mesh()
    kit.rods(m, [[0., GEAR_AT-.30, 0.]], [[0., RACE[1]+.30, 0.]], .19, OAK*.62, 'timber', 16, .8)
    for y in (GEAR_AT-.30, RACE[1]+.30, WHEEL_AT-.62):
        kit.turned(m, [0., 0., 0.], [(.196, 0.), (.200, .004), (.200, .05), (.196, .054)], street.IRON, 'iron', 16, .6)
        v = m.parts[-3:]
        for part in v:
            q = part[:, :3].copy()
            part[:, 0], part[:, 1], part[:, 2] = q[:, 0], q[:, 2]+y-.027, -q[:, 1]
            q = part[:, 3:6].copy()
            part[:, 3], part[:, 4], part[:, 5] = q[:, 0], q[:, 2], -q[:, 1]
    pin = made.IRON
    for a, b in ((GEAR_AT-.44, GEAR_AT-.28), (RACE[1]+.28, RACE[1]+.46)):
        kit.rods(m, [[0., a, 0.]], [[0., b, 0.]], .035, pin, 'iron', 10, .5)
    # two rims, each on four arms that clasp the shaft
    for y in (WHEEL_AT-.5*WIDE+.05, WHEEL_AT+.5*WIDE-.05):
        round_board(m, y, WHEEL-.42, WHEEL-.22, .07, WET, rng, 8, rng.uniform(0., 6.))
        for turn in (0., .5*np.pi):
            u, w = np.array([np.cos(turn), 0., np.sin(turn)]), np.array([-np.sin(turn), 0., np.cos(turn)])
            for s in (-1., 1.):
                o = Y*(y+(.045 if turn else -.045))+w*s*.20
                kit.beams(m, [o-u*(WHEEL-.24)], [o+u*(WHEEL-.24)], .13, .07, WET*rng.uniform(.9, 1.3), rng, up=Y, cuts=3, hewn=.003)
    # The boards that the water pushes, on short starts through the rims, about
    # as close as those of the wheel found at Greenwich.
    n = 40
    a = np.arange(n)*2*np.pi/n
    r = np.stack([np.cos(a), 0*a, np.sin(a)], 1)
    side = np.stack([-np.sin(a), 0*a, np.cos(a)], 1)
    c = r*(WHEEL-.17)+Y*WHEEL_AT+rng.normal(0., .004, (n, 3))
    kit.beams(m, c-Y*.5*WIDE, c+Y*.5*WIDE, .34, .028, kit.paint(WET*1.1, rng, n, .20, .03), rng, up=side, cuts=2, hewn=.003)
    for y in (WHEEL_AT-.5*WIDE+.05, WHEEL_AT+.5*WIDE-.05):
        o = r*(WHEEL-.46)+Y*y+side*.035
        kit.beams(m, o, o+r*.36, .075, .055, kit.paint(WET, rng, n, .16, .02), rng, up=side, cuts=1)
    # The gear: two layers of felloes on four arms, with pegs of apple wood that
    # stand out of its face.
    round_board(m, GEAR_AT, GEAR-.24, GEAR, .06, OAK*.95, rng, 6, .2)
    round_board(m, GEAR_AT+.055, GEAR-.24, GEAR, .05, OAK*.85, rng, 6, .75)
    for turn in (.3, .3+.5*np.pi):
        u, w = np.array([np.cos(turn), 0., np.sin(turn)]), np.array([-np.sin(turn), 0., np.cos(turn)])
        for s in (-1., 1.):
            o = Y*(GEAR_AT+.14)+w*s*.19
            kit.beams(m, [o-u*(GEAR-.03)], [o+u*(GEAR-.03)], .11, .08, OAK*.9, rng, up=Y, cuts=2, hewn=.003)
    n = 48
    a = np.arange(n)*2*np.pi/n
    r = np.stack([np.cos(a), 0*a, np.sin(a)], 1)
    o = r*(GEAR-.075)+Y*(GEAR_AT-.03)
    kit.rods(m, o, o-Y*.13, .023, kit.paint([.26, .17, .09], rng, n, .12, .03), 'timber', 7, .5, tip=.8)
    return m


def runner(rng):
    """The upper stone with its spindle and the trundle below, which the pegs of
    the gear push round. The zero is the middle of the spindle on the floor."""
    m = Mesh()
    top = LOW+GEAR-.075
    for z in (top-.20, top+.15):
        kit.turned(m, [0., 0., z], [(0., 0.), (.19, 0.), (.192, .004), (.192, .05), (.19, .055), (0., .055)], OAK, 'timber', 18, .7)
    n = 8
    a = np.arange(n)*2*np.pi/n
    p = np.stack([.145*np.cos(a), .145*np.sin(a), np.full(n, top-.17)], 1)
    kit.rods(m, p, p+UP*.34, .024, [.29, .20, .11], 'timber', 8, .45)
    kit.rods(m, [[0., 0., top-.42]], [[0., 0., .93]], .030, made.IRON, 'iron', 10, .5)
    # the stone from Derbyshire, thicker in the middle, with its eye
    z = .80
    kit.turned(m, [0., 0., z], [(.09, 0.), (.56, 0.), (.575, .02), (.57, .16), (.545, .185), (.30, .215), (.10, .22), (.09, .205), (.09, 0.)],
               [.40, .375, .32], 'limestone', 36, .85, soft=True, wobble=.004)
    # an iron across the eye, and the three notches by which the stone is lifted
    kit.boxes(m, [[0., 0., z+.10]], [.10, .022, .014], made.IRON, rng, None, .003, 'iron', .55)
    for k in range(3):
        a = 2.1*k+.4
        kit.boxes(m, [[.42*np.cos(a), .42*np.sin(a), z+.199]], [.035, .02, .006], [.10, .09, .08], rng,
                  kit.heading((np.cos(a), np.sin(a))), .003, 'iron', .6)
    # meal lies on its edge
    dusty(m, 26, .46, .57, z+.189, rng)
    return m


def dusty(mesh, many, r0, r1, z, rng, at=(0., 0.)):
    a, r = rng.uniform(0., 6.28, many), rng.uniform(r0, r1, many)
    p = np.stack([at[0]+r*np.cos(a), at[1]+r*np.sin(a), np.full(many, z)], 1)
    street.lumps(mesh, p, rng.uniform(.004, .013, many), [.62, .55, .42], rng, .4, 'meal', .95)


def boarded(m, rng, a, b, low, high, holes=(), top=None, line=()):
    """A wall of posts and studs with lapped boards on the outside, which is on
    the right hand of the way from a to b. top gives the height of a gable."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = np.hypot(*(b-a))
    u = np.append((b-a)/long, 0.)
    out = np.cross(u, UP)
    o = np.append(a, 0.)
    head = top or (lambda s: high+0.*np.asarray(s))
    p = lambda s, z, d: o+np.asarray(s, float)[..., None]*u+np.asarray(z, float)[..., None]*UP+np.asarray(d, float)[..., None]*out
    oak = lambda k: kit.paint(OAK, rng, k, .12, .015)
    # sill, posts, studs and rails
    kit.beams(m, [p(0., low+.09, -.10)], [p(long, low+.09, -.10)], .20, .18, oak(1), rng, up=out, cuts=9, hewn=.007)
    line = np.array(line if len(line) else [0., long])
    studs = np.setdiff1d(np.round(np.arange(.55, long-.3, .62), 3), [])
    studs = np.array([s for s in studs if min(abs(line-s)) > .3 and not any(h[0]-.12 < s < h[1]+.12 for h in holes)])
    for s, wide in ((line, .19), (studs, .11)):
        s = np.clip(s, .10, long-.10)
        k = len(s)
        if k:
            z = np.asarray(head(s), float)-.04
            kit.beams(m, p(s, np.full(k, low+.18), np.full(k, -.10)), p(s, z, np.full(k, -.10)), wide, .15, oak(k), rng, up=out, cuts=4,
                      hewn=.006, checks=.6)
    for h in holes:
        for s in (h[0]-.06, h[1]+.06):
            kit.beams(m, [p(s, max(h[2]-.05, low), -.09)], [p(s, high-.05, -.09)], .12, .16, oak(1), rng, up=out, cuts=3, hewn=.005)
        for z in ([h[3]+.05] if h[2] <= low else [h[2]-.05, h[3]+.05]):
            kit.beams(m, [p(h[0]-.10, z, -.085)], [p(h[1]+.10, z, -.085)], .11, .17, oak(1), rng, up=out, cuts=3, hewn=.005)
    if top is None:
        kit.beams(m, [p(0., high-.07, -.10)], [p(long, high-.07, -.10)], .18, .16, oak(1), rng, up=out, cuts=9, hewn=.007)
    # the boards, each a little over the one below, weathered from below
    z, peak = low+.02, float(np.max(head(np.linspace(0., long, 41))))
    a0, b0, z0, t0, tone = [], [], [], [], []
    while z < peak-.05:
        w = rng.uniform(.17, .25)
        s = np.linspace(0., long, 121)
        on = s[np.asarray(head(s)) > z+.35*w]
        if not len(on):
            break
        spans, bits = [(on[0]-.03, on[-1]+.03)], []
        for h in holes:
            if h[2] < z+w-.02 and h[3] > z+.02:
                spans = [q for l, r in spans for q in ((l, min(r, h[0])), (max(l, h[1]), r)) if q[1]-q[0] > .05]
                # what is left of the board under and over a window
                bits += [(h[0], h[1], *q) for q in ((z, h[2]), (h[3], z+w)) if q[1]-q[0] > .02]
        for l, r, q0, q1 in bits:
            a0.append(l+.002)
            b0.append(r-.002)
            z0.append(.5*(q0+q1))
            t0.append(q1-q0+.035)
            tone.append(GREY*np.exp(rng.normal(0., .13)))
        for l, r in spans:
            cut = [l, *[q for q in line[1:-1]+rng.choice([0., .62], len(line[1:-1])) if l+.4 < q < r-.4 and rng.random() < .7], r]
            for q0, q1 in zip(cut[:-1], cut[1:]):
                a0.append(q0+.002)
                b0.append(q1-.002)
                z0.append(z+.5*w)
                t0.append(w+.035)
                damp = smooth((.9-(z-low))/.9)
                tone.append(GREY*np.exp(rng.normal(0., .13))*(1.-.35*damp)*(1.+rng.normal(0., .03)*np.array([1., 0., -1.])))
        z += w
    k = len(a0)
    lean = unit(out*1.-UP*-.10)
    kit.beams(m, p(np.array(a0), np.array(z0)+rng.normal(0., .004, k), np.full(k, -.005)), p(np.array(b0), np.array(z0)+rng.normal(0., .004, k), np.full(k, -.005)),
              np.array(t0), .022, np.array(tone), rng, up=np.broadcast_to(lean, (k, 3)), cuts=3, edge=.004, hewn=.003)


def shell(rng, low):
    """Walls, floor and roof. low is how deep the river lies under the floor."""
    x0, x1, y0, y1 = -.5*LONG, .5*LONG, -.5*DEEP, .5*DEEP
    spec = cottage.Building('Mill', (x0, y0, x1, y1), 0., (x0+.34, x0+2.95, x1-2.95, x1-.34), {}, 1352, spring=HIGH, pitch=1.10, drip=.36,
                            straw=(.265, .186, .108), vent=None, ageing=.72, liggers=2)
    roof, _ = cottage.cottage(spec, 3.4, True, walls=False)
    m = Mesh()
    m.join(roof)
    # The foot of rough stone goes down into the river and stands a hand above
    # the floor. The shaft goes through a slit in it.
    cut = dict(course=(.13, .36), block=(.18, .85), tone=ROCK, spread=.20, joint=(.010, .024), cell=.3)
    # Light for the gear falls through a hole in the end wall.
    slit = Opening(x1-SHAFT, LOW-.34, .30, LOW+.34, None, .16, .34, None, foot=False)
    light = Opening(y1-.5*sum(PIT_LIGHT[:2]), PIT_LIGHT[2], .5*(PIT_LIGHT[1]-PIT_LIGHT[0]), PIT_LIGHT[3], None, .14, .34, None)
    for a, b, out, start, holes in (((x0, y0), (x1, y0), -Y, -.7, ()), ((x1, y0), (x1, y1), X, low-1.1, ()), ((x1, y1), (x0, y1), Y, low-1.2, (slit, )),
                                    ((x0, y1), (x0, y0), -X, low-1.1, (light, ))):
        a, b = np.array(a), np.array(b)
        d = np.append(b-a, 0.)
        spans = [(0., np.hypot(*(b-a)))]
        if out is not X and out is not Y and out[1] < 0.:
            spans = [(0., DOOR[0]-x0), (DOOR[1]-x0, LONG)]
        for l, r in spans:
            stone.pierced(m, np.append(a, 0.)+unit(d)*l, d, out, r-l, .30, rng, holes, start=start, **cut)
        # its inner face, which one sees through the hatch
        i = np.append(a, 0.)-out*.36
        e, end = unit(d), np.hypot(*(b-a))
        # as far as the walls beside it, else its edges come out through them
        q = np.array([i+e*.3+UP*start, i+e*(end-.3)+UP*start, i+e*(end-.3), i+e*.3])
        if not holes:
            kit.flat(m, q[::-1], ROCK*.55, 'limestone', .95)
        else:
            o = holes[0]
            l, r = o.at-o.half, o.at+o.half
            for s0, s1, z0, z1 in ((.3, l, start, 0.), (r, end-.3, start, 0.), (l, r, start, o.sill), (l, r, o.spring, 0.)):
                kit.flat(m, np.array([i+e*s0+UP*z0, i+e*s1+UP*z0, i+e*s1+UP*z1, i+e*s0+UP*z1])[::-1], ROCK*.55, 'limestone', .95)
        top = np.append(a, .30)
        for l, r in spans:
            q = [top+unit(d)*l, top+unit(d)*r, top+unit(d)*r-out*.36, top+unit(d)*l-out*.36]
            kit.flat(m, q, ROCK*.8, 'lime_mortar')
    t = 1.10
    gable = lambda s: HIGH+t*(.5*DEEP-abs(np.asarray(s, float)-.5*DEEP))
    boarded(m, rng, (x0, y0), (x1, y0), .30, HIGH, [(DOOR[0]-x0, DOOR[1]-x0, 0., 1.98), (LIGHT[0]-x0, LIGHT[1]-x0, 1.02, 1.80)], None,
            (0., 1.35, 3.05, 5.75, LONG))
    boarded(m, rng, (x1, y0), (x1, y1), .30, HIGH, (), gable, (0., 2.1, 4.1, DEEP))
    boarded(m, rng, (x1, y1), (x0, y1), .30, HIGH, [(x1-3.0, x1-2.3, 1.15, 1.75)], None, (0., 2.6, 5.4, LONG))
    boarded(m, rng, (x0, y1), (x0, y0), .30, HIGH, [(.5*DEEP+END_LIGHT[0], .5*DEEP+END_LIGHT[1], 1.10, 1.85)], gable, (0., 2.0, 4.2, DEEP))
    planks(m, rng, x0+.30, x1-.30, y0+.20, y1-.34)
    # the leaf of the door stands open against the wall within
    n, w = 5, (DOOR[1]-DOOR[0]-.04)/5
    for k in range(n):
        s = .03+(k+.5)*w
        q = np.array([DOOR[0]-.02-.10*s, y0+.24+s, .33 if k else .33])
        kit.beams(m, [q*[1., 1., 0.]+UP*.05], [q*[1., 1., 0.]+UP*1.95], w-.004, .034, kit.paint(GREY*.8, rng, 1, .1, .02), rng, up=X, cuts=4, hewn=.003)
    for h in (.35, 1.55):
        kit.boxes(m, [[DOOR[0]+.012, y0+.24+.5*n*w, h]], [.005, .46, .025], street.IRON, rng, None, .002, 'iron', .6)
    # and a worn threshold
    kit.beams(m, [[DOOR[0], y0+.02, -.015]], [[DOOR[1], y0+.02, -.015]], .42, .12, OAK*.9, rng, cuts=6, hewn=.008)
    return m


def planks(m, rng, x0, x1, y0, y1):
    """The floor, of wide boards on beams, with the hatch over the gear and a
    hole for the spindle."""
    (h0, h1), (g0, g1) = HATCH
    y = y0
    while y < y1-.04:
        w = min(rng.uniform(.24, .33), y1-y)
        spans = [(x0, x1)]
        for a, b, c, d in ((h0, h1, g0, g1), (STONES[0]-.12, STONES[0]+.12, STONES[1]-.12, STONES[1]+.12)):
            if y+w > c+.03 and y < d-.03:
                spans = [q for l, r in spans for q in ((l, min(r, a)), (max(l, b), r)) if q[1]-q[0] > .05]
        for l, r in spans:
            cut = l+(r-l)*rng.uniform(.3, .7) if r-l > 3.4 else r
            for a, b in ((l, cut), (cut, r)) if cut < r else ((l, r), ):
                worn = .5+.5*noise(np.array([[.5*(a+b), y, 0.]]), 1.6, 77)[0]
                kit.beams(m, [[a+.002, y+.5*w, -.022]], [[b-.002, y+.5*w, -.022]], w-.006, .044, kit.paint(np.array([.27, .225, .165])*(.8+.4*worn), rng, 1, .08, .015),
                          rng, cuts=5, edge=.006, hewn=.003)
        y += w
    for x in np.linspace(x0+.2, x1-.2, 6):
        if h0-.1 < x < h1+.1:
            continue
        kit.beams(m, [[x, y0, -.15]], [[x, y1, -.15]], .18, .20, OAK*.7, rng, cuts=3)
    for x in (h0-.05, h1+.05):
        kit.beams(m, [[x, y0+.4, -.14]], [[x, y1, -.14]], .14, .19, OAK*.8, rng, cuts=3)


def works(r):
    """What stands in the mill: the stones in their hoop, the hopper over them,
    the ark into which the meal falls, sacks, and the miller's bench."""
    h, rng, m = r.h, r.rng, r.mesh
    c = np.append(STONES, 0.)
    dark, pale = made.WOODS['old oak'], made.WOODS['oak'] if 'oak' in made.WOODS else OAK
    # the husk: four stout posts from the floor of the pit, and beams on them
    for sx in (-.62, .62):
        for sy in (-.60, .52):
            q = c+[sx, sy, 0.]
            kit.beams(m, [q-UP*(3.2 if sy > 0. else .0)], [q+UP*.36], .20, .20, dark, rng, up=X, cuts=3, hewn=.007)
        kit.beams(m, [c+[sx, -.80, .44]], [c+[sx, .70, .44]], .18, .18, dark, rng, cuts=4, hewn=.006)
    for sy in (-.62, .54):
        kit.beams(m, [c+[-.86, sy, .57]], [c+[.86, sy, .57]], .16, .10, dark, rng, cuts=4, hewn=.006)
    # the lower stone lies still
    kit.turned(m, c+UP*.60, [(.07, .195), (.60, .195), (.612, .18), (.612, 0.), (.07, 0.)], [.36, .34, .30], 'limestone', 36, .88, soft=False)
    # a hoop of staves round both, open where the stone is watched
    n = 26
    a = np.linspace(.35, 2.*np.pi-.75, n)-.5*np.pi
    p = c+np.stack([.70*np.cos(a), .70*np.sin(a), 0*a+.62], 1)
    kit.beams(m, p, p+UP*rng.normal(.50, .006, n)[:, None], 2.*np.pi*.70*.80/n, .020, kit.paint([.29, .235, .165], rng, n, .10, .02), rng,
              up=np.stack([np.cos(a), np.sin(a), 0*a], 1), cuts=1, edge=.003)
    for z in (.70, 1.02):
        q = c+np.stack([.716*np.cos(a), .716*np.sin(a), 0*a+z], 1)
        kit.rods(m, q[:-1], q[1:], .010, [.21, .15, .09], 'osier', 6)
    # the horse that carries the hopper, and the shoe that shakes the corn down
    for sx in (-.30, .30):
        kit.beams(m, [c+[sx, -.74, 1.15]], [c+[sx, .74, 1.15]], .055, .06, pale, rng, cuts=2)
        for sy in (-.70, .70):
            kit.beams(m, [c+[sx*1.15, sy, .62]], [c+[sx, sy, 1.62]], .05, .05, pale, rng, up=X, cuts=2)
        kit.beams(m, [c+[sx, -.72, 1.58]], [c+[sx, .72, 1.58]], .05, .055, pale, rng, cuts=2)
    top, foot = .36, .085
    q = lambda s, z: [c+[s*a_, s*b_, z] for a_, b_ in ((-1., -1.), (1., -1.), (1., 1.), (-1., 1.))]
    lo, hi = q(foot, 1.28), q(top, 1.80)
    for k in range(4):
        face = np.array([lo[k], lo[(k+1) % 4], hi[(k+1) % 4], hi[k]])
        kit.flat(m, face, np.array([.30, .245, .175])*rng.uniform(.85, 1.1), 'timber', .85)
        inner = face+unit(c+UP*1.6-face.mean(0))*.016
        kit.flat(m, inner[::-1], np.array([.27, .22, .155]), 'timber', .85)
        kit.beams(m, [hi[k]], [hi[(k+1) % 4]], .03, .03, pale, rng, cuts=1)
    # corn in it, heaped to one side
    g = np.linspace(-1., 1., 9)
    u, v = np.meshgrid(g, g, indexing='ij')
    s = .28
    z = 1.665+.05*np.exp(-((u-.2)**2+(v+.1)**2)*2.)-.03*(u*u+v*v)+.004*rng.normal(0., 1., u.shape)
    p = c+np.stack([s*u, s*v, z], -1)
    i, j = (w.ravel() for w in np.meshgrid(np.arange(8), np.arange(8), indexing='ij'))
    w = i*9+j
    grain = np.array([.42, .29, .125])*np.exp(rng.normal(0., .12, (9, 9)))[..., None]
    m.add(p, unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))), np.stack([u, v], -1)*s, grain, 'meal',
          np.concatenate([np.stack([w, w+9, w+10], 1), np.stack([w, w+10, w+1], 1)]), .95)
    k = 420
    a, b = rng.uniform(-s, s, (2, k))
    street.lumps(m, c+np.stack([a, b, np.interp(np.hypot(a-.05, b), [0., .4], [1.722, 1.650])], 1), rng.uniform(.0035, .0055, k),
                 np.array([.46, .32, .14])*rng.uniform(.7, 1.3, (k, 1)), rng, .6, 'meal', .8)
    board(m, c+[-.05, -.12, 1.245], c+[.02, .16, 1.205], .13, .018, pale, rng)
    h.shut.append((STONES-[.92, .90], np.array([STONES[0]+.92, .5*DEEP-.2])))

    # the meal comes down a spout into an ark of boards
    ark = np.array([STONES[0]+1.42, STONES[1]-.10])
    kit.beams(m, [c+[.66, -.12, .70]], [np.append(ark-[.30, 0.], .58)], .17, .02, pale, rng, cuts=1)
    for s in (-.085, .085):
        kit.beams(m, [c+[.66, -.12+s, .74]], [np.append(ark-[.30, -s], .62)], .02, .07, pale, rng, cuts=1)
    for (a, b), (e, f) in (((-.42, -.36), (.42, -.36)), ((.42, -.36), (.42, .36)), ((.42, .36), (-.42, .36)), ((-.42, .36), (-.42, -.36))):
        for z in (.12, .36):
            kit.beams(m, [np.append(ark+[a, b], z)], [np.append(ark+[e, f], z)], .24, .026, kit.paint([.25, .20, .14], rng, 1, .1, .02), rng,
                      up=unit(np.array([f-b, a-e, 0.])), cuts=2)
    heap(m, np.append(ark, .30), (.40, .34), .13, rng)
    h.shut.append((ark-[.50, .44], ark+[.50, .44]))
    r.small(tackle.scoop, ark+[.12, -.10], .5, .39) if hasattr(tackle, 'scoop') else market.bowl(m, np.append(ark+[.12, -.12], .37), rng, .085)

    # sacks: full ones by the door, empty ones over the rail
    for x, y, size in ((3.55, -2.45, .31), (3.62, -1.78, .30), (2.95, -2.50, .28), (3.34, -2.14, .27)):
        street.sack(m, np.array([x, y, .42 if (x, y) == (3.34, -2.14) else 0.]), rng, size)
    h.shut.append((np.array([2.60, -2.85]), np.array([3.95, -1.42])))
    # the rail round the hatch
    (h0, h1), (g0, g1) = HATCH
    for a, b in (((h0-.06, g0-.08), (h1-.02, g0-.08)), ((h0-.06, g0-.08), (h0-.06, g1))):
        for z in (.52, .96):
            kit.rods(m, [np.append(a, z)], [np.append(b, z)], .026, pale*.9, 'bark', 8, .7, rng=rng)
    for q in ((h0-.06, g0-.08), (h1-.02, g0-.08), (h0-.06, g1)):
        kit.rods(m, [np.append(q, -.05)], [np.append(q, 1.02)], .033, pale*.85, 'bark', 9, .7, rng=rng)
    h.shut.append((np.array([h0-.12, g0-.14]), np.array([h1+.05, .5*DEEP-.2])))
    for y, size in ((1.72, .62), (2.18, .55)):
        r.put(wares.towel(rng, .44, (size, size*.7), .034, dye=[.33, .275, .19]), (h0-.06, y), (-1., 0.), .985)

    # the miller's bench: mill bills to dress the stones, his toll dish and tallies
    bench = np.array([-3.42, .55])
    r.put(made.table(rng, 1.9, .56, .80, 'frame', 'old oak', 3), bench, (1., 0.), half=(.95, .26))
    for y, turn in ((.05, .5), (.26, .9), (-.62, 2.4)):
        q = np.append(bench+[.02, y], .822)
        d = np.array([np.cos(turn), np.sin(turn), 0.])
        kit.rods(m, [q-d*.17], [q+d*.17], .013, [.30, .22, .13], 'timber', 8, .6)
        kit.boxes(m, [q+d*.15+UP*.004], [.012, .085, .014], [.16, .155, .15], rng, kit.heading(d), .004, 'iron', .5)
    market.bowl(m, np.append(bench+[-.08, -.30], .803), rng, .115)
    heap(m, np.append(bench+[-.08, -.30], .845), (.09, .09), .025, rng)
    street.pot(m, np.append(bench+[-.13, .62], .803), .07, rng, 'jug', 'olive')
    r.small(wares.cup, bench+[.05, .50], 0., .803)
    r.small(wares.tallies, (-3.98, .10), .5*np.pi, 1.55)
    r.put(made.stool(rng, .42, 'round'), bench+[.72, -.10], (-1., 0.))
    r.place('stool', bench+[.72, -.10], (-1., 0.), .42, edge=.13)
    r.lamp((-3.72, 1.90, 1.86), (1., 0.), 2.30, lit=False)
    # a spare stone leans on the wall, worn out, and a crow to lift the other
    kit.turned(m, [0., 0., 0.], [(.09, 0.), (.50, 0.), (.51, .02), (.505, .11), (.09, .13), (.09, 0.)], [.37, .35, .30], 'limestone', 30, .9)
    tip = m.parts[-5:]
    for part in tip:
        for o in (0, 3):
            q = part[:, o:o+3].copy()
            part[:, o], part[:, o+1], part[:, o+2] = q[:, 0], .16*q[:, 1]-.987*q[:, 2], .987*q[:, 1]+.16*q[:, 2]
        part[:, :3] += [.40, -.5*DEEP+.44, .51]
    h.shut.append((np.array([-.12, -2.86]), np.array([.92, -2.50])))
    m.join(leaning(made.broom(rng, 1.3), [-3.84, -1.30, 0.], [-4.02, -1.36, 1.24]))
    r.small(tackle.pail, (-3.70, -2.40), .3)
    h.shut.append((np.array([-3.86, -2.56]), np.array([-3.54, -2.24])))
    # flour on everything, most of it by the ark
    k = 900
    p = np.concatenate([ark+rng.normal(0., .55, (k//2, 2)), STONES+rng.normal(0., .8, (k//2, 2))])
    on = (abs(p[:, 0]) < .5*LONG-.36) & (abs(p[:, 1]) < .5*DEEP-.4) & ~((p[:, 0] > h0) & (p[:, 0] < h1) & (p[:, 1] > g0))
    p = p[on]
    street.lumps(m, np.column_stack([p, np.full(len(p), .002)]), rng.uniform(.003, .010, len(p)), [.60, .53, .41], rng, .35, 'meal', .95)


def heap(m, at, half, high, rng):
    """Meal as it falls from a spout."""
    n = 11
    g = np.linspace(-1., 1., n)
    u, v = np.meshgrid(g, g, indexing='ij')
    z = high*np.maximum(1.-.9*np.hypot(u+.25, v-.05), 0.)+.006*rng.normal(0., 1., u.shape)
    p = np.asarray(at, float)+np.stack([half[0]*u, half[1]*v, z], -1)
    i, j = (w.ravel() for w in np.meshgrid(np.arange(n-1), np.arange(n-1), indexing='ij'))
    w = i*n+j
    m.add(p, unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))), np.stack([half[0]*u, half[1]*v], -1), [.64, .57, .44], 'meal',
          np.concatenate([np.stack([w, w+n, w+n+1], 1), np.stack([w, w+n+1, w+1], 1)]), .95)


def race(rng, low, pond):
    """The channel beside the mill: its outer wall, the sluice with a man's foot
    board to it, and the block on which the shaft turns outside. low and pond are
    the heights of the river below and above, under the floor."""
    m = Mesh()
    y0, y1 = RACE[1], RACE[1]+.62
    cut = dict(course=(.20, .34), block=(.3, .75), tone=ROCK*.92, spread=.16, joint=(.006, .014), cell=.35)
    a, b, step = ABOVE, BELOW, -1.55
    for x0, x1, top in ((step, a, pond+.30), (b, step, low+.62)):
        long = x1-x0
        stone.wall(m, (x0, y0, 0.), X, -Y, long, top, rng, start=low-1.3, **cut)
        stone.wall(m, (x1, y1, 0.), -X, Y, long, top, rng, start=low-1.5, **cut)
        stone.coping(m, (x0, .5*(y0+y1), top), (x1, .5*(y0+y1), top), .70, .16, rng, ROCK, .62)
    for x, n, top in ((a, X, pond+.30), (b, -X, low+.62), (step, -X, pond+.30)):
        o = (x, y0, 0.) if n[0] > 0. else (x, y1, 0.)
        stone.wall(m, o, Y if n[0] > 0. else -Y, n, y1-y0, top, rng, start=low-1.5, **cut)
    # The bank above the mill is held by a wall as well, lower where it falls.
    y0, y1 = BANK
    for x0, x1, top in BANKED:
        stone.wall(m, (x1, y1, 0.), -X, Y, x1-x0, top, rng, start=low-1.3, **cut)
        stone.wall(m, (x1, y0, 0.), Y, X, y1-y0, top, rng, start=low-1.3, **cut)
        stone.coping(m, (x0, .5*(y0+y1), top), (x1, .5*(y0+y1), top), y1-y0+.06, .15, rng, ROCK, .62)
    # the block under the outer end of the shaft
    z = pond+.46
    kit.beams(m, [[SHAFT-.55, .5*(y0+y1)+.02, z+.02]], [[SHAFT+.55, .5*(y0+y1)+.02, z+.02]], .30, .20, WET*1.6, rng, cuts=4, hewn=.008)
    for s in (-1., 1.):
        kit.beams(m, [[SHAFT+s*.18, .5*(y0+y1)+.02, z+.10]], [[SHAFT+s*.18, .5*(y0+y1)+.02, LOW+.06]], .13, .20, WET*1.8, rng, up=Y, cuts=2)
    # the sluice: two grooved posts, a head beam, and a gate lifted by its tail
    ya, yb = RACE[0]+.02, y0-.02
    for y in (ya+.08, yb-.08):
        kit.beams(m, [[GATE, y, low-.8]], [[GATE, y, .62]], .17, .18, WET*1.5, rng, up=X, cuts=7, hewn=.007)
    kit.beams(m, [[GATE, ya-.10, .68]], [[GATE, yb+.10, .68]], .17, .19, WET*1.9, rng, cuts=3, hewn=.007)
    foot = pond-.42
    n = 4
    for k in range(n):
        kit.beams(m, [[GATE, ya+.16, foot+.12+.235*k]], [[GATE, yb-.16, foot+.12+.235*k]], .23, .045, kit.paint(WET, rng, 1, .15, .03), rng, up=X, cuts=3)
    mid = .5*(ya+yb)
    kit.beams(m, [[GATE-.05, mid, foot]], [[GATE-.05, mid, 1.22]], .11, .07, WET*1.7, rng, up=X, cuts=4, hewn=.004)
    kit.rods(m, [[GATE-.14, mid, z_] for z_ in (.86, 1.02, 1.18)], [[GATE+.06, mid, z_] for z_ in (.86, 1.02, 1.18)], .014, made.IRON, 'iron', 7, .6)
    # the boards on which the miller stands to it
    for k in range(3):
        kit.beams(m, [[GATE+.32+.24*k, ya-.35, pond+.47]], [[GATE+.32+.24*k, y1+.02, pond+.47]], .225, .045, kit.paint(GREY*.8, rng, 1, .12, .02), rng, cuts=4, hewn=.004)
    kit.rods(m, [[GATE+.95, ya+.05, pond+.45], [GATE+.95, yb+.3, pond+.45]], [[GATE+.95, ya+.05, pond+1.4], [GATE+.95, yb+.3, pond+1.4]], .03, GREY*.7, 'bark', 8, .8, rng=rng)
    kit.rods(m, [[GATE+.95, ya-.1, pond+1.38]], [[GATE+.95, yb+.45, pond+1.38]], .026, GREY*.75, 'bark', 8, .8, rng=rng)
    # a rack of stakes keeps weed and branches from the wheel
    n = 13
    y = np.linspace(ya+.02, yb-.02, n)
    kit.rods(m, np.stack([np.full(n, 5.45)+rng.normal(0., .02, n), y, np.full(n, low-.6)], 1),
             np.stack([np.full(n, 5.10)+rng.normal(0., .02, n), y, np.full(n, pond+.38)], 1), .021, kit.paint(WET*1.3, rng, n, .2, .03), 'bark', 6, .8, rng=rng)
    kit.beams(m, [[5.16, ya-.1, pond+.22]], [[5.16, yb+.1, pond+.22]], .10, .10, WET*1.6, rng, cuts=3)
    return m


def weir(rng, crest, face, floor, pond, low):
    """Stakes right through the river with brushwood between them. The stones on
    it come from thrown. crest gives the points of its line for shares from the
    mill to the other bank, face a point so far below the line, floor the ground
    at a point."""
    m = Mesh()
    # two rows of stakes
    long = float(np.hypot(*np.diff(crest(np.linspace(0., 1., 60)), axis=0).T).sum())
    n = int(long/.42)
    for back, over in ((.55, .20), (-.35, .06)):
        t = np.clip((np.arange(n)+.5+rng.normal(0., .12, n))/n, 0., 1.)
        p = face(t, np.full(n, -back)+rng.normal(0., .05, n))
        top = pond+over+rng.normal(.02, .07, n)
        lean = rng.normal(0., .05, (n, 2))
        a = np.column_stack([p, np.full(n, low-.7)])
        kit.rods(m, a, np.column_stack([p+lean, top]), rng.uniform(.032, .052, n), kit.paint(WET*1.5, rng, n, .22, .04), 'bark', 7, .75, tip=.86, rng=rng)
        if back > 0.:
            row, high = t, top
    # withies woven through the upper row
    order = np.argsort(row)
    row, high = row[order], high[order]
    for k in range(7):
        s = np.linspace(0., n-1., 3*(n-1)+1)
        t = np.interp(s, np.arange(n), row)
        q = face(t, -.55+.045*np.cos(np.pi*s+np.pi*(k % 2)))
        z = pond-.42+.075*k+rng.normal(0., .008, len(s))
        q = np.column_stack([q, z])
        keep = rng.random(len(s)-1) > (.03 if k < 6 else .35)
        kit.rods(m, q[:-1][keep], q[1:][keep], rng.uniform(.013, .019), kit.paint(WET*1.4, rng, 1, .2, .04)[0], 'bark', 4, .75, rng=rng)
    # brushwood under the stones, its tips downstream
    k = int(26*long)
    t, off = rng.random(k), rng.uniform(-.5, 2.2, k)
    a = face(t, off)
    b = face(np.clip(t+rng.normal(0., .5, k)/long, 0., 1.), off+rng.uniform(.6, 1.5, k))
    za, zb = (floor(*q.T)+rng.uniform(.02, .16, k) for q in (a, b))
    kit.rods(m, np.column_stack([a, za]), np.column_stack([b, zb]), rng.uniform(.006, .016, k), kit.paint(WET*1.2, rng, k, .3, .05), 'bark', 4, .7, tip=.4, rng=rng)
    return m


def thrown(rng, crest, face, floor):
    """Where the stones lie on the brushwood of the weir and how large they are,
    the largest at the foot where the water falls on them."""
    long = float(np.hypot(*np.diff(crest(np.linspace(0., 1., 60)), axis=0).T).sum())
    k = int(48*long)
    t, off = rng.random(k), rng.uniform(-.3, 3.9, k)
    size = np.exp(rng.normal(np.log(.135+.035*np.clip(off, 0., 3.)), .38, k)).clip(.05, .44)
    p = face(t, off)
    return np.column_stack([p, floor(*p.T)+.22*size]), size
