"""Independent high-sample check of six sphere poses from check_virtual.py."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess

import numpy as np

from check_motion import matched
from check_room import ROOT, Y, check, l2, opaque_response
from check_virtual import CUT, FIXTURES, JUMP, RADIUS, Film, lens, parts, refracted, route, verify

FRAMES = (7, 31, 55, JUMP-1, JUMP, CUT)


def compare(folder, label, control, high):
    data = Film(folder/label, "Analysis")
    scene, _ = parts('glass')
    steps = route("glass")
    opaque_response(data.report, control.report, high.report)
    verify(data, control, "glass", scene, steps)
    subset = SimpleNamespace(report=control.report, frames=[control.frames[i] for i in FRAMES])
    matched(subset, high)
    check(all(high.report[k] == control.report[k] for k in
              ("validation", "warmup", "display", "filter", "primary_nee", "bounce_nee", "coverage")),
          "different high-sample reference settings")
    check(len(high.frames) == len(FRAMES)
          and high.w == high.h == data.w == 192
          and Path(high.report['scene']).name == 'glass.json'
          and high.report['parts'] == control.report['parts']
          and (data.report['seed']+len(steps) <= high.report['seed']
               or high.report['seed']+high.report['samples'] <= data.report['seed']),
          "wrong high-sample rig or overlapping sample range")
    result = {}
    for j, i in enumerate(FRAMES):
        x = control.load(i)[0, ..., :3]
        target = high.load(j)[0]
        q = target[..., :3]
        z = q @ Y
        a = data.load(i)[1, ..., :3]
        y = a @ Y
        depth = refracted(lens(steps[i], scene['fov']), data.w, scene)[0]
        region = depth > 0
        rim = region & (depth < .1*RADIUS**2)
        variance = np.maximum(0., target[..., 3]-z*z)/(high.report['samples']-1)
        result[i] = dict(ref_vs_high_l2=l2(x, q, region), live_vs_high_l2=l2(a, q, region),
                         live_rim_l2=l2(a, q, rim), live_core_l2=l2(a, q, region & ~rim),
                         high_y_floor=float(np.sqrt(variance[region].sum()/(z[region]**2).sum())),
                         live_y_abs=float(abs(y-z)[region].sum()/z[region].sum()))
        if i == JUMP-1:
            old, before = z, region
        if i == JUMP:
            rise = (old < .07) & (z > .15) & region & before
            check(rise.sum() > data.w**2*.002, "insufficient jump contrast")
            later = data.load(i+4)[1, ..., :3] @ Y
            check(all(data.frames[i+4][k] == data.frames[i][k] for k in ('axes', 'step', 'light')),
                  "jump not held")
            result[i].update(new_light_pixels=int(rise.sum()),
                             jump_four_abs=float(abs(later-z)[rise].sum()/z[rise].sum()),
                             jump_four_bias=float(later[rise].mean()/z[rise].mean()-1))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT/"out"/"virtual"/"glass")
    p.add_argument("--exe", type=Path, help="record a fresh independent reference")
    p.add_argument("--analysis", nargs="+", required=True)
    p.add_argument("--reference", default="ref")
    p.add_argument("--high", default="high")
    args = p.parse_args()
    for label in (*args.analysis, args.reference, args.high):
        check(label == Path(label).name and label not in ("", ".."), "use a single directory label")
    if args.exe:
        path = args.out/"repeat-route.json"
        steps = [step for i, step in enumerate(route("glass")) if i in FRAMES]
        if path.exists():
            check(json.loads(path.read_text(encoding="utf8")) == steps, "changed route")
        else:
            path.write_text(json.dumps(steps, indent=2)+"\n", encoding="utf8")
        subprocess.run([args.exe.resolve(), FIXTURES/"glass.json", "--route", path,
                        "--sequence", args.out/args.high, "--record", "reference", "--samples", "8192",
                        "--batch", "8", "--seed", "98001", "--width", "192", "--height", "192",
                        "--depth", "12", "--validate"], check=True)
    control = Film(args.out/args.reference, "Reference")
    high = Film(args.out/args.high, "Reference")
    check(high.report['samples'] == 8192 and high.report['seed'] == 98001
          and control.report['seed']+control.report['samples'] <= high.report['seed']
          and high.report['depth'] == control.report['depth'] == 12
          and high.report['validation'] and control.report['validation'], "unexpected references")
    for label in args.analysis:
        metrics = compare(args.out, label, control, high)
        (args.out/label/"repeat.json").write_text(json.dumps(metrics, indent=2, allow_nan=False)+"\n", encoding="utf8")
        print(label, "jump +4 absolute", f"{metrics[JUMP]['jump_four_abs']:.3%}",
              "bias", f"{metrics[JUMP]['jump_four_bias']:+.3%}")


if __name__ == "__main__":
    main()
