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

    def test_whoever_has_the_skin_of_his_work_stays_as_he_is(self):
        for name, tone in complexion.TONES.items():
            self.assertIsNone(complexion.share(self.face(np.array(tone) * (0.98, 0.97, 0.98)), 0.0, name))

    def test_a_labourer_among_the_pale_gets_the_skin_of_the_field(self):
        times = complexion.share(self.face(complexion.TONES["pale"]), 0.0, "field")
        self.assertLess(times.max(), 0.9)

    def test_who_works_indoors_is_fair_and_who_works_in_the_field_is_tanned(self):
        to_xyz = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
        angle = {}
        for name, tone in complexion.TONES.items():
            _, y, z = np.cbrt(to_xyz @ (0.503 * np.array(tone)) / (0.9505, 1.0, 1.089))
            angle[name] = np.degrees(np.arctan2(116 * y - 66, 200 * (y - z)))
        self.assertGreater(angle["pale"], angle["weathered"])
        self.assertGreater(angle["weathered"], 41)
        self.assertTrue(20 < angle["field"] < 28, angle)

    def test_fair_lips_are_red_and_a_second_time_changes_nothing(self):
        v = self.face(complexion.TONES["pale"])
        v[5, :3], v[5, 8:11] = (0.0, -0.11, 1.532), (1.16, 0.47, 0.38)
        once = complexion.lips(v, 0.0)
        np.testing.assert_allclose(once[5, 9:11] / once[5, 8], complexion.LIPS, rtol=1e-3)
        np.testing.assert_allclose(once[6:], v[6:])
        np.testing.assert_allclose(complexion.lips(once, 0.0), once, rtol=1e-5)


if __name__ == "__main__":
    unittest.main()
