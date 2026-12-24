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

    def test_whoever_is_far_too_dark_gets_fair_skin(self):
        times = complexion.share(self.face((0.71, 0.23, 0.12)), 0.0, "weathered")
        np.testing.assert_allclose(times * (0.71, 0.23, 0.12), complexion.TONES["weathered"], rtol=1e-4)

    def test_pale_and_weathered_men_stay_as_they_are(self):
        for tone in (*complexion.TONES.values(), (1.17, 0.67, 0.50)):
            self.assertIsNone(complexion.share(self.face(tone), 0.0, "weathered"))

    def test_every_tone_is_fair_by_its_typology_angle(self):
        to_xyz = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
        for tone in complexion.TONES.values():
            _, y, z = np.cbrt(to_xyz @ (0.503 * np.array(tone)) / (0.9505, 1.0, 1.089))
            self.assertGreater(np.degrees(np.arctan2(116 * y - 66, 200 * (y - z))), 40)


if __name__ == "__main__":
    unittest.main()
