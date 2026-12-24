import unittest

import complexion
import numpy as np


class Skin(unittest.TestCase):
    def face(self, tone):
        v = np.zeros((60, 16), "f4")
        v[:, 1], v[:, 2] = -0.1, np.linspace(1.5, 1.75, 60)
        v[:, 8:11] = tone
        v[::7, 8:11] *= 0.8
        return v

    def test_a_man_who_is_far_too_dark_gets_the_skin_of_the_others(self):
        times = complexion.share(self.face((0.71, 0.23, 0.12)), 0.0, "weathered")
        np.testing.assert_allclose(times * (0.71, 0.23, 0.12), complexion.TONES["weathered"], rtol=1e-4)

    def test_pale_and_weathered_men_stay_as_they_are(self):
        for tone in (*complexion.TONES.values(), (1.13, 0.487, 0.35)):
            self.assertIsNone(complexion.share(self.face(tone), 0.0, "weathered"))


if __name__ == "__main__":
    unittest.main()
