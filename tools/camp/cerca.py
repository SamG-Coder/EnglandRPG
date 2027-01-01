"""The wall round the village with its two gates, and the castle at its western end: rough
limestone in lime, with larger stones at the corners and round the arches. The plan is
in village.py, and docs/history/camp.md says what is known of it. A wall goes along a line
with its outside on the right hand."""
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
import village  # noqa: E402
from caliza import DRESSED, FAR, HIDDEN, LIME, NEAR, OVER, right  # noqa: E402
from castle import offset  # noqa: E402
from kit import UP, unit  # noqa: E402
from quick import noise  # noqa: E402

BREAST, MERLON, WIDE, GAP = .85, .78, 1.30, .74      # the parapet of the castle
BOARD = np.array([.150, .126, .100])


def flat3(p, z=0.):
    return np.append(np.asarray(p, float)[:2], z)


class Masonry:
    """land gives the height of the earth, sight says how closely somebody can look at a face
    from a to b that is so high and from what height up, and own gives random numbers that
    belong to one thing."""

    def __init__(self, land, sight, own):
        self.land, self.sight, self.own = land, sight, own

    def side(self, mesh, a, b, high, rng, sight=None, top=None, holes=(), **more):
        """One face from the ground up to a height."""
        since = -9e9
        if sight is None:
            sight, since = self.sight(a, b, high-float(self.land.height(*(.5*(np.asarray(a, float)[:2]+np.asarray(b, float)[:2])))))
        floor = caliza.run_of(self.land, a, b, .25)
        s = np.linspace(0., float(np.hypot(*(np.asarray(b, float)-a))), 40)
        caliza.face(mesh, a, b, float(floor(s).min())-.5, high, rng, sight, holes, top, floor, **{'tone': LIME, 'since': since, 'grit': max(.014, caliza.GRIT.get(sight, 0.)), **more})

    # the wall of the village

    def ring(self, mesh, name, line, thick, high, much=1., tone=LIME):
        """A free wall along a line. Its head goes up and down with the land, and no two
        summers' work ended at the same height. much says how uneven it is."""
        rng, seed = self.own('ring', name), 3.7*len(name)
        outer = np.asarray(line, float)
        inner = offset(outer, -thick)
        cut = np.hypot(*np.diff(outer, axis=0).T)
        run = np.concatenate([[0.], np.cumsum(cut)])
        u = np.linspace(0., run[-1], int(run[-1]/.5)+2)
        mid = np.stack([np.interp(u, run, .5*(outer+inner)[:, k]) for k in (0, 1)], 1)
        from scipy import ndimage
        ground = ndimage.gaussian_filter1d(self.land.height(*mid.T), 7., mode='nearest')
        p = np.stack([u+31.*seed, 0.*u, 0.*u], 1)
        top = ground+high+much*(.75*(noise(p, 11., 641)-.5)+.30*(noise(p, 2.3, 642)-.5)+.12*(noise(p, .7, 643)-.5))
        head = lambda q: np.interp(q, u, top)
        for i, long in enumerate(cut):
            a, b, c, e = outer[i], outer[i+1], inner[i+1], inner[i]
            back = float(np.hypot(*(c-e)))
            most = float(top[(u > run[i]-1.) & (u < run[i+1]+1.)].max())+.05
            self.side(mesh, a, b, most, rng, top=lambda s: head(run[i]+np.asarray(s, float)), tone=tone)
            self.side(mesh, c, e, most, rng, top=lambda s: head(run[i]+long*(1.-np.asarray(s, float)/back)), tone=tone)
            m, n = .5*(a+e), .5*(b+c)
            span = float(np.hypot(*(n-m)))
            near = max(min(self.sight(a, b, high)[0], self.sight(c, e, high)[0], FAR), OVER if high > 2.5 else NEAR)
            caliza.heads(mesh, m, n, thick+.04, lambda s: float(head(run[i]+long*s/span))-.03, rng, near, thick=(.05, .07+.05*thick), size=(.28+.04*thick, .55+.14*thick), lap=.06)
        for k, (p_, q_) in ((0, (inner[0], outer[0])), (-1, (outer[-1], inner[-1]))):
            self.side(mesh, p_, q_, float(head(0. if k == 0 else run[-1])), rng, tone=tone)

    # the gates

    def gate(self, mesh, name, g):
        """A block of wall as high as a house, with a round arch through it and two leaves of
        boards, which are shut or turned back against the sides of the way."""
        rng = self.own('gate', name)
        at, out = np.array(g['at'], float), unit(np.array(g['out'], float))
        d, half, deep = np.array([-out[1], out[0]]), g['half'], g['deep']
        wide = half+1.9
        floor = float(self.land.height(*at))
        high, spring = floor+g['high'], floor+(1.90 if g['open'] else 1.75)
        arch = lambda ring, reveal: stone.Opening(wide, floor-.4, half, spring, 1., ring, reveal, foot=False)
        place = lambda u, v: at+d*u+out*v
        faces = ((place(-wide, deep), place(wide, deep), 1.), (place(wide, -deep), place(-wide, -deep), -1.))
        sight = min(self.sight(a, b, g['high'])[0] for a, b, _ in faces)
        bump = caliza.wave(len(name)*7., high, .16, 1.6)
        # The corners come first.
        for u, v, e in ((-wide, deep, 1.), (wide, deep, 1.), (-wide, -deep, -1.), (wide, -deep, -1.)):
            p = place(u, v)
            low = float(self.land.height(*(p+.2*(d*np.sign(u)+out*e))))-.25
            caliza.corner(mesh, p, -d*np.sign(u), -out*e, low, float(bump(u+wide))-.05, rng, sight, DRESSED*.96, size=(.34, .60), thick=(.20, .28), rise=(.22, .36))
        for a, b, way in faces:
            # Nobody comes out of the one that is shut.
            own = min(self.sight(a, b, g['high'])[0], OVER) if g['open'] or way < 0. else FAR
            self.side(mesh, a, b, high+.12, rng, own, lambda s: bump(s if way > 0. else 2.*wide-np.asarray(s, float)), [arch(.36, .5)], tall=3.0)
            stone.frame(mesh, flat3(a), flat3(d*way), flat3(out*way), arch(.36, .52), rng, DRESSED, foot=.26)
        self.side(mesh, place(wide, deep), place(wide, -deep), float(bump(2.*wide)), rng, sight)
        self.side(mesh, place(-wide, -deep), place(-wide, deep), float(bump(0.)), rng, sight)
        caliza.heads(mesh, place(-wide-.02, 0.), place(wide+.02, 0.), 2.*deep+.10, lambda s: float(bump(np.clip(s, 0., 2.*wide)))-.03, rng, sight, thick=(.08, .15), size=(.36, .7), lap=.08)
        # The way through it is a little wider than its arches, so that the leaves have room.
        room, v0, v1 = half+.17, -deep+.50, deep-.50
        for u in (-1., 1.):
            a, b = (place(u*room, v0), place(u*room, v1)) if u < 0. else (place(u*room, v1), place(u*room, v0))
            caliza.face(mesh, a, b, floor-.3, spring+.10, rng, NEAR, tone=LIME, tall=3., floor=lambda s: np.full(np.shape(s), floor))
        self.barrel(mesh, place, room, v0, v1, spring, rng)
        o = stone.Opening(0., floor+.03, half+.12, spring, 1., 0., 0.)
        if not g['open']:
            self.leaves(mesh, place, o, v1-.06, rng)
        else:
            for u in (-1., 1.):
                self.leaf(mesh, place(u*(room-.075), v1-.02), -out, -d*u, o, rng)
        # A stone at each side keeps the wheels off the arch.
        for u in (-1., 1.):
            for v in (-deep-.16, deep+.16):
                p = place(u*(half+.16), v)
                z = float(self.land.height(*p))
                kit.turned(mesh, flat3(p, z-.12), [(.20, 0.), (.205, .22), (.17, .46), (.10, .56), (0., .585)], DRESSED*rng.uniform(.78, .92), 'crag', 20, .9, soft=True)

    def barrel(self, mesh, place, room, v0, v1, spring, rng):
        """Rough stones on edge over the way."""
        n, long = 15, v1-v0
        m = max(2, int(long/.36))
        d, out = flat3(place(1., 0.)-place(0., 0.)), flat3(place(0., 1.)-place(0., 0.))
        mid, half, axes = [], [], []
        for i in range(n):
            q = np.pi*(i+.5)/n
            radial = d*np.cos(q)+UP*np.sin(q)
            for j in range(m):
                v = v0+long*np.clip((j+.5+.3*(i % 2)-.15)/m, .04, .96)
                mid.append(flat3(place(0., v), spring+.06)+radial*(room+.13+rng.uniform(-.015, .02)))
                half.append((room*np.pi/n*.56, .5*long/m+.012, .15))
                axes.append(np.stack([np.cross(out, radial), out, radial], 1))
        k = len(mid)
        rubble.rough_slabs(mesh, np.array(mid), np.array(half), np.array(axes), caliza.TONES[rng.integers(len(caliza.TONES), size=k)]*np.exp(rng.normal(-.05, .12, (k, 1))), rng, 'crag')
        # Mud and lime lie over them, so that no light comes through.
        a = np.linspace(0., np.pi, 25)
        q = np.stack([np.stack([flat3(place(0., v), spring+.06)+(d*np.cos(t)+UP*np.sin(t))*(room+.20) for v in (v0-.2, v1+.2)]) for t in a])
        normal = np.stack([np.stack([-(d*np.cos(t)+UP*np.sin(t))]*2) for t in a])
        i = np.arange(24)*2
        f = np.concatenate([np.stack([i, i+1, i+3], 1), np.stack([i, i+3, i+2], 1)])
        mesh.add(q, normal, np.stack([np.repeat(a*room, 2), np.tile([v0, v1], 25)], 1), LIME*.6, 'mudcoat', np.concatenate([f, f[:, ::-1]]), .95)

    @staticmethod
    def boards(mesh, foot, along, out, edges, tops, rng, thick=.045):
        """Upright boards side by side, and the ledges with their nails behind them."""
        for p, q, high in zip(edges[:-1], edges[1:], tops):
            mid = foot+along*.5*(p+q)+out*rng.normal(0., .003)
            kit.beams(mesh, [mid], [mid+UP*(high-rng.uniform(0., .015))], q-p-.002, thick, kit.paint(BOARD, rng, 1, .14, .02), rng, up=out, cuts=9, edge=.005, wander=.002, hewn=.002, checks=3.)
        for share in (.13, .52, .92):
            z = share*float(np.min(tops))
            a, b = foot+along*(edges[0]+.03)+UP*z+out*(.5*thick+.022), foot+along*(edges[-1]-.03)+UP*z+out*(.5*thick+.022)
            kit.beams(mesh, [a], [b], .15, .045, kit.paint(BOARD*.92, rng, 1, .1, .02), rng, up=out, cuts=7, edge=.006, hewn=.002, checks=2.)
            for x in .5*(edges[:-1]+edges[1:]):
                kit.turned(mesh, foot+along*x+UP*(z+rng.normal(0., .02))+out*(.5*thick+.044), [(.0, .008), (.010, .005), (.014, 0.)], [.052, .046, .042], 'iron', 8, .6)

    def leaves(self, mesh, place, o, v, rng):
        """Both leaves, shut."""
        d, out = flat3(place(1., 0.)-place(0., 0.)), flat3(place(0., 1.)-place(0., 0.))
        for side in (-1., 1.):
            edges = np.linspace(.008, o.half, 8)
            tops = o.top-o.sill-(o.half-np.sqrt(np.maximum(o.half**2-edges[1:]**2, 0.)))
            self.boards(mesh, flat3(place(0., v), o.sill), d*side, -out, edges, np.maximum(tops, o.spring-o.sill), rng)
        a, b = place(-o.half-.2, v-.14), place(o.half+.2, v-.14)
        kit.beams(mesh, [flat3(a, o.sill+1.28)], [flat3(b, o.sill+1.28)], .15, .13, BOARD*.95, rng, cuts=8, edge=.014, wander=.004, hewn=.005, checks=3.)

    def leaf(self, mesh, hinge, along, out, o, rng):
        """One leaf, turned back against the side of the way."""
        edges = np.linspace(.01, o.half-.02, 8)
        tops = o.spring-o.sill+np.sqrt(np.maximum(o.half**2-(o.half-edges[:-1])**2, 0.))*.93
        self.boards(mesh, flat3(hinge, o.sill), flat3(along), flat3(out), edges, np.maximum(tops, o.spring-o.sill), rng)

    # the castle

    def castle(self, mesh):
        """Two courts within thick walls, and a tower in the corner that looks over the village."""
        c, rng = village.CASTLE, self.own('castle')
        upper, lower, tower = (np.array(q) for q in village.courts())
        height = lambda ring: float(np.mean(self.land.height(*ring.T)))
        walk = height(upper)+c['high'], height(lower)+c['high']-1.9
        gate_ = stone.Opening(8.0, height(lower[1:3])-.5, 1.15, height(lower[1:3])+1.7, 1., .32, .7, 'door')
        for ring, level, sides in ((upper, walk[0], (0, 1, 2, 3)), (lower, walk[1], (3, 0, 1))):
            inner = offset(ring, -c['thick'], True)
            for i in range(4) if ring is upper else (0, 1):
                e, f = ring[i-1]-ring[i], ring[(i+1) % 4]-ring[i]
                caliza.corner(mesh, ring[i], unit(f), unit(e), float(self.land.height(*ring[i]))-.5, level+BREAST, rng, OVER, DRESSED*.92, .02, (.45, .80), (.26, .36), (.26, .42))
            for i in sides:
                j = (i+1) % 4
                a, b, p, q = ring[i], ring[j], inner[j], inner[i]
                sight = self.sight(a, b, level-float(np.mean(self.land.height(*np.array([a, b]).T)))-.3)[0]
                holes = [gate_] if ring is lower and i == 1 else []
                self.side(mesh, a, b, level+BREAST, rng, sight, batter=.03, holes=holes)
                if holes:
                    stone.frame(mesh, flat3(a), flat3(unit(b-a)), flat3(right(unit(b-a))), gate_, rng, DRESSED)
                    stone.leaves(mesh, flat3(a), flat3(unit(b-a)), flat3(right(unit(b-a))), gate_, rng, BOARD)
                self.side(mesh, p, q, level, rng, HIDDEN)
                caliza.heads(mesh, .5*(a+q), .5*(b+p), c['thick'], lambda s: level-.02, rng, FAR, size=(.9, 1.5))
                self.parapet(mesh, a, b, level, rng, FAR)
        top = height(tower)+c['top']
        long = c['tower']
        slit = lambda at, low, half=.07, tall=1.1: stone.Opening(at, top-low, half, top-low+tall, None, .17, .5, 'dark')
        light = lambda at, low: stone.Opening(at, top-low, .30, top-low+.95, 1., .20, .5, 'dark')
        holes = [[light(.5*long, 3.9), slit(2.6, 8.2)], [light(3.1, 3.7), slit(6.4, 7.9)], [light(.5*long, 3.9)], [slit(5., 4.2), slit(3.2, 8.8)]]
        for i in range(4):
            e, f = tower[i-1]-tower[i], tower[(i+1) % 4]-tower[i]
            caliza.corner(mesh, tower[i], unit(f), unit(e), float(self.land.height(*tower[i]))-.5, top+BREAST, rng, OVER, DRESSED*.94, .02, (.45, .85), (.26, .36), (.26, .42))
        for i in range(4):
            a, b = tower[i], tower[(i+1) % 4]
            d, out = flat3(unit(b-a)), flat3(right(unit(b-a)))
            sight = self.sight(a, b, c['top'])[0]
            self.side(mesh, a, b, top+BREAST, rng, sight, holes=holes[i], batter=.012)
            for o in holes[i]:
                stone.frame(mesh, flat3(a), d, out, o, rng, DRESSED, foot=.24)
                w, z0, z1 = o.half+.1, o.sill-.1, o.top+.1
                p = flat3(a)+d*o.at-out*(o.reveal-.03)
                kit.flat(mesh, [p-d*w+UP*z0, p+d*w+UP*z0, p+d*w+UP*z1, p-d*w+UP*z1], [.014, .012, .011], 'plain', 1.)
            self.parapet(mesh, a, b, top, rng, FAR)
        # Under the slabs lies a bed of lime, which shows between them.
        for ring, level in ((upper, walk[0]), (lower, walk[1]), (tower, top)):
            inner = offset(ring, -c['thick'], True)
            for i in range(4):
                j = (i+1) % 4
                kit.flat(mesh, [flat3(q, level-.03) for q in (ring[i], ring[j], inner[j], inner[i])], LIME*.8, 'mudcoat', .95)
        kit.flat(mesh, [flat3(q, top-.03) for q in tower], LIME*.8, 'mudcoat', .95)
        m = .5*(tower[0]+tower[3]), .5*(tower[1]+tower[2])
        caliza.heads(mesh, *m, long-.2, lambda s: top-.05, rng, FAR, size=(1.4, 2.2))

    def parapet(self, mesh, a, b, level, rng, sight, thick=.48):
        """What stands on a wall of the castle over its walk."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        long = float(np.hypot(*(b-a)))
        d = (b-a)/long
        out = right(d)
        flat_ = lambda z: lambda s: np.full(np.shape(s), float(z))
        face = lambda p, q, low, high, how: caliza.face(mesh, p, q, low, high, rng, how, floor=flat_(low), tone=LIME)
        face(b-out*thick, a-out*thick, level, level+BREAST, sight)
        count = max(1, int(round((long+GAP)/(WIDE+GAP))))
        pitch, z = (long+GAP)/count, level+BREAST
        for i in range(count):
            p, q = a+d*i*pitch, a+d*(i*pitch+pitch-GAP)
            high = z+MERLON*rng.uniform(.93, 1.05)
            for s, t in ((p, q), (q-out*thick, p-out*thick), (p-out*thick, p), (q, q-out*thick)):
                face(s, t, z, high, sight)
            caliza.heads(mesh, p-out*.5*thick-d*.03, q-out*.5*thick+d*.03, thick+.10, lambda s: high-.01, rng, sight, size=(.4, .8), thick=(.06, .10))
            if i+1 < count:
                caliza.heads(mesh, q-out*.5*thick, q+d*GAP-out*.5*thick, thick+.05, lambda s: z-.02, rng, sight, size=(.3, .5), thick=(.05, .08))


__all__ = ['Masonry', 'adobe']
