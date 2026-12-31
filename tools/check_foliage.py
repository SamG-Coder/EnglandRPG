"""Compare one moving V01 crown against matched instantaneous reference films.

The full film lies within the existing light rectangle. Report radiance in
units of the current panel luminance. This approximates open area here but is
not an exact coverage AOV. See check_foliage_rays.py for direct geometry tests.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np

from check_motion import Film, LEAF_NORMALS, Y, leaf_profile, matched, require

TREE = Path("fixtures/elder/V01.treegen")
SETTINGS = ("--validate", "--width", "192", "--height", "108",
            "--depth", "12", "--exposure", "-3.25")


def route():
    # Sidestep across the crown, turn, return and then hold.
    path = []
    for i in range(120):
        t = min(i, 108) / 108.
        s = .5 - .5*np.cos(2*np.pi*t)
        offset = .53*(2*s-1)
        tilt = .12*(2*s-1)
        light = .21+.08*np.sin(2*np.pi*t)
        path.append(dict(time=dict(wind=t*3.6, light=light), eye=[3.2+offset, 2.96-offset, 1.60],
                         aim=[.14+tilt, -.14-tilt, 4.20+.16*s], fov=18.5))
    return path


def capture(exe, out, label, references, leaf_normals=None):
    out.mkdir(exist_ok=True, parents=True)
    path = out/"walk.json"
    if path.exists():
        require(json.loads(path.read_text(encoding="utf8")) == route(), "route changed")
    else:
        path.write_text(json.dumps(route(), indent=2)+"\n", encoding="utf8")
    command = [exe.resolve(), TREE, *SETTINGS, "--route", path]
    if leaf_normals:
        command.extend(["--leaf-normals", leaf_normals])
    command.append("--sequence")
    if references:
        for name, seed in (("ref37", 37001), ("ref79", 79001)):
            subprocess.run([*command, out/name, "--record", "reference", "--samples", "256",
                            "--batch", "8", "--seed", str(seed)], check=True)
    subprocess.run([*command, out/label, "--record", "analysis", "--temporal"], check=True)


def extent(frame):
    # All four rays must be on the emitting side and hit the rectangle.
    # Its planar projection is convex, so this checks the entire footprint.
    eye, f, right, up = np.array(frame["axes"])[:, :3]
    center, u, v = np.array(frame["light"])[:3, :3]
    normal = np.cross(u, v)
    rays = np.array([f+x*right+y*up for x in (-1, 1) for y in (-1, 1)])
    require((eye-center)@normal > 0 and (rays@normal < 0).all(), "back-facing lamp")
    hit = (eye-center) + ((center-eye)@normal/(rays@normal))[:, None]*rays
    return float(abs(np.linalg.lstsq(np.stack([u, v]).T, hit.T, rcond=None)[0]).max())


def neighbours(tag):
    return np.lib.stride_tricks.sliding_window_view(
        np.pad(tag, ((0, 0), (1, 1), (1, 1)), mode="edge"), (3, 3), axis=(1, 2))


def count(mask):
    return int(np.count_nonzero(mask))


def mean(a):
    require(a.size > 0, "empty mask")
    return float(np.mean(a, dtype=np.float64))


def missed(mask, missing, detail):
    result = {"pixels": count(mask), "absent": count(mask & missing)}
    for name, condition in detail.items():
        result[name] = count(mask & missing & condition)
    return result


def sensitivity(test, a, b):
    # Require independent reference runs to agree on the threshold. Keep
    # weaker contrast visible even if every 30% feature was retained.
    output = []
    for level in (.05, .10, .15, .20, .25, .30, .40, .50):
        dark = np.maximum(a, b) < 1.-level
        bright = np.minimum(a, b) > level
        output.append(dict(level=level, dark_support=count(dark), light_support=count(bright),
                           dark_lost=count(dark & (test > .995)),
                           light_lost=count(bright & (test < .01))))
    return output


def metrics(test, truth, dark, bright, blank, leaf, lamp, isolated):
    diff = test-truth
    partial = (truth > .10) & (truth < .90)
    # Pixelwise first differences of the residual remove real movement.
    # The hold starts at pose 108, including the first frame at rest.
    change = np.diff(diff, axis=0)
    edge = partial[1:] | partial[:-1]
    stats = {}
    for phase, s in (("out", slice(0, 54)), ("return", slice(54, 108)),
                     ("hold", slice(108, 119))):
        p = change[s][edge[s]]
        stats[phase] = dict(pairs=p.size, mae=mean(abs(p)), over_quarter=count(abs(p)>.25))
    step = truth[:108]-truth[1:109]
    transition = abs(step) > .50
    # Fit a fraction of old light to large steps only. Broadening either
    # side of an edge can also affect this proxy. Keep direct loss counts.
    lag = mean((step*diff[1:109])[transition])/mean((step*step)[transition])
    return dict(
        panel_mae=mean(abs(diff)), panel_bias=mean(diff), partial_mae=mean(abs(diff[partial])),
        partial_pixels=count(partial), over_quarter=count(abs(diff)>.25),
        lag_fraction=lag, transition_pixels=count(transition), flicker=stats,
        lost_dark=missed(dark, test>.995, {"all_lamp": blank, "leaf_near": leaf}),
        lost_light=missed(bright, test<.01, {"no_lamp": ~lamp, "leaf_near": leaf}),
        dark_pin=missed(isolated[0], test>.995, {}),
        light_pin=missed(isolated[1], test<.01, {}))


def read(film, refs):
    expected = route()
    require(len(film.frames) == len(expected) and film.report['parts'] ==
            ['bark', 'leaf', 'Sweep', 'Emitter'] and film.report['display'] in (0, 2),
            "expected reconstructed or spatial V01 walk")
    spans = [(film.report['seed'], len(expected))]
    for ref in refs:
        matched(film, ref)
        spans.append((ref.report['seed'], ref.report['samples']))
    spans.sort()
    require(all(a+n <= b for (a, n), (b, _) in zip(spans, spans[1:])), "shared random paths")
    require(all(f.report["validation"] for f in (film, *refs)), "validation required")
    require(refs[0].report["samples"] == refs[1].report["samples"], "unequal reference spp")
    shape = (len(expected), film.h, film.w)
    raw, preview, left, right, square = np.empty((5, *shape), np.float32)
    tag = np.empty(shape, np.uint8)
    digest = sha256()
    for i, (f, want) in enumerate(zip(film.frames, expected)):
        step = f['step']
        require(all(np.allclose(step[k], want[k]) for k in ('eye', 'aim', 'fov'))
                and all(np.allclose(step['time'][k], v) for k, v in want['time'].items())
                and not step["cut"], f"unexpected walk at {i}")
        power = np.array(f["light"][3][:3]) @ Y
        buf = film.load(i)
        tag[i] = buf[2, ..., 2].view('<u4') & 65535
        raw[i] = (buf[0, ..., :3]@Y)/power
        preview[i] = (buf[1, ..., :3]@Y)/power
        square[i] = 0
        for img, ref in zip((left, right), refs):
            a = ref.load(i)[0]
            digest.update(a)
            img[i] = (a[..., :3]@Y)/power
            square[i] += .5*a[..., 3]/(power*power)
    require(np.isin(tag, [1, 2, 4]).all(), "unexpected visible backdrop")
    margin = 1 - max(map(extent, film.frames))
    require(margin > .01, "walk crosses light edge")
    return raw, preview, left, right, square, tag, margin, digest.hexdigest()


def same_input(film, control):
    matched(film, control)
    require(film.report["seed"] == control.report["seed"], "ablation seed differs")
    for i in range(len(film.frames)):
        a, b = film.load(i), control.load(i)
        require(np.array_equal(a[0], b[0]) and np.array_equal(a[2:].view('u4'), b[2:].view('u4')),
                f"ablation inputs differ at {i}")


def measure(folder, label, control=None, leaf_normals=None):
    film = Film(folder/label, "Analysis")
    profile = leaf_profile(film.report, leaf_normals)
    if control:
        same_input(film, Film(folder/control, "Analysis"))
    refs = [Film(folder/k, "Reference") for k in ("ref37", "ref79")]
    raw, preview, a, b, square, tag, margin, digest = read(film, refs)
    truth = (a+b)*.5
    dark = np.maximum(a, b) < .70
    bright = np.minimum(a, b) > .30
    # Tiny local extrema surrounded by the opposite value on all four sides.
    # Exclude the film perimeter. Pin masks use only the two references.
    pair = np.stack([truth[:, :-2, 1:-1], truth[:, 2:, 1:-1],
                     truth[:, 1:-1, :-2], truth[:, 1:-1, 2:]])
    pad = ((0, 0), (1, 1), (1, 1))
    pin = (dark & np.pad(pair.min(axis=0) > .85, pad),
           bright & np.pad(pair.max(axis=0) < .15, pad))
    n = neighbours(tag)
    lamp = (n == 4).any((3, 4))
    blank = (n == 4).all((3, 4))
    leaf = (n == 2).any((3, 4))
    masks = truth, dark, bright, blank, leaf, lamp, pin
    meta = {k: film.report[k] for k in ('width', 'height', 'seed', 'depth', 'coverage', 'display',
                                       'device', 'driver_raw', 'power', 'exposure')}
    meta.update(profile)
    rays = sum(frame["rays"][3] for frame in film.frames)
    meta.update(frame_count=len(film.frames), panel_margin=margin, matched_control=control,
                ref_seed_spp=[[f.report['seed'], f.report['samples']] for f in refs],
                coverage_rays_per_pixel=rays/truth.size,
                reference_sha256=digest, half_difference_mae=mean(abs(a-b)*.5),
                moment_gap=mean(abs(truth-square)), moment_peak=float(abs(truth-square).max()),
                leaf_primary=count(tag == 2), bark_primary=count(tag == 1),
                panel_primary=count(tag == 4), sensitivity=sensitivity(preview, a, b),
                raw=metrics(raw, *masks),
                reconstructed=metrics(preview, *masks))
    return meta


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('label', help="analysis directory under --out")
    p.add_argument('--out', type=Path, default=Path("out/foliage"))
    p.add_argument('--exe', type=Path, help="record a new analysis sequence")
    p.add_argument('--leaf-normals', choices=LEAF_NORMALS, help="record or require a leaf profile")
    p.add_argument('--references', action='store_true', help="record both references first")
    p.add_argument('--strict', action='store_true', help="fail on a lost silhouette or light gap")
    p.add_argument('--control', help="require matching raw paths and guides in another analysis")
    args = p.parse_args()
    if args.references and not args.exe:
        p.error("--references needs --exe")
    if args.exe:
        capture(args.exe, args.out, args.label, args.references, args.leaf_normals)
    result = measure(args.out, args.label, args.control, args.leaf_normals)
    (args.out/args.label/"silhouette.json").write_text(
        json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
    print(json.dumps(result["reconstructed"], indent=2))
    print("contrast, missing dark, missing bright",
          [(s["level"], s["dark_lost"], s["light_lost"]) for s in result["sensitivity"]])
    if args.strict:
        for k in ("lost_dark", "lost_light"):
            require(result["reconstructed"][k]["absent"] == 0, f"silhouette loss in {k}")
