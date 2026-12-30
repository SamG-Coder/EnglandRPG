"""What people have put on the land: the houses outside the ditch with what lies
before their doors, the boats in the bay and at the landing, and the things that
stand about in the two courts of the castle."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import boulders  # noqa: E402
import croft  # noqa: E402
import garden  # noqa: E402
import ground as city_ground  # noqa: E402
import quay  # noqa: E402
import street  # noqa: E402

# Boats: place, which way the stem looks, length, breadth, whether it floats
BOATS = [((-10.5, 88.5), (.62, .78), 6.2, 1.75, False), ((-14.2, 93.0), (.75, .66), 5.8, 1.7, False), ((33.4, -45.8), (.84, -.55), 9.4, 2.3, True),
         ((27.6, -44.6), (.70, -.71), 5.9, 1.7, False)]


def settle(place):
    """All of it. place is the builder, see urquhart.py."""
    for k, home in enumerate(place.land.homes):
        house(place, k, *home)
    boats(place)
    courts(place)


def house(place, k, at, d, level, long, deep, seed):
    rng = place.lone('house', k)
    side = np.array([-d[1], d[0]])
    there = lambda u, v: at+u*d+v*side
    h = croft.House(rng, long, deep, rng.uniform(1.24, 1.42), (4.1 if long < 10. else 4.5) if long < 15. else 5.2, rng.uniform(-.16, .02)*long, seed)
    low = lambda u, v: float(place.land.height(*there(u, v)))-level
    mesh = h.build(low)
    place.part(f'House {k+1}', mesh.placed((*at, level), d))
    yaw = float(np.arctan2(d[1], d[0]))
    for x, y, z, turn, size in h.stones:
        n = int(rng.integers(boulders.MANY))
        place.prototype(f'Boulder {n:02}', lambda n=n: boulders.boulder(place.own('boulder', n), n)).append([*there(x, y), level+z, yaw+turn, size, 0., 0.])
    place.smokes.append([*there(*h.smoke[:2]), level+float(h.smoke[2]), float(rng.uniform(.35, .8))])
    ring = h.outline(np.linspace(0., 2.*np.pi, 40), .06)
    place.solid.append([there(*q) for q in ring])
    # peat, wood, a midden and a tub before the door, not at every house alike
    door, front = h.door, -.5*deep
    spots = [('Peat stack', lambda: croft.peats(place.own('peats')), (door+3.4, front-.75), (1., .06), (1.25, .5)),
             ('Logs', lambda: street.logs(place.own('logs')), (door-2.6, front-.55), (1., 0.), (.5, .5)),
             ('Cask', lambda: street.cask(place.own('cask')), (door+1.25, front-.42), (1., .2), (.33, .33)),
             ('Basket', lambda: street.basket(place.own('basket')), (door-1.2, front-.36), (.4, 1.), (.25, .25))]
    for i, (name, make, (u, v), way, half) in enumerate(spots):
        if (seed+i) % 4 == 3 or abs(u) > .5*long+1.:
            continue
        q, way = there(u, v), way[0]*d+way[1]*side
        place.put(name, make, q, way)
        place.solid.append(city_ground.rectangle(q, way, half))
    # a plot with kale behind a dead hedge, where the ground lies easy
    if k in (0, 2, 4, 5):
        q = there(.5*long+5.4, front-1.2)
        for row in range(4):
            place.put(f'Kale {row % 2}', lambda row=row: garden.bed(place.own('kale', row % 2), 'kale', 5.4), q+(row*1.25-1.9)*side, d)
        plot(place, rng, q, d, side, 4.1, 3.6)


def plot(place, rng, at, d, side, half, deep):
    """Hurdles round a garden, with a gap to go in."""
    for along, across, long, off in ((d, side, half, deep), (side, d, deep, half)):
        n = int(round(2.*long/1.8))
        for s in (-1., 1.):
            for i in range(n):
                if s < 0. and along is d and i == 1:
                    continue
                q = at+s*off*across+along*(2*i+1-n)*long/n
                k = int(rng.integers(2))
                place.put(f'Hurdle {k}', lambda k=k: street.hurdle(place.own('hurdle', k)), q, along, 2.*long/n/1.85)
                place.solid.append(city_ground.rectangle(q, along, (long/n, .09)))


def boats(place):
    for k, (at, way, long, wide, afloat) in enumerate(BOATS):
        rng = place.lone('boat', k)
        mesh = quay.boat(rng, long, wide, .30*wide+.16, 5 if long < 8. else 7)
        way = np.asarray(way)/np.hypot(*way)
        if afloat:
            place.part(f'Boat {k+1}', mesh.placed((*at, 0.), way))
        else:
            # drawn up on the shingle, on its keel and one bilge
            stem, stern = (float(place.land.height(*(np.asarray(at)+s*.36*long*way))) for s in (1., -1.))
            v, f = mesh.arrays()
            v = v.copy()
            rise, heel = np.arctan2(stem-stern, .72*long), rng.choice([-1., 1.])*.20
            for k0 in (0, 3):
                x, y, z = v[:, k0].copy(), v[:, k0+1].copy(), v[:, k0+2].copy()
                y, z = y*np.cos(heel)-z*np.sin(heel), y*np.sin(heel)+z*np.cos(heel)
                x, z = x*np.cos(rise)-z*np.sin(rise), x*np.sin(rise)+z*np.cos(rise)
                v[:, k0], v[:, k0+1], v[:, k0+2] = x, y, z
            mesh.parts, mesh.faces = [v], [f]
            deep = .34*(.30*wide+.16)+.02
            place.part(f'Boat {k+1}', mesh.placed((*at, .5*(stem+stern)+deep), way))
        place.solid.append(city_ground.rectangle(at, way, (.5*long, .5*wide)))


def courts(place):
    """Casks, wood, a cart, hurdles and heaps in the lee of the walls."""
    rng = place.own('courts')
    rows = [('Logs', street.logs, (10.6, -21.6), (1., .05), (.5, .5)), ('Logs', street.logs, (11.7, -21.5), (1., .05), (.5, .5)), ('Cask', street.cask, (26.5, -10.6), (1., 0.), (.33, .33)),
            ('Cask', street.cask, (27.3, -10.7), (.5, 1.), (.33, .33)), ('Cask', street.cask, (31.2, -9.4), (.5, 1.), (.33, .33)), ('Basket', street.basket, (25.6, -10.7), (1., .3), (.25, .25)),
            ('Trough', street.trough, (-12.4, -14.8), (.6, .8), (.95, .34)), ('Cart', street.cart, (-7.4, -18.6), (.62, .78), (1.9, .85)), ('Logs', street.logs, (3.2, -52.6), (.67, .74), (.5, .5)),
            ('Logs', street.logs, (4.0, -51.8), (.67, .74), (.5, .5)), ('Cask', street.cask, (6.6, -54.0), (.67, .74), (.33, .33))]
    for name, make, at, way, half in rows:
        place.put(name, lambda: make(place.own(name)), np.asarray(at, float), way)
        place.solid.append(city_ground.rectangle(at, way, half))
    for k in range(5):
        at = np.array([-16.8+1.1*k, -40.+1.52*k])+rng.normal(0., .04, 2)
        place.put(f'Hurdle {k % 2}', lambda k=k: street.hurdle(place.own('hurdle', k % 2)), at, (.58, .81))
        place.solid.append(city_ground.rectangle(at, (.58, .81), (.92, .09)))
