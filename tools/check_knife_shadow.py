"""Measure supported board pixels just below the visible knife on two 1080p routes.

Use the same room, camera, exposure and controls as check_occlusion.py.
--walk uses the five close-up samples from check_surface_seams.py instead.
Cache only geometry. New raw transport is allowed with matching references.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_rounded import counts as room_counts
from check_dark import tone
from check_display_motion import display_rgb
from check_motion import Film, Y, require
from check_occlusion import CPU, Mesh, digest, jitter, load_scene
from check_surface_seams import MARKS, SCENE, poses, validate as validate_walk
from check_takeover import CHECK, route, verify

VISIBLE = (24, 25, 58, 59, 67, 68, 117, 118, 124, 125, 170)
BOARD, KNIFE = 13, 17


def validate(live, refs, walk, selected, scene=SCENE):
    vertices, triangles = room_counts(scene, True)
    if walk:
        validate_walk(live, refs, None, poses(scene), scene)
    else:
        steps = route(scene)
        for ref in refs:
            verify(live, ref, steps, scene)
    for f in (live, *refs):
        s = f.report
        require(s["validation"] and s["reinhard"] and abs(s["exposure"]-1.65) < 1.e-6
                and not s["filter"] and s["power"] == 1. and s["portal"] and s["leaf_normals"] == "surface"
                and s["display"] == s["warmup"] == 0 and s["depth"] == 12
                and (f.w, f.h) == (1920, 1080) and s["as"]["triangles"] == triangles
                and s["as"]["vertices"] == vertices and s["as"]["blas_count"] == 21
                and s["as"]["opacity_level"] == 5, "expected validated native room with V01")
        require(all(s.get(k) == live.report.get(k) for k in ("parts", "device", "driver_raw", "bark_response")),
                "inconsistent parts, device or bark model")
        require((s["primary_nee"], s["bounce_nee"], s["coverage"]) ==
                ((16, 8, 4) if f.analysis else (1, 1, 0)), "wrong sample profile")
    require([r.report["samples"] for r in refs] == [4096, 8192], "expected two reference films")
    intervals = sorted((f.report["seed"], len(f.frames) if f.analysis else f.report["samples"])
                       for f in (live, *refs))
    require(all(type(s) is int and 0 <= s < s+n <= 2**32 for s, n in intervals)
            and all(a+n <= b for (a, n), (b, _) in zip(intervals, intervals[1:])), "overlapping seeds")
    require(set(selected) <= set(live.report.get("keyframes", range(len(live.frames)))),
            "missing live frames, explicitly choose --only to test fewer poses")


def geometry_key(live, selected, scene=SCENE):
    settings = {"version": 1, "mesh": digest(scene.with_suffix(".bin")), "scene": digest(scene),
                "parts": live.report["parts"], "seed": live.report["seed"],
                "poses": [[i, live.frames[i]["step"], live.frames[i]["axes"]] for i in selected]}
    return sha256(json.dumps(settings, sort_keys=True, allow_nan=False).encode()).hexdigest()


def footprint(mesh, tags, points, first, live, i):
    eye, d, r, u = np.array(live.frames[i]["axes"])[:, :3]
    off = points-eye
    xy = np.column_stack([(1.+(off@r)/(r@r)/(off@d))*960, (1.-(off@u)/(u@u)/(off@d))*540])
    lo, hi = np.floor(xy.min(0)).astype(int), np.ceil(xy.max(0)).astype(int)
    require((lo >= 0).all() and (hi < [1920, 1046]).all(), "knife or test rows leave frame")

    def trace(pixels):
        x, y = pixels.reshape(-1, 2).T
        ray = d+(x/960.-1.)[:, None]*r+(1.-y/540.)[:, None]*u
        return mesh.trace(eye, ray/np.linalg.norm(ray, axis=1, keepdims=True))[:2]

    # The lowest confirmed knife point in each column at half-pixel x.
    y, x = np.meshgrid(np.arange(lo[1]-.5, hi[1]+.5, .125), np.arange(lo[0], hi[0]))
    fid, _ = trace(np.stack([x+.5, y], axis=-1))
    fid = fid.reshape(x.shape)
    h = np.where(tags[fid] == KNIFE, y, -1.)
    index = np.flatnonzero(h.max(1) > 0.)
    surface = fid[index, h.argmax(1)[index]]
    start = np.column_stack([x[index, 0], np.ceil(h.max(1)[index]).astype(int)])
    dy = np.arange(34)
    positions = (start[:, None, :]+np.column_stack([dy*0, dy])).reshape(-1, 2)
    blade = np.repeat(surface < first+720, len(dy))
    # Retain pure board pixels through a fixed 8x8 grid and the native jitter.
    sub = np.stack(np.meshgrid(*[(np.arange(8)+.5)/8]*2), axis=-1).reshape(-1, 2)
    probes = [trace(q[:, None, :]+sub)[0] for q in np.array_split(positions, 6)]
    solid = (tags[np.concatenate(probes).reshape(-1, 64)] == BOARD).all(1)
    faces, distance = trace(positions+jitter(i, live.report["seed"]))
    keep = solid & (tags[faces] == BOARD)
    require(keep.any(), f"no board under knife at {i}")
    return np.column_stack([positions, np.tile(dy, len(index)), blade, distance])[keep]


def collect(live, selected, embree, scene=SCENE):
    header, v, t, tags = load_scene(scene)
    for k, name in ((BOARD, "Working board"), (KNIFE, "Personal knife")):
        require(header["parts"][k-1]["name"].split(" |")[0] == name, "part order changed")
    faces = np.flatnonzero(tags == KNIFE)
    require(len(faces) == 1380 and not np.intersect1d(t[faces[:720]], t[faces[720:]]).size,
            "blade and haft topology changed")
    positions = v[t[faces], :3].astype(float).reshape(-1, 3)
    cpu = CPU(embree)
    mesh = Mesh(cpu, v[:, :3], t)
    try:
        return {str(i): footprint(mesh, tags, positions, faces[0], live, i) for i in selected}
    finally:
        mesh.close()
        cpu.close()


def sample(live, refs, i, j, data):
    x, y, dy, blade = data[:, :4].astype(int).T
    require((x >= 0).all() and (x < 1920).all() and (y >= 0).all() and (y < 1080).all()
            and (dy >= 0).all() and (dy < 34).all() and np.isin(blade, (0, 1)).all()
            and len(np.unique(y*1920+x)) == len(x) > 0, "invalid geometry rows")
    a = live.load(i)
    require(((a[2, y, x, 2].view("u4") & 65535) == BOARD).all()
            and np.max(abs(a[3, y, x, 3]-data[:, 4])) < .00005, f"native board hit differs at {i}")
    raw_key = a[2, y, x, 2].view("u4").tobytes()+a[3, y, x, 3].tobytes()
    rgba = np.memmap(live.path/f"{i:05d}.bin", "u1", "r", offset=1080*1920*64, shape=(1080, 1920, 4))
    code = rgba[y, x, :3]@Y
    rgb = a[1, y, x, :3]
    ev = live.report["exposure"]
    require((rgba[y, x, 3] == 255).all() and np.max(abs(rgba[y, x, :3]-display_rgb(rgb, ev))) < .505, "display mismatch")
    r, s = [f.load(j)[0, y, x] for f in refs]
    mean = (r+2*s)/3.
    ref = mean[:, :3]@Y
    noise = np.sqrt(np.maximum(0., mean[:, 3]-ref*ref)/12287.)
    return np.column_stack([np.full(len(x), i), x, y, dy, blade, rgb@Y, ref, noise, code,
                            tone(mean[:, :3], ev)]), raw_key


def scores(rows):
    _, _, _, dy, blade, live, ref, se, code, target = rows.T
    near = dy < 2
    inner = (dy >= 2) & (dy < 8)
    groups = {"all": dy >= 0, "blade_edge": near & (blade == 1), "haft_edge": near & (blade == 0),
              "blade_inner": inner & (blade == 1), "haft_inner": inner & (blade == 0),
              "far": (dy >= 8) & (dy < 16), "outer": dy >= 16}
    result = {}
    for name, mask in groups.items():
        require(mask.any(), f"missing region {name}")
        err = (live-ref)[mask]
        scale = np.maximum(.01, ref[mask]).sum()
        gap = (code-target)[mask]
        result[name] = dict(pixels=len(err), abs_y=float(abs(err).sum()/scale),
                            bias=float(err.sum()/scale), noise=float(se[mask].sum()/scale),
                            display_mae=float(abs(gap).mean()), bias_code=float(gap.mean()),
                            over20=int(np.count_nonzero(gap > 20)), under20=int(np.count_nonzero(gap < -20)),
                            worst=rows[mask][np.argsort(-abs(gap))[:3]].tolist())
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("--root", type=Path, default=Path("out/hd"))
    p.add_argument("--reference", nargs=2, default=["refA", "refB"])
    p.add_argument("--walk", action="store_true")
    p.add_argument("--only", type=int, nargs="+")
    p.add_argument("--embree", type=Path)
    p.add_argument("--cache", type=Path, help="new or existing compressed geometry file")
    p.add_argument("--out", type=Path, help="new JSON report")
    p.add_argument("--scene", type=Path, default=SCENE)
    args = p.parse_args()
    if args.out:
        require(not args.out.exists(), "report already exists")
    live = Film(args.root/args.label, "Analysis")
    refs = [Film(args.root/n, "Reference") for n in args.reference]
    marks, visible = (MARKS, MARKS) if args.walk else (CHECK, VISIBLE)
    selected = args.only or list(visible)
    require(selected == sorted(set(selected)) and set(selected) <= set(visible), "invalid selected frames")
    validate(live, refs, args.walk, selected, args.scene)
    key = geometry_key(live, selected, args.scene)
    reuse = args.cache and args.cache.exists()
    if reuse:
        with np.load(args.cache, allow_pickle=False) as f:
            require(str(f["key"]) == key, "geometry cache differs")
            geom = {str(i): f[str(i)] for i in selected}
            expected = str(f["hits"])
    else:
        if not args.embree:
            p.error("provide --embree to trace the selected poses")
        geom = collect(live, selected, args.embree, args.scene)
    rows = []
    hits = sha256()
    for i in selected:
        data = geom[str(i)]
        values, primary = sample(live, refs, i, marks.index(i), data)
        rows.append(values)
        hits.update(data.tobytes())
        hits.update(primary)
    stamp = hits.hexdigest()
    if reuse:
        require(stamp == expected, "changed geometry or primary hits")
    result = scores(np.vstack(rows))
    if args.cache and not reuse:
        with args.cache.open("xb") as f:
            np.savez_compressed(f, key=key, hits=stamp, **geom)
    for name, row in result.items():
        print(f'{name:12} {row["pixels"]:6} MAE {row["abs_y"]:6.2%} bias {row["bias"]:+6.2%} '
              f'SE {row["noise"]:6.2%} display {row["display_mae"]:6.2f} '
              f'+20 {row["over20"]:4} -20 {row["under20"]:4}')
    if args.out:
        report = dict(label=args.label, root=str(args.root), references=args.reference, frames=selected,
                      walk=args.walk, geometry=key, hits=stamp, scores=result,
                      columns="frame x y row blade live_Y ref_Y ref_SE display_code target_code")
        with args.out.open("x", encoding="utf8") as f:
            json.dump(report, f, indent=2, allow_nan=False)
            f.write("\n")


if __name__ == "__main__":
    main()
