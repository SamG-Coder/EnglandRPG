"""Replay grounded manual movement after the tour, then grade sparse frozen poses.

See docs/engineering/motion/takeover.md. Only --run launches the renderer.
"""
from argparse import ArgumentParser
from collections import defaultdict
import json
from pathlib import Path
import subprocess

import numpy as np

from check_rounded import counts as room_counts
from check_motion import Film, LAMP, LEAF_NORMALS, Visibility, Y, leaf_profile, match_leaves, neighborhood, require
import walk_route as walk


SCENE = Path("out/grain/grain.json")
ELDER = Path("fixtures/elder/V01.treegen")
FPS, TAKE, REST = 60, 24, 170
# Consecutive pairs give residuals across the first key, both zooms and reversals.
CHECK = (24, 25, 58, 59, 67, 68, 77, 78, 88, 103, 104, 117, 118, 124, 125, REST)


def route(scene=SCENE):
    grid, blocks = walk.room(scene)
    i = np.arange(REST + 13)
    phase = np.minimum(i, REST) / (FPS * walk.SECONDS)
    tour = walk.sample(phase)
    xy = tour[:, :2].copy()
    yaw, pitch = tour[:, 2:4].T.copy()
    # At 24 the tour has just presented its last pose. A takes over on 25.
    # Count actual 1/60-second steps with A, rest, D, A, D. Turns are in place.
    key = np.select([i <= TAKE, i <= 70, i <= 110, i <= 117, i <= 124, i <= REST],
                    [0, -1, 0, 1, -1, 1], default=0)
    right = np.array([np.cos(np.radians(yaw[TAKE])), -np.sin(np.radians(yaw[TAKE]))])
    xy[TAKE:] = xy[TAKE] + np.cumsum(key)[TAKE:, None] * (1.25 / FPS) * right
    turn = .5 - .5*np.cos(np.pi * np.clip(np.minimum(i-70, 110-i)/18., 0., 1.))
    yaw[TAKE:] = yaw[TAKE] + 46*turn[TAKE:]
    pitch[TAKE:] = pitch[TAKE] + 18*turn[TAKE:]
    fov = np.where((i >= 78) & (i < 104), walk.FOV*.88, walk.FOV)
    clearance = walk.clearance(xy, grid, blocks)
    eye = np.column_stack((xy, 1.60 + walk.support(xy, grid)))
    a, b = np.radians([yaw, pitch])
    aim = eye + np.column_stack((np.sin(a)*np.cos(b), np.cos(a)*np.cos(b), np.sin(b)))
    speed = np.linalg.norm(np.diff(xy, axis=0), axis=1)*FPS
    require(speed.max() <= 1.25 + 1e-8 and np.isfinite(eye).all(), "invalid walk")
    steps = [dict(time=dict(light=.5+.47*np.sin(2*np.pi*t+.5), rigid=tour[k, 4],
                            wind=5.69 + walk.SECONDS*t),
                  eye=eye[k].tolist(), aim=aim[k].tolist(), fov=fov[k])
             for k, t in enumerate(phase)]
    require(all(steps[TAKE][k] == steps[REST][k] for k in ("eye", "aim", "fov"))
            and all(s == steps[REST] for s in steps[REST:]), "missed rest pose")
    print(f"{len(i)} poses at {FPS} Hz, {len(CHECK)} references, "
          f"{speed.sum()/FPS:.3f} m travel, >= {clearance:.3f} m clearance, "
          f"peak yaw {np.abs(np.diff(yaw)).max()*FPS:.1f} deg/s")
    return steps


def verify(live, ref, steps, scene=SCENE):
    a, b = live.report, ref.report
    match_leaves(a, b)
    require((a["as"]["vertices"], a["as"]["triangles"]) == room_counts(scene, True),
            "wrong room geometry")
    for key in ("width", "height", "depth", "power", "parts", "portal", "reinhard", "exposure"):
        require(a[key] == b[key], f"different {key}")
    for key in ("vertices", "triangles", "blas_count"):
        require(a["as"][key] == b["as"][key], f"different {key}")
    for r in (a, b):
        require(Path(r["scene"]).resolve() == scene.resolve()
                and r["elder"] and Path(r["elder"]).resolve() == ELDER.resolve(),
                f"expected {scene} with V01")
    require(len(live.frames) == len(steps) and len(ref.frames) == len(CHECK), "route length")
    require(b["seed"] >= a["seed"]+len(steps) or a["seed"] >= b["seed"]+b["samples"],
            "overlapping path seeds")
    for i, (frame, want) in enumerate(zip(live.frames, steps)):
        got = frame["step"]
        require(not got["cut"] and got["gain"] is None and got["time"]["camera"] == 0,
                f"unexpected cut or override at {i}")
        for x, y in [(got, want), (got["time"], want["time"])]:
            for k in y.keys() - {"time"}:
                require(np.array_equal(np.float32(x[k]), np.float32(y[k])), f"changed {k} at {i}")
    for j, i in enumerate(CHECK):
        stop = len(steps) if i == REST else i+1
        for k in range(i, stop):
            for field in ("step", "axes", "light"):
                require(live.frames[k][field] == ref.frames[j][field], f"different {field} at {k}")


def grade(live, ref, steps, other=None, scene=SCENE):
    refs = [ref] if other is None else [ref, other]
    for film in refs:
        verify(live, film, steps, scene)
    if other:
        a, b = ref.report, other.report
        require(b["seed"] >= a["seed"]+a["samples"] or a["seed"] >= b["seed"]+b["samples"],
                "overlapping reference path seeds")
    samples = sum(f.report["samples"] for f in refs)
    names = {j+1: s.split(" |")[0] for j, s in enumerate(live.report["parts"])}
    parts = {s: j for j, s in names.items()}
    post = parts["Upright"]
    h, w = live.h, live.w
    vis = Visibility(h, w)
    centre = np.s_[h//4:3*h//4, w//4:3*w//4]
    totals = defaultdict(lambda: np.zeros(8))
    surfaces = defaultdict(lambda: np.zeros(8))
    rows, previous = [], None
    behind = np.zeros((h, w), bool)
    exposed, min_post = 0, h*w
    for i in range(len(steps)):
        buf = live.load(i)
        old = vis.id
        vis.observe(buf, False)
        if old is not None:
            behind = (((vis.age == 0) & ((old[vis.links] & 65535) == post))
                      | ((vis.age > 0) & behind[vis.links]))
        lamp = (vis.id & LAMP) != 0
        part = vis.id & 65535
        min_post = min(min_post, int((part == post).sum()))
        direct = behind & lamp
        exposed += int((direct & (vis.age == 0)).sum())
        if i < REST and i not in CHECK:
            previous = None
            continue
        j = CHECK.index(min(i, REST))
        # Combine raw first and second moments before forming the mask.
        moments = sum(f.load(j)[0].astype(float) * f.report["samples"] for f in refs) / samples
        rgb = moments[..., :3]
        target = rgb @ Y
        se = np.sqrt(np.maximum(0., moments[..., 3] - target**2) / (samples-1))
        denom = np.maximum(target, .01)
        diff = buf[1, ..., :3] @ Y - target
        shade = (vis.id > 0) & ~lamp & (rgb.max(axis=-1) < 1.)
        flat = shade & neighborhood(shade) & neighborhood(vis.id)
        row = {"frame": i}

        def measure(mask, residual=diff):
            d = residual[mask]
            err, sigma = np.abs(d), se[mask]
            low = buf[1, ..., 3][mask] < 2.
            return np.array([d.size, denom[mask].sum(), err.sum(), d.sum(),
                             sigma.sum(), err[err > 3*sigma].sum(), low.sum(), err[low].sum()])

        def score(name, mask, residual=diff):
            sums = measure(mask, residual)
            if i < REST:
                totals[name] += sums
            row[name] = metric(sums, name == "residual")

        score("centre", centre)
        score("interior", flat)
        score("upright", part == post)
        for age in (0, 4):
            score(f"interior_age{age}", flat & (vis.age == age))
            score(f"post_to_light_age{age}", direct & (vis.age == age))
        if i < REST:
            aged = vis.age == 4
            interior = flat & aged
            for pid in np.unique(part[interior]):
                surfaces[names[pid]] += measure(interior & (part == pid))
            # Manhattan distance in the current hit guide, without wrapping.
            near = part == parts["Shutter"]
            for _ in range(4):
                grow = near.copy()
                grow[1:] |= near[:-1]
                grow[:-1] |= near[1:]
                grow[:, 1:] |= near[:, :-1]
                grow[:, :-1] |= near[:, 1:]
                near = grow
            elder = (part == parts["bark"]) | (part == parts["leaf"])
            opening = interior & (part == parts["Opening"])
            # The interior test has removed the outermost row and column.
            n = buf[3, ..., :3]
            crease = np.logical_or.reduce([(n*np.roll(n, d, axis)).sum(-1) < .85
                                           for axis in (0, 1) for d in (-1, 1)])
            for name, mask in (("all", aged), ("lamp", aged & lamp), ("shade", aged & shade),
                               ("post_to_interior", interior & behind), ("room", interior & ~elder),
                               ("elder", interior & elder), ("by_shutter", interior & near),
                               ("opening_by_shutter", opening & near), ("opening_crease", opening & crease),
                               ("opening_crease_by_shutter", opening & near & crease),
                               ("opening_smooth_by_shutter", opening & near & ~crease)):
                totals[name + "_age4"] += measure(mask)
        if previous is not None:
            error, mask = previous
            score("residual", flat & vis.same & mask[vis.links], diff-error[vis.links])
        previous = diff, flat
        rows.append(row)
    require(exposed and totals["post_to_light_age0"][0] and totals["post_to_light_age4"][0],
            "no tracked upright-to-emitter reveal in the selected frames")
    require(totals["interior_age4"][0], "no age-four interior support")
    return dict(**leaf_profile(live.report), device=live.report["device"],
                size=[w, h], frames=len(steps), min_post_pixels=min_post,
                settings={k: live.report[k] for k in ("depth", "coverage", "primary_nee", "bounce_nee")},
                reference_samples=samples, seeds=[f.report["seed"] for f in [live] + refs],
                post_to_light_pixels=exposed, interior_age4_by_part={k: metric(s) for k, s in surfaces.items()},
                moving={k: metric(s, k == "residual") for k, s in totals.items()},
                observations=rows)


def metric(sums, residual=False):
    n, mass, absolute, signed, se, outlier, low_count, low = sums
    result = dict(pixels=int(n), mass=mass, absolute=absolute/mass if mass else None,
                  bias=signed/mass if mass else None)
    if not residual and mass:
        result.update(reference_se=se/mass, above_3se_share=outlier/absolute if absolute else None,
                      low_confidence=int(low_count), low_confidence_share=low/absolute if absolute else None)
    return result


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument("--plan", action="store_true", help="write both replay files only")
    action.add_argument("--run", type=Path, metavar="EXE", help="record and grade fresh films")
    action.add_argument("--grade", action="store_true", help="read existing recordings on CPU")
    p.add_argument("--reference", type=Path, help="reuse an existing reference film directory")
    p.add_argument("--also", type=Path, help="pool a second independent reference film")
    p.add_argument("--scene", type=Path, default=SCENE,
                   help="opening for collision checks, live and reference films (default %(default)s)")
    p.add_argument("--adapter")
    p.add_argument("--leaf-normals", choices=LEAF_NORMALS, help="record or require a leaf profile")
    p.add_argument("--width", type=int, default=320)
    p.add_argument("--height", type=int, default=180)
    p.add_argument("--spp", type=int, default=1024)
    args = p.parse_args()
    if args.plan and args.leaf_normals:
        p.error("--leaf-normals applies to --run or --grade")
    steps = route(args.scene)
    base = args.out
    reference = args.reference or base/"reference"
    if not args.grade:
        base.mkdir(parents=True, exist_ok=False)
        for name, data in (("live", steps), ("reference", [steps[i] for i in CHECK])):
            (base/f"{name}.json").write_text(json.dumps(data, allow_nan=False), encoding="utf8")
    if args.plan:
        return
    if args.run:
        common = [args.run.resolve(), args.scene, "--elder", ELDER, "--width", str(args.width),
                  "--height", str(args.height), "--validate", "--micromap", "auto", "--depth", "12",
                  "--exposure", "1.65", "--reinhard"]
        if args.adapter:
            common += ["--adapter", args.adapter]
        if args.leaf_normals:
            common += ["--leaf-normals", args.leaf_normals]
        subprocess.run(common + ["--sequence", base/"live", "--route", base/"live.json",
                       "--record", "analysis", "--temporal", "--seed", "1", "--samples", "1",
                       "--nee", "16", "--bounce-nee", "8", "--coverage", "4"], check=True)
        if not args.reference:
            subprocess.run(common + ["--sequence", reference, "--route", base/"reference.json",
                           "--record", "reference", "--seed", "230000", "--samples", str(args.spp),
                           "--batch", "8"], check=True)
    other = Film(args.also, "Reference") if args.also else None
    live = Film(base/"live", "Analysis")
    leaf_profile(live.report, args.leaf_normals)
    result = grade(live, Film(reference, "Reference"), steps, other, args.scene)
    suffix = "-pooled" if other else ("-" + reference.name if args.reference else "")
    dest = base/f"scores{suffix}.json"
    dest.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf8")
    print(dest)
    for key, m in result["moving"].items():
        if m["pixels"]:
            print(f'{key:<26} {m["absolute"]:7.2%} on {m["pixels"]:,} observations')
    for row in result["observations"]:
        if row["frame"] in (REST, REST+1, REST+4, REST+8, REST+12):
            print(f'Rest +{row["frame"]-REST}: {row["interior"]["absolute"]:.2%} interior error')


if __name__ == "__main__":
    main()
