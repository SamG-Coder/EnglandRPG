"""Where he can go, and what stops him there. People of that time shut their
sown fields with dead hedges of thorn, a lord shut his deer in with a pale of
cleft oak, and the rest is thicket or water."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import kit  # noqa: E402
import way  # noqa: E402
from path import BRIDGE, GAP, MOOR, SLIP, SPLASH, STREET, WOODS  # noqa: E402
from weather import noise  # noqa: E402

A, B = way.A, way.B
THICKET, HEDGE, PALE, OPEN = range(4)
# metres of the road, how far he can go from its middle, and what is there
LEFT = [(0., 3.6, THICKET), (A[1]-8., 2.9, THICKET), (A[2]+20., 2.9, THICKET), (A[3]-3., 3.8, THICKET),
        (A[3]+6., 16., HEDGE), (A[3]+36., 40., HEDGE), (GAP, 42., HEDGE), (SLIP, 40., HEDGE), (SLIP+80., 44., HEDGE),
        (SLIP+190., 40., HEDGE), (SPLASH-30., 34., THICKET), (SPLASH+22., 26., THICKET), (SPLASH+37., 8.5, PALE),
        (WOODS-4., 8.5, PALE), (WOODS+5., 22., THICKET), (STREET-10., 25., THICKET), (STREET+20., 34., HEDGE),
        (BRIDGE-34., 36., HEDGE), (BRIDGE-18., 40., OPEN), (BRIDGE+18., 40., OPEN), (BRIDGE+40., 34., THICKET),
        (MOOR+70., 38., THICKET), (B[0]-6., 34., THICKET), (B[0]+24., 11., THICKET), (B[1]-26., 3.5, THICKET),
        (B[3]-14., 3.5, THICKET), (B[3]+8., 5.2, THICKET), (B[4], 5.4, THICKET)]
RIGHT = [(0., 3.6, THICKET), (A[1]-10., 6.4, THICKET), (A[3]-22., 6.6, THICKET), (A[3]+2., 18., HEDGE),
         (A[3]+36., 48., HEDGE), (GAP, 46., HEDGE), (SLIP, 34., HEDGE), (SLIP+100., 36., HEDGE), (SLIP+190., 34., HEDGE),
         (SPLASH-10., 34., HEDGE), (SPLASH+30., 40., HEDGE), (WOODS-14., 44., HEDGE), (WOODS+6., 32., THICKET),
         (STREET-12., 27., THICKET), (STREET+14., 30., HEDGE), (BRIDGE-22., 30., HEDGE), (BRIDGE-17., 30., OPEN),
         (BRIDGE+18., 30., OPEN), (MOOR+30., 38., THICKET), (B[0]-6., 34., THICKET), (B[0]+24., 12., THICKET),
         (B[1]-26., 5.2, THICKET), (B[3]-14., 5.2, THICKET), (B[3]+8., 5.2, THICKET), (B[4], 5.4, THICKET)]


class Room:
    """How far from here to where his ground ends, less than nought beyond it."""

    def __init__(self, land):
        self.land = land

    def at(self, x, y):
        """Metres to the end of his ground, what stops him there, and where that
        is by the road: metres to the left and along it."""
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
        far, s = way.ROAD.near(x, y)
        p = np.stack([x, y, 0.*x], 1)
        rim, kind = np.empty(len(x)), np.empty(len(x), int)
        for rows, on in ((LEFT, far > 0.), (RIGHT, far <= 0.)):
            m = np.array([r[0] for r in rows])
            rim[on] = np.interp(s[on], m, [r[1] for r in rows])
            kind[on] = np.array([r[2] for r in rows])[np.clip(np.searchsorted(m, s[on], 'right')-1, 0, len(m)-1)]
        wild = np.clip((rim-9.)/12., 0., 1.)
        rough = np.where(kind == THICKET, 9.*(noise(p, 17., 101)-.5)+4.*(noise(p, 6., 102)-.5), 7.*(noise(p, 46., 101)-.5))
        room = rim+wild*rough-abs(far)
        # the ways to the ford and beyond it, up to the river on one side
        for t, inland in ((self.land.others[2], -7.), (self.land.others[3], -13.)):
            q, run = t.line.near(x, y)
            here = np.where(q > 0., 60.-q, q-inland+3.*(noise(p, 9., 103)-.5))
            end = np.minimum(run, t.line.metres[-1]-run)
            # the two ends lie 13 m apart, with the ford between them
            here = np.where(end < .5, np.minimum(here, 9.-abs(q)), here)
            better = (here > room) & (abs(q) < 60.) & (abs(s-BRIDGE) < 130.)
            room[better] = here[better]
            kind[better] = np.where(q[better] > 0., OPEN, THICKET)
        # up along the stream to where it rises
        q, run = self.land.stream.near(x, y)
        spring = self.land.pools[2]
        here = np.where(run < 88., 7.-abs(q)+3.*(noise(p, 8., 104)-.5), -99.)
        here = np.maximum(here, spring[2]+6.-np.hypot(x-spring[0], y-spring[1]))
        better = here > room
        room[better], kind[better] = here[better], THICKET
        # the crofts and the close of the mill at Stamford Bridge
        for at_, along, half in getattr(self.land, 'yards', ()):
            u, v = (x-at_[0])*along[0]+(y-at_[1])*along[1], (y-at_[1])*along[0]-(x-at_[0])*along[1]
            here = np.minimum(half[0]-abs(u), half[1]-abs(v))+1.6*(noise(p, 11., 105)-.5)
            better = here > room
            room[better], kind[better] = here[better], HEDGE
        # The river ends it wherever it is deep.
        return room, kind, far, s

    def line(self, step=1.):
        """The line along which his ground ends, piece by piece, for the kinds
        that somebody has built: middle, direction, kind."""
        from skimage import measure
        lo, hi = self.box()
        nx, ny = (np.ceil((hi-lo)/step)+1).astype(int)
        gx, gy = np.meshgrid(lo[0]+np.arange(nx)*step, lo[1]+np.arange(ny)*step, indexing='ij')
        room = self.at(gx, gy)[0].reshape(gx.shape)
        out = []
        for c in measure.find_contours(room, 0.):
            q = lo+c*step
            run = np.concatenate([[0.], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
            if run[-1] < 6.:
                continue
            m = np.linspace(0., run[-1], int(np.ceil(run[-1]/1.9))+1)
            q = np.stack([np.interp(m, run, q[:, k]) for k in (0, 1)], 1)
            mid, d = .5*(q[1:]+q[:-1]), np.diff(q, axis=0)
            kind = self.at(*mid.T)[1]
            out.append(np.column_stack([mid, d, kind]))
        return np.concatenate(out)

    def box(self, more=4.):
        """The corner points of everything where he can go."""
        s = way.ROAD.metres[::10]
        p, d = way.ROAD.at(s)
        side = np.stack([-d[:, 1], d[:, 0]], 1)
        reach = [np.interp(s, [r[0] for r in rows], [r[1] for r in rows])+7. for rows in (LEFT, RIGHT)]
        every = [p+side*reach[0][:, None], p-side*reach[1][:, None]]
        every += [t.line.points+k for t in self.land.others for k in (-14., 14.)]
        every.append(np.array(self.land.pools[2][:2])+[[-14., -14.], [14., 14.]])
        every += [np.array(at)+np.array([[-1.], [1.]])*(sum(half)+2.) for at, _, half in getattr(self.land, 'yards', ())]
        every = np.concatenate(every)
        return np.floor(every.min(0)-more), np.ceil(every.max(0)+more)


def dead_hedge(rng, long=2.1):
    """Stakes with cut thorn heaped between them."""
    mesh = kit.Mesh()
    wood, twig = np.array([.200, .155, .108]), np.array([.150, .108, .074])
    n = 5
    x = np.linspace(-.5*long, .5*long, n)+rng.normal(0., .05, n)
    y = np.where(np.arange(n) % 2, .16, -.16)+rng.normal(0., .03, n)
    top = rng.uniform(1.05, 1.30, n)
    kit.rods(mesh, np.stack([x, y, 0*x-.15], 1), np.stack([x+rng.normal(0., .05, n), y*.7, top], 1), rng.uniform(.022, .032, n),
             kit.paint(wood, rng, n, .2, .04), 'bark', 6, tip=.8, rng=rng)
    # the thorns lie along it, most of them low
    for layer in range(46):
        z = 1.02*(layer+.5)/46.
        half = rng.uniform(.45, .85)
        c = rng.uniform(-.5*long, .5*long)
        lean, y0 = rng.normal(0., .20), rng.normal(0., .13*(1.25-z))
        t = np.linspace(-1., 1., 5)
        p = np.stack([c+half*t, y0+rng.normal(0., .035, 5)+.10*np.sin(2.*t+rng.uniform(0., 6.)),
                      np.maximum(z+lean*half*t+rng.normal(0., .03, 5)-.10*t*t, .01)], 1)
        r = rng.uniform(.006, .013)
        kit.rods(mesh, p[:-1], p[1:], r*np.linspace(1.2, .7, 4), kit.paint(twig, rng, 1, .28, .05)[0], 'bark', 4, rng=rng)
        # its side twigs
        k = 9
        u = rng.uniform(-1., 1., k)
        a = np.stack([np.interp(u, t, p[:, q]) for q in range(3)], 1)
        b = a+np.stack([rng.normal(.06, .10, k), rng.normal(0., .11, k), rng.normal(.05, .10, k)], 1)
        b[:, 2] = np.maximum(b[:, 2], .01)
        kit.rods(mesh, a, b, .0034, kit.paint(twig*1.1, rng, 1, .25, .05)[0], 'bark', 3, tip=.5, rng=rng)
    return mesh


def pale(rng, long=1.92):
    """Cleft oak: a post, two rails and the pales pegged to them."""
    mesh = kit.Mesh()
    oak = np.array([.235, .215, .180])
    post = np.array([[-.5*long, 0., -.3]])
    kit.beams(mesh, post, post+[[rng.normal(0., .03), rng.normal(0., .03), 1.72]], .13, .11, oak*.8, rng, hewn=.012)
    for z in (.42, 1.12):
        a = np.array([[-.5*long-.05, .05, z+rng.normal(0., .02)]])
        kit.beams(mesh, a, a+[[long+.1, 0., rng.normal(0., .02)]], .06, .09, oak*.9, rng, hewn=.010)
    x = -.5*long+.06
    while x < .5*long-.04:
        wide = rng.uniform(.075, .125)
        if rng.random() > .04:
            low = np.array([[x+.5*wide, .105, .03+rng.uniform(0., .05)]])
            high = low+[[rng.normal(0., .018), rng.normal(0., .008), rng.uniform(1.26, 1.52)]]
            kit.beams(mesh, low, high, wide, .022, kit.paint(oak, rng, 1, .16, .03), rng, cuts=2, wander=.008, edge=.006)
        x += wide+rng.uniform(.015, .05)
    return mesh


def built(room):
    """The pieces of all hedges and pales: name, how to make one, and where."""
    rows = room.line()
    land = room.land
    out = {}
    river = abs(land.river.near(rows[:, 0], rows[:, 1])[0])
    for kind, name, make, count in ((HEDGE, 'Dead hedge', dead_hedge, 4), (PALE, 'Park pale', pale, 4)):
        on = (rows[:, 4] == kind) & (river > 18.)
        x, y, dx, dy, _ = rows[on].T
        long = np.hypot(dx, dy)
        fall = land.slope(x, y, .8)
        # pieces go up and down with the ground along them, not across
        t = np.stack([dx, dy], 1)/long[:, None]
        along = np.clip(fall[0]*t[:, 0]+fall[1]*t[:, 1], -.8, .8)
        z = land.height(x, y)
        turn = np.arctan2(dy, dx)
        which = (np.arange(len(x))*7+(np.arange(len(x))//5)*3) % count
        flip = (which+np.arange(len(x))//4) % 2 if kind == HEDGE else 0*which
        for k in range(count):
            q = which == k
            out[f'{name} {k+1}'] = (lambda rng, make=make: make(rng)), np.stack(
                [x[q], y[q], z[q], turn[q]+np.pi*flip[q], long[q]/1.92, along[q]*t[q, 0], along[q]*t[q, 1]], 1)
    return out
