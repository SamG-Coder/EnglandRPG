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

    def test_the_corner_of_a_mouth_is_no_pit_beside_the_cheek(self):
        for name, head in self.heads.items():
            for side in (-1, 1):
                corner, cheek = at(head, 300, side * 120)[1], at(head, 300, side * 144)[1]
                self.assertLess(corner - cheek, 0.3, name)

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

    def test_the_fold_in_the_brow_goes_and_the_skin_around_it_stays(self):
        r, c = (k.ravel() for k in np.mgrid[620:750:4, 140:290:4].astype(float))
        v = np.zeros((2 * len(r), 16))
        for i, side in enumerate((-1, 1)):
            k = slice(i * len(r), (i + 1) * len(r))
            v[k, 0], v[k, 1] = side * 0.0005 * (c - 100), -0.1 + 2e-7 * (c - 140) ** 2
            v[k, 2], v[k, 5] = 1.5 + 0.0003 * (r - 620), -1.0
            v[k, 12], v[k, 13] = (side * c + face.SIDE // 2) / face.SIDE, r / face.HEIGHT
        away = np.hypot((r - heads.FOLD[0]) * heads.STEP[0], (c - heads.FOLD[1]) * heads.STEP[1])
        fold, around = (np.concatenate((k, k)) for k in (away < 3.0, away > 8.0))
        bent = v.copy()
        bent[fold, 1] += 0.002
        bent[fold, 4:7] = [0.0, 1.0, 0.0]
        new = heads.unfolded(bent, np.ones(len(v), bool))
        self.assertLess(np.abs(new[fold, 1] - v[fold, 1]).max(), 1e-4)
        self.assertLess(new[fold, 5].max(), -0.99)
        np.testing.assert_array_equal(new[around], bent[around])

    def test_what_a_cloth_has_cut_away_follows_its_neighbours(self):
        change = np.ones(heads.SHAPE) * [1.0, 2.0, 3.0]
        gone = np.zeros(heads.SHAPE[:2], bool)
        gone[-6:] = True
        change[gone] = np.nan
        np.testing.assert_allclose(heads.filled(change, gone), np.ones(heads.SHAPE) * [1.0, 2.0, 3.0], atol=1e-9)

    def test_the_scalp_takes_the_colour_of_long_hair_and_the_face_does_not(self):
        g = np.linspace(-0.08, 0.08, 41)
        x, y = (a.reshape(-1) for a in np.meshgrid(g, g))
        skin = np.zeros((len(x), 16), "f4")
        skin[:, 0], skin[:, 1], skin[:, 8:11] = x, y, 1.2
        at = np.arange(len(x)).reshape(41, 41)
        faces = np.stack((at[:-1, :-1], at[1:, :-1], at[1:, 1:]), -1).reshape(-1, 3)
        rng = np.random.default_rng(3)
        roots = np.column_stack((rng.uniform(-0.08, 0.08, 600), rng.uniform(0, 0.08, 600)))
        strand = np.zeros((600, 9, 16), "f4")
        strand[:, :, :2] = roots[:, None]
        strand[:, :, 2] = 0.1 * np.arange(3).repeat(3)
        strand[:, :, 8:11] = 0.1, 0.04, 0.02
        tube = np.array([0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3])
        hair = (len(skin) + 9 * np.arange(600)[:, None, None] + 3 * np.arange(2)[:, None] + tube).reshape(-1, 3)
        new = heads.scalp(np.concatenate((skin, strand.reshape(-1, 16))), faces, hair)
        amid = (np.abs(x) < 0.06) & (y > 0.02) & (y < 0.065)
        self.assertLess(new[: len(skin)][amid, 8].max(), 0.6)
        self.assertGreater(new[: len(skin)][y < -0.03, 8].min(), 1.19)


if __name__ == "__main__":
    unittest.main()
