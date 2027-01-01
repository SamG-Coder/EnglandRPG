"""The church beside the street: one nave, a lower chancel and a round apse, with rough
walls, squared stones at the corners and round the door, a row of corbels under the
eaves, and a gable with two bells over the west front. It is shut, and there is
nothing within it. docs/history/camp.md says what is known of such churches.

x runs along the church to the altar, y to its left hand, which looks to the street,
and z is up from the ground. The middle of the west front is nought."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/q) for q in ('highlands', 'city', 'way')]
import adobe  # noqa: E402
import caliza  # noqa: E402
import kit  # noqa: E402
import rubblework as rubble  # noqa: E402
import stone  # noqa: E402
from caliza import DRESSED, LIME, NEAR, OVER  # noqa: E402
from kit import OAK, UP, unit  # noqa: E402
from stone import Opening  # noqa: E402

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
LOW = -.75                                    # so deep its walls go into the earth
T = np.tan(adobe.PITCH)
BRONZE = np.array([.200, .150, .070])
flat = lambda z: lambda s: np.full(np.shape(s), float(z))


def rough(mesh, a, b, high, rng, sight=NEAR, holes=(), top=None, low=LOW, **more):
    caliza.face(mesh, a, b, low, high, rng, sight, holes, top, flat(0.), tone=LIME, course=(.12, .28), block=(.18, .52), grit=max(.014, caliza.GRIT.get(sight, 0.)), **more)


def squared(mesh, a, b, high, rng, holes=(), top=None, low=LOW, orders=1, course=(.20, .32), block=(.30, .62)):
    """A face of squared stones, its outside on the right hand of whoever goes from a to b."""
    a, b = np.append(np.asarray(a, float), 0.), np.append(np.asarray(b, float), 0.)
    d = unit(b-a)
    stone.wall(mesh, a, d, np.cross(d, UP), float(np.linalg.norm(b-a)), high, rng, holes, course, block, DRESSED, top, .12, low, LIME*.85, .012, orders=orders, cell=.15, joint=(.004, .010), wear=1.4)


def framed(mesh, a, b, o, rng, orders=1, foot=.22):
    """The dressed stones round a hole in such a face, and darkness behind it or the door in it."""
    a, b = np.append(np.asarray(a, float), 0.), np.append(np.asarray(b, float), 0.)
    d = unit(b-a)
    out = np.cross(d, UP)
    stone.frame(mesh, a, d, out, o, rng, DRESSED, orders=orders, foot=foot)
    if o.kind == 'door':
        stone.leaves(mesh, a, d, out, o, rng, np.array([.155, .125, .095]))
    elif o.kind == 'dark':
        w, z0, z1 = o.half+.08, o.sill-.08, o.top+.08
        p = a+d*o.at-out*(o.reveal-.03)
        kit.flat(mesh, [p-d*w+UP*z0, p+d*w+UP*z0, p+d*w+UP*z1, p-d*w+UP*z1], [.012, .011, .010], 'plain', 1.)


def corbels(mesh, a, b, level, rng, every=.62, bend=None):
    """The corbels under an eave and the thin stones they carry. Each of them has one of
    five shapes: hollow, rounded, stepped, a roll, and plain. Those of an apse go round it."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = float(np.linalg.norm(b-a)) if bend is None else bend[1]*(bend[3]-bend[2])
    n = max(2, int(round(long/every)))
    for k in range(n):
        s = (k+.5)*long/n
        if bend is None:
            d = unit(b-a)
            out, p = np.cross(d, UP), a+d*s
        else:
            t = bend[2]+s/bend[1]
            out = np.array([np.cos(t), np.sin(t), 0.])
            d, p = np.cross(UP, out), np.append(bend[0], 0.)+out*bend[1]
        kind, wide, tone = int(rng.integers(5)), rng.uniform(.10, .125), DRESSED*np.exp(rng.normal(-.05, .09))
        line = {0: [(.0, 0.), (.24, 0.), (.24, -.05), (.17, -.09), (.10, -.16), (.05, -.25), (0., -.28)],
                1: [(.0, 0.), (.24, 0.), (.245, -.06), (.21, -.15), (.13, -.22), (.05, -.265), (0., -.28)],
                2: [(.0, 0.), (.24, 0.), (.24, -.08), (.16, -.085), (.16, -.17), (.08, -.175), (.08, -.27), (0., -.28)],
                3: [(.0, 0.), (.22, 0.), (.25, -.05), (.25, -.10), (.20, -.145), (.12, -.15), (.05, -.20), (0., -.28)],
                4: [(.0, 0.), (.24, 0.), (.24, -.10), (.02, -.28), (0., -.28)]}[kind]
        q = np.array(line)
        m = len(q)
        for side in (-1., 1.):
            f = p+d*side*wide+out*(q[:, :1]-.02)+UP*(level+q[:, 1:])
            c = np.concatenate([f, f.mean(0)[None]])
            fan = np.stack([np.arange(m), (np.arange(m)+1) % m, np.full(m, m)], 1)
            w = c[fan[1]]
            fan = fan[:, ::-1] if np.cross(w[1]-w[0], w[2]-w[0])@d*side < 0. else fan
            mesh.add(c, np.broadcast_to(d*side, c.shape), np.concatenate([q, q.mean(0)[None]])+rng.uniform(0., 5., 2), tone, 'crag', fan, .9)
        for i in range(1, m-1):
            u, v = q[i], q[i+1]
            c = np.array([p+d*t*wide+out*(w[0]-.02)+UP*(level+w[1]) for w in (u, v) for t in (-1., 1.)])
            n_ = unit(np.cross(c[1]-c[0], c[2]-c[0]))
            n_ = n_ if n_@(out-UP*.6) > 0. else -n_
            g = np.array([[0, 1, 3], [0, 3, 2]])
            g = g[:, ::-1] if np.cross(c[1]-c[0], c[3]-c[0])@n_ < 0. else g
            mesh.add(c, np.broadcast_to(n_, c.shape), np.array([[-wide, 0.], [wide, 0.], [-wide, .1], [wide, .1]])+rng.uniform(0., 5., 2), tone, 'crag', g, .9)
    # what lies on them
    s = 0.
    while s < long-1e-3:
        w = rng.uniform(.5, .95)
        w = long-s if long-s-w < .3 else w
        if bend is None:
            d = unit(b-a)
            out, p = np.cross(d, UP), a+d*(s+.5*w)
        else:
            w = min(w, .5)
            t = bend[2]+(s+.5*w)/bend[1]
            out = np.array([np.cos(t), np.sin(t), 0.])
            d, p = np.cross(UP, out), np.append(bend[0], 0.)+out*bend[1]
        kit.boxes(mesh, p+out*.11+UP*(level+.055), [.5*w-.003, .17, .055], DRESSED*np.exp(rng.normal(-.03, .08)), rng, np.stack([d, out, np.cross(d, out)], 1)[None], .016, 'crag', .9)
        s += w


def tiled(mesh, rng, strips, x0, x1, half, eaves, over=.30):
    """Both slopes of a roof along x. The rows of tiles and the ridge are noted for whoever
    sets them: (name, how many in a row, x, y, z, turn)."""
    run = half+over
    count = int(np.ceil(run/np.cos(adobe.PITCH)/adobe.STEP))
    low = eaves-over*T+.10
    n = int(np.ceil((x1-x0)/adobe.WIDE))
    for face in (0, 1):
        for k in range(n):
            at = (x0+k*adobe.WIDE, -run, 0.) if face == 0 else (x1-k*adobe.WIDE, run, np.pi)
            strips.append(('Tiles', count, *at[:2], low+rng.normal(0., .005), at[2]))
    top = low+run*T
    for k in range(int((x1-x0)/.36)+1):
        strips.append(('Ridge', 0, min(x0+.02+.36*k, x1-.2), 0., top+.028+rng.normal(0., .008), 0.))
    # what carries them
    for s in (-1., 1.):
        q = np.array([[x0, s*run, low-.03], [x1, s*run, low-.03], [x1, 0., top-.03], [x0, 0., top-.03]])
        kit.flat(mesh, q if s < 0. else q[::-1], adobe.MUD*.7, 'mudcoat', .95)
        q = q-UP*.07
        kit.flat(mesh, q[::-1] if s < 0. else q, [.115, .088, .060], 'plain', .95)
    return top


def cone(mesh, rng, at, radius, eaves, top):
    """The roof of the apse: rings of tiles that grow fewer towards the chancel."""
    at, over = np.asarray(at, float), .30
    run = radius+over
    tilt = np.arctan2(top-eaves+over*T, run)
    rows = int(np.ceil(run/np.cos(tilt)/adobe.STEP))
    low = eaves-over*T+.10
    for r in range(rows):
        t = r*adobe.STEP*np.cos(tilt)
        far = run-t
        n = max(2, int(round(np.pi*far/adobe.WIDE)))
        for k in range(n+1):
            for lid in (False, True):
                if not lid and k == n:
                    continue
                a = -.5*np.pi+np.pi*(k+(0. if lid else .5))/n
                out = np.array([np.cos(a), np.sin(a), 0.])
                way = unit(-out*np.cos(tilt)+UP*np.sin(tilt))
                side = np.cross(UP, out)
                up = unit(np.cross(way, -side))
                up = up if up[2] > 0. else -up
                p = np.array([*at, low+t*np.tan(tilt)])+out*far+up*((.046 if lid else .028)+.008*rng.random())
                narrow = min(1., np.pi*far/n/adobe.WIDE*1.02)
                adobe.shell(mesh, p, (.092 if lid else .078)*narrow, (.076 if lid else .094)*narrow, .445, .013, unit(way-up*.030), adobe.burnt(rng), rng, up, 1. if lid else -1.)
    a = np.linspace(-.5*np.pi, .5*np.pi, 33)
    rim = np.stack([at[0]+run*np.cos(a), at[1]+run*np.sin(a), 0.*a+low-.03], 1)
    peak = np.array([*at, low+run*np.tan(tilt)-.03])
    for lift, flip in ((0., 1), (-.07, -1)):
        p = np.concatenate([rim, peak[None]])+UP*lift
        f = np.stack([np.arange(32), np.arange(1, 33), np.full(32, 33)], 1)
        mesh.add(p, np.broadcast_to(UP*flip, p.shape), p[:, :2], adobe.MUD*.7, 'mudcoat', f if flip > 0 else f[:, ::-1], .95)


def bell(mesh, at, rng, size=1.):
    """A small bell on its yoke."""
    line = [(0., .50), (.10, .485), (.145, .42), (.165, .30), (.19, .14), (.245, .02), (.255, 0.), (.235, .004), (.17, .16), (.14, .30), (.10, .42), (0., .44)]
    kit.turned(mesh, np.asarray(at, float)-UP*.52*size, [(r*size, z*size) for r, z in line], BRONZE*np.exp(rng.normal(0., .1)), 'iron', 36, .42, soft=True)
    kit.beams(mesh, [np.asarray(at, float)-Y*.44], [np.asarray(at, float)+Y*.44], .13, .17, OAK*.8, rng, cuts=5, edge=.014, hewn=.005)
    kit.rods(mesh, [np.asarray(at, float)-UP*.14], [np.asarray(at, float)-UP*.60*size], .012, [.06, .052, .046], 'iron', 8, .6)


def gable(mesh, rng, half, peak):
    """The wall with the bells that stands on the west front."""
    thick, wide, foot, high = .82, 1.95, peak-1.25, peak+2.35
    top = lambda s: high+.95*(1.-abs(np.asarray(s, float)-wide)/wide)
    holes = lambda: [Opening(wide+u, peak+.35, .41, peak+1.35, 1., .24, .41, foot=True) for u in (-.83, .83)]
    for a, b in (((0., wide), (0., -wide)), ((thick, -wide), (thick, wide))):
        these = holes()
        squared(mesh, a, b, high+.95, rng, these, top, foot)
        for o in these:
            framed(mesh, a, b, o, rng, foot=.16)
    squared(mesh, (0., -wide), (thick, -wide), high, rng, low=foot)
    squared(mesh, (thick, wide), (0., wide), high, rng, low=foot)
    for s in (-1., 1.):
        stone.coping(mesh, (.5*thick, s*(wide+.08), high-.02), (.5*thick, 0., high+.96), thick+.16, .13, rng, DRESSED, .5)
        kit.boxes(mesh, [[.5*thick, s*(wide+.02), peak+.18]], [.5*thick+.07, .06, .07], DRESSED*.95, rng, None, .02, 'crag', .9)
        bell(mesh, (.5*thick, s*.83, peak+1.52), rng, 1. if s < 0. else .84)
    for x in (-.045, thick+.045):
        kit.boxes(mesh, [[x, 0., peak+.18]], [.06, wide+.06, .07], DRESSED*.95, rng, None, .02, 'crag', .9)
    # a cross of stone on its point
    z = high+.98
    kit.boxes(mesh, [[.5*thick, 0., z+.12], [.5*thick, 0., z+.50], [.5*thick, 0., z+.56]], [[.14, .14, .13], [.055, .065, .34], [.050, .24, .060]], DRESSED*.9, rng, None, .018, 'crag', .9)


def portal(mesh, rng, at, half):
    """The door to the street: a block that stands out before the wall, with three arches one
    within the other."""
    wide, deep, high = 3.3, .42, 3.55
    y = half+deep
    o = Opening(.5*wide, 0., .62, 1.75, 1., .66, .62, 'door', proud=.0, foot=False)
    a, b = (at+.5*wide, y), (at-.5*wide, y)
    squared(mesh, a, b, high, rng, [o], orders=3)
    framed(mesh, a, b, o, rng, orders=3)
    squared(mesh, (at-.5*wide, y), (at-.5*wide, half-.05), high, rng)
    squared(mesh, (at+.5*wide, half-.05), (at+.5*wide, y), high, rng)
    corbels(mesh, (*a, 0.), (*b, 0.), high+.02, rng, .46)
    # Slabs lie on it against the wall, and two steps before it.
    s = -.5*wide-.1
    while s < .5*wide+.05:
        w = min(rng.uniform(.42, .7), .5*wide+.1-s)
        tilt = np.stack([X, unit(np.array([0., 1., -.30])), np.cross(X, unit(np.array([0., 1., -.30])))], 1)
        rubble.rough_slabs(mesh, np.array([[at+s+.5*w, half+.27, high+.20]]), np.array([[.5*w-.004, .40, .045]]), tilt[None], DRESSED[None]*np.exp(rng.normal(-.08, .08)), rng, 'crag')
        s += w
    for k, (reach, low) in enumerate(((.50, -.06), (.92, -.19))):
        s = -1.25-.2*k
        while s < 1.25+.2*k-.01:
            w = min(rng.uniform(.55, 1.0), 1.25+.2*k-s)
            stone.worn(mesh, [at+s+.5*w, y+reach-.24, low], [.5*w-.004, .26, .10], np.stack([X, Y, UP]), DRESSED*np.exp(rng.normal(-.06, .07)), rng, .03, kind='crag')
            s += w


def build(size, rng):
    """The whole of it, and where the rows of its tiles lie. size is the record of village.py."""
    mesh, strips = kit.Mesh(), []
    (long, wide), (more, less), radius, eaves = size['nave'], size['chancel'], size['apse'], size['eaves']
    h, c = .5*wide, .5*less
    low = eaves-.75
    slit = lambda at, sill=2.55, half=.11, tall=.95: Opening(at, sill, half, sill+tall, 1., .20, .42, 'dark')
    door = size['door']
    # the nave, and its corners before its walls
    for p, d in (((0., h), (1., -1.)), ((0., -h), (1., 1.)), ((long, h), (-1., -1.)), ((long, -h), (-1., 1.))):
        caliza.corner(mesh, p, (d[0], 0.), (0., d[1]), LOW, eaves-.02, rng, NEAR, DRESSED, .02, (.38, .66), (.22, .30), (.22, .34))
    north = [slit(long-2.4)]
    for a, b, holes in (((long, h), (0., h), north), ((0., -h), (long, -h), [slit(2.9), slit(7.6)])):
        # Nobody comes to its south side.
        rough(mesh, a, b, eaves, rng, NEAR if holes is north else OVER, holes)
        for o in holes:
            framed(mesh, a, b, o, rng)
        corbels(mesh, (*a, 0.), (*b, 0.), eaves-.11, rng)
    peak = eaves+h*T
    slope = lambda s: eaves+(h-abs(np.asarray(s, float)-h))*T
    eye = [Opening(h, 3.5, .27, 3.77, 1., .24, .42, 'dark', foot=False)]
    rough(mesh, (0., h), (0., -h), peak+.10, rng, NEAR, eye, slope)
    framed(mesh, (0., h), (0., -h), eye[0], rng)
    rough(mesh, (long, -h), (long, h), peak+.10, rng, OVER, (), slope, low=low-.5)
    # The nave is wider than the chancel, and beside that its end is seen down to the ground.
    for a, b in ((-h, -c+.12), (c-.12, h)):
        rough(mesh, (long, a), (long, b), eaves+.02, rng, NEAR)
    for s in (-1., 1.):
        # A row of slabs closes the roof at both ends.
        stone.coping(mesh, (long-.12, s*(h+.22), eaves-.12), (long-.12, 0., peak+.17), .34, .09, rng, DRESSED*.95, .5)
        stone.coping(mesh, (.16, s*(h+.22), eaves-.12), (.16, s*1.9, peak-1.9*T+.17), .34, .09, rng, DRESSED*.95, .5)
    tiled(mesh, rng, strips, .30, long-.28, h, eaves)
    gable(mesh, rng, h, peak)
    portal(mesh, rng, door, h)
    # The chancel is a little narrower and lower.
    end = long+more
    for a, b in (((end, c), (long, c)), ((long, -c), (end, -c))):
        squared(mesh, a, b, low, rng)
        corbels(mesh, (*a, 0.), (*b, 0.), low-.11, rng)
    peak = low+c*T
    rough(mesh, (end, -c), (end, c), peak+.10, rng, OVER, (), lambda s: low+(c-abs(np.asarray(s, float)-c))*T, low=low-1.2)
    for a, b in ((-c, -radius+.16), (radius-.16, c)):
        squared(mesh, (end, a), (end, b), low, rng, block=(.18, .34))
    for s in (-1., 1.):
        stone.coping(mesh, (end-.10, s*(c+.22), low-.12), (end-.10, 0., peak+.17), .30, .09, rng, DRESSED*.95, .5)
    tiled(mesh, rng, strips, long-.06, end-.24, c, low)
    # the apse, of squared stones, with three narrow windows and two half columns
    roof = low-.42
    turn = .5*np.pi
    length = np.pi*radius
    windows = [(t, slit(radius*(t+turn), 1.95, .10, 1.0)) for t in (-.95, 0., .95)]
    # metres along it begin on the south side
    shape = rubble.Round((end, 0., 0.), radius, -turn)
    stone.wall(mesh, (end, -radius, 0.), X, -Y, length, roof, rng, [o for _, o in windows], (.20, .32), (.28, .56), DRESSED, None, .12, LOW, LIME*.85, .012, cell=.14, shape=shape, joint=(.004, .010), wear=1.4)
    for t, o in windows:
        out = np.array([np.cos(t), np.sin(t), 0.])
        d = np.cross(UP, out)
        p = np.array([end, 0., 0.])+out*(radius-.012)-d*o.at
        stone.frame(mesh, p, d, out, o, rng, DRESSED, foot=.22)
        w = o.half+.08
        q = p+d*o.at-out*(o.reveal-.03)
        kit.flat(mesh, [q-d*w+UP*(o.sill-.08), q+d*w+UP*(o.sill-.08), q+d*w+UP*(o.top+.08), q-d*w+UP*(o.top+.08)], [.012, .011, .010], 'plain', 1.)
    for t in (-.48, .48):
        p = np.array([end+radius*np.cos(t), radius*np.sin(t), 0.])
        z = LOW
        while z < roof-.34:
            rise = min(rng.uniform(.34, .52), roof-.30-z)
            kit.turned(mesh, p+UP*z, [(.118, .0), (.122, .006), (.122, rise-.008), (.118, rise-.002)], DRESSED*np.exp(rng.normal(0., .08)), 'crag', 22, .9)
            z += rise
        kit.boxes(mesh, [p+UP*(roof-.22), p+UP*.03], [[.19, .19, .10], [.21, .21, .12]], DRESSED, rng, kit.heading((np.cos(t), np.sin(t)))[None], .03, 'crag', .9)
    corbels(mesh, 0, 0, roof-.11, rng, bend=((end, 0.), radius, -turn, turn))
    cone(mesh, rng, (end, 0.), radius, roof, roof+radius*T)
    return mesh, strips


__all__ = ['build']
