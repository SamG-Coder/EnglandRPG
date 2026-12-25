"""What the brook promises along its whole length: banks that turf can hold,
stones that lie in the ground, and a sheet of water whose rim nobody sees."""
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/'city')]
import charts  # noqa: E402
import kit  # noqa: E402
import land  # noqa: E402
import rubble  # noqa: E402
import water  # noqa: E402

LEVELS = [(.125, 0., 3.5, 0.), (.25, 3.2, 10., .010), (.5, 9.4, 34., .025), (1., 32.6, 96., .06)]


class Brook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.land = land.Land()
        p = cls.land.stream.points
        box = [v for k in (0, 1) for v in (np.floor(p[:, k].min()/64.)*64., np.ceil(p[:, k].max()/64.)*64.)]
        mesh = cls.land.sheets(LEVELS, box, lambda x, y: abs(cls.land.stream.near(x, y)[0]) < 5., np.random.default_rng(1))
        v, f = mesh.arrays()
        cls.v, cls.f = v, f
        q = v[f][:, :, :3].astype(float)
        n = np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0])
        cls.normal, cls.at = kit.unit(n), q.mean(1)
        cls.area = .5*np.linalg.norm(n, axis=1)

    def test_no_side_is_steeper_than_turf_can_hold(self):
        self.assertGreater(self.normal[:, 2].min(), 0., 'a face looks down')
        self.assertGreater(self.v[:, 5].min(), .3, 'a corner looks aside')
        d, run = self.land.stream.near(self.at[:, 0], self.at[:, 1])
        half, bend = self.land.running(run, 'half', 'bend')
        # In the bed it falls over its rows of stones.
        side = abs(d-bend) > 1.3*half+.3
        # The river and the hollow of the spring have banks of their own.
        side &= (run < self.land.stream.metres[-1]-24.) & (run > 7.)
        steep = np.degrees(np.arccos(self.normal[:, 2]))
        # The torn edge of the turf is a step of a few centimetres.
        some = np.where(side & (steep > 43.))[0]
        p = self.v[self.f[some], :2].reshape(-1, 2).astype(float)
        side[some[np.ptp(self.land.form(*p.T)['turf'].reshape(-1, 3), axis=1) > .1]] = False
        # Single clods, smaller than a hand, may be steeper.
        broad = side & (self.area > .004)
        print('steepest', steep[broad].max().round(1), 'and of the clods', steep[side].max().round(1))
        self.assertLess(steep[broad].max(), 50.)
        self.assertLess(steep[side].max(), 60.)
        self.assertLess(self.area[side & (steep > 43.)].sum()/self.area[side].sum(), .002)

    def test_no_map_is_drawn_into_stripes(self):
        by, reach, area = charts.stretch(self.v, self.f)
        bad = (by > charts.MOST) & (reach > charts.STRIPE)
        self.assertLess(area[bad].sum()/area.sum(), 1e-3)

    def test_the_stones_lie_in_the_ground(self):
        hang, steep, count = [], [], 0
        for name, rows in rubble.lie(self.land, (rubble.SPLASH-30., rubble.SPLASH+30.)).items():
            if name[:-3] not in ('Rolled stones', 'Wet stones', 'Field stones'):
                continue
            middle, high = rubble.singles(name)
            middle = middle[high > .008]
            c, s = np.cos(rows[:, 3:4]), np.sin(rows[:, 3:4])
            x, y = (rows[:, 4:5]*v for v in (c*middle[:, 0]-s*middle[:, 1], s*middle[:, 0]+c*middle[:, 1]))
            z = rows[:, 2:3]+rows[:, 5:6]*x+rows[:, 6:7]*y
            hang.append((z-self.land.height(rows[:, :1]+x, rows[:, 1:2]+y)).max())
            steep.append(np.hypot(rows[:, 5], rows[:, 6]).max())
            count += len(rows)
        self.assertGreater(count, 200)
        self.assertLess(max(hang), .001)
        self.assertLess(max(steep), rubble.LEVEL+.02)

    def test_nobody_sees_the_rim_of_the_water(self):
        worst = []
        for at, z, f, _, _, _ in water.brook(self.land):
            across = int(f[0][1]-f[0][0])
            for k in (0, across-1):
                p = at[k::across]
                over = z[k::across]-self.land.height(*p.T)
                # At its ends it lies below other water.
                over = over[2:-2]
                p = p[2:-2]
                i = int(over.argmax())
                worst.append((float(over[i]), p[i].round(1).tolist()))
        self.assertLess(max(worst)[0], -.01)

    def test_the_water_stays_in_its_bed(self):
        """Beside the bed no water stands higher than what flows next to it, so
        that no edge of a sheet lies across the ground."""
        for at, z, f, _, _, _ in water.brook(self.land):
            wet = z-self.land.height(*at.T) > .004
            d, run = self.land.stream.near(*at.T)
            half, bend = self.land.running(run, 'half', 'bend')
            beside = wet & (abs(d-bend) > half+.6) & (run > 7.) & (run < self.land.stream.metres[-1]-24.)
            on = f[beside[f].all(1)]
            if not len(on):
                continue
            p = np.column_stack([at, z])[on]
            n = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
            fall = np.degrees(np.arctan(np.hypot(n[:, 0], n[:, 1])/abs(n[:, 2])))
            i = int(fall.argmax())
            self.assertLess(fall[i], 12., p[i, 0].round(1).tolist())


if __name__ == '__main__':
    unittest.main()
