"""Read and validate native captures. Paths are relative to the checkout root."""
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from plan import OUT, DYN, LOOK, read

sys.path.insert(0, str(Path("tools/studio").resolve()))
from dynamics import MARKS, MOVING

METHODS = ("dlss", "spatial", "gather", "resolve")
Y = np.array([.2126, .7152, .0722], dtype="f4")


def require(test, msg):
    if not test:
        raise ValueError(msg)


def display(linear, multiplier):
    v = np.maximum(linear*multiplier, 0.)
    c = .919*v*(v+.216)/(v*(v+.815)+.333)+.081*v/(v+8.)
    return 255.*np.where(c <= .0031308, 12.92*c, 1.055*c**(1./2.4)-.055)


@lru_cache(None)
def report(path):
    return read(path/"report.json")


def sources(case, k, step, refseries):
    if case.startswith("cam"):
        from camera_plan import ref_job
        name,index=ref_job(case,k)
        return [(OUT/f"native-{name}",index)]
    if case.startswith("size"):
        from sizes import PAIRS
        for i,pair in enumerate(PAIRS):
            if k in pair:
                if case=="size4320":
                    return [(OUT/f"native-{case}ref{i*2+pair.index(k)}",0)]
                return [(OUT/f"native-{case}ref{i}",pair.index(k))]
        raise ValueError("unexpected resolution test frame")
    if case in ("quick", "room", "focus", "response"):
        if k+1 in MOVING:
            return [(DYN/"previous", MOVING.index(k+1))]
        return [(DYN/"reference", read(DYN/"frames.json")[str(59 if k == 58 else k)])]
    if case in ("panels","pulse"):
        return [(LOOK/"labPanelsRef", [[1, 0], [0, 1], [1, 1], [0, 0]].index(step["lamps"]))]
    if case in ("embers","spark"):
        # Zero fire and zero panels. The independently traced dark panel
        # control has exactly zero linear radiance, even under higher exposure.
        return [(LOOK/"labEmbersRef", 0)] if step["fire_power"] else [(LOOK/"labPanelsRef", 3)]
    if case in ("thorn", "oak"):
        keys = [55, 56, 201, 202] if case == "thorn" else [175, 176, 161, 162]
        return [(LOOK/(case+"GroundTruth"+str(seed)), keys.index(k)) for seed in (10001, 20001)]
    if case in ("check", "glass"):
        return [(OUT/f"{refseries}-{case}Ref", k-(86 if case == "check" else 19))]
    raise ValueError(case)


def validate_live(folder):
    r = report(folder)
    require(r["mode"] == "Movie" and r["samples"] == 1 and r["temporal"] and r["seed"] == 1
            and r["reconstruction"] == "DLSS 4.5 Quality" and r["curve"] == "filmic"
            and r["sky_coverage"] == 0 and r["display"] == 0 and r["power"] == 1
            and r["render_size"] == [(2*r[x]+1)//3 for x in ("width", "height")]
            and r["lab_stage_order"] == ["sr_input", "spatial", "gather", "resolve", "dlss"],
            "unexpected replay path")
    return r


def ground_truth(r, case, k, refseries):
    frame = r["frames"][k]
    total, samples, seeds = 0, 0, set()
    links = []
    for path, index in sources(case, k, frame["step"], refseries):
        ref = report(path)
        require(ref["mode"] == "Reference" and not ref["temporal"] and ref["samples"] >= 64
                and ref["render_size"] == [r["width"], r["height"]] and not ref["filter"]
                and ref["seed"] > r["seed"]+len(r["frames"]) and ref["seed"] not in seeds,
                "unexpected reference")
        seeds.add(ref["seed"])
        require(Path(ref["scene"]).resolve() == Path(r["scene"]).resolve(), "scene mismatch")
        for key in ("width", "height", "depth", "primary_nee", "bounce_nee", "display", "power",
                    "portal", "curve", "opaque_response", "leaf_response", "bark_response",
                    "leaf_normals", "parts", "plantings"):
            require(r.get(key) == ref.get(key), f"unmatched {key} at {case}/{k}")
        for key in ("vertices", "triangles", "instance_count", "placed_triangles"):
            require(r["as"].get(key) == ref["as"].get(key), f"unmatched geometry {key}")
        other = ref["frames"][index]
        for key in ("light", "fill", "axes"):
            require(frame.get(key) == other.get(key), f"unmatched {key} at {case}/{k}")
        require(dict(frame["step"], cut=True) == dict(other["step"], cut=True),
                f"unmatched pose at {case}/{k}")
        a = np.fromfile(path/f"{index:05}.bin", "<f4").reshape(r["height"], r["width"], 4)
        require(np.isfinite(a).all() and a.min() >= 0, "bad reference")
        if r["exposure"] != ref["exposure"]:
            require(case in ("embers","spark") and a.max() == 0, "unmatched exposure")
        total = total + a[:, :, :3]*ref["samples"]
        samples += ref["samples"]
        links.append([path.as_posix(), index, ref["seed"], ref["samples"]])
    return total/samples, links


def read_method(folder, r, k, method):
    frame = r["frames"][k]
    raw = np.fromfile(folder/f"{k:05}.{method}.f16", "<f2").reshape(r["height"], r["width"], 4)
    rgb = raw[:, :, :3].astype("f4")
    require(np.isfinite(rgb).all(), f"nonfinite output at {k}")
    # Negative lobes have zero displayed radiance, matching the native presentation check.
    np.maximum(rgb, 0, out=rgb)
    require(frame["step"]["gain"] is None, "common gain needs to be factored into readback")
    return rgb, display(rgb, frame["multiplier"])


def png(path):
    return np.array(Image.open(path).convert("RGB"))


def verify_control(folder, control):
    live = validate_live(folder)
    other = report(control)
    require(read(folder/"provenance.json")["runtime"] == read(control/"provenance.json")["runtime"],
            "runtime mismatch")
    for key in ("seed", "samples", "render_size", "keyframes", "device", "driver_raw", "reconstruction"):
        require(live[key] == other[key], f"control mismatch {key}")
    for k in live["keyframes"]:
        name = f"{k:05}.png"
        require(np.array_equal(png(folder/name), png(control/name)), f"v486 drift at {k}")
    print("v486 image equality verified", live["keyframes"])
