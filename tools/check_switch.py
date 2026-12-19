"""Control the room's light switch while strafing past the V01 opening.

The first film kills the emitter for short bursts without requesting cuts.
The second stays lit but explicitly cuts history on each recovery frame.
Identical post-dark data is the control, since a dark source has no invertible
radiance history. Check all three debug components on the same path if requested.
"""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from check_display_motion import check_display, display_rgb
from check_motion import Film, Y, match_leaves, matched, require
from check_rounded import counts as room_counts
from check_takeover import ELDER, route

SCENE = Path("out/seated/grain.json")
ROOT = Path("out/light_continuity").resolve()
DARK = {8, 10, 12, 14, 15}
RESTORE = {9, 11, 13, 16}
MARKS = list(range(7, 18))
LABELS = ("final", "direct", "indirect", "glossy")
MODES = dict(zip(LABELS, (0, 5, 6, 7)))


def paths(scene=SCENE):
    # The camera continues A-key movement at 1.25 m/s throughout.
    walk = route(scene)
    tick = dict(rigid=25, light=25, wind=25)
    updates, steps = [], []
    for i, camera in enumerate(walk[25:43]):
        active = {8: ["rigid"], 10: ["light"], 12: ["wind"], 14: []}.get(i-i%2, list(tick))
        if i:
            for k in active:
                tick[k] += 1
        updates.append([2*int("wind" in active), int(bool(active))])
        t = {k: walk[j]["time"][k] for k, j in tick.items()}
        steps.append(dict(camera, time=t))
    require(all(a["eye"] != b["eye"] for a, b in zip(steps, steps[1:])), "camera stopped")
    require(all((i-1 in DARK) and i not in DARK for i in RESTORE), "bad cut profile")
    return {
        "switch": [dict(step, gain=0. if i in DARK else 1.) for i, step in enumerate(steps)],
        "cut": [dict(step, gain=1., cut=i in RESTORE) for i, step in enumerate(steps)],
    }, updates


def record(folder, label, case, exe, width, height, scene):
    subprocess.run([exe.resolve(), scene, "--elder", ELDER, "--leaf-normals", "surface",
                    "--micromap", "5", "--validate", "--width", str(width), "--height", str(height),
                    "--depth", "12", "--exposure", "1.65", "--reinhard", "--coverage", "4",
                    "--temporal", "--record", "analysis", "--seed", "1", "--display", label,
                    "--nee", "16", "--bounce-nee", "8", "--keyframes", ",".join(map(str, MARKS)),
                    "--route", folder/(case+".json"), "--sequence", folder/(label+"-"+case)], check=True)


def frame(film, i):
    data = film.load(i)
    rgba = np.memmap(film.path/f"{i:05d}.bin", "u1", "r", offset=64*film.w*film.h,
                     shape=(film.h, film.w, 4))
    check_display(rgba, data[1, ..., :3], film.report["exposure"], i)
    return data, rgba


def assess(a, b, i):
    (live, image), (cut, control) = a, b
    tag = live[2, ..., 2].view("<u4") & 65535
    seen = (tag > 0) & (tag != 19)
    age = live[1, ..., 3]
    require(seen.any() and age[seen].min() >= 1 and age[~seen].sum() == 0, "invalid history ages")
    require(np.array_equal(live[2:].view("<u4"), cut[2:].view("<u4")), f"changed hit at {i}")
    if i in DARK | RESTORE:
        require(age.max() == 1., f"stale history at {i}")
    if i in DARK:
        require(not live[0].any() and not live[1, ..., :3].any() and not image[..., :3].any(),
                f"dark source leaks radiance at {i}")
        require(cut[1, ..., :3].any() and control[..., :3].any(), "empty always-lit control")
    else:
        require(np.array_equal(live.view("<u4"), cut.view("<u4")), f"cut mismatch at {i}")
        require(np.array_equal(image, control), f"display mismatch at {i}")
        require(image[..., :3].any(), "missing light after switch")
    if i in (7, 17):
        require(age.max() > 1, "history never resumed")
    return dict(frame=i, max_age=float(age.max()), y=float(np.mean(live[1, ..., :3] @ Y)),
                lit=int(image[..., :3].any(-1).sum()), leaves=int((tag == 21).sum()))


def audit(folder, label, sequence, updates, width, height, scene):
    films = []
    for case, steps in sequence.items():
        film = Film(folder/(label+"-"+case), "Analysis")
        films.append(film)
        r = film.report
        require((film.w, film.h, len(film.frames)) == (width, height, 18), "wrong film size")
        require(r["validation"] and r["seed"] == 1 and r["keyframes"] == MARKS and r["depth"] == 12
                and r["parts"][18:] == ["Emitter", "bark", "leaf"] and r["leaf_normals"] == "surface"
                and r["display"] == MODES[label] and r["warmup"] == 0 and not r["filter"] and r["portal"]
                and Path(r["scene"]).resolve() == scene.resolve() and Path(r["elder"]).resolve() == ELDER.resolve()
                and (r["as"]["vertices"], r["as"]["triangles"]) == room_counts(scene, True)
                and r["as"]["blas_count"] == 21 and r["as"]["opacity_level"] == 5 and r["power"] == 1.
                and (r["primary_nee"], r["bounce_nee"], r["coverage"]) == (16, 8, 4)
                and r["reinhard"] and abs(r["exposure"]-1.65) < 1.e-6, "wrong capture profile")
        for i, (row, step) in enumerate(zip(film.frames, steps)):
            got = row["step"]
            require(got["cut"] == step.get("cut", False) and got["time"]["camera"] == 0, "bad cut")
            for x, y in ((got, step), (got["time"], step["time"])):
                for k in y.keys() - {"time"}:
                    require(np.array_equal(np.float32(x[k]), np.float32(y[k])), f"{case} mismatch {k} at {i}")
            if i > 0:
                require(row["updates"] == updates[i], f"unexpected updates {row['updates']} at {i}")
    a, b = films
    match_leaves(a.report, b.report)
    for key in ["device", "driver_raw", "tree_sampling", "parts", "power"]:
        require(a.report[key] == b.report[key], f"different {key}")
    for i, (x, y) in enumerate(zip(a.frames, b.frames)):
        require(x["axes"] == y["axes"] and x["light"][:3] == y["light"][:3], f"camera or lamp differs at {i}")
        require((max(x["light"][3]) == 0) == (i in DARK) and max(y["light"][3]) > 0, "wrong lamp power")
        if i not in DARK:
            require(x["light"] == y["light"], f"changed lamp at {i}")
    rows = [assess(frame(a, i), frame(b, i), i) for i in MARKS]
    require(min(r["leaves"] for r in rows) > 0, "camera never sees V01")
    print(label, "automatic recovery matches explicit cut", sorted(RESTORE),
          "signal dark", sorted(DARK), "ages", [round(row["max_age"], 2) for row in rows])
    return rows


def components(data, exposure, i):
    """Compare component totals in linear light before any display transfer."""
    main, *parts = data
    require(len(parts) == 3, "expected diffuse, indirect and glossy")
    for x in parts:
        require(np.array_equal(main[0].view("u4"), x[0].view("u4"))
                and np.array_equal(main[2:].view("u4"), x[2:].view("u4"))
                and np.array_equal(main[1, ..., 3], x[1, ..., 3]),
                f"inconsistent raw, geometry or age at {i}")
    output = main[1, ..., :3].astype(float)
    summed = sum(x[1, ..., :3].astype(float) for x in parts)
    error = np.abs(display_rgb(output, exposure)-display_rgb(summed, exposure))
    peak = float(error.max())
    require(peak <= 1., f"light components disagree at {i} by {peak} display levels")
    return dict(frame=i, pixels=len(error)*error.shape[1], peak_code=peak,
                peak_rgb=float(np.abs(output-summed).max()),
                y_mae=float(np.mean(np.abs((output-summed) @ Y))))


def closure(folder, case):
    films = [Film(folder/(label+"-"+case), "Analysis") for label in LABELS]
    r = films[0].report
    for f in films[1:]:
        matched(films[0], f)
        for k in ("driver_raw", "device", "tree_sampling"):
            require(r[k] == f.report[k], f"different {k} across components")
    rows = [components([frame(f, i)[0] for f in films], r["exposure"], i) for i in MARKS]
    print(case, "largest component sum error in display levels", max(row["peak_code"] for row in rows))
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("label", help="new results folder below out/light_continuity")
    p.add_argument("--scene", type=Path, default=SCENE)
    p.add_argument("--components", action="store_true", help="also direct, indirect and glossy at 160 x 90")
    how = p.add_mutually_exclusive_group()
    how.add_argument("--run", type=Path, metavar="EXE")
    how.add_argument("--read", action="store_true")
    args = p.parse_args()
    folder = (ROOT / args.label).resolve()
    require(folder.parent == ROOT and not folder.is_symlink(), "unexpected result folder")
    labels = LABELS if args.components else ("final",)
    w, h = (160, 90) if args.components else (320, 180)
    sequence, updates = paths(args.scene)
    print("frames", MARKS, "modes", labels, "capture bytes", w*h*68*len(MARKS)*2*len(labels))
    if not args.read and not args.run:
        print("dry run, expected BLAS and TLAS changes", updates[7:])
        return
    if args.run:
        require(args.run.is_file(), "missing executable")
        folder.mkdir(parents=True)
        for case, steps in sequence.items():
            with (folder/(case+".json")).open("x", encoding="utf8") as stream:
                json.dump(steps, stream, allow_nan=False, indent=2)
        for label in labels:
            for case in sequence:
                record(folder, label, case, args.run, w, h, args.scene)
    result = {k: audit(folder, k, sequence, updates, w, h, args.scene) for k in labels}
    if args.components:
        result["closure"] = {case: closure(folder, case) for case in sequence}
    if args.run:
        with (folder/"results.json").open("x", encoding="utf8") as stream:
            json.dump(result, stream, allow_nan=False, indent=2)


if __name__ == "__main__":
    main()
