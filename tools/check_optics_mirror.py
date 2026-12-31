"""Measure the reflected flag in frozen, raw and reconstructed linear images.

For a temporal trial pass the analysis and higher-sample reference directories
from the native mirror route. See docs/engineering/optics/README.md.
"""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_room import ROOT, Y, check, l2, opaque_response


FIXTURE = ROOT / "fixtures/optics/mirror.json"
FOV = 41.
HALF = np.tan(np.radians(FOV/2))
EMISSION = .78


def geometry():
    """Check the actual triangles at both extremes of the affine motion."""
    scene = json.loads(FIXTURE.read_text(encoding="utf8"))
    check(scene["eye"] == scene["track"]["eye_end"] == [0., -2., 0.]
          and scene["aim"] == scene["track"]["aim_end"] == [0., 0., 0.]
          and scene["fov"] == FOV and scene["track"]["light_delta"] == [0.]*3
          and scene["track"]["power_end"] == 1., "expected fixed pinhole and source")
    buf = FIXTURE.with_suffix(".bin").read_bytes()
    vertices = np.frombuffer(buf, "<f4", scene["vertices"]*16).reshape(-1, 16)
    triangles = np.frombuffer(buf, "<u4", offset=vertices.nbytes).reshape(-1, 3)
    margins = {}
    first = 0
    for part in scene["parts"]:
        end = first+part["triangles"]
        v = vertices[triangles[first:end].ravel()].astype(float)
        first = end
        name = part["name"]
        if name == "Moving flag":
            motion = part["motion"]
            check(motion["degrees"] == 0. and motion["translation"] == [0., -1.36, 0.],
                  "expected a linear sweep")
            check(np.allclose(v[:, 0], -1.56) and
                  np.allclose([v[:, 1].min(), v[:, 1].max()], [.488, .872]),
                  "changed flag dimensions")
            sweep = np.vstack((v[:, :3], v[:, :3]+motion["translation"]))
        else:
            check("motion" not in part, "unexpected secondary motion")
            sweep = v[:, :3]
        if name == "Polished panel":
            check(np.allclose(v[:, 0]+v[:, 1], 0.) and np.allclose(v[:, 7], 1.)
                  and np.allclose(v[:, 3], .10), "changed panel")
        elif name in ("Moving flag", "Emitter"):
            # Camera looks down +Y. A positive gap to its left plane is
            # sufficient, regardless of Z. Every interior point and instant is a
            # convex combination of the tested positions.
            gap = -sweep[:, 0]-(sweep[:, 1]+2.)*HALF
            margins[name] = float(gap.min())
            check(gap.min() > .4, name + " enters the camera frustum")
    check(set(margins) == {"Moving flag", "Emitter"}, "missing off-camera geometry")
    return margins


def projected(width, t):
    """A planar reflection gives a virtual pinhole at X=+2, screen right is -Y."""
    pixels_per_metre = width/(2*HALF*(2.+1.56))
    return width*.5 - (.68-1.36*t)*pixels_per_metre, .384*pixels_per_metre


def observe(luminance):
    """Subpixel half-intensity crossings of the longest dark run across the waist."""
    w = len(luminance)
    dy, dx = round(w*14/384), round(w*9/384)
    stripe = luminance[w//2-dy:w//2+dy]
    profile = stripe.mean(axis=0)
    slots = [round(projected(w, t)[0]) for t in (0., .5, 1.)]
    levels = [float(profile[i-dx:i+dx].mean()) for i in slots]
    sel = np.flatnonzero(profile[w//8:7*w//8] < EMISSION*.5) + w//8
    check(len(sel) > 0, "missing dark reflection")
    left, right = max(np.split(sel, np.flatnonzero(np.diff(sel)>1)+1), key=len)[[0, -1]]

    def crossing(x):
        a, b = profile[x:x+2]
        check(a != b and min(a, b) <= EMISSION*.5 <= max(a, b), "ambiguous reflected edge")
        return float(x+.5+(EMISSION*.5-a)/(b-a))

    x0, x1 = crossing(left-1), crossing(right)
    return dict(x=(x0+x1)*.5, width=x1-x0, slots=levels)


def frozen(raw, reference, p):
    x, width = projected(len(raw), p/100)
    a, b = observe(raw @ Y), observe(reference @ Y)
    for record in (a, b):
        check(abs(record["x"]-x) < .25 and abs(record["width"]-width) < .25,
              "wrong reflected silhouette")
        for i, y in enumerate(record["slots"]):
            check(y < .04 if i*50 == p else y > .75, "wrong location or poor contrast")
    return dict(expected_x=x, expected_width=width, native=a, cycles=b)


def report(folder, mode):
    data = json.loads((folder/"report.json").read_text(encoding="utf8"))
    check(data["version"] == 1 and data["mode"] == mode and data["width"] == data["height"]
          and data["width"] >= 96 and data["power"] == 1 and data["validation"]
          and Path(data["scene"]).name == FIXTURE.name, "unexpected replay settings")
    return data


def load(folder, frame, width, analysis, digest=None):
    path = folder / f"{frame:05d}.bin"
    check(path.stat().st_size == width**2*(68 if analysis else 16), "changed capture layout")
    # Native top-down float4 raw, then reconstructed float4 in analysis mode.
    a = np.fromfile(path, "<f4", count=width**2*(8 if analysis else 4))
    if digest is not None:
        digest.update(a[:width**2*4])
    images = a.reshape(-1, width, width, 4)[..., :3].astype(float)
    check(np.isfinite(images).all() and images.min() >= 0., "invalid replay radiance")
    return images


def local_error(error, x):
    """Subtract the reference first, then sample the panel relative to the flag."""
    w = len(error)
    region = error[round(w*.33):round(w*.67)]
    cols = x-.5+np.arange(-round(.095*w), round(.095*w)+1)
    lo = np.floor(cols).astype(int)
    t = cols-lo
    return (1-t)*region[:, lo] + t*region[:, lo+1]


def rms(error):
    return float(np.sqrt(np.mean(error**2)) / EMISSION)


def soft_edge(row, label, mask, residual):
    """Report the halo separately. Opposite signs would cancel in a mean."""
    row[label+"_mae"] = None
    row[label+"_p95"] = None
    if mask is not None:
        error = np.abs(residual[mask])/EMISSION
        row[label+"_mae"] = float(error.mean())
        row[label+"_p95"] = float(np.quantile(error, .95))


def timeline(analysis, reference, output):
    geometry()
    a, b = report(analysis, "Analysis"), report(reference, "Reference")
    response = opaque_response(a, b)
    w = a["width"]
    route = json.loads(FIXTURE.with_name("mirror-route.json").read_text(encoding="utf8"))
    times = [row["time"]["rigid"] for row in route]
    check(a["samples"] == 1 and b["samples"] >= 128 and a["temporal"] and not b["temporal"]
          and w == b["width"] and a["depth"] == b["depth"] and a["seed"] != b["seed"]
          and len(a["frames"]) == len(b["frames"]) == len(route) == 60, "mismatched trials")
    rows = []
    raw_hash, ref_hash = sha256(), sha256()
    previous = None
    source = None
    jump = 52
    for i, t in enumerate(times):
        fa, fb = a["frames"][i], b["frames"][i]
        check(fa["step"] == fb["step"] and fa["axes"] == fb["axes"] == a["frames"][0]["axes"]
              and fa["light"] == fb["light"] == a["frames"][0]["light"]
              and not fa["step"]["cut"] and fa["step"]["time"]["rigid"] == t,
              f"frame {i} does not match the control")
        raw, image = load(analysis, i, w, True, raw_hash)
        ref, = load(reference, i, w, False, ref_hash)
        y, z = image @ Y, ref @ Y
        center, width = projected(w, t)
        test, truth = observe(y), observe(z)
        check(abs(truth["x"]-center) < .4 and abs(truth["width"]-width) < .4,
              f"reference reflection shifted at {i}")
        local = local_error(y-z, center)
        row = dict(frame=i, phase=t, ideal_x=center, raw_l2=l2(raw, ref), filtered_l2=l2(image, ref),
                   x=test["x"], ref_x=truth["x"], lag_px=truth["x"]-test["x"],
                   width_error_px=test["width"]-truth["width"], local_rmse=rms(local),
                   motion_rmse=None if i == 0 else rms(local-prior_local),
                   left=test["slots"][0], middle=test["slots"][1], right=test["slots"][2],
                   exposed_error=None, covered_error=None)
        # Freeze both masks at the jump. Recomputing them from adjacent
        # stationary frames would erase evidence of persistent ghosts.
        if i == jump:
            exposed = (previous < .10) & (z > .70)
            covered = (previous > .70) & (z < .10)
            halo = (previous >= .10) & (previous <= .70) & (z > .70)
            check(min(exposed.sum(), covered.sum()) > w*w*.01, "missing disocclusion")
        if i >= jump:
            row["exposed_error"] = float((y-z)[exposed].mean()/z[exposed].mean())
            row["covered_error"] = float((y-z)[covered].mean()/EMISSION)
        soft_edge(row, "jump_halo", halo if i >= jump else None, y-z)
        # Each ramp leaves a long-held silhouette. Compare its vacated soft
        # border once the new centre has travelled at least 70 pixels at 384.
        if i == 11 or i == 31:
            source = z
            start = center
        trailing = None
        if source is not None and i < jump and center-start > w*70/384:
            trailing = (source >= .10) & (source <= .70) & (z > .70)
        soft_edge(row, "ramp_halo", trailing, y-z)
        prior_local, previous = local, z
        rows.append(row)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.with_suffix(".csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    moving = [r for i, r in enumerate(rows) if i and times[i] > times[i-1]]
    ramp = [r for r in rows if r["ramp_halo_mae"] is not None]
    errors = [abs(r["exposed_error"]) for r in rows[jump:]]
    recovery = next((i for i in range(len(errors)) if max(errors[i:]) < .10), None)
    result = dict(device=a["device"], driver_raw=a["driver_raw"], resolution=w,
                  samples=a["samples"], reference_samples=b["samples"], depth=a["depth"],
                  seed=a["seed"], reference_seed=b["seed"], frames=len(rows),
                  raw_float4_sha256=raw_hash.hexdigest(), reference_float4_sha256=ref_hash.hexdigest(),
                  jump=jump, exposed_pixels=int(exposed.sum()), covered_pixels=int(covered.sum()),
                  first_sustained_recovery_offset=recovery, exposed_relative_error=errors,
                  covered_error_over_emission=[r["covered_error"] for r in rows[jump:]],
                  jump_halo_pixels=int(halo.sum()),
                  jump_halo_mae=[r["jump_halo_mae"] for r in rows[jump:]],
                  jump_halo_p95=[r["jump_halo_p95"] for r in rows[jump:]],
                  ramp_halo_mean_mae=float(np.mean([r["ramp_halo_mae"] for r in ramp])),
                  ramp_halo_worst_p95=max(r["ramp_halo_p95"] for r in ramp),
                  moving_max_abs_lag_px=max(abs(r["lag_px"]) for r in moving),
                  moving_median_lag_px=float(np.median([r["lag_px"] for r in moving])),
                  moving_p95_motion_rmse=float(np.quantile([r["motion_rmse"] for r in moving], .95)),
                  max_frame_l2=max(r["filtered_l2"] for r in rows))
    if response is not None:
        result["opaque_response"] = response
    encoded = json.dumps(result, indent=2, allow_nan=False)
    output.with_suffix(".json").write_text(encoded+"\n", encoding="utf8")
    print(encoded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT/"out/optics/mirror-timeline")
    options = parser.parse_args()
    timeline(options.analysis, options.reference, options.out)
