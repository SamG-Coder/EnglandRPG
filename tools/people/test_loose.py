"""Checks for how loose the garments sit (wardrobe/loose.py)."""

import unittest

from wardrobe import hose, loose


class Loose(unittest.TestCase):
    def test_a_word_changes_one_garment(self):
        self.assertEqual(loose.fits(), loose.FITS)
        fits = loose.fits(["hose=0.5"])
        self.assertEqual((fits["hose"], fits["braies"]), (0.5, loose.FITS["braies"]))
        self.assertNotEqual(loose.FITS["hose"], 0.5)
        for word in ("cloak=0.5", "hose=1.5", "hose=", "hose"):
            with self.assertRaises(ValueError):
                loose.fits([word])

    def test_the_hose_are_tied_in_front_and_behind(self):
        # A quarter of the leg or more lies between the two points.
        apart = abs(hose.BEHIND - hose.POINT)
        self.assertGreater(min(apart, hose.COLUMNS - apart), hose.COLUMNS // 4)


if __name__ == "__main__":
    unittest.main()
