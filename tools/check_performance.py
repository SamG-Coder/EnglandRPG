"""Measure three timing replays and count rays in a fourth matched run.

Use a new directory per build, route and profile. Put extra renderer options
after --. Recompute any saved set offline with --grade DIRECTORY.
"""
import argparse
from hashlib import file_digest, sha256
import json
from math import isclose, isfinite
from pathlib import Path
import subprocess
import sys

TIMINGS = ("timing-1", "timing-2", "timing-3")
CAPTURES = (*TIMINGS, "counters")
GPU = ("update", "trace", "reconstruct", "display")
STAGES = (*GPU, "gpu_total", "host_including_wait", "extract", "submit",
          "fence_wait", "host_excluding_fence", "record_and_other")
RAYS = ("path", "shadow", "reflection_guide", "coverage")
FILTERS = ("transmission", "reproject", "atrous_1", "atrous_2", "atrous_4",
           "coverage", "support", "glass_aa")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def save(path, record):
    with path.open("x", encoding="utf8") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
        stream.write("\n")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def capture(args, extra):
    require(args.scene and args.out and args.exe, "provide SCENE OUT --exe EXE")
    blocked = {"--record", "--sequence", "--output", "--view", "--smoke-frames", "--help",
               "--validate", "--legacy", "--temporal", "--width", "--height", "--frames",
               "--warmup", "--route", "--elder", "--micromap", "--filter"}
    require(not blocked.intersection(extra), "conflicting renderer options after --")
    scene = args.scene
    inputs = [args.exe, scene]
    if scene.suffix != ".treegen":
        inputs.append(scene.with_suffix(".bin"))
        if load(scene).get("maps"):
            inputs.append(scene.with_suffix(".maps"))
    count = args.frames
    if args.route is not None:
        inputs.append(args.route)
        steps = load(args.route)
        require(isinstance(steps, list) and (count is None or count == len(steps)),
                "route must be an array matching any explicit frame count")
        count = len(steps)
    if count is None:
        count = 600
    require(1 <= count <= 65536 and args.width > 0 and args.height > 0 and
            args.width * args.height >= 4 and args.warmup >= 0, "invalid dimensions or frame counts")
    command = [str(args.exe.resolve()), str(scene), "--width", str(args.width),
               "--height", str(args.height), "--warmup", str(args.warmup), "--frames", str(count)]
    if not args.raw:
        command.append("--temporal")
    if args.route:
        command.extend(["--route", str(args.route)])
    if args.elder:
        command.extend(["--elder", str(args.elder)])
        inputs.append(args.elder)
    if args.micromap is not None:
        command.extend(["--micromap", str(args.micromap)])
    command.extend(extra)

    def hashes():
        return {str(p): digest(p) for p in inputs}

    files = hashes()
    expected = dict(scene=str(scene), elder=str(args.elder) if args.elder else None,
                    width=args.width, height=args.height, warmup=args.warmup, temporal=not args.raw)
    manifest = dict(cwd=str(Path.cwd()), exe_sha256=files[str(args.exe)], files_sha256=files,
                    expected=expected, frames=count, micromap=args.micromap, captures={})
    args.out.mkdir(parents=True, exist_ok=False)
    for name in CAPTURES:
        mode = "timing" if name in TIMINGS else "counters"
        output = args.out / name
        argv = command + ["--record", mode, "--sequence", str(output)]
        print(f"Recording {name}", file=sys.stderr, flush=True)
        subprocess.run(argv, check=True, stdout=sys.stderr if name in TIMINGS else subprocess.DEVNULL)
        require(hashes() == files, f"input or binary changed during {name}")
        manifest["captures"][name] = dict(argv=argv, sha256=digest(output / "report.json"))
    save(args.out / "manifest.json", manifest)


def parameters(report):
    # Include any new renderer settings by default. Build durations vary independently.
    variable = {"mode", "stats", "memory", "setup_ms", "elapsed_ms_including_io",
                "frames", "ray_totals_for_captured_frames", "filter_order"}
    fixed = {k: v for k, v in report.items() if k not in variable}
    fixed["as"] = {k: v for k, v in report["as"].items() if not k.endswith("_ms")}
    return fixed


def counts(row, n):
    return isinstance(row, list) and len(row) == n and all(type(x) is int and x >= 0 for x in row)


def verify(name, report, control):
    counter = name == "counters"
    profiled = "filter_order" in report
    if profiled:
        require(counter and report["temporal"] and tuple(report["filter_order"]) == FILTERS,
                f"{name} unexpected filter stages")
    require(report["mode"] == ("Counters" if counter else "Timing"), f"{name} wrong mode")
    fixed, other = parameters(control), parameters(report)
    if fixed != other:
        keys = [k for k in fixed.keys() | other.keys() if fixed.get(k) != other.get(k)]
        raise ValueError(f"{name} mismatched settings {keys}")
    require(len(report["frames"]) == len(control["frames"]), f"{name} wrong frame count")
    totals = [0] * len(RAYS)
    for i, (frame, ref) in enumerate(zip(report["frames"], control["frames"])):
        label = f"{name} frame {i}"
        for key in ("axes", "light", "step", "updates"):
            require(frame[key] == ref[key], f"{label} mismatched {key}")
        require(counts(frame["updates"], 2), f"{label} bad update counts")
        ms = frame["ms"]
        require(len(ms) == len(STAGES) and all(isfinite(t) and t >= 0 for t in ms) and
                isclose(sum(ms[:4]), ms[4], abs_tol=1e-8) and ms[4] > 0 and
                isclose(ms[8] + ms[9], ms[5], abs_tol=1e-8),
                f"{label} inconsistent stage times")
        require(("filter_ms" in frame) == profiled, f"{label} missing or extra filter data")
        if profiled:
            costs = frame["filter_ms"]
            require(len(costs) == len(FILTERS) and all(isfinite(x) and x >= 0 for x in costs)
                    and isclose(sum(costs), ms[2], abs_tol=1e-8)
                    and (report["coverage"] or not any(costs[5:])),
                    f"{label} inconsistent filter times")
        if counter or i == len(report["frames"]) - 1:
            rays = frame["rays"]
            require(counts(rays, len(RAYS)) and rays == ref["rays"], f"{label} ray disagreement")
            totals = [a+b for a, b in zip(totals, rays)]
        else:
            require(frame["rays"] is None, f"{label} unexpected readback")
    require(totals == report["ray_totals_for_captured_frames"], f"{name} ray totals disagree")


def stats(values):
    values = sorted(values)
    n = len(values)
    # Nearest ranks agree with the renderer. Pool frame values, never percentiles.
    ranks = {f"p{p}": values[(n*p-1)//100] for p in (50, 95, 99)}
    return dict(mean=sum(values)/n, **ranks, max=values[-1])


def timing(frames):
    cols = dict(zip(STAGES, zip(*(f["ms"] for f in frames))))
    misses = {key: {str(t): sum(x > t for x in cols[key]) for t in (16.7, 33.3)}
              for key in ("gpu_total", "host_including_wait")}
    return dict(frames=len(frames), ms={k: stats(v) for k, v in cols.items()}, missed=misses)


def storage(report):
    mem = report["memory"]
    heaps = []
    for heap in mem["driver_device_local_bytes"]:
        budget, usage = heap["budget"], heap["usage"]
        remaining = budget - usage
        heaps.append(dict(budget=budget, usage=usage, available=remaining,
                          headroom=remaining/budget if budget > 0 else None))
    return dict(buffer_bytes=mem["buffer_bytes"], peak_buffer_bytes=mem["peak_buffer_bytes"],
                driver_device_local_bytes=heaps)


def grade(root):
    meta = load(root / "manifest.json")
    reports = {}
    for name in CAPTURES:
        source = root / name / "report.json"
        entry = meta["captures"][name]
        argv = entry["argv"]
        mode = "timing" if name in TIMINGS else "counters"
        require(argv[:-4] == meta["captures"]["counters"]["argv"][:-4] and
                argv[-4:-1] == ["--record", mode, "--sequence"], f"{name} command mismatch")
        require(digest(source) == entry["sha256"], f"{name} report changed")
        reports[name] = load(source)
    control = reports["counters"]
    profile = parameters(control)
    frames = control["frames"]
    require(len(frames) == meta["frames"] > 0, "unexpected replay length")
    require(control["version"] == 1 and not control["validation"] and not control["filter"]
            and tuple(control["stage_order"]) == STAGES and tuple(control["ray_order"]) == RAYS
            and control["update_order"] == ["blas", "tlas"], "unexpected rendering or record format")
    for key, value in meta["expected"].items():
        require(profile[key] == value, f"unexpected {key}")
    if meta["micromap"] is not None:
        require(profile["as"].get("opacity_level", 0) == meta["micromap"], "micromap level mismatch")
    for name, report in reports.items():
        verify(name, report, control)

    runs = {}
    for name in TIMINGS:
        r = reports[name]
        setup = {k: v for k, v in r["as"].items() if k.endswith("_ms")}
        runs[name] = dict(**timing(r["frames"]), memory=storage(r), setup_ms=r["setup_ms"],
                          initial_gpu_ms=setup)
    pooled = timing([f for name in TIMINGS for f in reports[name]["frames"]])
    mem = [run["memory"] for run in runs.values()]
    require(len({len(m["driver_device_local_bytes"]) for m in mem}) == 1,
            "reported device-local heap count changed")
    reserves = [h["headroom"] for m in mem for h in m["driver_device_local_bytes"]]
    pooled["max_peak_buffer_bytes"] = max(m["peak_buffer_bytes"] for m in mem)
    pooled["min_driver_headroom"] = min(reserves) if reserves and None not in reserves else None

    pixels = profile["width"] * profile["height"]
    rays = {key: stats(f["rays"][i]/pixels for f in frames) for i, key in enumerate(RAYS)}
    rays["total"] = stats(sum(f["rays"])/pixels for f in frames)
    ops = dict(zip(control["update_order"], map(sum, zip(*(f["updates"] for f in frames)))))
    poses = [[f["axes"], f["light"], f["step"]] for f in frames]
    pose_hash = sha256(json.dumps(poses, sort_keys=True, allow_nan=False).encode()).hexdigest()
    result = dict(manifest=meta, settings=profile, pose_sha256=pose_hash,
                  moving_camera=any(f["axes"] != frames[0]["axes"] for f in frames),
                  operation="rebuild" if profile["rebuild"] else "refit",
                  operations_per_route=ops, rays_per_pixel=rays, runs=runs, pooled=pooled)
    if "filter_order" in control:
        result["instrumented_filter_ms"] = {
            key: stats(f["filter_ms"][i] for f in frames) for i, key in enumerate(FILTERS)}
    return result


def display(data):
    s, c = data["settings"], data["manifest"]
    print(f"{s['device']} driver {s['driver_raw']}, {s['width']}x{s['height']}, "
          f"{'temporal' if s['temporal'] else 'raw'}, {s['samples']} camera sample(s)/px, "
          f"opacity level {s['as'].get('opacity_level', 0)}, "
          f"{s['warmup']} warm + 3 x {c['frames']} timed frames")
    if tree := s.get("tree_sampling"):
        print(f"Tree continuations per camera hit  bark {tree['bark_branches']}  "
              f"leaf {tree['leaf_branches']}")
    print("               GPU ms p50/p95/p99     stage p95 ms AS/trace/filter/display"
          "   host/wait p95    misses >16.7/>33.3")
    for name, run in (*data["runs"].items(), ("pooled", data["pooled"])):
        ms, miss = run["ms"], run["missed"]["gpu_total"]
        gpu = "/".join(f"{ms['gpu_total'][k]:6.2f}" for k in ("p50", "p95", "p99"))
        stages = "/".join(f"{ms[k]['p95']:6.2f}" for k in GPU)
        print(f"{name:11} {gpu}        {stages}        {ms['host_including_wait']['p95']:6.2f}/"
              f"{ms['fence_wait']['p95']:6.2f}    {miss['16.7']:5}/{miss['33.3']:5}")
    print("Mean queries/px   " + "  ".join(f"{k} {v['mean']:.3f}" for k, v in data['rays_per_pixel'].items()))
    reserve = data["pooled"]["min_driver_headroom"]
    minimum = "unavailable" if reserve is None else f"{reserve:.2%}"
    counts = data["operations_per_route"]
    print(f"Per route {data['operation']} {counts['blas']} BLAS and {counts['tlas']} TLAS, "
          f"peak buffers {data['pooled']['max_peak_buffer_bytes']/2**20:.1f} MiB, "
          f"minimum end-of-run driver headroom {minimum}")


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("scene", type=Path, nargs="?")
    cli.add_argument("out", type=Path, nargs="?")
    cli.add_argument("--exe", type=Path)
    cli.add_argument("--grade", type=Path, help="read and check a saved capture directory")
    cli.add_argument("--width", type=int, default=1920)
    cli.add_argument("--height", type=int, default=1080)
    cli.add_argument("--warmup", type=int, default=60)
    cli.add_argument("--frames", type=int, help="defaults to the route length or 600")
    cli.add_argument("--route", type=Path)
    cli.add_argument("--elder", type=Path)
    cli.add_argument("--micromap", type=int, choices=range(7))
    cli.add_argument("--json", action="store_true", help="print JSON instead of the table")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--raw", action="store_true", help="no temporal buffers or reconstruction")
    mode.add_argument("--temporal", action="store_true", help="enable temporal reconstruction (default)")
    argv = sys.argv[1:]
    end = argv.index("--") if "--" in argv else len(argv)
    args = cli.parse_args(argv[:end])
    try:
        if args.grade:
            require(not args.scene and not args.out and all(
                flag in ("--grade", "--json") or flag.startswith("--grade=")
                for flag in argv if flag.startswith("--")), "use --grade DIRECTORY by itself")
            data = grade(args.grade)
        else:
            capture(args, argv[end+1:])
            data = grade(args.out)
            save(args.out / "summary.json", data)
    except (ValueError, OSError, KeyError, IndexError, TypeError, subprocess.CalledProcessError) as err:
        cli.error(str(err))
    if args.json:
        print(json.dumps(data, allow_nan=False))
    else:
        display(data)


if __name__ == "__main__":
    main()
