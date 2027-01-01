"""The strangers of the story: who they are, and what is sewn and hung for them."""

import unittest

import numpy as np
import story
import traits


class Item:
    def __init__(self, v, t, *counts):
        self.v, self.t = v, t
        self.item = dict(sections=[dict(layer="skin", triangles=n) for n in counts], vertices=len(v), triangles=len(t))


def closed(v, t):
    """Whether each edge of these faces has two sides."""
    _, w = np.unique(np.round(v[:, :3], 6), axis=0, return_inverse=True)
    e = np.sort(np.concatenate([w.ravel()[t][:, k] for k in ([0, 1], [1, 2], [2, 0])]), 1)
    e = e[e[:, 0] != e[:, 1]]
    return (np.unique(e, axis=0, return_counts=True)[1] % 2 == 0).all()


class Strangers(unittest.TestCase):
    def test_all_are_grown_up_and_differ(self):
        every = [*story.PEOPLE, story.CECILY]
        self.assertEqual(len(every), 10)
        self.assertEqual(len({p.name for p in every}), 10)
        for p in every:
            with self.subTest(p.name):
                self.assertGreaterEqual(p.age, 18)
                self.assertTrue(set(p.looks.get("traits", {})) <= set(traits.TRAITS))
                self.assertTrue(all(abs(k) <= 1 for k in p.looks.get("traits", {}).values()))

    def test_a_strap_is_as_long_and_wide_as_asked(self):
        path = np.column_stack((np.zeros(30), np.zeros(30), np.linspace(1, 0.6, 30)))
        v, t = story.ribbon(path, np.tile((1.0, 0, 0), (30, 1)), 0.026, 0.0034, (0.1, 0.05, 0.02))
        self.assertAlmostEqual(np.ptp(v[:, 0]), 0.026, delta=0.001)
        self.assertAlmostEqual(np.ptp(v[:, 2]), 0.4, delta=0.001)
        self.assertTrue(closed(v, t))
        self.assertTrue(np.allclose(np.linalg.norm(v[:, 4:7], axis=1), 1, atol=1e-3))
        # Its end is a point.
        self.assertLess(np.ptp(v[v[:, 2] < 0.601, 0]), 0.006)

    def test_a_case_hangs_below_its_cord(self):
        v, _ = story.turned((0, 0.01, 0.15, 0.16), (0.001, 0.014, 0.012, 0.001), (0.05, 0.03, 0.02), (0.1, -0.2, 0.9))
        self.assertAlmostEqual(v[:, 2].max(), 0.9, places=5)
        self.assertAlmostEqual(v[:, 2].min(), 0.74, places=5)
        self.assertLess(np.hypot(v[:, 0] - 0.1, v[:, 1] + 0.2).max(), 0.0141)

    def test_new_skin_keeps_the_sections_apart(self):
        v = np.zeros((9, 16), "f4")
        v[:, 0] = np.arange(9)
        body = Item(v, np.arange(9).reshape(3, 3).astype("u4"), 2, 1)
        more = np.full((3, 16), 99, "f4")
        story.inserted(body, more, np.array([[0, 1, 2]], "u4"))
        first = body.item["sections"][0]["triangles"]
        self.assertEqual(first, 3)
        self.assertLess(body.t[:first].max(), body.t[first:].min())
        self.assertEqual(body.v[body.t[first:]][0, :, 0].tolist(), [6, 7, 8])
        self.assertEqual(body.v[body.t[2]][:, 0].tolist(), [99, 99, 99])

    def test_a_coat_of_two_dyes_gets_one(self):
        v = np.zeros((40, 16), "f4")
        v[:, 7] = 0.03
        v[:20, 8:11] = np.array(story.LIVERY[0]) * np.linspace(0.8, 1.2, 20)[:, None]
        v[20:, 8:11] = np.array(story.LIVERY[1]) * np.linspace(0.8, 1.2, 20)[:, None]
        coat = Item(v, np.zeros((1, 3), "u4"), 1)
        story.plain(coat, story.BLUE)
        a, b = (np.median(coat.v[k, 8:11], axis=0) for k in (slice(0, 20), slice(20, 40)))
        self.assertTrue(np.allclose(a, b, rtol=0.03))
        self.assertGreater(a[2], 2 * a[1])


if __name__ == "__main__":
    unittest.main()
