"""Compare native V01 refits and full builds at rest and on the moving camera.

Use --exe and an empty output location for a fresh run. Optional private
instrumentation in refit/ can explain the tied rays on the documented driver.
"""

from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path
import subprocess

import numpy as np

from check_motion import Film, matched, require
from check_room import ROOT, l2, load_pfm

TREE = ROOT/"fixtures/elder/V01.treegen"
METHODS = ("refit", "build")
N = 120
SIZE = 320
POSE = (384, 128, 1.43)


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def render(exe, output, record):
    """Only the acceleration-structure update method changes within each pair."""
    output.mkdir(parents=True)
    for name in METHODS:
        args = [exe.resolve(), TREE, "--validate", "--depth", "12", "--exposure", ".75",
                "--seed", "1", "--nee", "1", "--bounce-nee", "1", "--coverage", "4"]
        if name == "build":
            args += ["--rebuild"]
        subprocess.run([*args, "--output", output/name, "--width", str(POSE[0]),
                        "--samples", str(POSE[1]), "--batch", "4", "--wind", str(POSE[2])],
                       check=True, stdout=subprocess.PIPE)
        subprocess.run([*args, "--sequence", output/"sweep"/name, "--frames", str(N),
                        "--width", str(SIZE), "--temporal", "--record", record],
                       check=True, stdout=subprocess.PIPE)
    (output/"executable.sha256").write_text(digest(exe)+"\n", encoding='ascii')


def common(m, method):
    require(m["rebuild"] == (method == "build") and m["validation"]
            and m["seed"] == m["power"] == m["primary_nee"] == m["bounce_nee"] == 1
            and m["warmup"] == 0 and not m["portal"] and not m["reinhard"], "estimator mismatch")
    require([m["as"][k] for k in ("triangles", "vertices", "blas_count", "deforming_blas")]
            == [234461, 202725, 4, 2], "unexpected topology")


def still(path):
    images = []
    counts = []
    reports = []
    for name in METHODS:
        m = json.loads((path/(name+".json")).read_text(encoding="utf8"))
        common(m, name)
        require(m["width"] == m["height"] == POSE[0] and m["samples"] == POSE[1]
                and m["batch"] == 4 and m["max_vertices"] == 12 and not m["preview_filter"]
                and m["exposure_ev"] == .75 and np.isclose(m["motion"]["wind"], POSE[2])
                and all(m["motion"][s] == 0 for s in ("camera", "light", "rigid")), "still mismatch")
        reports.append(m)
        counts.append([m["path_rays"], m["shadow_rays"]])
        img = load_pfm(path/(name+".pfm"))
        require(img.shape == (POSE[0], POSE[0], 3), "still film size")
        images.append(img)
    for k in ("device", "driver_raw", "eye", "forward", "fov", "scene"):
        require(reports[0][k] == reports[1][k], "different "+k)
    x, y = images
    delta = np.abs(x-y)
    changed = np.argwhere(delta.max(2) > 0)
    return dict(width=POSE[0], samples=POSE[1], seconds=POSE[2], counts=counts,
                frame_l2=l2(x, y), max_channel=float(delta.max()), differences=len(changed),
                first_locations_xy=changed[:20, ::-1].tolist())


def display(film, i):
    return np.memmap(film.path/f"{i:05}.bin", dtype='u1', mode='r',
                     offset=64*film.h*film.w, shape=(film.h, film.w, 4))


def check_pair(a, b, mode):
    matched(a, b)
    for film, method in zip((a, b), METHODS):
        m = film.report
        common(m, method)
        require(m["depth"] == 12 and m["display"] == 0 and not m["filter"] and m["samples"] == 1
                and m["exposure"] == .75 and m["coverage"] == 4 and m["mode"] == mode
                and m["temporal"] and m["parts"] == ["bark", "leaf", "Sweep", "Emitter"],
                "unexpected replay settings")
        require(len(film.frames) == N and film.w == film.h == SIZE, "unexpected film size")
        for i, frame in enumerate(film.frames):
            step = frame["step"]
            t = i/(N-1)
            require(not step["cut"] and all(np.isclose(step["time"][k], value) for k, value in
                    (("camera", t), ("light", t), ("rigid", t), ("wind", t*4.))), "wrong motion")
    for key in ("scene", "device", "driver_raw"):
        require(a.report[key] == b.report[key], "different "+key)


def compare_hits(x, y):
    """Test geometry before radiance. A background substitution is a failure even at equal RGB."""
    u, v = x.view('<u4'), y.view('<u4')
    tags, other = u[2, ..., 2], v[2, ..., 2]
    part = tags & 65535
    tree = (part == 1) | (part == 2)
    second = other & 65535
    missing = tree ^ ((second == 1) | (second == 2))
    require(np.isfinite(x[3]).all() and np.isfinite(y[3]).all(), "invalid normal or depth")
    return dict(tree=tree, silhouette=missing, part=part != second,
                depth=u[3, ..., 3] != v[3, ..., 3], normal=(u[3, ..., :3] != v[3, ..., :3]).any(2),
                guide=(u[2] != v[2]).any(2), raw=(u[0] != v[0]).any(2))


def negative_control():
    # A disappearing leaf and a further point in the same leaf group
    # must register independently, even when the pixel radiance is black.
    x = np.zeros((4, 1, 3, 4), dtype='<f4')
    x.view('<u4')[2, ..., 2] = 0x40002
    x[3, ..., 3] = 9
    y = x.copy()
    y.view('<u4')[2, 0, 0, 2] = 3
    y[3, 0, 1, 3] += 1
    y[0, 0, 2, 2] = 1
    masks = compare_hits(x, y)
    for i, key in enumerate(("silhouette", "depth", "raw")):
        require(np.array_equal(masks[key][0], np.arange(3) == i), "failed "+key+" control")


def sweep(path):
    a, b = [Film(path/name, "Analysis") for name in METHODS]
    check_pair(a, b, "Analysis")
    totals = {}
    sum2 = np.zeros((2, 2), dtype='d')
    events, visible = [], []
    maximum = 0.
    for i in range(N):
        x, y = a.load(i), b.load(i)
        masks = compare_hits(x, y)
        for k, values in masks.items():
            totals[k] = totals.get(k, 0)+int(values.sum())
        for j in range(2):
            u, v = x[j, ..., :3], y[j, ..., :3]
            sum2[j] += [np.square(u-v).sum(dtype='d'), np.square(v).sum(dtype='d')]
        diff = np.max(np.abs(x[1, ..., :3]-y[1, ..., :3]), axis=2)
        maximum = max(maximum, float(diff.max()))
        changed = masks["raw"] | masks["guide"] | masks["depth"] | masks["normal"]
        if changed.any():
            coords = np.argwhere(changed)
            events.append(dict(frame=i, samples=len(coords), first_xy=coords[:10, ::-1].tolist()))
        pix = np.abs(display(a, i).astype('i2')-display(b, i)).max(2)
        if pix.any():
            visible.append(dict(frame=i, pixels=int((pix > 0).sum()), max_code=int(pix.max()),
                                max_linear=float(diff.max())))
    require(totals["tree"] > 0 and np.all(sum2[:, 1] > 0), "empty test")
    raw, filtered = np.sqrt(sum2[:, 0]/sum2[:, 1])
    return dict(device=a.report["device"], driver=a.report["driver_raw"],
                width=SIZE, frames=N, primary=N*SIZE**2, counts=totals,
                rays=[q.report["ray_totals_for_captured_frames"] for q in [a, b]],
                ray_order=a.report["ray_order"], first_changes=events, raw_l2=raw,
                reconstructed_l2=filtered, max_linear=maximum, visible=visible,
                changed_display_pixels=sum(v["pixels"] for v in visible))


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path, help="fresh directory, or previous capture when omitting --exe")
    p.add_argument("--exe", type=Path)
    p.add_argument("--audit", type=Path, help="private instrumented build")
    p.add_argument("--canonical", type=Path, help="private instrumented build with stable tie decision")
    p.add_argument("--events", action="store_true", help="check the six recorded events on this driver")
    args = p.parse_args()
    require(bool(args.audit) == bool(args.canonical), "use both diagnostic builds")
    negative_control()
    for exe, path, mode in [(args.exe, args.out, "analysis"),
                            (args.audit, args.out/"audit", "movie"),
                            (args.canonical, args.out/"canonical", "movie")]:
        if exe:
            render(exe, path, mode)
    report = dict(tree_sha256=digest(TREE), still=still(args.out), sweep=sweep(args.out/"sweep"))
    if args.events or args.audit:
        from refit.events import diagnose
        from refit.record import REVISION
        report["diagnostic_source"] = REVISION
        require(report["still"]["differences"] == 4 and report["sweep"]["counts"]["raw"] == 2
                and report["sweep"]["counts"]["normal"] == report["sweep"]["counts"]["guide"] == 2,
                "different rays need investigation on this device")
        report["events"] = diagnose(args.out, args.out/"audit", args.out/"audit/sweep",
                                    args.out/"canonical", args.out/"canonical/sweep")
    report["exe_sha256"] = {
        key: (path/"executable.sha256").read_text(encoding="utf8").strip()
        for key, path in [("stock", args.out), ("audit", args.out/"audit"),
                          ("canonical", args.out/"canonical")]
        if (path/"executable.sha256").is_file()
    }
    (args.out/"comparison.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf8")
    print(json.dumps(report, indent=2, allow_nan=False))
    c = report["sweep"]["counts"]
    require(c["part"] == c["silhouette"] == c["depth"] == 0, "primary visibility changed")


if __name__ == "__main__":
    main()
