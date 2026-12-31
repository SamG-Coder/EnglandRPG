"""Build the street where the archers lie in July 1367: FOLDER/camp.json with its
payload and its maps.

    node tools/way/trees.mjs TREEGEN FOLDER/../trees tools/camp/trees.json
    python tools/camp/camp.py FOLDER VILLAGE [STEPS] [FURTHER TREES]

VILLAGE is the prepared village without the ending of its file, which lends its
maps, some grass and its sky. Everything else is made from numbers.

docs/history/camp.md says what is known of such a street, and what is ours."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), *(str(HERE.parent/q) for q in ('highlands', 'city', 'way'))]
import adobe  # noqa: E402
import build as city_build  # noqa: E402
import furniture as made  # noqa: E402
import ground as city_ground  # noqa: E402
import kit  # noqa: E402
import market  # noqa: E402
import plain  # noqa: E402
import quarters  # noqa: E402
import street  # noqa: E402
import tackle  # noqa: E402
import tread  # noqa: E402
import turned  # noqa: E402
import urquhart  # noqa: E402
import wares  # noqa: E402
import wildwood  # noqa: E402
import wood  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402
from wildwood import choose, spots  # noqa: E402

# how far he can walk: west and south, east and north
ROOM = np.array([-24., -52.]), np.array([40., 56.])
PITCH = .25
#: Where the low sun comes between the houses, at the bout and on the way out: x from and to, y from and to.
SUNNY = (-4., 6., -7., 10.), (-4., 37., 25., 48.)
wildwood.STEMS.update({'holm-oak': .32, 'holm-oak-old': .50, 'field-elm': .42, 'white-poplar': .34, 'white-poplar-thin': .23, 'almond': .17, 'stone-pine': .36, 'vine': .05})
# At the end of July all that is not a tree is dead and dry, but for the mallow and the fennel.
turned.SHADES.update({'eryngo': (.215, .185, .105), 'brome': (.330, .255, .120), 'feather-grass': (.370, .305, .175), 'mullein': (.190, .175, .115),
                      'fennel': (.170, .165, .062), 'chicory': (.165, .150, .062)})

#: The houses, each with its front from left to right for somebody who comes out of
#: it: how deep it is, how high its eave, what its walls are coated with, how much
#: of the coat has fallen, and the holes: (kind, metres along, how wide, sill, head).
HOUSES = {
    'south west': ((-5.7, -35.6), (-3.6, -27.4), 6.6, 2.62, 'coat', .22, [('door', 5.2, 1.02, 0., 1.92), ('window', 2.2, .46, 1.25, 1.72)]),
    'second': ((-3.1, -14.2), (-2.75, -3.6), 6.8, 2.78, 'coat', .34, [('door', 3.0, 1.06, 0., 1.95), ('window', 6.6, .50, 1.22, 1.74), ('window', 9.2, .34, 1.62, 1.94)]),
    'limed': ((-3.35, -3.3), (-3.65, 2.6), 7.2, 3.02, 'lime', .12, [('door', 2.1, 1.12, 0., 2.02), ('window', 4.4, .52, 1.20, 1.80)]),
    'fourth': ((-3.9, 13.5), (-3.05, 23.5), 6.4, 2.58, 'coat', .26, [('door', 2.4, 1.00, 0., 1.90), ('window', 5.4, .44, 1.30, 1.74)]),
    'last': ((-2.75, 24.1), (3.0, 34.4), 7.0, 3.95, 'coat', .20, [('gate', 7.7, 2.3, 0., 2.45), ('door', 2.7, 1.10, 0., 2.0), ('window', 2.7, .50, 2.75, 3.32), ('window', 7.4, .50, 2.85, 3.38)]),
    'corner': ((10.3, 30.6), (5.7, 24.5), 6.2, 2.74, 'lime', .18, [('door', 4.9, 1.04, 0., 1.94), ('window', 2.0, .46, 1.28, 1.76)]),
    'by the well': ((11.5, 23.4), (11.9, 12.4), 6.0, 2.66, 'coat', .24, [('door', 7.6, 1.04, 0., 1.92), ('window', 4.6, .48, 1.24, 1.74), ('window', 2.0, .36, 1.50, 1.86)]),
    'fifth': ((4.6, 12.1), (4.55, 1.7), 6.9, 2.86, 'coat', .46, [('door', 7.4, 1.08, 0., 1.96), ('window', 3.0, .50, 1.22, 1.76)]),
    'pay': ((4.35, -7.6), (3.95, -18.1), 6.6, 2.92, 'lime', .28, [('door', 6.9, 1.10, 0., 1.98), ('window', 3.0, .50, 1.24, 1.78)]),
    'south east': ((3.2, -25.9), (1.9, -35.7), 6.2, 2.60, 'coat', .30, [('door', 3.1, 1.00, 0., 1.90), ('window', 6.6, .46, 1.26, 1.72)]),
    'end': ((1.5, -36.3), (-8.4, -42.3), 6.4, 2.72, 'lime', .14, [('door', 8.4, 1.04, 0., 1.94), ('window', 4.0, .50, 1.24, 1.76)]),
}
#: Walls of rammed earth round the yards: from, to, how high, how thick, whether tiles
#: lie on top, and a gate (metres along, how wide).
WALLS = [
    ((-3.5, -27.2), (-3.12, -14.4), 2.25, .52, False, (11.0, 2.3)),
    ((-3.80, 6.9), (-3.95, 13.3), 2.35, .50, True, None),
    # A lane goes out to the fields here. The low sun comes in through it on summer evenings.
    ((-15.5, 10.6), (-3.75, 6.75), 2.15, .50, False, None),
    ((-11.0, 2.3), (-16.5, 4.1), 1.95, .48, False, None),
    ((-26., -43.2), (-5.9, -35.8), 2.10, .50, False, None),
    ((3.35, 34.9), (14.5, 42.0), 2.30, .50, True, None),
    ((14.5, 42.0), (30.5, 46.6), 2.05, .48, False, None),
    ((34., 40.6), (19.5, 36.2), 1.95, .48, False, None),
    ((19.5, 36.2), (10.6, 31.0), 2.20, .50, True, None),
    ((6.9, 1.6), (6.75, -7.5), 2.40, .50, True, None),
    ((3.85, -18.3), (3.3, -25.7), 2.20, .52, False, None),
    ((-8.6, -42.6), (-27., -49.8), 2.15, .50, False, None),
]
#: Trees behind the walls and before them.
TREES = [('field-elm', 9.1, 20.0, 1.00, .4), ('white-poplar', 10.2, 45.6, 1.05, 1.1), ('white-poplar-thin', 16.6, 47.0, 1.10, 2.0), ('white-poplar', 23.4, 50.2, .92, 3.4),
         ('white-poplar-thin', 4.6, 43.5, .95, .2), ('almond', -7.6, -20.6, 1.10, 2.2), ('almond', -8.2, 10.4, 1.05, .6), ('vine', -4.9, 9.2, 1.25, 1.6), ('stone-pine', -17.5, 16., 1.0, 0.),
         ('holm-oak-old', -4.6, -49.6, 1.05, .8), ('white-poplar', 4.4, -47.4, .95, 5.2), ('white-poplar-thin', 8.8, -44.8, 1.05, 2.9), ('holm-oak', -15.5, -36.8, 1.0, 4.1),
         ('field-elm', 10.6, -2.6, .72, 2.6), ('almond', 9.8, -22.6, 1.0, 3.3), ('holm-oak', 26.2, 33.2, 1.0, 1.9), ('holm-oak-old', 34.5, 30.4, .92, 5.0), ('almond', 15.2, 29.4, .95, .9)]
#: Where the story takes place. The lead reads them from here.
SPOTS = {'adam': (-2.45, -21.6), 'william': (-2.45, -18.3), 'well': (7.1, 16.6), 'clerk': (4.55, -2.9), 'fire': (1.30, -13.3), 'bout': (.4, 1.9),
         'last_house': (-.6, 27.6), 'stephen_from': (22.5, 40.8)}


class Camp(urquhart.Place):
    name = 'camp'
    # far from the village and the city, for each place has clouds and air of its own
    stands = np.array([-4000., -9000., 0.])

    def __init__(self, folder):
        super().__init__(folder)
        self.stands = Camp.stands
        # small boxes that are solid just as they are
        self.small = []

    def lie(self):
        land = plain.Plain()
        for a, b, deep, *_ in HOUSES.values():
            for p, q in zip(*self.sides(a, b, deep)):
                land.feet.append((p, q, .05))
        for a, b, _, thick, *_ in WALLS:
            a, b = np.array(a, float), np.array(b, float)
            d = kit.unit(b-a)
            back = np.array([-d[1], d[0]])*.5*thick
            land.feet.append((a+back, b+back, .5*thick))
        return land

    @staticmethod
    def sides(a, b, deep):
        """Where the four walls of a house begin and end, each seen from outside."""
        a, b = np.array(a, float), np.array(b, float)
        d = kit.unit(b-a)
        inward = np.array([-d[1], d[0]])*deep
        ring = [a, b, b+inward, a+inward]
        return ring, ring[1:]+ring[:1]

    def near(self, x, y):
        """How closely the earth is looked at: how far from where somebody goes a place lies,
        and less than nought where the low sun meets the wheel marks of the street."""
        far = np.full(len(x), 60.)
        on, off, _ = self.land.road().near(x, y, 60.)
        far[on] = np.maximum(abs(off)-4.0, 0.)
        lo, hi = ROOM
        room = np.maximum(np.maximum(lo[0]-x, x-hi[0]), np.maximum(lo[1]-y, y-hi[1]))
        plaza = np.maximum(np.maximum(4.-x, x-12.), np.maximum(11.-y, y-25.))
        far = np.minimum(far, np.maximum(plaza, 0.))
        far = np.maximum(np.minimum(far, 22.+.10*far), 0.)+np.maximum(room, 0.)*.6
        deep = np.max([np.min([x-x0, x1-x, y-y0, y1-y], 0) for x0, x1, y0, y1 in SUNNY], 0)
        deep[on] = np.minimum(deep[on], 2.6-abs(off))
        return np.where((deep > 0.) & (far <= 0.), -deep, far) if len(on) else far

    LAND = ()

    def sheet(self, level, box):
        """A sheet of earth, kept beside the scene until something changes that it follows."""
        own = b''.join((HERE.parent/q).read_bytes() for q in ('camp/plain.py', 'highlands/glen.py', 'highlands/stretch.py', 'highlands/strone.py'))
        mark = hashlib.sha256(own+repr((level, HOUSES, WALLS, ROOM, SUNNY)).encode()).hexdigest()[:16]
        file = self.folder.parent/'kept'/f'ground-{level[0]}-{mark}.npz'
        mesh = kit.Mesh()
        if file.exists():
            it = np.load(file)
            mesh.parts, mesh.faces, mesh.count = [it['v']], [it['f']], len(it['v'])
            return mesh
        mesh = self.land.sheets([level], box, self.near)
        file.parent.mkdir(parents=True, exist_ok=True)
        for old in file.parent.glob(f'ground-{level[0]}-*.npz'):
            old.unlink()
        v, f = mesh.arrays()
        np.savez(file, v=v, f=f)
        return mesh

    def earth(self):
        box = -2304., 2304., -2304., 2304.
        for level in [(.03125, -99., 0., 0.), (.0625, -.10, .10, .0008), (.125, .04, 7., .0018), (.25, 6.8, 20., .005), (.5, 19., 38., .02), (1., 37., 90., .06), (4., 86., 760., .20), (8., 740., 1500., .40), (16., 1470., 9e9, .7)]:
            self.part(f'Ground | {level[0]}', self.sheet(level, box))
        self.beside('Mountains', self.beyond())

    def beyond(self):
        """The plain and its hills as far as one sees."""
        turn, ring = np.linspace(0., 2.*np.pi, 721), np.geomspace(1900., 16000., 150)
        a, r = np.meshgrid(turn, ring, indexing='ij')
        x, y = (r*np.sin(a)).ravel(), (r*np.cos(a)).ravel()
        look = self.land.form(x, y)
        z = look['z']-np.where(r.ravel() < 2000., 10., 0.)
        p = np.stack([x, y, z], 1)
        g = p.reshape(*a.shape, 3)
        n = kit.unit(np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0)).reshape(-1, 3))
        n = np.where(n[:, 2:] < 0., -n, n)
        tone, *_ = self.land.cover(x, y, look, np.hypot(n[:, 0], n[:, 1]))
        m, k = a.shape
        i, j = (v.ravel() for v in np.meshgrid(np.arange(m-1), np.arange(k-1), indexing='ij'))
        s = i*k+j
        f = np.concatenate([np.stack([s, s+k, s+k+1], 1), np.stack([s, s+k+1, s+1], 1)])
        wrong = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])[:, 2] < 0.
        f[wrong] = f[wrong][:, ::-1]
        mesh = kit.Mesh()
        mesh.add(p, n, p[:, :2], tone, 'ground', f, 1., 0.)
        return mesh

    # what is built

    def walls(self):
        for k, (name, (a, b, deep, eave, sort, worn, holes)) in enumerate(HOUSES.items()):
            self.house(name, k+1, a, b, deep, eave, sort, worn, holes)
        for k, (a, b, high, thick, tiled, gate) in enumerate(WALLS):
            self.yard(k, a, b, high, thick, tiled, gate)

    def foot(self, a, b):
        t = np.linspace(0., 1., 25)[:, None]
        p = np.asarray(a, float)*(1.-t)+np.asarray(b, float)*t
        return float(self.land.height(p[:, 0], p[:, 1]).min())

    def house(self, name, seed, a, b, deep, eave, sort, worn, holes):
        mesh, rng = kit.Mesh(), self.own('house', name)
        ring, ends = self.sides(a, b, deep)
        ground = min(self.foot(p, q) for p, q in zip(ring, ends))
        high = ground+eave
        half = .5*deep
        # Nothing here was ever level: the ridge hangs through a little.
        long = float(np.hypot(*(ring[1]-ring[0])))
        dip = rng.uniform(.03, .085)
        sag = lambda s: -dip*np.sin(np.pi*np.clip(s/long, 0., 1.))+.018*np.sin(2.3*s+seed)
        gable = lambda s: high+np.tan(adobe.PITCH)*(half-abs(s-half))-.015
        cut = [(s-.5*w, s+.5*w, ground+max(z0, .04) if z0 else ground-.05, ground+z1) for _, s, w, z0, z1 in holes]
        front = adobe.Wall(ring[0], ring[1], ground, lambda s: high+sag(s)*.6, seed, sort, worn, holes=cut)
        front.build(mesh)
        front.stones(mesh, rng, rng.uniform(.24, .44))
        for (kind, *_), hole in zip(holes, cut):
            if kind == 'window':
                adobe.bars(mesh, front, hole, rng)
            else:
                adobe.planks(mesh, front, (hole[0], hole[1], ground, hole[3]), rng, 2 if kind == 'gate' else 1, gate=kind == 'gate')
                kit.boxes(mesh, front.at(.5*(hole[0]+hole[1]), ground+.005, -.10), [.5*(hole[1]-hole[0])+.04, .20, .07], kit.paint([.27, .225, .165], rng, 1, .1, .02), rng,
                          kit.heading(front.d[:2])[None], .035, 'limestone', .92)
            adobe.lintel(mesh, front, hole, rng, .20 if kind == 'window' else .28, .09 if kind == 'window' else .15)
        for side in (1, 3):
            wall = adobe.Wall(ring[side], ends[side], ground, gable, seed+20*side, 'coat' if sort == 'lime' else sort, min(1., worn+.12), step=.030, eaves=False)
            wall.build(mesh)
            wall.stones(mesh, rng, .30)
        adobe.Wall(ring[2], ends[2], ground, high, seed+40, 'coat', worn, step=.09).build(mesh)
        self.part(f'House | {name}', mesh)
        self.roof(name, ring, front, deep, high, sag, long, rng)
        mid = .5*(ring[0]+ring[2])
        self.solid.append(city_ground.rectangle(mid, front.d[:2], (.5*long+.02, half+.02)))

    def roof(self, name, ring, front, deep, high, sag, long, rng):
        """Tiles on both slopes, the ridge, and the poles and the mud that carry them."""
        over, side = .36, .10
        run = .5*deep+over
        count = int(np.ceil(run/np.cos(adobe.PITCH)/adobe.STEP))
        low = high-over*np.tan(adobe.PITCH)+.115
        d = front.d[:2]
        inward = -front.out[:2]
        n = int(np.ceil((long+2.*side)/adobe.WIDE))
        for face in (0, 1):
            along = d if face == 0 else -d
            start = ring[0]-d*side-inward*over if face == 0 else ring[2]+d*side+inward*over
            yaw = float(np.arctan2(along[1], along[0]))
            last = -1
            for k in range(n):
                s = (k+.5)*adobe.WIDE-side
                at = start+along*(k*adobe.WIDE)
                v = int(rng.integers(6))
                v = (v+1) % 6 if v == last else v
                last = v
                where = s if face == 0 else long-s
                self.prototype(f'Tiles {count} {v}', lambda v=v: adobe.strip(self.own('tiles', count, v), count)).append(
                    [*at, low+float(sag(where))+rng.normal(0., .005), yaw+rng.normal(0., .005), 1., 0., 0.])
        top = low+run*np.tan(adobe.PITCH)
        for k in range(int(long/.36)+1):
            s = -.02+.36*k
            at = ring[0]+d*s+inward*.5*deep
            v = int(rng.integers(4))
            self.prototype(f'Ridge {v}', lambda v=v: adobe.ridge(self.own('ridge', v))).append([*at, top+float(sag(s))+.028+rng.normal(0., .008), float(np.arctan2(d[1], d[0])), 1., 0., 0.])
        # Under the tiles lies mud on brushwood, and that on round poles.
        mesh = kit.Mesh()
        s = np.linspace(-side, long+side, 13)
        for face in (0, 1):
            t = np.array([0., .5, 1.])
            for lift, tone, kind in ((-.030, adobe.MUD*.7, 'mudcoat'), (-.085, np.array([.115, .088, .060]), 'straw')):
                q = np.empty((len(s), 3, 3))
                base = ring[0] if face == 0 else ring[3]
                into = inward if face == 0 else -inward
                q[..., :2] = base+d*s[:, None, None]+into*(-over+.02+run*t)[None, :, None]
                q[..., 2] = low+lift+run*t*np.tan(adobe.PITCH)+np.array([sag(v) for v in s])[:, None]
                up = 1. if lift > -.05 else -1.
                normal = np.append(-into*np.sin(adobe.PITCH), np.cos(adobe.PITCH))*up
                f = made.grid(len(s), 3)
                p = q.reshape(-1, 3)
                if (np.cross(p[f[0][1]]-p[f[0][0]], p[f[0][2]]-p[f[0][0]])@normal) < 0.:
                    f = np.asarray(f)[:, ::-1]
                mesh.add(q, np.broadcast_to(normal, q.shape), np.stack(np.broadcast_arrays(s[:, None], run*t[None]), -1), np.broadcast_to(tone, q.shape), kind, f, .95)
        for face in (0, 1):
            base, into = (ring[0], inward) if face == 0 else (ring[3], -inward)
            for k in np.arange(.12, long, .54):
                k = k+rng.normal(0., .04)
                h = low-.085-.055+float(sag(k))
                a = np.append(base+d*k-into*(over-.05-rng.uniform(0., .05)), h)
                b = np.append(base+d*k+into*.30, h+(over+.25)*np.tan(adobe.PITCH))
                made.leg(mesh, b, a, .048*rng.uniform(.85, 1.15), kit.paint(adobe.GREY*1.1, rng, 1, .12, .02)[0], rng, swell=.04, tip=.92, around=10)
        self.part(f'Roof | {name}', mesh)

    def yard(self, k, a, b, high, thick, tiled, gate):
        a, b = np.array(a, float), np.array(b, float)
        mesh, rng = kit.Mesh(), self.own('yard', k)
        ground = self.foot(a, b)
        seed = 60+k
        bump = lambda s: noise(np.stack([np.asarray(s, float).ravel()+seed*11., 0.*np.asarray(s, float).ravel(), 0.*np.asarray(s, float).ravel()], 1), 1.6, 5).reshape(np.shape(s))-.5
        rise = (lambda s: 0.*np.asarray(s, float)) if not gate else (lambda s: .62*smooth((.5*gate[1]+.62-abs(np.asarray(s, float)-gate[0]))/.12))
        top = lambda s: ground+high+(.05 if tiled else .20)*bump(s)+rise(s)
        holes = [(gate[0]-.5*gate[1], gate[0]+.5*gate[1], ground-.05, ground+2.35)] if gate else []
        wall = adobe.Wall(a, b, ground, top, seed, 'rammed', .5, holes=holes)
        wall.build(mesh, back=thick)
        d = wall.d[:2]
        inward = -wall.out[:2]
        long = wall.long
        behind = adobe.Wall(b+inward*thick, a+inward*thick, ground, lambda s: top(long-np.asarray(s, float)), seed+30, 'rammed', .5, step=.07, holes=[(long-h[1], long-h[0], h[2], h[3]) for h in holes])
        behind.build(mesh)
        for q, w in ((a, -d), (b, d)):
            side = np.array([w[1], -w[0]])
            p, r = (q+inward*thick, q) if w@d < 0. else (q, q+inward*thick)
            del side
            adobe.Wall(p, r, ground, float(top(0. if w@d < 0. else long)), seed+7, 'rammed', .5, step=.05).build(mesh)
        for hole in holes:
            adobe.planks(mesh, wall, (hole[0], hole[1], ground, hole[3]), rng, 2, gate=True)
            adobe.lintel(mesh, wall, hole, rng, .34, .17)
        self.part(f'Yard wall | {k+1}', mesh)
        spans = [(0., long)] if not gate else [(gate[0]-.5*gate[1]-.62, gate[0]+.5*gate[1]+.62)]
        if tiled or gate:
            yaw = float(np.arctan2(d[1], d[0]))
            for s0, s1 in spans:
                n = int((s1-s0)/adobe.WIDE)
                for face in (0, 1):
                    way = yaw if face == 0 else yaw+np.pi
                    for j in range(n):
                        s = s0+(j if face == 0 else j+1)*adobe.WIDE
                        mid = a+d*s+inward*(.5*thick+(-.44 if face == 0 else .44))
                        v = int(rng.integers(5))
                        self.prototype(f'Cap {v}', lambda v=v: adobe.strip(self.own('cap', v), 1)).append([*mid, float(top(s))-.035+rng.normal(0., .006), way+rng.normal(0., .010), 1., 0., 0.])
                for j in range(int((s1-s0)/.36)+1):
                    s = min(s0+.02+.36*j, s1-.30)
                    v = int(rng.integers(4))
                    self.prototype(f'Ridge {v}', lambda v=v: adobe.ridge(self.own('ridge', v))).append([*(a+d*s+inward*.5*thick), float(top(s))+.150+rng.normal(0., .006), yaw, .92, 0., 0.])
        self.solid.append(city_ground.rectangle(.5*(a+b)+inward*.5*thick, d, (.5*long, .5*thick+.02)))

    # what stands and lies there

    def settled(self):
        rng = self.own('things')
        put, solid = self.put, self.solid
        # The well where the street is widest, with a trough beside it.
        at = np.array(SPOTS['well'])
        put('Well', lambda: market.well(self.own('well')), at, (.96, .28), tilt=False)
        solid.append([tuple(at+.92*np.array([np.cos(a), np.sin(a)])) for a in np.arange(12)*np.pi/6])
        put('Trough', lambda: street.trough(self.own('trough')), at+[2.3, 1.1], (.25, .97), .9)
        solid.append(city_ground.rectangle(at+[2.3, 1.1], (.25, .97), (.88, .32)))
        # The clerk's cloth before the wall that stands back.
        x, y = SPOTS['clerk']
        put('Shade', lambda: quarters.shade(self.own('shade')), (x, y), (-.02, -1.), tilt=False)
        put('Clerk chest', lambda: made.chest(self.own('clerk chest'), .86, .40, .42), (x+1.35, y+.95), (.1, 1.))
        solid.append(city_ground.rectangle((x+1.35, y+.95), (.1, 1.), (.46, .24)))
        for px in (-1.45, 1.45):
            for py in (-1.65, 1.65):
                solid.append(city_ground.rectangle((x+px, y+py), (1., 0.), (.09, .09)))
        z = float(self.land.height(x-1.40, y-1.62))
        self.hang((x-1.28, y-1.60, z+1.86), (0., 1.))
        # Beds along the walls, their heads all one way or the other.
        dyes = [[.150, .135, .115], [.125, .090, .060], [.235, .200, .150], [.112, .124, .136], [.170, .125, .080], [.190, .175, .150]]
        beds = [(-2.55, -23.65, 1, 'spread'), (-2.45, -21.6, 0, 'slept'), (-2.45, -18.3, 1, 'slept'), (-2.42, -26.0, 0, 'spread'),
                (3.05, -19.9, 0, 'spread'), (2.95, -21.9, 1, 'spread'), (2.75, -23.9, 0, 'bare'), (3.35, -12.8, 1, 'spread'), (3.40, -10.7, 0, 'slept'), (-2.05, -9.0, 1, 'slept'), (-2.0, -6.6, 0, 'bare')]
        for k, (bx, by, turn, state) in enumerate(beds):
            way = np.array([.06*np.sin(k*2.1), 1. if turn else -1.])
            west = bx < 0.
            kind = f'Bed {state} {k % 6}' if state != 'bare' else 'Bed bare'
            dye = dyes[k % len(dyes)]
            # The wall lies to the left of somebody who looks along the bed, or to its right.
            put(kind, lambda dye=dye, state=state, kind=kind: quarters.bed(self.own(kind), dye, state), (bx, by), way if west == bool(turn) else way)
            self.lies(k+1, np.array([bx, by]), way, west)
            put(f'Strewn {k % 3}', lambda k=k: quarters.strewn(self.own('strewn', k % 3)), (bx+(.75 if west else -.75), by), way)
        packs = [(-2.95, -24.8, 0), (-2.98, -22.75, 1), (-2.90, -19.15, 2), (3.45, -20.9, 1), (3.35, -22.9, 0), (3.72, -11.7, 2), (-2.30, -7.8, 0), (-2.35, -10.3, 1), (3.1, -24.9, 2)]
        for k, (px, py, n) in enumerate(packs):
            put(f'Pack {n}', lambda n=n: wares.bundle(self.own('pack', n), ((.44, .28, .20), (.36, .30, .24), (.50, .25, .17))[n], ((.22, .175, .115), (.165, .115, .075), (.27, .225, .155))[n]), (px, py), (np.cos(k), np.sin(k)))
        for k, (px, py) in enumerate(((-2.75, -25.2), (3.3, -19.1), (3.6, -13.9), (-2.2, -5.5))):
            put(f'Blanket roll {k % 2}', lambda k=k: quarters.rolled(self.own('roll', k % 2), dyes[(k*3+1) % 6]), (px, py), (np.cos(2.*k), np.sin(2.*k)))
        self.leaning(rng)
        # A seat of mud and stones is built against the wall beside Adam's bed, and one before the last house.
        for name, a, b, s in (('seat-by-the-bed', *WALLS[0][:2], 7.2), ('seat-by-the-last-house', *HOUSES['last'][:2], 4.75)):
            self.poyo(name, a, b, s)
        # The fire in the middle of it all, and what is cooked there.
        fx, fy = SPOTS['fire']
        put('Hearth', lambda: quarters.hearth(self.own('hearth')), (fx, fy), (1., 0.))
        z = float(self.land.height(fx, fy))
        put('Pot', lambda: quarters.pot(self.own('pot')), (fx+.17, fy+.10), (1., .3), lift=.085)
        self.fires.append([fx-.05, fy-.04, z+.085, .30])
        self.smokes.append([fx, fy, z+.6, .25])
        solid.append([(fx+.55*np.cos(a), fy+.55*np.sin(a)) for a in np.arange(10)*np.pi/5])
        put('Faggot', lambda: quarters.faggot(self.own('faggot')), (fx+1.35, fy+.75), (.8, .6))
        put('Faggot 2', lambda: quarters.faggot(self.own('faggot', 2)), (fx+1.55, fy+.25), (.4, .9))
        # What they sit on, at the fire and round the place where two of them fight for sport.
        bx, by = SPOTS['bout']
        for k, q in enumerate(((fx-.95, fy+.75), (fx+1.05, fy-.85), (bx-2.75, by-2.5), (bx+3.35, by+1.9), (bx+3.10, by+3.2), (bx-2.9, by+3.5))):
            put(f'Block {k % 3}', lambda k=k: tackle.block(self.own('block', k % 3), (.36, .30, .42)[k % 3], (.16, .19, .15)[k % 3]), q, (np.cos(k), np.sin(k)))
            self.small.append([q[0]-.08, q[1]-.08, q[0]+.08, q[1]+.08])
            look = np.array([fx, fy] if k < 2 else [bx, by])-q
            self.sits(f'seat-on-a-block-{k+1}', f'Block {k % 3}', np.array(q)-.02*kit.unit(look), look, (.36, .30, .42)[k % 3], .13)
        put('Bench', lambda: made.form(self.own('bench'), 1.75, .42, .27), (bx-3.82, by-.1), (-.05, 1.))
        self.small.append([bx-3.95, by-1.0, bx-3.80, by+.80])
        for n, along in ((1, -.42), (2, .42)):
            self.sits(f'seat-on-the-bench-{n}', 'Bench', np.array([bx-3.82-.05*along, by-.1+along]), np.array([1., .05]), .42, .10)
        put('Cask', lambda: street.cask(self.own('cask')), (3.45, -8.9), (1., 0.), .86)
        for k, (cx, cy) in enumerate(((3.55, -14.6), (3.3, -17.0), (-2.5, -15.0))):
            put(f'Bags {k % 2}', lambda k=k: wares.bundle(self.own('bags', k % 2), ((.62, .40, .30), (.46, .36, .34))[k % 2], ((.17, .125, .080), (.25, .20, .14))[k % 2]), (cx, cy), (np.cos(2.*k+.6), np.sin(2.*k+.6)))
        solid.append(city_ground.rectangle((3.45, -8.9), (1., 0.), (.30, .30)))
        put('Bowl', lambda: self.dish(), (fx-.62, fy+.42), (1., 0.))
        put('Bowl', lambda: self.dish(), (fx-.20, fy-.80), (0., 1.))
        # Hurdles where the street comes in from the west, so that nobody drives through the sleepers.
        for n, q in enumerate(((-18.3, -42.0), (-17.4, -43.6), (-16.6, -45.3))):
            self.hurdle(np.array(q), (.45, -.89))
            solid.append(city_ground.rectangle(q, (.45, -.89), (.95, .10)))
        self.clutter(rng)
        for q in ((-12.9, 5.5), (-12.3, 7.2)):
            self.hurdle(np.array(q), (.31, .95))
            solid.append(city_ground.rectangle(q, (.31, .95), (.95, .10)))
        self.sherds(rng)

    def clutter(self, rng):
        """What belongs to the houses: water jars, firewood, baskets, a ladder and a broom."""
        for k, (x, y, size) in enumerate(((5.75, 15.7, .150), (6.05, 15.25, .128), (5.45, 15.35, .112), (8.3, 17.9, .140), (-2.62, -12.0, .135), (-2.60, -11.55, .110), (-3.35, -2.55, .140), (4.2, 5.7, .150), (4.2, 5.2, .118),
                                                  (-2.95, 16.9, .130), (.2, 29.9, .145), (.42, 30.3, .115), (11.1, 14.8, .150), (-6.6, -39.6, .14), (2.2, -30.6, .13))):
            self.put(f'Jar {k % 4}', lambda k=k: quarters.jar(self.own('jar', k % 4), .13), (x, y), (np.cos(1.7*k), np.sin(1.7*k)), size/.13)
        for k, (x, y, way) in enumerate(((-3.45, 11.6, (0., 1.)), (6.15, .5, (0., 1.)), (10.9, 20.6, (.03, 1.)), (3.0, -28.5, (-.05, 1.)))):
            self.put(f'Billets {k % 2}', lambda k=k: made.billets(self.own('billets', k % 2)), (x, y), way)
            self.solid.append(city_ground.rectangle((x, y), way, (.52, .30)))
        for k, (x, y) in enumerate(((-2.95, 18.3), (4.1, 9.5), (10.9, 17.6), (3.55, -15.0))):
            self.put(f'Basket {k % 2}', lambda k=k: street.basket(self.own('basket', k % 2)), (x, y), (np.cos(k), np.sin(k)))
        for k, (x, y, side) in enumerate(((-3.86, 7.9, 1.), (4.38, 8.7, -1.))):
            z = float(self.land.height(x+side*.6, y))
            self.prototype('Ladder', lambda: made.ladder(self.own('ladder'), (0., -.62, 0.), (0., -.06, 2.75)))
            self.patches['Ladder'].append([x, y, z, float(np.arctan2(0., -side)+.5*np.pi)*1., 1., 0., 0.])
        # What they have washed hangs between two poles near the well, and cloaks hang on pegs in the wall.
        self.put('Washing', lambda: quarters.washing(self.own('washing')), (8.7, 13.9), (.20, .98), tilt=False)
        for k, (x, y, along) in enumerate(((-3.27, -22.9, 1.), (-3.05, -15.0, 1.), (4.08, -12.2, -1.), (3.70, -19.0, -1.))):
            z = float(self.land.height(x, y))+1.62
            self.prototype(f'Cloak {k % 3}', lambda k=k: self.cloak(k % 3))
            self.patches[f'Cloak {k % 3}'].append([x, y, z, along*.5*np.pi, 1., 0., 0.])
        for x, y, side in ((-3.18, -20.95, 1.), (-3.16, -20.80, 1.), (3.80, -21.2, -1.)):
            z = float(self.land.height(x+side*.3, y))
            self.prototype('Crutch', lambda: quarters.leant(quarters.crutch(self.own('crutch')), (0., 0., 0.), (0., -.26, 1.2)))
            self.patches['Crutch'].append([x+side*.30, y, z, float(np.arctan2(0., -side)+.5*np.pi), 1., 0., 0.])
        fx, fy = SPOTS['fire']
        for x, y, a in ((fx-.48, fy+.40, .4), (fx-.08, fy-.88, 2.1)):
            self.put('Spoon', lambda: wares.spoon(self.own('spoon')), (x, y), (np.cos(a), np.sin(a)), lift=.012)
        # Horses stood here yesterday, and nobody has swept.
        for k, (x, y) in enumerate(((1.7, -5.8), (-.6, 8.9), (2.1, 9.8), (.8, 21.2), (3.4, 26.3), (8.8, 35.4), (14.2, 38.6), (.2, -26.4), (-3.4, -33.4), (-7.6, 5.4), (4.7, 21.9), (6.0, 31.7))):
            self.put(f'Dung {k % 3}', lambda k=k: street.dung(self.own('dung', k % 3), False), (x, y), (np.cos(3.*k), np.sin(3.*k)), .72+.05*(k % 5))
        for x, y in ((-1.2, 25.9), (4.15, 11.2)):
            self.put('Straw heap', lambda: quarters.strewn(self.own('straw heap'), 1.1, .9), (x, y), (1., .3))

    def cloak(self, n):
        """One on its peg. The wall is behind it at positive y."""
        rng = self.own('cloak', n)
        mesh = quarters.cloak(rng, ([.120, .105, .088], [.155, .098, .058], [.104, .110, .114])[n], (1.06, 1.14, .98)[n], (3.4, 4.2, 3.8)[n])
        made.leg(mesh, [0., .07, -.01], [0., -.075, .018], .011, adobe.GREY, rng, around=8)
        return mesh

    def lies(self, n, middle, way, west, long=1.86):
        """Somebody can lie on this straw: his head is where the bundle is."""
        way = kit.unit(way)
        front = np.array([-way[1], way[0]])
        front = front if (front[0] > 0.) == west else -front
        z = float(self.land.height(*middle))+.155
        hips, at = middle+way*.05, middle+way*.05+front*.30
        flat = lambda q: [round(float(v), 4) for v in q]
        self.seats.append(dict(id=f'camp-bed-{n}', house='camp', part=f'Straw {n}', sort='bed', at=[*flat(at), round(z, 4)], front=flat(front), edge=.12, feet=flat(at+front*.36),
                               sword=[flat(at+front*.50+way*.40), flat(at+front*.95+way*.90)], bed=dict(hips=[*flat(hips), round(z+.012, 4)], head=flat(-way), pillow=round(z+.085, 4), heels=[round(z-.045, 4), round(z-.050, 4)])))

    def poyo(self, name, a, b, s, long=1.30, deep=.44, high=.43):
        """A low bench before a wall, and where one sits on it."""
        a, b = np.array(a, float), np.array(b, float)
        d = kit.unit(b-a)
        out = np.array([d[1], -d[0]])
        at = a+d*s+out*(.5*deep-.07)
        hips = at+out*(.5*deep-.15)
        # So high above the ground where his feet stand, and not above what lies along the wall.
        z = float(self.land.height(*(hips+out*.37)))
        self.part(f'Bench | {name}', adobe.bench(self.own(name), long, deep, high).placed((*at, z), d))
        # He has to come close enough to sit down, so only the half at the wall is solid.
        for t in np.linspace(-.5*long+.08, .5*long-.08, 8):
            q = at+d*t-out*.12
            self.small.append([*(q-.08), *(q+.08)])
        self.sits(name, f'Bench | {name}', hips, out, high-.012, .15)

    def sits(self, name, part, hips, out, high, edge):
        """One place for one person: high is measured from where his feet stand."""
        out = kit.unit(np.asarray(out, float))
        side, feet = np.array([-out[1], out[0]]), hips+out*.37
        z = float(self.land.height(*feet))
        flat = lambda q: [round(float(v), 4) for v in q]
        self.seats.append(dict(id=f'camp-{name}', house='camp', part=part, sort='stool', at=[*flat(hips), round(z+high, 4)], front=flat(out), edge=edge,
                               feet=flat(feet), sword=[flat(hips+out*.46+side*.42), flat(hips+out*1.05+side*.92)]))

    @staticmethod
    def dish():
        mesh = kit.Mesh()
        kit.turned(mesh, (0., 0., 0.), [(0., 0.), (.045, 0.), (.050, .008), (.078, .030), (.084, .050), (.081, .052), (.074, .034), (.04, .014), (0., .012)], [.24, .165, .095], 'timber', 28, .6, soft=True)
        return mesh

    def leaning(self, rng):
        """Bows in their bags and arrows in theirs, leant against the walls."""
        stacks = [(-3.41, -25.15, 1.), (3.97, -17.55, -1.)]
        for k in range(11):
            x, y, out = stacks[0 if k < 7 else 1]
            y += .115*(k if k < 7 else k-7)
            z = float(self.land.height(x+out*.42, y))
            foot = np.array([x+out*rng.uniform(.34, .56), y+rng.normal(0., .06), z])
            head = np.array([x+out*.055, y+rng.normal(0., .10), z+1.86])
            n = k % 4
            name = f'Bow bag {n}'
            # All of them lean by the same angle, and the turn makes the rest.
            self.prototype(name, lambda n=n: quarters.leant(quarters.bow_bag(self.own('bow', n), 2 if n == 3 else 1), (0., 0., 0.), (0., -.40, 1.86)))
            way = head[:2]-foot[:2]
            self.patches[name].append([*foot, float(np.arctan2(way[1], way[0])+.5*np.pi), 1., 0., 0.])
        for k, (x, y, out) in enumerate(((-3.39, -24.20, 1.), (-3.39, -23.95, 1.), (3.99, -16.95, -1.), (3.99, -16.7, -1.))):
            z = float(self.land.height(x+out*.2, y))
            name = f'Arrow bag {k % 2}'
            self.prototype(name, lambda k=k: quarters.leant(tackle.arrows(self.own('arrows', k % 2)), (0., 0., 0.), (0., -.20, .74)))
            self.patches[name].append([x+out*.24, y, z, float(np.arctan2(0., -out)+.5*np.pi), 1., 0., 0.])

    def sherds(self, rng):
        """Bits of tile and stone at the foot of the walls, and pebbles in the dust."""
        x, y, i, j = spots(.75, (-24., 40., -52., 52.), 3301)
        look = self.land.form(x, y)
        foot = look['foot']
        on = (foot > .06) & (dice(i, j, 3303) < .10+.52*np.exp(-foot/.55)) & (self.land.inside(x, y) > -2.)
        for a, b, c, k, m in zip(x[on], y[on], look['z'][on], i[on], j[on]):
            n = int(dice(k, m, 3304)*9)
            size = .5+1.3*float(dice(k, m, 3305))**2
            self.prototype(f'Sherd {n}', lambda n=n: self.sherd(n)).append([a, b, c-.004, 6.28*float(dice(k, m, 3306)), size, 0., 0.])

    def sherd(self, n):
        rng, mesh = self.own('sherd', n), kit.Mesh()
        for _ in range(int(rng.integers(2, 5))):
            at = rng.normal(0., .09, 2)
            if n % 3 == 0:
                size, tone, kind = np.array([rng.uniform(.018, .045), rng.uniform(.014, .03), .0062]), adobe.burnt(rng), 'clay'
            else:
                size, tone, kind = np.array([rng.uniform(.010, .032), rng.uniform(.009, .024), rng.uniform(.006, .015)]), kit.paint([.42, .36, .27], rng, 1, .2, .05)[0], 'limestone'
            a = rng.uniform(0., 6.28)
            axes = kit.heading((np.cos(a), np.sin(a)))@adobe.turned(rng, .22)
            kit.boxes(mesh, [[*at, .35*size[2]]], size, tone, rng, axes[None], float(size.min()*.45), kind, .95, small=True)
        return mesh

    # what grows

    def growth(self):
        land = self.land
        box = (-26., 42., -54., 58.)
        rows = []

        def add(kinds, x, y, size, turn, sink=.02):
            rows.append((np.asarray(kinds, object), np.asarray(x, float), np.asarray(y, float), np.asarray(size, float), np.asarray(turn, float), np.full(len(x), -sink)))
        kinds, x, y, size, turn = zip(*TREES)
        add(kinds, x, y, size, turn, .08)
        # Weeds where nobody treads: at the foot of the walls and in the corners.
        x, y, i, j = spots(.62, box, 3401)
        look = land.form(x, y)
        foot, deep = look['foot'], land.inside(x, y)
        patch = smooth((.6*blots(plain.flat(x, y), 4.6, 3402)+.4*blots(plain.flat(x, y), 1.4, 3403)-.52)/.06)
        beds = np.min([np.hypot(x-q[0], (y-q[1])*.8) for q in ((-2.5, -23.), (-2.5, -20.5), (3., -21.5), (3.4, -11.8), (-2.1, -8.), SPOTS['clerk'], SPOTS['well'])], 0)
        road = np.full(len(x), 9.)
        on, off, _ = land.road().near(x, y, 9.)
        road[on] = abs(off)
        much = patch*np.where(foot < .55, .62, .14)*(foot > .10)*(beds > 1.7)*(road > 2.7)*np.where(foot < .75, 1., .10)
        on = dice(i, j, 3404) < much
        kind = choose(({'mallow': .30, 'brome': .70}, ), (1.+0.*x, ), dice(i, j, 3405))
        add(kind[on], x[on], y[on], .62+.62*dice(i, j, 3406)[on], 6.28*dice(i, j, 3407)[on])
        # Dry grass, thick where the earth is not trodden.
        for cell, most, salt in ((.24, 9., 3411), (.42, 30., 3421)):
            x, y, i, j = spots(cell, (-60., 80., -80., 90.) if most > 10. else box, salt)
            look = land.form(x, y)
            far = self.near(x, y)
            grass = smooth((.52-look['bare'])/.30)*(look['foot'] > .07)*smooth((blots(plain.flat(x, y), 2.3, 3412)-.30)/.3)*(far < most)*((far >= 9.) if most > 10. else 1.)*(1.-.75*look['plough'])
            on = dice(i, j, salt+2) < .85*grass
            kind = np.where(dice(i, j, salt+3) < .72, 'brome', 'feather-grass')
            add(kind[on], x[on], y[on], .45+.60*dice(i, j, salt+4)[on], 6.28*dice(i, j, salt+5)[on], .01)
        # Holm oaks stand alone in the fields, as they do there to this day.
        x, y, i, j = spots(34., (-420., 420., -420., 420.), 3431)
        far = np.hypot(x, y)
        # None stands where the evening sun comes in.
        on = (dice(i, j, 3432) < .30) & (far > 85.) & (land.inside(x, y) < -30.) & (abs(np.arctan2(y-2., .4-x)-.32) > .16)
        add(np.where(dice(i, j, 3433)[on] < .5, 'holm-oak', 'holm-oak-old'), x[on], y[on], .75+.45*dice(i, j, 3434)[on], 6.28*dice(i, j, 3435)[on], .10)
        plants = tuple(np.concatenate(q) for q in zip(*rows))
        self.plants = wood.sized(wildwood.rows(land, plants))
        self.tall = tuple(v[np.isin(plants[0], list(wildwood.STEMS))] for v in plants)
        print('plants', len(self.plants), {k: int((plants[0] == k).sum()) for k in sorted(set(plants[0]))}, flush=True)

    # how he walks there

    def site(self):
        self.level()
        lo, hi = ROOM
        n = (np.round((hi-lo)/PITCH)+1).astype(int)
        x, y = np.meshgrid(lo[0]+np.arange(n[0])*PITCH, lo[1]+np.arange(n[1])*PITCH)
        z = tread.lifted(self.land, self.land.height(x, y), lo, PITCH)
        shut = np.asarray(city_ground.drawn(self.solid, 1, None, lo, hi, PITCH)).T > 0
        shut[:2], shut[-2:], shut[:, :2], shut[:, -2:] = True, True, True, True
        i, j = np.where(shut)
        boxes = np.array(wood.merged(i, j, PITCH))+np.tile(lo, 2)
        kinds, sx, sy, size = self.tall[:4]
        half = .86*size*np.array([wildwood.STEMS[k] for k in kinds])
        on = (sx > lo[0]+1.) & (sx < hi[0]-1.) & (sy > lo[1]+1.) & (sy < hi[1]-1.)
        boxes = np.concatenate([boxes, np.stack([sx-half, sy-half, sx+half, sy+half], 1)[on], np.array(self.small)])
        for q in self.seats:
            x_, y_ = q['feet']
            far = np.hypot(np.maximum(np.maximum(boxes[:, 0]-x_, x_-boxes[:, 2]), 0.), np.maximum(np.maximum(boxes[:, 1]-y_, y_-boxes[:, 3]), 0.)).min()
            if far < .23:
                print('nobody can stand before', q['id'], round(float(far), 2))
        self.planted(self.plants)
        eye = [.4, -16., float(self.land.height(.4, -16.))+1.6]
        spots_ = {k: [*v, round(float(self.land.height(*v)), 3)] for k, v in SPOTS.items()}
        (self.folder/'spots.json').write_text(json.dumps(dict(spots_, seats=self.seats), indent=1), encoding='utf-8')
        site = dict(place=PLACE, stands=self.stands.tolist(), lower=lo.tolist(), pitch=PITCH, shape=[int(v) for v in n], clear=.35,
                    fires=np.round(self.fires, 3).tolist(), smokes=np.round(self.smokes, 3).tolist(), lamps=np.round(self.lamps, 3).tolist(), seats=city_build.rounded(self.seats),
                    height_mm=np.rint(1000.*z).astype(int).ravel().tolist(), barriers=np.round(boxes, 3).tolist(), plants=list(self.plants),
                    patches={k: np.round(np.array(v, float), 4).tolist() for k, v in sorted(self.patches.items())})
        return site, dict(eye=eye, aim=[.6, 6., eye[2]])


#: The name of the place in the game.
PLACE = 'camp'
STEPS = ('earth', 'walls', 'settled', 'growth')


def main():
    global PLACE
    if '--as' in sys.argv:
        # for a game that does not know the place yet
        k = sys.argv.index('--as')
        PLACE = sys.argv[k+1]
        del sys.argv[k:k+2]
    clock = time.time()
    scene = Camp(sys.argv[1])
    for step in STEPS:
        getattr(scene, step)()
        print(f'{step:8} {time.time()-clock:6.1f} s', sum(len(p[1][1]) for p in scene.parts), flush=True)
    scene.write()
    print(f'done {time.time()-clock:.1f} s')
    return scene


if __name__ == '__main__':
    main()
