"""The four places on the road north where one can sleep: a house by the stone cross
on the hill before Durham, one by the ferry over the Tweed, a yard by the Tay where
the carts end, and a turf hut on the pass. Each has a bed, a fire, a trough and a pen
for a horse. docs/history/highland-road.md has what is known of such places."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import close  # noqa: E402
import cot  # noqa: E402
import cottage  # noqa: E402
import croft  # noqa: E402
import ground as city_ground  # noqa: E402
import indoors  # noqa: E402
import north  # noqa: E402
import steading  # noqa: E402
import stones  # noqa: E402
import boulders  # noqa: E402
import street  # noqa: E402
import yard  # noqa: E402
from homes import plan  # noqa: E402
from weather import noise, smooth  # noqa: E402

# Two houses of crucks, daub and straw that stand nowhere else.
COTS = {
    'cross': plan('Cross house', 12.4, 5.7, 5301, {
        'S': [('door', -2.55, -1.50, 0., 1.96), ('open', 1.10, 1.85, 1.05, 1.76), ('half', 4.05, 4.65, 1.06, 1.66)],
        'N': [('half', -4.90, -4.30, 1.12, 1.68), ('half', 2.40, 3.00, 1.10, 1.68)], 'E': [('open', -.32, .32, 1.14, 1.74)]}, (-3.60, -.85, 2.95),
        spring=2.42, pitch=1.07, drip=.39, wash=(.510, .425, .305), straw=(.312, .222, .124), vent=.85, ageing=.52, liggers=1, patch=('S', 3.1, 1.2, .8, .6)),
    'ferry': plan('Ferry house', 10.6, 5.5, 5302, {
        'S': [('door', -2.30, -1.30, 0., 1.90), ('half', 1.60, 2.25, 1.02, 1.62)],
        'N': [('half', .30, .90, 1.08, 1.64)], 'E': [('half', -.28, .28, 1.10, 1.62)], 'W': [('half', -.30, .24, 1.12, 1.62)]}, (-3.30, -.65, 2.60),
        spring=2.22, pitch=1.17, drip=.35, wash=(.375, .288, .198), straw=(.236, .172, .108), vent=.80, ageing=.86, liggers=2, patch=('S', -4.0, 1.1, .8, .7)),
}
WALL = .22


class Cot:
    """One of these as indoors.croft_room sees a house of the glen."""
    enter = True

    def __init__(self, kind, rng):
        self.spec = spec = COTS[kind]
        self.rng, self.seed = rng, spec.seed % 7
        x0, y0, x1, y1 = spec.bounds
        self.half = np.array([x1, y1])
        # croft_room takes the walls of turf from these two
        self.long, self.deep = 2.*(self.half[0]-WALL)+2.5, 2.*(self.half[1]-WALL)+1.96
        self.span = 2.*(self.half-WALL)+.14
        self.door = .5*sum(spec.holes['S'][0][1:3])
        self.smoke = np.array([spec.vent, .22, spec.spring+spec.pitch*self.half[1]+.2])
        self.couples = list(spec.frames[1:-1])
        self.stones = []

    def under(self, x, y):
        return self.spec.spring+self.spec.pitch*(self.half[1]-abs(y))-.28

    def build(self):
        mesh, self.boxes = cottage.cottage(self.spec, cot.COARSE, True)
        v, f = mesh.arrays()
        p = v[:, :3]
        inside = (abs(p[:, 0]) < self.half[0]-.10) & (abs(p[:, 1]) < self.half[1]-.08) & (p[:, 2] < self.spec.spring+self.spec.pitch*(self.half[1]-abs(p[:, 1]))+.16)
        q = p[inside]
        dark = smooth((q[:, 2]+.9*(noise(q, .9, 64)-.5)-1.35)/2.1)
        v[inside, 6:9] *= (1.-dark[:, None]*[.70, .74, .78]).astype('f4')
        mesh.parts, mesh.faces = [v], [f]
        return mesh

    def solid(self):
        return [((a, b), (c, b), (c, d), (a, d)) for a, b, c, d in self.boxes]

    def floor(self):
        a, b = self.half-WALL
        return [(-a, -b), (a, -b), (a, b), (-a, b)]

    def outline(self, a):
        """Its front, where croft_room asks for that of a house with round ends."""
        return np.stack([np.cos(a)*self.half[0], np.sin(a)*self.half[1]], -1)


def settle(place, first, last):
    """All that stands between these metres of the road."""
    for k, stop in enumerate(north.STOPS):
        if first < stop.s < last:
            built(place, k, stop, *place.land.steads[k])


def built(place, k, stop, at, d, level, long, deep, seed):
    rng = place.lone('stop', stop.name)
    side = np.array([-d[1], d[0]])
    there = lambda u, v: at+u*d+v*side
    yaw = float(np.arctan2(d[1], d[0]))
    if stop.kind in COTS:
        h = Cot(stop.kind, rng)
        mesh = h.build()
    else:
        h = croft.House(rng, long, deep, 1.44 if long > 9. else 1.30, 4.5 if long > 9. else 3.7, -.13*long, seed, True)
        mesh = h.build(lambda u, v: float(place.land.height(*there(u, v)))-level)
        for x, y, z, turn, size in h.stones:
            n = int(rng.integers(boulders.MANY))
            place.prototype(f'Shore stone {n:02}', lambda n=n: stones.red(place.own('shore stone', n), n)).append([*there(x, y), level+z, yaw+turn, size, 0., 0.])
    place.part(f'House | {stop.name}', mesh.placed((*at, level), d))
    place.smokes.append([*there(*h.smoke[:2]), level+float(h.smoke[2]), .6+.06*k])
    place.solid += [[tuple(there(*q)) for q in row] for row in h.solid()]
    indoors.croft_room(place, h, stop.name, f'{stop.name} | goods', (*at, level), d, stop.work)
    before(place, k, stop, h, rng, there, d, side, long, deep)


def before(place, k, stop, h, rng, there, d, side, long, deep):
    """The yard: fuel, a midden, a trough, hay, and a pen with an open side."""
    door, front = h.door, -.5*deep
    rows = [('Firewood', None, (door-1.9, front-.55), (1., .04), (.5, .5)), ('Cask', street.cask, (door+1.5, front-.45), (1., .2), (.33, .33)),
            ('Basket', street.basket, (door+2.2, front-.40), (.4, 1.), (.25, .25)), ('Trough', street.trough, (.5*long+2.6, front-2.1), (.95, .2), (.95, .34)),
            ('Hay', yard.hay, (.5*long+4.3, front+3.3), (1., .1), (1.25, 1.25)), ('Midden small', lambda r: steading.midden(r, 1.0, .42), (-.5*long-2.6, front+1.6), (.4, .9), (1.1, .9))]
    if stop.kind not in COTS:
        rows += [('Peat stack', None, (door-4.4 if long > 9. else door-2.9, front-1.0), (1., .06), (1.25, .5))]
    for name, make, (u, v), way, half in rows:
        q, way = there(u, v), way[0]*d+way[1]*side
        if make is None:
            place.pile(name, q, way)
        else:
            place.put(name, lambda make=make, name=name: make(place.own(name)), q, way)
        place.solid.append(city_ground.rectangle(q, way, half))
    # a pen of hurdles beside the house, open to the yard
    x, y = .5*long+1.2, front
    corners = [there(x, y+.4), there(x, y+6.2), there(x+6.0, y+6.2), there(x+6.0, y-.2), there(x+3.6, y-.2)]
    for a, b in zip(corners[:-1], corners[1:]):
        n = max(1, int(round(np.linalg.norm(b-a)/1.85)))
        for i in range(n):
            q, way = a+(b-a)*(i+.5)/n+rng.normal(0., .03, 2), (b-a)/np.linalg.norm(b-a)
            place.hurdle(q, way, np.linalg.norm(b-a)/n/1.85)
            place.solid.append(city_ground.rectangle(q, way, (.92, .09)))
    if stop.kind == 'cross':
        # the cross of stone on its steps, on the other side of the road
        q = place.land.beside_road(stop.s-26., -7.5)
        place.put('Stone cross', lambda: close.cross_on_steps(place.lone('stone cross')), q, d)
        place.solid.append(city_ground.rectangle(q, d, (1.3, 1.3)))


__all__ = ['settle', 'COTS']
