"""CPU-only checks of subpixel pair selection and independent film settings."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

import numpy as np

import check_surface_seams as seams


class BoundaryTests(unittest.TestCase):
    def test_adjacent_pairs(self):
        # Two independent rows. A boundary shares an edge, never a diagonal.
        data = dict(part=np.full(8, 16), ok=np.ones(8, bool), face=np.repeat([8, 9], 4),
                    depth=np.ones(8), normal=np.tile([0., 0., 1.], (8, 1)),
                    weak=np.array([0, 0, 1, 1, 1, 1, 0, 0], bool),
                    dark=np.array([1, 1, 1, 1, 1, 1, 1, 0], bool))
        fruit, groups = seams.boundaries(data, 16, width=4)
        self.assertEqual(int(fruit.sum()), 8)

        def pairs(which):
            return set(zip(*groups[which]))

        self.assertEqual(pairs("same_triangle"), {(1, 2), (5, 6)})
        self.assertEqual(pairs("crossing"), {(1, 2), (5, 6), (0, 4), (1, 5), (2, 6)})
        self.assertEqual(pairs("horizon"), {(6, 7), (3, 7)})
        self.assertEqual(pairs("control"), {(0, 1), (2, 3), (4, 5)})
        data["part"][4] = 15
        data["ok"][1] = False
        data["normal"][6] = [1., 0., 0.]
        data["depth"][3] += .005
        fruit, groups = seams.boundaries(data, 16, width=4)
        self.assertEqual(int(fruit.sum()), 6)
        self.assertFalse(pairs("crossing"))
        self.assertFalse(pairs("horizon"))
        self.assertFalse(pairs("control"))

    def test_signed_steps(self):
        groups = dict(edge=(np.array([0, 1]), np.array([1, 2])))
        expected = np.array([8., 5., 8.])
        self.assertEqual(seams.paired(groups, expected + 4., expected)["edge"]["peak"], 0.)
        inverted = seams.paired(groups, 14. - expected, expected)["edge"]
        self.assertEqual(inverted["expected_jump"], inverted["display_jump"])
        self.assertEqual(inverted["over_5"], 2)
        self.assertEqual(inverted["jump_error"], 6.)
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            seams.paired(groups, [np.nan, 7., 9.], expected)
        with self.assertRaisesRegex(ValueError, "missing"):
            seams.paired(dict(edge=([], [])), expected, expected)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.route = [{"eye": [i*.01, 0., 1.6], "time": {"wind": i*.02}}
                      for i in range(seams.MARKS[-1]+1)]
        frames = [dict(step=dict(s, cut=False, gain=None, time=dict(s["time"], camera=0.)),
                       axes=i, light=-i, rays=[1]*4 if i in seams.MARKS else None)
                  for i, s in enumerate(self.route)]
        profile = dict(validation=True, reinhard=True, exposure=1.65, filter=False, warmup=0,
                       power=1., portal=True, display=0, depth=12, scene=str(seams.SCENE),
                       elder=str(seams.ELDER), device="CPU test", driver_raw=0, parts=["Crop"],
                       ray_order=["path", "shadow", "reflection", "coverage"], leaf_normals="surface",
                       leaf_response="paired_lift", seed=1, primary_nee=16, bounce_nee=8,
                       coverage=4, keyframes=list(seams.MARKS))
        profile["as"] = dict(opacity_level=5, triangles=902147, vertices=547914, blas_count=21)
        self.film = SimpleNamespace(report=profile, w=seams.WIDTH, h=seams.HEIGHT,
                                    frames=frames, analysis=True)
        self.refs = []
        for _, seed, spp in seams.REFS:
            ref = deepcopy(self.film)
            ref.analysis = False
            ref.frames = [ref.frames[i] for i in seams.MARKS]
            ref.report.update(seed=seed, samples=spp, primary_nee=1, bounce_nee=1, coverage=0)
            self.refs.append(ref)

    def check(self):
        seams.validate(self.film, self.refs, None, self.route)

    def test_wrong_vertex_count(self):
        for film in (self.film, *self.refs):
            film.report["as"]["vertices"] += 1
        with self.assertRaises(ValueError):
            self.check()

    def test_seed_and_earlier_steps(self):
        self.check()
        self.film.report["seed"] = seams.REFS[0][1]-seams.MARKS[-1]
        with self.assertRaisesRegex(ValueError, "overlapping"):
            self.check()
        self.film.report["seed"] = 1
        self.film.frames[207]["step"]["cut"] = True
        with self.assertRaisesRegex(ValueError, "override"):
            self.check()

    def test_frozen_pose(self):
        self.refs[1].frames[2]["light"] += 1
        with self.assertRaisesRegex(ValueError, "reference pose mismatch"):
            self.check()


if __name__ == "__main__":
    unittest.main()
