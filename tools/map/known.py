"""What the game knows of its places, all in the metres of the way between them:
east and north, with the village and York moved to where they join it."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
LIFE = ROOT/'assets'/'life'
sys.path += [str(ROOT/'tools'/'way'), str(ROOT/'tools'/'city')]
import land  # noqa: E402
import path as ways  # noqa: E402
import plan  # noqa: E402
import town  # noqa: E402
import way  # noqa: E402


def read(name):
    return json.loads((LIFE/name).read_text(encoding='utf-8'))


def shifts():
    """What has to be added to a point of each place, as the game joins them."""
    locks = {(q['from'], q['to']): q['shift'] for q in read('roads.json')['locks']}
    return {'way': (0., 0.), 'wharram': tuple(locks['wharram', 'way'][:2]), 'york': tuple(-v for v in locks['way', 'york'][:2])}


SHIFT = shifts()


def here(place, points):
    return np.asarray(points, float)+SHIFT[place]


def village():
    """Lanes and houses of the village."""
    d = read('places.json')
    lanes = {q['name']: here('wharram', q['points']) for q in d['lanes']}
    houses = {}
    for h in d['houses']:
        at = h.get('at') or np.mean([p[0] for k in ('bed', 'table') for p in h.get(k, [])], 0)
        houses[h['id']] = here('wharram', at)
    spots = {p['id']: here('wharram', p['at']) for p in d['places']}
    rows = np.array(read('pond.json')['shores'])
    pond = here('wharram', np.concatenate([rows[:, [1, 0]], rows[::-1][:, [2, 0]]]))
    return dict(lanes=lanes, houses=houses, spots=spots, pond=pond)


def road():
    """The road from the end of the village's lane to Monk Bar."""
    return np.concatenate([way.ROAD.points[::4], here('york', plan.ROAD[::-1])[2:], here('york', [(0., 0.)])])


def bridge():
    """The house doors, the mill and the chapel of Stamford Bridge."""
    d = read('stamford-places.json')
    return {q['name']: np.array(q['at']) for q in d['doors']}


def york():
    """Streets, walls, gates, churches and rivers."""
    f = lambda p: here('york', p)
    streets = [(name, kind, wide, f(line)) for name, kind, wide, line in town.STREETS]
    streets += [(None if k else 'Goodramgate', 'main' if k in (0, 3) else 'lane', 7., f(line)) for k, line in enumerate(plan.streets())]
    churches = [(name, f(at), high) for name, at, _, _, _, high in town.CHURCHES]
    churches += [(name, f(np.array(c['west'])+12.*np.array(c['along'])), 0.) for name, c in (
        ('Holy Trinity', plan.TRINITY), ('St Sampson', plan.SAMPSON), ('Christ Church', plan.CHRIST), ('St Maurice', plan.MAURICE))]
    walls = {k: f(v) for k, v in town.WALLS.items()}
    walls['Monk west'], walls['Monk east'] = f(plan.WALL_NW), f(plan.WALL_SE)
    bars = {k: f(at) for k, (at, _) in town.BARS.items()} | {'Monk Bar': f((0., 0.))}
    return dict(streets=streets, churches=churches, walls=walls, bars=bars,
                posterns={k: f(at) for k, (at, _) in town.POSTERNS.items()},
                towers=f(town.RIVER_TOWERS+town.END_TOWERS), minster=f(plan.MINSTER), market=f(plan.CROSS),
                bridges={k: (f(line), arches) for k, (line, _, _, arches) in town.BRIDGES.items()},
                ouse=(f(town.OUSE), town.OUSE_HALF), foss=(f(town.FOSS), town.FOSS_HALF),
                further=[(f(line), half, ouse) for line, half, ouse in town.FURTHER],
                roads=[f(q) for q in town.ROADS], keep=f((-93., -771.)), closes={k: f(v) for k, v in town.CLOSES.items()},
                boats=f([q[:2] for q in town.BOATS]))


def woods(step=17.):
    """Where the game has trees on the land of the way."""
    it = land.Land()
    x, y = np.meshgrid(np.arange(-680., 560., step), np.arange(-330., 420., step))
    x, y = x.ravel(), y.ravel()
    return np.stack([x, y], 1)[np.maximum(it.wooded(x, y), it.groves(x, y)) > .5]


def strips(east, north):
    """Furlongs and strips of the open fields: a number for each furlong, the strip in
    it, what most of it carries, and how far its edge is."""
    import country
    f = country.furlongs(np.ravel(east), np.ravel(north))
    kind, _, own = country.lies(f)
    return {k: np.reshape(v, np.shape(east)) for k, v in dict(name=f['name'], strip=f['strip'], kind=kind, own=own, edge=f['edge']).items()}


def castle():
    """The plan of Castle Urquhart, the land round it as the game has it, and who and
    what has a place there. Metres from the middle of the gate passage."""
    sys.path.append(str(ROOT/'tools'/'highlands'))
    import glen
    import steading
    import strone
    import wildwood
    d = read('highlands-places.json')
    it = glen.Glen()
    kinds, x, y, *_ = wildwood.trees(it)
    return dict(plan=strone, land=it, spots={p['id']: np.array(p['at'], float) for p in d['places']}, trees=(kinds, np.stack([x, y], 1)),
                boats=[(np.array(q[0], float), q[4]) for q in steading.BOATS])
