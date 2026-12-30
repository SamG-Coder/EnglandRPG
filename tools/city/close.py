"""The churchyard of the Minster: its gate in Petergate, the paved way to the
south door, trodden ways, graves, the houses and walls round it and its trees.

That the yard was to be shut in by a wall twelve feet high with gates is known
(licence of 1285), that a path came from Petergate and that the dean and the
canons lived round it as well, see docs/history/york.md. What each side of it
looked like, which way the paths went and where the graves lay is a guess."""
import numpy as np

import gate
import gothic
import kit
import minster_goods as goods
import plan
import roof
import stone
import street
import town
import weather
from kit import UP
from weather import noise, smooth

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
LIME = np.array([.560, .505, .395])      # older and darker than the walls of the church
LEAD = np.array([.205, .220, .232])
OAK = np.array([.185, .152, .115])
YARD = [tuple(q) for q in town.PLACES['Minster Yard']]
GATE = 'Minster Gates'

# What stands along the sides of the yard. A side is known by its first corner:
# houses as (how far along, how wide, storeys), and doors in the wall.
HOUSES = {6: ((3.2, 6.3, 2), (15.5, 7.3, 2), (22.9, 5.3, 1), (35.6, 6.8, 2)), 8: ((4.6, 7.3, 2), ), 19: ((9.0, 7.3, 2), (16.5, 6.8, 2)),
          20: ((11.2, 6.8, 2), )}
DOORS = {9: 10.4, 19: 4.4}
WALLED = 0, 1, 2, 5, 6, 7, 8, 9, 19, 20, 21       # these sides have a wall, and this one a fence of the masons
FENCED = 18
HIGH = 3.1                               # the most that is left of its twelve feet over the ground
PIECE = 3.

# Ways: half their width and their line. The first is paved.
MAIN = 1.75, [(-243.4, -131.4), (-241.2, -124.), (-237.2, -113.), (-231.6, -101.), (-229.3, -94.), (-229., -87.)]
WAYS = [(.95, [(-238.2, -115.), (-248., -104.), (-262., -90.5), (-283., -80.8), (-303., -78.4), (-312.4, -73.2), (-317.4, -64.5), (-316.4, -57.), (-311.5, -53.)]),
        (.75, [(-316.4, -57.), (-321., -48.), (-322.6, -39.)]),
        (.80, [(-231.5, -99.), (-222., -96.5), (-210., -93.), (-198., -86.), (-189.5, -84.)]),
        (.55, [(-236., -110.), (-224., -115.), (-210., -122.), (-199.5, -119.)]),
        (.45, [(-268., -89.), (-262., -101.), (-264.5, -108.6)])]
# Trees: where, which and how large.
TREES = [((-275.5, -83.6), 'ash', .92), ((-203.6, -110.5), 'elm-old', .72), ((-321.5, -62.6), 'ash', .74), ((-216.4, -131.6), 'ash', .70),
         ((-300.4, -83.4), 'thorn', .95), ((-256.4, -121.6), 'elder', .90), ((-197.4, -98.2), 'thorn', .84), ((-332.2, -58.6), 'elder', .80),
         ((-227.4, -141.8), 'elder', .72), ((-250.4, -112.6), 'thorn', .72)]
CROSS = np.array([-247.4, -97.6])
NEW = 6                                  # graves on which no grass grows yet


def frame(k):
    """The first corner of a side, its direction, its length and the way in."""
    a, b = np.array(YARD[k], float), np.array(YARD[(k+1) % len(YARD)], float)
    long = float(np.hypot(*(b-a)))
    d = (b-a)/long
    return a, d, long, np.array([d[1], -d[0]])


def rim(x, y):
    """Metres to the nearest side of the yard, and to the walls of the church."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    out = [np.full(x.shape, 1e3) for _ in range(2)]
    for k in range(len(YARD)):
        a, d, long, _ = frame(k)
        t = np.clip((x-a[0])*d[0]+(y-a[1])*d[1], 0., long)
        i = int(11 <= k <= 16)
        out[i] = np.minimum(out[i], np.hypot(x-a[0]-d[0]*t, y-a[1]-d[1]*t))
    return out


def beside(line, x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    out = np.full(x.shape, 1e3)
    for a, b in zip(np.array(line[:-1], float), np.array(line[1:], float)):
        long = np.hypot(*(b-a))
        d = (b-a)/long
        t = np.clip((x-a[0])*d[0]+(y-a[1])*d[1], 0., long)
        out = np.minimum(out, np.hypot(x-a[0]-d[0]*t, y-a[1]-d[1]*t))
    return out


def inside(x, y):
    odd = np.zeros(np.shape(x), bool)
    for (ax, ay), (bx, by) in zip(YARD, YARD[1:]+YARD[:1]):
        if ay != by:
            odd ^= ((ay > y) != (by > y)) & (x < (bx-ax)*(y-ay)/(by-ay)+ax)
    return odd


def buttresses():
    """The ground that the buttresses of the church take of the yard."""
    c, out = np.array(plan.MINSTER), []

    def add(x, y, a, b):
        out.append([tuple(c+(x+s*a, y+t*b)) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for i in range(8):
        add(-81.+72.5/8.*i+.75*(i == 0), -18.4, .85, 1.3)
    for y in (-16.5, -7.6, 7.6, 16.5):
        add(-81.8, y, 1.05, 1.05)
    for i, y in enumerate(np.linspace(10., 34.4, 5)):
        for e in (-1., 1.):
            if i > (1 if e < 0. else 0):
                add(e*16.2, -y, .75, .7)
    for e in (-1., 1.):
        add(e*7.75, -35.6, .85, .8)
        add(e*14.95, -35.6, .75, .75)
    return out


def graves():
    """Where the dead lie, their feet to the east: middle, direction, size and
    kind of each. Two or three generations lie in loose rows, thicker south of
    the church, and the ways lead round them."""
    rng = np.random.default_rng([1368, 1285])
    rows = []
    for j, y in enumerate(np.arange(-144., -37., 2.15)):
        for x in np.arange(-335., -188., 3.05):
            rows.append((x+rng.normal(0., .34)+1.1*(j % 2), y+rng.normal(0., .22), rng.normal(0., .055), rng.uniform(.84, 1.08), rng.random()))
    p = np.array(rows)
    x, y = p[:, 0], p[:, 1]
    on = inside(x, y)
    side, wall = rim(x, y)
    on &= (side > 1.9) & (wall > 2.8) & (np.hypot(x-CROSS[0], y-CROSS[1]) > 3.1)
    for half, line in [MAIN]+WAYS:
        on &= beside(line, x, y) > half+1.45
    for q, _, _ in TREES:
        on &= np.hypot(x-q[0], y-q[1]) > 1.7
    much = noise(np.column_stack([x, y, 0.*x]), 15., 801)*.65+noise(np.column_stack([x, y, 0.*x]), 5., 802)*.35
    much = much+.16*smooth((-78.-y)/22.)*smooth((x+296.)/30.)
    # Of the old ones many have sunk until nobody sees them.
    return p[on & (much-rng.uniform(0., .42, len(p)) > .44)]


_graves = []


def dug(g):
    """Which of them are new."""
    out = np.zeros(len(g), bool)
    out[np.argsort(abs(g[:, 0]+215.)+abs(g[:, 1]+104.))[:40:7][:NEW]] = True
    return out


def hollow(x, y):
    """How much lower the ground is beneath the floor of the church. The yard is
    drawn as far as into its walls, and there it would come through the stones."""
    x, y = np.asarray(x, float)-plan.MINSTER[0], np.asarray(y, float)-plan.MINSTER[1]
    out = np.zeros(x.shape)
    for corners in goods.floors()[:2]:
        a, b, c, d = *np.min(corners, 0)-.65, *np.max(corners, 0)+.65
        out = np.maximum(out, smooth(np.minimum(np.minimum(x-a, c-x), np.minimum(y-b, d-y))/.3))
    return .14*out


def mounds(x, y):
    """How much higher the ground is over the graves."""
    if not _graves:
        _graves.append(graves())
    x, y = np.asarray(x, float), np.asarray(y, float)
    out = np.zeros(x.shape)
    near = np.flatnonzero((x > -340.) & (x < -184.) & (y > -148.) & (y < -34.))
    if not len(near):
        return out
    from scipy.spatial import cKDTree
    g = _graves[0]
    far, k = cKDTree(g[:, :2]).query(np.column_stack([x[near], y[near]]), distance_upper_bound=1.9)
    ok = np.isfinite(far)
    near, k = near[ok], k[ok]
    q = g[k]
    u, v = x[near]-q[:, 0], y[near]-q[:, 1]
    c, s = np.cos(q[:, 2]), np.sin(q[:, 2])
    u, v = (u*c+v*s)/(.98*q[:, 3]), (v*c-u*s)/.47
    # Most of them have sunk with the years.
    high = .05+.21*(q[:, 4]*7.31 % 1.)**1.3
    out[near] = high*np.exp(-(abs(u)**3.2+abs(v)**2.4))
    return out


def ground(it):
    """What the ground of the yard is used for on a backs.Plan, and which of it
    is paved."""
    import backs
    own = it.drawn([YARD, town.passage(GATE, -.12)])
    i, j = np.nonzero(own)
    x, y = (it.lower+(np.stack([i, j], 1)+.5)*backs.STEP).T
    p = np.column_stack([x, y])
    some, fine = backs.loose(p, 7., 811), backs.loose(p, 2.2, 812)
    side, wall = rim(x, y)
    use = np.where(.7*some+.3*fine > .60, backs.GRASS, backs.MEADOW)
    # Rain from the roofs and the feet of beggars keep the foot of the church bare here and there.
    use[(wall < .5+1.4*some) & (fine > .40)] = backs.YARD
    door = np.array([[-229., -90.], [-312.3, -53.], [-243.6, -132.]])
    worn = np.min([np.hypot(x-a, y-b)/r for (a, b), r in zip(door, (6.4, 4.6, 4.2))], 0)
    use[worn+.55*(some-.5)+.45*(fine-.5) < .82] = backs.COURT
    for half, line in WAYS:
        use[beside(line, x, y)+.9*(fine-.5)+.7*(some-.5) < half] = backs.PATH
    # Masons cross it with their stones.
    chips = np.hypot((x+192.5)/5.5, (y+84.)/8.)+.5*(some-.5)+.4*(fine-.5) < .9
    use[chips] = backs.CHIPS
    far = beside(MAIN[1], x, y)
    use[far+.8*(fine-.5) < MAIN[0]+.75] = backs.COURT
    it.use[i, j], it.owner[i, j] = use, 4000001
    it.paved = np.zeros(it.size, bool)
    stones = (far+.55*(fine-.5) < MAIN[0]) | (np.hypot(x+229., (y+89.2)*.8)+.7*(fine-.5) < 3.7)
    it.paved[i[stones], j[stones]] = True
    it.paved |= it.drawn([town.passage(GATE, -.12)])
    # Up to the threshold of the south door, and under its arch.
    sill = it.drawn([[(-231.4, -92.), (-226.6, -92.), (-226.6, -86.2), (-231.4, -86.2)]])
    it.paved |= sill
    it.use[sill] = backs.COURT


# Things

def cross_on_steps(rng):
    """The cross of the churchyard, on three steps with eight sides."""
    m = kit.Mesh()
    z = -.15
    for r, high in ((1.50, .41), (1.10, .25), (.72, .25)):
        kit.turned(m, (0., 0., z), [(r, 0.), (r, high-.03), (r-.03, high), (0., high)], LIME*np.exp(rng.normal(0., .06)), 'limestone', 8, .92, start=np.pi/8.)
        for k in range(8):                        # joints of its stones
            a = np.pi/8.+k*np.pi/4.
            c, s = np.cos(a), np.sin(a)
            kit.beams(m, [[(r-.05)*c, (r-.05)*s, z+.02]], [[(r-.05)*c, (r-.05)*s, z+high-.02]], .055, .055, LIME*.55, rng, up=X, cuts=1, edge=.01, wander=0.,
                      kind='limestone')
        z += high
    kit.boxes(m, [[0., 0., z+.21]], [.27, .27, .22], LIME*.95, rng, bevel=.05, kind='limestone')
    z += .42
    cut = [(.150, 0.), (.150, .12), (.115, .20), (.095, 1.95), (.13, 2.0), (.165, 2.08), (.165, 2.16), (0., 2.16)]
    kit.turned(m, (0., 0., z), cut, LIME, 'limestone', 8, .9, start=np.pi/8.)
    z += 2.16
    for a, b, w in (((0., 0., z-.02), (0., 0., z+.98), .15), ((-.34, 0., z+.56), (.34, 0., z+.56), .14)):
        kit.beams(m, [a], [b], w, w*.9, LIME*1.04, rng, up=Y, cuts=3, edge=.03, wander=.004, kind='limestone')
    p = [[-.41, 0., z+.56], [.41, 0., z+.56], [0., 0., z+1.03]]
    kit.boxes(m, p, [.075, .075, .075], LIME*1.02, rng, bevel=.03, kind='limestone')
    return m


def slab(rng, k):
    """A stone over a grave, higher in its middle, with a cross on it. Its head
    is on -x. The oldest have sunk to one side."""
    m = kit.Mesh()
    long, a, b = 1.86, .37, .27                  # wider at the head
    high, tone = .10+.05*(k % 2), LIME*np.exp(rng.normal(0., .10))*[1., .99, .95]
    n = 12
    x = np.linspace(-.5*long, .5*long, n+1)
    w = a+(b-a)*np.linspace(0., 1., n+1)
    ridge = high+(.09 if k % 3 else .02)
    prof = lambda i: [(-w[i], -.2), (-w[i], high-.02), (-w[i]+.03, high), (0., ridge), (w[i]-.03, high), (w[i], high-.02), (w[i], -.2)]
    p = np.array([[[x[i], q[0], q[1]] for q in prof(i)] for i in range(n+1)])
    p[:, 1:6] += rng.normal(0., .004, (n+1, 5, 3))
    for j in range(6):
        for i in range(n):
            kit.flat(m, [p[i, j], p[i+1, j], p[i+1, j+1], p[i, j+1]], tone, 'limestone', .93)
    for i, s in ((0, -1), (n, 1)):
        q = p[i] if s < 0 else p[i][::-1]
        for t in range(1, 6):
            kit.flat(m, [q[0], q[t], q[min(t+1, 6)]], tone, 'limestone', .93)
    # the cross
    top = lambda x: ridge+.012
    if k % 3:
        kit.beams(m, [[-.72, 0., top(0)]], [[.80, 0., top(0)]], .055, .03, tone*1.05, rng, cuts=4, edge=.01, wander=.002, kind='limestone')
        kit.beams(m, [[-.46, -.20, high+.055]], [[-.46, .20, high+.055]], .055, .05, tone*1.05, rng, cuts=3, edge=.01, wander=.002, kind='limestone')
    else:
        ring = np.linspace(0., 2.*np.pi, 17)
        q = np.stack([-.46+.17*np.cos(ring), .17*np.sin(ring), 0.*ring+ridge+.006], 1)
        kit.beams(m, q[:-1], q[1:], .04, .03, tone*1.05, rng, cuts=1, edge=.008, wander=0., kind='limestone')
        kit.beams(m, [[-.62, 0., ridge+.006], [-.46, -.16, ridge+.004]], [[.74, 0., ridge+.006], [-.46, .16, ridge+.004]], .045, .03, tone*1.05, rng, cuts=2,
                  edge=.008, kind='limestone')
    return leaning(m, *(rng.normal(0., [.020, .030, .02]) if k < 4 else rng.normal(0., [.045, .075, .02])))


def headstone(rng, k):
    """A low stone at the head of a grave, a disc with a cross or a plain one."""
    m, tone = kit.Mesh(), LIME*np.exp(rng.normal(0., .1))
    if k % 2:
        ring = np.linspace(-.18*np.pi, 1.18*np.pi, 15)
        r = .235
        q = [(-.105, -.3), (.105, -.3)]+[(r*np.cos(a), .52+r*np.sin(a)) for a in ring]
    else:
        ring = np.linspace(0., np.pi, 9)
        q = [(-.20, -.3), (.20, -.3)]+[(.20*np.cos(a), .42+.20*np.sin(a)) for a in ring]
    q = np.array(q)
    n = len(q)
    c = np.array([0., .42])
    for s in (-1., 1.):
        rows = [[(0., *c), (0., *q[i]), (0., *q[(i+1) % n])] for i in range(n)]
        for t in rows:
            t = np.array(t)[:, [0, 1, 2]]+[s*.055, 0., 0.]
            kit.flat(m, t if s > 0. else t[::-1], tone, 'limestone', .93)
    for i in range(n):
        a, b = q[i], q[(i+1) % n]
        kit.flat(m, [[-.055, *a], [-.055, *b], [.055, *b], [.055, *a]], tone*.97, 'limestone', .93)
    z = .52 if k % 2 else .44
    kit.beams(m, [[.060, 0., z-.17], [.060, -.15, z]], [[.060, 0., z+.17], [.060, .15, z]], .05, .025, tone*1.06, rng, up=X, cuts=2, edge=.008, wander=.001,
              kind='limestone')
    return leaning(m, *rng.normal(0., [.05, .09, .05]))


def wooden_cross(rng, k):
    m, tone = kit.Mesh(), OAK*np.exp(rng.normal(.15, .16))*[1., 1.02, 1.06]
    high = rng.uniform(.62, 1.02)
    kit.beams(m, [[0., 0., -.3]], [[0., 0., high]], .075, .045, tone, rng, up=X, cuts=5, edge=.008, wander=.004)
    kit.beams(m, [[.035, -.22, high*.74]], [[.035, .22, high*.74+rng.normal(0., .012)]], .065, .030, tone*1.06, rng, up=X, cuts=3, edge=.006, wander=.003)
    kit.rods(m, [[.045, 0., high*.74]], [[.060, 0., high*.74]], .010, OAK*.7, 'timber', 6)
    return leaning(m, *rng.normal(0., [.05, .10, .08]))


def fresh(rng):
    """A grave of this summer: clods and stones, settling."""
    m = kit.Mesh()
    u, v = np.meshgrid(np.linspace(-1.1, 1.1, 15), np.linspace(-.62, .62, 9), indexing='ij')
    high = .30*np.exp(-(abs(u/.98)**3.4+abs(v/.44)**2.6))
    p = np.stack([u, v, 0.*u], -1).reshape(-1, 3)
    p[:, 2] = high.ravel()*(1.+.45*(noise(p, .22, 821)-.5))-.03+.02*(noise(p, .09, 822)-.5)
    edge = (abs(u) > 1.05) | (abs(v) > .58)
    p[edge.ravel(), 2] = -.09
    z = p[:, 2].reshape(u.shape)
    du, dv = np.gradient(z, 2.2/14, 1.24/8)
    n = kit.unit(np.stack([-du, -dv, 0.*z+1.], -1))
    i, j = (q.ravel() for q in np.meshgrid(np.arange(14), np.arange(8), indexing='ij'))
    q = i*9+j
    tone = street.MUD*1.25*np.exp(.5*(noise(p, .16, 823)-.5))[:, None]
    m.add(p.reshape(15, 9, 3), n, p.reshape(15, 9, 3)[..., :2], tone.reshape(15, 9, 3), 'loam',
          np.concatenate([np.stack([q, q+9, q+10], 1), np.stack([q, q+10, q+1], 1)]), .97)
    k = 70
    at = np.column_stack([rng.uniform(-1., 1., k), rng.normal(0., .30, k)])
    high = .30*np.exp(-(abs(at[:, 0]/.98)**3.4+abs(at[:, 1]/.44)**2.6))
    size = np.clip(.022*np.exp(rng.normal(0., .5, k)), .008, .055)
    street.lumps(m, np.column_stack([at, high-.02]), size, kit.paint(street.MUD*1.2, rng, k, .22, .03), rng)
    return m


def leaning(mesh, a, b, turn=0.):
    """Tipped a little about x and y, as what stands in earth for years."""
    v, _ = mesh.arrays()
    for i, j, q in ((1, 2, a), (2, 0, b), (0, 1, turn)):
        c, s = np.cos(q), np.sin(q)
        for o in (0, 3):
            p, r = v[:, o+i].copy(), v[:, o+j].copy()
            v[:, o+i], v[:, o+j] = c*p-s*r, s*p+c*r
    return mesh


# Walls and the gate

def masonry(rng, k):
    """Three metres of the wall round the yard, with a rough head of slabs."""
    m, h = kit.Mesh(), .5*PIECE
    high, thick = HIGH-(0. if k == 'door' else .08*(k % 3)), .62
    tone = LIME*np.exp(rng.normal(0., .05))
    with stone.Coarser(1.8):
        for o, d, out in (((-h, 0., 0.), X, -Y), ((h, thick, 0.), -X, Y)):
            holes = [stone.Opening(h, -.3, .62, 1.55, 1.5, .22, .22)] if k == 'door' else []
            stone.pierced(m, np.array(o), d, out, PIECE, high, rng, holes, 1, start=-.8, tone=tone, course=(.17, .31), block=(.26, .66),
                          spread=.16, joint=(.006, .013))
    top = high
    n = 7
    cut = np.linspace(-h, h, n+1)+np.r_[0., rng.normal(0., .05, n-1), 0.]
    for a, b in zip(cut[:-1], cut[1:]):
        kit.boxes(m, [[.5*(a+b), .5*thick, top+.05]], [.5*(b-a)-.006, .5*thick+.07, .06+.012*rng.random()], tone*np.exp(rng.normal(0., .08)), rng, bevel=.02,
                  kind='limestone')
        kit.boxes(m, [[.5*(a+b), .5*thick, top+.15]], [.5*(b-a)-.012, .5*thick-.10, .055], tone*np.exp(rng.normal(-.05, .08)), rng, bevel=.03, kind='limestone')
    m.ledges.append((np.array([-h, -.07, top]), np.array([h, -.07, top]), .2, .9))
    if k == 'door':
        x = (np.arange(7)+.5)*1.24/7.-.62
        kit.beams(m, np.stack([x, 0.*x+.27, 0.*x-.3], 1), np.stack([x, 0.*x+.27, 0.*x+2.55], 1), .172, .05, OAK, rng, up=Y, cuts=4, edge=.006)
        kit.boxes(m, [[0., .24, .42], [0., .24, 1.45]], [.56, .006, .034], street.IRON, rng, bevel=.003, kind='iron')
        kit.boxes(m, [[0., .33, 1.1]], [.70, .03, 1.5], OAK*.5, rng, bevel=.004)
    return m


def gatehouse(rng):
    """The gate of the churchyard at the end of Stonegate: an arch of stone with
    a chamber over it for the man who keeps it. Its front is y = 0."""
    m = kit.Mesh()
    _, _, w, _ = town.GATEWAYS[GATE]
    deep, high, half = 3.4, 6.5, .5*w
    arch = stone.Opening(half, -.4, 1.46, 2.25, 1.35, .40, .5*deep)
    near = dict(course=(.22, .34), block=(.34, .80), tone=LIME*1.05, spread=.13, joint=(.005, .011), cell=.42)
    for o, d, out, first in (((0., 0., 0.), X, -Y, True), ((w, deep, 0.), -X, Y, False)):
        holes = [arch]+[stone.Opening(half+s*1.25, 4.55, .30, 5.35, 1.4, .16, .28, 'glass', 1) for s in (-1., 1.)]
        if first:
            holes.append(stone.Opening(half, 4.45, .34, 5.45, 1.4, .13, .34, 'dark'))
        stone.pierced(m, np.array(o), d, out, w, high, rng, holes, 2, start=-1., quarry=.13, **near)
        path = np.array(o)+out*0.+d*np.linspace(0., w, 6)[:, None]
        for z in (4.12, high-.06):
            gothic.run(m, [(-.02, -.10), (.11, -.05), (.13, .02), (-.02, .12)], path+UP*z, out, UP, LIME*1.05, rng, spread=.08)
            m.ledges.append((path[0]+UP*z, path[-1]+UP*z, .22, .9))
        gothic.arch(m, np.array(o)+d*half+UP*2.25, d, out, 1.46+.40, arch.top-2.25+.42, [(.10, -.02), (.10, .08), (.03, .13), (-.02, .05), (-.02, -.02)], LIME*1.08, rng,
                    count=9)
        stone.battlement(m, np.array(o)[:2], (np.array(o)+d*w)[:2], rng, out, high, breast=.52, merlon=.55, wide=.82, gap=.52, tone=LIME*1.05)
    for s, x in ((-1., 0.), (1., w)):            # what shows over the eaves of its neighbours
        o = np.array([x, deep if s < 0. else 0., 0.])
        stone.wall(m, o, Y*s, X*s, deep, high+.5, rng, start=5., **near)
    kit.flat(m, [[0., 0., high+.05], [w, 0., high+.05], [w, deep, high+.05], [0., deep, high+.05]], LEAD, 'plain', .5)
    # its two leaves are folded back into the passage
    n = 8
    y = deep+.10+(np.arange(n)+.5)*1.44/n
    r = 1.35*1.46                                # they are highest where they meet
    top = 2.22+np.sqrt(r*r-(1.44-(y-deep-.10)+r-1.44)**2)
    for s, x in ((1., .16), (-1., w-.16)):
        kit.beams(m, np.stack([0.*y+x, y, 0.*y+.05], 1), np.stack([0.*y+x, y, top], 1), .060, 1.44/n-.003, kit.paint(OAK, rng, n, .12, .015), rng, up=Y, cuts=4,
                  edge=.006)
        for z in (.45, 1.35, 2.25):
            kit.boxes(m, [[x+s*.036, deep+.80, z]], [.006, .66, .034], street.IRON, rng, bevel=.002, kind='iron')
    return m


class Yard:
    """All of it, on the ground of a city."""

    def __init__(self, city):
        self.city, self.shut = city, []

    def own(self, *q):
        return self.city.own('close', *q)

    def build(self):
        self.gate()
        self.sides()
        self.stones()
        self.city.taken += self.shut+buttresses()

    def gate(self):
        c = self.city
        at, d, w, deep = town.GATEWAYS[GATE]
        at, d = np.array(at), np.array(d)/np.hypot(*d)
        back = np.array([-d[1], d[0]])
        z = float(c.ground.height(*(at+d*.5*w+back*1.5)))
        mesh = gatehouse(self.own('gate')).placed((*at, z), d)
        c.part(GATE, mesh, years=1.25)
        # Nobody leaves his logs in the gateway.
        c.entries += [at+d*w*s+back*t for s in (.25, .5, .75) for t in (-.7, 1.)]
        for s, n in ((-1., 'left'), (1., 'right')):
            q = at+d*(.5*w+s*(.5*w+1.46)*.5)+back*1.7
            self.shut.append([tuple(q+d*a*.25*(w-2.92)+back*b*1.75) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            q = at+d*(.5*w+s*(.5*w-.14))+back*4.2
            self.shut.append([tuple(q+d*a*.12+back*b*.80) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        # its saint, and the lantern under the arch
        x, y = at+d*.5*w+back*.16
        c.prototype('Close saint', lambda: weather.age(goods.statue(0), lambda x, y: 0.*np.asarray(x)-3., years=1.)).append(
            [x, y, z+4.47, float(np.arctan2(-back[1], -back[0]))-.5*np.pi, .98, 0., 0.])
        c.hang((*(at+d*.5*w+back*1.7), z+3.35), d)
        c.footprints.append((*(at+d*.5*w+back*1.7), *d, .5*w, 1.7))

    def sides(self):
        """Houses of canons and walls between them."""
        import whole
        c = self.city
        mesh = kit.Mesh()
        for k in WALLED:
            a, d, long, within = frame(k)
            spans, at = [], 0.
            for s, wide, storeys in HOUSES.get(k, ()):
                p = a+d*s-within*.06
                here = p+d*.5*wide
                key, h = c.choose(here, wide, storeys, False)
                c.copy(key, h, p, d, 1., mesh, 'Minster Yard')
                spans.append((at, s))
                at = s+wide
            spans.append((at, long))
            for u, v in spans:
                door = DOORS.get(k)
                if door is not None and not u+1.5 <= door <= v-1.5:
                    door = None
                self.wall(a+d*u, a+d*v, within, None if door is None else door-u)
        if mesh.count:
            c.part('Shops of Minster Yard', mesh)
        a, d, long, within = frame(FENCED)
        n = int(long/2.)
        for i in range(n):
            if i in (3, 4):                       # here the masons bring their stone out
                continue
            k = int(self.own('fence', i).integers(3))
            name = f'Paling 20 {k}'
            c.put(name, lambda: whole.paling(c.own(name), 2.), a+d*(i+.5)*long/n-within*.1, d, tilt=False, lift=-.05)

    def wall(self, a, b, within, door=None):
        """A wall from a to b in pieces that follow the ground in steps. Seen
        from the yard it has its face on the edge of it."""
        c, long = self.city, float(np.hypot(*(b-a)))
        if long < .5:
            return
        d = (b-a)/long
        if door is None:
            spans = [(0., long)]
        else:
            spans = [(0., door-.5*PIECE), (door+.5*PIECE, long)]
        rows = [] if door is None else [('door', door, 1.)]
        for u, v in spans:
            if v-u < .4:
                continue
            n = max(1, int(round((v-u)/PIECE+.15)))
            for i in range(n):
                k = int(kit_dice(a+d*(u+i))*5.)
                rows.append((k, u+(i+.5)*(v-u)/n, 1. if n*PIECE <= v-u+.9 else (v-u)/n/PIECE))
        for k, s, size in rows:
            p = a+d*s
            ends = np.array([p-d*1.4, p, p+d*1.4])-within*.3
            z = float(c.ground.height(*ends.T).min())
            # a piece that is too long reaches into the house beside it
            size = float(np.clip(size, .55, 1.))
            q = p-within*0.
            c.prototype(f'Close wall {k}', lambda: weather.age(masonry(c.own('close wall', k), k), lambda x, y: 0.*np.asarray(x), years=1.5, green=1.4)).append(
                [*q, z+HIGH*(1.-size)*.8, float(np.arctan2(-d[1], -d[0])), size, 0., 0.])

    def stones(self):
        """The graves, the cross and what stands about."""
        c = self.city
        own = lambda name: c.own('close', name)
        aged = lambda make, years=1.5: lambda: weather.age(make(), lambda x, y: 0.*np.asarray(x), years=years, green=1.8)
        c.many('Yard cross', aged(lambda: cross_on_steps(own('cross'))), CROSS, (1., .04), tilt=False)
        self.shut.append([tuple(CROSS+1.5*np.array([np.cos(q), np.sin(q)])) for q in np.arange(8)*np.pi/4.+np.pi/8.])
        g = graves()
        d = np.column_stack([np.cos(g[:, 2]), np.sin(g[:, 2])])
        r = g[:, 4]
        head = g[:, :2]-d*(1.02*g[:, 3])[:, None]
        new = dug(g)
        flat, upright, wood = (r < .15) & ~new, (r > .15) & (r < .27) & ~new, (r > .27) & (r < .49) | new
        k = (r*1000.).astype(int)
        for i in range(6):
            on = flat & (k % 6 == i)
            c.many(f'Yard slab {i}', aged(lambda: slab(own(f'slab {i}'), i)), g[on, :2], d[on], .92+.16*(r[on]*31. % 1.))
        for i in range(4):
            on = upright & (k % 4 == i)
            c.many(f'Yard stone {i}', aged(lambda: headstone(own(f'stone {i}'), i)), head[on], d[on], .85+.35*(r[on]*31. % 1.), tilt=False)
        for i in range(4):
            on = wood & (k % 4 == i)
            c.many(f'Yard wooden cross {i}', lambda: wooden_cross(own(f'wood {i}'), i), head[on], d[on], .85+.3*(r[on]*31. % 1.), tilt=False)
        for i in range(2):
            on = np.flatnonzero(new)[i::2]
            c.many(f'Yard new grave {i}', lambda: fresh(own(f'new {i}')), g[on, :2], d[on])
        print('graves', len(g), 'slabs', flat.sum(), 'stones', upright.sum(), 'crosses of wood', wood.sum(), 'new', new.sum())
        for p, way, name in (((-233.9, -90.0), (1., 0.), 'Minster form'), ((-224.1, -90.0), (1., 0.), 'Minster form')):
            if name in c.stock:
                c.many(name, None, p, way)
                self.shut.append([tuple(np.array(p)+(s*.95, t*.18)) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        for (x, y), name, size in TREES:
            self.shut.append([(x+.36*size*s, y+.36*size*t) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    def trees(self):
        rows = []
        for i, ((x, y), name, size) in enumerate(TREES):
            z = float(self.city.ground.height(x, y))
            rows.append(dict(species=name, root=[x, y, round(z-.05, 3)], angle=round(1.7*i % 6.28-3.14, 3), scale=size))
        return rows

    def sward(self):
        """Grass between the graves: short where feet and sheep keep it down,
        long at the walls, round the stones and where nobody goes."""
        c, g = self.city, self.city.ground
        rng = self.own('sward')
        n = 90000
        x, y = rng.uniform(-337., -186., n), rng.uniform(-147., -35., n)
        on = inside(x, y)
        x, y = x[on], y[on]
        _, cover = g.colour(x, y)
        side, wall = rim(x, y)
        far = np.min([beside(line, x, y)-half for half, line in [MAIN]+WAYS], 0)
        q = graves()
        by = np.full(len(x), 9.)
        for a in q[q[:, 4] < .49]:
            by = np.minimum(by, np.hypot(x-a[0], y-a[1]))
        spot = np.column_stack([x, y, 0.*x])
        tuft = noise(spot, 4.2, 831)*.5+noise(spot, 1.1, 832)*.5
        long = np.maximum.reduce([smooth((1.5-side)/1.1), smooth((1.3-wall)/.9), .8*smooth((1.25-by)/.5), smooth((tuft-.60)/.10)])
        long = long*smooth(far/1.4)
        keep = rng.random(len(x)) < cover*(.62+.5*long)*(.30+.70*smooth(far/2.2))-.05
        x, y, long, far, cover = x[keep], y[keep], long[keep], far[keep], cover[keep]
        z, (dx, dy) = g.height(x, y), g.slope(x, y, .25)
        made = 0
        for k in np.flatnonzero(np.hypot(dx, dy) < 1.4):
            kind = 'edge' if cover[k] < .6 or far[k] < .35 else 'tall' if rng.random() < .82*long[k] else 'low'
            rows = c.SWARD[kind]
            name, count, _, size = rows[int(rng.choice(len(rows), p=[r[2] for r in rows]))]
            c.borrow(f'{name} {int(rng.integers(count))+1:02}').append([x[k], y[k], z[k], rng.uniform(0., 6.28), rng.uniform(*size), dx[k], dy[k]])
            made += 1
        # docks and nettles at the feet of the walls
        rows = []
        for k in WALLED+(FENCED, ):
            a, d, length, within = frame(k)
            s = np.arange(.6, length, .8)
            rows.append(a+d*(s+rng.normal(0., .3, len(s)))[:, None]+within*rng.uniform(.15, .8, len(s))[:, None])
        p = np.concatenate(rows)
        p = p[(noise(np.column_stack([p, 0.*p[:, 0]]), 3.5, 833) > .5) & (np.min([beside(line, *p.T)-half for half, line in [MAIN]+WAYS], 0) > .6)]
        for i in range(3):
            c.borrow(f'Banks | Curled dock {i+1:02}').extend(np.column_stack([p[i::3], g.height(*p[i::3].T)-.02, rng.uniform(0., 6.28, len(p[i::3])),
                                                                              rng.uniform(.6, 1.15, len(p[i::3])), 0.*p[i::3]]).tolist())
        print('tufts in the churchyard', made, 'weeds', len(p))


def kit_dice(p):
    import backs
    return float(backs.dice(int(round(10.*p[0]))+100000, int(round(10.*p[1]))+100000, 841))
