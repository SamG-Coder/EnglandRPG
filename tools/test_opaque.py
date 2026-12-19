"""Regression checks for the projected opaque material at a smooth edge."""

from unittest import TestCase, main

import numpy as np

from check_grain import norm, projected_response
from check_room import opaque_response


UP = np.array([0., 0., 1.])
N = norm(np.array([.8, -.2, .45]))
RHO = np.array([.71, .47, .3])


class Opaque(TestCase):
    def test_profile(self):
        tagged = {"opaque_response": "projected_v1"}
        self.assertIsNone(opaque_response({}, {}))
        self.assertEqual(opaque_response(tagged, tagged), "projected_v1")
        for records in [({}, tagged), (tagged, {}), ({"opaque_response": None},),
                        ({"opaque_response": "projected_v2"},)]:
            with self.subTest(records=records), self.assertRaises(RuntimeError):
                opaque_response(*records)

    def test_flat(self):
        # Unit matte and normal-incidence GGX have analytic values.
        for rough in (.18, .57, .94):
            diffuse, gloss = projected_response(UP, UP, UP, UP[None], RHO, .2, rough)
            np.testing.assert_allclose(diffuse[0], .8*RHO/np.pi, rtol=1.e-12)
            self.assertAlmostEqual(gloss[0], .2/(4*np.pi*rough**4), places=9)

    def test_exchange(self):
        # Include a direction below the mapped normal, a near tangent and
        # views that take each side of the projected-area minimum.
        axes = [UP, N, norm(-N+UP), norm([1., -.3, .0005]), norm([-.6, -.1, .6])]
        for a, b in zip(axes, axes[1:]+axes[:1]):
            for rough in (.22, .55, .82):
                f, p = projected_response(UP, N, a, b[None], RHO, .13, rough)
                g, q = projected_response(UP, N, b, a[None], RHO, .13, rough)
                np.testing.assert_allclose(f/b[2], g/a[2], rtol=1.e-12)
                np.testing.assert_allclose(p/b[2], q/a[2], rtol=1.e-12)
                self.assertTrue((f > 0.).all() and p[0] >= 0.)
        f, p = projected_response(UP, N, UP, np.array([-UP, [1., 0., 0.]]), RHO, .2, .3)
        self.assertFalse(f.any() or p.any())

    def test_hemispherical_power(self):
        z, w = np.polynomial.legendre.leggauss(80)
        z = (z+1.)*.5
        phi = np.arange(144)*np.pi/72
        u, v = np.meshgrid(phi, z)
        r = np.sqrt(1.-v*v)
        wi = np.stack([r*np.cos(u), r*np.sin(u), v], axis=-1).reshape(-1, 3)
        weights = np.repeat(w*np.pi/len(phi), len(phi))
        for wo in (UP, N, norm([1., 0., .006]), norm([-.85, 0., .03])):
            for rho in (RHO, np.ones(3), np.array([.33, .1, .22])):
                for rough in (.4, .56, .8):
                    matte, glossy = projected_response(UP, N, wo, wi, rho, .14, rough)
                    total = weights @ (matte+glossy[:, None])
                    self.assertTrue(np.all((total >= 0.) & (total <= 1.+1.e-6)), total)
                    if np.all(rho == 1.):
                        np.testing.assert_allclose(weights @ matte, [.86]*3, rtol=1.e-12)


if __name__ == "__main__":
    main()
