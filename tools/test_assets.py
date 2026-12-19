"""Temporary data only. No acceptance records are written to the project."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from assets import CRITERIA, REJECTED, verify


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.entries = []
        for key in ("S1.1", "S2.1"):
            files = ["source", "picture", "review", f"assets/production/{key}/test.bin"]
            hashes = {}
            for name in files:
                f = self.root / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b"test")
                hashes[name] = sha256(f.read_bytes()).hexdigest()
            self.entries.append(dict(id=key, name="test", references=["source"], previews=["picture"],
                                     review="review", deficiencies=[], reviewer="test", decision="test",
                                     status="Approved", digests=hashes, dependencies=[],
                                     assessment=dict.fromkeys(CRITERIA, "test")))
        self.entries[1]["dependencies"] = ["S1.1"]

    def test_closed_and_ordered(self):
        self.assertEqual(list(verify(self.root, self.entries, ["S2.1"])), ["S1.1", "S2.1"])
        (self.root/"picture").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            verify(self.root, self.entries, ["S2.1"])

    def test_invalid_graph_and_review(self):
        for update in (dict(dependencies=["S2.1"]), dict(dependencies=["M3.1"]),
                       dict(status=REJECTED, deficiencies=["test"]), dict(assessment={}),
                       dict(id="S2.1"), dict(status="ready"), dict(reviewer=" "),
                       dict(previews=["../picture"]), dict(deficiencies=["test"])):
            with self.subTest(update=update), self.assertRaises(ValueError):
                entries = deepcopy(self.entries)
                entries[0].update(update)
                verify(self.root, entries, ["S2.1"])

    def test_no_fixture_payload(self):
        hashes = self.entries[0]["digests"]
        hashes["source2"] = hashes.pop("assets/production/S1.1/test.bin")
        (self.root/"source2").write_bytes(b"test")
        with self.assertRaises(ValueError):
            verify(self.root, self.entries, ["S1.1"])


if __name__ == "__main__":
    unittest.main()
