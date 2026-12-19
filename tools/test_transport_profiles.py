"""Small CPU regressions for scene and material pairing with no recording files."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main

from check_motion import leaf_profile, matched


def sample(scene="out/seated/grain.json", elder="fixtures/elder/V01.treegen"):
    info = {"width": 4, "height": 4, "depth": 12, "power": 1., "exposure": 0.,
            "reinhard": False, "parts": ["bark", "leaf"] if elder else ["glass"],
            "as": dict(triangles=2, vertices=6, blas_count=2), "scene": scene,
            "elder": elder, "portal": bool(elder), "leaf_normals": "surface",
            "leaf_response": "paired_lift"}
    return SimpleNamespace(report=info, frames=[dict(step={}, axes=[], light=[])])


class Profile(TestCase):
    def test_identity(self):
        a = sample()
        b = deepcopy(a)
        b.report["scene"] = str(Path(a.report["scene"]).resolve())
        matched(a, b)
        for k, v in [("scene", "out/grain/grain.json"), ("elder", "fixtures/elder/other.treegen"),
                     ("portal", False), ("lens", 45.)]:
            with self.subTest(key=k), self.assertRaisesRegex(ValueError, k):
                other = deepcopy(b)
                other.report[k] = v
                matched(a, other)

    def test_opaque_only(self):
        a = sample("fixtures/optics/glass.json", None)
        self.assertEqual(leaf_profile(a.report), {})
        b = deepcopy(a)
        b.report.update(opaque_response="projected_v1", bark_response="groove_v1")
        self.assertEqual(leaf_profile(b.report), {"opaque_response": "projected_v1"})
        with self.assertRaisesRegex(ValueError, "opaque_response"):
            matched(a, b)
        a.report["opaque_response"] = "projected_v1"
        matched(a, b)

    def test_placed_and_standalone(self):
        for a in (sample(), sample("fixtures/elder/V01.treegen", None)):
            self.assertEqual(leaf_profile(a.report)["bark_response"], "hard_cutoff")
            a.report.update(opaque_response="projected_v1", bark_response="groove_v1",
                            leaf_response="groove_v1")
            matched(a, deepcopy(a))
            for k in ("opaque_response", "bark_response", "leaf_response"):
                b = deepcopy(a)
                del b.report[k]
                with self.subTest(key=k), self.assertRaisesRegex(ValueError, k):
                    matched(a, b)
                b.report[k] = ""
                with self.subTest(empty=k), self.assertRaisesRegex(ValueError, k):
                    matched(a, b)


if __name__ == "__main__":
    main()
