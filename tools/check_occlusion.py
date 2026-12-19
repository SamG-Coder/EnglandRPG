"""Independent fixed-centre disocclusions on the mapped room and V01 takeover.

Run from the project root. Tracing requires Python 3.11+, NumPy and the known
64-bit Windows Embree 4.4.1 DLL supplied with BlenderCLR. Use --trace-only
to save masks before the reference is complete. Regrading with --reuse reads
those masks without loading any native tracing library. Each grade uses one
film size throughout. Neither mode launches the renderer.
"""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import file_digest, sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from check_rounded import counts as room_counts
from check_foliage_rays import covered
from check_motion import Film, Y, leaf_profile, neighborhood, require
from check_reveal import jitter
from check_takeover import CHECK, ELDER, REST, SCENE, metric, route, verify
from check_tree_reveal import Elder, rotation, unit
from embree_cpu import CPU, Mesh

# The last reference repeats for the hold. Start the negative control when all
# six endpoints of the visibility test fall inside that hold.
FRAMES = (*CHECK[:-1], *range(REST+5, REST+13))
SPARSE_FRAMES = (*CHECK[:-1], REST+11, REST+12)
SIZES = ((320, 180), (960, 540), (1920, 1080))
RAY_BATCH = 65536
LAYOUT = ["centre_part", "age4_blocker", "age0_blocker"]
PANEL, BARK, LEAF = 19, 20, 21


def retained(film):
    """Use only explicitly requested keyframes. Missing files never imply a subset."""
    if "keyframes" not in film.report:
        return FRAMES
    keys = film.report["keyframes"]
    require(isinstance(keys, list)
            and all(type(i) is int and 0 <= i < len(film.frames) for i in keys)
            and keys == sorted(set(keys)) and set(SPARSE_FRAMES).issubset(keys),
            "keyframes must be unique, sorted and include all moving checks plus 181 and 182")
    return SPARSE_FRAMES


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def geometry_key(film, scene):
    """Include all poses and the actual geometry. Sampling seeds are independent."""
    data = {k: film.report[k] for k in ("width", "height", "parts")}
    data["poses"] = [[frame[k] for k in ("step", "axes", "light")] for frame in film.frames]
    data["source"] = [digest(f) for f in (scene, scene.with_suffix(".bin"), ELDER)]
    # A sparse witness tests a different set of frozen poses.
    if retained(film) != FRAMES:
        data["checks"] = retained(film)
    return sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def load_scene(scene):
    h = json.loads(scene.read_text(encoding="utf8"))
    mesh = scene.with_suffix(".bin")
    n, m = h["vertices"], h["triangles"]
    require((n, m) == room_counts(scene) and mesh.stat().st_size == 64*n+12*m,
            "expected grain geometry")
    v = np.fromfile(mesh, "<f4", count=16*n).reshape(-1, 16)
    faces = np.fromfile(mesh, "<u4", offset=64*n).reshape(-1, 3)
    sizes = [p["triangles"] for p in h["parts"]]
    require(len(sizes) == PANEL and min(sizes) > 0 and sum(sizes) == m and faces.max() < n
            and np.isfinite(v).all() and (v[:, 15] == 0).all(),
            "expected a partitioned opaque room")
    tags = np.repeat(np.arange(1, len(sizes)+1, dtype="u1"), sizes)
    return h, v, faces, tags


class World:
    """Hold at most six views of the same indexed mesh on the CPU."""

    def __init__(self, cpu, film, scene):
        self.film, self.cpu = film, cpu
        self.cache, self.order = {}, {}
        self.builds = self.alpha_rejections = self.max_rejects = 0
        self.build_time = self.cast_time = 0.
        h, v, faces, tags = load_scene(scene)
        require([p["name"] for p in h["parts"]]+["bark", "leaf"] == film.report["parts"],
                "wrong parts or assembly order")
        self.tree = tree = Elder()
        self.tri = np.vstack([faces, tree.tri+len(v)]).astype("u4")
        self.first_tree = len(faces)
        # A miss has face -1. Reserve the last entry to map it to part zero.
        plant_tags = np.where(tree.leaf[tree.tri[:, 0]], LEAF, BARK).astype("u1")
        self.tags = np.r_[tags, plant_tags, np.uint8(0)]
        self.room = v[:, :3].astype(float)
        shutter = next(i for i, p in enumerate(h["parts"], 1) if p["name"].startswith("Shutter |"))
        self.hinge = h["parts"][shutter-1]["motion"]
        require(self.hinge["axis"] == [0, 0, 1] and not any(self.hinge["translation"])
                and sum("motion" in p for p in h["parts"]) == 1, "unexpected motion")
        require(self.tri.shape == (film.report["as"]["triangles"], 3)
                and len(v)+len(tree.rest) == film.report["as"]["vertices"], "unexpected mesh")
        for k in (PANEL, shutter):
            require(not np.intersect1d(faces[tags == k], faces[tags != k]).size,
                    "shared moving vertex")
        self.blade = np.unique(faces[tags == shutter])
        self.panel = np.unique(faces[tags == PANEL])
        c, u, w = np.array(h["light"])[:3]
        self.sign = np.sign((self.room[self.panel]-c) @ np.stack((u, w)).T)

    def pose(self, i):
        f = self.film.frames[i]
        t = f["step"]["time"]
        key = (t["wind"], t["rigid"], *np.asarray(f["light"])[:3].ravel())
        if key not in self.cache:
            start = perf_counter()
            if len(self.cache) >= 6:
                earliest = min(self.order, key=self.order.get)
                self.cache.pop(earliest).close()
                del self.order[earliest]
            room = self.room.copy()
            c, u, w = np.array(f["light"])[:3, :3]
            room[self.panel] = c + self.sign @ np.stack((u, w))
            p = self.hinge["pivot"]
            rotor = rotation(np.radians(self.hinge["degrees"]*t["rigid"]))
            room[self.blade] = (room[self.blade]-p) @ rotor + p
            xyz = np.vstack((room, self.tree.pose(t["wind"])))
            self.cache[key] = Mesh(self.cpu, xyz, self.tri)
            self.order[key] = i
            self.build_time += perf_counter()-start
            self.builds += 1
        return self.cache[key]

    def close(self):
        for mesh in self.cache.values():
            mesh.close()

    def visible(self, mesh, eye, rays):
        """Discard transparent leaf hits and resume at the next float distance."""
        start = perf_counter()
        fid, distance, bary = mesh.trace(eye, rays)
        active = np.arange(len(rays))
        for depth in range(128):
            leaf = active[self.tags[fid[active]] == LEAF]
            if not len(leaf):
                break
            ids = fid[leaf]-self.first_tree
            t = self.tree
            st = np.einsum("ni,nij->nj", bary[leaf], t.uv[t.tri[ids]])
            active = leaf[~covered(t.alpha, st)]
            if not len(active):
                break
            self.alpha_rejections += len(active)
            self.max_rejects = max(self.max_rejects, depth+1)
            near = np.nextafter(distance[active], np.float32(np.inf))
            fid[active], distance[active], bary[active] = mesh.trace(eye, rays[active], near)
        else:
            raise ValueError("too many transparent intersections")
        self.cast_time += perf_counter()-start
        return fid, distance, bary

    def batches(self):
        """Bound scratch space for both primary and five-pose visibility rays."""
        n = self.film.w*self.film.h
        for start in range(0, n, RAY_BATCH):
            yield slice(start, min(n, start+RAY_BATCH))

    def camera_rays(self, i, sub, batch):
        eye, fwd, r, u = np.array(self.film.frames[i]["axes"])[:, :3]
        y, x = np.divmod(np.arange(batch.start, batch.stop), self.film.w)
        sx = 2.*(x+sub[0])/self.film.w-1.
        sy = 1.-2.*(y+sub[1])/self.film.h
        rays = unit(fwd + r*sx[:, None] + u*sy[:, None])
        return eye, rays

    def camera(self, i, sub, batch):
        eye, rays = self.camera_rays(i, sub, batch)
        return self.visible(self.pose(i), eye, rays)

    def audit(self, i):
        """Repeat the native jitter separately to test the CPU pose and ranges."""
        v = self.film
        src = v.load(i)
        tag = src[2, ..., 2].view("u4").ravel() & 65535
        ran = src[3, ..., 3].ravel()
        offset = jitter(i, v.report["seed"])
        id_errors = n = 0
        delta = np.empty_like(ran)
        for batch in self.batches():
            face, distance, _ = self.camera(i, offset, batch)
            good = self.tags[face] == tag[batch]
            id_errors += int((~good).sum())
            keep = good & (tag[batch] != 0)
            m = int(keep.sum())
            delta[n:n+m] = np.abs(distance[keep]-ran[batch][keep])
            n += m
        delta = delta[:n]
        require(n and np.isfinite(ran).all() and id_errors+(delta > .001).sum() <= .001*tag.size,
                f"CPU pose disagrees with native guide at frame {i}")
        return dict(pixels=int(tag.size), id_errors=id_errors,
                    range_over_1mm=int((delta > .001).sum()),
                    p99_mm=float(np.quantile(delta, .99)*1000))

    def measure(self, i):
        """Test each current material point without rounding to earlier pixels."""
        masks = np.empty((3, self.film.h*self.film.w), dtype="u1")
        rejected = defaultdict(int)
        for batch in self.batches():
            masks[:, batch] = self.measure_batch(i, batch, rejected)
        return masks.reshape(3, self.film.h, self.film.w), dict(rejected)

    def measure_batch(self, i, batch, rejected):
        current_eye, directions = self.camera_rays(i, (.5, .5), batch)
        current = self.pose(i)
        face, ranges, bary = self.visible(current, current_eye, directions)
        points = directions*ranges[:, None]
        tag = self.tags[face]
        ids = np.flatnonzero(face >= 0)
        witness, seen = np.zeros_like(tag), np.zeros_like(tag)
        for dt in range(1, 6):
            if not len(ids):
                break
            frame = self.film.frames[i-dt]
            require(not self.film.frames[i-dt+1]["step"]["cut"], "cut inside witness interval")
            eye, fwd, r, u = np.array(frame["axes"])[:, :3]
            mesh = self.pose(i-dt)
            tri = self.tri[face[ids]]
            # Follow the displacement of the hit with fixed barycentrics.
            # Rebuilding an absolute point from rounded barycentrics tilts
            # even a stationary ray enough to switch sides of a leaf.
            delta = mesh.xyz[tri, :3].astype(float)-current.xyz[tri, :3].astype(float)
            shift = np.einsum("ni,nij->nj", bary[ids].astype(float), delta)
            segment = points[ids]+(current_eye-eye)+shift
            z = segment @ fwd
            inside = (z > 0) & (abs(segment @ r) < (r @ r)*z) & (abs(segment @ u) < (u @ u)*z)
            rejected["outside"] += int((~inside).sum())
            ids = ids[inside]
            if not len(ids):
                break
            segment = segment[inside]
            target = np.linalg.norm(segment, axis=1)
            hit, distance, _ = self.visible(mesh, eye, segment/target[:, None])
            gap = target-distance
            exact = (face[ids] == hit) & (abs(gap) < .001)
            blocked = (hit >= 0) & (face[ids] != hit) & (gap > .02)
            if dt == 1:
                seen[ids[blocked]] = self.tags[hit[blocked]]
            if dt == 5:
                witness[ids[blocked]] = self.tags[hit[blocked]]
            rejected["numerical_or_contact"] += int((~exact & ~blocked).sum())
            rejected["earlier_occlusion"] += int(blocked.sum()) if dt < 5 else 0
            # Age four needs five consecutive exact sightings through i-4,
            # followed by a blocker at i-5. A prior miss cannot be a blocker.
            ids = ids[exact]
        return np.stack((tag, witness, seen))


def trace_masks(live, args):
    frames = retained(live)
    cpu = CPU(args.embree)
    masks, rows = {}, []
    try:
        world = World(cpu, live, args.scene)
        try:
            for i in frames:
                audit = world.audit(i)
                masks[f"f{i}"], excluded = world.measure(i)
                rows.append(dict(frame=i, audit=audit, excluded=excluded))
                print(f"{i}   CPU ID errors {audit['id_errors']}   "
                      f"age four {np.count_nonzero(masks[f'f{i}'][1])}", flush=True)
            metadata = dict(version=2, layout=LAYOUT, geometry=geometry_key(live, args.scene),
                            resolution=[live.w, live.h], controls=[i for i in frames if i > REST],
                            cpu="Embree", embree=cpu.version, dll_sha256=cpu.sha256,
                            calibrated_live=str(args.live), seed=live.report["seed"],
                            rays=cpu.calls, alpha_rejections=world.alpha_rejections,
                            deepest_reject=world.max_rejects, builds=world.builds,
                            build_seconds=world.build_time, trace_seconds=world.cast_time,
                            rows=rows)
        finally:
            world.close()
    finally:
        cpu.close()
    return masks, metadata


def reload_masks(live, args):
    """The CPU witness is valid only for the exact geometry, poses and lens."""
    base = args.reuse
    data = json.loads((base/"witness.json").read_text(encoding="utf8"))
    path = base/"masks.npz"
    frames = retained(live)
    require(data.get("version") == 2, "retrace masks with the displacement-based witness")
    require(data["resolution"] == [live.w, live.h]
            and data["controls"] == [i for i in frames if i > REST]
            and [row["frame"] for row in data["rows"]] == list(frames),
            "different CPU witness resolution or negative controls")
    require(data["layout"] == LAYOUT
            and geometry_key(live, args.scene) == data["geometry"]
            and data["sha256"] == digest(path), "incompatible geometry or changed CPU masks")
    with np.load(path, allow_pickle=False) as saved:
        require(set(saved.files) == {f"f{i}" for i in frames}, "wrong CPU frames")
        masks = {key: saved[key] for key in saved.files}
    return masks, data


def check_masks(masks, live):
    frozen = None
    for i in retained(live):
        a = masks[f"f{i}"]
        require(a.shape == (3, live.h, live.w) and a.dtype == np.uint8 and a.max() <= LEAF,
                f"bad CPU mask at frame {i}")
        tag, blocker, onset = a
        require(not np.any((blocker != 0) & (onset != 0))
                and not np.any((tag == 0) & ((blocker != 0) | (onset != 0))),
                "inconsistent visibility")
        if i > REST:
            require(not blocker.any() and not onset.any(), "physical reveal on a frozen pose")
            if frozen is not None:
                require(np.array_equal(tag, frozen), "centre visibility changed during hold")
            frozen = tag


def check_live(live, scene, steps):
    """Verify all 183 pose records even when only keyframe payloads are kept."""
    r = live.report
    require(type(live.w) is int and type(live.h) is int and (live.w, live.h) in SIZES
            and (r["width"], r["height"]) == (live.w, live.h),
            "expected a 320 x 180, 960 x 540 or 1920 x 1080 analysis film")
    require(r["parts"][18:] == ["Emitter", "bark", "leaf"]
            and r["warmup"] == r["display"] == 0 and r["power"] == 1 and r["portal"]
            and Path(r["scene"]).resolve() == scene.resolve()
            and r["elder"] and Path(r["elder"]).resolve() == ELDER.resolve(),
            "expected the mapped room and full V01 takeover")
    require(len(live.frames) == len(steps), "incomplete takeover pose records")
    for i, (frame, want) in enumerate(zip(live.frames, steps)):
        got = frame["step"]
        require(not got["cut"] and got["gain"] is None and got["time"]["camera"] == 0,
                f"unexpected cut or override at {i}")
        for x, y in [(got, want), (got["time"], want["time"])]:
            for k in y.keys() - {"time"}:
                require(np.array_equal(np.float32(x[k]), np.float32(y[k])),
                        f"changed {k} at frame {i}")
        for field in ("axes", "light"):
            a = np.asarray(frame[field], dtype=float)
            require(a.shape == (4, 4) and np.isfinite(a).all(), f"bad {field} at frame {i}")
            if i > REST:
                require(frame[field] == live.frames[REST][field], f"moving {field} during hold")
    # Fail before tracing if a retained negative control or moving observation
    # is absent. The remaining buffers may be omitted by a sparse capture.
    for i in retained(live):
        path = live.path/f"{i:05d}.bin"
        require(path.is_file() and path.stat().st_size == 68*live.h*live.w,
                f"missing or incomplete analysis frame {path}")


def validate(live, refs, scene):
    steps = route(scene)
    check_live(live, scene, steps)
    for ref in refs:
        require((ref.w, ref.h) == (live.w, live.h), "reference resolution differs from analysis")
        verify(live, ref, steps, scene)
        r = ref.report
        require(r["warmup"] == r["display"] == r["coverage"] == 0 and not r["filter"]
                and r["primary_nee"] == r["bounce_nee"] == 1, "expected raw references")
    intervals = [(live.report["seed"], len(steps))]
    intervals.extend((ref.report["seed"], ref.report["samples"]) for ref in refs)
    ranges = sorted(intervals)
    require(all(type(s) is int and type(n) is int and 0 <= s < s+n <= 2**32 for s, n in ranges)
            and all(a+n <= b for (a, n), (b, _) in zip(ranges, ranges[1:])),
            "invalid or overlapping path seeds")
    return intervals


def grade(live, refs, masks):
    """Sum linear residuals and reference floors with the existing takeover metric."""
    samples = sum(r.report["samples"] for r in refs)
    names = ["miss"]+[s.split(" |")[0] for s in live.report["parts"]]
    post = names.index("Upright")
    totals = defaultdict(lambda: np.zeros(8))
    rows, peaks = [], []
    for i in retained(live):
        j = CHECK.index(min(i, REST))
        ref = sum(r.load(j)[0].astype(float)*r.report["samples"] for r in refs)/samples
        y = ref[..., :3] @ Y
        se = np.sqrt(np.maximum(0., ref[..., 3]-y**2)/(samples-1))
        den = np.maximum(.01, y)
        b = live.load(i)
        prediction = b[1, ..., :3] @ Y
        err = prediction-y
        tag, block, onset = masks[f"f{i}"]
        revealed = block > 0
        shade = (tag > 0) & (tag != PANEL) & (ref[..., :3].max(-1) < 1.)
        interior = shade & neighborhood(shade) & neighborhood(tag)
        which = "moving" if i < REST else "static"
        row = dict(frame=i)

        def score(name, mask):
            d = err[mask]
            e, sigma = np.abs(d), se[mask]
            low = b[1, ..., 3][mask] < 2.
            a = np.array([d.size, den[mask].sum(), e.sum(), d.sum(), sigma.sum(),
                          e[e > 3*sigma].sum(), low.sum(), e[low].sum()])
            totals[which+"/"+name] += a
            row[name] = metric(a)

        chosen = revealed & interior
        score("all", revealed)
        score("all_age0", onset > 0)
        score("post_to_lamp", (block == post) & (tag == PANEL))
        score("shaded", shade & revealed)
        score("interior", chosen)
        score("different_part", chosen & (tag != block))
        score("same_part", chosen & (tag == block))
        score("room", chosen & (tag < PANEL))
        score("tree", chosen & (tag > PANEL))
        score("post_to_interior", chosen & (block == post))
        for part in np.unique(tag[chosen]):
            score("receiver_"+names[part], chosen & (tag == part))
        # The current jittered primary is only a diagnostic after selecting
        # centre-ray observations. It never changes the selection.
        jittered = b[2, ..., 2].view("u4") & 65535
        score("different_primary", chosen & (tag != jittered))
        score("jitter_sees_lamp", chosen & (jittered == PANEL))
        rows.append(row)
        indices = np.flatnonzero(chosen)
        top = indices[np.argsort(abs(err.ravel()[indices]))[-12:]]
        for py, px in zip(*np.unravel_index(top, err.shape)):
            q = py, px
            peaks.append(dict(frame=i, x=int(px), y=int(py), receiver=names[tag[q]],
                              blocker=names[block[q]], jittered=names[jittered[q]],
                              live=float(prediction[q]), reference=float(y[q]),
                              delta=float(err[q]), reference_se=float(se[q])))
    require(all(totals["moving/"+k][0] for k in ("post_to_lamp", "tree", "room")),
            "missing dynamic control")
    return dict(summary={k: metric(a) for k, a in totals.items()}, rows=rows,
                largest=sorted(peaks, key=lambda a: abs(a["delta"]), reverse=True)[:12])


def write_json(path, data):
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, allow_nan=False)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new output directory")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--embree", type=Path, help="trusted absolute directory containing embree4.dll")
    mode.add_argument("--reuse", type=Path, help="prior traced output with masks.npz and witness.json")
    parser.add_argument("--trace-only", action="store_true",
                        help="trace and calibrate with --embree, without reading a reference film")
    parser.add_argument("--live", type=Path, required=True, help="takeover analysis film directory")
    parser.add_argument("--reference", type=Path, help="required for grading, omit for --trace-only")
    parser.add_argument("--also", type=Path, help="second independent reference film")
    parser.add_argument("--scene", type=Path, default=SCENE)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("output must be a new directory")
    if args.embree and not args.embree.is_absolute():
        parser.error("--embree requires an absolute directory")
    if args.trace_only:
        if not args.embree or args.reference or args.also:
            parser.error("--trace-only requires --embree and accepts no reference films")
    elif not args.reference:
        parser.error("--reference is required unless --trace-only is selected")
    start = perf_counter()
    live = Film(args.live, "Analysis")
    refs = [Film(path, "Reference") for path in (args.reference, args.also) if path]
    intervals = validate(live, refs, args.scene)
    masks, data = reload_masks(live, args) if args.reuse else trace_masks(live, args)
    check_masks(masks, live)
    result = None if args.trace_only else grade(live, refs, masks)
    args.out.mkdir(parents=True, exist_ok=False)
    if not args.reuse:
        path = args.out/"masks.npz"
        with path.open("xb") as f:
            np.savez_compressed(f, **masks)
        data["sha256"] = digest(path)
        data["elapsed"] = perf_counter()-start
        write_json(args.out/"witness.json", data)
    if args.trace_only:
        print(args.out/"witness.json", f"{live.w} x {live.h}", f"{data['elapsed']:.2f} s")
        return
    if "opaque_response" in live.report or "bark_response" in live.report:
        result.update(leaf_profile(live.report))
    result.update(scene=str(args.scene), live=str(args.live), refs=[str(r.path) for r in refs],
                  seed_counts=intervals, resolution=[live.w, live.h], geometry=data["geometry"],
                  controls=[i for i in retained(live) if i > REST],
                  witness=str(args.reuse or args.out), masks_sha256=data["sha256"],
                  calibrated_live=data["calibrated_live"], elapsed=perf_counter()-start)
    write_json(args.out/"scores.json", result)
    for key in ("moving/interior", "moving/different_part", "moving/same_part", "moving/room",
                "moving/tree", "moving/post_to_lamp", "static/all", "static/all_age0"):
        m = result["summary"][key]
        value = f"{m['absolute']:.3%}" if m["pixels"] else "no observations"
        print(key, m["pixels"], value)
    print(args.out/"scores.json", f"{result['elapsed']:.2f} s")


if __name__ == "__main__":
    main()
