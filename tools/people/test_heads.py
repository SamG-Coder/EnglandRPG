"""Checks for the heads that heads.py mixes for the women."""

import unittest

import face
import heads
import numpy as np
import townswomen


def at(head, row, column):
    return head[abs(face.ROWS - row).argmin(), abs(face.COLUMNS - column).argmin()]


class HeadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        people = [(p.name, p.age) for p in townswomen.PEOPLE]
        shares = heads.shares(people)
        cls.heads = {p.name: heads.mixed(shares[p.name], p.age, p.full) for p in townswomen.PEOPLE}
        cls.ages = dict(people)

    def test_no_two_women_have_nearly_the_same_head(self):
        every = np.array(list(self.heads.values()))[:, 3:30, 8:33]
        for i, head in enumerate(every):
            apart = np.linalg.norm(np.delete(every, i, 0) - head, axis=-1).mean((1, 2))
            self.assertGreater(apart.min(), 0.9)

    def test_nose_mouth_and_chin_lie_in_the_middle_below_the_eyes(self):
        for name, head in self.heads.items():
            for row in (396, 312, 228, 180):
                self.assertLess(abs(at(head, row, 0)[0]), 1.0, name)
            both = np.abs(head - heads.mirrored(head))[3:20, 8:33, 0]
            self.assertLess(both.max(), 2.0, name)

    def test_faces_have_the_measures_of_women(self):
        for name, head in self.heads.items():
            mouth = at(head, 307, 124)[0] - at(head, 307, -124)[0]
            self.assertTrue(44.0 < mouth < 56.0, name)
            low = head[(face.ROWS > 100) & (face.ROWS < 800), 20]
            self.assertTrue(90.0 < low[:, 2].max() - low[:, 2].min(), name)
            chin, tip = at(head, 223, 0), at(head, 396, 0)
            self.assertTrue(0.0 < chin[1] - tip[1] < 20.0, name)

    def test_the_young_stay_nearer_to_the_mean_than_the_old(self):
        def far(name):
            mean = heads.mixed(np.zeros(heads.PARTS), self.ages[name])
            return np.linalg.norm(self.heads[name] - mean, axis=-1).max()

        self.assertLessEqual(max(far(n) for n, age in self.ages.items() if age <= heads.YOUNG), heads.MOST[0])
        self.assertLessEqual(max(map(far, self.heads)), heads.MOST[1])

    def test_a_name_always_gets_the_same_head(self):
        people = [(p.name, p.age) for p in townswomen.PEOPLE]
        again = heads.shares(people[:5])
        for name, share in again.items():
            whole = heads.shares(people)[name]
            np.testing.assert_array_equal(share, whole)

    def test_what_a_cloth_has_cut_away_follows_its_neighbours(self):
        change = np.ones(heads.SHAPE) * [1.0, 2.0, 3.0]
        gone = np.zeros(heads.SHAPE[:2], bool)
        gone[-6:] = True
        change[gone] = np.nan
        np.testing.assert_allclose(heads.filled(change, gone), np.ones(heads.SHAPE) * [1.0, 2.0, 3.0], atol=1e-9)


if __name__ == "__main__":
    unittest.main()
