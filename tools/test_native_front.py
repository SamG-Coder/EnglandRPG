"""CPU-only regression using the full diagnostic V01 films without rewriting them."""
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

import check_native_front as check
from check_motion import Film, Visibility, Y, neighborhood
from check_foliage_front import grade, total


class Subset:
    """Expose native-layout indices for the retained 192 by 108 full films."""

    def __init__(self, source):
        self.path = source.path
        self.w, self.h = source.w, source.h
        self.report = r = deepcopy(source.report)
        if source.analysis:
            r["keyframes"] = list(check.KEEP)
            for i, row in enumerate(r["frames"]):
                if i not in check.KEEP:
                    row["rays"] = None
            r["ray_totals_for_captured_frames"] = np.sum(
                [r["frames"][i]["rays"] for i in check.KEEP], axis=0).tolist()
            self.load = source.load
        else:
            r["frames"] = [r["frames"][i] for i in check.POSES]
            r["ray_totals_for_captured_frames"] = np.sum(
                [row["rays"] for row in r["frames"]], axis=0).tolist()
            self.load = lambda j: source.load(check.POSES[j])
        self.frames = r["frames"]


class TestSparseSupport(unittest.TestCase):
    def test_masks_and_switches(self):
        tags = np.tile(np.array([1, 1, 2, 3, 3]), (3, 1))
        masks = check.masks_for(tags)
        self.assertEqual(masks["bark_edge"].sum(), 3)
        self.assertEqual(masks["leaf_bark"].sum(), 3)
        self.assertEqual(masks["leaf_sweep"].sum(), 3)
        self.assertFalse(masks["bark_sweep"].any())
        fixed = defaultdict(lambda: np.zeros(3))
        changed = defaultdict(lambda: np.zeros(3))
        old = tags.copy()
        old[0, 1], old[0, 3] = 2, 2
        image = np.where(old == tags, .5, .8)
        check.fixed_pixel(fixed, changed, "adjacent", masks, tags, old,
                          image, np.full_like(image, .5), np.ones_like(image))
        self.assertEqual(check.summarize(fixed, "adjacent")["all"]["pairs"], 13)
        info = check.summarize(changed, "adjacent")
        self.assertAlmostEqual(info["changed"]["flicker"], .3)
        self.assertEqual(info["changed_bark"]["pairs"], 1)
        self.assertEqual(info["changed_leaf_sweep"]["pairs"], 1)
        self.assertAlmostEqual(info["screen"]["flicker"], .6/15)

    def test_routes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            check.write_routes(root)
            check.write_routes(root)
            route = json.loads((root/"route.json").read_text(encoding="utf8"))
            frozen = root/"frozen.json"
            self.assertEqual(len(route), 120)
            self.assertEqual(json.loads(frozen.read_text(encoding="utf8")), [route[i] for i in check.POSES])
            self.assertEqual(route[108:], [route[108]]*12)
            frozen.write_text("[]", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "route changed"):
                check.write_routes(root)
            self.assertEqual(frozen.read_text(encoding="utf8"), "[]")


# Optional full diagnostic films. A clean checkout can still run the CPU-only tests above.
FIXTURES = Path("out/foliage/front/native-test")
HAS_FILMS = all((FIXTURES/k/"report.json").is_file() for k in ("live", "control", "refA", "refB"))


@unittest.skipUnless(HAS_FILMS, "optional diagnostic front films absent")
class TestNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = FIXTURES
        cls.live, cls.base = (Film(p/k, "Analysis") for k in ("live", "control"))
        cls.refs = [Film(p/k, "Reference") for k in ("refA", "refB")]
        cls.size = cls.live.w, cls.live.h
        cls.spp = cls.refs[0].report["samples"]

    def setUp(self):
        self.movie = Subset(self.live)
        self.ref = list(map(Subset, self.refs))
        self.control = Subset(self.base)

    def test_compare_full_route(self):
        result = check.evaluate(self.movie, self.ref, self.control, self.size, self.spp)
        json.dumps(result, allow_nan=False)
        self.assertEqual(result["consecutive_pairs"], [
            (20, 21), (54, 55), (58, 59), (91, 92), (108, 109), (109, 110)])
        # Independently run the original Visibility through all 120 steps.
        v = Visibility(self.live.h, self.live.w)
        frames = []
        for i in range(len(self.live.frames)):
            buf = self.live.load(i)
            v.observe(buf, False)
            if i not in check.KEEP:
                continue
            a, b = [f.load(i)[0, ..., :3] @ Y for f in self.refs]
            image, target = buf[1, ..., :3] @ Y, (a+b)/2
            flat = neighborhood(v.id)
            linked, delta = np.zeros_like(flat), np.zeros_like(image)
            if i-1 in check.KEEP:
                linked = v.same & flat & previous[v.links]
                delta = abs((image-target)-error[v.links])
            frames.append([image, target, abs(a-b)/2, delta, linked, v.id & 65535])
            error, previous = image-target, flat
        image, target, half, delta, linked, tag = [np.stack(a) for a in zip(*frames)]
        for section, take in (("groups", slice(None)), ("moving", slice(8)), ("held", slice(8, None))):
            for part, name in enumerate(("bark", "leaf", "sweep"), 1):
                expect = grade(tag[take] == part, image[take], target[take], half[take],
                               delta[take], linked[take])
                got = result[section][name]
                for key in ("pixels", "error", "bias", "noise", "linked_pairs", "flicker"):
                    self.assertAlmostEqual(got[key], expect[key], places=12)
        for key, now, old in (("adjacent", [9, 10], [8, 9]), ("endpoint", [11], [8])):
            mask = (tag[now] == 2) & (tag[old] == 2)
            expect = total(abs(image[now]-image[old])[mask])/total(np.maximum(.01, target[now][mask]))
            self.assertAlmostEqual(result[key]["leaf"]["flicker"], expect, places=12)
            data = result["held_transitions"][key]
            self.assertEqual(data["screen"]["pairs"], mask.size)
            change = tag[now] != tag[old]
            self.assertEqual(data["changed"]["pairs"], change.sum())
            self.assertEqual(data["changed_bark"]["pairs"] + data["changed_leaf_sweep"]["pairs"],
                             change.sum())
            bark = change & ((tag[now] == 1) | (tag[old] == 1))
            expect = total(abs(image[now]-image[old])[bark])/total(np.maximum(.01, target[now][bark]))
            self.assertAlmostEqual(data["changed_bark"]["flicker"], expect, places=12)

    def test_invalid_metadata(self):
        def ok():
            check.validate(self.movie, self.ref, None, self.size, self.spp)
        for seed in (1, 65537, 0xffffffff):
            self.movie.report["seed"] = seed
            ok()
        for key, value in (("exposure", -.75), ("width", 193), ("validation", False),
                           ("seed", 47000), ("seed", 88001+32)):
            old, self.movie.report[key] = self.movie.report[key], value
            with self.assertRaises(ValueError, msg=key):
                ok()
            self.movie.report[key] = old
        self.ref[0].report["as"]["triangles"] -= 1
        with self.assertRaises(ValueError):
            ok()
        self.ref[0].report["as"]["triangles"] += 1
        self.ref[1].frames[0]["rays"][0] += 1
        with self.assertRaisesRegex(ValueError, "ray counts"):
            ok()
        self.ref[1].frames[0]["rays"][0] -= 1
        self.movie.frames[102]["updates"] = [0, 0]
        with self.assertRaisesRegex(ValueError, "geometry updates"):
            ok()
        self.movie.frames[102]["updates"] = [2, 1]
        self.movie.frames[115]["light"][0][0] += .001
        with self.assertRaises(ValueError):
            ok()

    def test_reject_raw_or_guide(self):
        original = self.control.load
        for k in (0, 2, 3):
            def altered(i):
                buf = original(i).copy()
                buf.view("<u4")[k, 0, 0, 0] ^= np.uint32(1)
                return buf
            self.control.load = altered
            with self.assertRaisesRegex(ValueError, "raw input or guide"):
                check.evaluate(self.movie, self.ref, self.control, self.size, self.spp)


if __name__ == "__main__":
    unittest.main()
