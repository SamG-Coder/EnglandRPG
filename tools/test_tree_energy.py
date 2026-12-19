"""CPU-only checks for pairing, detector controls and cluster statistics."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import json
import numpy as np
import check_tree_energy as energy


def synthetic(path, _mode):
    label, seed = path.split("/")
    seed = int(seed)
    settings = {k: 1 for k in energy.KEYS}
    settings.update(seed=seed, parts=["room", "bark", "leaf"], leaf_normals="surface",
                    leaf_response="paired_lift", exposure=1., reinhard=True, display=0,
                    width=3, height=1, ray_order=["path", "shadow"])
    settings["as"] = dict(vertices=4, triangles=2, blas_count=1)
    if label == "sparse":
        settings["keyframes"] = [2]
    if label == "invalid":
        settings["keyframes"] = [-1]
    frames = [dict(axes=[i], step=i, light=i, rays=[i+1, 2*i]) for i in range(3)]
    if label == "bad":
        frames[0]["light"] = -1

    def load(i):
        raw = np.zeros((4, 1, 3, 4), dtype="<f4")
        raw[2, 0, :, 2].view("<u4")[:] = [1, 2, 3]
        raw[0, 0, :, :3] = np.array([i+1, seed//65536+1, 2])[:, None]
        if label == "change":
            raw[0, 0, 1, :3] *= 2.
            raw[0, 0, 2, :3] *= .5
        if label == "control":
            raw[0, 0, 0, 1] = 0.
        if label == "flow":
            raw[2, 0, 1:2, 0].view("<u4")[:] = 0x3c00
        if label == "guide":
            raw[3, 0, 0, 3] = .01
        return raw
    return SimpleNamespace(path=path, report=settings, h=1, w=3, frames=frames, load=load)


@patch.object(energy, "Film", synthetic)
class EnergyTests(unittest.TestCase):
    def run_pair(self, label):
        return energy.study("base/{seed}", label+"/{seed}", [1, 65537, 131073, 196609])

    def test_changed_tree_and_variance(self):
        x = self.run_pair("change")
        self.assertEqual(x["control_changed_raw_rgba"], 0)
        self.assertAlmostEqual(x["bark"]["pooled_delta_pct"], 100.)
        self.assertAlmostEqual(x["leaf"]["pooled_delta_pct"], -50.)
        self.assertAlmostEqual(x["bark"]["within_hit_variance_ratio"], 4.)
        self.assertIsNone(x["leaf"]["within_hit_variance_ratio"])
        self.assertAlmostEqual(x["bark"]["se_by_seed"]["se_pct"], 0.)
        self.assertEqual(x["total_pixels"], 36)
        self.assertEqual(x["control_hits"], 12)
        json.dumps(x, allow_nan=False)

    def test_flow_is_separate(self):
        x = self.run_pair("flow")
        self.assertEqual(x["packed_flow_differences"], 12)
        self.assertEqual(x["max_motion_component_delta_px"], 1.)
        self.assertEqual(x["bark"]["changed_raw_rgba"], 0)

    def test_control(self):
        self.assertEqual(self.run_pair("control")["control_changed_raw_rgba"], 12)

    def test_keep_intersection(self):
        x = self.run_pair("sparse")
        self.assertEqual(x["poses"], [2])
        self.assertEqual(x["total_pixels"], 12)

    def test_reject_invalid_retention(self):
        with self.assertRaisesRegex(ValueError, "invalid keyframes"):
            self.run_pair("invalid")

    def test_reject_different_primary_guides(self):
        with self.assertRaisesRegex(ValueError, "primary hit"):
            self.run_pair("guide")

    def test_reject_unpaired_trajectory(self):
        with self.assertRaisesRegex(ValueError, "different light"):
            self.run_pair("bad")

    def test_wrong_jitter_or_duplicate_seed(self):
        for seeds in ([1, 2], [1, 1]):
            with self.assertRaises(ValueError):
                energy.study("base/{seed}", "change/{seed}", seeds)

    def test_cluster_uncertainty(self):
        x = energy.spread([[10, 12], [10, 8]])
        self.assertAlmostEqual(x["se_pct"], 20.)
        self.assertAlmostEqual(x["delta_pct"], 0.)
        self.assertNotIn("delta_pct", energy.spread([[0, 0], [0, 0]]))


if __name__ == "__main__":
    unittest.main()
