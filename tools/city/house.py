"""Timber framed town houses of the fourteenth century, eaves to the street.

Local axes: x runs along the front to the right of somebody looking at it,
the street lies at negative y, z is up from the threshold."""
from itertools import product

import numpy as np

import front as fronts
import kit
import roof
import stone
import weather
import within
from floor import FINER
from kit import OAK, UP
from roof import GAUGE, PITCH, TILE
from stone import Opening

EAVE = .30
COATS = {'white': (.70, .66, .565), 'buff': (.585, .485, .345), 'ochre': (.53, .375, .195),
         'daub': (.43, .345, .245), 'rose': (.50, .315, .225)}
DARK = np.array([.022, .019, .016])
SCRUBBED = np.array([.39, .325, .24])    # a counter that is washed every evening
X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])


# Each drawing is the same whichever way one walks round the corner.
TRUSSES = ('crown', 'fork', 'king', 'raking', 'pair', 'pale', 'board', 'fan', 'collar', 'plain')
UPPER = ('light', 'twin', 'shutter', 'blind', 'rail', 'arch', 'pair', 'wide', 'stud', 'brace')
LOWER = ('stud', 'rail', 'arch', 'brace', 'plank', 'mend', 'rubble', 'blind')


class Ends:
    """Keep a different drawing for each end, even on the stock of fronts.
    A copy already has to stand well away from others of the same stock."""
    def __init__(self):
        self.left, self.near = {}, []

    def draw(self, rng, floors, stone, here=None):
        key = floors, stone
        if key not in self.left:
            self.left[key] = list(product(TRUSSES, UPPER if floors > 1 else ('',),
                                          ('stone',) if stone else LOWER))
        pool = self.left[key]
        pair = []
        for side in range(2):
            # The whole end differs. Give the nearest ends different roofs too.
            near = [p for q, p in self.near if here is not None and np.hypot(*(here-q)) < 22.]
            recent = pair+near[::-1]
            best = max(rng.permutation(len(pool))[:48], key=lambda i:
                       sum((2*(pool[i][0] != p[0])+(pool[i][1] != p[1]))/(1+j)
                           for j, p in enumerate(recent)))
            pair.append(pool.pop(best))
        if here is not None:
            self.near.extend((here, p) for p in pair)
        return pair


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

    def beam(self, s0, z0, s1, z1, wide, deep=.18, proud=0., bow=None, cuts=3, taper=1., fresh=False):
        """Timbers in the plane of the wall. wide is seen from the front."""
        h = self.h
        a, b = np.atleast_2d(self.at(s0, z0, proud-.5*deep)), np.atleast_2d(
            self.at(s1, z1, proud-.5*deep))
        if not len(a):
            return
        if self.fine:
            cuts = max(cuts, int(np.ceil(np.linalg.norm(b-a, axis=1).max()/.42)))
        span = b-a
        width = wide*h.hand.uniform(.82, 1.17, len(a))
        if bow is None:
            # Keep the arrises of a rebate, but let the bole wander between joints.
            swing = h.hand.uniform(-.025, .025, len(a))*np.minimum(1., np.linalg.norm(span, axis=1)/2.)
            bow = kit.unit(np.cross(self.n, span))*swing[:, None]
        oak = h.oak(len(a)) if not fresh else kit.paint([.262, .196, .134], h.hand, len(a))
        kit.beams(h.mesh, a, b, width, deep, oak, h.rng, up=self.n, bow=bow, cuts=cuts,
                  caps=self.fine, taper=taper, wander=.002 if self.fine else .0,
                  edge=.014, hewn=.007 if self.fine else 0., checks=1.8 if self.fine else 0.)

    def panel(self, a, b, lo, hi, coat=None):
        """Plaster between two timbers, from centre to centre."""
        h = self.h
        a, b, lo, hi = (np.atleast_1d(np.asarray(q, float)) for q in (a, b, lo, hi))
        ok = (b-a > .02) & (hi-lo > .02)
        if not ok.any():
            return
        a, b, lo, hi = a[ok], b[ok], lo[ok], hi[ok]
        tone = kit.paint(h.coat if coat is None else coat, h.rng, len(a), .065, .018)
        if coat is None:
            patch = h.hand.random(len(a))
            tone[patch < .065] = COATS['daub']
            tone[patch > .92] = .6*h.coat+.4*np.array(COATS['white'])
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
                   kit.paint(h.coat*[.74, .70, .64], h.rng, len(a), .04, .012), h.rng, h.waves, size=.13 if h.within else .27)

    def pegs(self, s, z):
        h = self.h
        # Nobody looks for them on the wall towards the yard.
        if not self.fine or not len(np.atleast_1d(s)) or self.n[1] > .5:
            return
        s = np.atleast_1d(s)
        few = len(s)
        out = h.rng.uniform(.010, .030, few)
        kit.rods(h.mesh, self.at(s, z, -.01), self.at(s+h.rng.normal(0., .003, few), z, out),
                 h.rng.uniform(.010, .0145, few), h.oak(few)*1.12, 'timber', 6, blind=True)

    def frame(self, posts, parts=(), every=.62, brace='down', sill=.2, plate=.2, pattern=None):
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
        # A dark bed behind the joints closes the shrinkage gaps. Stop at
        # the door jambs, and keep the upper one clear of the window heads.
        for l, r, z in [(a, b, 0.) for a, b in runs]+[(0., self.length, self.high-.15)]:
            if r-l > .02:
                kit.flat(h.mesh, self.at([l, r, r, l], z+np.array([-.025, -.025, .175, .175]), -.095),
                         h.tone*.52, 'timber')
        posts = np.asarray(posts, float)
        self.beam(posts, np.full(len(posts), sill-.055), posts, np.full(len(posts), top+.055), h.post, .24,
                  .006, taper=1.14)
        lines = [(p, True) for p in posts]
        for a, b in zip(posts[:-1], posts[1:]):
            taken = [(p['a'], p['b']) for p in parts if p['a'] < b and p['b'] > a]
            count = max(1, int(round((b-a)/every)))
            for q in a+(b-a)*np.arange(1, count)/count:
                if not any(l-.12 < q < r+.12 for l, r in taken):
                    lines.append((q+rng.uniform(-.052, .052), False))
        for p in parts:
            lines += [(p['a'], False), (p['b'], False)]
        lines.sort()
        studs = np.array([q for q, post in lines if not post])
        if len(studs):
            low = np.array([0. if any(abs(q-p['a']) < 1e-6 or abs(q-p['b']) < 1e-6 for p in parts
                                      if p['lo'] <= sill+.05) else sill-.065 for q in studs])
            self.beam(studs, low, studs, np.full(len(studs), top+.065), .13, .16, 0.)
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
            if pattern in ('plank', 'rubble'):
                z = .93
                cells = [(a, b, z, hi) for a, b, lo, hi in cells]
                self.beam(posts[0], z, posts[-1], z, .15, .18, .009)
                if pattern == 'rubble':
                    stone.wall(h.mesh, self.at(.09, sill-.035, -.045), self.u, self.n, self.length-.18,
                               z-sill+.06, rng, course=(.14, .22), block=(.22, .49), spread=.19)
                else:
                    self.planks(.09, self.length-.09, sill-.02, z, -.052, wide=.235)
                    kit.flat(h.mesh, [self.at(q, t, -.085) for q, t in
                                      ((.09, .1), (self.length-.09, .1), (self.length-.09, z), (.09, z))],
                             DARK, 'timber')
            self.panel(*np.array(cells).T)
            if h.within or h.opened:
                self.lining(*np.array(cells).T)
        if pattern in ('rail', 'pair', 'mend'):
            z = .88 if pattern == 'pair' else .46*self.high
            self.beam(posts[0], z, posts[-1], z, .142, .155, .003)
            if pattern == 'mend':
                # One failing bay shored with a new short post and a pegged scarf.
                s = .5*(posts[0]+posts[1])
                self.beam(s, sill-.04, s, z+.02, .17, .16, .021, fresh=True)
                self.beam(s-.55, .52*sill, s+.42, .52*sill, .14, .048, .045, fresh=True)
                self.pegs(np.array([s-.45, s-.25, s+.28]), .5*sill)
        if brace and (self.fine or pattern):
            self.braces(posts, parts, brace, sill, top)
        for p in parts:
            getattr(self, p['type'])(p, sill, top)

    def braces(self, posts, parts, brace, sill, top):
        h, rise = self.h, top-sill
        a, b, bow = [], [], []
        for i, s in enumerate(posts):
            for d in (-1., 1.):
                if (i == 0 and d < 0.) or (i == len(posts)-1 and d > 0.):
                    continue
                other = posts[i+int(d)]
                room = abs(other-s)*.5
                for p in parts:
                    l, r = (p['a'], p['b']) if d > 0 else (p['b'], p['a'])
                    if (r-s)*d > 0.:
                        room = min(room, (l-s)*d-.11)
                reach = min(room-.06, rise*h.hand.uniform(.58, .83))
                if reach < .51:
                    continue
                for up in (False, True):
                    if brace not in ('both', 'up' if up else 'down'):
                        continue
                    sweep = h.hand.uniform(.41, .48) if brace == 'both' else h.hand.uniform(.60, .83)
                    t = -1. if up else 1.
                    end = top if up else sill
                    a.append((s+d*.025, end+t*sweep*rise))
                    b.append((s+d*reach, end-t*.045))
                    curve = h.hand.uniform(.04, .115)*min(1., reach)
                    bow.append(-curve*(self.u*d+UP*t*.64))
        if a:
            a, b = np.array(a), np.array(b)
            self.beam(a[:, 0], a[:, 1], b[:, 0], b[:, 1], .185, .115, .012, np.array(bow), 6)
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
        if h.opened:
            # its leaf turns, so it comes as a piece of its own, see doors.py
            h.leaves.append(dict(at=self.at(a, 0., -.085), along=self.u, out=self.n, wide=b-a, high=hi, yard=bool(p.get('yard'))))
            # a strip on the posts and one below the lintel, against which it falls to
            self.beam(np.array([a+.012, b-.012]), np.array([.02, .02]), np.array([a+.012, b-.012]), np.array([hi, hi]), .055, .030, -.034, cuts=2)
            self.beam(a, hi-.045, b, hi-.045, .13, .030, -.034, cuts=3)
            return
        self.planks(a, b, lo, hi, -.085)
        # Close the drying joints against the daylight of the opposite wall.
        kit.flat(h.mesh, self.at([p['a'], p['b'], p['b'], p['a']], [0., 0., hi, hi], -.122), DARK, 'timber')
        s = np.array([a+.01, a+.01])
        z = np.array([lo+.32, hi-.34])
        axes = np.stack([self.u, self.n, UP], 1)
        kit.boxes(h.mesh, self.at(s+.32, z, -.067), [.32, .004, .022], [.075, .068, .06], h.rng, axes,
                  .002, 'iron', .6)
        q = self.at(b-.1, lo+.98, -.05)
        ring = np.linspace(0., 2*np.pi, 15)
        loop = q+.036*(np.cos(ring)[:, None]*self.u+(np.sin(ring)[:, None]-1.)*UP)+self.n*.008
        kit.rods(h.mesh, [q-.045*self.n], [q+.018*self.n], .009, [.07, .064, .058], 'iron', 7)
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
            kit.beams(h.mesh, self.at(s, np.full(len(s), lo-.04), -.07),
                      self.at(s, np.full(len(s), hi+.04), -.07), .042, .042, h.oak(len(s)), rng,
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
        if not h.opened:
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
            kit.flat(h.mesh, self.at([a, b, b, a], [lo, lo, hi, hi], -.084), h.tone*.8 if h.opened else DARK, 'timber')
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
        self.shelf(l, r, lo-.02, tilt, cut, .028, SCRUBBED)
        for s in (l+.12, r-.12):
            kit.beams(h.mesh, [self.at(s, lo-.62, -.052)], [self.at(s, lo-.035, .03+drop*.8)], .05, .06,
                      h.oak(1), rng, up=self.u, cuts=2)
        rise = kit.unit(self.n+UP*rng.uniform(.1, .28))
        cut = np.linspace(0., drop, count+1)
        self.shelf(l, r, hi+.01, rise, cut, .026, h.tone)
        for s in (l+.05, r-.05):
            kit.rods(h.mesh, [self.at(a+.04 if s < .5*(l+r) else b-.04, lo+.35, -.02)], [self.at(s, hi, .03)+rise*drop*.92], .013,
                     OAK, 'timber')
        # its room and its goods come with the trade, see shops.py
        h.shops.append(dict(a=a, b=b, lo=lo, hi=hi, drop=drop))

    def shelf(self, l, r, z, way, cut, thick, rgb):
        """Boards side by side along the front, on a slope that goes outwards."""
        h, count = self.h, len(cut)-1
        mid = .5*(cut[1:]+cut[:-1])
        a = self.at(np.full(count, l), z, .03)+mid[:, None]*way
        b = self.at(np.full(count, r), z, .03)+mid[:, None]*way
        end = h.rng.normal(0., .008, (2, count, 1))*self.u
        kit.beams(h.mesh, a+end[0], b+end[1], np.diff(cut)-h.rng.uniform(.003, .008, count), thick,
                  kit.paint(rgb, h.rng, count, .10, .012), h.rng, up=np.cross(self.u, way), cuts=5, edge=.004, wander=.002,
                  hewn=.003, checks=1.)


class House:
    within = False               # whether one can go in and see the walls from there
    opened = False               # the same for the storey that is being framed

    def __init__(self, wide, rng, storeys=2, courses=56, coat='white', jetty=.5, ground=2.5,
                 upper=2.35, bays=None, brace='down', every=.62, shops=.6, trade=True, fine=True,
                 stone_foot=False, ends=(True, True), louvre=False, sides=(False, False),
                 parts=None, posts=None, look=roof.Look(1), ends_book=None, here=None, enter=False):
        # What is where stays the same when only the look changes.
        self.layout, self.rng = (np.random.default_rng(int(rng.integers(2**62))) for _ in range(2))
        # A separate stream for the carpenter. Neither a peg nor a patch of
        # lime should decide where a door goes, or change the next house.
        self.hand = np.random.Generator(self.rng.bit_generator.jumped())
        self.patterns = (ends_book or Ends()).draw(self.hand, storeys, stone_foot, here)
        self.mesh, self.fine = kit.Mesh(not fine), fine
        rng = self.rng
        self.shift = rng.uniform(0., 90., 3)
        self.wide, self.storeys, self.courses = wide, storeys, courses
        self.coat, self.post, self.ground = np.array(COATS[coat]), .21, 0.
        silver = self.hand.uniform(.0, .86)
        self.tone = (1.-silver)*np.array([.19, .118, .069])+silver*np.array([.22, .202, .177])
        self.tone *= self.hand.uniform(.54, 1.08)
        self.coat *= self.hand.uniform(.82, 1.02)
        self.deep = depth(courses)-jetty*(storeys-1)
        self.jetty, self.tiles, self.smoke, self.rooms = jetty, [], None, []
        self.shines = None           # the back wall of a chamber, its middle and half its size
        self.out = jetty*(storeys-1)
        bays = bays or max(1, int(round(wide/3.1)))
        self.posts = np.linspace(.11, wide-.11, bays+1) if posts is None else np.asarray(posts, float)
        self.look = look
        self.high = [ground]+[upper-.08*i for i in range(storeys-1)] if np.isscalar(upper) else [ground, *upper]
        self.sides, self.boards, self.doors, self.shops, self.leaves = sides, [], [], [], []
        # its ground floor, if one can go in, see within.py
        self.plan = None
        if stone_foot:
            # A front of stone has a door and one or two windows of its own.
            parts = [self.pierced(), *parts[1:]] if parts else None
            self.stone_row = parts[0] if parts else self.pierced()
        if enter and parts and any(p['type'] == 'door' for p in parts[0]):
            own = np.random.Generator(self.hand.bit_generator.jumped(2))
            above = (jetty, parts[1], self.high[1]) if storeys > 1 else ()
            self.plan = within.Plan(own, wide, self.deep, parts[0], self.high[0], storeys, *above)
        self.plinth()
        z = .22
        for i, high in enumerate(self.high):
            front = -jetty*i
            if i == 0 and stone_foot:
                self.masonry(high)
            else:
                bays = list(zip(self.posts[:-1], self.posts[1:]))
                rows = parts[i] if parts else fronts.above(self.layout, bays, high) if i else fronts.below(
                    self.layout, bays, shops, trade)
                self.doors += [.5*(p['a']+p['b']) for p in rows if p['type'] == 'door']
                self.opened = i < 2 and self.plan is not None
                f = Face(self, (0., front, z), X, -Y, wide, high, fine)
                f.frame(self.posts, rows, every if i else every*1.15, brace if i else None)
                self.flanks(front, z, high, i)
                self.opened = False
            if i+1 < storeys:
                self.jet(front, z+high)
            z += high
        self.eaves = z
        self.roof(ends, louvre)
        if fine:
            weather.soil(self.mesh, rng)
            self.wash()
        if self.plan:
            within.build(self, self.plan)
        self.settle()
        tilt = (0., 0.) if self.within else self.hand.uniform([-.011, -.014], [.011, .014])
        self.lean(*tilt)

    def waves(self, p):
        """How far hand laid plaster stands out or sinks in at a point."""
        q = p+self.shift
        return .017*(weather.noise(q, .62, 71)-.5)+.007*(weather.noise(q, .21, 72)-.5)

    def solid(self):
        """Boxes that say where nobody sees or reaches through: the ground floor
        but for the rooms behind its open boards, the storeys over the street and
        the roof in steps."""
        w, d, eaves = self.wide, self.deep, self.eaves
        first = .22+self.high[0]
        out = self.plan.solid(self) if self.plan else [np.array([0., -.05, -1.1, w, d, first])]
        for p in self.shops if not self.plan else ():
            a, b = p['a']+.05, p['b']-.05
            out = shut(out, np.array([a, -.3, .22+p['lo'], b, .22, .22+p['hi']]))
            out = shut(out, np.array([max(p['a']-.10, .13), .22, .10, min(p['b']+.10, w-.13), min(1.7, d-.6), first-.08]))
        for i in range(2 if self.plan and self.storeys > 1 else 1, self.storeys):
            out.append(np.array([0., -self.jetty*i-.03, .22+sum(self.high[:i]), w, d, .22+sum(self.high[:i+1])]))
        front, steps = -self.out, 5
        half, mid = .5*(d-front), .5*(front+d)
        for k in range(steps):
            low, high = (eaves+(self.ridge-eaves)*q/steps for q in (k, k+1))
            reach = half*(1.-(k+.5)/steps)
            out.append(np.array([0., mid-reach, low, w, mid+reach, high]))
        return out

    def oak(self, k):
        return kit.paint(self.tone, self.rng, k, .10, .012)

    def plinth(self):
        rng = self.rng
        w, d = self.wide, self.deep
        for o, u, n, length in (((0., -.05, -1.1), X, -Y, w), ((w, -.05, -1.1), Y, X, d),
                                ((w, d, -1.1), -X, Y, w), ((0., d, -1.1), -Y, -X, d)):
            # One comes close to every side, also of a house that is built coarser.
            # Its fourth side has numbers of its own, so that nothing else changes.
            own = self.fine or n is X or n is Y or np.array_equal(n, -Y)
            stone.wall(self.mesh, o, u, n, length, 1.32, rng if own else np.random.default_rng(47), start=.45,
                       course=(.16, .26), block=(.2, .5), tone=stone.LIME*.8, spread=.13, foul=.3)
        kit.flat(self.mesh, [[0., -.05, .22], [w, -.05, .22], [w, .1, .22], [0., .1, .22]],
                 stone.LIME*.7, 'lime_mortar')
        if not self.plan:
            z = within.FLOOR
            kit.flat(self.mesh, [[0., 0., z], [w, 0., z], [w, d, z], [0., d, z]], [.14, .11, .08], 'loam', scale=FINER)

    def pierced(self):
        """What is in a front of stone, as fronts.below has it for one of timber."""
        w = self.wide
        d = 1.0+self.layout.random()*(w-2.4)
        out = [dict(type='door', a=d, b=d+1., lo=0., hi=1.90)]
        for s in (d-1.4, d+2.4):
            if .6 < s < w-.6:
                out.append(dict(type='window', a=s-.34, b=s+.34, lo=.95, hi=1.88, shut='none'))
        return sorted(out, key=lambda p: p['a'])

    def masonry(self, high):
        """The ground floor of a house of stone: a door under a lintel, pointed windows,
        and the same behind if one can go in."""
        rng, w = self.rng, self.wide
        holes = []
        for p in self.stone_row:
            mid, half = .5*(p['a']+p['b']), .5*(p['b']-p['a'])
            if p['type'] == 'door':
                holes.append(Opening(mid, -.2, half, p['hi'], None, .2, .20, None if self.plan else 'dark'))
            else:
                holes.append(Opening(mid, p['lo'], half, 1.45, 2., .16, .20, None if self.plan else 'dark'))
        stone.pierced(self.mesh, (0., -.03, .22), X, -Y, w, high, rng, holes)
        face = Face(self, (0., -.03, .22), X, -Y, w, high)
        door = next(p for p in self.stone_row if p['type'] == 'door')
        if self.plan:
            self.leaves.append(dict(at=face.at(door['a']+.02, 0., -.235), along=X, out=-Y, wide=door['b']-door['a']-.04, high=door['hi'], yard=False))
        else:
            face.planks(door['a'], door['b'], -.18, door['hi'], -.29)
        for x, u, n in ((0., -Y, -X), (w, Y, X)):
            o = (x, self.deep if n[0] < 0 else 0., .22)
            stone.wall(self.mesh, o, u, n, self.deep, high, rng)
        if not self.plan:
            stone.wall(self.mesh, (w, self.deep, .22), -X, Y, w, high, rng)
            return
        back, holes = Face(self, (w, self.deep, .22), -X, Y, w, high), []
        for p in self.plan.behind():
            holes.append(Opening(.5*(p['a']+p['b']), -.2 if p['type'] == 'door' else p['lo'], .5*(p['b']-p['a']), p['hi'], None, .14, .20))
            if p['type'] == 'door':
                self.leaves.append(dict(at=back.at(p['a']+.02, 0., -.235), along=-X, out=Y, wide=p['b']-p['a']-.04, high=p['hi'], yard=True))
        stone.pierced(self.mesh, (w, self.deep, .22), -X, Y, w, high, rng, holes)
        within.lined(self, self.plan, self.stone_row, self.plan.behind(), high)

    def flanks(self, front, z, high, storey):
        """The end walls and the back, plainer than the front."""
        w, d = self.wide, self.deep
        length = d-front
        for k, (o, u, out) in enumerate((((0., d, z), -Y, -X), ((w, front, z), Y, X))):
            fine = self.fine and self.sides[k]
            f = Face(self, o, u, out, length, high, fine)
            style = self.patterns[k][1 if storey else 2]
            parts, line = [], [.11, length-.11]
            if style in ('stud', 'rail', 'mend', 'pair', 'arch', 'rubble'):
                line.insert(1, length*self.hand.uniform(.45, .55))
            every = {'blind': 1.28, 'mend': 1.65, 'light': 1.46, 'brace': 1.3,
                     'arch': 1.16, 'stud': .69, 'wide': 1.8}.get(style, .94)
            brace = {'light': 'down', 'twin': 'up', 'brace': 'down', 'arch': 'up',
                     'wide': 'down', 'shutter': 'up', 'pair': 'down'}.get(style)
            if storey and style in ('light', 'twin', 'shutter', 'pair', 'wide'):
                centres = {'light': [.5], 'twin': [.43, .57], 'shutter': [.34],
                           'pair': [.24, .76], 'wide': [.56]}[style]
                span = {'twin': .11, 'pair': .15, 'wide': .26}.get(style, .17)
                for c in centres:
                    low = .99 if style in ('shutter', 'pair') else .78
                    parts.append(dict(type='window', a=length*(c-.5*span), b=length*(c+.5*span),
                                      lo=low, hi=high-.42, shut='closed' if style == 'shutter' or
                                      not self.sides[k] else 'inside'))
            f.frame(line, parts, every, brace, pattern=style)
        f = Face(self, (w, d, z), -X, Y, w, high, self.opened and not storey)
        mid = .5*w
        parts = [dict(type='window', a=mid-.45, b=mid+.45, lo=.9, hi=high-.55, shut='closed')]
        if self.opened and storey:
            # Only a chamber without another window has an open one here. Else its wall
            # is one that may shine after dark, see lived_in in build.py.
            parts[0]['shut'] = 'none' if self.plan.dark else 'closed'
            self.opened, others = self.plan.dark, len(self.rooms)
            f.frame(self.posts, parts, 1., None)
            del self.rooms[others:]
            if not self.plan.dark:
                self.shines = np.array([.5*w, d-.146, z+.5*high]), .5*w-.16, .5*high
            return
        if self.opened:
            # its own posts stand where the doors and the windows of the yard leave room
            parts = self.plan.behind()
            free = lambda q: not any(p['a']-.12 < q < p['b']+.12 for p in parts)
            f.frame([q for q in w-self.posts[::-1] if q in (w-self.posts[0], w-self.posts[-1]) or free(q)], parts, 1., None)
            return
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
            a = np.stack([line, np.full(k, front+.03), np.full(k, z-.62)], 1)
            b = np.stack([line, np.full(k, front-j+.03), np.full(k, z-.07)], 1)
            kit.beams(self.mesh, a, b, .15*rng.uniform(.9, 1.1, k), .16, self.oak(k), rng, up=X, cuts=6,
                      bow=np.tile([[0., .075, -.03]], (k, 1)), hewn=.005)
        # The underside has to follow the joists when they settle.
        cut = np.linspace(0., w, max(3, round(w/.39)))
        sheets = [(front-j, front+.05, z-.012, -1, cut), (front-j, self.deep, z-.01, 1, cut)]
        hole = self.plan and front == 0. and self.plan.stairs
        if hole:
            sheets[1:] = [(front-j, hole[1], z-.01, 1, cut)]+[
                (hole[1], self.deep, z-.01, 1, np.linspace(l, r, 4)) for l, r in ((0., hole[0]), (hole[2], w)) if r-l > .02]
        for lo, hi, h, turn, cut in sheets:
            a, b = cut[:-1], cut[1:]
            q = np.stack([np.stack([x, x*0.+y, x*0.+h], 1)
                          for x, y in ((a, lo), (b, lo), (b, hi), (a, hi))], 1)
            kit.flat(self.mesh, q[:, ::turn], self.tone*.8, 'timber')

    def roof(self, ends, louvre):
        rng, w = self.rng, self.wide
        front, back = -self.out, self.deep
        run = self.courses*GAUGE*np.cos(PITCH)
        t = np.tan(PITCH)
        low = self.low = self.eaves-EAVE*t+.17
        self.ridge = low+run*t
        mid = .5*(front+back)
        counts, self.knots = roof.cuts(w, .145, rng)
        self.tiles = roof.lay(counts, self.knots, front-EAVE, back+EAVE, low, self.courses)
        roof.under(self.mesh, self.knots, front-EAVE, back+EAVE, mid, low, self.ridge, .22 if self.within else .85)
        if self.fine:
            k = max(2, int(round(w/.46))+1)
            x = np.linspace(.12, w-.12, k)
            for y0, s in ((front-EAVE, 1.), (back+EAVE, -1.)):
                a = np.stack([x, np.full(k, y0+s*.03), np.full(k, low-.125)], 1)
                b = a+np.array([0., s*.75, .75*t])
                a[:, 1] += rng.normal(0., .008, k)
                kit.beams(self.mesh, a, b, .095*rng.uniform(.85, 1.15, k), .115, self.oak(k), rng, up=X, cuts=1,
                          hewn=.004)
        roof.crest(self.mesh, self.knots[0], self.knots[-1], mid, self.ridge, rng, self.look)
        for side, x, n in ((0, 0., -X), (1, w, X)):
            if ends[side]:
                self.gable(x, n, front, back, low, run, t)
        if louvre:
            self.vent(mid)

    def gable(self, x, n, front, back, low, run, t):
        side = int(n[0] > 0.)
        style = self.patterns[side][0]
        mid, half = .5*(front+back), .5*(back-front)
        rise = half*t
        f = Face(self, [x, mid, self.eaves], Y if side else -Y, n, 2.*half, rise,
                 self.fine and self.sides[side])
        # One continuous skin behind the truss, with corners enough for stains.
        steps = 33 if f.fine else 10
        i, j = np.tril_indices(steps+1)
        at = i*(i+1)//2+j
        cells = np.stack([at, at+i+1, at+i+2], 1)
        other = np.stack([at, at+i+2, at+1], 1)
        faces = np.concatenate([cells[i < steps], other[(i < steps) & (j < i)]])
        s, z = half*(2*j-i)/steps, (rise+.105)*(1.-i/steps)-.05
        p = f.at(s, z, -.033)
        p += self.waves(p)[:, None]*n
        self.mesh.add(p, np.broadcast_to(n, p.shape), np.stack([s, z], 1),
                      kit.paint(self.coat*.97, self.hand, len(p), .035), 'render', faces)

        # All struts land on the tie, a principal, the crown post or the collar.
        lines = []
        def stick(a, b, wide=.15, bend=0.):
            lines.append((a, b, wide, bend))

        height = .56 if style in ('crown', 'fork', 'raking') else .45
        h, reach = height*rise, (1.-height)*half
        if style not in ('plain', 'pale', 'king'):
            stick((-reach, h), (reach, h), .165)
        if style in ('king', 'crown', 'fork', 'raking', 'fan'):
            stick((0., -.05), (0., rise if style == 'king' else h), .20)
        for d in (-1., 1.):
            stick((d*half, -.045), (0., rise), .19)
            if style in ('fork', 'crown'):
                stick((0., .35*h), (d*.82*reach, h), .126, .065*d)
            if style in ('king', 'raking', 'crown'):
                stick((d*.25*half, -.04), (d*.64*half, .36*rise), .145, -.045*d)
            if style in ('pair', 'board'):
                stick((d*.32*half, -.05), (d*.32*half, h), .166)
            if style == 'fan':
                stick((d*.66*half, -.05), (0., h), .19, .095*d)
            if style == 'pale':
                for r in (.23, .46, .69):
                    stick((d*r*half, -.04), (d*r*half, rise*(1.-r)), .127)
        if style == 'pale':
            stick((0., -.04), (0., rise), .17)
        if style == 'board':
            # Cleft boards, cut to the rake. The joints are dark.
            kit.flat(self.mesh, f.at([-reach, reach, 0.], [h, h, rise], -.018), DARK, 'timber')
            cut = np.linspace(-reach, reach, 2*max(3, round(reach/.19))+1)
            top = rise-t*np.abs(cut)
            for a, b, l, r in zip(cut[:-1], cut[1:], top[:-1], top[1:]):
                f0 = [a+.004, b-.004, b-.004, a+.004]
                kit.flat(self.mesh, f.at(f0, [h-.04, h-.04, r, l], -.012), self.oak(1), 'timber',
                         uv=np.stack([f0, [h, h, r, l]], 1))
        a, b, width, bend = map(np.asarray, zip(*lines))
        bow = f.u*bend[:, None]
        f.beam(*a.T, *b.T, width, .18, .009, bow, 9 if f.fine else 4)
        f.pegs(*b.T)
        roof.verge(self.mesh, self.knots[-1 if side else 0], n, mid, run, low, self.ridge,
                   self.oak(2), self.rng)

    def vent(self, mid):
        """A smoke louvre astride the ridge. Hearths had no chimneys here."""
        rng = self.rng
        # right over a strip of tiles, which then has the soot of it
        middle = .5*(self.knots[1:]+self.knots[:-1])
        x = middle[np.argmin(abs(middle-self.wide*rng.uniform(.3, .7)))]
        z = self.ridge-.35
        size, high = .42, 1.0
        self.smoke = (x, mid, z+.8)
        for strip in self.tiles:
            a = strip.at[0]
            strip.soot = bool(abs(a+(-.5 if strip.turned else .5)*strip.count*TILE-x) < .01)
        sooty = lambda: self.oak(1)*[.40, .36, .33]*rng.uniform(.7, 1.3)
        for dx in (-1., 1.):
            for dy in (-1., 1.):
                p = np.array([x+dx*size, mid+dy*size*.8, z])
                kit.beams(self.mesh, [p-.14*UP], [p+UP*(high+.215)], .09, .09, self.oak(1), rng, cuts=1)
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
            a = np.array([[x-size, mid+d*.55, top-.032], [x+size, mid+d*.55, top-.032]])
            kit.beams(self.mesh, a, a+np.array([0., -d*.55, .474]), .086, .08, self.oak(2), rng,
                      up=X, cuts=2)
        for d in (-1., 1.):
            for i in range(6):
                a = np.array([[x-size-.1, mid+d*(.55-i*.11), top+.02+i*.095]])
                kit.beams(self.mesh, a, a+X*(2*size+.2), .164, .022, self.oak(1), rng,
                          up=kit.unit(np.array([0., d*.65, .76])), cuts=1)

    def wash(self):
        """Lime wears off in patches. Water gathers under ledges and runs
        down the boards, and less sun reaches the oak high under the eaves."""
        v, _ = self.mesh.arrays()
        plaster = v[:, 12] == kit.KIND['render']
        wood = v[:, 12] == kit.KIND['timber']
        ids = plaster | wood
        p, rgb = v[ids, :3]+self.shift, v[ids, 6:9]
        z = v[ids, 2]
        wet = weather.smooth((weather.noise(p*[1., 1., .09], .15, 91)-.34)*2.1)
        below = np.maximum.reduce([np.where(z < h, np.exp(-abs(h-z)/.54), 0.)
                                   for h in .22+np.cumsum(self.high)])
        rgb *= (1.-below*(.14+.34*wet)-.12*wet)[:, None]
        thin = weather.smooth((weather.noise(p, .68, 92)+.4*weather.noise(p, .165, 93)-.81)*3.8)
        patch = (.61*thin*plaster[ids])[:, None]
        rgb += patch*(np.array([.33, .239, .148])-rgb)
        damp = weather.smooth(1.35-z/(.54+.60*wet))
        rgb += (.55*damp)[:, None]*(weather.MUD-rgb)
        v[ids, 6:9] = np.clip(rgb, .004, .92)

    def settle(self):
        """Posts have sunk and rafters have bent, no two houses in one way. The
        roof goes with its plates, and each has a pitch of its own."""
        rng, knots = self.rng, self.knots
        t = np.clip(knots/self.wide, 0., 1.)
        old = rng.random()
        drop = .13*old*old*min(self.wide/6.5, 1.3)*4.*t*(1.-t)*rng.uniform(.6, 1.)
        drop = drop+rng.normal(0., .022)*(t-.5)*2.+rng.normal(0., .005, len(knots))
        steep = rng.uniform(.90, 1.12)-1.
        v, _ = self.mesh.arrays()
        self.tie = self.hand.uniform(.036, .102)
        self.sag, self.listing = self.hand.uniform(.03, .094), self.hand.uniform(-.035, .035)
        self.sink(v)
        share = np.clip((v[:, 2]-self.eaves+self.high[-1])/self.high[-1], 0., 1.)
        v[:, 2] += steep*np.maximum(v[:, 2]-self.low, 0.)-share*np.interp(v[:, 0], knots, drop)
        for it in self.tiles:
            a = it.at[0]
            b = a+(-1. if it.turned else 1.)*it.count*TILE
            da, db = np.interp([a, b], knots, drop)
            it.at[2] -= da
            it.rise = np.array([(da-db)/(b-a), steep*np.tan(PITCH)*(-1. if it.turned else 1.)])
        if self.smoke:
            x, y, z = self.smoke
            self.smoke = (x, y, z+steep*(z-self.low)-np.interp(x, knots, drop))

    def sink(self, v):
        """The same settlement for each wall, its fittings and the shop below."""
        # Keep the counter level and the roof strips straight.
        x, y, z = v[:, :3].T
        along = np.clip(x/self.wide, 0., 1.)
        across = np.clip((y+self.out)/(self.deep+self.out), 0., 1.)
        ease = weather.smooth((self.low-z)/.84)
        tie = self.tie*4.*across*(1.-across)
        jet = self.sag*4.*along*(1.-along)+self.listing*(along-.5)
        sill = np.exp(-((z-.34)/.36)**2)*.42*weather.smooth((z-.21)/.15)
        weight = weather.smooth((z-1.5)/1.12)+sill
        v[:, 2] -= weight*(ease*jet+weather.smooth((self.eaves+1.-z)/1.1)*tie)

    def lean(self, dx, dy):
        self.tilt = dx, dy
        v, _ = self.mesh.arrays()
        # The copies of the tiles allow slope but no sideways shear.
        z = np.clip(v[:, 2]-.2, 0., self.low-.2)
        v[:, 0] += dx*z
        v[:, 1] += dy*z
        for at, _, _, _ in self.rooms:
            at[:2] += np.array([dx, dy])*np.clip(at[2]-.2, 0., self.low-.2)
        for it in self.tiles:
            it.at[:2] += np.array([dx, dy])*(self.low-.2)
        if self.smoke:
            x, y, z = self.smoke
            self.smoke = (x+dx*(self.low-.2), y+dy*(self.low-.2), z)


def shut(boxes, hole):
    """The same boxes without what lies in the hole."""
    out = []
    for q in boxes:
        lo, hi = np.maximum(q[:3], hole[:3]), np.minimum(q[3:], hole[3:])
        if (hi-lo < .001).any():
            out.append(q)
            continue
        rest = np.array(q, float)
        for k in range(3):
            for low, high in ((rest[k], lo[k]), (hi[k], rest[3+k])):
                if high-low > .02:
                    piece = rest.copy()
                    piece[k], piece[3+k] = low, high
                    out.append(piece)
            rest[k], rest[3+k] = lo[k], hi[k]
    return out


def wall_of_a_room(tall):
    """The far wall of a room that a window looks into, seen from -y, two
    metres wide. After dark some of them are lit, see lamplight in the shaders."""
    mesh = kit.Mesh()
    kit.flat(mesh, [[-1., 0., -tall], [1., 0., -tall], [1., 0., tall], [-1., 0., tall]], [.29, .26, .205])
    return mesh
