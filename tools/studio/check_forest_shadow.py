"""Check the native woodland proof shots with oak 693 present and absent.

From the checkout run forest_views.py to prepare proof.json and matching
stock. Replay proof.json twice with all listed keyframes, first with
--plantings out/forest/forest15000.json and then --plantings out/forest/omitted.json.
Use the same optional --mesh-stream folder for both. Existing manifests
with the same draws embedded after the village trees also work. Keep all
data files under the recorded paths. Run from the renderer's working directory.

    python tools/studio/check_forest_shadow.py WITH_OAK WITHOUT_OAK

This is a regression check of the displayed signal. The direct-visibility
check is entirely independent of the displayed colour change.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

import forest_views as views


def check(value, message):
    if not value:
        raise ValueError(message)


def image(path, shape):
    with Image.open(path) as png:
        check(png.size == shape, "Unexpected raster size")
        return np.array(png.convert("RGB"))


def projected(point, axes):
    eye, forward, side, up = np.asarray(axes)[:, :3]
    ray = point-eye
    slope = ray/np.dot(ray, forward)
    return .5+.5*np.asarray((np.dot(slope, side)/np.dot(side, side), -np.dot(slope, up)/np.dot(up, up)))


def stats(rgb, uv):
    x, y = np.floor(uv*rgb.shape[1::-1]).astype(int)
    cut = rgb[y-10:y+11, x-10:x+11]
    check(cut.shape == (21, 21, 3), "Invalid receiver crop")
    luma = cut@[.2126, .7152, .0722]
    return dict(pixel=[int(x), int(y)], display_luma=round(float(luma.mean()), 4),
                deviation=round(float(luma.std()), 4))


def same_payload(first, second):
    if first.samefile(second):
        return True
    if first.stat().st_size != second.stat().st_size:
        return False
    with first.open("rb") as a, second.open("rb") as b:
        while True:
            chunk = a.read(8*1024**2)
            if chunk != b.read(8*1024**2):
                return False
            if not chunk:
                return True


def resolve_stock(base, sidecar, expected):
    if sidecar is None:
        check(base[-len(expected):] == expected, "Wrong embedded stock")
        return base
    extra = views.planting_rows(Path(sidecar))
    check(len(base)+len(extra) <= views.PLANT_LIMIT, "Too many TreeGen placements")
    check({p["species"] for p in extra} <= {p["species"] for p in base},
          "Sidecar introduces an unknown species")
    check(extra == expected, "Wrong planting sidecar or order")
    check(base[-len(extra):] != extra, "Planting sidecar already embedded")
    return base+extra


def streamed_horizon(directory, path, source, part, first, target):
    """Inspect just the witness terrain in the actual pre-placement pages.

    The engine validates the stream binding and page checksums when loading.
    Here the independent test recovers original face IDs from span headers,
    without allocating a second village or requiring a loose .bin.
    """
    desc = json.loads((directory/"mesh_merge.json").read_bytes())
    check(desc["version"] in (1, 2) and desc["binding"]["name"] == path.with_suffix(".bin").name
          and desc["vertex_count"] == source["vertices"] and desc["index_count"] == 3*source["triangles"],
          "Stream does not match the scene")
    data = np.memmap(directory/"mesh_merge.bin", "u1", "r")
    check(len(data) == desc["bytes"] and bytes(data[:8]) == f'MMERGE{desc["version"]:02}'.encode(),
          "Invalid geometry stream")
    seen = np.zeros(len(target), bool)

    def slots(spans, step, total):
        start, count = spans.astype(np.int64).T
        check(np.all(spans % step == 0) and count.sum() == total*step and np.all(count > 0),
              "Invalid mesh spans")
        end = (start+count)//step
        length = count//step
        return np.repeat(end-np.cumsum(length), length)+np.arange(total)

    for page in desc["pages"]:
        if part not in page["parts"]:
            continue
        nv, nt = page["vertices"], page["triangles"]
        a, b = page["vertex_spans"], page["index_spans"]
        offset = page["offset"]
        check(0 < nv <= 1 << 20 and 0 < nt <= 1 << 20 and 0 < a <= nv and 0 < b <= nt,
              "Invalid page counts")
        spans = np.frombuffer(data, "<u4", 2*(a+b), offset).reshape(-1, 2)
        rows = slots(spans[a:], 3, nt)-first
        keep = (rows >= 0) & (rows < len(target))
        if not keep.any():
            continue
        ids = slots(spans[:a], 1, nv)
        offset += 8*(a+b)
        points = np.frombuffer(data, "<f4", 16*nv, offset).reshape(-1, 16)
        faces = np.frombuffer(data, "<u4", 3*nt, offset+64*nv).reshape(-1, 3)[keep]
        rows = rows[keep]
        local = np.searchsorted(ids, faces)
        check(np.all(local < nv) and np.array_equal(ids[local], faces)
              and not seen[rows].any() and np.all(np.diff(rows) > 0)
              and np.array_equal(points[local, :3], target[rows]), "Different streamed horizon")
        seen[rows] = True
    check(seen.all(), "Incomplete streamed horizon")


def check_scene(paths, full, index, expected, plantings=(None, None), streams=(None, None)):
    check(len(full) == 15000 and index == views.OAK and full[index]["species"] == "oak",
          "Wrong oak witness")
    check(same_payload(*(p.with_suffix(".maps") for p in paths)), "Different materials")
    if any(s is not None for s in streams):
        check(all(streams), "Both replays must use the same mesh source")
        for ext in (".bin", ".json"):
            check(same_payload(*(Path(s)/("mesh_merge"+ext) for s in streams)), "Different mesh stream")
        check(same_payload(*paths), "Different pre-placement stream descriptors")
    else:
        check(same_payload(*(p.with_suffix(".bin") for p in paths)), "Different geometry")
    docs = [json.loads(path.read_bytes()) for path in paths]
    base = [doc["site"].pop("plants") for doc in docs]
    check(docs[0] == docs[1], "Unexpected site or metadata differences")
    placed = resolve_stock(base[0], plantings[0], full)
    control = resolve_stock(base[1], plantings[1], full[:index]+full[index+1:])
    idx = len(placed)-len(full)+index
    check(control == placed[:idx]+placed[idx+1:], "Another planting changed")
    folders = [path.parent/"trees" for path in paths]
    for species in sorted({p["species"] for p in placed}):
        check(same_payload(*(folder/(species+".treegen") for folder in folders)),
              "TreeGen differences for "+species)
    # Repeat the angular visibility and full-frustum tests with the actual
    # stock. The season, bearing and ground are input data to this test.
    source = docs[0]
    hills = views.forest.reference_hills()
    _, witness = views.witness(placed[idx], hills, source["light"], folders[0]/"oak.treegen")
    for key in ("point", "receiver_uv", "opaque_hits", "rejected_triangles"):
        check(np.allclose(witness[key], expected[key], rtol=0., atol=1.e-5),
              "Stale witness "+key)
    # Compare the actual packed outer triangles, including affected cells
    # in the refined cultivation, with the surface used by the witness.
    end = 0
    for part_id, part in enumerate(source["parts"]):
        end += part["triangles"]
        if part["name"] == hills.mesh_name:
            break
    else:
        raise ValueError("Missing terrain")
    xy = hills.xyz[:, :2]
    rim = xy[hills.seam]
    outside = np.any((xy < rim.min(axis=0)) | (xy > rim.max(axis=0)), axis=1)
    outer = hills.triangles[np.any(outside[hills.triangles], axis=1)]
    if streams[0] is not None:
        streamed_horizon(Path(streams[0]), paths[0], source, part_id, end-len(outer), hills.xyz[outer])
    else:
        vertices = np.memmap(paths[0].with_suffix(".bin"), "<f4", "r", shape=(source["vertices"], 16))
        faces = np.memmap(paths[0].with_suffix(".bin"), "<u4", "r", offset=source["vertices"]*64,
                          shape=(source["triangles"], 3))
        check(np.array_equal(vertices[faces[end-len(outer):end], :3], hills.xyz[outer]),
              "Different packed horizon")
    return idx, witness


def measure(directory, forest, omitted):
    script = json.loads((directory/"proof.json").read_bytes())
    record = json.loads((directory/"shots.json").read_bytes())
    full = views.planting_rows(directory/"forest15000.json")
    info = record["shadow"]
    n = info["oak_index"]
    reports = [json.loads((path/"report.json").read_bytes()) for path in (forest, omitted)]
    a, b = reports
    settings = ("width", "height", "render_size", "seed", "mode", "display", "keyframes", "power",
                "exposure", "temporal", "reconstruction", "curve", "primary_nee", "bounce_nee",
                "leaf_normals", "leaf_response", "bark_response", "opaque_response", "samples",
                "depth", "warmup", "coverage", "filter", "device", "driver_raw")
    check(all(a[key] == b[key] for key in settings), "Incompatible replay settings")
    check(len(script) == len(a["frames"]) == len(b["frames"]) == 640, "Unexpected route")
    for i, (step, x, y) in enumerate(zip(script, a["frames"], b["frames"])):
        check(all(x[k] == y[k] for k in ("axes", "step", "light")), f"Render mismatch at {i}")
        for k in ("eye", "aim", "fov", "cut"):
            check(np.array_equal(x["step"][k], np.asarray(step[k], dtype="f")), f"Wrong route at {i}")
        check(x["step"]["time"]["wind"] == np.float32(step["time"]["wind"]), "Wind drift")
    # Verify the exact drop in source placement order, the unmodified
    # geometry buffers and the counts actually reported by both renderers.
    paths = [Path(r["scene"]) for r in reports]
    plantings = [r.get("plantings") for r in reports]
    streams = [r.get("mesh_stream") for r in reports]
    idx, geometry = check_scene(paths, full, n, info, plantings, streams)
    with_as, without_as = a["as"], b["as"]
    check(all(with_as[k] == without_as[k] for k in ("vertices", "triangles", "blas_count")),
          "Different prototype geometry")
    delta = with_as["placed_triangles"] - without_as["placed_triangles"]
    check(delta == geometry["rejected_triangles"], "Unexpected placed triangle difference")
    shape = a["width"], a["height"]
    check(shape[0]*9 == shape[1]*16, "Unexpected aspect")
    witness = []
    for i, k in enumerate((511, 575)):
        x = a["frames"][k]
        check(x["step"]["time"]["wind"] == 0, "Bind pose required for triangle evidence")
        uv = projected(np.asarray(info["point"]), x["axes"])
        check(np.allclose(uv, info["receiver_uv"][i], rtol=0., atol=.00005), "Missed receiver")
        # Keep the original authored 21x21 pixel aperture for equality across
        # captures. f32 camera rounding shifts a centre by under one pixel.
        first, second = [stats(image(path/f"{k:05}.png", shape), np.asarray(info["receiver_uv"][i]))
                         for path in (forest, omitted)]
        check(second["display_luma"] > 1., "Exposure too low")
        ratio = first["display_luma"]/second["display_luma"]
        # A coarse 10% contrast floor for this particular daylight witness.
        # No claim about energy from ratios of nonlinear, tone-mapped PNGs.
        check(ratio < .9, "Insufficient display evidence of shade")
        witness.append(dict(frame=k, measured_uv=uv.tolist(), with_oak=first, without_oak=second,
                            ratio=round(ratio, 6)))
    unchanged = []
    for k in (63, 127, 191):
        x, y = [image(path/f"{k:05}.png", shape) for path in (forest, omitted)]
        if np.array_equal(x, y):
            unchanged.append(k)
    result = dict(geometry=geometry, by_frame=witness, oak_index=n, native_index=idx, unrelated_frames_equal=unchanged,
                  camera_and_light_pairs=640, settings={k:a[k] for k in settings},
                  scenes=[str(path) for path in paths], plantings=plantings, mesh_stream=streams,
                  placed_triangle_difference=delta,
                  limits="Paired display luma in 8-bit filmic output. This is not irradiance or a direct-light buffer.")
    (directory/"witness.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf8")
    print(witness)
    print("unchanged", unchanged)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("with_oak", type=Path)
    parser.add_argument("without_oak", type=Path)
    parser.add_argument("--draws", type=Path, default=Path("out/forest"))
    args = parser.parse_args()
    measure(args.draws, args.with_oak, args.without_oak)
