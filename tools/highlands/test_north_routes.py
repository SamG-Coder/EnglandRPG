"""python tools/highlands/test_north_routes.py: the carriers keep to the middle of the road
of north.py, whatever scenes their file for the game was made from."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'way'), str(HERE.parent/'city')]
import north  # noqa: E402

ROUTES = json.loads((HERE.parent.parent/'assets/life/north-routes.json').read_text(encoding='utf-8'))['routes']
LOCKS = json.loads((HERE.parent.parent/'assets/life/roads.json').read_text(encoding='utf-8'))['locks']


def zeros():
    """What has to be added to the measures of a place for those of the castle."""
    at = {'urquhart': np.zeros(2)}
    for a, b in zip(['urquhart', *north.NAMES[::-1]], [*north.NAMES[::-1], 'york']):
        shift = next(lock['shift'] for lock in LOCKS if (lock['from'], lock['to']) == (b, a))
        at[b] = at[a]+shift[:2]
    return at


def aside(route):
    """Metres of the road and metres beside its middle, of every point of a route."""
    road, at = north.line(), zeros()
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(road, axis=0), axis=1))])
    for leg in route['legs']:
        for stretch in leg['stretches']:
            for p in np.array(stretch['line'])+at[stretch['place']]:
                k = int(np.clip(np.hypot(*(road-p).T).argmin(), 1, len(road)-2))
                way = road[k+1]-road[k-1]
                way, off = way/np.hypot(*way), p-road[k]
                yield s[k], float(way[0]*off[1]-way[1]*off[0])


# The deck of the bridge over the Tay lies to the right of the road's middle, and its
# rail stands only 0.6 m to the left of it.
BRIDGE = 2285., 2308.


class Routes(unittest.TestCase):
    def test_they_keep_to_the_middle_of_the_road(self):
        for route in ROUTES:
            # The first metres are the street before the bar.
            rows = [(s, off) for s, off in aside(route) if s > 5.]
            self.assertGreater(len(rows), 500)
            far = [(round(float(s), 1), round(off, 2)) for s, off in rows
                   if abs(off) > (.65 if BRIDGE[0] < s < BRIDGE[1] else .5)]
            self.assertFalse(far, route['id'])
            lane = [abs(off) for s, off in rows if 60. < s < 420.]
            self.assertLess(max(lane, default=0.), .1, route['id'])


if __name__ == '__main__':
    unittest.main()
