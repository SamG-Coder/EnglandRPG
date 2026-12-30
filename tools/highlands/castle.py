"""Castle Urquhart about 1369: the curtain round its two courts, the gatehouse,
the walls on the old mound, the tower, the hall over the loch and the chapel.
docs/history/highlands.md says what is known of each of them.

Points and lines are those of strone.py. A wall goes along a line with its
outside on the right hand."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import kit  # noqa: E402
import rubblework as rubble  # noqa: E402
import stone  # noqa: E402
import strone  # noqa: E402
from kit import OAK, UP, unit  # noqa: E402
from stone import Opening  # noqa: E402
from street import IRON  # noqa: E402

# a face before which nobody can stand, and one that is only seen from afar
FAR = {False: {}, True: dict(near=1.3, rims=9.)}
BREAST, MERLON = .95, .80                    # the parapet and what stands on it
WIDE, GAP = 1.45, .80                        # a merlon and the space beside it
SLABS = np.array([[.215, .190, .160], [.180, .164, .146], [.250, .212, .172], [.155, .146, .134], [.232, .186, .150]])


def right(d):
    return np.array([d[1], -d[0]])


def offset(line, by, closed=False, links=(None, None)):
    """The same line so far to its right hand, with its corners where the two
    pieces meet. links are the points before its first and after its last."""
    p = np.asarray(line, float)
    n = len(p)
    d = unit(np.roll(p, -1, 0)-p)
    out = np.empty_like(p)
    for i in range(n):
        a, b = d[i-1], d[i]
        if not closed and i == 0:
            a = b if links[0] is None else unit(p[0]-links[0])
        if not closed and i == n-1:
            b = a if links[1] is None else unit(links[1]-p[-1])
        m = unit(right(a)+right(b))
        out[i] = p[i]+m*by/max(m@right(b), .45)
    return out


class Castle:
    """All its walls in one place. ground gives the height of the earth. It notes
    where it is solid, and which floors lie above the earth."""

    def __init__(self, ground, rng):
        self.ground, self.rng = ground, rng
        self.meshes, self.solid, self.floors, self.rails, self.smokes, self.rooms = {}, [], [], [], [], []

    def own(self, name):
        return self.meshes.setdefault(name, kit.Mesh())

    def dice(self, *words):
        return np.random.default_rng([1369, *(sum(map(ord, str(w))) for w in words)])

    # pieces of wall

    def side(self, mesh, a, b, low, high, rng, holes=(), top=None, near=2.2, batter=0., floor=True, **more):
        """A face from a to b with its outside on the right hand."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        long = np.linalg.norm(b-a)
        if long < .05:
            return
        d = (b-a)/long
        out = right(d)
        if floor is True:
            s = np.linspace(0., long, max(3, int(long/.5)))
            level = self.ground(*(a+s[:, None]*d+.25*out).T)
            low = max(low, float(level.min())-.75)
            floor = lambda q: np.interp(q, s, level)
        elif not callable(floor):
            level = float(floor)
            floor = lambda q: np.full(np.shape(q), level)
        shape = rubble.Flat(np.append(a, 0.), np.append(d, 0.), np.append(out, 0.), batter, low+2.4)
        rubble.face(mesh, shape, long, low, high, rng, holes, top, floor, near, **more)

    def curtain(self, name, outer, thick, walk, fine=False, ends=(False, False), holes={}, batter=.045, close=(False, True),
                links=(None, None), open_=(), beside=()):
        """A free wall with a walk on its head, by the line of its outer face. walk is
        the height of the walk over each piece. ends says which ends stand free, close
        whether somebody can stand before it, outside and inside, links what lies
        before and after it, open_ over which pieces one can walk,
        beside which ones rise next to such a walk."""
        rng, mesh = self.dice('curtain', name), self.own(name)
        outer, closed = np.asarray(outer, float), False
        inner, line = offset(outer, -thick, links=links), outer
        n = len(line)-1
        walk = np.broadcast_to(np.asarray(walk, float), n)
        for i in range(n):
            j = (i+1) % len(line)
            level = float(walk[i])
            a, b, c, e = outer[i], outer[j], inner[j], inner[i]
            self.side(mesh, a, b, -9., level, rng, holes.get(i, ()), batter=batter, **(dict(near=9.5) if i in beside else FAR[not close[0]]))
            self.side(mesh, c, e, -9., level, rng, [turned(o, np.linalg.norm(b-a), a, b, c, e) for o in holes.get(i, ())], **FAR[not close[1]])
            self.solid.append([a, b, c, e])
            if i in open_:
                d = unit(b-a)
                self.floors.append(([a-right(d)*.50, b-right(d)*.50, c+right(unit(e-c))*-.02, e+right(unit(e-c))*-.02], level+.09, level+.09))
            rubble.heads(mesh, .5*(a+e), .5*(b+c), thick-.02, level-.02, rng)
            self.parapet(mesh, a, b, level+.02, rng, fine and i in open_)
            # Where the walk steps from one height to the next its side shows.
            for k, (p, q) in ((i-1, (e, a)), (i+1, (b, c))):
                if not closed and not 0 <= k < n:
                    continue
                other = float(walk[k % n])
                if other < level-.05:
                    self.side(mesh, p, q, other-.1, level, rng, floor=other)
            for on, (p, q) in zip((ends[0] and i == 0, ends[1] and i == n-1), ((e, a), (b, c))):
                if on:
                    self.side(mesh, p, q, -9., level, rng)
        return mesh

    def parapet(self, mesh, a, b, level, rng, fine=True, thick=.46, breast=BREAST, merlon=MERLON):
        """A breastwork along the outer edge from a to b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        long = np.linalg.norm(b-a)
        if long < .6:
            return
        d = (b-a)/long
        out = right(d)
        near, rims = (2.2, 9.) if fine else (-9., 9.)
        self.side(mesh, a, b, level, level+breast, rng, near=-9., rims=9., floor=level)
        self.side(mesh, b-out*thick, a-out*thick, level, level+breast, rng, near=near, rims=rims, floor=level)
        count = max(1, int(round((long+GAP)/(WIDE+GAP))))
        pitch = (long+GAP)/count
        for i in range(count):
            p, q = a+d*i*pitch, a+d*(i*pitch+pitch-GAP)
            z = level+breast
            how = dict(near=2.2 if fine else -9., rims=9., floor=z)
            self.side(mesh, p, q, z, z+merlon, rng, near=-9., rims=9., floor=z)
            self.side(mesh, q-out*thick, p-out*thick, z, z+merlon, rng, **how)
            self.side(mesh, p-out*thick, p, z, z+merlon, rng, **how)
            self.side(mesh, q, q-out*thick, z, z+merlon, rng, **how)
            rubble.heads(mesh, p-out*.5*thick-d*.03, q-out*.5*thick+d*.03, thick+.10, z+merlon-.01, rng, size=(.4, .8), thick=(.06, .10))
            if i+1 < count:
                rubble.heads(mesh, q-out*.5*thick, q+d*GAP-out*.5*thick, thick+.05, z-.02, rng, size=(.3, .5), thick=(.05, .08))

    def drum(self, mesh, centre, radius, sweep, low, high, rng, fine=2.4, batter=.05, **more):
        """A round face from one angle to another, against the sun."""
        a, b = sweep
        shape = rubble.Round(np.append(centre, 0.), radius, a, batter, low+2.6)
        at = lambda s: np.stack([np.cos(a+s/radius), np.sin(a+s/radius)], -1)*(radius+.3)+centre
        s = np.linspace(0., (b-a)*radius, 24)
        level = self.ground(*at(s).T)
        rubble.face(mesh, shape, (b-a)*radius, max(low, float(level.min())-.75), high, rng, (), None, lambda q: np.interp(q, s, level), fine, **more)

    def slabs(self, mesh, corners, rng, size=(.34, .52), show=.27, tones=SLABS):
        """The side of a roof under split stones: corners are the eaves from left to
        right as one stands before them, and the ridge from right to left."""
        a, b, c, e = (np.asarray(q, float) for q in corners)
        up, along = .5*(e+c)-.5*(a+b), unit(b-a)
        rise = np.linalg.norm(up)
        n = unit(np.cross(along, up))
        rows = max(1, int(np.ceil(rise/show)))
        at, half, axes = [], [], []
        for i in range(rows):
            t = i/rows
            p, q = a+(e-a)*t, b+(c-b)*t
            long = np.linalg.norm(q-p)
            s = -rng.uniform(0., size[0])
            big = 1.25-.45*t                      # the largest lie at the eaves
            while s < long:
                w = rng.uniform(*size)*big
                lo, hi = max(s, 0.), min(s+w, long)
                if hi-lo > .06:
                    deep = .5*(show*1.9+rng.uniform(-.02, .03))
                    tilt = .055+rng.normal(0., .012)
                    v = unit(unit(up)+n*tilt*-1.)
                    x = unit(unit(q-p)+n*rng.normal(0., .02))
                    at.append(p+unit(q-p)*.5*(lo+hi)+unit(up)*(deep-.05+rng.uniform(-.018, .018))+n*(.030+.012*(i % 2)))
                    half.append((.5*(hi-lo)-.003, deep, rng.uniform(.010, .019)))
                    axes.append(np.stack([x, v, np.cross(x, v)], 1))
                s += w
        k = len(at)
        plates(mesh, np.array(at), np.array(half), np.array(axes), tones[rng.integers(len(tones), size=k)]*np.exp(rng.normal(0., .16, (k, 1))), rng)
        # What lies under them, so that no light comes through. The four corners
        # are not always in one plane.
        u, w = (q.ravel() for q in np.meshgrid(np.linspace(0., 1., 13), np.linspace(0., 1., 9), indexing='ij'))
        at = lambda u, w: (a+(b-a)*u[:, None])*(1.-w[:, None])+(e+(c-e)*u[:, None])*w[:, None]
        i = np.add.outer(np.arange(12)*9, np.arange(8)).ravel()
        f = np.concatenate([np.stack([i, i+9, i+10], 1), np.stack([i, i+10, i+1], 1)])
        mesh.add(at(u, w)-n*.075, np.broadcast_to(n, (len(u), 3)), np.stack([u, w], 1), np.tile(SLABS[3]*.4, (len(u), 1)), 'plain', f, .95)

    # the parts of the castle

    def build(self):
        self.walls()
        self.gatehouse()
        self.approach()
        self.tower()
        self.hall()
        self.chapel()
        self.lodging()

    def walls(self):
        s = strone
        into = lambda a, b, by: np.asarray(a, float)+unit(np.asarray(a, float)-np.asarray(b, float))*by
        # The west wall runs a little into the tower of the gate, the north one ends at the block beside it.
        self.curtain('West curtain', [into(s.WEST[0], s.WEST[1], 1.1), *s.WEST[1:]], 1.9, [19.6, 23.2], True, close=(True, True), links=(None, s.MOTTE[4]), open_=(1, ))
        # The old wall of the mound is the thickest, and open towards the court.
        self.curtain('Motte east', s.MOTTE[:4], 1.9, [29.6, 30.4, 30.4], ends=(True, False), close=(True, True), links=(None, s.MOTTE[4]), beside=(1, 2))
        self.curtain('Motte west', s.MOTTE[3:9], 2.4, [30.4, 30.4, 32.2, 32.6, 32.8], batter=.03, links=(s.MOTTE[2], s.MOTTE[9]), beside=(0, 1))
        self.curtain('Motte south', s.MOTTE[8:], 1.9, [32.2, 31.8, 31.8, 31., 30.6, 30.2, 29.8, 29.6], ends=(False, True), links=(s.MOTTE[7], None))
        self.curtain('South curtain', [into(s.SOUTH[0], s.SOUTH[1], .9), *s.SOUTH[1:]], 1.9, [24.6, 22.4, 21.8, 21.4, 20.8, 20.4], links=(None, s.LODGING[1]))
        self.curtain('Lodging curtain', s.LODGING, 2.0, [19.8, 19.8, 19.8, 19.4, 19.4], links=(s.SOUTH[-2], s.WATER[1]))
        self.curtain('Water wall', s.WATER, 1.8, [18.4, 17.8], close=(True, True), holes={1: [Opening(2.9, 10.2, 1.0, 11.9, 1., .34, .92)]}, links=(s.LODGING[-2], s.KITCHEN[1]))
        self.curtain('Kitchen curtain', [s.KITCHEN[0], into(s.KITCHEN[1], s.KITCHEN[0], .8)], 1.8, [17.8], close=(True, True), links=(s.WATER[1], None))
        self.curtain('North curtain', s.NORTH, 1.9, [20.8, 20.8, 20.6, 20.2], True, close=(True, True), links=(s.TOWER[4], None), open_=(0, 1, 2, 3),
                     holes={1: [self.loop(3.4)], 2: [self.loop(3.2), self.loop(10.2)], 3: [self.loop(1.6)]})
        self.gap()
        self.stairs()
        self.road()
        self.narrow()
        # On the ends of the walk nobody goes on.
        self.rails += [[(38.8, 39.5), (38.4, 36.6), (39.2, 36.6), (39.6, 39.7)]]

    def road(self):
        """The causeway and its bridge as one walks on them."""
        line = strone.CAUSEWAY
        s = np.unique(np.concatenate([line.metres, strone.BRIDGE, np.linspace(0., line.metres[-1], 9)]))
        at = np.array([[np.interp(v, line.metres, line.points[:, k]) for k in range(3)] for v in s])
        d = unit(np.gradient(at[:, :2], axis=0))
        side = np.stack([d[:, 1], -d[:, 0]], 1)*(strone.ROAD_HALF-.10)
        for k in range(len(s)-1):
            a, b = at[k], at[k+1]
            self.floors.append(([a[:2]-side[k], a[:2]+side[k], b[:2]+side[k+1], b[:2]-side[k+1]], a[2], b[2]))

    def narrow(self):
        """The way from the water gate up into the court: a stair between two walls, as
        wide as one man."""
        rng, mesh = self.dice('narrow'), self.own('Stair water')
        # from the inner end of the passage up to the slope of the court
        d = unit(np.array([-.935, .355]))
        foot = np.array([3.0, -28.35])+d*.15
        head = foot+d*5.9
        side = right(d)
        low, high = (float(self.ground(*q)) for q in (foot-d*.3, head+d*.4))
        self.flight('Stair water', foot, head, 1.10, low, high, rng)
        for k in (-1., 1.):
            a, b = foot+side*k*.56-d*.2, head+side*k*.56+d*.1
            c, e = b+side*k*.50, a+side*k*.50
            corners = [a, b, c, e] if k > 0. else [b, a, e, c]
            # its head goes up with the steps
            long = np.linalg.norm(b-a)
            up = lambda s: low+1.05+(high-low)*np.clip(np.asarray(s)/long, 0., 1.)
            down = lambda s: up(long-np.asarray(s))
            p, q, r, t = (np.asarray(v) for v in corners)
            self.side(mesh, q, p, low-1.2, high+1.05, rng, top=down if k > 0. else up)
            self.side(mesh, t, r, low-1.2, high+1.05, rng, top=up if k > 0. else down)
            for g, h, z in ((a, e, low), (c, b, high)):
                g, h = (g, h) if k > 0. else (h, g)
                self.side(mesh, h, g, z-1.2, z+1.05, rng)
            n = 14
            at = np.array([np.append((a+e)/2.+(b-a)*(i+.5)/n, float(up((i+.5)*long/n))+.035) for i in range(n)])
            slope = np.append(d, (high-low)/long)
            x = unit(slope)
            axes = np.tile(np.stack([x, np.append(-side, 0.), np.cross(x, np.append(-side, 0.))], 1), (n, 1, 1))
            rubble.rough_slabs(mesh, at, np.column_stack([np.full(n, .5*long/n-.004), np.full(n, .27), rng.uniform(.045, .065, n)]), axes, rubble.TONES[rng.integers(len(rubble.TONES), size=n)]*np.exp(rng.normal(0., .12, (n, 1))), rng)
            self.solid.append([a, b, c, e])

    def gap(self):
        """The narrow block between the gatehouse and the north curtain, where a
        shaft goes down from the walk."""
        rng, mesh = self.dice('gap'), self.own('North curtain')
        q = np.array([(5.2, 4.9), (8.3, 10.9), (6.6, 11.9), (5.0, 12.6), (1.7, 7.9)])
        low = float(self.ground(*q.mean(0)))
        top = 20.2
        self.side(mesh, q[0], q[1], -9., top, rng, [Opening(3.4, low+.1, .42, low+1.62, 1., .20, .5, 'shut')])
        self.side(mesh, q[2], q[3], -9., top, rng)
        self.side(mesh, q[3], q[4], -9., top, rng, [Opening(2.4, 15.4, .06, 16.4, None, .16, .5, 'dark')], batter=.045)
        self.parapet(mesh, q[3], q[4], top+.02, rng, True)
        for t in (.12, .5, .88):
            rubble.heads(mesh, q[4]+(q[0]-q[4])*t, q[3]+(q[1]-q[3])*t, 1.62, top-.02, rng)
        self.solid.append([*q])
        # the small door from the walk into the tower of the gate
        door = Opening(1.75, top+.08, .40, top+1.62, 1., .18, .4, 'shut')
        a, b = self.there(self.TWO+self.HALF+.02, self.FRONT-.4), self.there(self.TWO+self.HALF+.02, self.BACK)
        self.floors.append(([q[3]+unit(q[0]-q[3])*.5, q[1], q[0], q[4]+unit(q[0]-q[4])*.9], top+.09, top+.09))
        self.leaf(mesh, np.append(a, 0.), np.append(unit(b-a), 0.), np.append(right(unit(b-a)), 0.), door, rng)

    def flight(self, name, foot, head, wide, low, high, rng, rail=None):
        """Steps of rough slabs from a point on the ground to one on a wall, on a
        solid ramp of masonry. foot and head are the middles of its two ends."""
        mesh = self.own(name)
        foot, head = np.asarray(foot, float), np.asarray(head, float)
        run = np.linalg.norm(head-foot)
        d = (head-foot)/run
        side = right(d)
        n = max(2, int(round((high-low)/.205)))
        rise, go = (high-low)/n, run/n
        a, b = foot-side*.5*wide, foot+side*.5*wide
        slope = lambda s: low+(high-low)*np.clip(np.asarray(s)/run, 0., 1.)-.06
        self.side(mesh, b, b+d*run, low-1.6, high, rng, top=lambda s: slope(s), near=3.4)
        self.side(mesh, a+d*run, a, low-1.6, high, rng, top=lambda s: slope(run-np.asarray(s)), near=3.4)
        at, half = [], []
        for i in range(n):
            cut = np.array([0., rng.uniform(.38, .62), 1.])
            for p, q in zip(cut[:-1], cut[1:]):
                at.append(np.append(foot+d*((i+.5)*go+.02)+side*wide*(.5*(p+q)-.5), low+(i+1)*rise-.5*rise-.01+rng.uniform(-.006, .006)))
                half.append((.5*go+.045, .5*wide*(q-p)-.003, .5*rise+.012))
        k = len(at)
        axes = np.tile(np.stack([np.append(d, 0.), np.append(-side, 0.), UP], 1), (k, 1, 1))
        rubble.rough_slabs(mesh, np.array(at), np.array(half), axes, rubble.TONES[rng.integers(len(rubble.TONES), size=k)]*np.exp(rng.normal(0., .12, (k, 1))), rng)
        self.floors.append(([a, b, b+d*run, a+d*run], low+.5*rise, high))
        self.solid.append([a, b, b+d*run, a+d*run])

    def stairs(self):
        """The ways up to the walks: from the nether court to that of the north
        curtain, and over the slope of the mound to the west one."""
        rng = self.dice('stairs')
        a, b = np.array(strone.NORTH[1]), np.array(strone.NORTH[2])
        d = unit(b-a)
        inside = -right(d)
        at = lambda s: a+d*s+inside*(1.9+.62)
        low = float(self.ground(*at(-1.2)))
        self.flight('Stair north', at(-1.4), at(7.6), 1.16, low, 20.89, rng)
        # the landing from which one steps over to the walk
        p, q = at(7.6), at(9.0)
        mesh = self.own('Stair north')
        s0, s1 = p+inside*.58, q+inside*.58
        self.side(mesh, s1, s0, low-2.5, 20.80, rng, near=3.4)
        self.side(mesh, q-inside*.60, s1, low-2.5, 20.80, rng, near=3.4)
        rubble.heads(mesh, p, q, 1.16, 20.78, rng)
        self.floors.append(([p-inside*.75, s0, s1, q-inside*.75], 20.89, 20.89))
        self.solid.append([p-inside*.58, s0, s1, q-inside*.58])
        # over the slope of the mound: the walk of the west curtain lies only a man's height over it
        a, b = np.array(strone.WEST[1]), np.array(strone.WEST[2])
        d = unit(b-a)
        inside = -right(d)
        at = lambda s: a+d*s+inside*(1.9+.62)
        s1 = 11.4
        low = float(self.ground(*at(s1)))
        run = max((23.29-low)/.205*.27, 1.6)
        self.flight('Stair west', at(s1), at(s1-run), 1.16, low, 23.29, rng)
        p, q = at(s1-run), at(s1-run-1.3)
        mesh = self.own('Stair west')
        s0, s2 = p+inside*.58, q+inside*.58
        deep = float(self.ground(*q))-1.5
        self.side(mesh, s0, s2, deep, 23.2, rng, near=3.4)
        self.side(mesh, s2, q-inside*.6, deep, 23.2, rng, near=3.4)
        rubble.heads(mesh, p, q, 1.16, 23.18, rng)
        self.floors.append(([p-inside*.75, s0, s2, q-inside*.75], 23.29, 23.29))
        self.solid.append([p-inside*.58, s0, s2, q-inside*.58])

    def leaf(self, mesh, origin, along, out, o, rng, open_=None):
        """A door of oak boards with iron straps in an opening of a wall. open_ says
        by how much it stands open, inwards, in radians."""
        wide, high = 2.*o.half-.03, o.top-o.sill-.03
        hinge = origin+along*(o.at-o.half+.015)-out*(.16 if open_ is None else o.reveal*2.)+UP*o.sill
        turn = 0. if open_ is None else open_
        d = along*np.cos(turn)-out*np.sin(turn)
        n = np.cross(d, UP)
        n = n if n@out > 0. else -n
        k = max(3, int(round(wide/.19)))
        w = wide/k
        x = (np.arange(k)+.5)*w
        # Its top is square and goes behind the stones of an arch.
        tall = high+rng.normal(0., .004, k)
        a = hinge+x[:, None]*d
        kit.beams(mesh, a, a+tall[:, None]*UP, w-.006, .035, kit.paint(OAK*.62, rng, k, .16, .02), rng, up=n, cuts=6, hewn=.003, checks=1.5)
        for z in (.18*high, .72*high):
            kit.boxes(mesh, [hinge+d*(.46*wide)+n*.024+UP*z], [.44*wide, .006, .026], IRON, rng, np.stack([d, n, UP], 1), .003, 'iron', .6)
            for v in np.linspace(.10, .84, 4)*wide:
                kit.turned(mesh, hinge+d*v+n*.026+UP*z, [(.012, 0.), (.010, .006), (0., .009)], IRON, 'iron', 7, .55)
            kit.beams(mesh, [hinge+d*.03-n*.035+UP*z], [hinge+d*(wide-.03)-n*.035+UP*z], .11, .035, OAK*.6, rng, up=n, cuts=3, hewn=.003)
        ring = np.linspace(0., 2.*np.pi, 13)
        c = hinge+d*(.86*wide)+n*.035+UP*(.46*high)
        r = c+d*np.sin(ring)[:, None]*.05-UP*(np.cos(ring)[:, None]*.05+.05)
        kit.rods(mesh, r[:-1], r[1:], .006, IRON, 'iron', 6, .55)

    def shutters(self, mesh, origin, along, out, o, rng):
        """Boards inside a window that nobody opens."""
        self.leaf(mesh, origin, along, out, Opening(o.at, o.sill, o.half, o.spring, o.rise, o.ring, .5*o.reveal, o.kind), rng)

    def closed(self, mesh, a, b, holes, rng):
        """What fills the openings of a wall behind which there is no room."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = unit(b-a)
        o3, d3, out = np.append(a, 0.), np.append(d, 0.), np.append(right(d), 0.)
        for o in holes:
            if o.kind in ('door', 'shut'):
                self.leaf(mesh, o3, d3, out, o, rng)
            elif o.kind == 'glass':
                self.shutters(mesh, o3, d3, out, o, rng)
            elif o.kind == 'dark':
                w, z0, z1 = o.half+.12, o.sill-.12, o.top+.12
                p = o3+d3*o.at-out*(o.reveal-.02)
                kit.flat(mesh, [p-d3*w+UP*z0, p+d3*w+UP*z0, p+d3*w+UP*z1, p-d3*w+UP*z1], [.014, .012, .011], 'plain', 1.)

    @staticmethod
    def loop(at, sill=15.2):
        return Opening(at, sill, .055, sill+1.1, None, .16, .5, 'dark')

    # the gatehouse, in its own axes: u along the front to the north, v out of the castle
    MID, U = np.zeros(2), unit(np.array([9.3, 13.0]))
    TWO, HALF, BACK, FRONT, WAY = 4.60, 3.20, -4.46, 3.35, 1.45

    def there(self, u, v):
        return self.MID+u*self.U-v*right(self.U)

    def gatehouse(self):
        rng, mesh = self.dice('gatehouse'), self.own('Gatehouse')
        low, floor, walk = -9., strone.GATE, strone.GATE+8.5
        t, r = self.TWO, self.HALF
        turn = float(np.arctan2(self.U[1], self.U[0]))
        for k in (-1., 1.):
            # the round front of each tower, and its straight flanks
            self.drum(mesh, self.there(k*t, self.FRONT), r, (turn, turn+np.pi), low, walk, rng)
            flank = [self.there(t*k+r, self.BACK), self.there(t*k+r, self.FRONT)], [self.there(t*k-r, self.FRONT), self.there(t*k-r, self.BACK)]
            outer, inner = flank if k > 0. else flank[::-1]
            self.side(mesh, *outer, low, walk, rng)
            # The side to the passage has a door into the guard room.
            door = Opening(np.linalg.norm(inner[1]-inner[0])-3.4 if k > 0. else 3.4, floor, .46, floor+1.55, 1., .22, .60, 'door')
            self.side(mesh, *inner, floor-.3, floor+3.6, rng, [door], floor=floor)
            if k < 0.:
                self.closed(mesh, *inner, [door], rng)
        # the back to the court, with the arch of the passage and the windows of the constable
        a, b = self.there(-t-r, self.BACK), self.there(t+r, self.BACK)
        long = np.linalg.norm(b-a)
        m = .5*long
        light = lambda at, z, w=.30: Opening(at, z, w, z+.95, 1.6, .20, .4, 'glass')
        holes = [Opening(m, floor-.3, self.WAY, floor+2.15, 1., .42, 1.2, foot=False), light(m-4.4, floor+5.0), light(m-1.2, floor+5.0), light(m+1.9, floor+5.0),
                 light(m+5.2, floor+5.0), Opening(m-5.6, floor, .45, floor+1.6, 1., .22, .5, 'door')]
        self.side(mesh, a, b, floor-1.2, walk, rng, holes)
        self.closed(mesh, a, b, holes, rng)
        # between the towers, over the arch
        c, d = self.there(t-r, self.FRONT+.43), self.there(-t+r, self.FRONT+.43)
        w = .5*np.linalg.norm(d-c)
        front = [Opening(w, floor-.3, min(self.WAY, w-.05), floor+2.15, 1., .001, .9), light(w, floor+5.3, .26)]
        self.side(mesh, c, d, floor+1., walk, rng, front, floor=floor)
        self.closed(mesh, c, d, front, rng)
        self.vault(mesh, rng, floor)
        self.lid(mesh, rng, walk)
        for k in (-1., 1.):
            box = [self.there(k*t-r, self.BACK), self.there(k*t+r, self.BACK), self.there(k*t+r, self.FRONT), self.there(k*t-r, self.FRONT)]
            if k < 0.:
                self.solid.append(box)
            else:
                # the room of the guard, with its door to the passage
                door = Opening(4.41, floor, .46, floor+1.55, 1., .22, .60, 'door')
                self.rooms.append(Room(self, 'Guard', np.array(box), 1.15, [[], [], [], [door]], floor, floor+2.75, floor+2.75, floor+2.75))
            q = np.linspace(0., np.pi, 13)
            self.solid.append([self.there(k*t+r*np.cos(v), self.FRONT+r*np.sin(v)) for v in q])
        self.portcullis(mesh, rng, floor)

    def lid(self, mesh, rng, walk):
        """The head of the gatehouse: paving, a breastwork, and a roof of stone
        slabs within it."""
        t, r = self.TWO, self.HALF
        ring = [(-t-r, self.BACK), (t+r, self.BACK), (t+r, self.FRONT)]
        q = np.linspace(0., np.pi, 17)
        ring += [(t+r*np.cos(v), self.FRONT+r*np.sin(v)) for v in q[1:]]
        ring += [(-t+r*np.cos(v), self.FRONT+r*np.sin(v)) for v in q]
        # over the arch the head goes on to the wall between the towers
        m = len(q)
        ring[-m:-m] = [(t-r, self.FRONT+.43), (-t+r, self.FRONT+.43)]
        p = np.array([self.there(*v) for v in ring])
        for row in ([(-t-r, self.BACK), (t+r, self.BACK), (t+r, self.FRONT), (-t-r, self.FRONT)], [(-t+r, self.FRONT), (t-r, self.FRONT), (t-r, self.FRONT+.43), (-t+r, self.FRONT+.43)],
                    *([(k*t+r*np.cos(v), self.FRONT+r*np.sin(v)) for v in np.linspace(0., np.pi, 13)] for k in (-1., 1.))):
            flagged(mesh, np.array([self.there(*v) for v in row]), walk, rng)
        for a, b in zip(p, np.roll(p, -1, 0)):
            if np.linalg.norm(b-a) > .3:
                self.parapet(mesh, a, b, walk, rng, False)
        # the roof over the constable's rooms
        w, u0, u1 = 2.35, -t-r+1.1, t+r-1.1
        v = .5*(self.BACK+self.FRONT)
        ridge, eaves = walk+2.6, walk+.30
        at = lambda u, y, z: np.append(self.there(u, v+y), z)
        self.slabs(mesh, [at(u0, -w, eaves), at(u1, -w, eaves), at(u1, 0., ridge), at(u0, 0., ridge)], rng)
        self.slabs(mesh, [at(u1, w, eaves), at(u0, w, eaves), at(u0, 0., ridge), at(u1, 0., ridge)], rng)
        for u, k in ((u0+.08, -1.), (u1-.08, 1.)):
            a, b = self.there(u, v-w+.1), self.there(u, v+w-.1)
            a, b = (a, b) if k > 0. else (b, a)
            long = np.linalg.norm(b-a)
            self.side(mesh, a, b, walk, ridge-.1, rng, top=lambda s: eaves-.12+(ridge-eaves)*(1.-abs(s-.5*long)/(.5*long)), near=-9., rims=0., floor=walk)

    def vault(self, mesh, rng, floor):
        """The barrel of the passage, of rough stones on edge."""
        n, spring = 13, floor+2.15
        long = self.FRONT+.5-self.BACK
        m = int(long/.42)
        at, half, axes = [], [], []
        d, out = np.append(self.U, 0.), np.append(-right(self.U), 0.)
        for i in range(n):
            q = np.pi*(i+.5)/n
            radial = d*np.cos(q)+UP*np.sin(q)
            for j in range(m):
                v = self.BACK+long*(j+.5+.3*(i % 2))/m
                at.append(np.append(self.there(0., v), spring)+radial*(self.WAY+.14+rng.uniform(-.015, .02)))
                half.append((self.WAY*np.pi/n*.54, .5*long/m-.006, .15))
                axes.append(np.stack([np.cross(out, radial), out, radial], 1))
        k = len(at)
        rgb = rubble.TONES[rng.integers(len(rubble.TONES), size=k)]*np.exp(rng.normal(0., .13, (k, 1)))
        rubble.rough_slabs(mesh, np.array(at), np.array(half), np.array(axes), rgb, rng)

    def portcullis(self, mesh, rng, floor):
        """The grate, drawn up into its slot, and the two leaves of the door."""
        d, out = np.append(self.U, 0.), np.append(-right(self.U), 0.)
        o = np.append(self.there(0., self.FRONT-.7), 0.)
        low = floor+2.9
        for x in np.linspace(-1.35, 1.35, 9):
            kit.beams(mesh, [o+d*x+UP*low], [o+d*x+UP*(low+1.2)], .085, .075, OAK*.8, rng, cuts=2, hewn=.003)
            kit.turned(mesh, o+d*x+UP*(low-.22), [(0., 0.), (.042, .2), (.047, .25), (.045, .3)], IRON, 'iron', 8, .55)
        for z in (low+.12, low+.42, low+.72):
            kit.beams(mesh, [o-d*1.42+out*.06+UP*z], [o+d*1.42+out*.06+UP*z], .08, .06, OAK*.8, rng, cuts=3, hewn=.003)
        for k in (-1., 1.):
            n = 6
            y = np.linspace(-.35, -1.75, n+1)
            c = .5*(y[1:]+y[:-1])
            p = np.array([np.append(self.there(k*(self.WAY-.10), self.FRONT-1.+v), floor+1.12) for v in c])
            kit.boxes(mesh, p, [.035, .5*abs(y[1]-y[0])-.004, 1.08], kit.paint(OAK*.85, rng, n, .12, .012), rng, np.stack([d, out, UP], 1), .006, 'timber', lay=2)
            for z in (.4, 1.15, 1.9):
                kit.boxes(mesh, [np.append(self.there(k*(self.WAY-.155), self.FRONT-2.05), floor+z)], [.022, .68, .035], IRON, rng, np.stack([d, out, UP], 1), .003, 'iron', .6)

    def block(self, name, corners, low, eaves, thick, holes, roof=2.6, over=.25, gables=True, floor=True, close=(True, True, True, True), rng=None, level=None):
        """A house of stone: four corners against the sun, the first side being a
        long one. holes has a list for each side. With a level for its floor it is
        a room that one can enter, and its doors stand open."""
        if level is not None:
            for o in (o for side in holes for o in side):
                o.reveal = .5*thick+.04
        rng, mesh = rng or self.dice('block', name), self.own(name)
        p = np.asarray(corners, float)
        ridge = eaves+roof
        for i in range(4):
            a, b = p[i], p[(i+1) % 4]
            long = np.linalg.norm(b-a)
            top = None
            if i % 2 and gables:
                top = lambda s, long=long: eaves+(ridge-eaves)*(1.-abs(s-.5*long)/(.5*long))-.03
            self.side(mesh, a, b, low, (ridge if i % 2 and gables else eaves), rng, holes[i], top=top, floor=floor, **FAR[not close[i]])
            if level is None:
                self.closed(mesh, a, b, holes[i], rng)
        mid01, mid23 = .5*(p[1]+p[2]), .5*(p[3]+p[0])
        u, w = unit(p[1]-p[0]), unit(p[0]-p[3])
        sink = over*roof/(.5*np.linalg.norm(p[0]-p[3]))
        for a, b, c, e, k in ((p[0], p[1], mid01, mid23, 1.), (p[2], p[3], mid23, mid01, -1.)):
            a, b = a+w*k*over-u*k*.12, b+w*k*over+u*k*.12
            c, e = c+u*k*.12, e-u*k*.12
            self.slabs(mesh, [np.append(a, eaves-sink), np.append(b, eaves-sink), np.append(c, ridge), np.append(e, ridge)], rng)
        # stones along the ridge
        rubble.heads(mesh, mid23, mid01, .42, ridge-.01, rng, SLABS, (.04, .07), (.4, .7), kind='slate')
        if level is None:
            self.solid.append([*p])
        else:
            self.rooms.append(Room(self, name, p, thick, holes, level, eaves, ridge))
        return mesh

    def approach(self):
        """The causeway over the ditch, its bridge, and the two walls before the gate."""
        rng, mesh = self.dice('approach'), self.own('Causeway')
        line = strone.CAUSEWAY
        p, m = line.points, line.metres
        half, thick = strone.ROAD_HALF, .95
        flat = p[:, :2]
        out, inn = offset(flat, half), offset(flat, -half)
        at = lambda s: np.array([np.interp(s, m, p[:, k]) for k in range(3)])
        d = unit(flat[1]-flat[0])
        a, b = at(0.)[:2], at(strone.BRIDGE[0])[:2]
        level = lambda s: np.interp(s, m, p[:, 2])
        for k, (u, v) in ((1., (a, b)), (-1., (b, a))):
            # the outer part stands in the ditch and has a wall on both sides
            side = right(d)*k
            u, v = u+side*(half+thick*.8), v+side*(half+thick*.8)
            self.side(mesh, u, v, -9., strone.DECK+1.05, rng, near=.9)
            self.side(mesh, v-side*thick*.8, u-side*thick*.8, strone.DECK-.9, strone.DECK+1.05, rng, floor=strone.DECK-.4)
            # both of its ends
            for p0, p1 in ((v, v-side*thick*.8), (u-side*thick*.8, u)):
                self.side(mesh, p0, p1, -9., strone.DECK+1.05, rng)
            rubble.heads(mesh, u-side*.4*thick, v-side*.4*thick, thick*.8+.06, strone.DECK+1.03, rng)
            self.solid.append([u, v, v-side*thick*.8, u-side*thick*.8])
        e = right(d)*(half+thick*.8)
        self.side(mesh, b+e, b-e, -9., strone.DECK-.12, rng)
        # beyond the bridge the way goes up between two walls that a man cannot look over
        c = at(strone.BRIDGE[1])[:2]
        near = [(c, p[3, :2]), (p[3, :2], self.there(0., self.FRONT+self.HALF-.2))]
        for k in (1., -1.):
            face = offset(np.array([near[0][0], near[0][1], near[1][1]]), k*half)
            back = offset(np.array([near[0][0], near[0][1], near[1][1]]), k*(half+1.2))
            for i in range(2):
                q0, q1, r0, r1 = face[i], face[i+1], back[i], back[i+1]
                top = max(strone.DECK, float(self.ground(*(.5*(q0+q1)))))+3.3
                if k > 0.:
                    self.side(mesh, r0, r1, -9., top, rng, near=.9)
                    self.side(mesh, q1, q0, -9., top, rng)
                else:
                    self.side(mesh, r1, r0, -9., top, rng, near=.9)
                    self.side(mesh, q0, q1, -9., top, rng)
                rubble.heads(mesh, .5*(q0+r0), .5*(q1+r1), 1.24, top-.02, rng)
                self.solid.append([q0, q1, r1, r0])
                for g, h in (((r1, q1), (q0, r0)) if k > 0. else ((q1, r1), (r0, q0))):
                    self.side(mesh, g, h, top-1.6, top, rng, near=-9., rims=0., floor=top-1.5)
                if i == 0:
                    self.side(mesh, *((q0, r0) if k > 0. else (r0, q0)), -9., top, rng)
        e = right(unit(flat[2]-flat[1]))*(half+1.2)
        self.side(mesh, c-e, c+e, -9., strone.DECK-.12, rng)
        self.bridge(b, c)

    def bridge(self, a, b):
        """The drawbridge, down, and the frame of timber that lifts it."""
        rng, mesh = self.dice('bridge'), self.own('Drawbridge')
        d = unit(b-a)
        side, long, deck = right(d), np.linalg.norm(b-a), strone.DECK
        d3, s3 = np.append(d, 0.), np.append(side, 0.)
        o = np.append(a, 0.)
        n = int(long/.24)
        x = (np.arange(n)+.5)*long/n
        kit.beams(mesh, o+x[:, None]*d3-s3*1.38+UP*(deck-.035), o+x[:, None]*d3+s3*1.38+UP*(deck-.035), long/n-.012, .06, kit.paint(OAK*.95, rng, n, .14, .02), rng,
                  hewn=.004, checks=1.4)
        for y in (-1.15, 0., 1.15):
            kit.beams(mesh, [o-d3*.35+s3*y+UP*(deck-.17)], [o+d3*(long+.5)+s3*y+UP*(deck-.17)], .17, .20, OAK*.8, rng, cuts=6, hewn=.006, checks=2.)
        q = b+d*.62
        foot, top = deck-.3, deck+5.4
        posts = [np.append(q+d*u+side*v, 0.) for u in (0., 2.6) for v in (-1.52, 1.52)]
        for c in posts:
            kit.beams(mesh, [c+UP*foot], [c+UP*top], .30, .30, kit.paint(OAK*.8, rng, 1, .1, .01), rng, up=d3, cuts=9, hewn=.009, checks=3., edge=.018)
        for u in (0., 2.6):
            for z in (top-.18, deck+3.0):
                kit.beams(mesh, [np.append(q+d*u-side*1.9, z)], [np.append(q+d*u+side*1.9, z)], .24, .26, OAK*.8, rng, cuts=6, hewn=.007, checks=2.)
        for v in (-1.52, 1.52):
            for z in (top+.06, deck+3.24):
                kit.beams(mesh, [np.append(q-d*.4+side*v, z)], [np.append(q+d*3.0+side*v, z)], .22, .24, OAK*.8, rng, cuts=6, hewn=.007, checks=2.)
            for u, w in ((0., 1.), (2.6, -1.)):
                kit.beams(mesh, [np.append(q+d*u+side*v, deck+3.9)], [np.append(q+d*(u+w*.95)+side*v, top-.05)], .15, .16, OAK*.75, rng, cuts=3, hewn=.006)
        n = 13
        x = np.linspace(-.3, 2.9, n)
        kit.beams(mesh, np.column_stack([q+x[:, None]*d-side*1.75, np.full(n, deck+3.40)]), np.column_stack([q+x[:, None]*d+side*1.75, np.full(n, deck+3.40)]), .235, .05,
                  kit.paint(OAK*.9, rng, n, .14, .02), rng, hewn=.004, checks=1.)
        # the two arms that reach out over the deck, and their chains
        for v in (-1.2, 1.2):
            u, w = np.append(q-d*(long+.35)+side*v, top+.10), np.append(q+d*3.4+side*v, top+.42)
            kit.beams(mesh, [u], [w], .20, .24, OAK*.8, rng, cuts=9, hewn=.007, checks=2.)
            low = np.append(a+d*.25+side*v, deck+.02)
            links(mesh, u+d3*.12-UP*.1, low, rng)

    def tower(self):
        """The strong house of the Comyns at the north end, cut off from the court by a
        narrow ditch. It has a cellar, three storeys over it and a plain head."""
        rng, mesh = self.dice('tower'), self.own('Tower')
        p = np.array(strone.TOWER)
        walk = strone.FLOOR+13.4
        slit = lambda at, z, w=.09, h=.9: Opening(at, z, w, z+h, None, .16, .4, 'dark')
        light = lambda at, z, w=.30: Opening(at, z, w, z+1.0, 1.7, .22, .45, 'glass')
        for i in range(len(p)):
            a, b = p[i], p[(i+1) % len(p)]
            long = np.linalg.norm(b-a)
            holes = [slit(.5*long, 15.4)]
            if long > 7.:
                holes += [light(.30*long, 19.0), light(.68*long, 19.0), light(.5*long, 23.4, .26)]
            elif long > 5.:
                holes += [light(.5*long, 19.2), light(.5*long, 23.4, .26)]
            if i == 5:
                holes = [Opening(.55*long, strone.FLOOR+.25, .5, strone.FLOOR+1.85, 1., .26, .6, 'door'), light(.5*long, 19.2), light(.5*long, 23.4, .24)]
            self.side(mesh, a, b, -9., walk, rng, holes, batter=.05, **FAR[i not in (0, 5)])
            self.closed(mesh, a, b, holes, rng)
            self.parapet(mesh, a, b, walk, rng, False)
        mid = p.mean(0)
        flagged(mesh, p, walk, rng)
        # its roof within the breastwork
        u = unit(p[3]-p[4])*4.1
        v = np.array([-u[1], u[0]])/4.1*3.4
        q = [mid-u-v, mid+u-v, mid+u+v, mid-u+v]
        m, n = .5*(q[1]+q[2]), .5*(q[3]+q[0])
        for a, b, c, e in ((q[0], q[1], m, n), (q[2], q[3], n, m)):
            self.slabs(mesh, [np.append(a, walk+.3), np.append(b, walk+.3), np.append(c, walk+3.3), np.append(e, walk+3.3)], rng)
        for a, b in ((q[1], q[2]), (q[3], q[0])):
            long = np.linalg.norm(b-a)
            self.side(mesh, a, b, walk, walk+3.3, rng, top=lambda s, long=long: walk+.25+3.*(1.-abs(s-.5*long)/(.5*long)), near=-9., rims=0., floor=walk)
        self.solid.append([*p])

    def hall(self):
        """The great hall over the loch, the lord's rooms to the north of it, and the
        kitchen with its store to the south."""
        f = strone.FLOOR
        light = lambda at, z, w=.46: Opening(at, z, w, z+1.5, 1.7, .26, .5, 'glass', 2)
        door = lambda at, z, w=.62: Opening(at, z, w, z+1.75, 1., .30, .6, 'door')
        shut = lambda at, z, w=.62: Opening(at, z, w, z+1.75, 1., .30, .6, 'shut')
        dark = lambda at, z, w=.16, h=.5: Opening(at, z, w, z+h, None, .2, .5, 'dark')
        hall = [(41.7, -20.4), (53.3, -4.3), (44.9, 2.6), (32.1, -13.4)]
        self.block('Hall', hall, 3., f+4.6, 1.6,
                   [[light(q, f+1.0) for q in (3.6, 8., 12.4, 16.8)]+[dark(q, 11.2) for q in (2.4, 5.1, 12.6, 17.1)], [dark(5.4, f+6.2)],
                    [light(4.6, f+1.3), light(9.2, f+1.3), door(14.6, f)], [dark(5.2, f+6.4)]], 5.2, close=(False, False, True, False), level=f)
        chamber = [(52.9, .4), (49.2, 25.3), (35.4, 24.9), (38.9, .6)]
        self.block('Chamber', chamber, 3., f+4.2, 1.6,
                   [[light(5.6, f+1.), light(11., f+1.), light(16.6, f+1.), light(22., f+1.2, .34), dark(8., 11.2), dark(14., 11.2)], [light(4.4, f+1.2, .34), dark(9., f+1.4)],
                    [shut(9.6, f), light(4., f+1.3, .34), light(14.8, f+1.3), light(19., f+1.3)], []], 5.0, close=(False, True, True, False))
        # strong buttresses stand before the wall over the loch
        for q in ([(43.4, -21.8), (45.7, -18.6), (43.4, -17.0), (41.1, -20.2)], [(45.7, -14.9), (46.6, -15.5), (47.9, -13.8), (47.0, -13.2)],
                  [(52.6, -5.5), (53.3, -6.0), (55.1, -4.5), (54.7, -2.5), (52.9, -2.4)], [(52.5, .3), (54.3, .5), (53.9, 3.3), (52.2, 3.3)], [(51.6, 7.1), (54.1, 7.6), (53.4, 11.1), (51.2, 10.8)]):
            self.buttress('Hall', q, f+2.6)
        k = strone.KITCHEN
        self.block('Kitchen', [(14.4, -25.4), (30.6, -23.2), (29.0, -11.6), (12.7, -13.8)], 3., f+3.4, 1.5,
                   [[shut(2.9, 12.6, .5), dark(7., f+.5), dark(12.6, f+.5)], [], [dark(3., f+1.), door(7.6, f-.4), dark(12.2, f+1.)], [dark(5.6, f+.6)]], 4.4, level=f-.4, close=(False, False, True, True))
        self.lean('Kitchen', [(30.6, -23.2), k[2], (41.8, -20.2), (29.4, -11.6)], 3., f+2.4, f+5.4)

    def buttress(self, name, corners, top):
        rng, mesh = self.dice('buttress', *np.round(corners[0], 1)), self.own(name)
        q = np.array(corners, float)
        for a, b in zip(q, np.roll(q, -1, 0)):
            self.side(mesh, a, b, -9., top, rng, batter=.03, near=-9., rims=9.)
        kit.flat(mesh, np.column_stack([q, np.full(len(q), top-.02)]), rubble.MORTAR*.8, 'lime_mortar')
        long = np.linalg.norm(q[1]-q[0])
        rubble.heads(mesh, .5*(q[0]+q[1]), .5*(q[2]+q[3]), long+.05, top-.02, rng)

    def lean(self, name, corners, low, eaves, ridge):
        """The narrowing end of the kitchen, under one slope that falls to the loch."""
        rng, mesh = self.dice('lean', name), self.own(name)
        q = np.array(corners, float)
        self.side(mesh, q[0], q[1], low, eaves, rng, near=-9., rims=9.)
        self.side(mesh, q[1], q[2], low, eaves, rng, near=-9., rims=9.)
        long = np.linalg.norm(q[3]-q[2])
        self.side(mesh, q[2], q[3], low, ridge, rng, top=lambda s: eaves+(ridge-eaves)*np.clip(s/long, 0., 1.))
        w = unit(q[0]-q[3])
        z = np.array([eaves-.2, eaves-.1, eaves+.05, ridge])
        r = np.array([q[0]+w*.25, q[1]+w*.25, q[2]+.1*w, q[3]])
        self.slabs(mesh, [np.append(r[0], z[0]), np.append(r[1], z[1]), np.append(r[2], z[2]), np.append(r[3], z[3])], rng)
        self.solid.append([*q])

    def chapel(self):
        lancet = lambda at: Opening(at, 18.4, .15, 19.5, 1.8, .18, .4, 'glass')
        self.block('Chapel', strone.CHAPEL, 14., 20.4, 1.,
                   [[lancet(2.6)], [lancet(3.0), lancet(6.2), lancet(9.2)], [lancet(2.6), lancet(4.4)], [lancet(3.2), lancet(6.4), Opening(9.6, 17.05, .48, 18.7, 1.3, .22, .5, 'door')]], 3.5, level=17.05)

    def lodging(self):
        """The house in the south-east corner, against the curtain."""
        dark = lambda at, z: Opening(at, z, .16, z+.6, None, .2, .4, 'dark')
        door = Opening(9.2, 12.75, .5, 14.45, 1., .24, .5, 'door')
        p = [(1.7, -70.9), (13.7, -57.8), (9.3, -53.4), (-2.6, -67.0)]
        self.block('Lodging', p, 9., 15.8, 1.1, [[], [], [dark(4., 13.9), door, dark(14.4, 13.9)], []], 3.0, level=12.75, close=(False, True, True, True))


# The coat on a wall was drawn on with a board, in strokes three times as large as the grain of its lime.
COAT = .34


def flagged(mesh, ring, level, rng, wide=.56):
    """Rough flags in rows over a polygon, on a bed of clay."""
    ring = np.asarray(ring, float)
    side = np.roll(ring, -1, 0)-ring
    d = unit(side[np.linalg.norm(side, axis=1).argmax()])
    off = np.array([-d[1], d[0]])
    kit.flat(mesh, np.column_stack([ring, np.full(len(ring), level-.045)]), SLABS[0]*.35, 'plain')
    u, v = ring@d, ring@off
    s = np.arange(u.min(), u.max(), .05)
    for w in np.arange(v.min()+.5*wide, v.max(), wide):
        x, y = (s[:, None]*d+w*off).T
        on = np.where(strone.signed(ring, x, y) > -.02)[0]
        if len(on) > 7:
            rubble.heads(mesh, s[on[0]]*d+w*off, s[on[-1]]*d+w*off, wide-.01, level-.075, rng, SLABS, (.06, .085), (.38, .82))


def boarded(mesh, c, rng, tone, wide=.24, gap=.004):
    """Boards side by side over a face of four corners, the first side being the way
    they run. Each is cut from a tree of its own and none is longer than a man."""
    c = np.asarray(c, float)
    long, high = np.linalg.norm(c[1]-c[0]), np.linalg.norm(c[3]-c[0])
    n = max(1, int(round(high/wide)))
    cut = np.concatenate([[0.], (np.arange(1, n)+rng.uniform(-.16, .16, n-1))/n, [1.]])
    at = lambda u, v: (c[0]*(1.-u)+c[1]*u)*(1.-v)+(c[3]*(1.-u)+c[2]*u)*v
    rows, place = [], []
    for v0, v1 in zip(cut[:-1], cut[1:]):
        u = [0.]
        while u[-1] < 1.:
            step = rng.uniform(1.15, 1.70)/long
            u.append(1. if 1.-u[-1]-step < .5/long else u[-1]+step)
        for a, b in zip(u[:-1], u[1:]):
            d, e = .5*gap/long, .5*gap/high
            rows.append([at(a+d, v0+e), at(b-d, v0+e), at(b-d, v1-e), at(a+d, v1-e)])
            q, r = rng.uniform(0., 9., 2)
            # the grain runs up on the map
            place.append([[r, q], [r, q+(b-a)*long], [r+(v1-v0)*high, q+(b-a)*long], [r+(v1-v0)*high, q]])
    kit.flat(mesh, np.array(rows), kit.paint(tone, rng, len(rows), .16, .015), 'timber', .9, uv=np.array(place))


class Room:
    """The inside of a house of stone: its faces, its floor and the timbers of its
    roof. In its own axes x runs along the first side, y to the left, and z starts
    on the floor, as the pieces of furniture want it."""

    PLASTER = 'Hall', 'Chapel'            # whose walls have a coat of lime
    BOARDS = 'Hall',                      # under whose floor there is a cellar

    def __init__(self, castle, name, outer, thick, holes, level, eaves, ridge, flat=None):
        self.castle, self.name, self.level, self.eaves, self.ridge, self.thick = castle, name, level, eaves, ridge, thick
        self.outer, self.inner = outer, offset(np.asarray(outer, float), -thick, closed=True)
        rng, mesh = castle.dice('room', name), castle.own(f'{name} inside')
        self.rng, self.windows, self.doors = rng, [], []
        p, q = self.outer, self.inner
        self.origin = np.append(q[0], level)
        self.along = unit(q[1]-q[0])
        self.wide = float(min(np.linalg.norm(q[1]-q[0]), np.linalg.norm(q[2]-q[3])))
        self.deep = float(min(np.linalg.norm(q[3]-q[0]), np.linalg.norm(q[2]-q[1])))
        high = flat if flat is not None else eaves
        for i in range(4):
            j = (i+1) % 4
            long = np.linalg.norm(q[j]-q[i])
            own = [turned(o, None, p[i], p[j], q[j], q[i]) for o in holes[i]]
            top = None
            if i % 2 and flat is None:
                top = lambda s, long=long: eaves+(ridge-eaves)*(1.-abs(s-.5*long)/(.5*long))-.05
            if name in self.PLASTER:
                self.plaster(mesh, q[j], q[i], level-.10, ridge if top else high, rng, own, top)
            else:
                castle.side(mesh, q[j], q[i], level-.10, ridge if top else high, rng, own, top=top, floor=level, near=2.6)
            self.openings(mesh, i, holes[i], rng)
        (self.boards if name in self.BOARDS else self.ground)(mesh, rng)
        (self.timbers if flat is None else lambda *_: self.ceiling(mesh, rng, flat))(mesh, rng)

    def plaster(self, mesh, a, b, low, high, rng, holes, top):
        """A thin coat of lime over the rubble, that follows its bumps. Hands, backs and
        smoke have made it brown."""
        long = np.linalg.norm(b-a)
        d = unit(b-a)
        shape = rubble.Flat(np.append(a, 0.), np.append(d, 0.), np.append(right(d), 0.))
        nx, nz = int(long/.11)+1, int((high-low)/.11)+1
        s, z = np.meshgrid(np.linspace(0., long, nx), np.linspace(low, high, nz), indexing='ij')
        keep = np.ones((nx-1, nz-1), bool)
        cs, cz = .5*(s[1:, 1:]+s[:-1, 1:]), .5*(z[1:, 1:]+z[1:, :-1])
        for o in holes:
            keep &= ~(abs(cs-o.at) < o.width(cz, .5*o.ring)-.055)
        level = high if top is None else np.minimum(np.asarray(top(s[:, 0])), high)[:, None]
        z = np.minimum(z, level)
        keep &= z[1:, 1:]-z[1:, :-1] > 1e-3
        p = np.column_stack([s.ravel(), z.ravel(), np.full(s.size, float(rng.uniform(0., 40.)))])
        bump = .035*(noise_(p, .42, 661)-.5)+.022*(noise_(p, .19, 662)-.5)+.03*(noise_(p, 1.6, 663)-.5)
        v = shape.at(s, z, (.012+bump).reshape(s.shape))
        normal = unit(np.cross(np.gradient(v, axis=0), np.gradient(v, axis=1)))
        front = np.append(right(d), 0.)
        normal = np.where((normal@front)[..., None] < 0., -normal, normal)
        up = p[:, 1]-self.level
        tone = np.array([.50, .455, .375])*np.exp(.34*(noise_(p, 1.1, 664)-.5)+.22*(noise_(p, .25, 665)-.5))[:, None]
        # smoke above, a dark band where people lean, and patches where the coat has fallen
        tone = tone*(1.-.46*np.clip((up-2.4+1.2*(noise_(p, .9, 666)-.5))/2.8, 0., 1.))[:, None]
        tone = tone*(1.-.22*np.exp(-((up-1.05)/.38)**2)*(.6+.8*noise_(p, .5, 667)))[:, None]
        tone = tone*(1.-.35*np.exp(-np.maximum(up, 0.)/.16))[:, None]
        gone = np.clip((noise_(p, .8, 668)*.6+noise_(p, .22, 669)*.4-.76)/.05, 0., 1.)[:, None]
        tone += (rubble.MORTAR*.95-tone)*(.6*gone)
        i, j = np.where(keep)
        q = i*nz+j
        f = np.concatenate([np.stack([q, q+nz, q+nz+1], 1), np.stack([q, q+nz+1, q+1], 1)])
        if shape.turned:
            f = f[:, ::-1]
        mesh.add(v, normal, np.stack([s, z], -1)*COAT, tone, 'lime_mortar', f, .93)
        for o in holes:
            if o.ring >= .05:
                stone.frame(mesh, shape.origin, shape.along, shape.out, o, rng, rubble.DRESSED, foot=.26)

    def openings(self, mesh, i, holes, rng):
        """The doors that stand open, the light of the windows, and what is solid of
        this wall."""
        p, q, castle = self.outer, self.inner, self.castle
        a, b, c, e = p[i], p[(i+1) % 4], q[(i+1) % 4], q[i]
        d = unit(b-a)
        out, start = right(d), 0.
        long = np.linalg.norm(b-a)
        flat = lambda s, deep: a+d*s-out*deep
        gaps = sorted((o for o in holes if o.kind == 'door'), key=lambda o: o.at)
        for o in [*gaps, None]:
            end = long if o is None else o.at-o.half-.02
            castle.solid.append([flat(start, 0.), flat(end, 0.), flat(end, self.thick) if o else c, flat(start, self.thick) if start else e])
            if o is not None:
                start = o.at+o.half+.02
                castle.leaf(mesh, np.append(a, 0.), np.append(d, 0.), np.append(out, 0.), o, rng, open_=np.radians(104.))
                hinge = flat(o.at-o.half, self.thick)
                self.doors.append((flat(o.at, 0.), flat(o.at, self.thick), o.half))
                castle.floors.append(([flat(o.at-o.half, -.25), flat(o.at+o.half, -.25), flat(o.at+o.half, self.thick+.1), flat(o.at-o.half, self.thick+.1)], self.level, self.level))
                # the leaf takes a strip of the floor
                castle.solid.append([hinge+d*.02, hinge-d*.10, hinge-d*.28-out*1.05*2.*o.half, hinge-d*.12-out*1.05*2.*o.half])
                # two worn slabs for a threshold
                slabs = np.array([np.append(flat(o.at, deep*self.thick), self.level-.066) for deep in (.24, .76)])
                axes = np.stack([np.append(d, 0.), np.append(out, 0.), UP], 1)
                axes = axes if np.linalg.det(axes) > 0. else np.stack([np.append(d, 0.), np.append(-out, 0.), UP], 1)
                rubble.rough_slabs(mesh, slabs, np.tile([o.half+.06, .25*self.thick+.012, .054], (2, 1)), np.tile(axes, (2, 1, 1)), rubble.TONES[[4, 1]]*.7, rng)
        for o in holes:
            if o.kind == 'glass':
                self.folded(mesh, o, flat, d, out, rng)
            if o.kind in ('door', 'glass'):
                self.windows.append([*flat(o.at, 0.), .5*(o.sill+o.top), *(d*(o.half-.02)), .5*(o.top-o.sill)-.03])

    def folded(self, mesh, o, flat, d, out, rng):
        """The shutters of a window without glass, open against the wall: two leaves
        of boards, their battens and the straps that they hang by."""
        high, wide = o.top-o.sill-.06, o.half-.01
        for side in (-1., 1.):
            deep = self.thick+.045
            first = o.at+side*(o.half+.03)
            cut = np.cumsum([0., rng.uniform(.8, 1.2), rng.uniform(.8, 1.2)])
            cut = cut/cut[-1]*wide if wide > .3 else np.array([0., wide])
            for a, b in zip(cut[:-1], cut[1:]):
                p = np.append(flat(first+side*.5*(a+b), deep), 0.)
                kit.beams(mesh, [p+UP*(o.sill+.03+rng.uniform(0., .012))], [p+UP*(o.sill+.03+high)], b-a-.004, .024, kit.paint(OAK*.85, rng, 1, .12, .015), rng, up=np.append(out, 0.), cuts=6, hewn=.002, checks=1., edge=.004)
            for t in (.16, .82):
                p, q = (np.append(flat(first+side*v, deep+.022), o.sill+.03+t*high) for v in (.02, wide-.02))
                kit.beams(mesh, [p], [q], .07, .020, kit.paint(OAK*.75, rng, 1, .1, .01), rng, up=np.append(out, 0.), cuts=4, hewn=.002, edge=.004)
                p, q = (np.append(flat(first+side*v, deep+.034), o.sill+.03+t*high) for v in (-.03, .62*wide))
                kit.beams(mesh, [p], [q], .032, .005, IRON*.6, rng, up=np.append(out, 0.), cuts=3, kind='iron', edge=.002)

    def boards(self, mesh, rng):
        """A floor of oak on beams, that run across: broad boards, worn hollow and grey
        with dirt, no longer than the tree was."""
        q = self.inner
        at = lambda u, v: (q[0]*(1.-u)+q[1]*u)*(1.-v)+(q[3]*(1.-u)+q[2]*u)*v
        kit.flat(mesh, np.column_stack([q, np.full(4, self.level-.052)]), OAK*.08, 'plain')
        n = int(round(self.deep/.27))
        cut = np.concatenate([[-.01], (np.arange(1, n)+rng.uniform(-.17, .17, n-1))/n, [1.01]])
        a, b, wide = [], [], []
        for v0, v1 in zip(cut[:-1], cut[1:]):
            u = -.01
            while u < 1.:
                end = u+rng.uniform(2.3, 3.9)/self.wide
                end = 1.01 if end > 1.-1.1/self.wide else end
                z = self.level-.024-rng.uniform(0., .005)
                a.append(np.append(at(u+.0022/self.wide, .5*(v0+v1)), z))
                b.append(np.append(at(end-.0022/self.wide, .5*(v0+v1)), z))
                wide.append((v1-v0)*self.deep-.005)
                u = end
        for p, r, w in zip(a, b, wide):
            kit.beams(mesh, [p], [r], w, .045, kit.paint(OAK*.50, rng, 1, .15, .015), rng, cuts=11, hewn=.0035, checks=1.6, edge=.007)
        self.castle.floors.append(([*q], self.level, self.level))

    def ground(self, mesh, rng):
        """A floor of beaten clay, worn hollow where people go."""
        q = self.inner
        n = np.maximum(np.round([self.wide/.16, self.deep/.16]).astype(int), 4)
        u, v = np.meshgrid(np.linspace(-.02, 1.02, n[0]+1), np.linspace(-.02, 1.02, n[1]+1), indexing='ij')
        xy = (q[0]*(1.-u[..., None])+q[1]*u[..., None])*(1.-v[..., None])+(q[3]*(1.-u[..., None])+q[2]*u[..., None])*v[..., None]
        p = np.column_stack([xy.reshape(-1, 2), np.zeros(u.size)])
        z = self.level+.030*(noise_(p, 1.1, 651)-.5)+.014*(noise_(p, .33, 652)-.5)
        dirt = np.exp(.8*(noise_(p, .9, 653)-.5)+.5*(noise_(p, .22, 654)-.5))[:, None]
        at = np.column_stack([p[:, :2], z])
        grid = at.reshape(*u.shape, 3)
        normal = unit(np.cross(np.gradient(grid, axis=0), np.gradient(grid, axis=1)))
        i = np.add.outer(np.arange(n[0])*(n[1]+1), np.arange(n[1])).ravel()
        f = np.concatenate([np.stack([i, i+n[1]+1, i+n[1]+2], 1), np.stack([i, i+n[1]+2, i+1], 1)])
        mesh.add(at, normal, p[:, :2], np.array([.150, .116, .086])*dirt, 'ground', f, .93, 0.)
        self.castle.floors.append(([*q], self.level, self.level))

    def across(self, t, y, z):
        """A point of the roof: t along it from 0 to 1, y from eaves -1 to eaves 1."""
        q = self.inner
        a, b = q[0]+(q[1]-q[0])*t, q[3]+(q[2]-q[3])*t
        return np.append(.5*(a+b)+.5*(b-a)*y, z)

    def timbers(self, mesh, rng):
        """Couples of oak with a tie and a collar, purlins on them, rafters and boards."""
        rise = self.ridge-self.eaves
        half = .5*self.deep
        slope = lambda y: self.ridge-.30-(rise-.02)*abs(y)
        n = max(2, int(round(self.wide/2.7)))
        dark = OAK*.42
        for k in range(1, n):
            t = k/n
            kit.beams(mesh, [self.across(t, -1.-.3/half, self.eaves+.02)], [self.across(t, 1.+.3/half, self.eaves+.02)], .25, .28, kit.paint(dark, rng, 1, .1, .01), rng,
                      cuts=12, hewn=.012, checks=3., edge=.02)
            for y in (-1., 1.):
                kit.beams(mesh, [self.across(t, y*(1.+.12/half), slope(1.)+.02)], [self.across(t, 0., slope(0.)-.10)], .20, .24, kit.paint(dark, rng, 1, .1, .01), rng, cuts=9, hewn=.010, checks=2., edge=.018)
                kit.beams(mesh, [self.across(t, y*.10, self.eaves+.15)], [self.across(t, y*.46, slope(.46)-.12)], .13, .15, kit.paint(dark, rng, 1, .1, .01), rng, cuts=5, hewn=.008)
            kit.beams(mesh, [self.across(t, -.42, slope(.42)-.16)], [self.across(t, .42, slope(.42)-.16)], .16, .19, kit.paint(dark, rng, 1, .1, .01), rng, cuts=7, hewn=.009)
        for y in (-.52, .52, 0.):
            for k in range(n):
                kit.beams(mesh, [self.across(max(k/n, .0)-.01, y, slope(y)+.10)], [self.across((k+1)/n+.01, y, slope(y)+.10)], .15, .17, kit.paint(dark, rng, 1, .1, .01), rng, cuts=6, hewn=.008)
        m = int(self.wide/.46)
        for y in (-1., 1.):
            t = (np.arange(m)+.5)/m
            a = np.array([self.across(v, y*(1.+.2/half), slope(1.+.2/half)+.20) for v in t])
            b = np.array([self.across(v, 0., slope(0.)+.20) for v in t])
            kit.beams(mesh, a, b, .10, .09, kit.paint(dark, rng, m, .14, .015), rng, cuts=5, hewn=.007)
            # boards under the slabs, seen from below
            rows = 11
            for r in range(rows):
                y0, y1 = (1.+.2/half)*(1.-r/rows), (1.+.2/half)*(1.-(r+1)/rows)
                c = np.array([self.across(-.01, y*y0, slope(y0)+.25), self.across(1.01, y*y0, slope(y0)+.25), self.across(1.01, y*y1, slope(y1)+.262), self.across(-.01, y*y1, slope(y1)+.262)])
                c = c if y > 0. else c[::-1]
                n_ = np.cross(c[1]-c[0], c[2]-c[0])
                boarded(mesh, c if n_[2] < 0. else c[[1, 0, 3, 2]], rng, dark*.8, .4)

    def ceiling(self, mesh, rng, high):
        """Joists with boards on them, under the room above."""
        dark = OAK*.5
        n = max(3, int(self.wide/.52))
        for k in range(n):
            t = (k+.5)/n
            kit.beams(mesh, [self.across(t, -1.03, high-.12)], [self.across(t, 1.03, high-.12)], .15, .19, kit.paint(dark, rng, 1, .12, .01), rng, cuts=8, hewn=.010, checks=2.)
        c = np.array([self.across(-.02, -1.03, high), self.across(1.02, -1.03, high), self.across(1.02, 1.03, high), self.across(-.02, 1.03, high)])
        # they run across the joists
        boarded(mesh, c[[1, 0, 3, 2]], rng, dark*.8)

    def interior(self):
        """What the eye has to know of it, see Interior in src/site.rs."""
        c = self.inner.mean(0)
        return dict(center=[*c.tolist(), self.level+1.6], half=[.5*self.wide, .5*self.deep, 2.2], angle=float(np.arctan2(self.along[1], self.along[0])), stops=3.6,
                    openings=[[float(v) for v in row] for row in self.windows])


def mellow(mesh, ground):
    """What a hundred years of rain do to a wall as a whole: broad patches where one
    summer's work ends and the next begins, dark runs under the heads, green near
    the earth, and lime that has washed out over the stones."""
    v, _ = mesh.arrays()
    on = np.isin(v[:, 12].astype(int), [kit.KIND[k] for k in ('crag', 'lime_mortar', 'limestone')])
    p = v[on, :3].astype(float)
    if not len(p):
        return mesh
    flat = np.column_stack([p[:, 0], p[:, 1], 1.6*p[:, 2]])
    patch = .5*noise_(flat, 6.5, 671)+.3*noise_(flat, 2.7, 672)+.2*noise_(flat, 1.1, 673)
    lift = smooth_((patch-.30)/.40)[:, None]
    tone = v[on, 6:9].astype(float)
    tone *= (.70+.42*lift)*(1.+.10*(noise_(flat, 9., 674)[:, None]-.5)*np.array([1., .1, -1.]))
    run = np.column_stack([p[:, 0], p[:, 1], .07*p[:, 2]])
    wet = smooth_((.6*noise_(run, 1.1, 675)+.4*noise_(run, .34, 676)-.54)/.10)
    up = p[:, 2]-ground(p[:, 0], p[:, 1])
    tone *= (1.-.34*wet*smooth_((up-1.)/3.))[:, None]
    lime = smooth_((.5*noise_(flat, 1.9, 677)+.5*noise_(run, .55, 678)-.62)/.08)[:, None]
    tone += (np.array([.39, .355, .305])-tone)*(.30*lime)
    green = (smooth_((1.5-up+1.6*(noise_(flat, 1.3, 679)-.5))/1.4)*smooth_((noise_(flat, .8, 680)-.35)/.3))[:, None]
    tone += (np.array([.090, .094, .050])-tone)*(.34*green)
    v[on, 6:9] = np.clip(tone, .012, .9)
    return mesh


def smooth_(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


def links(mesh, a, b, rng, size=.075, thick=.0075):
    """An iron chain from one point to another."""
    long = np.linalg.norm(b-a)
    n = int(long/(size*1.42))
    d = (b-a)/long
    side = unit(np.cross(d, UP+[.01, 0., 0.]))
    other = np.cross(d, side)
    t = np.linspace(0., 2.*np.pi, 11)
    for i in range(n):
        c = a+d*long*(i+.5)/n
        x = side if i % 2 else other
        ring = c+d*np.cos(t)[:, None]*size+x*np.sin(t)[:, None]*size*.55
        kit.rods(mesh, ring[:-1], ring[1:], thick, IRON, 'iron', 6, .6)


def turned(o, long, a, b, c, e):
    """The same opening seen from the other side of the wall."""
    d = unit(np.asarray(b)-a)
    at = a+d*o.at
    back = unit(np.asarray(e)-c)
    return Opening(float((at-c)@back), o.sill, o.half, o.spring, o.rise, o.ring, o.reveal, o.kind, o.lights, o.proud, o.jambs, o.head, o.foot)


def plates(mesh, at, half, axes, rgb, rng, kind='slate'):
    """Thin split stones as they lie on a roof, with broken edges and a rim."""
    k = len(at)
    if not k:
        return
    c = np.array([[-1., -.84], [-.84, -1.], [-.45, -1.], [0., -1.], [.45, -1.], [.84, -1.], [1., -.84], [1., -.1], [1., .9], [.9, 1.], [0., 1.], [-.9, 1.], [-1., .9], [-1., -.1]])
    m = len(c)
    c = c*(1.+np.clip(rng.normal(0., .045, (k, m, 2)), -.13, .05))
    top = np.concatenate([c*.985*half[:, None, :2], np.broadcast_to(half[:, None, 2:], (k, m, 1))], 2)
    rim = np.concatenate([c*half[:, None, :2], np.broadcast_to(-half[:, None, 2:], (k, m, 1))], 2)
    p = np.concatenate([top, top, rim], 1)
    v = np.einsum('kij,kvj->kvi', axes, p)+at[:, None]
    up = np.broadcast_to(axes[:, None, :, 2], (k, m, 3))
    side = np.einsum('kij,kvj->kvi', axes, np.concatenate([unit(c), 0.*c[..., :1]], 2))
    n = np.concatenate([up+rng.normal(0., .025, (k, 1, 3)), side, side], 1)
    i = np.arange(m)
    j = (i+1) % m
    f = np.concatenate([np.stack([np.zeros(m-2, int), np.arange(1, m-1), np.arange(2, m)], 1), np.stack([m+i, 2*m+i, 2*m+j], 1), np.stack([m+i, 2*m+j, m+j], 1)])
    g = np.cross(v[:, f[:, 1]]-v[:, f[:, 0]], v[:, f[:, 2]]-v[:, f[:, 0]])
    away = np.einsum('kfi,kfi->kf', g, n[:, f[:, 0]]) < 0.
    f = np.broadcast_to(f, (k, *f.shape)).copy()
    f[away] = f[away][:, ::-1]
    q = v.reshape(-1, 3)
    tone = rgb[:, None]*np.exp(.4*(noise_(q, .16, 641)-.5)+.3*(noise_(q, .05, 642)-.5)).reshape(k, 3*m, 1)
    # the rim goes on outward on the map
    fold = np.concatenate([np.zeros((k, 2*m, 2)), unit(c)*2.*half[:, None, 2:]], 1)
    uv = p[..., :2]+fold+rng.uniform(0., 7., (k, 1, 2))
    mesh.add(v, unit(n), uv, np.clip(tone, .01, .9), kind, f+np.arange(k)[:, None, None]*3*m, .82)


def noise_(p, size, seed):
    from quick import noise
    return noise(p, size, seed)
