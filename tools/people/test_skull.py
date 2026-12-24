"""Checks of the skulls of the crowd on a made-up head."""

import unittest

import crowd
import numpy as np
import skull


def head(count=4000):
    """Points on an egg about as large as a head."""
    rng = np.random.default_rng(3)
    n = rng.normal(size=(count, 3))
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    return n * [0.075, 0.115, 0.125] + [0.0, -0.01, 1.60], n


class Skull(unittest.TestCase):
    def test_a_name_always_gives_the_same_skull_and_no_two_are_alike(self):
        self.assertEqual(skull.drawn("potter"), skull.drawn("potter"))
        own = [np.array(list(skull.drawn(p.name).values())) for p in crowd.PEOPLE]
        apart = [np.abs(a - b).max() for i, a in enumerate(own) for b in own[:i]]
        self.assertGreater(min(apart), 0.9)

    def test_the_eyes_stay_where_the_game_turns_them(self):
        x, z = np.meshgrid(np.linspace(0.020, 0.044, 9), np.linspace(1.591, 1.611, 9))
        eye = np.column_stack((x.ravel(), np.full(81, -0.105), z.ravel()))
        for p in crowd.PEOPLE:
            new = skull.shift(eye, skull.drawn(p.name))
            self.assertLess(np.abs(new - eye).max(), 5e-4, p.name)

    def test_a_skull_changes_by_millimetres_and_never_folds(self):
        points, _ = head()
        for p in crowd.PEOPLE:
            traits = skull.drawn(p.name)
            far = np.linalg.norm(skull.shift(points, traits) - points, axis=1)
            self.assertGreater(far.max(), 0.003)
            self.assertLess(far.max(), 0.017)
            step = 5e-4
            across = [
                (skull.shift(points + step * e, traits) - skull.shift(points - step * e, traits)) / (2 * step)
                for e in np.eye(3)
            ]
            size = np.linalg.det(np.stack(across, 1))
            self.assertGreater(size.min(), 0.3, p.name)

    def test_normals_stay_upright_on_the_new_face(self):
        points, _ = head()
        v = np.zeros((len(points), 16), "<f4")
        v[:, :3] = points + [0.0, 0.0, 0.05]
        v[:, 4:7] = [0.0, -1.0, 0.0]
        new = skull.moved(v, 0.05, lambda p: skull.shift(p, skull.drawn("potter")), 1.4)
        np.testing.assert_allclose(np.linalg.norm(new[:, 4:7], axis=1), 1.0, atol=1e-5)
        same = skull.moved(v, 0.05, lambda p: p, 1.4)
        np.testing.assert_allclose(same, v, atol=1e-6)

    def test_a_stoop_takes_the_shoulders_back_and_leaves_head_and_hips(self):
        p = np.array([[0.0, -0.1, 1.60], [0.18, 0.0, 1.35], [0.1, 0.0, 0.95]])
        new = skull.stooped(p, 0.04)
        np.testing.assert_allclose(new[[0, 2]], p[[0, 2]], atol=1e-3)
        self.assertGreater(new[1, 1], 0.035)


if __name__ == "__main__":
    unittest.main()
