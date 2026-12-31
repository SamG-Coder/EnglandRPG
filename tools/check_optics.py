"""Compare one optical control against independently sampled Cycles and theory.

Capture paths are scene-linear PFM. A check never changes an approval status.
Run with Python 3.12 and NumPy. See docs/engineering/optics/README.md.
"""

from argparse import ArgumentParser
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess

import numpy as np

from check_room import ROOT, Y, check, l2, load_pfm, opaque_response
import check_optics_mirror as mirror


FIXTURES = ROOT / "fixtures/optics"
# Horizontal resolution, paths per pixel, percentage positions along the track.
CASES = {
    "glass": (448, 4096, (0, 50, 100)),
    "ggx": (384, 2048, (0, 50, 100)),
    "grazing": (128, 2048, (0, 50, 100)),
    "leaf": (320, 2048, (0,)),
    "sheet": (192, 2048, (0, 100)),
    "slab": (128, 2048, (0, 100)),
    "stack": (128, 2048, (0, 100)),
    "prism": (384, 2048, (0,)),
    "mirror": (384, 2048, (0, 50, 100)),
    "furnace": (128, 4096, (0, 47, 100)),
}


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def lens(scene, phase, width):
    """Pinhole through pixel centres, top row first. No engine projection code."""
    track = scene.get("track", {})

    def lerp(name):
        return (1-phase)*np.array(scene[name]) + phase*np.array(track.get(name+"_end", scene[name]))

    eye = lerp("eye")
    view = unit(lerp("aim") - eye)
    right = unit(np.cross(view, (0., 0., 1.)))
    up = np.cross(right, view)
    y, x = (np.indices((width, width)) + .5)/width
    half = np.tan(np.deg2rad(scene["fov"]*.5))
    directions = unit(view + half*((2*x-1)[..., None]*right + (1-2*y)[..., None]*up))
    return eye, directions


def centre(image, radius=6):
    y, x = np.array(image.shape[:2])//2
    return image[y-radius:y+radius, x-radius:x+radius]


def exact_pair(a, b, relative, label):
    err = np.max(np.abs(a/b - 1.))
    check(err < relative, f"{label} relative error {err:.3%}")
    return float(err)


def fresnel(incidence_sine, n1, n2):
    """Unpolarised intensity at a lossless boundary, including TIR."""
    ci = np.sqrt(np.maximum(0., 1.-incidence_sine**2))
    ct = np.sqrt(np.maximum(0., 1.-(n1*incidence_sine/n2)**2))
    s = (n1*ci - n2*ct)/(n1*ci + n2*ct)
    p = (n2*ci - n1*ct)/(n2*ci + n1*ct)
    return (s*s + p*p)*.5


def prism(native):
    """Finite pixel average of entry, reflection at the hypotenuse and exit."""
    width = len(native)
    tangent = math.tan(math.radians(16.5))
    x = np.arange(width)
    span = (2*(x+.5)/width-1)*tangent
    mask = (span > -.173) & (span < .15)
    q = (np.arange(12)+.5)/12
    sx = (2*(x[mask, None] + q)/width-1)*tangent
    sy = 2*(np.arange(-4, 4)[:, None] + q)/width*tangent
    sx, sy = sx[:, :, None], sy.ravel()
    denom = np.sqrt(1 + sx*sx + sy*sy)
    dx, dz = sx/denom, sy/denom
    entry = fresnel(np.hypot(dx, dz), 1., 1.5)
    gx, gz = dx/1.5, dz/1.5
    gy = np.sqrt(1. - gx*gx - gz*gz)
    # Outward normal (-1, 1, 0)/sqrt(2). A reflected direction swaps X and Y.
    cos_slope = (gy-gx)/math.sqrt(2.)
    turn = fresnel(np.sqrt(1.-cos_slope*cos_slope), 1.5, 1.)
    expected = ((1.-entry)**2 * turn).mean((1, 2))
    profile = (native[width//2-4:width//2+4] @ Y).mean(0)[mask]
    # Longer internal paths can escape into the source. This model predicts
    # only the first return. Test the rise location and its absolute error.
    edge = lambda p: int(x[mask][np.flatnonzero(p >= .85)[0]])
    delta = np.abs(profile-expected)
    check(delta.mean() < .005 and delta.max() < .035, "right-prism profile")
    check(abs(edge(profile)-edge(expected)) <= 1, "shifted TIR threshold")
    critical = math.asin(1/1.5)
    external = math.asin(1.5*math.sin(critical-math.pi/4))
    return dict(critical_degrees=math.degrees(critical), air_degrees=math.degrees(external),
                critical_column=width*.5*(1.+math.tan(external)/tangent)-.5,
                predicted_first_above_085=edge(expected), observed_first_above_085=edge(profile),
                mean_absolute_error=float(delta.mean()), max_absolute_error=float(delta.max()))


def layers(name, rays, native):
    """Central pencil of rays through parallel boundaries.

    For a lossless stack sum incoherent internal returns by adding R/T
    for each interface. For tinted glass include attenuation on every pass.
    """
    sine = np.sqrt(1.-centre(rays)[:, :, 1]**2)
    r = fresnel(sine, 1., 1.5)[..., None]
    if name == "stack":
        w = fresnel(sine/1.5, 1.5, 4/3)[..., None]
        expected = np.broadcast_to(1./(1. + 2*r/(1.-r) + 2*w/(1.-w)), (*sine.shape, 3))
    else:
        distance = .4/np.sqrt(1.-(sine/1.5)**2)
        beer = np.exp(-distance[..., None] * (.20, .72, .98))
        expected = (1.-r)**2 * beer / (1. - (r*beer)**2)
    a, b = centre(native).mean((0, 1)), expected.mean((0, 1))
    return dict(expected=b.tolist(), native=a.tolist(),
                max_relative=exact_pair(a, b, .005, name))


@lru_cache(maxsize=None)
def quadrature(order):
    return np.polynomial.legendre.leggauss(order)


def smith(cosine, alpha):
    return 2*cosine/(cosine+np.sqrt(alpha*alpha+(1.-alpha*alpha)*cosine*cosine))


def panel(scene, eye, rays, native, case):
    """Integrate the single unoccluded rectangular source by area quadrature."""
    rays = centre(rays)
    origins = (eye-rays*(eye[2]/rays[..., 2:3])).reshape(-1, 3)
    wo = -rays.reshape(-1, 3)
    centre_light, u, v, emission = np.array(scene["light"])
    g, weights = quadrature(24)
    normal = np.cross(u, v)
    area = np.linalg.norm(normal)
    w = np.outer(weights, weights).ravel()*area
    sample_points = (centre_light + g[:, None, None]*u + g[None, :, None]*v).reshape(-1, 3)
    vectors = sample_points[None, :, :] - origins[:, None, :]
    wi = unit(vectors)
    solid = w*np.maximum(0., -(wi @ (normal/area)))/(vectors*vectors).sum(-1)
    ci = wi[..., 2]
    result = {}
    if case == "sheet":
        factor = .66 if eye[2] > 0 else .34
        expected = ((ci*solid).sum(1).mean()/math.pi)*emission*factor*(.28, .64, .11)
    else:
        alpha = .8**2
        co = wo[:, 2, None]
        nh = unit(wi + wo[:, None, :])[..., 2]
        d = (alpha**2/math.pi) / (1. + (alpha**2 - 1.)*nh**2)**2
        go, gi = smith(co, alpha), smith(ci, alpha)
        integrand = solid*d*go*gi/(4*co)
        separate = integrand.sum(1).mean()*emission
        expected = (integrand/(go+gi-go*gi)).sum(1).mean()*emission
        result.update(view_degrees=float(np.degrees(np.arccos(co.mean()))),
                      separable_G1_product=separate.tolist())
    observed = centre(native).mean((0, 1))
    result.update(expected=expected.tolist(), native=observed.tolist(),
                  max_relative=exact_pair(observed, expected, .01, case))
    return result


def hemispherical(roughness, co, order):
    """Unit hemisphere. Integrate using the CDF of D(h) cos(theta_h)."""
    x, w = quadrature(order)
    u = (x[:, None]+1)*.5
    azimuth = np.cos((np.arange(order*2)+.5)*math.pi/order)
    a = roughness**2
    r = a*np.sqrt(u/(1.-u))
    hz = 1./np.hypot(1., r)
    hdot = (co + math.sqrt(1.-co*co)*r*azimuth)*hz
    ci = np.maximum(0., 2.*hdot*hz-co)
    gi, go = smith(ci, a), smith(co, a)
    value = gi*go/(gi+go-gi*go)*hdot/(co*hz)
    return float(w @ value.mean(axis=1)*.5)


ROUGHNESS = [.18, .34, .54, .78, 1.]


def furnace(order):
    return np.array([[hemispherical(r, math.cos(math.radians(deg)), order)
                      for deg in [0., 45., 75., 82.]] for r in ROUGHNESS])


def strips(eye, rays, native, cycles):
    """Finite source and finite pixel footprint versus an ideal hemisphere."""
    x = eye[0]-rays[:, :, 0]*(eye[2]/rays[:, :, 2])
    y = np.indices(x.shape)[0]
    bounds = [-.036, -.022, -.011, 0., .011, .022, .036]
    rows = []
    for r, lo, hi in zip([None, *ROUGHNESS], bounds, bounds[1:]):
        interior = (y >= 60) & (y < 68) & (x > lo+.0015) & (x < hi-.0015)
        co = -rays[:, :, 2][interior].mean()
        expected = 1. if r is None else hemispherical(r, co, 256)
        a, b = [float((image[interior] @ Y).mean()) for image in (native, cycles)]
        check(min(a, b) > 0 and max(a, b) < 1.01, "excess reflected energy")
        check(max(abs(a-expected), abs(b-expected), abs(a-b)) < .006, "panel energy drift")
        rows.append(dict(roughness=r, pixels=int(interior.sum()),
                         view_degrees=math.degrees(math.acos(co)), native=a, cycles=b,
                         hemisphere_at_mean_cosine=expected))
    return dict(strips=rows)


def ball_checks(name, origin, rays, native, reference):
    def mask(center, radius):
        delta = np.asarray(center) - origin
        return rays @ delta > np.sqrt(delta @ delta - radius**2)

    a, b = native @ Y, reference @ Y
    if name == "glass":
        sil = mask((0., 0., .345), .345)
        y, x = (np.indices(a.shape)+.5)/len(a)
        floor = (~sil) & (x > .55) & (x < .97) & (y > .675) & (y < .92)

        def spot(lum):
            weights = np.maximum(lum[floor]-.22, 0.)
            return np.average(len(a)*np.stack([x[floor], y[floor]]), weights=weights, axis=1)

        distance = np.linalg.norm(spot(a)-spot(b))
        check(distance < 1.5, "displaced caustic")
        inside = l2(native, reference, sil)
        check(inside < .06, "sphere region drift")
        return dict(sphere_l2=inside, caustic_x_y=spot(a).tolist(),
                    cycles_x_y=spot(b).tolist(), offset_px=float(distance),
                    floor_mean_relative=exact_pair(a[floor].mean(), b[floor].mean(), .02, name))

    def ladder(lum):
        levels = []
        for i in range(4):
            center = (-.287 if i % 2 == 0 else .287,
                      -.265 if i < 2 else .265, .225 if i < 2 else .660)
            pixels = lum[mask(center, .223)]
            middle, top = np.quantile(pixels, [.5, .997])
            levels.append((top, np.mean(pixels > middle + .25*(top-middle)),
                           np.mean(pixels > middle + .5*(top-middle))))
        levels = np.asarray(levels)
        check((np.diff(levels[:, 0]) < 0.).all(), "GGX peak inversion")
        check((np.diff(levels[:, 1]) > 0.).all(), "GGX shoulder inversion")
        return levels

    test, truth = ladder(a), ladder(b)
    return dict(peak_quarter_half=test.tolist(), cycles=truth.tolist(),
                max_relative=exact_pair(test, truth, .06, name))


def overlap(native, reference):
    # Fixed interior windows in the 320-square view, avoiding mixed edge pixels.
    regions = {"source": (10, 30, 90, 120), "near": (66, 100, 165, 197),
               "far": (208, 236, 145, 177), "two": (147, 171, 71, 107)}
    results = {}
    for name, (x0, x1, y0, y1) in regions.items():
        a, b = [q[y0:y1, x0:x1].mean((0, 1)) for q in (native, reference)]
        results[name] = dict(native=a.tolist(), cycles=b.tolist(),
                             max_relative=exact_pair(a, b, .025, name))
    check(results["two"]["native"][1] < min(results[k]["native"][1] for k in ("near", "far")),
          "missing second layer")
    mask = (reference @ Y) < .13
    err = l2(native, reference, mask)
    check(err < .05, "leaf-only region drift")
    results["leaf_only_l2"] = err
    return results


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def prepare(args, temp, samples, phases, seed=37):
    name = args.case
    width = CASES[name][0]
    fixture = FIXTURES / (name+".json")
    scene = json.loads(fixture.read_text(encoding="utf8"))
    if args.blender:
        subprocess.run([args.blender, ROOT / "tools/blender/optics.py", name, "--out", temp,
                        "--samples", str(samples), "--seed", str(seed), "--size", str(width), "--phases",
                        *[str(p/100) for p in phases]], check=True)
    if (temp / (name + ".json")).exists():
        check(json.loads((temp / (name+".json")).read_text(encoding="utf8")) == scene, "scene definition changed")
        check(digest(temp / (name+".bin")) == digest(fixture.with_suffix(".bin")),
              "native geometry differs from reference export")
    return scene


def capture(args, prefix, p, samples, depth=16, seed=1):
    width = CASES[args.case][0]
    fixture = FIXTURES / (args.case+".json")
    if args.exe:
        subprocess.run([args.exe.resolve(), fixture, "--phase", str(p/100), "--validate",
                        "--width", str(width), "--samples", str(samples), "--batch", "4",
                        "--seed", str(seed), "--depth", str(depth), "--output", prefix],
                       check=True, stdout=subprocess.PIPE)
    raw = load_pfm(prefix.with_suffix(".pfm"))
    profile = json.loads(prefix.with_suffix(".json").read_text(encoding="utf8"))
    check(profile["validation"] and profile["seed"] == seed and profile["samples"] == samples
          and profile["max_vertices"] == depth and not profile["preview_filter"]
          and profile["width"] == profile["height"] == width and profile["power"] == 1
          and all(np.isclose(profile["motion"][k], p/100) for k in ("camera", "light", "rigid"))
          and raw.shape == (width, width, 3), "unexpected capture settings")
    return raw, profile


def repeat_glass(args, temp, scene, sources):
    # Keep samples and seed fixed for the native depth test. Also check
    # a new pair with more samples and a different seed for each estimator.
    repeat = temp / "repeat"
    repeat.mkdir(exist_ok=True)
    prepare(args, repeat, 8192, (50,), 89)
    original, ref = [load_pfm(temp / f"glass-{k}050.pfm") for k in ("n", "p")]
    # The native sequence adds the seed to each path index. Separate the
    # two ranges by more than the longer sample count.
    seed = 90017
    alternate, a = capture(args, repeat/"glass-n050-same", 50, 4096, 16, seed)
    deep, b = capture(args, repeat/"glass-n050-deep", 50, 4096, 24, seed)
    new, c = capture(args, repeat/"glass-n050", 50, 8192, 24, seed)
    sources.extend((a, b, c))
    new_ref = load_pfm(repeat/"glass-p050.pfm")
    eye, rays = lens(scene, .5, len(new))
    check(l2(deep, alternate) < .003, "native depth sensitivity")
    check(l2(new, new_ref) < .04, "repeat render drift")
    return dict(seed_native=seed, seed_cycles=89, samples=8192, native_depth=24,
                native_seed_change_l2=l2(alternate, original), native_depth_change_l2=l2(deep, alternate),
                native_samples_change_l2=l2(new, deep), cycles_seed_and_samples_l2=l2(new_ref, ref),
                frame_l2=l2(new, new_ref), cycles_sha256=digest(repeat/"glass-p050.pfm"),
                **ball_checks("glass", eye, rays, new, new_ref))


def run(args):
    name, temp = args.case, args.out.resolve()
    check(not temp.is_relative_to(FIXTURES.resolve()), "use a separate capture directory")
    temp.mkdir(parents=True, exist_ok=True)
    width, samples, phases = CASES[name]
    fixture = FIXTURES / (name+".json")
    scene = prepare(args, temp, samples, phases)

    sources = []
    report = dict(case=name, resolution=width, samples=samples, seed_native=1,
                  seed_cycles=37, payload=digest(fixture.with_suffix(".bin")), views={})
    for p in phases:
        tag = f"{name}-n{p:03d}"
        prefix = temp / tag
        raw, profile = capture(args, prefix, p, samples)
        sources.append(profile)
        reference_file = temp / f"{name}-p{p:03d}.pfm"
        ref = load_pfm(reference_file)
        eye, rays = lens(scene, p/100, width)
        check(np.allclose(profile["eye"], eye) and np.isclose(profile["fov"], scene["fov"])
              and ref.shape == raw.shape, "unexpected camera or resolution")
        error = l2(raw, ref)
        check(error < .05, f"{tag} full-frame L2 {error:.2%}")
        result = dict(frame_l2=error, cycles_sha256=digest(reference_file),
                      mean_bias=(raw-ref).mean((0, 1)).tolist())
        if name == "prism":
            detail = prism(raw)
        elif name in {"slab", "stack"}:
            detail = layers(name, rays, raw)
        elif name in {"sheet", "grazing"}:
            detail = panel(scene, eye, rays, raw, name)
        elif name in {"glass", "ggx"}:
            detail = ball_checks(name, eye, rays, raw, ref)
        elif name == "mirror":
            report["horizontal_gap_metres"] = mirror.geometry()
            detail = mirror.frozen(raw, ref, p)
        elif name == "furnace":
            detail = strips(eye, rays, raw, ref)
        else:
            detail = overlap(raw, ref)
        report["device"] = profile["device"]
        report["driver_raw"] = profile["driver_raw"]
        report["views"][p] = {**result, **detail}
        print(f"{name} phase {p/100:.2f}, frame relative L2 {error:.4%}")
    if args.repeat:
        report["repeat"] = repeat_glass(args, temp, scene, sources)
    if name == "sheet":
        ratio = np.array(report["views"][100]["native"])/report["views"][0]["native"]
        exact_pair(ratio, .34/.66, .005, "back/front ratio")
        report["transmitted_over_reflected"] = ratio.tolist()
        edge, profile = capture(args, temp/"sheet-edge", 50, 64)
        sources.append(profile)
        check(edge.max() == 0., "edge-on tissue covers nonzero projected area")
        report["edge_on_native_peak"] = float(edge.max())
    if name == "furnace":
        a, b = furnace(128), furnace(256)
        check(np.max(np.abs(a-b)) < .001, "furnace quadrature has not converged")
        check(b.min() > 0 and b.max() < 1.01, "hemispherical energy bound")
        report["analytic_white_furnace"] = b.tolist()
        report["quadrature_change"] = float(np.max(np.abs(a-b)))
    response = opaque_response(*sources)
    if response is not None:
        report["opaque_response"] = response
    (temp / (name + "-check.json")).write_text(
        json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--out", type=Path, default=ROOT / "out/optics")
    parser.add_argument("--blender", type=Path, help="recompute the Cycles reference")
    parser.add_argument("--exe", type=Path, help="recompute the native image")
    parser.add_argument("--repeat", action="store_true", help="include glass noise and depth tests")
    options = parser.parse_args()
    if options.repeat and options.case != "glass":
        parser.error("--repeat is specific to glass")
    run(options)
