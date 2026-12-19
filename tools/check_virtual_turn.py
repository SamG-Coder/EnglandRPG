"""Camera-only yaw, tilt, reversal and cuts against the static optical rigs."""

import argparse
import json
from pathlib import Path

import numpy as np

from check_motion import neighborhood
from check_optics import fresnel
from check_room import ROOT, Y, check, l2
from check_virtual import (BRIGHT, CUT, Film, describe, dot, lens, mirror_geometry,
                           parts, project, rays, reflected, runs, unit, verify, write_table)


# Chosen after inspecting the first camera-only prism sweep. The first six
# lie near two successive faces. The last two straddle a projected edge.
PROBES = {17: (94, 39), 60: (93, 127), 65: (127, 117), 69: (86, 127), 92: (147, 42),
          111: (85, 37), 5: (130, 127), 45: (138, 127)}


def walk(name):
    frames = [0, 7, 31, 55, 67, 87, 95, 96, 103, 111, 112, 127]
    if name == "mirror":
        # Off-centre eye and aim, including pitch changes across the reflected waist.
        keys = [
            [0., 0., -.234, .21, .21, -.116, -.116, -.116, -.116, .112, -.141, -.141],
            [0., 0., .070, -.123, -.123, .112, .112, .112, .112, -.04, -.05, -.05],
            [0., 0., -.175, .12, -.155, -.19, -.19, .19, .19, -.11, .07, .07],
            [0., 0., .094, -.086, .141, -.07, -.07, .084, .084, .11, -.09, -.09],
        ]
    else:
        # Keep the first-return prism rays within its four finite faces.
        keys = [
            [0., 0., .17, -.055, -.055, .134, .134, .134, .134, -.04, .12, .12],
            [0.]*12,
            [0., 0., -.132, .015, -.108, -.129, -.129, .015, .015, -.125, -.02, -.02],
            [0.]*12,
        ]
    steps = []
    for i in range(128):
        x, z, tx, tz = [float(np.interp(i, frames, k)) for k in keys]
        steps.append(dict(eye=[x, -2., z], aim=[tx, 0., tz],
                          time=dict(camera=0., light=0., rigid=.5 if name == "mirror" else 0., wind=0.),
                          cut=i == CUT))
    return steps


def profile_edge(profile, threshold):
    # Report every threshold loss. Never score a missing feature as zero error.
    candidates = np.flatnonzero((profile[:-1] < threshold) & (profile[1:] >= threshold))
    if len(candidates) != 1:
        return None
    i = candidates[0]
    return float(i+(threshold-profile[i])/(profile[i+1]-profile[i]))


def prism(axes, scene, size):
    """Numerically integrate the central eight scanlines with 8² subpixel taps."""
    mid = size//2
    # The horizontal angle of a ray at mid-height identifies the pencil.
    center = np.arange(size)+.5
    central = axes[1]+axes[2]*(2.*center[:, None]/size-1)
    angle = np.degrees(np.arctan2(central[:, 0], central[:, 1]))
    cols = np.where((angle > -9.4) & (angle < 5.))[0]
    check(len(cols) > size*.30, "critical region left the film")
    sub = (np.arange(8)+.5)/8
    u = 2.*(cols[:, None, None]+sub[None, :, None])/size-1
    v = 2.*(np.arange(-4, 4)[:, None]+sub).reshape(1, 1, -1)/size
    air = unit(axes[1]+axes[2]*u[..., None]-axes[3]*v[..., None])
    dx, dy, dz = np.moveaxis(air, -1, 0)
    entry = axes[0]-axes[0, 1]*air/dy[..., None]
    gx, gz = dx/1.5, dz/1.5
    gy = np.sqrt(1.-gx**2-gz**2)
    enter_cos = np.sqrt(dx**2+dz**2)
    turn_cos = (gy-gx)/np.sqrt(2.)
    entry_f = fresnel(enter_cos, 1., 1.5)
    slope_f = fresnel(np.sqrt(1.-turn_cos**2), 1.5, 1.)
    first = ((1.-entry_f)**2*slope_f).mean(axis=(1, 2))
    # Verify the finite entry, hypotenuse, exit and one-sided source.
    glass = np.stack((gx, gy, gz), axis=-1)
    rear = entry+glass*((.5+entry[..., 0])/(gy-gx))[..., None]
    side = rear+glass[..., [1, 0, 2]]*((.5-rear[..., 0])/gy)[..., None]
    light, right, up, _ = np.asarray(scene['light'])
    panel = side+air[..., [1, 0, 2]]*((light[0]-.5)/dy)[..., None]-light
    check(abs(entry[..., 0]).max() < .5 and abs(rear[..., 0]).max() < .5
          and side[..., 1].min() > 0. and side[..., 1].max() < 1.
          and max(abs(p[..., 2]).max() for p in (entry, rear, side)) < .355
          and abs(dot(panel, right)).max() < right@right and abs(dot(panel, up)).max() < up@up,
          "profile is clipped by the prism or panel")
    return np.s_[mid-4:mid+4, cols], first


def sample(image, uv):
    xy = uv-.5
    x, y = np.moveaxis(xy.astype(int), -1, 0)
    check(x.min() >= 0 and y.min() >= 0 and x.max() < image.shape[1]-1
          and y.max() < image.shape[0]-1, "waist crop outside film")
    a, b = np.moveaxis(xy-np.floor(xy), -1, 0)
    return ((1-b)*((1-a)*image[y, x]+a*image[y, x+1]) +
            b*((1-a)*image[y+1, x]+a*image[y+1, x+1]))


def probe(i, seed, axes, raw, image, ref):
    """Reconstruct the original offset ray path through the actual prism planes."""
    def radical(base):
        n, f, value = ((i+seed) & 65535)+1, 1., 0.
        while n:
            f /= base
            value += f*(n % base)
            n //= base
        return value

    x, y = PROBES[i]

    def launch(u, v):
        a, b = np.array([x+u, y+v])*2./len(image)-1.
        r = unit(axes[1]+axes[2]*a-axes[3]*b)
        inside = np.array([r[0]/1.5, np.sqrt(1.-(r[0]**2+r[2]**2)/1.5**2), r[2]/1.5])
        entry = axes[0]-axes[0, 1]*r/r[1]
        return entry, inside, entry[0]+inside[0]/inside[1]

    _, _, center = launch(.5, .5)
    pos, ray, projected = launch(radical(2), radical(3))
    eps = .000025
    pos[1] += eps
    normals = np.array([[1., 0., 0.], [0., -1., 0.], [-2**-.5, 2**-.5, 0.],
                        [0., 0., 1.], [0., 0., -1.]])
    bounds = np.array([.5, 0., 2**-1.5, .355, .355])
    length = np.inf
    for _ in range(8):
        cos = normals @ ray
        t = np.where(cos > 0., (bounds-normals @ pos)/np.maximum(cos, 1.e-12), np.inf)
        k = t.argmin()
        length = min(length, t[k])
        if k == 0 and cos[k] > np.sqrt(1.-1./1.5**2):
            break
        pos = pos+ray*t[k]-eps*normals[k]
        ray = reflected(ray, normals[k])
    return dict(frame=i, x=x, y=y, original_minimum_um=float(length*1.e6),
                x_at_back_center=float(center), x_at_back_jitter=float(projected),
                raw=float(raw[y, x]), image=float(image[y, x]), reference=float(ref[y, x]))


def endcap(axes, image, ref):
    """The first return switches to an additional mandatory TIR beyond this line."""
    x, y, z = np.moveaxis(rays(axes, len(image)), -1, 0)
    # A ray reflected by the hypotenuse would reach the side after travelling
    # 1/gy along both interior segments together. The finite end cap can
    # intervene, reversing its Z direction and leaving X and Y unchanged.
    exit_z = 2*z/y+z/np.sqrt(1.5**2-x*x-z*z)
    boundary = abs(exit_z)-.355
    band = (x/y > -.054) & (x/y < .09) & (abs(boundary) < .020)
    delta = image-ref
    return dict(cap_mae=float(abs(delta)[band].mean()),
                cap_inside=float(delta[band & (boundary < 0.)].mean()),
                cap_outside=float(delta[band & (boundary >= 0.)].mean()),
                cap_peak=float(image[band].max()))


def contour_errors(row, label, mask, error):
    """Measure absolute error per observation in units of the white prism panel."""
    if not mask.any():
        return
    values = error[mask]
    y, x = np.unravel_index(np.where(mask, abs(error), -1.).argmax(), error.shape)
    row[label+"_n"] = len(values)
    row[label+"_mae"] = float(abs(values).mean())
    row[label+"_bias"] = float(values.mean())
    row[label+"_over_tenth"] = int((abs(values) > .10).sum())
    row[label+"_peak"] = float(abs(error[y, x]))
    row[label+"_x"], row[label+"_y"] = int(x), int(y)


def prism_contour(row, frame, flags, error, previous):
    """Score both sides. A jittered primary can miss a partly visible prism."""
    glass = (flags & 0x10000) != 0
    check(np.array_equal(glass, (flags & 65535) == 1), "unexpected prism tag")
    # Use four immediate neighbours. Exclude film borders with missing neighbours.
    edge = ~neighborhood(glass)
    edge[[0, -1], :] = False
    edge[:, [0, -1]] = False
    contour_errors(row, "glass_edge", edge & glass, error)
    contour_errors(row, "outside_edge", edge & ~glass, error)
    if previous is not None and not frame["step"]["cut"]:
        prior, old_glass, old_edge, old_error = previous
        if (frame["axes"] == prior["axes"] and frame["light"] == prior["light"]
                and frame["step"]["time"] == prior["step"]["time"]):
            # Either observation can expose the contour. Keep changes of
            # primary class, which a same-material history test would drop.
            held = edge | old_edge
            contour_errors(row, "held_edge", held, error-old_error)
            contour_errors(row, "held_switch", held & (glass != old_glass), error-old_error)
    return frame, glass, edge, error


def contour_summary(rows, label):
    """Weight by observations so a small frame has no extra influence."""
    rows = [r for r in rows if label+"_n" in r]
    if not rows:
        return None
    n = sum(r[label+"_n"] for r in rows)
    peak = max(rows, key=lambda r: r[label+"_peak"])
    return dict(frames=len(rows), n=n,
                mae=sum(r[label+"_n"]*r[label+"_mae"] for r in rows)/n,
                bias=sum(r[label+"_n"]*r[label+"_bias"] for r in rows)/n,
                over_tenth=sum(r[label+"_over_tenth"] for r in rows),
                peak=peak[label+"_peak"], frame=peak["frame"],
                x=peak[label+"_x"], y=peak[label+"_y"])


def waist(axes, size):
    # Matching points on both dark sides at a range of heights,
    # preserving trapezoidal perspective and the camera tilt.
    z, x = np.meshgrid(np.linspace(-.25, .107, 26), np.linspace(.07, .31, 49), indexing='ij')
    for sign in (-1, 1):
        uv = project(np.stack((x*sign, x*0.+1.56, z), axis=-1), axes, size)
        yield sign, uv


def measure(name, folder, args):
    scene, mesh = parts(name)
    a, b = Film(folder/args.analysis, "Analysis"), Film(folder/args.reference, "Reference")
    steps = walk(name)
    verify(a, b, name, scene, steps)
    check(a.w == 160 and b.report['samples'] >= 512, "mismatched trials")
    rows, probes = [], []
    previous_contour = None
    for i, s in enumerate(steps):
        axes = lens(s, scene["fov"])
        live, ref = a.load(i), b.load(i)
        y, z = live[1, ..., :3] @ Y, ref[0, ..., :3] @ Y
        flags = live[2, ..., 2].view('<u4')
        tag = flags & 65535
        check(not (tag == len(mesh)).any(), "unexpected primary source hit")
        row = dict(frame=i, frame_l2=l2(y, z), history_max=float(live[1, ..., 3].max()))
        if name == "mirror":
            geometry = mirror_geometry(s, scene, mesh, a.w)
            check(not (tag == 3).any(), "flag enters the direct view")
            row.update(gap_m=geometry["gap_m"], margin_m=geometry["margin_m"])
            residuals = []
            for label, (_, uv) in zip(("left", "right"), waist(axes, a.w)):
                edge, control = sample(y, uv), sample(z, uv)
                observed = profile_edge(edge.mean(axis=0), BRIGHT/2)
                expected = profile_edge(control.mean(axis=0), BRIGHT/2)
                check(expected is not None, "reference waist missing")
                px = np.linalg.norm(np.diff(uv, axis=1), axis=-1).mean()
                row[label+"_error_px"] = float((observed-expected)*px) if observed is not None else None
                residuals.append((edge-control)/BRIGHT)
            residual = np.stack(residuals)
            row["local_rms"] = float(np.sqrt(np.mean(residual**2)))
            if i and i != CUT:
                row["tracked_flicker"] = float(np.sqrt(np.mean((residual-previous)**2)))
            previous = residual
        else:
            clip = unit(unit(axes[2])-axes[1]*np.linalg.norm(axes[2]))
            gap = float(np.min((mesh['Emitter']-axes[0])@clip))
            check(gap > 0., "source enters direct view")
            region, first = prism(axes, scene, a.w)
            check(np.all(tag[region] == 1), "primary prism hole")
            if i in PROBES:
                probes.append(probe(i, a.report['seed'], axes, live[0, ..., :3] @ Y, y, z))
            row['bright_to_dark'] = int(np.count_nonzero((z > .78) & (y < .33)))
            p, control = y[region].mean(axis=0), z[region].mean(axis=0)
            predicted = profile_edge(first, .85)
            observed = profile_edge(p, .85)
            expected = profile_edge(control, .85)
            check(predicted is not None and expected is not None, "ambiguous reference transition")
            row.update(endcap(axes, y, z))
            previous_contour = prism_contour(row, a.frames[i], flags, y-z, previous_contour)
            row.update(gap_m=gap, expected_x=float(region[1][0]+.5+expected),
                       theory_error_px=expected-predicted,
                       threshold_error_px=observed-expected if observed is not None else None,
                       mean_reference_error=float(abs(control-first).mean()),
                       mean_error=float(abs(p-control).mean()),
                       mean_bias=float((p-control).mean()),
                       worst_bin=float(abs(p-control).max()))
        rows.append(row)
    keys = (("left_error_px", "right_error_px", "local_rms", "tracked_flicker") if name == "mirror"
            else ("threshold_error_px", "theory_error_px", "mean_reference_error", "mean_error",
                  "mean_bias", "worst_bin", "cap_mae", "cap_inside", "cap_outside", "cap_peak"))
    summary = {k: describe(rows, k, absolute=True) for k in ("frame_l2", *keys)}
    result = dict(case=name, width=a.w, frames=len(rows), samples=a.report["samples"],
                  reference_samples=b.report["samples"], seed=a.report['seed'],
                  reference_seed=b.report['seed'], device=a.report["device"], driver_raw=a.report["driver_raw"],
                  minimum_gap_m=min(r['gap_m'] for r in rows), cut_history=rows[CUT]['history_max'],
                  metrics=summary)
    if name == 'mirror':
        result["minimum_margin_m"] = min(r["margin_m"] for r in rows)
        result["missing_edges"] = sum(r[k] is None for r in rows for k in ("left_error_px", "right_error_px"))
    else:
        result["missing_crossings"] = sum(r["threshold_error_px"] is None for r in rows)
        result["critical_angle_degrees"] = float(np.degrees(np.arcsin(1/1.5)))
        result["probes"] = probes
        result["contour"] = {k: contour_summary(rows, k) for k in
                             ("glass_edge", "outside_edge", "held_edge", "held_switch")}
        result["bright_to_dark"] = sum(row["bright_to_dark"] for row in rows)
        result["threshold_x_range"] = [min(r["expected_x"] for r in rows), max(r["expected_x"] for r in rows)]
    if "opaque_response" in a.report:
        result["opaque_response"] = a.report["opaque_response"]
    return result, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("mirror", "prism", "all"))
    parser.add_argument("--out", type=Path, default=ROOT/"out"/"virtual"/"turn")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--reference", default="ref")
    parser.add_argument("--make-reference", action="store_true")
    parser.add_argument("--reference-samples", type=int, default=512)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--ref-seed", type=int, default=47001)
    parser.add_argument("--extra", nargs=argparse.REMAINDER, default=[])
    args = parser.parse_args()
    if args.make_reference and not args.exe:
        parser.error("use --exe for a new reference")
    args.width, args.samples = 160, args.reference_samples
    for key in (args.analysis, args.reference):
        if Path(key).name != key or key in ("", ".."):
            parser.error("use single directory names for capture labels")
    for name in (("mirror", "prism") if args.case == "all" else [args.case]):
        folder = args.out/name
        if args.exe:
            runs(name, folder, args, walk(name))
        result, rows = measure(name, folder, args)
        dest = folder/args.analysis
        write_table(dest/"turn.csv", rows)
        (dest/"turn.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
        print(name, {k: (v['n'], round(v['p95'], 5), round(v['max'], 5)) if v else None
                     for k, v in result["metrics"].items()})
        if name == "prism":
            print(f"  missing crossings {result['missing_crossings']}, "
                  f"bright to dark {result['bright_to_dark']}")
            for label, stats in result["contour"].items():
                if stats:
                    print(f"  {label} MAE {stats['mae']:.5f}, above .10 "
                          f"{stats['over_tenth']}/{stats['n']}, peak {stats['peak']:.5f} "
                          f"at frame {stats['frame']} ({stats['x']}, {stats['y']})")
        else:
            print(f"  missing waist edges {result['missing_edges']}")


if __name__ == "__main__":
    main()
