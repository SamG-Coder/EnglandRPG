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
FAR = {False: {}, True: dict(near=-9., rims=9.)}
BREAST, MERLON = .95, .80                    # the parapet and what stands on it
WIDE, GAP = 1.45, .80                        # a merlon and the space beside it
SLABS = np.array([[.215, .190, .160], [.180, .164, .146], [.250, .212, .172], [.155, .146, .134], [.232, .186, .150]])


def right(d):
    return np.array([d[1], -d[0]])


def offset(line, by, closed=False):
    """The same line so far to its right hand, with its corners where the two
    pieces meet."""
    p = np.asarray(line, float)
    n = len(p)
    d = unit(np.roll(p, -1, 0)-p)
    out = np.empty_like(p)
    for i in range(n):
        a, b = d[i-1], d[i]
        if not closed and i == 0:
            a = b
        if not closed and i == n-1:
            b = a
        m = unit(right(a)+right(b))
        out[i] = p[i]+m*by/max(m@right(b), .45)
    return out


class Castle:
    """All its walls in one place. ground gives the height of the earth. It notes
    where it is solid, and which floors lie above the earth."""

    def __init__(self, ground, rng):
        self.ground, self.rng = ground, rng
        self.meshes, self.solid, self.floors, self.rails, self.smokes = {}, [], [], [], []

    def own(self, name):
        return self.meshes.setdefault(name, kit.Mesh())

    def dice(self, *words):
        return np.random.default_rng([1369, *(sum(map(ord, str(w))) for w in words)])

    # pieces of wall

    def side(self, mesh, a, b, low, high, rng, holes=(), top=None, near=2.4, batter=0., floor=True, **more):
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

    def curtain(self, name, outer, thick, walk, fine=False, ends=(False, False), holes={}, batter=.045, close=(False, True)):
        """A free wall with a walk on its head, by the line of its outer face. walk is
        the height of the walk over each piece. ends says which ends stand free, close
        whether somebody can stand before it, outside and inside."""
        rng, mesh = self.dice('curtain', name), self.own(name)
        outer, closed = np.asarray(outer, float), False
        inner, line = offset(outer, -thick), outer
        n = len(line)-1
        walk = np.broadcast_to(np.asarray(walk, float), n)
        for i in range(n):
            j = (i+1) % len(line)
            level = float(walk[i])
            a, b, c, e = outer[i], outer[j], inner[j], inner[i]
            self.side(mesh, a, b, -9., level, rng, holes.get(i, ()), batter=batter, **FAR[not close[0]])
            self.side(mesh, c, e, -9., level, rng, [turned(o, np.linalg.norm(b-a), a, b, c, e) for o in holes.get(i, ())], **FAR[not close[1]])
            self.solid.append([a, b, c, e])
            self.floors.append(([a, b, c, e], level+.10))
            rubble.heads(mesh, .5*(a+e), .5*(b+c), thick-.02, level-.02, rng)
            self.parapet(mesh, a, b, level+.02, rng, fine)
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
        near, rims = (9., 9.) if fine else (-9., 9.)
        self.side(mesh, a, b, level, level+breast, rng, near=-9., rims=9., floor=level)
        self.side(mesh, b-out*thick, a-out*thick, level, level+breast, rng, near=near, rims=rims, floor=level)
        self.rails.append([a, b, b-out*thick, a-out*thick])
        count = max(1, int(round((long+GAP)/(WIDE+GAP))))
        pitch = (long+GAP)/count
        for i in range(count):
            p, q = a+d*i*pitch, a+d*(i*pitch+pitch-GAP)
            z = level+breast
            how = dict(near=-9., rims=9., floor=z)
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
                    x = unit(along+n*rng.normal(0., .02))
                    at.append(p+along*.5*(lo+hi)+unit(up)*(deep-.05+rng.uniform(-.018, .018))+n*(.030+.012*(i % 2)))
                    half.append((.5*(hi-lo)-.003, deep, rng.uniform(.010, .019)))
                    axes.append(np.stack([x, v, np.cross(x, v)], 1))
                s += w
        k = len(at)
        plates(mesh, np.array(at), np.array(half), np.array(axes), tones[rng.integers(len(tones), size=k)]*np.exp(rng.normal(0., .16, (k, 1))), rng)
        # what lies under them, so that no light comes through
        kit.flat(mesh, np.array([a, b, c, e])-n*.01, SLABS[3]*.5, 'plain', .95)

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
        self.curtain('West curtain', s.WEST, 1.9, [19.6, 23.2], True, close=(True, True))
        # The old wall of the mound is the thickest, and open towards the court.
        self.curtain('Motte east', s.MOTTE[:4], 1.9, [29.6, 30.4, 30.4], ends=(True, False), close=(True, True))
        self.curtain('Motte west', s.MOTTE[3:9], 2.4, [30.4, 30.4, 32.2, 32.6, 32.8], batter=.03)
        self.curtain('Motte south', s.MOTTE[8:], 1.9, [32.2, 31.8, 31.8, 31., 30.6, 30.2, 29.8, 29.6], ends=(False, True))
        self.curtain('South curtain', s.SOUTH, 1.9, [24.6, 22.4, 21.8, 21.4, 20.8, 20.4])
        self.curtain('Lodging curtain', s.LODGING, 2.0, [19.8, 19.8, 19.8, 19.4, 19.4])
        self.curtain('Water wall', s.WATER, 1.8, [18.4, 17.8], close=(True, True), holes={1: [Opening(2.9, 10.2, 1.0, 11.9, 1., .34, .9)]})
        self.curtain('Kitchen curtain', s.KITCHEN[:2], 1.8, [17.8], close=(True, True))
        self.curtain('North curtain', s.NORTH, 1.9, [20.8, 20.8, 20.6, 20.2], True, close=(True, True),
                     holes={1: [self.loop(3.4)], 2: [self.loop(3.2), self.loop(10.2)], 3: [self.loop(1.6)]})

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
            door = Opening(np.linalg.norm(inner[1]-inner[0])-3.4 if k > 0. else 3.4, floor, .46, floor+1.55, 1., .22, .5, 'dark')
            self.side(mesh, *inner, floor-.3, floor+3.6, rng, [door], floor=floor)
        # the back to the court, with the arch of the passage and the windows of the constable
        a, b = self.there(-t-r, self.BACK), self.there(t+r, self.BACK)
        long = np.linalg.norm(b-a)
        m = .5*long
        light = lambda at, z, w=.30: Opening(at, z, w, z+.95, 1.6, .20, .4, 'glass')
        holes = [Opening(m, floor-.3, self.WAY, floor+2.15, 1., .42, 1.2, foot=False), light(m-4.4, floor+5.0), light(m-1.2, floor+5.0), light(m+1.9, floor+5.0),
                 light(m+5.2, floor+5.0), Opening(m-5.6, floor, .45, floor+1.6, 1., .22, .5, 'dark')]
        self.side(mesh, a, b, floor-1.2, walk, rng, holes)
        # between the towers, over the arch
        c, d = self.there(t-r, self.FRONT+.43), self.there(-t+r, self.FRONT+.43)
        w = .5*np.linalg.norm(d-c)
        front = [Opening(w, floor-.3, min(self.WAY, w-.05), floor+2.15, 1., .001, .9), light(w, floor+5.3, .26)]
        self.side(mesh, c, d, floor+1., walk, rng, front, floor=floor)
        self.vault(mesh, rng, floor)
        self.lid(mesh, rng, walk)
        for k in (-1., 1.):
            box = [self.there(k*t-r, self.BACK), self.there(k*t+r, self.BACK), self.there(k*t+r, self.FRONT), self.there(k*t-r, self.FRONT)]
            self.solid.append(box)
            q = np.linspace(0., np.pi, 13)
            self.solid.append([self.there(k*t+r*np.cos(v), self.FRONT+r*np.sin(v)) for v in q])
        self.portcullis(mesh, rng, floor)

    def lid(self, mesh, rng, walk):
        """The head of the gatehouse: paving, a breastwork, and a roof of stone
        slabs within it."""
        t, r = self.TWO, self.HALF
        ring = [(-t-r, self.BACK), (t+r, self.BACK), (t+r, self.FRONT)]
        q = np.linspace(0., np.pi, 9)
        ring += [(t+r*np.cos(v), self.FRONT+r*np.sin(v)) for v in q[1:]]
        ring += [(-t+r*np.cos(v), self.FRONT+r*np.sin(v)) for v in q]
        p = np.array([self.there(*v) for v in ring])
        mid = p.mean(0)
        kit.flat(mesh, np.array([[np.append(mid, walk), np.append(a, walk), np.append(b, walk)] for a, b in zip(p, np.roll(p, -1, 0))]), SLABS[0], 'flagstone')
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

    def block(self, name, corners, low, eaves, thick, holes, roof=2.6, over=.25, gables=True, floor=True, close=(True, True, True, True), rng=None):
        """A house of stone: four corners against the sun, the first side being a
        long one. holes has a list for each side."""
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
        mid01, mid23 = .5*(p[1]+p[2]), .5*(p[3]+p[0])
        u, w = unit(p[1]-p[0]), unit(p[0]-p[3])
        sink = over*roof/(.5*np.linalg.norm(p[0]-p[3]))
        for a, b, c, e, k in ((p[0], p[1], mid01, mid23, 1.), (p[2], p[3], mid23, mid01, -1.)):
            a, b = a+w*k*over-u*k*.12, b+w*k*over+u*k*.12
            c, e = c+u*k*.12, e-u*k*.12
            self.slabs(mesh, [np.append(a, eaves-sink), np.append(b, eaves-sink), np.append(c, ridge), np.append(e, ridge)], rng)
        # stones along the ridge
        rubble.heads(mesh, mid23, mid01, .42, ridge-.01, rng, SLABS, (.04, .07), (.4, .7), kind='slate')
        self.solid.append([*p])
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
            self.side(mesh, u, v, -9., strone.DECK+1.05, rng)
            self.side(mesh, v-side*thick*.8, u-side*thick*.8, strone.DECK-.2, strone.DECK+1.05, rng, floor=strone.DECK)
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
                    self.side(mesh, r0, r1, -9., top, rng)
                    self.side(mesh, q1, q0, -9., top, rng)
                else:
                    self.side(mesh, r1, r0, -9., top, rng)
                    self.side(mesh, q0, q1, -9., top, rng)
                rubble.heads(mesh, .5*(q0+r0), .5*(q1+r1), 1.24, top-.02, rng)
                self.solid.append([q0, q1, r1, r0])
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
            self.parapet(mesh, a, b, walk, rng, False)
        mid = p.mean(0)
        kit.flat(mesh, np.array([[np.append(mid, walk), np.append(a, walk), np.append(b, walk)] for a, b in zip(p, np.roll(p, -1, 0))]), SLABS[0], 'flagstone')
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
        dark = lambda at, z, w=.16, h=.5: Opening(at, z, w, z+h, None, .2, .5, 'dark')
        hall = [(41.7, -20.4), (53.3, -4.3), (44.9, 2.6), (32.1, -13.4)]
        self.block('Hall', hall, 3., f+4.6, 1.6,
                   [[light(q, f+1.0) for q in (3.6, 8., 12.4, 16.8)]+[dark(q, 11.2) for q in (2.4, 5.1, 12.6, 17.1)], [dark(5.4, f+6.2)],
                    [light(4.6, f+1.3), light(9.2, f+1.3), door(14.6, f+.05)], [dark(5.2, f+6.4)]], 5.2, close=(False, False, True, False))
        chamber = [(52.9, .4), (49.2, 25.3), (35.4, 24.9), (38.9, .6)]
        self.block('Chamber', chamber, 3., f+4.2, 1.6,
                   [[light(5.6, f+1.), light(11., f+1.), light(16.6, f+1.), light(22., f+1.2, .34), dark(8., 11.2), dark(14., 11.2)], [light(4.4, f+1.2, .34), dark(9., f+1.4)],
                    [door(9.6, f+.05), light(4., f+1.3, .34), light(14.8, f+1.3), light(19., f+1.3)], []], 5.0, close=(False, True, True, False))
        # strong buttresses stand before the wall over the loch
        for q in ([(43.4, -21.8), (45.7, -18.6), (43.4, -17.0), (41.1, -20.2)], [(45.7, -14.9), (46.6, -15.5), (47.9, -13.8), (47.0, -13.2)],
                  [(52.6, -5.5), (53.3, -6.0), (55.1, -4.5), (54.7, -2.5), (52.9, -2.4)], [(52.5, .3), (54.3, .5), (53.9, 3.3), (52.2, 3.3)], [(51.6, 7.1), (54.1, 7.6), (53.4, 11.1), (51.2, 10.8)]):
            self.buttress('Hall', q, f+2.6)
        k = strone.KITCHEN
        self.block('Kitchen', [(14.4, -25.4), (30.6, -23.2), (29.0, -11.6), (12.7, -13.8)], 3., f+3.4, 1.5,
                   [[door(2.9, 12.6, .5), dark(7., 13.6), dark(12.6, 13.6)], [], [dark(3., f+1.), door(7.6, f-.4), dark(12.2, f+1.)], [dark(5.6, f+.6)]], 4.4)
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
                   [[lancet(2.6)], [lancet(3.0), lancet(6.2), lancet(9.2)], [lancet(2.6), lancet(4.4)], [lancet(3.2), lancet(6.4), Opening(9.6, 17.02, .46, 18.6, 1.3, .22, .5, 'door')]], 3.5)

    def lodging(self):
        """The house in the south-east corner, against the curtain."""
        dark = lambda at, z: Opening(at, z, .16, z+.6, None, .2, .4, 'dark')
        door = Opening(9.2, 12.7, .5, 14.4, 1., .24, .5, 'door')
        p = [(1.7, -70.9), (13.7, -57.8), (9.3, -53.4), (-2.6, -67.0)]
        self.block('Lodging', p, 9., 15.8, 1.1, [[], [], [dark(4., 13.9), door, dark(14.4, 13.9)], []], 3.0)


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
    d = unit(b-a)
    at = a+d*o.at
    back = unit(e-c)
    return Opening(float((at-c)@back), o.sill, o.half, o.spring, o.rise, o.ring, o.reveal, o.kind, o.lights, o.proud, o.jambs, o.head, o.foot)


def plates(mesh, at, half, axes, rgb, rng, kind='slate'):
    """Thin split stones as they lie on a roof, with eight corners each and a rim."""
    k = len(at)
    if not k:
        return
    c = np.array([[-1., -.86], [-.86, -1.], [.86, -1.], [1., -.86], [1., .9], [.9, 1.], [-.9, 1.], [-1., .9]])
    c = c*(1.+rng.normal(0., .035, (k, 8, 2)))
    top = np.concatenate([c*.985*half[:, None, :2], np.broadcast_to(half[:, None, 2:], (k, 8, 1))], 2)
    rim = np.concatenate([c*half[:, None, :2], np.broadcast_to(-half[:, None, 2:], (k, 8, 1))], 2)
    p = np.concatenate([top, top, rim], 1)
    v = np.einsum('kij,kvj->kvi', axes, p)+at[:, None]
    up = np.broadcast_to(axes[:, None, :, 2], (k, 8, 3))
    side = np.einsum('kij,kvj->kvi', axes, np.concatenate([unit(c), 0.*c[..., :1]], 2))
    n = np.concatenate([up+rng.normal(0., .025, (k, 1, 3)), side, side], 1)
    i = np.arange(8)
    j = (i+1) % 8
    f = np.concatenate([np.stack([np.zeros(6, int), np.arange(1, 7), np.arange(2, 8)], 1), np.stack([8+i, 16+i, 16+j], 1), np.stack([8+i, 16+j, 8+j], 1)])
    g = np.cross(v[:, f[:, 1]]-v[:, f[:, 0]], v[:, f[:, 2]]-v[:, f[:, 0]])
    away = np.einsum('kfi,kfi->kf', g, n[:, f[:, 0]]) < 0.
    f = np.broadcast_to(f, (k, *f.shape)).copy()
    f[away] = f[away][:, ::-1]
    q = v.reshape(-1, 3)
    tone = rgb[:, None]*np.exp(.4*(noise_(q, .16, 641)-.5)+.3*(noise_(q, .05, 642)-.5)).reshape(k, 24, 1)
    uv = p[..., :2]+rng.uniform(0., 7., (k, 1, 2))
    mesh.add(v, unit(n), uv, np.clip(tone, .01, .9), kind, f+np.arange(k)[:, None, None]*24, .82)


def noise_(p, size, seed):
    from quick import noise
    return noise(p, size, seed)
