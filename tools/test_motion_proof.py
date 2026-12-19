"""Small CPU-only comparisons against the existing film checkers."""
from io import BytesIO
from contextlib import closing
from tempfile import TemporaryDirectory
import os
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main, skipUnless

import numpy as np

from motion_proof import Response, Geometry, extract, REST
import check_occlusion as oc
import check_response as cr
from check_motion import Film
import check_continuous as drive


# Only opt into loading a native library via an explicit trusted folder.
EMBREE = os.getenv("ENGLANDRPG_EMBREE")
TEST_OUTPUT = Path("out").resolve()
HAS_ANCHORS = all(Path(p).is_file() for p in
                  ("out/hd320/v122/00182.bin", "out/hd320/measure/masks.npz",
                   "out/takeover/seated/reference/00015.bin",
                   "out/takeover/seated/referenceB/00015.bin", "out/seated/grain.maps"))
needs_anchors = skipUnless(HAS_ANCHORS, "requires retained 320 by 180 comparison films")


class TestStreaming(TestCase):
    @classmethod
    def setUpClass(cls):
        TEST_OUTPUT.mkdir(exist_ok=True)

    def test_trial_inputs(self):
        b = np.zeros((4, 4, 6, 4), np.float32)
        masks = np.ones((3, 4, 6), np.uint8)
        masks[1:] = 0
        masks[1, 2, 2] = 5
        b[2, :, :, 2].view("<u4")[:] = 1
        data = extract(9, masks, b, b[0], b[0], 64, 64)
        initial = drive.guides(b)
        b[2, ..., 0].view("<u4")[0, 0] = 1
        b[1, 2, 2, :3] = 1.
        new, changed = drive.substitute(data, initial, b)
        self.assertEqual(changed, dict(flow=True, raw=False))
        self.assertEqual(new["y"][0], np.float32(1))
        b[3, 0, 0, 3] = 1.
        with self.assertRaises(ValueError):
            drive.substitute(data, initial, b)

    @needs_anchors
    def test_sparse_trial(self):
        # Build an ephemeral sparse-only fixture without pretending that
        # unobserved poses have valid physical witnesses.
        args = SimpleNamespace(scene=Path("out/seated/grain.json"),
                               control=Path("out/hd320/v122"), reference=Path("out/takeover/seated/reference"),
                               also=Path("out/takeover/seated/referenceB"), fresh=False, block=32, run=None,
                               trial=None, trial_live=Path("out/hd320/v122"), sparse=True)
        live, anchors, _, spec = drive.prepare(args)
        refs = {i: (anchors, j) for j, i in enumerate(oc.CHECK)}
        masks, _ = oc.reload_masks(live, SimpleNamespace(scene=args.scene, reuse=Path("out/hd320/measure")))
        with TemporaryDirectory(dir=TEST_OUTPUT) as tmp:
            args.out = root = Path(tmp).resolve(strict=True)
            self.assertEqual(root.parent, TEST_OUTPUT)
            args.comparison = root/"result"
            drive.write(root/"case.json", spec)
            drive.write(root/"scores.json", dict(case=drive.fingerprint(spec), test_only=True))
            for start, stop in drive.blocks(spec):
                folder = root/f"stage-{start}"
                folder.mkdir()
                drive.write(folder/"record-0.json", live.report)
                rows = []
                for i in range(start, stop):
                    row = dict(frame=i)
                    if i in oc.SPARSE_FRAMES:
                        buf, a, b, n, m, raw = drive.observe(i, live, refs)
                        data = extract(i, masks["f"+str(i)], buf, a, b, n, m)
                        row.update(payload=raw, evidence=drive.report_in(folder, folder/f"f{i}.npz", data))
                    rows.append(row)
                obj = dict(case=drive.fingerprint(spec), folder=folder.name,
                           reports=[oc.digest(folder/"record-0.json")], start=start, stop=stop, records=rows)
                obj["sha256"] = drive.fingerprint(obj)
                drive.write(root/f"{start:03d}.json", obj)
            result = drive.trial(args)
            self.assertEqual(result["trial"], oc.grade(live, anchors, masks))
            self.assertEqual(result["trial"], result["baseline"])
            self.assertEqual(result["changed_previous_xy_frames"], [])
            self.assertEqual(result["changed_raw_frames"], [])

    @needs_anchors
    @skipUnless(EMBREE and Path(EMBREE).is_absolute(), "requires ENGLANDRPG_EMBREE")
    def test_resume(self):
        args = SimpleNamespace(scene=Path("out/seated/grain.json"),
                               control=Path("out/hd320/v122"), reference=Path("out/takeover/seated/reference"),
                               also=Path("out/takeover/seated/referenceB"), fresh=False, block=1, run=None)
        case = drive.prepare(args)
        live, anchors, _, spec = case
        self.assertEqual(spec, json.loads(json.dumps(spec)))
        self.assertEqual(drive.missing(range(23, 27), spec["reused_poses"]), [23, 26])
        refs = {i: (anchors, j) for j, i in enumerate(oc.CHECK)}
        previous = drive.observe(24, live, refs)[-1]
        masks, _ = oc.reload_masks(live, SimpleNamespace(scene=args.scene, reuse=Path("out/hd320/measure")))
        response = Response(spec["parts"], 1)
        # Deliberately simulate a process restart. Only the preceding pose
        # enters the current light-pair test. It cannot be scored twice.
        response.rows.extend([{}]*25)
        with TemporaryDirectory(dir=TEST_OUTPUT) as tmp:
            root = Path(tmp).resolve(strict=True)
            self.assertEqual(root.parent, TEST_OUTPUT)
            folder = root/"stage"
            folder.mkdir()
            with closing(oc.CPU(Path(EMBREE))) as cpu, closing(oc.World(cpu, live, args.scene)) as world:
                obj = drive.block(folder, case, 25, 26, live, refs, [], cpu, world, response, previous)
            obj.update(case=drive.fingerprint(spec), folder=folder.name)
            obj["sha256"] = drive.fingerprint(obj)
            drive.write(root/"025.json", obj)
            restored, where = drive.load_block(root, spec, 25, 26)
            self.assertEqual(restored, obj)
            data = drive.read_saved(where, restored["records"][0])
            self.assertTrue(np.array_equal(data["masks"], masks["f25"]))
            self.assertGreater(response.report()["results"]["valid"]["pixels"], 0)
            tamper = restored["records"][0]
            tamper["evidence"]["sha256"] = "0"*64
            with self.assertRaises(ValueError):
                drive.read_saved(where, tamper)

    @needs_anchors
    def test_geometric(self):
        scene = Path("out/seated/grain.json")
        base = Path("out/hd320")
        live = Film(base/"v122", "Analysis")
        a, b = (Film(Path("out/takeover/seated")/p, "Reference")
                for p in ("reference", "referenceB"))
        oc.validate(live, [a, b], scene)
        masks, _ = oc.reload_masks(live, SimpleNamespace(scene=scene, reuse=base/"measure"))
        oc.check_masks(masks, live)
        expected = oc.grade(live, [a, b], masks)
        g = Geometry(live.report["parts"])
        size = 0
        for i in oc.retained(live):
            j = oc.CHECK.index(min(i, REST))
            data = extract(i, masks["f"+str(i)], live.load(i), a.load(j)[0],
                           b.load(j)[0], a.report["samples"], b.report["samples"])
            tmp = BytesIO()
            np.savez_compressed(tmp, **data)
            size += tmp.tell()
            tmp.seek(0)
            with np.load(tmp, allow_pickle=False) as content:
                g.add(dict(content))
        print("Archive bytes", size)
        self.assertEqual(g.report(), expected)

    @skipUnless(all((Path("out/motion/placed")/x/"00119.bin").is_file() for x in
                    ("v118", "refA", "refB")), "requires retained guided films")
    def test_light_response(self):
        base = Path("out/motion/placed")
        live = Film(base/"v118", "Analysis")
        a, b = (Film(base/p, "Reference") for p in ("refA", "refB"))
        expected = cr.compare(live.path, a.path, b.path)
        r = Response(live.report["parts"], live.report["seed"])
        for start in range(0, len(live.frames), 13):
            for i in range(start, min(start+13, len(live.frames))):
                r.add(i, live.load(i), live.frames[i], a.load(i)[0], b.load(i)[0],
                      a.report["samples"], b.report["samples"])
        actual = r.report()
        self.assertEqual(r.hash.hexdigest(), expected["raw_sha256"])
        self.assertEqual(actual["frame_pairs"], expected["frame_pairs"])
        self.assertEqual(actual["results"], expected["results"][live.path.name])
        restored = Response(live.report["parts"], live.report["seed"])
        for i, row in enumerate(actual["rows"]):
            restored.merge(i, row)
        self.assertEqual(restored.report(), actual)

    def test_border_and_hold(self):
        b = np.zeros((4, 4, 6, 4), np.float32)
        masks = np.ones((3, 4, 6), np.uint8)
        masks[1:] = 0
        masks[1, :, 0] = 4
        masks[1, 1, 1] = 5
        data = extract(15, masks, b, b[0], b[0], 64, 64)
        g = Geometry(["Upright"]*21)
        g.add(data)
        self.assertEqual(g.rows[0]["all"]["pixels"], 5)
        self.assertEqual(g.rows[0]["interior"]["pixels"], 1)
        with self.assertRaises(ValueError):
            extract(182, masks, b, b[0], b[0], 64, 64)
        with self.assertRaises(ValueError):
            g.add(data)

    def test_archive_serialization(self):
        # Tiny synthetic fixture to exercise the end-of-run writer. Its
        # values are unit-test inputs and never presented as renderer data.
        names = [f"fixture-{i}" for i in range(1, 22)]
        names[7] = "Upright"
        b = np.full((4, 5, 15, 4), .05, np.float32)
        masks = np.zeros((3, 5, 15), np.uint8)
        masks[0] = np.repeat([3, 21, 19], 5)
        b[2, ..., 2].view("<u4")[:] = masks[0]
        spec = dict(version=1, block=19, geometry=list(drive.GEOMETRY), controls=list(drive.CONTROLS),
                    intervals=[[1, 183], [200, 64], [310, 64]], parts=names,
                    size=[15, 5], steps=[None]*183, test_only=True)
        with TemporaryDirectory(dir=TEST_OUTPUT) as tmp:
            root = Path(tmp).resolve(strict=True)
            self.assertEqual(root.parent, TEST_OUTPUT)
            drive.write(root/"case.json", spec)
            for start, stop in drive.blocks(spec):
                folder = root/f"synthetic-unit-test-{start}"
                folder.mkdir()
                rows = []
                for i in range(start, stop):
                    sums = dict(valid=[1., 2., .2, .05, 0., .1, .03, .15, .08]) if i else {}
                    row = dict(frame=i, sums=sums)
                    if i in drive.GEOMETRY:
                        masks[1, 2, [2, 7, 12]] = 8 if i <= REST else 0
                        data = extract(i, masks, b, b[0], b[0], 64, 64)
                        row.update(evidence=drive.report_in(folder, folder/f"{i}.npz", data),
                                   audit=dict(id_errors=0, range_over_1mm=0), cpu_rays=0,
                                   alpha_rejections=0)
                    rows.append(row)
                obj = dict(case=drive.fingerprint(spec), folder=folder.name, reports=[],
                           start=start, stop=stop, records=rows)
                obj["sha256"] = drive.fingerprint(obj)
                drive.write(root/f"{start:03d}.json", obj)
            a = drive.grade(root)
            self.assertEqual(a, drive.grade(root))
            self.assertEqual(a["response"]["frame_pairs"], 182)
            self.assertEqual(a["geometry"]["summary"]["moving/interior"]["pixels"], 332)
            self.assertEqual(a["geometry"]["summary"]["static/all"]["pixels"], 0)


if __name__ == "__main__":
    main()
