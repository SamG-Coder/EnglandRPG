"""Check that intentionally broken CPU laws are rejected."""
import unittest
from unittest.mock import patch

import numpy as np

import check_bark_furnace as check


old_evaluate = check.evaluate
old_sample = check.sample_gloss
old_matte = check.matte


def adjusted(mode):
    def evaluate(o, i, c, s, alpha, pigment):
        f, p, g = old_evaluate(o, i, c, s, alpha, pigment)
        if mode == 'pigment':
            f = (f-g)*pigment+g
        if mode == 'asymmetric':
            f *= 1.+.02*o[2]
        if mode == 'conditional_pdf' and np.isscalar(o[2]):
            null = check.null_probability(o[2], alpha)
            p /= 1.-check.SPEC*null
        return f, p, g
    return evaluate


def skip_null(z, alpha):
    null, weight = old_sample(z, alpha)
    return null, weight/(1.-null)


def undamped(o, i, c, s):
    h = s/(1.+c)
    m = h/(1.+h)
    L = (1.-h*h)/(2.+h+h*h)
    cap = min(m, .30*check.WIDTH**2*(.5-m))
    return old_matte(o, i, c, s)*(1.+L*cap)


class RejectBrokenLaws(unittest.TestCase):
    def test_regressions(self):
        cases = [
            ("repeat pigment", "pigment_error", dict(evaluate=adjusted("pigment"))),
            ("view-dependent gain", "reciprocity", dict(evaluate=adjusted("asymmetric"))),
            ("conditional PDF", "pdf_error", dict(evaluate=adjusted("conditional_pdf"))),
            ("discard null samples", "sample_gloss_error", dict(sample_gloss=skip_null)),
            ("omit normalizer", "bounce_error", dict(matte=undamped)),
            ("narrow angular guard", "diffuse_turn", dict(WIDTH=.04)),
        ]
        for name, expected, changes in cases:
            with self.subTest(name=name), patch.multiple(check, **changes):
                with self.assertRaisesRegex(ValueError, expected):
                    check.audit(32)

    def test_positive(self):
        stats = check.audit(32)
        self.assertEqual(stats["views"], 147)


if __name__ == "__main__":
    unittest.main()
