"""Checks of the signs over the shops and of the names of the streets."""

import types
import unittest

import numpy as np

import plan
import shops
import signs


def area(q):
    q = np.asarray(q, float)
    r = np.roll(q, -1, 0)
    return abs((q[:, 0]*r[:, 1]-r[:, 0]*q[:, 1]).sum())/2.


class Signs(unittest.TestCase):
    def test_an_outline_with_dents_is_filled_once(self):
        star = [(np.cos(a)*r, np.sin(a)*r) for a, r in zip(np.arange(14)*np.pi/7., [1., .4]*7)]
        faces = np.array(star)[signs.ears(star)]
        self.assertEqual(len(faces), 12)
        self.assertAlmostEqual(sum(area(f) for f in faces), area(star), 9)

    def test_every_trade_has_a_sign_that_a_rider_passes_below(self):
        self.assertEqual(set(signs.PIECES), set(shops.TRADES))
        for trade in signs.PIECES:
            for k in range(3):
                with self.subTest(trade=trade, k=k):
                    v, f = signs.sign(np.random.default_rng(k), trade, k).arrays()
                    p, n = v[:, :3][f].astype(float), v[:, 3:6][f].sum(1)
                    flat = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
                    size = np.linalg.norm(flat, axis=1)
                    self.assertLess(size[(flat*n).sum(1) < 0.].sum()/size.sum(), .01)
                    # over the board of a house of two low storeys, whose floor is a step below the street
                    low = .22+2.35+.98-.16+v[:, 2].min()
                    self.assertGreater(low, signs.LOW-.12)
                    self.assertGreater(v[:, 1].min(), -signs.REACH-.02)

    def test_no_two_signs_hang_in_one_place(self):
        copies = {}
        city = types.SimpleNamespace(signs=[], lone=lambda *w: np.random.default_rng(3),
                                     prototype=lambda name, make: copies.setdefault(name, []))
        h = types.SimpleNamespace(high=[2.5, 2.3], posts=[.11, 3., 5.9], wide=6., jetty=.5, tilt=(0., 0.))
        for a, b in ((.3, 2.8), (3.2, 5.7), (.3, 2.8), (3.2, 5.7)):
            signs.hang(city, h, dict(a=a, b=b), (0., 0., 0.), (1., 0.), 'baker')
        at = np.array([q for q, _ in city.signs])
        self.assertEqual(len(at), 3)
        far = np.linalg.norm(at[:, None]-at, axis=2)+9.*np.eye(len(at))
        self.assertGreater(far.min(), signs.APART)
        self.assertEqual(len(copies), 3)

    def test_the_streets_have_their_names(self):
        names = [s['name'] for s in plan.named()]
        self.assertEqual(names.count('Goodramgate'), 7)
        self.assertIn('Thursday Market', names)
        self.assertFalse(any(name.startswith(('Cranes', 'College')) for name in names))


if __name__ == '__main__':
    unittest.main()
