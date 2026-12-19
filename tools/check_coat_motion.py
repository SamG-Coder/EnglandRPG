"""Check primary glossy support in a recorded 1080p takeover.

Run from the project root with a validated --display glossy recording and
--coverage 0 or 4. Only zero coverage isolates a primary. An integrated pixel
can see a legal reflection at a different position inside its footprint.
The test checks which directions can reflect light. It does not predict brightness.
"""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np

from check_display_motion import retained
from check_motion import Film, Y, leaf_profile, require
from check_occlusion import World, load_scene
from check_reveal import dot, jitter
from check_rounded import BASE, ROUNDED, SEATED, counts, digest
from check_takeover import ELDER, route
from check_tree_reveal import unit
from embree_cpu import CPU

FRAMES = (58, 59, 117, 118, 124, 125)
PARTS = {14: "Comparator", 15: "Bowl", 16: "Crop", 17: "Personal knife"}
# x, y, part, expected side of the coating. These include both sides of a
# moving highlight and primaries sharing a pixel with other glossy surfaces.
WITNESSES = {
    58: [(1236, 994, 17, False)],
    117: [(1258, 671, 14, True)],
    118: [(1275, 671, 14, False)],
    124: [(1375, 672, 14, True), (1374, 671, 14, True)],
    125: [(1359, 673, 14, False), (1356, 670, 14, False)],
}


def profile(report):
    require(report["mode"] == "Analysis" and report["display"] == 7
            and report["temporal"] and report["samples"] == 1
            and report["validation"] and not report["filter"] and report["warmup"] == 0,
            "expected validated live glossy analysis")
    require(type(report["coverage"]) is int and report["coverage"] in (0, 4)
            and report["primary_nee"] == 16 and report["bounce_nee"] == 8
            and report["seed"] == 1 and report["depth"] == 12 and report["portal"]
            and report["power"] == 1 and report["reinhard"]
            and report["exposure"] == float(np.float32(1.65))
            and (report["width"], report["height"]) == (1920, 1080),
            "expected high 1080p takeover with seed 1 and coverage 0 or 4")
    require(leaf_profile(report) == dict(opaque_response="projected_v1",
                                         leaf_normals="surface", leaf_response="groove_v1",
                                         bark_response="groove_v1"), "wrong material response")


def verify_pose(frame, step, i):
    got = frame["step"]
    require(not got["cut"] and got["gain"] is None and got["time"]["camera"] == 0,
            f"cut or override at frame {i}")
    for actual, target in ((got, step), (got["time"], step["time"])):
        for key in target.keys() - {"time"}:
            require(np.array_equal(np.float32(actual[key]), np.float32(target[key])),
                    f"changed {key} at frame {i}")
    eye, aim = np.asarray(step["eye"]), np.asarray(step["aim"])
    direction = unit(aim-eye)
    side = unit(np.cross(direction, [0., 0., 1.])) * np.tan(np.radians(step["fov"]*.5))
    up = np.cross(side, direction)*(1080/1920)
    axes = np.c_[np.array([eye, direction, side, up]), [1., 0., 0., 0.]]
    t = step["time"]["light"]
    # The combined room moves the emitter beyond the elder before applying
    # the original power track. See combined.rs and motion.rs.
    panel = np.array([[-1.15+1.8*t, 5.85, 5.-.5*t, 0.],
                      [7., 0., 0., 0.], [0., 0., 6.1, 0.],
                      np.array([32., 36., 42., 0.])*(1.+.075*t)])
    for key, target in (("axes", axes), ("light", panel)):
        a = np.asarray(frame[key], float)
        require(a.shape == (4, 4) and np.allclose(a, target, atol=1.e-6, rtol=3.e-7),
                f"changed {key} at frame {i}")


def validate(film, scene):
    r = film.report
    profile(r)
    scene = Path(scene).resolve()
    require(scene in (SEATED.resolve(), ROUNDED.resolve())
            and Path(r["scene"]).resolve() == scene and r["elder"]
            and Path(r["elder"]).resolve() == ELDER.resolve(), "expected seated or rounded room with V01")
    if scene == SEATED.resolve():
        for ext, expected in BASE.items():
            require(digest(scene.with_suffix(ext)) == expected, f"changed seated control at {ext}")
    g = r["as"]
    require((g["vertices"], g["triangles"]) == counts(scene, True)
            and g["blas_count"] == 21 and g["opacity_level"] == 5, "wrong geometry")
    require(len(r["parts"]) == 21 and r["parts"][18:] == ["Emitter", "bark", "leaf"]
            and all(r["parts"][k-1].split(" |")[0] == v for k, v in PARTS.items()),
            "unexpected material parts")
    retained(film, FRAMES)
    steps = route(scene)
    require(len(film.frames) == len(steps), "wrong takeover length")
    for i, (frame, step) in enumerate(zip(film.frames, steps)):
        verify_pose(frame, step, i)


def smooth(lo, hi, x):
    a = np.clip((x-lo)/(hi-lo), 0., 1.)
    return a*a*(3.-2.*a)


def surface(tri, bary, ray):
    """Reconstruct projected_v1 on untextured opaque props from triangle corners."""
    require(tri.shape == (len(ray), 3, 16) and bary.shape == ray.shape == (len(ray), 3)
            and np.isfinite(tri).all() and (tri[:, :, 14] == -1.).all()
            and (tri[:, :, 15] == 0.).all() and (tri[:, :, 11] == 0.).all(),
            "expected opaque untextured triangles")
    a, b, c = tri[:, 0, :3], tri[:, 1, :3], tri[:, 2, :3]
    geom = unit(np.cross(b-a, c-a))
    geom = np.where((dot(geom, ray) >= 0)[:, None], -geom, geom)
    props = np.einsum("ij,ijk->ik", bary, tri.astype(float))
    n = unit(props[:, 4:7])
    n = np.where((dot(n, geom) < 0.)[:, None], -n, n)
    n = unit(geom+(n-geom)*smooth(.15, .35, dot(n, geom))[:, None])
    coat = unit(n+(geom-n)*smooth(.48, .67, props[:, 3])[:, None])
    co, zo = -dot(coat, ray), -dot(geom, ray)
    reflected = 2.*co*dot(coat, geom)-zo
    require(np.isfinite(co).all() and np.isfinite(zo).all()
            and np.isfinite(reflected).all(), "nonfinite coating geometry")
    return n, props[:, 3], props[:, 7], co, zo, reflected


def groups(spec, co, zo, reflected):
    # Avoid numerically ambiguous side decisions and negligible lobe weights.
    eligible = (spec > .015) & (zo > .0001)
    allowed = eligible & (co > .0003)
    return dict(eligible=eligible, absent=eligible & (co < -.0003), allowed=allowed,
                tail=allowed & (reflected < -.0003))


def stats(rgb, masks):
    require(rgb.ndim == 2 and rgb.shape[1] == 3 and np.isfinite(rgb).all() and (rgb >= 0.).all(),
            "bad glossy recording")
    y = rgb.astype(float) @ Y.astype(float)
    positive = np.any(rgb > 0., axis=1)
    return {key: dict(n=int(ok.sum()), positive=int(positive[ok].sum()),
                      sum_y=float(y[ok].sum()), max_y=float(y[ok].max(initial=0.)))
            for key, ok in masks.items()}


def check_support(table, coverage):
    require(table["absent"]["n"] and table["tail"]["positive"] and table["allowed"]["positive"],
            "insufficient coat controls or empty glossy film")
    if coverage == 0:
        require(table["absent"]["positive"] == 0, "nonzero gloss below the primary coat horizon")


def footprint(vertices, corners, axes, w, h):
    """Bound all possible primary hits independently of the recorded part IDs."""
    eye, forward, right, up = axes
    inside = np.zeros((h, w), bool)
    for ids in corners:
        relative = vertices[ids, :3]-eye
        depth = dot(relative, forward)
        require((depth > 0.).all(), "prop crossed the camera plane")
        uv = np.c_[dot(relative, right)/dot(right, right), -dot(relative, up)/dot(up, up)]
        points = (uv/depth[:, None]+1.)*.5*[w, h]
        # Include a full jitter interval and an extra pixel for rounding.
        x0, y0 = np.clip(np.floor(points.min(0)).astype(int)-2, 0, [w, h])
        x1, y1 = np.clip(np.ceil(points.max(0)).astype(int)+2, 0, [w, h])
        inside[y0:y1, x0:x1] = True
    return inside


def observe(world, vertices, faces, corners, i):
    film = world.film
    src = film.load(i)
    tags = src[2, ..., 2].view("<u4")
    part = tags & 65535
    require(part.max() <= len(film.report["parts"]), f"unknown part at {i}")
    axes = np.asarray(film.frames[i]["axes"])[:, :3]
    inside = footprint(vertices, corners, axes, film.w, film.h)
    props = np.isin(part, list(PARTS))
    require(props.any() and inside[props].all() and (tags[props] == part[props]).all(),
            f"missing, misplaced or flagged opaque props at {i}")
    y, x = np.where(inside)
    eye, forward, right, up = axes
    uv = 2.*(np.c_[x, y]+jitter(i, film.report["seed"]))/[film.w, film.h]-1.
    ray = unit(forward+uv[:, :1]*right-uv[:, 1:]*up)
    ids, t, bary = world.visible(world.pose(i), eye, ray)
    depth = src[3, y, x, 3]
    relevant = props[y, x] | np.isin(world.tags[ids], list(PARTS))
    good = relevant & (world.tags[ids] == part[y, x]) & (abs(t-depth) < .0005)
    rejected = int(relevant.sum()-good.sum())
    require(np.isfinite(depth).all() and rejected <= .001*relevant.sum(),
            f"CPU part or range mismatch at {i}")
    x, y = x[good], y[good]
    tags = part[y, x]
    tri = vertices[faces[ids[good]]]
    normal, rough, spec, co, zo, reflected = surface(tri, bary[good], ray[good])
    packed = np.ascontiguousarray(src[2, y, x, 3]).view("<f2").reshape(-1, 2)
    normals = src[3, y, x, :3]
    agree = ((np.linalg.norm(normals-normal, axis=1) <= .005)
             & (np.abs(packed[:, 0]-rough) < .001) & (np.abs(packed[:, 1]-spec) < .001))
    require(np.isfinite(normals).all() and np.isfinite(packed).all() and agree.mean() >= .999,
            f"wrong material or primary guides at {i}")
    rgb = src[1, y, x, :3]
    masks = {name: mask & agree for name, mask in groups(spec, co, zo, reflected).items()}
    witnesses = []
    for px, py, tag, allowed in WITNESSES.get(i, ()):
        index = np.flatnonzero((x == px) & (y == py))
        require(len(index) == 1, f"missing witness at {i} ({px}, {py})")
        j = index[0]
        require(tags[j] == tag and agree[j] and masks["allowed" if allowed else "absent"][j],
                f"wrong coating at {i} ({px}, {py})")
        witnesses.append(dict(frame=i, x=px, y=py, part=int(tags[j]), co=float(co[j]),
                              zo=float(zo[j]), reflected=float(reflected[j]),
                              rgb=rgb[j].tolist(), y_linear=float(rgb[j].astype(float) @ Y)))
    return tags, rgb, masks, dict(frame=i, rejected=rejected, guide_outliers=int((~agree).sum()),
                                  witnesses=witnesses, groups=stats(rgb, masks))


def audit(film, scene, embree):
    validate(film, scene)
    _, vertices, faces, labels = load_scene(scene)
    corners = [np.unique(faces[labels == k]) for k in PARTS]
    samples = []
    cpu = CPU(embree)
    try:
        world = World(cpu, film, scene)
        try:
            for i in FRAMES:
                samples.append(observe(world, vertices, faces, corners, i))
        finally:
            world.close()
    finally:
        cpu.close()
    tags, rgb, masks, frames = zip(*samples)
    tags, rgb = np.concatenate(tags), np.vstack(rgb)
    masks = {k: np.concatenate([m[k] for m in masks]) for k in masks[0]}
    by_part = {k: stats(rgb, {name: ok & (tags == k) for name, ok in masks.items()}) for k in PARTS}
    require(all(a["eligible"]["n"] > 0 for a in by_part.values()), "missing eligible part")
    return dict(film=str(film.path), scene=str(scene), coverage=film.report["coverage"],
                groups=stats(rgb, masks), by_part=by_part, frames=frames)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("film", type=Path)
    parser.add_argument("--scene", type=Path)
    parser.add_argument("--embree", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    film = Film(args.film, "Analysis")
    report = audit(film, args.scene or Path(film.report["scene"]), args.embree)
    print("group                   sites   positive        sum Y        max Y")
    for name, table in [("all", report["groups"]), *[(PARTS[k], v) for k, v in report["by_part"].items()]]:
        for key, row in table.items():
            print(f"{name+' '+key:23} {row['n']:6d} {row['positive']:10d} "
                  f"{row['sum_y']:12.6g} {row['max_y']:12.6g}")
    for frame in report["frames"]:
        for row in frame["witnesses"]:
            print(f"{row['frame']:3d}  {row['x']:4d},{row['y']:4d}   co {row['co']:+.6f}   "
                  f"Y {row['y_linear']:.8g}")
    check_support(report["groups"], report["coverage"])
    if args.out:
        with args.out.open("x", encoding="utf8") as output:
            json.dump(report, output, indent=2, allow_nan=False)
            output.write("\n")


if __name__ == "__main__":
    main()
