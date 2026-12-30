"""Checks that what stands on a slope reaches the ground."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'way')]
import footing  # noqa: E402
import kit  # noqa: E402
import stone  # noqa: E402


class Slope:
    """Ground that falls by one metre on ten to the east."""

    def height(self, x, y):
        return -.1*np.asarray(x, float)+0.*np.asarray(y, float)


class City:
    def __init__(self):
        self.ground, self.stock, self.patches = Slope(), {}, {}

    def own(self, *_):
        return np.random.default_rng(3)

    def leave_out(self, name, which):
        self.patches[name] = [r for r, q in zip(self.patches[name], which) if not q]


def block(long=8., wide=5., high=3.):
    mesh, rng = kit.Mesh(), np.random.default_rng(1)
    for at, d, o, n in (((0., 0.), (1., 0.), (0., -1.), long), ((long, 0.), (0., 1.), (1., 0.), wide),
                        ((long, wide), (-1., 0.), (0., 1.), long), ((0., wide), (0., -1.), (-1., 0.), wide)):
        stone.wall(mesh, (*at, 0.), (*d, 0.), (*o, 0.), n, high, rng)
    return mesh


class Footings(unittest.TestCase):
    def test_a_church_on_a_slope_has_no_air_below_it(self):
        city, mesh = City(), kit.Mesh()
        city.stock['Church 24'] = block()
        for yaw in (0., .31, .7):
            city.patches['Church 24'] = [[2., 1., 0., yaw, 1.1, 0., 0.]]
            mesh = kit.Mesh()
            built, gone = footing.lay(city, mesh)
            self.assertEqual((len(built), gone), (1, []))
            v = mesh.arrays()[0][:, :3].astype(float)
            foot = footing.set_up(footing.lowest(city.stock['Church 24'])[0], city.patches['Church 24'][0])
            hangs = foot[footing.air(foot, city.ground) > footing.HANGS]
            self.assertGreater(len(hangs), 4)
            for p in hangs:
                below = v[np.hypot(*(v[:, :2]-p[:2]).T) < .30]
                self.assertLess(footing.air(below, city.ground).min(), 0., p)
                self.assertGreater(below[:, 2].max(), p[2]-1.2*footing.FOOT, p)

    def test_rounded_stones_belong_to_their_wall(self):
        x = np.arange(0., 8.01, .5)
        side = np.radians(np.where(np.arange(len(x)) % 2, 9., -9.))
        side[[0, -1]] = 0.
        p = np.column_stack([x, 0.*x, 0.*x])
        n = np.column_stack([np.sin(side), -np.cos(side), np.where(side == 0., 0., -.15)])
        out = footing.faces(p, n)
        self.assertEqual(len(out), 1)
        self.assertAlmostEqual(out[0][3], 8.)

    def test_what_stands_on_the_ground_stays_as_it_is(self):
        city, mesh = City(), kit.Mesh()
        city.stock['Church 24'] = block()
        city.patches['Church 24'] = [[2., 1., -1.4, 0., 1., 0., 0.]]
        self.assertEqual(footing.lay(city, mesh), ([], []))
        self.assertEqual(mesh.count, 0)

    def test_a_hurdle_over_a_bank_is_left_out(self):
        city = City()
        city.stock['Hurdle 0'] = block(2., .1, 1.)
        city.patches['Hurdle 0'] = [[0., 0., -.3, 0., 1., 0., 0.], [4., 0., .2, 0., 1., 0., 0.]]
        built, gone = footing.lay(city, kit.Mesh())
        self.assertEqual((built, len(gone)), ([], 1))
        self.assertEqual(city.patches['Hurdle 0'][0][0], 0.)


if __name__ == '__main__':
    unittest.main()
