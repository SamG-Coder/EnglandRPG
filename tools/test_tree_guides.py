"""Guard the tree normal audit against changes to geometry and shading."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

import numpy as np

from check_tree_guides import compare, normal, repeat, verify


def film():
    record = dict(parts=["bark", "leaf", "Emitter", "board"], validation=True,
                  bark_response="hard_cutoff", leaf_response="paired_lift")
    data = np.zeros((4, 1, 5, 4), dtype="<f4")
    data[2, 0, :, 2].view("<u4")[:] = np.arange(5)
    data[3, 0, :, 2:] = 1.
    step = dict(step=0, axes=[], light=[])
    return SimpleNamespace(report=record, frames=[step], data=data, load=lambda i: data)


class TreeGuides(unittest.TestCase):
    def test_bark_wrap(self):
        data = np.arange(12).reshape((2, 2, 3))
        st = np.array([[0., 0.], [-1., 2.], [1.25, -.75], [.75, .75]])
        mean = np.mean(data, (0, 1))
        np.testing.assert_allclose(repeat(data, st), [mean, mean, data[0, 0], data[1, 1]])

    def test_grazing_eye(self):
        g = np.array([[0., 0., 1.]])
        x, y = np.eye(3)[:2, None]
        tilted = .6*x+.8*g
        args = g, g, x, y, np.array([True]), tilted
        close, far = .8*x+.6*g, -.8*x+.6*g
        np.testing.assert_allclose(normal(*args, close, "hard_cutoff"), tilted)
        np.testing.assert_allclose(normal(*args, far, "hard_cutoff"), g)
        for eye in (close, far):
            np.testing.assert_allclose(normal(*args, eye, "groove_v1"), tilted)
        with self.assertRaisesRegex(ValueError, "unknown guide"):
            normal(*args, close, "unknown")

    def test_a_wrong_law_cannot_pass_by_hitting_only_flat_patches(self):
        s = dict(expected="groove_v1", matched=1000, agree=19, distinguishable=20,
                 groove_v1=dict(guide_over_001=0, guide_over_05=0))
        verify({"bark": s, "leaf": s})
        for key, value in [("agree", 18), ("distinguishable", 0),
                           ("groove_v1", dict(guide_over_001=2, guide_over_05=0))]:
            bad = deepcopy(s)
            bad[key] = value
            with self.subTest(corrupt=key), self.assertRaises(ValueError):
                verify({"bark": s, "leaf": bad})

    def test_paired_comparison(self):
        control = film()
        for failure in (None, "range", "tag", "motion", "room", "model", "axes", "response"):
            new = film()
            new.report.update(bark_response="groove_v1", leaf_response="groove_v1")
            new.data[3, 0, 1:3, :3] = [.6, 0., .8]
            if failure == "range":
                new.data[3, 0, 2, 3] += .1
            if failure == "tag":
                new.data[2, 0, 1, 2] = 0.
            if failure == "motion":
                new.data[2, 0, 1, 0] = 1.
            if failure == "room":
                new.data[3, 0, 4, 0] += .1
            if failure == "model":
                new.report["opaque_response"] = "different"
            if failure == "axes":
                new.frames[0]["axes"] = [3.]
            if failure == "response":
                new.report["bark_response"] = "hard_cutoff"
            if failure:
                with self.subTest(corrupt=failure), self.assertRaises(ValueError):
                    compare(new, control)
            else:
                self.assertEqual(compare(new, control)["changed"], {"bark": 1, "leaf": 1})


if __name__ == "__main__":
    unittest.main()
