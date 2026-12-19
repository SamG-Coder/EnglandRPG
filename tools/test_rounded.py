"""Audit a synthetic topology in memory. No .blend file or native export is written."""
from copy import deepcopy
from unittest import TestCase, main, skipUnless
from unittest.mock import patch

import numpy as np
import check_rounded as cr


def synthetic(base):
    """Split the original eight corner chords 16 ways, preserving their shape.

    The CPU control intentionally leaves the geometry linear. Only the export
    contract, including reindexed vertices and UV seams, is under test here.
    """
    h, v, t = base
    stock = np.unique(t[cr.START:cr.END])
    rows = cr.RINGS
    old = v[stock]
    section = old[:rows*60].reshape(rows, 60, 16)
    seam = old[-233:-120]
    caps = old[-120:].reshape(2, 60, 16)
    rail = np.concatenate((section, seam[:, None]), axis=1)
    end = np.concatenate((caps, caps[:, :1]), axis=1)
    steps = np.ones(60, dtype=int)
    steps[[14, 15, 28, 29, 44, 45, 58, 59]] = 16
    i = np.repeat(np.arange(60), steps)
    w = ((np.arange(180)-(np.cumsum(steps)-steps)[i])/steps[i]).astype("<f4")[None, :, None]

    def split(src):
        result = src[:, i]+(src[:, i+1]-src[:, i])*w
        result[:, :, 4:7] /= np.linalg.norm(result[:, :, 4:7], axis=2, keepdims=True)
        return result

    side = np.concatenate((split(rail), rail[:, -1:]), axis=1)
    centres = old[60*rows:60*rows+2]
    fresh = np.concatenate((side.reshape(-1, 16), split(end).reshape(-1, 16), centres))
    mapping = np.ones(len(v), bool)
    mapping[stock] = False
    other = v[mapping]
    origin = np.arange(len(fresh), dtype="<u4")+len(other)
    key = origin[:rows*181].reshape(rows, -1)
    q = key[:-1, :-1].ravel()
    around = np.empty((len(q)*2, 3), dtype="<u4")
    around[::2] = np.stack((q, q+1, q+182), axis=1)
    around[1::2] = np.stack((q, q+182, q+181), axis=1)
    a = origin[rows*181:-2].reshape(2, 180)
    b = np.roll(a, -1, axis=1)
    bottom = np.stack((b[0], a[0], np.full_like(a[0], origin[-2])), axis=1)
    top = np.stack((a[1], b[1], np.full_like(a[1], origin[-1])), axis=1)
    ix = (mapping.cumsum()-1).astype("<u4")
    indices = np.concatenate((ix[t[:cr.START]], around, bottom, top, ix[t[cr.END:]]))
    return cr.rounded_header(h), np.concatenate((other, fresh)), indices


@skipUnless(all(cr.SEATED.with_suffix(ext).is_file() for ext in cr.BASE), "requires seated export")
class Rounded(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = cr.read(cr.SEATED, cr.ROOM)
        cls.trial = synthetic(cls.base)

    def test_counts(self):
        self.assertEqual(cr.counts(cr.SEATED), (345393, 667788))
        self.assertEqual(cr.counts(cr.SEATED, True), (547914, 902147))
        self.assertEqual(cr.COUNTS, (359193, 694908))
        self.assertEqual(tuple(a+b for a, b in zip(cr.COUNTS, cr.TREE)), (561714, 929267))
        info = cr.compare(self.base, self.trial)
        self.assertEqual(info["unchanged_triangles"], 654228)
        self.assertEqual(info["post"]["records"], 20815)

    def test_digest_inputs(self):
        for ext, sha in cr.BASE.items():
            self.assertEqual(cr.digest(cr.SEATED.with_suffix(ext)), sha)
        with patch.object(cr, "digest", side_effect=[*cr.BASE.values(), "bad"]):
            with self.assertRaisesRegex(ValueError, "rounded maps"):
                cr.check_files(cr.SEATED, cr.ROUNDED)

    def test_retinted_or_remapped_post(self):
        _, v, t = self.trial
        j = t[cr.STOP-1, 2]
        for column in (9, 12, 13):
            v.view("<u4")[j, column] ^= 1
            try:
                with self.subTest(column=column), self.assertRaisesRegex(ValueError, "finish"):
                    cr.compare(self.base, self.trial)
            finally:
                v.view("<u4")[j, column] ^= 1

    def test_headers(self):
        h = deepcopy(self.trial[0])
        h["parts"][11]["motion"]["pivot"][0] += .0001
        with self.assertRaisesRegex(ValueError, "metadata"):
            cr.compare(self.base, (h, *self.trial[1:]))

    def test_corner_and_stock_changes(self):
        _, v, t = self.trial
        # Include other timber in the same part, the last emitter, the very
        # first triangle and a bit-only distinction in a zero emission flag.
        for i, column, msg in [(0, 1, "corner"), (cr.START-1, 11, "corner"),
                               (cr.STOP, 12, "corner"), (-1, 7, "corner"),
                               (cr.START, 14, "chart"), (cr.STOP-1, 11, "emission")]:
            j = t[i, 0]
            bits = v.view("<u4")
            bits[j, column] ^= 0x80000000 if i == cr.START-1 else 1
            try:
                with self.subTest(i=i), self.assertRaisesRegex(ValueError, msg):
                    cr.compare(self.base, self.trial)
            finally:
                bits[j, column] ^= 0x80000000 if i == cr.START-1 else 1
        old = t[cr.START].copy()
        try:
            t[cr.START] = old[::-1]
            with self.assertRaisesRegex(ValueError, "edge"):
                cr.compare(self.base, self.trial)
        finally:
            t[cr.START] = old


if __name__ == "__main__":
    main()
