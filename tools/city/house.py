"""Timber framed town houses of the fourteenth century, eaves to the street.

Local axes: x runs along the front to the right of somebody looking at it,
the street lies at negative y, z is up from the threshold."""
import numpy as np

import kit
import market
import stone
import weather
from kit import OAK, UP
from stone import Opening

PITCH = np.radians(50.)
GAUGE = .09
COURSES = (44, 50, 56, 62, 68)
EAVE = .30
COATS = {'white': (.70, .66, .565), 'buff': (.585, .485, .345), 'ochre': (.53, .375, .195),
         'daub': (.43, .345, .245), 'rose': (.50, .315, .225)}
DARK = np.array([.022, .019, .016])
X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])


def depth(courses):
    """Depth of the upper storey that this many courses of tiles cover."""
    return 2.*(courses*GAUGE*np.cos(PITCH)-EAVE)


class Face:
    """One storey of a framed wall, drawn in its own two axes."""

    def __init__(self, house, origin, u, n, length, high, fine=True):
        self.h, self.o = house, np.asarray(origin, float)
        self.u, self.n = np.asarray(u, float), np.asarray(n, float)
        self.length, self.high, self.fine = length, high, fine

    def at(self, s, z, w=0.):
        s, z, w = np.broadcast_arrays(np.asarray(s, float), np.asarray(z, float),
                                      np.asarray(w, float))
        return self.o+s[..., None]*self.u+z[..., None]*UP+w[..., None]*self.n

    def beam(self, s0, z0, s1, z1, wide, deep=.18, proud=0., bow=None, cuts=3, taper=1.):
        """Timbers in the plane of the wall. wide is seen from the front."""
        h = self.h
        a, b = np.atleast_2d(self.at(s0, z0, proud-.5*deep)), np.atleast_2d(
            self.at(s1, z1, proud-.5*deep))
        if not len(a):
            return
        if self.fine:
            cuts = max(cuts, int(np.ceil(np.linalg.norm(b-a, axis=1).max()/.42)))
        kit.beams(h.mesh, a, b, wide, deep, h.oak(len(a)), h.rng, up=self.n, bow=bow, cuts=cuts,
                  caps=self.fine, taper=taper, wander=.002 if self.fine else .0,
                  edge=.012, hewn=.0055 if self.fine else 0., checks=1.6 if self.fine else 0.)

    def panel(self, a, b, lo, hi, coat=None):
        """Plaster between two timbers, from centre to centre."""
        h = self.h
        a, b, lo, hi = (np.atleast_1d(np.asarray(q, float)) for q in (a, b, lo, hi))
        ok = (b-a > .02) & (hi-lo > .02)
        if not ok.any():
            return
        a, b, lo, hi = a[ok], b[ok], lo[ok], hi[ok]
        tone = kit.paint(h.coat if coat is None else coat, h.rng, len(a), .035, .012)
        if self.fine:
            kit.panels(h.mesh, self.at(a, lo, -.026), self.u, UP, b-a, hi-lo, tone, h.rng, h.waves)
        else:
            kit.sheets(h.mesh, self.at(a, lo, -.026), self.u, UP, b-a, hi-lo, tone, h.rng, 'render', 2, 0.)

    def lining(self, a, b, lo, hi):
        """The same panels from within. Smoke has darkened them."""
        h = self.h
        ok = (b-a > .02) & (hi-lo > .02)
        a, b, lo, hi = a[ok], b[ok], lo[ok], hi[ok]
        kit.panels(h.mesh, self.at(b, lo, -.128), -self.u, UP, b-a, hi-lo,
                   kit.paint(h.coat*[.74, .70, .64], h.rng, len(a), .04, .012), h.rng, h.waves)

    def pegs(self, s, z):
        h = self.h
        if not self.fine or not len(np.atleast_1d(s)):
            return
        s = np.atleast_1d(s)
        few = len(s)
        out = h.rng.uniform(.010, .030, few)
        kit.rods(h.mesh, self.at(s, z, -.01), self.at(s+h.rng.normal(0., .003, few), z, out),
                 h.rng.uniform(.010, .0145, few), h.oak(few)*1.12, 'timber', 7)

    def frame(self, posts, parts=(), every=.62, brace='down', sill=.2, plate=.2):
        """Posts, studs, braces and panels. parts are windows, doors and shops."""
        h, rng = self.h, self.h.rng
        top = self.high-plate
        breaks = sorted((p['a'], p['b']) for p in parts if p['lo'] <= sill+.05)
        s = 0.
        runs = []
        for a, b in breaks:
            runs.append((s, a))
            s = b
        runs.append((s, self.length))
        for a, b in runs:
            if b-a > .1:
                self.beam(a, .5*sill, b, .5*sill, sill, .24, .015, cuts=5)
        self.beam(0., self.high-.5*plate, self.length, self.high-.5*plate, plate, .24, .012, cuts=5)
        posts = np.asarray(posts, float)
        self.beam(posts, np.full(len(posts), sill), posts, np.full(len(posts), top), h.post, .24,
                  .006, taper=1.14)
        lines = [(p, True) for p in posts]
        for a, b in zip(posts[:-1], posts[1:]):
            taken = [(p['a'], p['b']) for p in parts if p['a'] < b and p['b'] > a]
            count = max(1, int(round((b-a)/every)))
            for q in a+(b-a)*np.arange(1, count)/count:
                if not any(l-.12 < q < r+.12 for l, r in taken):
                    lines.append((q+rng.normal(0., .012), False))
        for p in parts:
            lines += [(p['a'], False), (p['b'], False)]
        lines.sort()
        studs = np.array([q for q, post in lines if not post])
        if len(studs):
            low = np.array([0. if any(abs(q-p['a']) < 1e-6 or abs(q-p['b']) < 1e-6 for p in parts
                                      if p['lo'] <= sill+.05) else sill for q in studs])
            self.beam(studs, low, studs, np.full(len(studs), top), .13, .16, 0.)
            self.pegs(studs, low+.09)
            self.pegs(studs, np.full(len(studs), top+.09))
        self.pegs(np.concatenate([posts-.05, posts+.05]), np.full(2*len(posts), sill*.55))
        self.pegs(np.concatenate([posts-.05, posts+.05]), np.full(2*len(posts), top+.1))
        ends = [q for q, _ in lines]
        cells = []
        for a, b in zip(ends[:-1], ends[1:]):
            mid = .5*(a+b)
            own = [p for p in parts if p['a'] < mid < p['b']]
            if not own:
                cells.append((a, b, sill*.5, top+.05))
                continue
            for p in own:
                if p['lo'] > sill+.05:
                    cells.append((a, b, sill*.5, p['lo']))
                if p['hi'] < top-.05:
                    cells.append((a, b, p['hi'], top+.05))
        if cells:
            self.panel(*np.array(cells).T)
            if h.within:
                self.lining(*np.array(cells).T)
        if brace and self.fine:
            self.braces(posts, parts, brace, sill, top)
        for p in parts:
            getattr(self, p['type'])(p, sill, top)

    def braces(self, posts, parts, brace, sill, top):
        rise = top-sill
        a, b, bow = [], [], []
        for i, s in enumerate(posts):
            for d in (-1., 1.):
                if (i == 0 and d < 0.) or (i == len(posts)-1 and d > 0.):
                    continue
                reach = .62*min(rise, 1.2)
                low, high = s+d*reach, s+d*.09
                if any(p['a'] < max(low, high) and p['b'] > min(low, high) and p['lo'] < .75*top
                       for p in parts):
                    continue
                if brace in ('down', 'both'):
                    a.append((s+d*.06, sill+.62*rise))
                    b.append((s+d*reach, sill+.02))
                    bow.append(self.u*d*-.07+UP*-.05)
                if brace in ('up', 'both'):
                    a.append((s+d*.06, top-.52*rise))
                    b.append((s+d*reach*.9, top-.02))
                    bow.append(self.u*d*-.06+UP*.05)
        if a:
            a, b = np.array(a), np.array(b)
            self.beam(a[:, 0], a[:, 1], b[:, 0], b[:, 1], .19, .1, .004, np.array(bow), 6)
            self.pegs(a[:, 0], a[:, 1])

    def planks(self, a, b, lo, hi, w, thick=.026, tone=None, wide=.17):
        """Upright boards with a dark line between them."""
        h = self.h
        count = max(2, int(round((b-a)/wide)))
        cut = np.linspace(a, b, count+1)
        tone = h.oak(count)*(1. if tone is None else tone)
        if self.fine:
            # No two boards are of one width, and all have moved in drying.
            share = np.cumsum(h.rng.uniform(.72, 1.3, count))
            cut[1:] = a+(b-a)*share/share[-1]
            mid = .5*(cut[1:]+cut[:-1])
            gap = h.rng.uniform(.002, .007, count)
            w = w+h.rng.normal(0., .0025, count)
            tip = h.rng.normal(0., .004, count)
            kit.beams(h.mesh, self.at(mid, np.full(count, lo), w), self.at(mid, hi+tip, w), np.diff(cut)-gap,
                      thick, tone*np.exp(h.rng.normal(0., .06, (count, 1))), h.rng,
                      up=kit.unit(self.n+self.u*h.rng.normal(0., .022, (count, 1))), cuts=4, edge=.0035,
                      wander=.0012, hewn=.0018, checks=.5)
            return
        mid = .5*(cut[1:]+cut[:-1])
        axes = np.stack([self.u, self.n, UP], 1)
        kit.boxes(h.mesh, self.at(mid, np.full(count, .5*(lo+hi)), w+h.rng.normal(0., .0015, count)),
                  np.stack([.5*np.diff(cut)-.0025, np.full(count, .5*thick),
                            np.full(count, .5*(hi-lo))], 1), tone, h.rng, axes, .004, 'timber',
                  lay=2)

    def door(self, p, sill, top):
        """A ledged door of oak planks on two strap hinges."""
        h = self.h
        a, b, lo, hi = p['a']+.065, p['b']-.065, .03, p['hi']
        self.beam(p['a'], hi+.06, p['b'], hi+.06, .13, .18, .003)
        self.beam(p['a'], .02, p['b'], .02, .09, .3, .05)
        self.planks(a, b, lo, hi, -.085)
        s = np.array([a+.01, a+.01])
        z = np.array([lo+.32, hi-.34])
        axes = np.stack([self.u, self.n, UP], 1)
        kit.boxes(h.mesh, self.at(s+.32, z, -.067), [.32, .004, .022], [.075, .068, .06], h.rng, axes,
                  .002, 'iron', .6)
        q = self.at(b-.1, lo+.98, -.05)
        ring = np.linspace(0., 2*np.pi, 15)
        loop = q+.036*(np.cos(ring)[:, None]*self.u+(np.sin(ring)[:, None]-1.)*UP)+self.n*.008
        kit.rods(h.mesh, loop[:-1], loop[1:], .0045, [.07, .064, .058], 'iron', 6, .5)
        if p.get('room'):
            self.room(p['a'], p['b'], 0., hi)

    def entry(self, p, sill, top):
        """A doorway whose door stands open inwards."""
        h = self.h
        a, hi = p['a'], p['hi']
        self.gap(p, sill, top)
        self.beam(a, .02, p['b'], .02, .09, .3, .05)
        u = kit.unit(-self.n+self.u*-.03)
        leaf = Face(h, self.at(a+.02, 0., -.17), u, np.cross(u, UP), p['b']-a-.13, self.high)
        leaf.planks(0., leaf.length, .07, hi, 0., .030)
        leaf.beam(np.full(3, .04), np.array([.34, 1.05, 1.70]), np.full(3, leaf.length-.04),
                  np.array([.34, 1.05, 1.70]), .13, .03, .045, cuts=3)

    def gap(self, p, sill, top):
        """A way through with nothing but a lintel."""
        self.beam(p['a'], p['hi']+.06, p['b'], p['hi']+.06, .13, .18, .003)

    def window(self, p, sill, top):
        """Unglazed, with square bars set cornerwise and a board shutter."""
        h, rng = self.h, self.h.rng
        a, b, lo, hi = p['a'], p['b'], p['lo'], p['hi']
        if hi < top-.05:
            self.beam(a, hi+.045, b, hi+.045, .11, .16, .004)
        if lo > sill+.05:
            self.beam(a-.04, lo-.05, b+.04, lo-.05, .12, .2, .025)
        l, r = a+.065, b-.065
        count = max(2, int(round((r-l)/.135)))
        s = l+(r-l)*np.arange(1, count)/count
        if self.fine:
            kit.beams(h.mesh, self.at(s, np.full(len(s), lo), -.07),
                      self.at(s, np.full(len(s), hi), -.07), .042, .042, h.oak(len(s)), rng,
                      up=kit.unit(self.u+self.n), cuts=2, edge=.004, wander=.002, caps=False)
        mode = p.get('shut', 'inside')
        if mode == 'closed':
            self.planks(l, r, lo+.01, hi-.01, -.03, .022)
        elif mode == 'open':
            wide = .5*(r-l)
            for side, hinge in ((-1., l), (1., r)):
                turn = rng.uniform(1.9, 2.7)
                u = self.u*-side*np.cos(turn)+self.n*np.sin(turn)
                leaf = Face(h, self.at(hinge, 0., .012), u, np.cross(u, UP), wide, self.high)
                leaf.planks(0., wide, lo+.01, hi-.01, 0., .022)
        elif mode == 'inside':
            self.planks(l, l+rng.uniform(.35, .6)*(r-l), lo, hi, -.2, .02, .8)
        self.room(l, r, lo, hi)

    def room(self, l, r, lo, hi):
        """What can be seen through an opening: a dim room, not a black card."""
        h = self.h
        far = h.deep*.45
        a, b = l-.5, r+.5
        low = max(lo-1., 0.)
        h.rooms.append((self.at(.5*(a+b), .5*(low+hi+.4), -far), self.n, .5*(b-a), .5*(hi+.4-low)))

    def shop(self, p, sill, top):
        """A wide front that opens in two boards: a counter and a pentice."""
        h, rng = self.h, self.h.rng
        a, b, lo, hi = p['a'], p['b'], p['lo'], p['hi']
        l, r = a+.07, b-.07
        self.beam(a, hi+.06, b, hi+.06, .14, .18, .004)
        self.beam(a-.03, lo-.06, b+.03, lo-.06, .13, .22, .03)
        if not p.get('open'):
            self.planks(l, r, lo, .5*(lo+hi)-.005, -.04, .026)
            self.planks(l, r, .5*(lo+hi)+.005, hi, -.04, .026)
            z = np.array([lo+.13, .5*(lo+hi)-.13, .5*(lo+hi)+.13, hi-.13])
            self.beam(np.full(4, l), z, np.full(4, r), z, .07, .03, -.002, cuts=2)
            return
        drop = .5*(hi-lo)*.95
        h.boards.append((l, r, drop+.04))
        tilt = kit.unit(self.n-UP*.03)
        count = 4
        cut = np.linspace(0., drop, count+1)
        self.shelf(l, r, lo-.02, tilt, cut, .028, 1.1)
        for s in (l+.12, r-.12):
            kit.beams(h.mesh, [self.at(s, lo-.62, .01)], [self.at(s, lo-.05, .03+drop*.8)], .05, .06,
                      h.oak(1), rng, up=self.u, cuts=2)
        rise = kit.unit(self.n+UP*rng.uniform(.1, .28))
        cut = np.linspace(0., drop, count+1)
        self.shelf(l, r, hi+.01, rise, cut, .026, 1.)
        for s in (l+.05, r-.05):
            kit.rods(h.mesh, [self.at(s, lo+.35, -.02)], [self.at(s, hi, .03)+rise*drop*.92], .013,
                     OAK, 'timber')
        self.room(l, r, lo, hi)
        market.counter(h.mesh, lambda x, d: self.at(x, lo-.004, .03)+tilt*d, self.u, l+.06, r-.06, drop-.03, rng)

    def shelf(self, l, r, z, way, cut, thick, tone):
        """Boards side by side along the front, on a slope that goes outwards."""
        h, count = self.h, len(cut)-1
        mid = .5*(cut[1:]+cut[:-1])
        a = self.at(np.full(count, l), z, .03)+mid[:, None]*way
        b = self.at(np.full(count, r), z, .03)+mid[:, None]*way
        end = h.rng.normal(0., .008, (2, count, 1))*self.u
        kit.beams(h.mesh, a+end[0], b+end[1], np.diff(cut)-h.rng.uniform(.003, .008, count), thick,
                  h.oak(count)*tone, h.rng, up=np.cross(self.u, way), cuts=5, edge=.004, wander=.002,
                  hewn=.003, checks=1.)


class House:
    within = False               # whether one can go in and see the walls from there

    def __init__(self, wide, rng, storeys=2, courses=56, coat='white', jetty=.5, ground=2.5,
                 upper=2.35, bays=None, brace='down', every=.62, shops=.6, trade=True, fine=True,
                 stone_foot=False, ends=(True, True), louvre=False, sides=(False, False),
                 parts=None):
        # What is where stays the same when only the look changes.
        self.layout, self.rng = (np.random.default_rng(int(rng.integers(2**62))) for _ in range(2))
        self.mesh, self.fine = kit.Mesh(), fine
        rng = self.rng
        self.shift = rng.uniform(0., 90., 3)
        self.wide, self.storeys, self.courses = wide, storeys, courses
        self.coat, self.post, self.ground = np.array(COATS[coat]), .21, 0.
        self.tone = OAK*np.exp(rng.normal(0., .13))*(1.+rng.normal(0., .05)*np.array([1., 0., -1.]))
        self.deep = depth(courses)-jetty*(storeys-1)
        self.jetty, self.tiles, self.smoke, self.rooms = jetty, [], None, []
        self.out = jetty*(storeys-1)
        bays = bays or max(1, int(round(wide/3.1)))
        self.posts = np.linspace(.11, wide-.11, bays+1)
        self.high = [ground]+[upper-.08*i for i in range(storeys-1)]
        self.sides, self.boards, self.doors = sides, [], []
        self.plinth()
        z = .22
        for i, high in enumerate(self.high):
            front = -jetty*i
            if i == 0 and stone_foot:
                self.masonry(high, parts)
            else:
                rows = parts[i] if parts else self.openings(i, high, shops, trade)
                self.doors += [.5*(p['a']+p['b']) for p in rows if p['type'] == 'door']
                f = Face(self, (0., front, z), X, -Y, wide, high, fine)
                f.frame(self.posts, rows, every if i else every*1.15, brace if i else None)
                self.flanks(front, z, high, i)
            if i+1 < storeys:
                self.jet(front, z+high)
            z += high
        self.eaves = z
        self.roof(ends, louvre)
        if fine:
            weather.soil(self.mesh, rng)
        self.lean(rng.normal(0., .0028), rng.normal(0., .002))

    def waves(self, p):
        """How far hand laid plaster stands out or sinks in at a point."""
        q = p+self.shift
        return .017*(weather.noise(q, .62, 71)-.5)+.007*(weather.noise(q, .21, 72)-.5)

    def oak(self, k):
        return kit.paint(self.tone, self.rng, k, .10, .012)

    def plinth(self):
        rng = self.rng
        w, d = self.wide, self.deep
        for o, u, n, length in (((0., -.05, -1.1), X, -Y, w), ((w, -.05, -1.1), Y, X, d),
                                ((w, d, -1.1), -X, Y, w), ((0., d, -1.1), -Y, -X, d)):
            if n is not X and n is not Y and not (np.array_equal(n, -Y) or self.fine):
                continue
            stone.wall(self.mesh, o, u, n, length, 1.32, rng, start=.45, course=(.16, .26),
                       block=(.2, .5), tone=stone.LIME*.8, spread=.13, foul=.3)
        kit.flat(self.mesh, [[0., -.05, .22], [w, -.05, .22], [w, .1, .22], [0., .1, .22]],
                 stone.LIME*.7, 'lime_mortar')
        kit.flat(self.mesh, [[0., 0., .1], [w, 0., .1], [w, d, .1], [0., d, .1]], [.14, .11, .08],
                 'earth')

    def openings(self, storey, high, shops, trade):
        """One thing to each bay: a door and shops below, windows above."""
        rng, out = self.layout, []
        bays = list(zip(self.posts[:-1], self.posts[1:]))
        door = rng.integers(len(bays))
        for i, (a, b) in enumerate(bays):
            a, b = a+.12, b-.12
            wide = b-a
            if storey == 0:
                if i == door:
                    side = rng.random() < .5
                    d = min(.98, wide-.1)
                    l = a+.05 if side else b-.05-d
                    out.append(dict(type='door', a=l, b=l+d, lo=0., hi=1.92))
                    rest = (l+d+.12, b) if side else (a, l-.12)
                    if rest[1]-rest[0] > .75:
                        l, r = rest
                        r = min(r, l+1.2) if side else r
                        l = l if side else max(l, r-1.2)
                        out.append(dict(type='window', a=l, b=r, lo=1.0, hi=1.85,
                                        shut=rng.choice(['closed', 'inside', 'open'])))
                elif trade and wide > 1.3:
                    out.append(dict(type='shop', a=a+.05, b=b-.05, lo=.86, hi=2.02,
                                    open=rng.random() < shops))
                elif wide > .9:
                    mid = .5*(a+b)
                    out.append(dict(type='window', a=mid-.5, b=mid+.5, lo=1.0, hi=1.85,
                                    shut=rng.choice(['closed', 'inside'])))
            elif wide > .9 and rng.random() < .82:
                mid = .5*(a+b)+rng.uniform(-.15, .15)
                half = rng.uniform(.42, min(.72, .5*wide-.2))
                out.append(dict(type='window', a=mid-half, b=mid+half, lo=.82, hi=high-.52,
                                shut=rng.choice(['closed', 'inside', 'open', 'inside', 'none'])))
        return out

    def masonry(self, high, parts):
        rng, w = self.rng, self.wide
        d = 1.0+self.layout.random()*(w-2.4)
        holes = [Opening(d+.5, -.2, .5, 1.45, 1.35, .2, .3, 'dark')]
        for s in (d-1.4, d+2.4):
            if .6 < s < w-.6:
                holes.append(Opening(s, .95, .34, 1.45, 2., .16, .3, 'dark'))
        stone.pierced(self.mesh, (0., -.03, .22), X, -Y, w, high, rng, holes)
        face = Face(self, (0., -.03, .22), X, -Y, w, high)
        face.planks(d, d+1., -.18, 1.45+.75, -.29)
        for x, u, n in ((0., -Y, -X), (w, Y, X)):
            o = (x, self.deep if n[0] < 0 else 0., .22)
            stone.wall(self.mesh, o, u, n, self.deep, high, rng)
        stone.wall(self.mesh, (w, self.deep, .22), -X, Y, w, high, rng)

    def flanks(self, front, z, high, storey):
        """The end walls and the back, plainer than the front."""
        w, d = self.wide, self.deep
        length = d-front
        n = max(2, int(round(length/2.6)))
        line = np.linspace(.11, length-.11, n+1)
        for k, (o, u, out) in enumerate((((0., d, z), -Y, -X), ((w, front, z), Y, X))):
            f = Face(self, o, u, out, length, high, self.fine and self.sides[k])
            parts = []
            if self.sides[k] and length > 4. and storey:
                parts = [dict(type='window', a=.5*length-.5, b=.5*length+.5, lo=.85, hi=high-.55,
                              shut='inside')]
            f.frame(line, parts, .72 if self.sides[k] else 1.3, 'down' if storey else None)
        f = Face(self, (w, d, z), -X, Y, w, high, False)
        mid = .5*w
        parts = [dict(type='window', a=mid-.45, b=mid+.45, lo=.9, hi=high-.55, shut='closed')]
        f.frame(self.posts, [] if self.within else parts, 1., None)

    def jet(self, front, z):
        """Joist ends carry the upper storey out over the street."""
        rng, w, j = self.rng, self.wide, self.jetty
        if j < .05:
            return
        if self.fine:
            x = np.linspace(.2, w-.2, max(2, int(round((w-.4)/.42))+1))
            x = x+rng.normal(0., .012, len(x))
            k = len(x)
            a = np.stack([x, np.full(k, front+.6), np.full(k, z-.075)], 1)
            drop = z-.075+rng.normal(0., .006, k)
            b = np.stack([x+rng.normal(0., .012, k), front-j-.035+rng.normal(0., .014, k), drop], 1)
            kit.beams(self.mesh, a, b, .15*rng.uniform(.84, 1.14, k), .125*rng.uniform(.9, 1.08, k), self.oak(k),
                      rng, cuts=3, edge=.014, hewn=.006)
            line = self.posts
            k = len(line)
            a = np.stack([line, np.full(k, front-.02), np.full(k, z-.62)], 1)
            b = np.stack([line, np.full(k, front-j+.03), np.full(k, z-.14)], 1)
            kit.beams(self.mesh, a, b, .15*rng.uniform(.9, 1.1, k), .16, self.oak(k), rng, up=X, cuts=6,
                      bow=np.tile([[0., .075, -.03]], (k, 1)), hewn=.005)
        kit.flat(self.mesh, [[0., front+.05, z-.012], [0., front-j, z-.012], [w, front-j, z-.012],
                             [w, front+.05, z-.012]][::-1], OAK*.8, 'timber')
        kit.flat(self.mesh, [[0., front-j, z-.01], [w, front-j, z-.01], [w, self.deep, z-.01],
                             [0., self.deep, z-.01]], OAK*.8, 'timber')

    def roof(self, ends, louvre):
        rng, w = self.rng, self.wide
        front, back = -self.out, self.deep
        run = self.courses*GAUGE*np.cos(PITCH)
        t = np.tan(PITCH)
        low = self.eaves-EAVE*t+.17
        self.ridge = low+run*t
        mid = .5*(front+back)
        over = .07
        for y0, s in ((front-EAVE, 1.), (back+EAVE, -1.)):
            q = np.array([[-over, y0, low], [w+over, y0, low], [w+over, mid, self.ridge],
                          [-over, mid, self.ridge]])
            if s < 0.:
                q = q[::-1]
            kit.flat(self.mesh, q-UP*.012, [.16, .12, .085], 'timber')
            kit.flat(self.mesh, q[::-1]-UP*.06, OAK*(.22 if self.within else .85), 'timber', uv=None)
            edge = np.array([[-over, y0, low-.06], [w+over, y0, low-.06], [w+over, y0, low-.012],
                             [-over, y0, low-.012]])
            kit.flat(self.mesh, edge if s > 0. else edge[::-1], OAK, 'timber')
            if self.fine:
                k = max(2, int(round(w/.46))+1)
                x = np.linspace(.12, w-.12, k)
                a = np.stack([x, np.full(k, y0+s*.03), np.full(k, low-.125)], 1)
                b = a+np.array([0., s*.75, .75*t])
                a[:, 1] += rng.normal(0., .008, k)
                kit.beams(self.mesh, a, b, .095*rng.uniform(.85, 1.15, k), .115, self.oak(k), rng, up=X, cuts=1,
                          hewn=.004)
            x = -over
            left = w+2*over
            for count in (6, 3, 1):
                size = count*TILE
                while left > size-.03:
                    self.tiles.append((count, self.courses, x if s > 0. else x+size, y0, low,
                                       0. if s > 0. else np.pi))
                    x += size
                    left -= size
        crest(self.mesh, -over, w+over, mid, self.ridge, rng)
        for side, x, n in ((0, 0., -X), (1, w, X)):
            if ends[side]:
                self.gable(x, n, front, back, low, run, t)
        if louvre:
            self.vent(mid)

    def gable(self, x, n, front, back, low, run, t):
        rng = self.rng
        mid = .5*(front+back)
        half = .5*(back-front)
        peak = self.eaves+half*t
        u = Y if n[0] > 0. else -Y
        o = np.array([x, mid, self.eaves])
        tri = np.array([o-u*half, o+u*half, o+UP*(peak-self.eaves)])-n*.026
        kit.flat(self.mesh, tri, self.coat*.97, 'render')
        rise = peak-self.eaves
        deep = .5*.15
        lines = [((-half, .05), (0., rise-.03), .17), ((half, .05), (0., rise-.03), .17),
                 ((-half*.5, rise*.5), (half*.5, rise*.5), .16), ((0., .02), (0., rise*.5), .18)]
        if self.fine:
            for s in np.arange(.62, half-.3, .62):
                h = min(rise*.5, rise*(1.-s/half)-.05)
                for d in (-1., 1.):
                    lines.append(((d*s, .0), (d*s, h), .12))
            for d in (-1., 1.):
                lines.append(((0., rise*.18), (d*half*.3, rise*.48), .11))
        a = np.array([o+u*p[0]+UP*p[1]-n*deep for p, _, _ in lines])
        b = np.array([o+u*q[0]+UP*q[1]-n*deep for _, q, _ in lines])
        kit.beams(self.mesh, a, b, np.array([g for _, _, g in lines]), .15, self.oak(len(lines)),
                  rng, up=n, cuts=9 if self.fine else 1, caps=False, hewn=.0055 if self.fine else 0.,
                  checks=1.4 if self.fine else 0.)
        for s in (-1., 1.):
            a = np.array([[x+n[0]*.075, mid+s*run, low-.035]])
            b = np.array([[x+n[0]*.075, mid, self.ridge-.035]])
            kit.beams(self.mesh, a, b, .15, .028, self.oak(1), rng, up=n, cuts=9, hewn=.004)

    def vent(self, mid):
        """A smoke louvre astride the ridge. Hearths had no chimneys here."""
        rng = self.rng
        # right over a strip of tiles, which then has the soot of it
        strip = 6*TILE
        k = int((self.wide*rng.uniform(.3, .7)+.07)/strip)
        x, z = -.07+(k+.5)*strip, self.ridge-.35
        size, high = .42, 1.0
        self.smoke = (x, mid, z+.8)
        self.tiles = [(*t[:5], t[5], abs(t[2]+(.5 if t[5] == 0. else -.5)*t[0]*TILE-x) < .3)
                      for t in self.tiles]
        sooty = lambda: self.oak(1)*[.40, .36, .33]*rng.uniform(.7, 1.3)
        for dx in (-1., 1.):
            for dy in (-1., 1.):
                p = np.array([x+dx*size, mid+dy*size*.8, z])
                kit.beams(self.mesh, [p], [p+UP*high], .09, .09, self.oak(1), rng, cuts=1)
        for i in range(4):
            h = z+.42+i*.14
            for d in (-1., 1.):
                c = np.array([[x, mid+d*size*.86, h]])
                tilt = np.array([0., d*.6, -.8])
                kit.boxes(self.mesh, c, [size, .075, .009], sooty(), rng,
                          np.stack([X, tilt, np.cross(X, tilt)], 1), .003, 'timber', lay=0)
                c = np.array([[x+d*size, mid, h]])
                tilt = np.array([d*.6, 0., -.8])
                kit.boxes(self.mesh, c, [size*.86, .075, .009], sooty(), rng,
                          np.stack([Y, tilt, np.cross(Y, tilt)], 1), .003, 'timber', lay=0)
        top = z+high
        for d in (-1., 1.):
            for i in range(5):
                a = np.array([[x-size-.1, mid+d*(.55-i*.11), top+.02+i*.095]])
                kit.beams(self.mesh, a, a+X*(2*size+.2), .15, .02, self.oak(1), rng,
                          up=kit.unit(np.array([0., d*.65, .76])), cuts=1)

    def lean(self, dx, dy):
        v, _ = self.mesh.arrays()
        z = np.maximum(v[:, 2]-.2, 0.)
        v[:, 0] += dx*z
        v[:, 1] += dy*z
        self.tiles = [(c, n, x+dx*(low+2.-.2), y+dy*(low+2.-.2), low, *more)
                      for c, n, x, y, low, *more in self.tiles]
        if self.smoke:
            x, y, z = self.smoke
            self.smoke = (x+dx*(z-.2), y+dy*(z-.2), z)


TILE = .163
FIRED = np.array([.325, .134, .067])


def wall_of_a_room(tall):
    """The far wall of a room that a window looks into, seen from -y, two
    metres wide. After dark some of them are lit, see lamplight in the shaders."""
    mesh = kit.Mesh()
    kit.flat(mesh, [[-1., 0., -tall], [1., 0., -tall], [1., 0., tall], [-1., 0., tall]], [.29, .26, .205])
    return mesh


def crest(mesh, a, b, y, z, rng, tone=1.):
    """Bent ridge tiles along x, a foot long, on a bed of mortar that shows at
    their joints and squeezes out below them."""
    k = max(2, int(round((b-a)/.335)))
    cut = np.linspace(a, b, k+1)
    side = np.array([-.118, -.088, -.046, 0., .046, .088, .118])
    drop = np.array([.137, .078, .024, 0., .024, .078, .137])*np.tan(PITCH)/1.19
    bend = np.arctan(np.gradient(drop, side))
    n = np.stack([0.*bend, np.sin(bend), np.cos(bend)], 1)

    def shell(x0, x1, grow, up, rgb, kind, rough):
        m = len(x0)
        p = np.zeros((m, 2, 7, 3))
        p[..., 0] = np.stack([x0, x1], 1)[..., None]
        p[..., 1] = y+side*grow[:, None, None]+rng.normal(0., .004, (m, 2, 1))
        p[..., 2] = z+.052+up[..., None]-drop*grow[:, None, None]
        q = np.arange(6)
        quad = np.concatenate([np.stack([q, q+7, q+8], 1), np.stack([q, q+8, q+1], 1)])
        mesh.add(p.reshape(m, 14, 3), np.broadcast_to(np.concatenate([n, n]), (m, 14, 3)),
                 np.stack([p[..., 0], np.broadcast_to(side*1.4, p.shape[:3])], -1).reshape(m, 14, 2)+rng.uniform(0., 3., (m, 1, 2)),
                 np.broadcast_to(rgb[:, None], (m, 14, 3)), kind, quad[None]+np.arange(m)[:, None, None]*14, rough)
        return p

    up = rng.normal(0., .0045, (k, 2))
    fired = kit.paint(FIRED*tone, rng, k, .17, .07)
    p = shell(cut[:-1]+.004, cut[1:]-.004, np.ones(k), up, fired, 'clay', .9)
    for e, sign in ((0, -1.), (1, 1.)):
        rim = np.concatenate([p[:, e], p[:, e]-n*.017], 1)
        q = np.arange(6)
        quad = np.concatenate([np.stack([q, q+1, q+8], 1), np.stack([q, q+8, q+7], 1)])
        quad = quad if sign < 0. else quad[:, ::-1]
        mesh.add(rim, np.broadcast_to([sign, 0., 0.], rim.shape), rim[..., :2], np.broadcast_to(fired[:, None]*.8, rim.shape),
                 'clay', quad[None]+np.arange(k)[:, None, None]*14, .95)
    lime = kit.paint([.33, .30, .25], rng, k+1, .16, .03)
    x = cut+rng.normal(0., .003, k+1)
    shell(x-.012, x+.012, np.full(k+1, .965)+rng.normal(0., .012, k+1), np.full((k+1, 2), -.004), lime, 'lime_mortar', .95)
    for s in (-1., 1.):
        q = np.linspace(a, b, 3*k+1)
        lip = .013+np.abs(rng.normal(0., .010, len(q)))
        inner = np.stack([q, np.full(len(q), y+s*.108), np.full(len(q), z+.052-drop[0]+.012)], 1)
        outer = np.stack([q, y+s*(.118+lip), z+.046-drop[0]-lip*np.tan(PITCH)], 1)
        i = np.arange(3*k)
        m = len(q)
        quad = np.concatenate([np.stack([i, i+m, i+m+1], 1), np.stack([i, i+m+1, i+1], 1)])
        mesh.add(np.concatenate([inner, outer]), np.broadcast_to(kit.unit(np.array([0., s*.6, .8])), (2*m, 3)),
                 np.concatenate([inner, outer])[:, :2], np.array([.30, .27, .225])*np.exp(rng.normal(0., .10, (2*m, 1))),
                 'lime_mortar', quad if s < 0. else quad[:, ::-1], .95)


def tiling(count, courses, rng, old=0., brown=False, sooty=False):
    """A strip of plain clay tiles laid to a gauge, on its slope. sooty ones lie
    below a smoke louvre."""
    mesh = kit.Mesh()
    long, thick = .267, .0155
    c, s = np.cos(PITCH), np.sin(PITCH)
    slope, normal = np.array([0., c, s]), np.array([0., -s, c])
    i, j = np.meshgrid(np.arange(count), np.arange(courses), indexing='ij')
    i, j = i.ravel(), j.ravel()
    k = len(i)
    shift = np.where(j % 2, .5*TILE, 0.)
    x = i*TILE+shift
    wide = np.full(k, TILE-.004)
    cut = x+wide > count*TILE
    d = j*GAUGE
    seen = GAUGE+.035
    a = rng.normal(0., .0046, k)
    slipped = rng.random(k) < .012
    a[slipped] -= rng.uniform(.012, .035, slipped.sum())
    yaw = rng.normal(0., .013, k)
    lift = thick*2.4+np.abs(rng.normal(0., .0046, k))
    tone = kit.paint(FIRED*[.80, .92, .98] if brown else FIRED, rng, k, .22, .12)
    bleak = np.clip(old+rng.normal(0., .16, k), 0., .8)[:, None]
    tone = tone*(1.-bleak)+bleak*np.array([.170, .138, .098])
    flame = rng.random(k) < .05
    tone[flame] = tone[flame]*[.55, .5, .55]
    if sooty:
        below = (courses*GAUGE-d)/(.55+.5*rng.random(k))
        off = (x+.5*TILE-.5*count*TILE)/.33
        w = np.clip(.86*np.exp(-below*below-off*off)+rng.normal(0., .05, k), 0., .9)[:, None]
        tone = tone+w*(weather.SOOT-tone)
    pieces = [(x, wide)]
    if cut.any():
        w = count*TILE-x[cut]
        pieces = [(x, np.where(cut, count*TILE-x, wide))]
        extra = (np.zeros(cut.sum()), TILE-.004-w, np.where(cut)[0])
    for (x0, w), ids in [(pieces[0], np.arange(k))]+([((extra[0], extra[1]), extra[2])]
                                                     if cut.any() else []):
        m = len(ids)
        lo = d[ids]-.01+a[ids]
        up = np.stack([np.zeros(m), np.zeros(m), np.zeros(m)], 1)
        camber = rng.normal(.0036, .0019, m)
        cols = []
        for f, h in ((0., 0.), (.5, 1.), (1., 0.)):
            px = x0+f*w
            for q, e in ((lo, lift[ids]), (lo+seen, lift[ids]-thick*seen/GAUGE*.98)):
                p = up.copy()
                p[:, 0] = px-yaw[ids]*(q-lo)
                p = p+(q+yaw[ids]*(px-x0))[:, None]*slope+(e+h*camber)[:, None]*normal
                cols.append(p)
        lip = [cols[t]-normal*thick for t in (0, 2, 4)]
        top = np.stack(cols, 1)
        bend = 4.*camber/w
        n = np.stack([kit.unit(normal+f*bend[:, None]*np.array([1., 0., 0.]))
                      for f in (-1., -1., 0., 0., 1., 1.)], 1)
        uv = np.stack([np.stack([x0+f*w, lo+g*seen], 1) for f in (0., .5, 1.) for g in (0., 1.)], 1)
        uv = uv+rng.uniform(0., 2., (m, 1, 2))
        t = np.array([[0, 2, 3], [0, 3, 1], [2, 4, 5], [2, 5, 3]])
        col = np.broadcast_to(tone[ids][:, None], top.shape)
        # dirt and shade gather under the lip of the next course
        lap = np.array([1.08, .46, 1.08, .46, 1.08, .46])[None, :, None]*np.exp(rng.normal(0., .06, (m, 6, 1)))
        mesh.add(top, n, uv, col*lap, 'clay', t[None]+np.arange(m)[:, None, None]*6, .9)
        front = np.stack([lip[0], lip[1], lip[2], cols[0], cols[2], cols[4]], 1)
        t = np.array([[0, 1, 4], [0, 4, 3], [1, 2, 5], [1, 5, 4]])
        mesh.add(front, np.broadcast_to(-slope, front.shape), uv, col*.92, 'clay',
                 t[None]+np.arange(m)[:, None, None]*6, .9)
        side = np.stack([cols[0], cols[1], cols[1]-normal*thick, lip[0]], 1)
        mesh.add(side, np.broadcast_to([-1., 0., 0.], side.shape), uv[:, :4], col[:, :4]*.9, 'clay',
                 np.array([[0, 1, 2], [0, 2, 3]])[None]+np.arange(m)[:, None, None]*4, .9)
    return mesh
