"""What Stamford Bridge promises: he can get to every door, bed, seat and place
of work, and it stays within its limits. Needs the prepared village, as make.py."""
import sys
import unittest
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/'city')]
import homes  # noqa: E402
import make  # noqa: E402
import stamford  # noqa: E402

VILLAGE = Path(sys.argv.pop()) if sys.argv[-1].endswith('village') else Path('out/holding/village')
SPARE, STEP = .25, .125          # as src/ways.rs has them, on a finer grid


@unittest.skipUnless(VILLAGE.with_suffix('.surfaces.json').is_file(), 'requires the prepared village')
class Stamford(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        make.city_build.VILLAGE = VILLAGE
        cls.city = make.Way('out/way')
        stamford.build(cls.city)
        cls.boxes = stamford.stops(cls.city)

    def test_he_can_get_everywhere(self):
        lo, hi = np.array([-300., 25.]), np.array([-215., 285.])
        n = ((hi-lo)/STEP).astype(int)
        shut = np.zeros(n, bool)
        for x0, y0, x1, y1 in self.boxes:
            a, b = np.round((np.array([x0, y0])-lo)/STEP).astype(int), np.round((np.array([x1, y1])-lo)/STEP).astype(int)
            shut[max(a[0], 0):max(b[0], 0), max(a[1], 0):max(b[1], 0)] = True
        ways, _ = ndimage.label(ndimage.distance_transform_edt(~shut)*STEP > SPARE)
        at = lambda p: tuple(((np.asarray(p, float)[:2]-lo)/STEP).astype(int))
        street = ways[at((-256., 82.))]
        c = self.city
        spots = [(name, p) for name, p, _ in c.doors+c.work]+[(s['id'], s['feet']) for s in c.seats]
        self.assertGreater(len(spots), 30)
        lost = [name for name, p in spots
                if not (ways[tuple(slice(k-4, k+5) for k in at(p))] == street).any()]
        self.assertEqual(lost, [])

    def test_no_two_houses_are_alike(self):
        rows = [*homes.CLOSED.values(), homes.ALE]
        for of in (lambda b: b.bounds, lambda b: b.pitch, lambda b: b.vent, lambda b: b.wash, lambda b: b.straw):
            self.assertEqual(len({of(b) for b in rows}), len(rows))

    def test_it_stays_within_its_limits(self):
        c = self.city
        count = {name: len(v) for name, (v, _) in c.parts}
        inside = sum(n for name, n in count.items() if 'Within' in name or 'cell' in name)
        self.assertLess(inside, 600_000)
        self.assertLess(sum(count.values()), 1_200_000)
        self.assertLessEqual(len(c.interiors), 128)
        # nothing lies on so steep a bank that it would be drawn apart
        c.level()
        self.assertTrue(all(len(room['openings']) <= 24 for room in c.interiors))

    def test_wheel_and_stone_turn_in_their_own_places(self):
        """The wheel stays clear of both walls of the race and of its bed."""
        c, m = self.city, self.city.land.place['Mill']
        v = dict(c.parts)['Mill | Wheel'][0][:, :3]
        u, across = m.own(v[:, 0], v[:, 1])
        # shaft and gear lie within the wall, the rest may not touch it
        turn = c.motions['Mill | Wheel']
        near = np.hypot(u-m.own(*np.array(turn['pivot'])[:2, None])[0], v[:, 2]-turn['pivot'][2]) > 1.05
        self.assertGreater(across[near].min(), stamford.mill.RACE[0]+.02)
        self.assertLess(across[near].max(), stamford.mill.RACE[1]-.02)
        reach = np.hypot(u-m.own(*np.array(turn['pivot'])[:2, None])[0], v[:, 2]-turn['pivot'][2]).max()
        bed = c.land.height(*m.there([stamford.mill.SHAFT, .5*sum(stamford.mill.RACE)])[:, None])[0]
        self.assertGreater(turn['pivot'][2]-reach, bed+.03)


if __name__ == '__main__':
    unittest.main()
