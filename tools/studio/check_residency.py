"""Check a resident replay against the same scene with MeshMerge or a device cache.

Compare every retained pixel exactly. Optionally pair two separate Timing
replays of the same route. All inputs are replay directories containing
report.json. A mismatch prints diagnostics and returns a nonzero exit code.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image


def require(condition, message):
    if not condition:
        raise ValueError(message)


def report(root):
    data = json.loads((root / "report.json").read_bytes())
    require(data["version"] == 1 and data["frames"], f"invalid replay in {root}")
    required = {"device", "driver_raw", "samples", "seed", "depth", "primary_nee",
                "bounce_nee", "coverage", "temporal", "reconstruction", "display",
                "curve", "exposure", "power", "warmup", "sky_coverage", "filter",
                "portal", "rebuild", "leaf_normals", "ray_totals_for_captured_frames"}
    require(required <= data.keys(), f"missing replay controls in {root}")
    if data["samples"] == 1:
        # Earlier one-sample replay reports omit the batch setting.
        data.setdefault("batch", 1)
    for key in ("scene", "elder", "plantings", "mesh_stream"):
        if data[key] is not None:
            data[key] = str(Path(data[key]).resolve())
    # Fixed meshes that follow each other can share one structure.
    kept = data["as"]["blas_count"] + data["as"].get("joined_meshes", 0)
    require(len(data["parts"]) == kept, f"missing parts in {root}")
    for size in ((data["width"], data["height"]), data["render_size"]):
        require(len(size) == 2 and all(type(v) is int and v > 0 for v in size)
                and math.prod(size) <= 16_777_216, f"invalid film dimensions in {root}")
    require(data["samples"] > 0 and data["warmup"] >= 0 and data.get("batch", 1) > 0,
            f"invalid sampling schedule in {root}")
    require(data["ray_order"] == ["path", "shadow", "reflection_guide", "coverage"],
            f"unknown ray layout in {root}")
    totals = [0] * len(data["ray_order"])
    for i, frame in enumerate(data["frames"]):
        counts = frame["rays"]
        if counts is not None:
            require(len(counts) == len(totals) and all(type(v) is int and v >= 0 for v in counts),
                    f"invalid ray counters in {root} at frame {i}")
            totals = [total + count for total, count in zip(totals, counts)]
    require(totals == data["ray_totals_for_captured_frames"], f"wrong ray totals in {root}")
    return data


def same(a, b, skip, label):
    for key in sorted((a.keys() | b.keys()) - skip):
        require(key in a and key in b and a[key] == b[key], f"{label} differs at {key}")


def matched(a, b, *, across_modes=False):
    # Reject differences in future rendering controls unless explicitly identified
    # as diagnostics. A separate timing run need not retain any image or ray data.
    skip = {"as", "memory", "setup_ms", "elapsed_ms_including_io", "stats", "frames",
            "ray_totals_for_captured_frames"}
    if across_modes:
        skip |= {"mode", "keyframes", "validation", "vertex_cache", "filter_order"}
    else:
        skip |= {"mesh_stream", "mesh_cache_mib", "vertex_cache"}
    same(a, b, skip, "replay")
    same(a["as"], b["as"], {"upload_ms", "blas_ms", "tlas_ms", "stream_prefix",
                           "live_vertex_bytes", "wind_index_bytes"}, "geometry")
    require(len(a["frames"]) == len(b["frames"]), "different route lengths")
    skip = {"ms", "filter_ms", "rays"}
    for index, (x, y) in enumerate(zip(a["frames"], b["frames"])):
        for f in (x, y):
            require({"axes", "light", "updates", "step", "rays"} <= f.keys()
                    and "time" in f["step"] and "cut" in f["step"], f"incomplete frame {index}")
        same(x, y, skip, f"frame {index}")


def validate_storage(r, expect_fit=False):
    geometry, cache = r["as"], r["vertex_cache"]
    limit = r["mesh_cache_mib"] * (1 << 20)
    prefix, vertices = geometry["stream_prefix"], geometry["vertices"]
    fixed = geometry["previous_base"] if geometry["deforming_blas"] else vertices
    blocks = fixed // 1024
    require(0 <= prefix <= fixed <= vertices and
            geometry["live_vertex_bytes"] == 64 * max(1, vertices - prefix), "invalid vertex split")
    # Two runs of positions, each rounded up to 256 bytes.
    positions = geometry["position_bytes"]
    require(0 <= positions <= 32 * (vertices - fixed + 16) and positions % 512 == 0 and
            bool(positions) == bool(geometry["deforming_blas"]), "invalid moving positions")
    if cache is None:
        require(prefix == geometry["wind_index_bytes"] == 0, "split geometry without cache")
        if expect_fit:
            require(0 < limit and blocks * 65536 <= limit, "expected the whole prefix to fit")
        else:
            require(limit == 0, "cache bypassed, select a smaller limit or explicitly use --expect-fit")
        return
    require(not expect_fit and limit > 0, "unexpected device cache")
    slots = cache["slots"]
    require(cache["block_bytes"] == 65536 and cache["source_blocks"] == blocks
            and prefix == 1024 * blocks and cache["source_bytes"] == 64 * prefix,
            "incorrect static source extent")
    require(0 < slots < blocks and cache["device_cache_bytes"] == slots * 65536 == limit
            and cache["initial_blocks"] == cache["resident_blocks"] == slots,
            "wrong device cache capacity or fill")
    require(cache["address_table_bytes"] == blocks * 8 and cache["mapping_bytes"] == blocks * 4
            and cache["feedback_bytes"] == ((blocks + 31) // 32) * 4, "wrong table sizes")
    wind_bytes = geometry["wind_index_bytes"]
    require(0 <= wind_bytes <= geometry["triangles"] * 12 and wind_bytes % 12 == 0 and
            bool(wind_bytes) == bool(geometry["deforming_blas"]), "invalid wind index allocation")
    # Feedback is consumed at the beginning of the next submission. Offline
    # accumulation can submit multiple batches per output frame.
    frames = cache["feedback_frames"]
    batches, tail = divmod(frames + 1 - r["warmup"], len(r["frames"]))
    require(tail == 0 and 1 <= batches <= r["samples"], "invalid feedback frame count")
    if "batch" in r:
        require(r["batch"] > 0 and batches == math.ceil(r["samples"] / r["batch"]),
                "feedback count differs from the sampling schedule")
    uploads = cache["uploaded_blocks"]
    require(0 < cache["uploads_per_frame"] <= slots and
            0 < uploads == cache["evicted_blocks"] <= frames * cache["uploads_per_frame"]
            and cache["streamed_bytes"] == uploads * 65536,
            "no evictions or inconsistent device upload budget")
    require(uploads <= cache["missed_blocks"] <= cache["requested_blocks"] <= frames * blocks,
            "invalid demand counters")


def pair(a, b, args):
    matched(a, b)
    if args.repeat:
        require(a["mesh_stream"] == b["mesh_stream"] and a["mesh_cache_mib"] == b["mesh_cache_mib"],
                "repeat runs require identical storage settings")
        for r in (a, b):
            validate_storage(r, r["mesh_cache_mib"] > 0 and r["vertex_cache"] is None)
        return
    require(a["vertex_cache"] is None, "first replay must use resident vertices")
    require(b["mesh_cache_mib"] > 0 or a["mesh_stream"] != b["mesh_stream"],
            "no change in cache or mesh stream")
    validate_storage(a, args.baseline_fit)
    validate_storage(b, args.expect_fit)


def rays(a, b):
    # A change in transport may change both the ray counts and the pixels.
    # Report both, even when only one of the two checks fails.
    mismatches = [i for i, (x, y) in enumerate(zip(a["frames"], b["frames"]))
                  if x["rays"] != y["rays"]]
    totals = [r["ray_totals_for_captured_frames"] for r in (a, b)]
    return dict(exact=not mismatches and totals[0] == totals[1],
                captured_frames=sum(f["rays"] is not None for f in a["frames"]),
                differing_frames=len(mismatches), first_differences=mismatches[:10],
                totals=totals)


def memory(r):
    g, cache = r["as"], r["vertex_cache"]
    payload = g["live_vertex_bytes"] + g["position_bytes"] + g["wind_index_bytes"]
    return {
        "mesh_stream": r["mesh_stream"], "mesh_cache_mib": r["mesh_cache_mib"],
        "vertex_cache": cache,
        "live_vertex_bytes": g["live_vertex_bytes"],
        "position_bytes": g["position_bytes"],
        "wind_index_bytes": g["wind_index_bytes"],
        "resident_vertex_payload_bytes": payload + (cache["device_cache_bytes"] if cache else 0),
        # Buffer totals include host-visible allocations. Heap usage comes
        # from the driver and includes allocations beyond this payload.
        "allocator_and_driver": r["memory"],
    }


def record_difference(stats, x, y, frame):
    # Compare raw bits, including the second moment, encoded hit flags, guide
    # data and signed zeros. PNG compression and file metadata are irrelevant.
    bits = np.dtype(f"u{x.itemsize}")
    stats["channels"] += x.size
    changed = x.view(bits) != y.view(bits)
    count = int(changed.sum())
    if not count:
        return
    stats["changed_frames"] += 1
    if stats["changed_frames"] <= 12:
        stats.setdefault("first_differing_frames", []).append(frame)
    stats["changed_channels"] += count
    stats["changed_pixels"] += int(changed.any(axis=2).sum())
    if "first" not in stats:
        row, col, channel = map(int, np.unravel_index(changed.argmax(), x.shape))
        values = [v[row, col, channel].item() for v in (x, y)]
        stats["first"] = {
            "frame": frame, "x": col, "y": row, "channel": channel,
            "values": [v if math.isfinite(v) else str(v) for v in values],
            "bits": [int(v.view(bits)[row, col, channel]) for v in (x, y)],
        }
    with np.errstate(invalid="ignore"):
        delta = np.abs(x[changed].astype(np.float64) - y[changed].astype(np.float64))
    finite = delta[np.isfinite(delta)]
    stats["nonfinite_differences"] += count - len(finite)
    stats["max_abs_error"] = max(stats["max_abs_error"], float(finite.max(initial=0.0)))


def pixels(roots, r):
    mode, width, height = r["mode"], r["width"], r["height"]
    rw, rh = r["render_size"]
    n = len(r["frames"])
    kept = r.get("keyframes", list(range(n)))
    require(kept and kept == sorted(set(kept)) and 0 <= kept[0] <= kept[-1] < n,
            "invalid retained indices")
    require(mode in ("Movie", "Reference", "Analysis"), "primary pair must retain image data")
    video = mode == "Movie" and "keyframes" not in r
    ext = "png" if mode == "Movie" else "bin"
    expected = {"preview.rgba"} if video else {f"{k:05d}.{ext}" for k in kept}
    for root in roots:
        actual = {p.name for p in root.iterdir() if p.name == "preview.rgba" or
                  (p.stem.isdigit() and p.suffix in (".png", ".bin"))}
        require(actual == expected, f"missing or unexpected retained data in {root}")
    display = ("display", "u1", width, height)
    planes = [display] if mode == "Movie" else [("mean_and_moment", "<f4", rw, rh)]
    if mode == "Analysis":
        planes += [("filtered", "<f4", rw, rh), ("hits", "<u4", rw, rh),
                   ("guide", "<f4", rw, rh), display]
    result = {name: dict(channels=0, changed_channels=0, changed_pixels=0, changed_frames=0,
                         max_abs_error=0., nonfinite_differences=0) for name, *_ in planes}
    if video:
        size = n * width * height * 4
        paths = [root / "preview.rgba" for root in roots]
        require(all(p.stat().st_size == size for p in paths), "wrong preview.rgba length")
        with paths[0].open("rb") as a, paths[1].open("rb") as b:
            for k in kept:
                images = [np.frombuffer(f.read(width * height * 4), "u1").reshape(height, width, 4)
                          for f in (a, b)]
                record_difference(result["display"], *images, k)
    else:
        for k in kept:
            paths = [root / f"{k:05d}.{ext}" for root in roots]
            if ext == "png":
                images = []
                for path in paths:
                    with Image.open(path) as image:
                        require(image.format == "PNG" and image.mode == "RGBA" and
                                image.size == (width, height) and image.n_frames == 1,
                                f"unexpected RGBA8 image {path}")
                        images.append(np.asarray(image))
                record_difference(result["display"], *images, k)
            else:
                size = sum(4 * w * h * np.dtype(dtype).itemsize for _, dtype, w, h in planes)
                require(all(p.stat().st_size == size for p in paths), f"wrong film length at {k}")
                with paths[0].open("rb") as a, paths[1].open("rb") as b:
                    for name, dtype, w, h in planes:
                        images = [np.fromfile(f, dtype, 4 * w * h).reshape(h, w, 4) for f in (a, b)]
                        record_difference(result[name], *images, k)
    return dict(retained_frames=len(kept), planes=result,
                exact=all(v["changed_channels"] == 0 for v in result.values()))


def timing(a, b):
    result = {}
    for name in ("gpu_total", "host_including_wait", "update", "trace", "reconstruct", "display"):
        i = a["stage_order"].index(name)
        x, y = (np.array([frame["ms"][i] for frame in r["frames"]]) for r in (a, b))
        require(np.isfinite([x, y]).all() and min(x.min(), y.min()) >= 0, "invalid timing")
        result[name] = {}
        for label, values in (("baseline", x), ("candidate", y), ("paired_delta", y - x)):
            p50, p95 = np.percentile(values, [50, 95], method="inverted_cdf")
            result[name][label] = dict(mean=float(values.mean()), p50=float(p50), p95=float(p95))
    return result


def check(args):
    roots = (args.baseline, args.candidate)
    require(roots[0].resolve() != roots[1].resolve(), "two distinct replay directories required")
    a, b = map(report, roots)
    pair(a, b, args)
    result = {
        "scene": a["scene"], "plantings": a["plantings"], "mode": a["mode"],
        "repeat_control": args.repeat,
        "frames": len(a["frames"]), "device": a["device"], "validation": a["validation"],
        "geometry": {k: a["as"][k] for k in ("vertices", "triangles", "placed_triangles",
                                             "blas_count", "instance_count", "deforming_blas")},
        "pixels": pixels(roots, a), "rays": rays(a, b),
        "baseline": memory(a), "candidate": memory(b),
    }
    if args.timing:
        require(args.timing[0].resolve() != args.timing[1].resolve(), "duplicate timing directory")
        x, y = map(report, args.timing)
        require(x["mode"] == y["mode"] == "Timing", "expected two Timing replays")
        pair(x, y, args)
        matched(a, x, across_modes=True)
        matched(b, y, across_modes=True)
        result["timing_validation"] = x["validation"]
        result["timing_ms"] = timing(x, y)
        result["timing_rays"] = rays(x, y)
    result["exact"] = all(result[k]["exact"] for k in ("pixels", "rays", "timing_rays")
                          if k in result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    fit = parser.add_mutually_exclusive_group()
    fit.add_argument("--expect-fit", action="store_true",
                     help="verify the requested candidate cache was bypassed because all blocks fit")
    fit.add_argument("--baseline-fit", action="store_true",
                     help="compare an explicitly bypassed full-fit baseline with an active cache")
    fit.add_argument("--repeat", action="store_true",
                     help="check two independent runs of the same storage configuration")
    parser.add_argument("--timing", nargs=2, type=Path, metavar=("BASELINE", "CANDIDATE"))
    parser.add_argument("--out", type=Path, help="also write JSON to a new file")
    args = parser.parse_args()
    try:
        result = check(args)
        output = json.dumps(result, indent=2, allow_nan=False)
        if args.out:
            with args.out.open("x", encoding="utf8") as stream:
                stream.write(output + "\n")
        print(output)
        return 0 if result["exact"] else 1
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
