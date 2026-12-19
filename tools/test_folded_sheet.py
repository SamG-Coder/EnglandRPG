"""CPU checks for a two-sided projected groove with geometric Smith GGX."""
import unittest

import numpy as np


SPEC, TRANSMIT, BAND = .036, .26, .16


def direction(z, azimuth):
    h = np.sqrt(1.-z*z)
    return np.stack([np.cos(azimuth)*h, np.sin(azimuth)*h, z], -1)


def disk(order, phi):
    # Quadrature for projected geometric area on the unit hemisphere.
    t, w = np.polynomial.legendre.leggauss(order)

    def strip(edges):
        a, b = edges[:-1, None], edges[1:, None]
        return ((a+b+(b-a)*t)*.5).ravel(), ((b-a)*w*.5).ravel()

    h, wh = strip(np.array([0., .02, BAND, .5, 1.]))
    edges = np.array([0., .02, .2, np.pi/2, np.pi])
    p, wp = strip(np.r_[-edges[:0:-1], edges])
    # Split around the specular peak at the opposite azimuth.
    z, a = np.meshgrid(h, p+phi+np.pi, indexing="ij")
    mass = np.outer(h*wh, wp)/np.pi
    return direction(z.ravel(), a.ravel()), mass.ravel()


def scatter(eye, source, tilt, alpha):
    """Pi times the BRDF. Both vectors point away from the sheet."""
    c, s = np.cos(tilt), np.sin(tilt)
    t = s/(1.+c)
    mean = t/(1.+t)
    contrast = (1.-t*t)/(2.+t+t*t)
    cap = min(mean, .30*BAND*BAND*(.5-mean))

    def fold(v):
        # Negate the whole vector on the lower side, including X and Y.
        a = np.sign(v[..., 2:])*v
        z = a[..., 2]
        q = np.clip(-s*a[..., 0]/(c*z), 0., 1.)
        f = np.minimum(1., z/BAND)
        return a, (q-mean)*f*f*(3.-2.*f)

    o, b = fold(eye)
    i, d = fold(source)
    same = eye[..., 2]*source[..., 2] > 0.
    matte = (1.+contrast*b*d/max(mean, 1.e-6))/(1.+contrast*cap)
    diffuse = (1.-SPEC)*matte
    ci, co = i[..., 2], o[..., 2]
    h = o+i
    nh2 = h[..., 2]**2/np.sum(h*h, axis=-1)
    a2 = alpha*alpha
    normal = a2/(1.+(a2-1.)*nh2)**2
    smith = ci*np.sqrt(a2+(1.-a2)*co*co)+co*np.sqrt(a2+(1.-a2)*ci*ci)
    gloss = SPEC*.5*normal/smith
    return np.stack([np.where(same, diffuse*(1.-TRANSMIT), 0.),
                     np.where(same, 0., diffuse*TRANSMIT),
                     np.where(same, gloss, 0.)], -1)


class FoldedSheet(unittest.TestCase):
    def test_patch_side_reversal_and_transmission(self):
        rng = np.random.default_rng(909)
        v = direction(rng.uniform(.0001, 1., 20000), rng.uniform(-np.pi, np.pi, 20000))
        u = v[::-1].copy()
        for tilt in np.radians([0., .1, 12., 27., 52., 65.]):
            r = scatter(v, u, tilt, .14)
            t = scatter(v, -u, tilt, .14)
            self.assertGreaterEqual(min(r.min(), t.min()), 0.)
            np.testing.assert_allclose(r[:, 0]/(1.-TRANSMIT), t[:, 1]/TRANSMIT, rtol=1.e-12)
            self.assertEqual(r[:, 1].max()+t[:, [0, 2]].max(), 0.)
            np.testing.assert_allclose(r, scatter(-u, -v, tilt, .14), rtol=1.e-12)
            np.testing.assert_allclose(t, scatter(-u, v, tilt, .14), rtol=1.e-12)
            if tilt == 0.:
                np.testing.assert_allclose(r[:, 0], (1.-SPEC)*(1.-TRANSMIT), rtol=1.e-12)

    def test_reciprocal_furnace(self):
        peak = 0.
        for phi in (0., 1.4, np.pi):
            q, area = disk(16, phi)
            self.assertAlmostEqual(area.sum(), 1., places=12)
            for z in (.01, .05, .16, .7):
                beam = direction(z, phi)
                for tilt in np.radians([0., 5., 15., 35., 60.]):
                    for alpha in (.135, .37):
                        outgoing = scatter(q, beam, tilt, alpha)+scatter(-q, beam, tilt, alpha)
                        incoming = scatter(beam, q, tilt, alpha)+scatter(beam, -q, tilt, alpha)
                        np.testing.assert_allclose(incoming, outgoing, rtol=1.e-12)
                        r, t, g = area @ outgoing
                        self.assertAlmostEqual(r/(1.-TRANSMIT), t/TRANSMIT, places=10)
                        # Coarse quadrature across clipping boundaries.
                        self.assertLessEqual(r+t, 1.-SPEC+.001)
                        self.assertLessEqual(g, SPEC+.001)
                        peak = max(peak, r+t+g)
        self.assertLessEqual(peak, 1.001)

    def test_uncorrected_projected_area_control(self):
        # A forward furnace cannot rule out an unphysical reverse lobe.
        # Clipped fixed tilt has furnace mass (1+cos(theta))/2. With
        # the beam along +X its integrated flux includes a 1/z factor.
        tilt = np.radians(15.)
        n = direction(np.cos(tilt), 0.)
        beam = direction(.01, 0.)
        q, mass = disk(24, 0.)
        forward = mass @ (np.maximum(q@n, 0.)/q[:, 2])
        self.assertAlmostEqual(forward, .5*(1.+n[2]), delta=1.e-4)
        self.assertGreater((beam@n)/beam[2], 20.)


if __name__ == "__main__":
    unittest.main()
