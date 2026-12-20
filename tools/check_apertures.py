"""Check projected-rectangle ray densities with NumPy, independently of the GPU."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/"blender"))
from holding_church_openings import all_apertures


def dot(x, y):
    return np.sum(x*y, axis=-1)


def unit(x):
    return x/np.linalg.norm(x, axis=-1, keepdims=True)


def shader(rectangles, p, n, d, old=False):
    """Float32 replay of the frame representation and the two arithmetic orders."""
    r, p, n, d = [np.asarray(a, np.float32) for a in (rectangles, p, n, d)]
    e, h = r[:, 3:5], r[:, 5]
    w = np.hypot(e[:, 0], e[:, 1])
    inv = 1./w
    area = 4.*w*h
    gap = r[None, :, :3]-p[:, None]
    perp = np.stack((-e[:, 1], e[:, 0]), axis=1)
    proj = abs(dot(gap[..., :2], perp))*inv
    r2 = (1./inv)**2+h*h if old else dot(e, e)+h*h
    front = np.maximum(0., dot(gap, n[:, None])+.55*np.sqrt(r2))
    den = dot(gap, gap)+.27*r2
    weights = area*proj*front/(den*den)
    axis = e*inv[:, None]
    side = dot(d[:, None, :2], perp*inv[:, None])
    travel = dot(gap[..., :2], perp*inv[:, None])
    span = abs(side)
    usable = span >= 1.e-8
    t = travel/np.where(usable, side, 1.)
    if old:
        off = d[:, None]*t[..., None]-gap
        hit = usable & (t > 0.) & (abs(off[..., 2]) <= h) & (abs(dot(off[..., :2], axis))*inv <= 1.)
    else:
        off = d[:, None]*travel[..., None]-gap*side[..., None]
        hit = (usable & (travel*side > 0.) & (abs(off[..., 2]) <= h*span)
               & (abs(dot(off[..., :2], axis))*inv <= span))
    contribution = np.where(hit, weights*t*t/(np.maximum(span, 1.e-8)*area), 0.)
    total = weights.sum(1)
    return hit, weights, np.where(total > 1.e-6, contribution.sum(1)/np.maximum(total, 1.e-6), 0.)


def reference(rectangles, p, n, d):
    """Solve ray intersections in metres using 2D determinants, in float64."""
    r, p, n, d = [np.asarray(a, np.float64) for a in (rectangles, p, n, d)]
    e, h = r[:, 3:5], r[:, 5]
    w = np.linalg.norm(e, axis=1)
    g = r[None, :, :3]-p[:, None]
    ray = d[:, None]
    det = ray[..., 0]*e[:, 1]-ray[..., 1]*e[:, 0]
    depth = g[..., 0]*e[:, 1]-g[..., 1]*e[:, 0]
    lateral = g[..., 0]*ray[..., 1]-g[..., 1]*ray[..., 0]
    valid = abs(det) >= 1.e-8*w
    den = np.where(valid, det, 1.)
    t, u = depth/den, lateral/den
    v = (t*ray[..., 2]-g[..., 2])/h
    hit = valid & (t > 0.) & (abs(u) <= 1.) & (abs(v) <= 1.)
    area = 4.*w*h
    r2 = w*w+h*h
    front = np.maximum(0., dot(g, n[:, None])+.55*np.sqrt(r2))
    weights = area*abs(depth)*front/(w*(dot(g, g)+.27*r2)**2)
    total = weights.sum(1)
    omega = abs(den)*area/w/np.maximum(t*t, 1.e-30)
    pdf = np.where(hit, weights/omega, 0.).sum(1)
    # A grazing ray can lose precision near the boundary. Bound the
    # determinant residuals at the four edges before comparing float32.
    tol = 16*np.finfo(np.float32).eps
    size = np.linalg.norm(g, axis=-1)
    side = abs(abs(lateral)-abs(det)) < tol*(size+w)
    cap = abs(abs(ray[..., 2]*depth-g[..., 2]*det)-h*abs(det)) < tol*w*(size+h)
    return hit, weights, np.where(total > 1.e-6, pdf/np.maximum(total, 1.e-6), 0.), side | cap


def special():
    # The near and far rectangles subtend exactly the same solid angle.
    # Each projects to the same directional density at its own range.
    r = np.array([(2., 0., 0., 0., 1., 1.), (4., 0., 0., 0., -2., 2.)])
    d = unit(np.array([(1., 0., 0.), (-1., 0., 0.), (0., 0., 1.),
                       (1., .5, .5), (1., .501, 0.), (1., 0., -.501),
                       (0., 1., 0.), (1.e-10, 1., 0.), (1., -.1, .21)]))
    p = np.zeros_like(d)
    n = p+[1., 0., 0.]
    hit, w, pdf = shader(r, p, n, d)
    assert np.array_equal(hit.sum(1), [2, 0, 0, 2, 0, 0, 0, 0, 2])
    assert np.all(w > 0.)
    # For d.x>0 on this projection, dOmega / dArea = d.x**3 / 4.
    mask = hit.any(1)
    np.testing.assert_allclose(pdf[mask], 1./d[mask, 0]**3, rtol=1.e-6)
    assert np.array_equal(hit, reference(r, p, n, d)[0])
    # A density evaluation must include the second, offset projection
    # only inside the overlap. Outside it, retain the first one's mass.
    r[1, 1] = 2.
    hit, w, pdf = shader(r, p, n, d)
    assert hit[-1].tolist() == [True, False] and hit[0].all()
    np.testing.assert_allclose(pdf, reference(r, p, n, d)[2], rtol=1.e-6)
    assert not np.any(shader(r, p, -n, d)[2])
    assert not np.any(shader(r[:1], p+[2., 0., 0.], n, d)[0])


def floor_returns():
    """Check the packed floor target against a known area-to-angle Jacobian."""
    rng = np.random.default_rng(814)
    center = np.array([-62., 121., -5.], 'f')
    # Skewed edges in both orders. Include a ring just outside the target.
    uv = rng.uniform(-.995, .995, (16384, 2))
    uv[::2, 1] = rng.choice((-1.005, 1.005), size=len(uv)//2)
    p = center+rng.uniform((-7., -4., .12), (7., 4., 5.), (len(uv), 3))
    a, b = np.array([[.18, .59], [-1.76, .32]], 'f')
    for u, v in ((a, b), (b, a)):
        q = np.tile(center.astype(float), (len(uv), 1))
        q[:, :2] += uv @ np.array([u, v])
        d = unit(q-p)
        # Reference uses the known sample coordinates, not the packed inverse.
        area = 4.*np.linalg.norm(np.cross(np.r_[u, 0.], np.r_[v, 0.]))
        truth = dot(q-p, q-p)/(-d[:, 2]*area)
        truth[::2] = 0.
        # Float32 plane intersection and inverse as uploaded to the shader.
        ray = d.astype('f')
        origin = p.astype('f')
        det = u[0]*v[1]-u[1]*v[0]
        inverse = np.array([[v[1], -v[0]], [-u[1], u[0]]])/det
        t = (center[2]-origin[:, 2])/ray[:, 2]
        offset = (origin[:, :2]-center[:2])+t[:, None]*ray[:, :2]
        hit = np.all(np.abs(offset @ inverse.T) <= 1., axis=1)
        density = np.where(hit, t*t/(-ray[:, 2]*4.*abs(det)), 0.)
        np.testing.assert_allclose(density, truth, rtol=1.e-5, atol=0.)


def exercise(r, rng, count=32):
    centre = r[:, :3].mean(0)
    draws = tests = successes = changes = 0
    peak = rms = earlier = 0.
    boundary = 0
    for _ in range(count):
        k = 4096
        p = (centre+rng.uniform((-11., -7., -3.), (11., 7., 4.), (k, 3))).astype('f')
        n = unit(rng.normal(size=p.shape)).astype('f')
        chosen = r[rng.integers(0, len(r), k)]
        aim = chosen[:, :3].copy()
        aim[:, :2] += chosen[:, 3:5]*rng.uniform(-.995, .995, (k, 1))
        aim[:, 2] += chosen[:, 5]*rng.uniform(-.995, .995, k)
        d = unit(aim-p).astype('f')
        d[::2] = unit(rng.normal(size=(k//2, 3)))
        old, prior, prev = shader(r, p, n, d, old=True)
        hit, weights, pdf = shader(r, p, n, d)
        truth, target, exact, edge = reference(r, p, n, d)
        changes += np.count_nonzero(hit != old)
        tests += hit.size
        draws += len(p)
        successes += int(hit.sum())
        # Check every classification against the old arithmetic, and
        # account separately for true edge ambiguity in float32.
        assert np.all((hit == truth) | edge)
        boundary += np.count_nonzero(hit != truth)
        stable = (hit == truth).all(1)
        assert np.isfinite(pdf).all()
        assert np.allclose(weights, prior, rtol=.0001, atol=2.e-7)
        assert np.allclose(weights, target, rtol=.0002, atol=2.e-7)
        norm = np.maximum(1., exact[stable])
        delta = abs(pdf[stable]-exact[stable])/norm
        earlier = max(earlier, (abs(pdf-prev)/np.maximum(1., prev)).max())
        peak = max(peak, delta.max())
        rms += float(delta@delta)
    print(f"{len(r)} openings, {tests:,} tests, {successes:,} hits, {changes} changed,"
          f" {boundary} ambiguous edges, peak vs prior {earlier:.3g},"
          f" peak vs f64 {peak:.3g}, RMS {np.sqrt(rms/draws):.3g}")
    assert changes == 0 and earlier < 2.e-5
    assert boundary <= 2 and peak < .003 and np.sqrt(rms/draws) < 1.e-5


if __name__ == "__main__":
    special()
    floor_returns()
    for variant in ("apse", "rebuilt"):
        print(variant)
        exercise(np.asarray(all_apertures(variant), "f"), np.random.default_rng(20260918))
    # Fill the entire renderer allowance with oblique and skewed bearings.
    rng = np.random.default_rng(20260918)
    yaw = rng.uniform(-np.pi, np.pi, 24)
    e = np.stack((np.cos(yaw), np.sin(yaw)), axis=1)*rng.uniform(.10, .79, (24, 1))
    c = rng.uniform((-15., -8., -1.), (12., 8., 4.), (24, 3))+[-47., -224.2, -11.5]
    exercise(np.column_stack((c, e, rng.uniform(.15, 1.66, 24))).astype("f"), rng)
    print("APERTURES PASS")
