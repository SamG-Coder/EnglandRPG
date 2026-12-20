"""Prepare and check independent light-source experiments in the two-panel studio.

    python -B tools/studio/check_sources.py prepare ROOT --exe out/EnglandRPG.exe
    python -B tools/studio/check_sources.py verify ROOT --out ROOT/sources.json

Append --panels to either command to select the separate rapid key/fill
experiment. Use prepare ROOT --depths for the four routes checked by
check_fire_bounce.py. Prepare writes fresh routes and prints the native commands.
It never launches the renderer. Verify reads reports, linear films and
retained DLSS images. Pass verify ROOT --live NAME to check another live
sequence under ROOT recorded against the same route and references.
"""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess

import numpy as np

from check_dynamics import movie, report, require, target
from check_fire_bounce import DEPTHS, SIZE, STEP, camera_axes

OFF, KEY, FILL, BOTH = (0, 0), (1, 0), (0, 1), (1, 1)
EMBER_BLACK = (150, 151, 152, 168)
EMBER_KEYS = [0, 1, 3, 7, 14, 29, 59, 89, 119, 149, 150, 151, 152, 153, 154, 156,
              160, 167, 168, 169, 170, 172, 176, 183, 198]
PANEL_KEYS = [0, 1, 7, 29, 30, 31, 37, 59, 60, 61, 67, *range(89, 116), 121, 143]
Y = np.array([.2126, .7152, .0722], dtype="f4")


@dataclass(frozen=True)
class Job:
    route: list
    exposure: float = 2.3
    samples: int = 1
    retain: list | None = None
    size: tuple = (1600, 900)
    seed: int = 46201
    depth: int = 10


def step(lamps, fire=0, *, prop=0, light=0, shutter=0, cut=False):
    return dict(time=dict(light=light, rigid=shutter, wind=1.5), lamps=list(lamps),
                fire_power=fire, prop=prop, cut=cut, eye=None, aim=None, fov=None)


def plans(panels, depths=False):
    if depths:
        return {f"labFlameDepth{d}": Job([STEP], samples=2048, size=SIZE, seed=20501, depth=d)
                for d in DEPTHS}
    if panels:
        # Independent one-frame dropouts with the other source still lit,
        # direct swaps and transitions through black. No cuts at switches.
        burst = [FILL, BOTH, KEY, BOTH]*3 + [KEY, FILL]*3 + [OFF, KEY, OFF, FILL, OFF, BOTH]
        states = [KEY]*30 + [FILL]*30 + [BOTH]*30 + burst + [BOTH]*30
        ref = [step(lamps, cut=k == 0) for k, lamps in enumerate((KEY, FILL, BOTH, OFF))]
        live = [step(lamps, cut=k == 0) for k, lamps in enumerate(states)]
        return {"labPanelsRef": Job(ref, samples=1024),
                "labPanelsA": Job(live, retain=PANEL_KEYS, seed=1)}
    ref = [step(BOTH, 1, cut=True), step(KEY), step(FILL), step(OFF, 1),
           step(KEY, shutter=1), step(BOTH, 1, prop=1, light=1),
           step(OFF, 1, prop=1), step(BOTH), step(OFF)]
    live = [step(OFF, int(k not in EMBER_BLACK), cut=k == 0) for k in range(199)]
    return {"labRefFire": Job(ref, samples=2048, size=SIZE),
            "labEmbersRef": Job(live[:1], 8.7, 4096),
            "labEmbersA": Job(live, 8.7, retain=EMBER_KEYS, seed=1)}


def prepare(args):
    jobs = plans(args.panels, args.depths)
    args.root.mkdir(parents=True, exist_ok=True)
    for name in jobs:
        for f in (args.root/name, args.root/(name + "-route.json")):
            require(not f.exists(), f"{f} exists, use a fresh output location")
    for name, job in jobs.items():
        path = args.root/(name + "-route.json")
        with path.open("x", encoding="utf8") as f:
            json.dump(job.route, f, allow_nan=False)
        w, h = job.size
        cmd = [args.exe, args.scene, "--route", path, "--sequence", args.root/name,
               "--width", w, "--height", h, "--depth", job.depth, "--nee", 2, "--bounce-nee", 1,
               "--filmic", "--exposure", job.exposure, "--seed", job.seed]
        if job.retain:
            cmd += ["--record", "movie", "--temporal", "--dlss", "quality",
                    "--keyframes", ",".join(map(str, job.retain))]
        else:
            cmd += ["--record", "reference", "--samples", job.samples, "--batch", 8]
        print(subprocess.list2cmdline(list(map(str, cmd))))


def check_report(root, name, job, path, scene, route_name):
    h = report(root/name)
    archived = json.loads((root/(route_name + "-route.json")).read_bytes())
    require(archived == job.route and len(h["frames"]) == len(job.route), f"{name} route")
    require(Path(h["scene"]).resolve() == path.resolve()
            and all(h["as"][k] == scene[k] for k in ("vertices", "triangles")), f"{name} scene")
    live = job.retain is not None
    w, height = job.size
    expected = dict(version=1, width=w, height=height, primary_nee=2, bounce_nee=1, display=0,
                    temporal=live, samples=job.samples, seed=job.seed, curve="filmic", portal=True,
                    depth=job.depth, power=1., filter=False, coverage=0, warmup=0,
                    mode="Movie" if live else "Reference",
                    reconstruction="DLSS 4.5 Quality" if live else "Offline reference")
    for key, value in expected.items():
        require(h[key] == value, f"{name} expected {key}={value}")
    require(abs(h["exposure"]-job.exposure) < 1.e-5 and h.get("keyframes") == job.retain,
            f"{name} exposure or retained frames")
    if not live:
        require(h["render_size"] == list(job.size), f"{name} reference raster")
    axes = camera_axes(scene)
    for k, (frame, pose) in enumerate(zip(h["frames"], job.route)):
        want = dict(pose, time=dict(pose["time"], camera=0.), gain=None)
        require(frame["step"] == want and
                np.allclose(np.asarray(frame["axes"])[:, :3], axes, atol=2.e-6, rtol=0.),
                f"{name} pose {k}")
        for lamp, power in zip(("light", "fill"), pose["lamps"]):
            panel = np.array(scene[lamp], dtype=float)
            if lamp == "light":
                panel[0] += pose["time"]["light"] * np.asarray(scene["track"]["light_delta"])
            panel[3] *= power
            require(np.allclose(np.asarray(frame[lamp])[:, :3], panel, atol=2.e-6, rtol=1.e-6),
                    f"{name} panel {lamp} at {k}")
        if not live:
            n = w * height * job.samples
            require(n <= frame["rays"][0] <= n*job.depth, f"{name} traced paths at {k}")
    return h


def film(folder, job, k):
    path = folder/f"{k:05d}.bin"
    w, h = job.size
    require(path.stat().st_size == w*h*16, f"{path} expected RGBA32F")
    f = np.memmap(path, "<f4", "r", shape=(h, w, 4))
    require(np.isfinite(f).all() and f.min() >= 0., f"{path} invalid radiance")
    # The fourth channel is the second moment of linear luminance.
    square = (f[:, :, :3] @ Y).astype(float)**2
    require(np.all(f[:, :, 3] >= .9995*square) and
            np.all(f[:, :, 3] <= 1.0005*job.samples*square), f"{path} invalid second moments")
    return f[:, :, :3]


def additivity(actual, sources):
    # Compare both integrated RGB and 20 x 15 tile means. Summing the
    # magnitudes of tile errors keeps opposite local errors from cancelling.
    expected = sum(s.astype(float) for s in sources)
    mean = expected.mean(axis=(0, 1))
    require(mean.min() > 0., "missing input energy")
    diff = actual - expected
    h, w, _ = diff.shape
    tiles = diff.reshape(15, h//15, 20, w//20, 3).mean(axis=(1, 3))
    rgb = diff.mean(axis=(0, 1)) / mean
    local = np.abs(tiles).mean(axis=(0, 1)) / mean
    require(np.abs(rgb).max() < .01 and local.max() < .02,
            f"source sum outside fixture tolerances, RGB {rgb}, local {local}")
    return dict(relative_y=float(diff.mean(axis=(0, 1)) @ Y / (mean @ Y)),
                relative_rgb=rgb.tolist(), relative_tile_mae=local.tolist())


def linear_checks(folder, job, panels):
    films = [film(folder, job, k) for k in range(len(job.route))]
    dark = {3} if panels else {4, 8}
    for k, f in enumerate(films):
        require(bool(f.any()) == (k not in dark), f"{folder} unexpected energy at {k}")
    out = {"mean_y": [float((f @ Y).mean(dtype=float)) for f in films],
           "black_frames": sorted(dark)}
    if panels:
        out["panels"] = additivity(films[2], films[:2])
    else:
        out["all"] = additivity(films[0], films[1:4])
        out["panels"] = additivity(films[7], films[1:3])
        out["panels_plus_fire"] = additivity(films[0], [films[7], films[3]])
    for key, value in out.items():
        if isinstance(value, dict):
            print(f"{key:18s} linear Y error {value['relative_y']:+.5%}"
                  f"  worst channel tile MAE {max(value['relative_tile_mae']):.4%}")
    print("Zero linear energy at", sorted(dark))
    return out


def state(step):
    return (*step["lamps"], step["fire_power"])


def tile_errors(error):
    # Coherent flashes can be missed by a global average. Report signed
    # mean Y error over 20x20 display pixels, with the top-left coordinate.
    h, w = error.shape
    means = error.reshape(h//20, 20, w//20, 20).mean(axis=(1, 3))
    y, x = np.unravel_index(np.argmax(np.abs(means)), means.shape)
    return dict(x=int(20*x), y=int(20*y), bias=float(means[y, x]),
                p99_abs=float(np.percentile(np.abs(means), 99)))


def live_checks(root, name, job, goals):
    rows = {}
    dark = (0, 0, 0)
    for k in job.retain:
        key = state(job.route[k])
        old = state(job.route[max(k-1, 0)])
        image = movie(root/name, k)
        goal = goals[key]
        require(image.shape == goal.shape, f"{name} raster at {k}")
        delta = image-goal
        error = delta @ Y
        row = dict(rgb_mae=float(np.abs(delta).mean()), bias=float(delta.mean()),
                   peak=int(image.max()), sources=key, tile=tile_errors(error))
        require((row["peak"] == 0) == (key == dark), f"{name} unexpected light at {k}")
        if key != old:
            # Signed projection measures the fraction of the old contrast
            # remaining on the first switched frame, in displayed code values.
            contrast = (goals[old]-goal) @ Y
            mask = np.abs(contrast) > 20.
            d = contrast[mask].astype(float)
            e = error[mask].astype(float)
            require(d.size > 0, f"{name} no reference contrast at {k}")
            row.update(changed=int(d.size), changed_mae=float(np.abs(e).mean()),
                       previous_fraction=float((e @ d)/(d @ d)))
            require(np.abs(e).mean() < .5*np.abs(d).mean(), f"{name} slow response at {k}")
            print(f"{k:3d} {key}  RGB MAE {row['rgb_mae']:.3f}  "
                  f"previous {row['previous_fraction']:+.2%}")
        rows[k] = row
    k = max(rows, key=lambda i: abs(rows[i]["tile"]["bias"]))
    worst = rows[k]["tile"]
    print(f"Worst 20x20 tile at frame {k}, x={worst['x']} y={worst['y']}, "
          f"display Y bias {worst['bias']:+.3f}")
    return rows


def verify(args):
    jobs = plans(args.panels)
    name = "labPanelsA" if args.panels else "labEmbersA"
    ref = "labPanelsRef" if args.panels else "labEmbersRef"
    linear = ref if args.panels else "labRefFire"
    path = Path(report(args.root/ref)["scene"])
    scene = json.loads(path.read_bytes())
    live = args.live or name
    headers = {n: check_report(args.root, live if n == name else n, j, path, scene, n)
               for n, j in jobs.items()}
    data = {"replay": live, "linear": linear_checks(args.root/linear, jobs[linear], args.panels)}
    if linear != ref:
        film(args.root/ref, jobs[ref], 0)
    goals = {state(s): target(args.root/ref, k, headers[ref]["exposure"])
             for k, s in enumerate(jobs[ref].route)}
    if not args.panels:
        goals[(0, 0, 0)] = np.zeros_like(goals[(0, 0, 1)])
    data["live"] = live_checks(args.root, live, jobs[name], goals)
    if args.out:
        with args.out.open("x", encoding="utf8") as out:
            json.dump(data, out, indent=2, allow_nan=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    plan = sub.add_parser("prepare")
    plan.add_argument("--exe", type=Path, default=Path("out/EnglandRPG.exe"))
    plan.add_argument("--scene", type=Path, default=Path("out/studio/room.json"))
    check = sub.add_parser("verify")
    check.add_argument("--out", type=Path)
    check.add_argument("--live", help="alternative sequence name using the original route")
    for p in (plan, check):
        p.add_argument("root", type=Path)
        choice = p.add_mutually_exclusive_group()
        choice.add_argument("--panels", action="store_true", help="select rapid panel experiments only")
        if p is plan:
            choice.add_argument("--depths", action="store_true", help="select the fire bounce runs only")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args)
    else:
        verify(args)


if __name__ == "__main__":
    main()
