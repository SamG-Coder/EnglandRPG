"""The kidcote, where the city of York kept whoever had broken its peace.

It lay in the stone of Ouse Bridge (E). Nothing is known of its rooms in 1368, so
this one is a vault such as bridges and undercrofts of the time have: a door, one
barred window, a bench of stone and straw (R, C). It stands behind the houses of
the market, where nobody can come, until the bridge itself is built.

All is measured in axes of its own: x from the door to the window, y across, z up
from the floor. What the game has to know goes into the scene with it."""
import numpy as np

import kit
import market
import stone
import street
import tackle
import wares
from furniture import nails, tube
from kit import UP
from stone import LIME, Opening
from weather import noise, smooth

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
WIDE, DEEP = 6., 4.2
SPRING, TOP = 1.35, 2.72
THICK, OUTSIDE = .80, 3.6
RADIUS = ((.5*DEEP)**2+(TOP-SPRING)**2)/(2.*(TOP-SPRING))
DOOR = Opening(2.1, 0., .46, 1.42, 1., .20, .30)
WINDOW = Opening(2.1, 1.84, .27, 2.08, 1., .16, THICK-.05)
BENCH = (1.35, 4.35, .44, .43)   # from, to, how deep and how high
STRAW = ((4.35, .62), (1.25, .56))
TONE = LIME*[.60, .56, .50]


def vault(y):
    """How high the vault is there."""
    return TOP-RADIUS+np.sqrt(np.maximum(RADIUS**2-(np.asarray(y, float)-.5*DEEP)**2, 0.))


def heap(x, y):
    """How high the straw lies in the corner."""
    (a, b), (u, v) = STRAW
    out = (abs((x-a)/u)**3.+abs((y-b)/v)**3.)**(1./3.)
    q = np.stack([x, y, 0.*x], -1).reshape(-1, 3)
    soft = lambda size, seed: noise(q, size, seed).reshape(np.shape(x))
    return np.clip(1.-out**2., 0., 1.)**.5*(.10+.09*(soft(.33, 5)-.3))+.010*(soft(.06, 6)-.5)*(out < .97)


class Gaol:
    def __init__(self, rng):
        self.rng, self.mesh = rng, kit.Mesh()
        self.shell()
        self.floor()
        self.door()
        self.bars()
        self.bench()
        self.straw()
        self.chain()
        self.things()
        self.mesh = wares.righted(self.mesh)
        self.years()

    def shell(self):
        m, rng = self.mesh, self.rng
        cut = dict(tone=TONE, course=(.17, .30), cell=.14, wear=1.6)
        # The ends reach up to the vault, one with the door and one with the window.
        ends = dict(cut, top=vault)
        stone.pierced(m, np.zeros(3), Y, X, DEEP, TOP, rng, [DOOR], **ends)
        stone.pierced(m, X*WIDE+Y*DEEP, -Y, -X, DEEP, TOP, rng, [WINDOW], **ends)
        stone.wall(m, X*WIDE, -X, Y, WIDE, SPRING, rng, **cut)
        stone.wall(m, Y*DEEP, X, -Y, WIDE, SPRING, rng, **cut)
        # ribs of long stones from end to end, course beside course
        reach = np.arcsin(.5*DEEP/RADIUS)
        n = 19
        a = np.linspace(-reach, reach, n+1)
        at, half, axes = [], [], []
        for i in range(n):
            q = .5*(a[i]+a[i+1])
            r = np.array([0., np.sin(q), np.cos(q)])
            x = -.02
            while x < WIDE:
                long = min(rng.uniform(.38, .78), WIDE+.04-x)
                at.append(X*(x+.5*long)+Y*.5*DEEP+UP*(TOP-RADIUS)+r*(RADIUS+.13+rng.normal(0., .003)))
                half.append((.5*long-.004, RADIUS*np.tan(reach/n)-.004, .13))
                axes.append(np.stack([X, np.cross(r, X), r], 1))
                x += long
        k = len(at)
        kit.boxes(m, at, half, stone.quarried(TONE, rng, k), rng, np.array(axes), .007)
        # The mortar in the joints is a little behind their faces.
        q = np.linspace(-reach, reach, 58)
        r = np.stack([0.*q, np.sin(q), np.cos(q)], 1)
        p = Y*.5*DEEP+UP*(TOP-RADIUS)+r*(RADIUS+.008)
        kit.flat(m, np.stack([p[:-1], p[1:], p[1:]+X*WIDE, p[:-1]+X*WIDE], 1), LIME*[.50, .46, .39], 'lime_mortar')
        # Nobody sees it from without, and no light may come in there.
        w, d, t, z = WIDE+THICK, DEEP+THICK, -THICK, OUTSIDE
        for a, b in (((t, t), (w, t)), ((w, d), (t, d)), ((t, d), (t, t))):
            kit.flat(m, [[*a, -.6], [*b, -.6], [*b, z], [*a, z]], LIME*.8, 'limestone')
        o = Opening(WINDOW.at+THICK, WINDOW.sill, WINDOW.half, WINDOW.spring, 1., .16, .06)
        stone.pierced(m, np.array([w, t, 0.]), Y, X, d-t, z, rng, [o], start=-.6)
        kit.flat(m, [[t, t, z], [w, t, z], [w, d, z], [t, d, z]], stone.LEAD, 'slate')

    def floor(self):
        """Flags of all sizes, sunk and worn."""
        rng, at, half, axes = self.rng, [], [], []
        y = -.05
        while y < DEEP:
            wide, x = min(rng.uniform(.42, .66), DEEP+.05-y), -.05
            while x < WIDE:
                long = min(rng.uniform(.45, 1.05), WIDE+.05-x)
                lean = kit.unit(np.array([rng.normal(0., .005), rng.normal(0., .005), 1.]))
                u = kit.unit(np.cross(Y, lean))
                at.append([x+.5*long, y+.5*wide, -.05+rng.normal(0., .003)])
                half.append((.5*long-.004, .5*wide-.004, .05))
                axes.append(np.stack([u, np.cross(lean, u), lean], 1))
                x += long
            y += wide
        tone = kit.paint(TONE*[.70, .68, .64], rng, len(at), .14, .02)
        kit.boxes(self.mesh, at, half, tone, rng, np.array(axes), .012, 'flagstone', .8)
        kit.flat(self.mesh, [[-.1, -.1, -.035], [WIDE+.1, -.1, -.035], [WIDE+.1, DEEP+.1, -.035], [-.1, DEEP+.1, -.035]],
                 [.050, .042, .032], 'earth')

    def door(self):
        """One leaf of thick planks, with straps, nails, a lock and a hatch
        through which the gaoler looks."""
        m, rng, o = self.mesh, self.rng, DOOR
        k, x = 5, -.20
        s = (np.arange(k)+.5)*2.*o.half/k-o.half
        high = o.spring+np.sqrt(np.maximum(o.half**2-(abs(s)-o.half/k)**2, 0.))
        hatch = (1.26, 1.44)
        oak = kit.paint(np.array([.105, .078, .052]), rng, k, .14, .012)
        for i in range(k):
            y = o.at+s[i]
            for low, up in ((0., hatch[0]), (hatch[1], high[i])) if i == 2 else ((0., high[i]), ):
                kit.boxes(m, [[x, y, .5*(low+up)+.01]], [.032, o.half/k-.002, .5*(up-low)], oak[i], rng, bevel=.005, kind='timber', lay=2)
        kit.flat(m, [[-.31, o.at-.6, 0.], [-.31, o.at+.6, 0.], [-.31, o.at+.6, 2.1], [-.31, o.at-.6, 2.1]], [.012, .011, .010], 'plain')
        iron = np.array([.062, .054, .047])
        for z in (.28, .88, 1.52):
            wide = o.half-.02 if z < o.spring else .40
            kit.boxes(m, [[x+.036, o.at, z]], [.005, wide, .026], iron, rng, bevel=.002, kind='iron', rough=.6)
            nails(m, np.stack([np.full(k, x+.040), o.at+s*.92, np.full(k, z)], 1), X, rng, .011)
        # the frame of the hatch and its bars
        for z in hatch:
            kit.boxes(m, [[x+.036, o.at, z]], [.006, .105, .012], iron, rng, bevel=.002, kind='iron', rough=.6)
        for y in (-.045, 0., .045):
            kit.rods(m, [[x+.01, o.at+y, hatch[0]-.01]], [[x+.01, o.at+y, hatch[1]+.01]], .007, iron, 'iron', 8, .6)
        kit.boxes(m, [[x+.038, o.at-.33, 1.03]], [.008, .075, .095], iron, rng, bevel=.003, kind='iron', rough=.55)
        kit.boxes(m, [[x+.047, o.at-.33, 1.01]], [.0015, .006, .018], [.01, .01, .01], rng, bevel=.0005, kind='plain')

    def bars(self):
        """Three bars up and two across, let into the stone."""
        o, iron = WINDOW, [.070, .055, .042]
        x = WIDE+.38
        for y in (-.135, 0., .135):
            top = o.spring+np.sqrt(o.half**2-y*y)
            kit.rods(self.mesh, [[x, o.at+y, o.sill-.02]], [[x, o.at+y, top+.02]], .0135, iron, 'iron', 10, .72, rng=self.rng)
        for z in (o.sill+.12, o.sill+.32):
            kit.rods(self.mesh, [[x-.022, o.at-o.half-.02, z]], [[x-.022, o.at+o.half+.02, z]], .010, iron, 'iron', 10, .72, rng=self.rng)

    def bench(self):
        a, b, deep, high = BENCH
        rng, m = self.rng, self.mesh
        n = 7
        x = np.linspace(a+.05, b-.05, n+1)
        at = np.stack([.5*(x[1:]+x[:-1]), np.full(n, DEEP-.5*deep+.03), np.full(n, .5*(high-.10))], 1)
        half = np.stack([.5*np.diff(x)-.003, np.full(n, .5*deep-.02), np.full(n, .5*(high-.10))], 1)
        kit.boxes(m, at, half, stone.quarried(TONE*.9, rng, n), rng, bevel=.010)
        x = np.array([a, a+.92, a+2.05, b])
        at = np.stack([.5*(x[1:]+x[:-1]), np.full(3, DEEP-.5*deep), np.full(3, high-.05)], 1)
        half = np.stack([.5*np.diff(x)-.002, np.full(3, .5*deep), np.full(3, .05)], 1)
        kit.boxes(m, at, half, stone.quarried(TONE*.95, rng, 3), rng, bevel=.020, kind='flagstone', rough=.62)

    def straw(self):
        """A deep heap in the corner where they sleep, and what has been
        carried about from it."""
        m, rng, ((a, b), (u, v)) = self.mesh, self.rng, STRAW
        x, y = np.meshgrid(np.linspace(a-u, a+u, 90), np.linspace(b-v, b+v, 44), indexing='ij')
        z = heap(x, y)-.004
        q = np.stack([x, y, z], -1)
        tone = np.array([.27, .205, .098])*np.exp(1.2*(noise(q.reshape(-1, 3), .07, 8).reshape(x.shape)-.55))[..., None]
        n = kit.unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
        i, j = np.meshgrid(np.arange(89), np.arange(43), indexing='ij')
        c = (i*44+j).ravel()
        m.add(q, n, 1.4*q[..., :2], tone, 'straw', np.concatenate([np.stack([c, c+44, c+45], 1), np.stack([c, c+45, c+1], 1)]), .9)
        k = 3600
        p = np.stack([a+1.12*u*rng.uniform(-1., 1., k), b+1.25*v*rng.uniform(-1., 1., k)], 1)
        p = p[(p[:, 1] > .10) & (p[:, 0] < WIDE-.12)]
        wares.rushes(m, p, rng, lambda x, y: np.maximum(heap(x, y), 0.), long=(.12, .36))
        # over the flags, most by the walls
        k = 5200
        p = np.stack([rng.uniform(.14, WIDE-.14, k), rng.uniform(.14, DEEP-.14, k)], 1)
        edge = np.minimum(np.minimum(p[:, 0], WIDE-p[:, 0]), np.minimum(p[:, 1], DEEP-p[:, 1]))
        much = .12+.75*np.exp(-edge/.30)+.45*smooth((noise(np.c_[p, 0*p[:, 0]], .5, 9)-.55)/.2)
        p = p[(rng.random(k) < .55*much) & ((p[:, 1] < DEEP-BENCH[2]-.08) | (p[:, 0] < BENCH[0]-.2) | (p[:, 0] > BENCH[1]+.2))]
        wares.rushes(m, p, rng, lambda x, y: np.zeros_like(x), long=(.07, .30))

    def chain(self):
        """A ring in the wall with a chain and a shackle, for whoever has tried
        to get away."""
        m, rng = self.mesh, self.rng
        iron = np.array([.058, .049, .042])
        o = np.array([2.35, .0, .78])
        kit.boxes(m, [o+Y*.004], [.045, .012, .045], iron, rng, bevel=.004, kind='iron', rough=.65)
        a = np.linspace(0., 2.*np.pi, 21)
        tube(m, np.stack([o[0]+.046*np.cos(a), 0*a+.040, o[2]-.036+.046*np.sin(a)], 1), .0075, iron, 'iron', 8, .6, caps=False)
        # It hangs down to the floor and lies there in a bend.
        t = np.linspace(0., 1., 200)
        down = np.stack([o[0]+.015*np.sin(5.*t), .045+.03*t, o[2]-.085-t*(o[2]-.097)], 1)
        lies = np.stack([o[0]+.02+.62*t, .075+.30*np.sin(2.6*t), 0*t+.012], 1)
        line = np.concatenate([down, lies])
        run = np.append(0., np.linalg.norm(np.diff(line, axis=0), axis=1).cumsum())
        step = .036
        s = np.arange(0., run[-1]-step, step)
        point = lambda s: np.stack([np.interp(s, run, line[:, i]) for i in range(3)], -1)
        b = np.linspace(0., 2.*np.pi, 13)
        for i, (p, q) in enumerate(zip(point(s), point(s+step))):
            along = kit.unit(q-p)
            side = kit.unit(np.cross(along, X if abs(along[2]) > .7 else UP))
            if i % 2:
                side = kit.unit(np.cross(along, side)*.9+side*.45)
            ring = .5*(p+q)+.026*np.cos(b)[:, None]*along+.0115*np.sin(b)[:, None]*side
            tube(m, ring, .0036, iron, 'iron', 6, .55, caps=False)
        end = line[-1]+[.06, .01, .022]
        a = np.linspace(.35, 2.*np.pi-.35, 19)
        for z in (-.016, 0., .016):
            tube(m, np.stack([end[0]-.050*np.cos(a), end[1]+.044*np.sin(a), 0*a+end[2]+z], 1), .0085, iron, 'iron', 7, .55)

    def things(self):
        """What they have for four men: water, a cup, the end of a loaf and a
        pail. And how long somebody was here, scratched into the wall."""
        m, rng = self.mesh, self.rng
        top = BENCH[3]
        street.pot(m, np.array([3.95, DEEP-.20, top]), .095, rng, 'jug', 'buff')
        m.join(wares.cup(rng, kind='timber', high=.085).placed([3.70, DEEP-.16, top], (1., 0.)))
        m.join(wares.trencher(rng, bread=False).placed([3.38, DEEP-.21, top], (.9, .3)))
        market.loaf(m, np.array([3.38, DEEP-.21, top+.016]), rng, .062, np.array([.215, .115, .048]))
        m.join(tackle.pail(rng, water=False).placed([.42, .40, 0.], (.7, .7)))
        p, thin = [], []
        for row, (x0, z0, many) in enumerate(((2.02, 1.17, 14), (2.05, 1.03, 14), (2.03, .89, 6))):
            for i in range(many):
                x = x0+i*.031+(i//7)*.030+rng.normal(0., .002)
                lean = rng.normal(0., .006)
                p.append(([x, DEEP-.005, z0], [x+lean, DEEP-.005, z0+rng.uniform(.060, .080)]))
        a, b = np.array([q[0] for q in p]), np.array([q[1] for q in p])
        kit.rods(m, a, b, .0022, [.42, .39, .33], 'plain', 4, .95)

    def years(self):
        """Damp at the foot of the walls, soot over the bench, and stone that
        backs and hands have made dark and smooth."""
        v, _ = self.mesh.arrays()
        within = (v[:, 0] > -.32) & (v[:, 0] < WIDE+.02) & (v[:, 1] > -.02) & (v[:, 1] < DEEP+.02) & (v[:, 2] < TOP+.05)
        within &= np.isin(v[:, 12].astype(int), kit.STONES)
        ids = np.where(within)[0]
        p, rgb = v[ids, :3].astype(float), v[ids, 6:9].astype(float)
        cloud, spot = noise(p, .8, 21), noise(p, .15, 22)
        rgb *= (.74+.42*cloud+.16*(spot-.5))[:, None]
        damp = smooth((.75+.5*(cloud-.5)-p[:, 2])/.7)*(p[:, 2] > -.02)
        rgb *= 1.-damp[:, None]*[.40, .34, .36]
        lean = np.exp(-((p[:, 2]-.92)/.28)**2)*(p[:, 1] > DEEP-.05)*(p[:, 0] > BENCH[0]) * (p[:, 0] < BENCH[1])
        rgb *= 1.-lean[:, None]*[.26, .30, .35]
        # moss where the rain drives in
        wet = np.exp(-(np.hypot(p[:, 1]-WINDOW.at, .7*(p[:, 2]-WINDOW.sill+.35))/.42)**2)*(p[:, 0] > WIDE-.05)*smooth((spot-.35)/.3)
        rgb += (.75*wet)[:, None]*(np.array([.060, .078, .030])-rgb)
        v[ids, 6:9] = np.clip(rgb, .004, .9)

    # what the game asks

    @staticmethod
    def free():
        return [((.02, .02), (WIDE-.02, DEEP-.02))]

    @staticmethod
    def shut():
        a, b, deep, _ = BENCH
        # He can sit down there, so his feet need room before it.
        return [((a, DEEP-deep+.27), (b, DEEP)), ((.24, .22), (.60, .58))]

    @staticmethod
    def stands():
        """Where he is when they have shut the door, and the places of the
        others, each with the way that he looks."""
        return [('cell', (.95, 2.1), (1., 0.)), ('cell-bench', (3.0, 3.30), (-.25, -.97)),
                ('cell-window', (5.45, 2.55), (-.96, -.28)), ('cell-wall', (2.95, .56), (-.15, .99))]

    @staticmethod
    def seats():
        a, b, deep, high = BENCH
        for i, x in enumerate((1.75, 2.35)):
            yield dict(id=f'kidcote-bench-{i+1}', house='kidcote', part='Kidcote', sort='stool', at=[x, DEEP-deep+.14, high],
                       front=np.array([0., -1.]), edge=.14, feet=np.array([x, DEEP-deep-.235]),
                       sword=[np.array([x+.42, DEEP-deep-.1]), np.array([x+1.2, DEEP-deep-.1])])

    @staticmethod
    def interiors():
        hole = [WIDE+.4, WINDOW.at, .5*(WINDOW.sill+WINDOW.top), 0., WINDOW.half-.03, .5*(WINDOW.top-WINDOW.sill)]
        return [dict(center=[.5*WIDE, .5*DEEP, .5*TOP], half=[.5*WIDE, .5*DEEP, .5*TOP+.05], stops=5.2, openings=[hole])]
