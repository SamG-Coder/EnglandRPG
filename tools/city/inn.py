"""An inn that one can walk into: a hall open to the roof with its hearth in
the middle of the floor, and a chamber with three beds behind a wall of studs.

All is measured in the house's own axes, x along the street and y away from
it. What the game has to know, where one sits, lies and warms himself, goes
into the scene with the house, so a second inn is one more line in plan.INNS."""
import json
from pathlib import Path

import numpy as np

import house
import kit
import market
import stone
import street
from house import Face, X, Y
from kit import OAK, UP
from weather import noise, smooth

SEATS = Path(__file__).parents[2]/'assets'/'life'/'seats.json'
FLOOR = .26                      # the trodden earth above the house's own zero
WALL = .19                       # from the face of a wall to its inner side
BENCH = .43                      # height of a bench
ENTRY = (1.30, 2.36)             # the street door
GAP = (3.45, 4.45)               # the way into the chamber
# what the prepared village lends, and the point that it is laid down by
FIRE = (-10.434, 15.522)
HEARTH = ['Hearth | '+name for name in ('Scuffed ash bed', 'Cinders and pale ash', 'Cleft wood and brush ends',
                                        'Lifted charcoal scales', 'Exposed ember cores', 'Heat fissures',
                                        'Sooted cooking pot')]
STOOL = 'west-5-stool-by-the-hearth'
BED = 'west-4-bed'
CHEST = ('Chest | rubbed lid, clenched strap ends and hasp', (-10.815, 17.24))


class Inn(house.House):
    def __init__(self, wide, rng, look):
        self.within = True
        rows = [dict(type='entry', a=ENTRY[0], b=ENTRY[1], lo=0., hi=2.02),
                dict(type='window', a=4.35, b=5.65, lo=.98, hi=1.92, shut='none'),
                dict(type='window', a=7.55, b=8.85, lo=.98, hi=1.92, shut='open'),
                dict(type='window', a=wide-2.45, b=wide-1.35, lo=.98, hi=1.84, shut='inside')]
        super().__init__(wide, rng, 1, 62, 'white', 0., ground=2.75, bays=4, brace='down', every=.62, louvre=True,
                         sides=(True, True), parts=[rows], look=look)
        self.rooms = []

    def settle(self):
        """Its timbers are seen from within too, and stand as they were cut."""

    @property
    def across(self):
        """Where the wall between hall and chamber stands."""
        return self.posts[3]

    def plinth(self):
        super().plinth()
        rng, w, d = self.rng, self.wide, self.deep
        x, y = np.meshgrid(np.linspace(.12, w-.12, int(w/.16)), np.linspace(.12, d-.12, int(d/.16)), indexing='ij')
        p = np.stack([x, y, 0.*x], -1)
        q = p.reshape(-1, 3)+self.shift
        slow, mid, fine = (noise(q, size, seed).reshape(x.shape) for size, seed in ((1.6, 61), (.5, 62), (.17, 63)))
        p[..., 2] = FLOOR+.020*(slow-.5)+.012*(mid-.5)+.005*(fine-.5)
        n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))
        fire = np.hypot(x-self.fire[0], y-self.fire[1])
        tone = np.array([.150, .114, .078])*(.72+.55*mid+.25*(fine-.5))[..., None]
        ash = np.exp(-(fire/.95)**2)[..., None]
        tone = tone+(np.array([.115, .105, .095])-tone)*.75*ash
        i, j = np.meshgrid(np.arange(x.shape[0]-1), np.arange(x.shape[1]-1), indexing='ij')
        a, m = (i*x.shape[1]+j).ravel(), x.shape[1]
        self.mesh.add(p, kit.unit(n), p[..., :2], tone, 'earth',
                      np.concatenate([np.stack([a, a+m, a+m+1], 1), np.stack([a, a+m+1, a+1], 1)]), .95)
        for _ in range(90):
            at = np.array([rng.uniform(.4, w-.4), rng.uniform(.4, d-.4), FLOOR+.006])
            if np.hypot(*(at[:2]-self.fire)) > 1.25:
                market.straw(self.mesh, at, rng, .42, 46)

    @property
    def fire(self):
        return np.array([5.75, .5*self.deep-.15])

    def roof(self, ends, louvre):
        super().roof(ends, louvre)
        rng, w, d = self.rng, self.wide, self.deep
        t, mid = np.tan(house.PITCH), .5*d
        low = self.eaves-house.EAVE*t+.17
        smoked = lambda k: self.oak(k)*[.80, .77, .73]
        # rafters go on from the ends that show under the eaves
        k = max(2, int(round(w/.46))+1)
        x = np.linspace(.12, w-.12, k)
        for y0, s in ((-house.EAVE, 1.), (d+house.EAVE, -1.)):
            a = np.stack([x, np.full(k, y0+s*.75), np.full(k, low-.125+.72*t)], 1)
            b = np.stack([x, np.full(k, mid-s*.02), np.full(k, self.ridge-.14)], 1)
            kit.beams(self.mesh, a, b, .10, .115, smoked(k), rng, up=X, cuts=3, hewn=.006)
        collar = self.eaves+.52*(self.ridge-self.eaves)
        half = (self.ridge-.14-collar)/t
        a = np.stack([x, np.full(k, mid-half), np.full(k, collar)], 1)
        kit.beams(self.mesh, a, a+Y*2.*half, .10, .115, smoked(k), rng, up=X, cuts=2, hewn=.005)
        kit.beams(self.mesh, [[.1, mid, collar-.13]], [[w-.1, mid, collar-.13]], .16, .15, smoked(1), rng, cuts=18,
                  hewn=.007)
        # ties from wall to wall, each with a post that carries the collars
        line = self.posts[1:-1]
        k = len(line)
        a = np.stack([line, np.full(k, .02), np.full(k, self.eaves-.06)], 1)
        kit.beams(self.mesh, a, a+Y*(d-.04), .25, .27, smoked(k), rng, cuts=12, hewn=.008, checks=2.,
                  bow=np.tile([[0., 0., .07]], (k, 1)))
        a = np.stack([line, np.full(k, mid), np.full(k, self.eaves+.12)], 1)
        b = a*[1., 1., 0.]+UP*(collar-.2)
        kit.beams(self.mesh, a, b, .19, .19, smoked(k), rng, up=X, cuts=4, hewn=.005)
        for s in (-1., 1.):
            foot = a*[1., 1., 0.]+UP*(collar-.95)
            kit.beams(self.mesh, foot, foot+X*s*.72+UP*.76, .13, .10, smoked(k), rng, up=Y, cuts=5,
                      bow=np.tile([[-s*.05, 0., .05]], (k, 1)), hewn=.004)
        # the gables from within
        for x0, n in ((.13, X), (w-.13, -X)):
            u = -Y if n[0] > 0. else Y
            o = np.array([x0, mid, self.eaves])
            kit.flat(self.mesh, [o-u*mid, o+u*mid, o+UP*(mid*t)], self.coat*[.62, .57, .50], 'render')

    def fit_out(self):
        """The wall of the chamber and all that stands in both rooms."""
        rng, d, x = self.rng, self.deep, self.across
        wall = Face(self, (x, 0., .22), Y, X, d, self.high[0]-.1)
        wall.frame(np.array([.11, 2.3, d-.11]), [dict(type='gap', a=GAP[0], b=GAP[1], lo=0., hi=1.98)], .6, None)
        # boards over the chamber, with joists below them
        z = self.eaves-.12
        k = int((self.wide-x)/.24)
        s = np.linspace(x-.1, self.wide-.1, k+1)
        a = np.stack([.5*(s[1:]+s[:-1]), np.full(k, .12), np.full(k, z)], 1)
        kit.beams(self.mesh, a, a+Y*(d-.24), np.diff(s)-.005, .028, self.oak(k), rng, cuts=4, edge=.004, hewn=.003)
        k = int(d/.52)
        y = np.linspace(.3, d-.3, k)
        a = np.stack([np.full(k, x+.02), y, np.full(k, z-.08)], 1)
        kit.beams(self.mesh, a, a+X*(self.wide-x-.12), .11, .13, self.oak(k), rng, up=Y, cuts=3, hewn=.005)

        self.seats, self.lent, self.shut = [], [], []
        f = self.fire
        self.kerb(f)
        self.lent += [(name, FIRE, f, 0.) for name in HEARTH]
        self.shut.append((f-[.72, .62], f+[.72, .62]))
        # a long table at the back with a bench on either side
        self.table((2.05, d-1.42), 2.5)
        self.bench('table', (2.05, d-.40), (0., -1.), 2.3, (-.55, .55))
        self.bench('table-front', (2.05, d-2.43), (0., 1.), 2.3, (-.5, .5))
        # a small one below the windows
        self.table((8.75, 1.0), 1.7)
        self.bench('window', (8.75, 1.98), (0., -1.), 1.6, (0.,))
        # by the fire
        self.bench('hearth', f+[1.55, .10], (-1., 0.), 1.7, (-.42, .42))
        self.lay(STOOL, 'inn-stool-1', f+[-.35, -1.42], 0.)
        self.lay(STOOL, 'inn-stool-2', f+[.25, 1.36], np.pi)
        # ale on its stand, and a shelf above it
        for y in (2.52, 3.38):
            market.lying(self.mesh, np.array([.72, y, FLOOR+.41]), rng, .80, .285, X)
        for y in (2.2, 3.7):
            for h in (.42, 1.02):
                kit.beams(self.mesh, [[h, y, FLOOR]], [[h, y, FLOOR+.16]], .08, .08, self.oak(1), rng, cuts=1)
        for h in (.42, 1.02):
            kit.beams(self.mesh, [[h, 1.98, FLOOR+.165]], [[h, 3.92, FLOOR+.165]], .10, .09, self.oak(1), rng, cuts=4,
                      hewn=.004)
        self.shut.append(((.15, 2.0), (1.12, 3.9)))
        kit.beams(self.mesh, [[.31, 1.95, FLOOR+1.45]], [[.31, 3.95, FLOOR+1.45]], .24, .03, self.oak(1), rng, cuts=5,
                  hewn=.003)
        for y in (2.15, 3.75):
            kit.beams(self.mesh, [[.18, y, FLOOR+1.18]], [[.36, y, FLOOR+1.42]], .05, .05, self.oak(1), rng, cuts=1)
        for y, r, kind in ((2.15, .075, 'jug'), (2.42, .07, 'jug'), (2.68, .085, None), (3.0, .07, 'jug'),
                           (3.3, .09, None), (3.62, .06, None)):
            street.pot(self.mesh, np.array([.32, y, FLOOR+1.466]), r, rng, kind)
        # wood for the night, and what the floor is strewn from
        self.mesh.join(street.logs(rng, .8, 22).placed((8.35, d-.62, FLOOR), (1., 0.)))
        self.mesh.join(street.basket(rng, .36, .26).placed((9.35, d-.55, FLOOR), (1., 0.)))
        self.shut.append(((7.85, d-1.05), (9.68, d-.1)))
        # the chamber
        for k, y in enumerate((.80, 2.84, 4.88)):
            self.lay(BED, f'inn-bed-{k+1}', (self.wide-WALL-1.06, y), np.pi)
        self.lent.append((*CHEST, (x+.55, .80), np.pi*.5))
        self.shut.append(((x+.15, .1), (x+.95, 1.40)))
        self.lent.append((*CHEST, (3.95, .52), np.pi))
        self.shut.append(((3.35, .15), (4.55, .95)))
        # the walls that one could walk through, but for their doorways
        for a, b in ((0., ENTRY[0]+.06), (ENTRY[1]-.06, self.wide)):
            self.shut.append(((a, -.10), (b, .24)))
        for a, b in ((0., GAP[0]+.06), (GAP[1]-.06, d)):
            self.shut.append(((x-.16, a), (x+.16, b)))
        # the open door takes a strip of the floor
        self.shut.append(((ENTRY[0]-.10, .1), (ENTRY[0]+.08, 1.12)))
        self.smoke_stain()
        self.stake()

    def kerb(self, f):
        """Stones set on edge round the fire."""
        rng = self.rng
        for u, n, long, far in ((X, Y, 1.44, .58), (X, -Y, 1.44, .58), (Y, X, 1.0, .68), (Y, -X, 1.0, .68)):
            s = -.5*long
            while s < .5*long-.03:
                w = min(rng.uniform(.12, .24), .5*long-s)
                c = np.append(f, FLOOR+.028)+u*(s+.5*w)+n*(far+rng.normal(0., .008))
                lean = kit.unit(np.array([u+n*rng.normal(0., .07), UP+n*rng.normal(0., .09)+u*rng.normal(0., .05)]))
                kit.boxes(self.mesh, [c], [.5*w-.005, .055+rng.uniform(-.008, .010), .050+rng.uniform(-.016, .012)],
                          kit.paint(stone.LIME*[.27, .235, .205], rng, 1, .20, .03), rng,
                          np.stack([lean[0], kit.unit(np.cross(lean[1], lean[0])), lean[1]], 1), .018, 'limestone')
                s += w

    def smoke_stain(self):
        """Smoke of an open fire blackens the roof and the upper walls."""
        v, _ = self.mesh.arrays()
        p = v[:, :3]
        within = (p[:, 0] > .04) & (p[:, 0] < self.wide-.04) & (p[:, 1] > .10) & (p[:, 1] < self.deep-.10)
        within &= p[:, 2] > 1.2
        q = p[within]
        cloud = noise(q+self.shift, .9, 64)
        near = np.where(q[:, 0] < self.across, 1., .35)
        dark = near*smooth((q[:, 2]+.9*(cloud-.5)-1.55)/2.3)
        v[within, 6:9] *= (1.-dark[:, None]*[.74, .77, .80]).astype('f4')

    def table(self, at, long):
        rng = self.rng
        at = np.array([*at, FLOOR])
        self.mesh.join(street.table(rng, long, .72, .75).placed(at, (1., 0.)))
        top = at+UP*.768
        # his knees go under its edge
        half = np.array([.5*long-.05, .24])
        self.shut.append((at[:2]-half, at[:2]+half))
        for s in np.arange(-.5*long+.3, .5*long-.15, .58):
            y = rng.choice([-.2, .19])+rng.normal(0., .02)
            market.bowl(self.mesh, top+[s, y, 0.], rng, rng.uniform(.065, .085))
            if rng.random() < .6:
                market.bowl(self.mesh, top+[s+.17, y*.6, 0.], rng, .042, 1.5)
        for s in (-.22, .18):
            market.loaf(self.mesh, top+[s*long, rng.normal(0., .05), 0.], rng, .085, np.array([.30, .185, .085]))
        street.pot(self.mesh, top+[.02, .03, 0.], .085, rng, 'jug')

    def bench(self, name, at, front, long, places):
        """A plank on four legs, and where people sit on it."""
        rng, front = self.rng, np.array([*front, 0.])
        along = np.array([-front[1], front[0], 0.])
        c = np.array([*at, FLOOR+BENCH-.022])
        kit.beams(self.mesh, [c-along*.5*long], [c+along*.5*long], .29, .044, self.oak(1), rng, cuts=7, edge=.007,
                  hewn=.005, checks=1.5)
        for s in (-.5*long+.22, .5*long-.22):
            for t in (-1., 1.):
                kit.rods(self.mesh, [c+along*(s*1.06)+front*t*.15-UP*(BENCH-.022)], [c+along*s+front*t*.075],
                         .024, self.oak(1), 'timber', 9, tip=.85)
        for k, s in enumerate(places):
            p = c+along*s
            feet = p+front*.375
            hilt = feet+along*(.42 if s >= 0. else -.42)-front*.22
            point = hilt+along*(.8 if s >= 0. else -.8)
            self.seats.append(dict(id=f'inn-{name}-{k+1}', house='inn', part='Inn', sort='stool',
                                   at=[*p[:2], FLOOR+BENCH], front=front[:2], edge=.14, feet=feet[:2],
                                   sword=[hilt[:2], point[:2]]))

    def lay(self, seat, name, at, turn):
        """A stool or a bed of the village, laid down here with its seat."""
        old = next(s for s in json.loads(SEATS.read_text(encoding='utf8')) if s['id'] == seat)
        c, s = np.cos(turn), np.sin(turn)
        spin = np.array([[c, -s], [s, c]])
        lies = old.get('bed')
        # its floor there is what its feet stand on
        base = np.array(old['at'][:2]) if not lies else np.array([lies['hips'][0], lies['hips'][1]+.02])
        drop = FLOOR-self.FLOORS[old['house']]
        flat = lambda p: spin@(np.array(p[:2])-base)+at
        new = dict(id=name, house='inn', part=old['part'], sort=old['sort'], at=[*flat(old['at']), old['at'][2]+drop],
                   front=spin@np.array(old['front'], float), edge=old['edge'], feet=flat(old['feet']),
                   sword=[flat(p) for p in old['sword']])
        if lies:
            new['bed'] = dict(hips=[*flat(lies['hips']), lies['hips'][2]+drop], head=spin@np.array(lies['head'], float),
                              pillow=lies['pillow']+drop, heels=[z+drop for z in lies['heels']])
            # the map of what is shut rounds outward, and he has to get by in front
            half, front = np.array([1.03, .43]), np.round(new['front'])
            self.shut.append((np.array(at)-half-.05*front, np.array(at)+half-.05*front))
        self.seats.append(new)
        self.lent.append((old['part'], (*base, self.FLOORS[old['house']]), np.array(at), turn))

    # height of the floors in the houses that lend things
    FLOORS = {'west-5': 0., 'west-4': -.5}

    def stake(self):
        """The ale-stake over the door, a pole with a bush of leaves. London
        let such poles reach seven feet over the street, no more."""
        rng = self.rng
        a, b = np.array([ENTRY[0]-.35, .1, 2.62]), np.array([ENTRY[0]-.35, -1.75, 3.02])
        kit.rods(self.mesh, [a], [b], .032, OAK*1.05, 'bark', 9, tip=.8, rng=rng)
        c = b-Y*-.06-UP*.10
        k = 420
        way = kit.unit(rng.normal(0., 1., (k, 3)))
        p = c+way*[.23, .23, .27]*rng.uniform(.35, 1., (k, 1))
        kit.rods(self.mesh, np.repeat(c[None], 70, 0), p[:70], .003, OAK*.8, 'bark', 5, rng=rng)
        u = kit.unit(np.cross(way, rng.normal(0., 1., (k, 3))))
        v = kit.unit(np.cross(way, u)+way*.5)
        s = rng.uniform(.022, .042, (k, 1))
        leaf = np.stack([p-v*s, p+u*s*.72, p+v*s*1.1, p-u*s*.72], 1)
        tone = kit.paint([.060, .092, .034], rng, k, .28, .10)
        kit.flat(self.mesh, leaf, tone, 'plain', .55)
        kit.flat(self.mesh, leaf[:, ::-1]-way[:, None]*.0008, tone*1.2, 'plain', .6)

    # what the game asks

    def free(self):
        """The floor of both rooms and the way in from the street, as corners."""
        d, x = self.deep, self.across
        return [((WALL, WALL), (x, d-WALL)), ((x, WALL), (self.wide-WALL, d-WALL)),
                ((ENTRY[0]+.06, -.62), (ENTRY[1]-.06, .3))]

    def stands(self):
        """Where the host, his guests and those before the door stand, and
        which way they look."""
        x, y = self.fire
        return ([((1.72, 2.90), (1., 0.))], [((x-1.25, y+.75), (.86, -.51)), ((x-1.2, y-.75), (.86, .51)),
                                             ((x+1.45, y+1.75), (-.51, -.86)), ((self.across-.75, 2.9), (-1., 0.))],
                [((x, -.55), (0., -1.)) for x in (ENTRY[1]+.55, ENTRY[1]+1.25, ENTRY[0]-.75)])

    def interiors(self):
        """What the eye gets used to in each room, and where its light comes
        from: the middle of an opening, half its width and half its height."""
        d, x = self.deep, self.across
        hole = lambda a, b, lo, hi, y=-.05: [.5*(a+b), y, .22+.5*(lo+hi), .5*(b-a)-.06, 0., .5*(hi-lo)]
        hall = [hole(*ENTRY, 0., 2.0), hole(4.35, 5.65, .98, 1.92), hole(7.55, 8.85, .98, 1.92)]
        inner = [hole(self.wide-2.45, self.wide-1.35, .98, 1.84),
                 [x, .5*sum(GAP), .22+.99, 0., .5*(GAP[1]-GAP[0])-.05, .99]]
        return [dict(center=[.5*(WALL+x), .5*d, FLOOR+1.72], half=[.5*(x-WALL), .5*d-WALL, 2.1], stops=3.6,
                     openings=hall),
                dict(center=[.5*(self.wide+x), .5*d, FLOOR+1.2], half=[.5*(self.wide-x)-.12, .5*d-WALL, 1.45],
                     stops=4.4, openings=inner)]
