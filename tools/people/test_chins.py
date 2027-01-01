"""Checks for the lower face: what goes down goes evenly, nothing else moves, and the
lengths are those of living people. None of them needs an export."""

import unittest

import chins
import numpy as np

M = chins.Marks(base=1556.0, mouth=1537.0, hollow=1520.0, pad=1508.0, lowest=1500.0, lip=1531.0, deep=6.0, front=-112.0)
WANT = chins.Wanted(21.5, 44.5, 0.0)


def column(x, y=-105.0, low=1430.0, high=1600.0):
    z = np.arange(low, high, 0.5)
    return np.column_stack((np.full(len(z), x), np.full(len(z), y), z))


class Lower(unittest.TestCase):
    def test_the_lengths_are_those_of_measured_women_and_men(self):
        her = np.array([(w.nose, w.chin) for w in (chins.wanted(f"woman {k}", 30) for k in range(400))])
        him = np.array([chins.his(f"man {k}") for k in range(400)])
        np.testing.assert_allclose(her.mean(0), (20.4, 46.1), atol=0.6)
        self.assertLess(abs(her.sum(1).mean() - 66.4), 1.5)
        self.assertLess(abs(him.sum(1).mean() - 73.0), 2.0)
        self.assertGreater(her.sum(1).std(), 2.0)

    def test_the_lips_are_not_taken_for_the_jaw(self):
        # Full lips stand far before the hollow below them.
        z = np.arange(1440.0, 1580.0, 0.5)
        y = np.interp(z, (1440, 1490, 1497, 1510, 1520, 1526, 1532, 1580), (-40, -92, -110, -112, -108, -122, -124, -118))
        n = len(z)
        p = np.concatenate([np.column_stack((np.full(n, x), y, z)) for x in (-60.0, 60.0)])
        i = np.arange(n - 1)
        t = np.concatenate((np.column_stack((i, i + 1, i + n)), np.column_stack((i + 1, i + n + 1, i + n))))

        class Head:
            pass

        head = Head()
        head.p, head.skin = p, t
        self.assertGreater(chins.edge(head, 0), 1515)
        self.assertLess(chins.edge(head, 0, 1519.0), 1498)

    def test_the_same_name_has_the_same_face_and_what_is_known_counts(self):
        self.assertEqual(chins.wanted("a", 30), chins.wanted("a", 30))
        self.assertEqual(chins.wanted("a", 30, chin=47.0).chin, 47.0)

    def test_the_mouth_goes_down_whole_and_the_nose_stays(self):
        p = column(0.0)
        dz = (chins.lowered(p, M, 4.0) - p)[:, 2]
        self.assertAlmostEqual(dz[p[:, 2] > 1557].min(), 0.0)
        red = (p[:, 2] < 1544) & (p[:, 2] > 1500)
        np.testing.assert_allclose(dz[red], -4.0, atol=1e-6)
        self.assertAlmostEqual(dz[0], 0.0)

    def test_the_chin_gets_the_length_that_it_should_have_and_the_lips_stay(self):
        p = column(0.0)
        q = chins.lengthened(p, M, WANT)
        low = np.flatnonzero(p[:, 2] == M.lowest)[0]
        self.assertAlmostEqual(M.mouth - q[low, 2], WANT.chin, places=5)
        np.testing.assert_allclose(q[p[:, 2] > M.hollow + 3], p[p[:, 2] > M.hollow + 3])

    def test_no_place_passes_another(self):
        course = M.lowest + 0.4 * chins.RISEN
        for x in (0.0, 12.0, 25.0, 38.0, 50.0):
            p = column(x)
            for q in (chins.lowered(p, M, 5.0), chins.lengthened(p, M, WANT), chins.bowed(p, course, WANT, 6.5)):
                self.assertGreater(np.diff(q[:, 2]).min(), 0.05, x)

    def test_the_edge_rises_to_the_sides_and_not_by_more_than_allowed(self):
        course = M.lowest + 0.4 * chins.RISEN
        for most in (6.5, 2.5):
            for x in (15.0, 25.0, 35.0):
                p = column(x)
                up = (chins.bowed(p, course, WANT, most) - p)[:, 2]
                self.assertGreater(up.max(), 0.5)
                self.assertLessEqual(up.max(), most)

    def test_a_cut_through_a_box_runs_all_round(self):
        p = np.array([(x, y, z) for x in (-1.0, 1.0) for y in (0.0, 2.0) for z in (0.0, 3.0)])
        t = np.array([(0, 1, 3), (0, 3, 2), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6)])
        q = chins.cut(p, t, 0, 0.0)
        self.assertEqual((q[:, 1].min(), q[:, 1].max(), q[:, 2].min(), q[:, 2].max()), (0.0, 2.0, 0.0, 3.0))


if __name__ == "__main__":
    unittest.main()
