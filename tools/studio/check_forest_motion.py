"""Compare native foliage visibility trials against held and moving controls.

    python tools/studio/check_forest_motion.py thorn CONTROL REF_A REF_B FOUR EIGHT

Run forest_motion.py for capture commands. The first movie must disable the
supplement. Supply one or more candidate movies after two independent,
unfiltered reference captures. Run from the renderer's working directory.

The high-sample films include all scene geometry and lighting. The CPU
projection supplies separate masks and selects the two movement intervals.
All errors are in 8-bit filmic display luma. Correcting for the two splits'
estimated noise after tone mapping is a first-order approximation. A lower
held fluctuation alone cannot show that moving leaves remain sharp.
"""
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

import numpy as np

from forest_motion import CASES, HALF, HEIGHT, SKIP, WIDTH, coverage, read, require, write
from forest_views import PLANT_LIMIT, planting_rows
from check_forest_shadow import same_payload

Y = np.array([.2126, .7152, .0722])
TILE = 48


def match_stock(reports):
    """Allow equivalent embedded and appended stock. Preserve prototype order."""
    seen = set()
    base, scene = None, None
    for r in reports:
        path = Path(r["scene"])
        key = (path, r.get("plantings"), r.get("mesh_stream"))
        if key in seen:
            continue
        seen.add(key)
        doc = read(path)
        plants = doc["site"]["plants"]
        if r.get("plantings") is not None:
            more = planting_rows(Path(r["plantings"]))
            require({p["species"] for p in more} <= {p["species"] for p in plants},
                    "sidecar introduces a species")
            require(len(plants)+len(more) <= PLANT_LIMIT, "excessive planting count")
            plants.extend(more)
        if key[2] is not None:
            directory = Path(key[2])
            pages = read(directory/"mesh_merge.json")
            require(pages["binding"]["name"] == path.with_suffix(".bin").name and
                    pages["vertex_count"] == doc["vertices"] and
                    pages["index_count"] == doc["triangles"]*3 and
                    pages["bytes"] == (directory/"mesh_merge.bin").stat().st_size,
                    "stream does not match the scene")
        if base is None:
            base, scene = doc, path
            continue
        require(doc == base, "different geometry, site or plant order")
        if not path.samefile(scene):
            for ext in (".bin", ".maps"):
                require(same_payload(path.with_suffix(ext), scene.with_suffix(ext)),
                        "different "+ext+" payload")
            for species in {p["species"] for p in plants}:
                asset = Path("trees")/(species+".treegen")
                require(same_payload(path.parent/asset, scene.parent/asset), "different TreeGen model")
    return scene, base["site"]["plants"]


def check_reports(case, movies, refs):
    base = movies[0]
    require(base.get("sky_coverage", 0) == 0 and base["display"] == 0 and
            base["width"] == WIDTH and base["height"] == HEIGHT and base["seed"] == 1 and
            base["curve"] == "filmic" and base["warmup"] == 24 and
            base["depth"] == 8 and base["primary_nee"] == 2 and base["bounce_nee"] == 1 and
            base["exposure"] == float(np.float32(.95)) and base["power"] == 1. and
            base["leaf_normals"] == "surface" and not base["filter"] and
            base["reconstruction"] == "DLSS 4.5 Quality" and base["render_size"] == [1067, 600],
            "use the quality control with probes disabled")
    keys = ("width", "height", "depth", "power", "exposure", "display", "curve", "parts",
            "leaf_normals", "leaf_response", "bark_response", "opaque_response", "primary_nee",
            "bounce_nee", "rebuild", "device", "driver_raw")
    for r in movies+refs:
        for k in keys:
            require(r[k] == base[k], "unmatched "+k)
        for k in ("vertices", "triangles", "placed_triangles", "blas_count", "instance_count",
                  "opacity_level", "opacity_unique"):
            require(r["as"][k] == base["as"][k], "different native count "+k)
    for r in movies:
        require(r["mode"] == "Movie" and r["temporal"] and r["samples"] == 1 and
                r.get("sky_coverage", 0) in (0, 4, 8) and len(r["frames"]) == 2*HALF,
                "expected 480 native movie frames")
        for k in ("filter", "reconstruction", "render_size", "seed", "warmup", "validation"):
            require(r[k] == base[k], "different movie "+k)
        for i, (a, b) in enumerate(zip(base["frames"], r["frames"])):
            require(all(a[k] == b[k] for k in ("step", "axes", "light")), f"movie mismatch at {i}")
    for i, f in enumerate(base["frames"]):
        expected = case.step(i)
        step = f["step"]
        require(all(np.array_equal(step[k], np.asarray(expected[k], "f"))
                    for k in ("eye", "aim", "fov", "cut")) and
                step["time"]["wind"] == np.float32(expected["time"]["wind"]) and
                f["axes"] == base["frames"][0]["axes"] and f["light"] == base["frames"][0]["light"],
                f"route mismatch at frame {i}")
    samples = refs[0]["samples"]
    seeds = [r["seed"] for r in refs]
    require(min(seeds) >= base["seed"]+2*HALF and max(seeds)+samples <= 2**32 and
            abs(seeds[0]-seeds[1]) >= samples and samples >= 64, "overlap or too few reference paths")
    for r in refs:
        require(r["mode"] == "Reference" and not r["temporal"] and not r["filter"] and
                r["samples"] == samples and len(r["frames"]) == 4 and r.get("sky_coverage", 0) == 0,
                "expected four fresh reference accumulations")
        for i, f in zip(case.picks(), r["frames"]):
            a = base["frames"][i]
            require(a["axes"] == f["axes"] and a["light"] == f["light"] and
                    dict(a["step"], cut=True) == f["step"], f"reference mismatch at frame {i}")


def movie(path):
    src = path/"preview.rgba"
    require(src.stat().st_size == 2*HALF*HEIGHT*WIDTH*4, "full RGBA movie required")
    return np.memmap(src, "u1", "r", shape=(2*HALF, HEIGHT, WIDTH, 4))[..., :3]


def reference(folders, index, exposure):
    def display(c):
        c = c*2.**exposure
        c = .919*c*(c+.216)/(c*(c+.815)+.333)+.081*c/(c+8.)
        srgb = np.where(c < .0031308, c*12.92, 1.055*c**(1./2.4)-.055)
        return ((np.clip(srgb, 0., 1.)*255.) @ Y).astype("f")

    split = []
    for folder in folders:
        path = folder/f"{index:05}.bin"
        require(path.stat().st_size == WIDTH*HEIGHT*16, "expected full native reference")
        a = np.memmap(path, "<f4", "r", shape=(HEIGHT, WIDTH, 4))[..., :3]
        require(np.isfinite(a).all() and (a >= 0.).all(), "invalid reference radiance")
        split.append(a)
    a, b = split
    # Transform the mean in scene-linear space. Half the split difference
    # estimates sampling noise for that mean at equal, independent counts.
    return display((a+b)*.5), .5*(display(a)-display(b))


def tiles(a, b, crop):
    # Six independent windows, chosen solely on the first two reference
    # films for light/dark balance and motion. Apply to the slow pair too.
    def grid(image):
        w, h = WIDTH//TILE, HEIGHT//TILE
        return image[:h*TILE, :w*TILE].reshape(h, TILE, w, TILE).transpose(0, 2, 1, 3)

    score = (grid(a) > 200).mean((2, 3))*(grid(a) < 110).mean((2, 3))
    score *= np.sqrt(grid((a-b)**2).mean((2, 3)))
    regions = []
    selected = np.zeros_like(a, dtype=bool)
    for key in np.argsort(-score.ravel()):
        j, i = np.unravel_index(key, score.shape)
        x, y = int(i*TILE), int(j*TILE)
        if min(x, y, WIDTH-x-TILE, HEIGHT-y-TILE) < 6:
            continue
        if np.hypot(x-crop[0], y-crop[1]) < 90 or score[j, i] <= 0:
            continue
        if any(np.hypot(x-u, y-v) < 80 for u, v in regions):
            continue
        regions.append((x, y))
        selected[y:y+TILE, x:x+TILE] = True
        if len(regions) == 6:
            return selected, regions
    raise ValueError("missing independent silhouette tiles")


def masks(target, case, area, selected):
    p = np.pad(target, 1, mode="edge")
    block = np.lib.stride_tricks.sliding_window_view(p, (3, 3))
    high = block.max(axis=(2, 3))
    low = block.min(axis=(2, 3))
    contrast = high-low
    medium, strong, extreme = np.percentile(contrast, [50, 90, 99])
    edge = np.zeros_like(selected)
    x, y, u, v = case.crop
    edge[y:v, x:u] = (area > .02) & (area < .98)
    return dict(all=np.ones_like(edge), top10=contrast >= strong, top1=contrast >= extreme,
                low50=contrast <= medium, sky_like=(high >= 200) & (low <= 110),
                geometry=edge, tiles=selected)


def stills(case, area, tapes, refs):
    """Pool squared residuals across frames before removing reference noise."""
    selected, regions = tiles(refs[0][0], refs[1][0], case.crop)
    sums = [defaultdict(lambda: np.zeros(8)) for _ in tapes]

    def add(group, fields, target, noise, outputs):
        for name, mask in fields.items():
            a = target[mask].astype(float)
            b = noise[mask].astype(float)
            n, variance, power = a.size, np.sum(b*b), np.sum(a*a)
            for total, output in zip(sums, outputs):
                y = output[mask].astype(float)
                diff = y-a
                total[group+"/"+name] += (n, variance, power, np.sum(diff*diff), np.sum(diff),
                                          np.sum(a*y), np.sum(abs(diff) > 32.), np.sum(y*y))

    for j, i in enumerate(case.picks()):
        target, noise = refs[j]
        fields = masks(target, case, area[i], selected)
        outputs = [(t[i] @ Y).astype("f") for t in tapes]
        add("still", fields, target, noise, outputs)
        if j % 2:
            union = {k: m | last_fields[k] for k, m in fields.items()}
            add("fast" if j == 1 else "slow", union, target-last_target, noise-last_noise,
                [v-w for v, w in zip(outputs, last_outputs)])
        else:
            last_fields, last_target, last_noise, last_outputs = fields, target, noise, outputs

    def result(stat):
        n, variance, power, error, bias, response, large, signal = stat
        # The response on signed frame differences is the gain along the
        # reference motion. A frozen result scores zero even if very quiet.
        require(n > 0, "empty evaluation mask")
        return dict(pixels=int(n), rms=float(max(0., (error-variance)/n)**.5),
                    uncorrected_rms=float((error/n)**.5), noise=float((variance/n)**.5),
                    bias=float(bias/n), over_32=float(large/n), magnitude=float((signal/n)**.5),
                    gain=float(response/(power-variance)) if power > variance else None)

    return [{k: result(v) for k, v in t.items()} for t in sums], regions


def fluctuation(case, area, tape, regions):
    def measure(v):
        return dict(rms=float(np.mean(v*v)**.5), p95=float(np.percentile(abs(v), 95)))

    def change(start, x, y, u, v):
        z = tape[start+SKIP:start+HALF, y:v, x:u].copy() @ Y
        return np.diff(z, axis=0)

    current = area[SKIP:]
    delta = abs(np.diff(current, axis=0))
    mid = .5*(current[1:]+current[:-1])
    quiet = (mid > .05) & (mid < .95) & (delta <= 2./64.)
    held = (area[case.hold] > .05) & (area[case.hold] < .95)
    moving = change(0, *case.crop)
    locked = change(HALF, *case.crop)
    extra = [change(HALF, x, y, x+TILE, y+TILE) for x, y in regions]
    return dict(low_motion=measure(moving[quiet]), high_motion=measure(moving[delta > .125]),
                held=measure(locked[:, held]), held_tiles=measure(np.concatenate(extra, axis=1)),
                held_each=[measure(tile) for tile in extra])


def timing(report):
    # The first SKIP frames warm up the measured sequence after the cut.
    order = report["stage_order"]
    raw = np.array([f["ms"] for f in report["frames"][SKIP:]])
    return {k: np.percentile(raw[:, order.index(k)], [50, 95]).tolist()
            for k in ("display", "trace", "gpu_total")}


def cost(results):
    # Approximate split assuming similar traversal costs on both groups
    # of four probes. A diagnostic, not a measured timing for either part.
    runs = {r["probes"]: r["ms"]["display"][0] for r in results}
    if len(runs) != len(results) or set(runs) != {0, 4, 8}:
        return None
    rays = 2.*(runs[8]-runs[4])
    return dict(fixed_ms=runs[8]-runs[0]-rays, eight_probe_ms=rays)


def regressions(base, trial):
    # Report the direction on the same measures for every species. Keep
    # both local wins and local misses, even when their pooled score falls.
    errors = ("still/all", "still/geometry", "still/top1", "still/tiles",
              "fast/geometry", "slow/geometry", "fast/tiles", "slow/tiles")
    worse = [key for key in errors if trial["stats"][key]["rms"] > base["stats"][key]["rms"]]
    a, b = base["temporal"], trial["temporal"]
    worse.extend(k for k in ("low_motion", "held", "held_tiles") if b[k]["rms"] > a[k]["rms"])
    local = [i for i, (x, y) in enumerate(zip(a["held_each"], b["held_each"])) if y["rms"] > x["rms"]]
    return dict(higher_rms=worse, higher_held_tile_rms=local)


def evaluate(args):
    paths = [args.control, *args.trials]
    movies = [read(p/"report.json") for p in paths]
    refs = [read(p/"report.json") for p in args.references]
    case = CASES[args.case]
    check_reports(case, movies, refs)
    scene, plants = match_stock(movies+refs)
    tapes = [movie(p) for p in paths]
    area, evidence = coverage(args.case, scene, plants, movies[0]["frames"])
    target = [reference(args.references, j, movies[0]["exposure"]) for j in range(4)]
    # Guard the assumption that the selected single-tree crop sees sky.
    x, y, u, v = case.crop
    dark = area[list(case.picks())].ravel()
    bright = np.stack([q[0][y:v, x:u] for q in target]).ravel()
    evidence["coverage_luma_correlation"] = float(np.corrcoef(dark, bright)[0, 1])
    require(evidence["coverage_luma_correlation"] < -.8, "check sky crop and pose")
    scores, regions = stills(case, area, tapes, target)
    results = []
    print("probes   edge    fast    slow   top1%   tiles   quiet    held   display ms   movie")
    for report, path, tape, score in zip(movies, paths, tapes, scores):
        temporal = fluctuation(case, area, tape, regions)
        ms = timing(report)
        probes = report.get("sky_coverage", 0)
        results.append(dict(path=str(path), scene=report["scene"], plantings=report.get("plantings"),
                            probes=probes, ms=ms, stats=score, temporal=temporal))
        if len(results) > 1:
            results[-1]["regressions"] = regressions(results[0], results[-1])
        values = [score[k]["rms"] for k in ("still/geometry", "fast/geometry", "slow/geometry",
                                            "still/top1", "still/tiles")]
        values += [temporal[k]["rms"] for k in ("low_motion", "held")]
        print(f"{probes:6d}", *(f"{v:7.3f}" for v in values), f"{ms['display'][0]:10.4f}", path)
    capture = {k: movies[0][k] for k in ("render_size", "device", "driver_raw", "reconstruction",
                                        "validation", "seed", "warmup", "depth", "primary_nee",
                                        "bounce_nee", "exposure", "power", "curve")}
    result = dict(case=args.case, projection=evidence, tiles=regions, tile_size=TILE, capture=capture,
                  controls=[dict(path=str(p), seed=r["seed"], samples=r["samples"])
                            for p, r in zip(args.references, refs)],
                  units="Display luma codes. Still and signed frame error RMS use a split-noise correction. "
                        "Temporal RMS is fluctuation. Timings are [median,p95] ms.",
                  trials=results, estimated_display_cost=cost(results))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write(args.output, result)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("control", type=Path)
    parser.add_argument("references", type=Path, nargs=2)
    parser.add_argument("trials", type=Path, nargs="+")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    if options.output is None:
        options.output = Path("out/forest/motion")/(options.case+"-review.json")
    evaluate(options)
