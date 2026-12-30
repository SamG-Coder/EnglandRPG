"""What the game is told of the walls of copied things, without the city."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build  # noqa: F401
import front
import house
import kit
import solids


def inside(boxes, p):
    return any((np.array(q[:3]) <= p).all() and (p <= np.array(q[3:])).all() for q in boxes)


class Solids(unittest.TestCase):
    def test_a_house_is_shut_but_for_its_open_shops(self):
        shops = 0
        for seed in range(12):
            rng = np.random.default_rng(seed)
            wide, storeys = rng.uniform(4.8, 7.3), int(rng.integers(1, 4))
            f = front.draw(rng, wide, storeys)
            h = house.House(wide, rng, storeys, 53, f.coat, jetty=.45, ground=f.heights[0], upper=f.heights[1:],
                            parts=f.rows, posts=f.posts, fine=False)
            boxes = h.solid()
            for q in boxes:
                self.assertTrue((q[3:] > q[:3]).all())
            within = lambda x: any(p['a'] < x < p['b'] for p in h.shops)
            for x in np.linspace(.3, wide-.3, 25):
                self.assertTrue(inside(boxes, [x, .05, .6]), 'below every board')
                self.assertTrue(inside(boxes, [x, .6*h.deep, 1.6]), 'behind the rooms of the shops')
                self.assertTrue(inside(boxes, [x, .5*h.deep, h.eaves+.3]), 'under the roof')
                if not any(p['a']-.1 < x < p['b']+.1 for p in h.shops):
                    self.assertTrue(inside(boxes, [x, .05, 1.6]))
            for p in h.shops:
                shops += 1
                x = .5*(p['a']+p['b'])
                self.assertFalse(inside(boxes, [x, .05, 1.6]), 'the opening over the board')
                self.assertFalse(inside(boxes, [x, .8, 1.2]), 'the room behind it')
            if storeys > 1:
                self.assertTrue(inside(boxes, [.5*wide, -.3, .22+h.high[0]+.5]), 'the storey over the street')
        self.assertGreater(shops, 3)

    def test_an_arch_stays_open(self):
        mesh = kit.Mesh()
        for x in (-2., 2.):
            kit.boxes(mesh, [[x, 0., 1.5]], [.5, .4, 1.5], [.5, .5, .5], np.random.default_rng(1))
        kit.boxes(mesh, [[0., 0., 3.4]], [2.5, .4, .4], [.5, .5, .5], np.random.default_rng(1))
        boxes = solids.measured(*mesh.arrays())
        self.assertLess(len(boxes), 60)
        for y in np.linspace(-.6, .6, 9):
            for z in np.linspace(.1, 2.7, 9):
                self.assertFalse(inside(boxes, [0., y, z]))
        for x in (-2., 0., 2.):
            sees = [inside(boxes, [x, y, 3.4 if x == 0. else 1.5]) for y in np.linspace(-1., 1., 41)]
            self.assertTrue(any(sees))
        v, _ = mesh.arrays()
        for q in boxes:
            self.assertTrue((np.array(q[:3]) >= v[:, :3].min(0)-1e-3).all() and (np.array(q[3:]) <= v[:, :3].max(0)+.021).all())


if __name__ == '__main__':
    unittest.main()
