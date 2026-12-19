"""Check all 183 takeover poses with bounded temporary storage.

Use --plan to inspect the inputs, --run EXE for explicit renderer work, or
--regrade to check the saved CPU evidence. All paths start at the project root.
The paired anchor references must be the 16 poses in check_takeover.CHECK.
The frozen paths begin at sample zero at each pose, independent of route index.
"""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from shutil import disk_usage
import subprocess
import tempfile
from time import perf_counter
from types import SimpleNamespace

import numpy as np

from motion_proof import (GEOMETRY, CONTROLS, Geometry, Response, Pair, Pose, REST,
                          extract, require, write)
import check_occlusion as oc
from check_motion import Film, match_leaves
from check_takeover import CHECK, ELDER, verify


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode("utf8")).hexdigest()


def check_profile(film, anchor, scene):
    a, b = film.report, anchor.report
    match_leaves(a, b)
    require(Path(a["scene"]).resolve() == scene.resolve() and Path(a["elder"]).resolve() == ELDER.resolve(),
            "wrong scene or elder")
    for k in ("version", "device", "driver_raw", "mode", "width", "height", "depth",
              "exposure", "reinhard", "power", "parts", "portal", "display", "samples",
              "seed", "temporal", "primary_nee", "bounce_nee", "coverage", "warmup", "rebuild"):
        require(a[k] == b[k], "different "+k)
    for k in ("vertices", "triangles", "blas_count", "opacity_level"):
        require(a["as"][k] == b["as"][k], "different "+k)
    require(a["validation"] and b["validation"] and not a["filter"], "unvalidated or filtered input")


def prepare(args):
    template = Film(args.control, "Analysis")
    anchors = [Film(p, "Reference") for p in (args.reference, args.also)]
    intervals = oc.validate(template, anchors, args.scene)
    check_profile(template, template, args.scene)
    for anchor in anchors:
        check_profile(anchor, anchor, args.scene)
    r = template.report
    require((r["primary_nee"], r["bounce_nee"], r["coverage"], r["as"]["opacity_level"]) == (16, 8, 4, 5)
            and r["leaf_normals"] == "surface" and r["depth"] == 12 and r["reinhard"]
            and r["exposure"] == float(np.float32(1.65)), "unexpected takeover profile")
    require(1 <= args.block <= 32, "block must be in [1,32]")
    steps = oc.route(args.scene)
    # The two anchor reports define the profile even when every
    # reference pose is retraced. Hash only reused images.
    borrowed = {}
    for film in anchors:
        if args.fresh:
            continue
        for j in range(len(CHECK)):
            p = film.path / f"{j:05d}.bin"
            require(p.is_file() and p.stat().st_size == 16*film.w*film.h, f"missing {p}")
            borrowed[str(p)] = oc.digest(p)
    spec = dict(version=1, block=args.block, intervals=intervals, geometry=list(GEOMETRY),
                controls=list(CONTROLS), parts=r["parts"], size=[template.w, template.h],
                device=r["device"], driver=r["driver_raw"], steps=steps,
                checked_poses=oc.geometry_key(template, args.scene),
                assets={str(p): oc.digest(p) for p in (args.scene, args.scene.with_suffix(".bin"),
                                                        args.scene.with_suffix(".maps"), ELDER)},
                anchors=[dict(path=str(f.path), report=oc.digest(f.path/"report.json")) for f in anchors],
                control=str(args.control), control_report=oc.digest(args.control/"report.json"),
                borrowed=borrowed, reused_poses=list(CHECK) if not args.fresh else [])
    if args.run:
        spec.update(exe=str(args.run), binary=oc.digest(args.run))
    # Persist seed intervals as JSON arrays so an interrupted run can
    # compare its complete case against a fresh input validation.
    return template, anchors, steps, json.loads(json.dumps(spec, allow_nan=False))


def confirm_pose(live, film, ids):
    require(len(ids) == len(film.frames), "wrong frame count")
    for j, i in enumerate(ids):
        for k in ("step", "axes", "light"):
            require(live.frames[i][k] == film.frames[j][k], f"different {k} on frame {i}")


def missing(indices, anchors):
    return sorted({min(i, REST) for i in indices} - set(anchors))


def check_assets(spec):
    for path, digest in spec["assets"].items():
        require(oc.digest(Path(path)) == digest, "asset changed during collection")


def analysis(tmp, args, template, steps, exe, indices):
    """Replay all 183 poses. Only selected readbacks persist until the next block."""
    common = [exe.resolve(), args.scene, "--elder", ELDER,
              "--width", str(template.w), "--height", str(template.h), "--depth", "12",
              "--leaf-normals", "surface", "--micromap", "5", "--exposure", "1.65",
              "--reinhard", "--validate", "--adapter", args.adapter]
    write(tmp/"live.json", steps)
    subprocess.run(common + ["--route", tmp/"live.json", "--sequence", tmp/"live",
                   "--temporal", "--record", "analysis", "--seed", str(template.report["seed"]),
                   "--nee", "16", "--bounce-nee", "8", "--coverage", "4",
                   "--keyframes", ",".join(map(str, indices))], check=True)
    live = Film(tmp/"live", "Analysis")
    check_profile(live, template, args.scene)
    confirm_pose(template, live, range(len(steps)))
    require(live.report.get("keyframes") == list(indices)
            and all((row["rays"] is not None) == (k in indices) for k, row in enumerate(live.frames)),
            "incorrect retained frames")
    return live, common


def capture(tmp, args, case, indices):
    template, anchors, steps, spec = case
    require(oc.digest(args.run) == spec["binary"], "renderer changed during collection")
    check_assets(spec)
    live, common = analysis(tmp, args, template, steps, args.run, indices)
    for f in anchors:
        verify(live, f, steps, args.scene)
    refs = {i: (anchors, k) for k, i in enumerate(spec["reused_poses"])}
    for i in {min(i, REST) for i in indices} & refs.keys():
        for film in anchors:
            p = film.path / f"{refs[i][1]:05d}.bin"
            require(oc.digest(p) == spec["borrowed"][str(p)], "anchor image changed")
    ids = missing(indices, refs)
    fresh = []
    if ids:
        write(tmp/"frozen.json", [steps[i] for i in ids])
        for j, source in enumerate(anchors):
            dest = tmp/f"frozen-{j}"
            subprocess.run(common + ["--route", tmp/"frozen.json", "--sequence", dest,
                           "--record", "reference", "--seed", str(source.report["seed"]),
                           "--samples", str(source.report["samples"]), "--batch", "8"], check=True)
            film = Film(dest, "Reference")
            check_profile(film, source, args.scene)
            confirm_pose(live, film, ids)
            fresh.append(film)
        refs.update({i: (fresh, j) for j, i in enumerate(ids)})
    return live, refs, fresh


def report_in(folder, path, dest):
    path = Path(path)
    require(path.parent == folder, "unexpected file path")
    with path.open("xb") as f:
        np.savez_compressed(f, **dest)
    return dict(path=path.name, sha256=oc.digest(path), bytes=path.stat().st_size)


def guides(buf):
    # Preserve the same strict current and expected hit inputs as
    # check_tree_energy. Packed previous XY is allowed to differ only
    # in a geometric trial, whose masks use independent CPU projection.
    hit = sha256(buf[3])
    hit.update(np.ascontiguousarray(buf[2, ..., 1:]))
    flow = np.ascontiguousarray(buf[2, ..., 0])
    require(np.isfinite(flow.view("<f2")).all(), "nonfinite previous flow")
    return dict(guides=hit.hexdigest(), flow=sha256(flow).hexdigest(), raw=sha256(buf[0]).hexdigest())


def observe(i, live, refs):
    films, j = refs[min(i, REST)]
    a, b = (f.load(j)[0].copy() for f in films)
    n, m = (f.report["samples"] for f in films)
    buf = live.load(i).copy()
    raw = dict(analysis=sha256(buf).hexdigest(), reference=[sha256(x).hexdigest() for x in (a, b)],
               **guides(buf))
    return buf, a, b, n, m, raw


def block(folder, case, start, stop, live, refs, fresh, cpu, world, response, previous):
    """Consume each frame immediately. The world caches six meshes across blocks."""
    world.film = live
    if start and response.old is None:
        # A resumed run recreates one predecessor. Reject any change before
        # using it for motion correction. It cannot affect the score twice.
        i = start - 1
        buf, a, b, n, m, raw = observe(i, live, refs)
        require(raw == previous, "resume predecessor differs from completed run")
        response.old = (Pose.read(buf, Pair(a, b, n, m), i, response.bark),
                        np.asarray(live.frames[i]["light"]))
    records = []
    for i in range(start, stop):
        buf, a, b, n, m, raw = observe(i, live, refs)
        frame = live.frames[i]
        response.add(i, buf, frame, a, b, n, m)
        row = dict(frame=i, payload=raw, sums=response.rows[-1], rays=frame["rays"])
        if i in GEOMETRY:
            before = cpu.calls, world.alpha_rejections
            audit = world.audit(i)
            masks, rejected = world.measure(i)
            data = extract(i, masks, buf, a, b, n, m)
            evidence = report_in(folder, folder/f"{i:05d}.npz", data)
            row.update(audit=audit, rejected=rejected, evidence=evidence,
                       cpu_rays=cpu.calls-before[0], alpha_rejections=world.alpha_rejections-before[1])
        records.append(row)
        print(f"verified {i:03d}  {sum(r['evidence']['bytes'] for r in records if 'evidence' in r)/1e6:.1f} MB retained", flush=True)
    for i, item in enumerate([live, *fresh]):
        write(folder/f"record-{i}.json", item.report)
    return dict(start=start, stop=stop, embree=cpu.version, dll=cpu.sha256, records=records,
                reports=[oc.digest(folder/f"record-{i}.json") for i in range(1+len(fresh))])


def blocks(spec):
    size = spec["block"]
    end = len(spec["steps"])
    for start in range(0, end, size):
        yield start, min(start+size, end)


def load_block(root, spec, start, stop):
    obj = read(root/f"{start:03d}.json")
    require(obj.get("sha256") == fingerprint({k: v for k, v in obj.items() if k != "sha256"}),
            "changed checkpoint contents")
    require(obj["case"] == fingerprint(spec) and obj["start"] == start and obj["stop"] == stop,
            "wrong block identity")
    require([r["frame"] for r in obj["records"]] == list(range(start, stop)),
            "incomplete or duplicated block")
    folder = (root/obj["folder"]).resolve(strict=True)
    require(folder.parent == root, "unexpected block directory")
    for k, h in enumerate(obj["reports"]):
        require(oc.digest(folder/f"record-{k}.json") == h, "changed recording report")
    return obj, folder


def read_saved(folder, row):
    info = row["evidence"]
    path = (folder/info["path"]).resolve(strict=True)
    require(path.parent == folder and path.stat().st_size == info["bytes"]
            and oc.digest(path) == info["sha256"], f"changed archive {path}")
    with np.load(path, allow_pickle=False) as z:
        data = dict(z)
    require(int(data["frame"]) == row["frame"], "archive frame mismatch")
    return data


def grade(root):
    spec = read(root/"case.json")
    require(spec["version"] == 1 and spec["geometry"] == list(GEOMETRY)
            and spec["controls"] == list(CONTROLS) and len(spec["steps"]) == REST+13,
            "unexpected case format")
    geom = Geometry(spec["parts"])
    resp = Response(spec["parts"], spec["intervals"][0][0])
    total, rays, rejected, id_errors, range_errors = 0, 0, 0, 0, 0
    for start, stop in blocks(spec):
        obj, folder = load_block(root, spec, start, stop)
        for row in obj["records"]:
            i = row["frame"]
            resp.merge(i, row["sums"])
            if i in GEOMETRY:
                data = read_saved(folder, row)
                require(list(data["samples"]) == [n for _, n in spec["intervals"][1:]]
                        and data["masks"].shape[1:] == tuple(reversed(spec["size"])),
                        "archive profile mismatch")
                geom.add(data)
                total += row["evidence"]["bytes"]
                rays += row["cpu_rays"]
                rejected += row["alpha_rejections"]
                id_errors += row["audit"]["id_errors"]
                range_errors += row["audit"]["range_over_1mm"]
    result = dict(case=fingerprint(spec), geometry=geom.report(), response=resp.report(),
                  archive_bytes=total, cpu_rays=rays, alpha_rejections=rejected,
                  id_errors=id_errors, range_over_1mm=range_errors)
    path = root/"scores.json"
    if path.exists():
        require(read(path) == result, "saved result disagrees with recomputation")
    else:
        write(path, result)
    for name in ("moving/interior", "moving/tree", "moving/room", "moving/post_to_lamp",
                 "static/all", "static/all_age0"):
        v = result["geometry"]["summary"][name]
        print(name, v["pixels"], v["absolute"])
    print("Pairs", result["response"]["frame_pairs"], "Archive", total, path)
    return result


def substitute(data, payload, buf):
    """Use only the archived physical witness and reference moments."""
    i = int(data["frame"])
    fingerprint_now = guides(buf)
    require(fingerprint_now["guides"] == payload["guides"], f"changed primary guides at {i}")
    selected = np.flatnonzero(data["masks"][1] | data["masks"][2])
    ids = buf[2, ..., 2].view("<u4").ravel()[selected] & 65535
    require(np.array_equal(ids, data["jittered"]), f"wrong primary at {i}")
    new = dict(data, rgba=buf[1].reshape(-1, 4)[selected], raw=buf[0].reshape(-1, 4)[selected],
               y=(buf[1, ..., :3] @ oc.Y).ravel()[selected])
    changed = {k: payload[k] != fingerprint_now[k] for k in ("raw", "flow")}
    return new, changed


def trial(args):
    root = args.out.resolve(strict=True)
    spec = read(root/"case.json")
    require(spec["version"] == 1 and spec["geometry"] == list(GEOMETRY)
            and spec["controls"] == list(CONTROLS) and len(spec["steps"]) == REST+13,
            "unexpected source case")
    require(read(root/"scores.json")["case"] == fingerprint(spec), "incomplete source archive")
    check_assets(spec)
    todo = list(oc.SPARSE_FRAMES if args.sparse else GEOMETRY)
    lookup = {}
    first = None
    for start, stop in blocks(spec):
        obj, folder = load_block(root, spec, start, stop)
        if first is None:
            first = read(folder/"record-0.json")
        for row in obj["records"]:
            if row["frame"] in todo:
                lookup[row["frame"]] = folder, row
    template = SimpleNamespace(report=first, frames=first["frames"], w=first["width"], h=first["height"])
    require(len(lookup) == len(todo), "missing trial archive frames")
    target = args.comparison.resolve()
    target.mkdir(parents=True, exist_ok=False)
    before, after = Geometry(spec["parts"]), Geometry(spec["parts"])
    changed = dict(raw=[], flow=[])
    source = args.trial or args.trial_live
    exe_hash = oc.digest(args.trial) if args.trial else None
    chunk = args.block if args.trial else len(todo)
    for start in range(0, len(todo), chunk):
        ids = todo[start:start+chunk]
        with tempfile.TemporaryDirectory(prefix="trial-", dir=target) as tmp:
            folder = Path(tmp).resolve(strict=True)
            require(folder.parent == target, "unexpected trial scratch directory")
            if args.trial:
                require(oc.digest(args.trial) == exe_hash, "trial executable changed")
                check_assets(spec)
                require(disk_usage(target).free > len(ids)*template.w*template.h*80, "trial disk space")
                live, _ = analysis(folder, args, template, spec["steps"], args.trial, ids)
            else:
                live = Film(args.trial_live, "Analysis")
                check_profile(live, template, args.scene)
                confirm_pose(template, live, range(len(spec["steps"])))
                require(set(ids).issubset(live.report.get("keyframes", range(len(live.frames)))),
                        "trial film does not contain requested support")
            write(target/f"record-{start:03d}.json", live.report)
            for i in ids:
                original, row = lookup[i]
                data = read_saved(original, row)
                require(list(data["samples"]) == [n for _, n in spec["intervals"][1:]]
                        and data["masks"].shape[1:] == (live.h, live.w), "wrong trial input profile")
                replacement, flags = substitute(data, row["payload"], live.load(i))
                before.add(data)
                after.add(replacement)
                for key, different in flags.items():
                    if different:
                        changed[key].append(i)
    result = dict(case=fingerprint(spec), frames=todo, source=str(source), binary=exe_hash,
                  unchanged_guide_pixels=template.h*template.w*len(todo),
                  changed_raw_frames=changed["raw"], changed_previous_xy_frames=changed["flow"],
                  baseline=before.report(), trial=after.report())
    write(target/"comparison.json", result)
    for name in ("moving/interior", "moving/room", "moving/tree", "moving/post_to_lamp"):
        a, b = [result[x]["summary"][name] for x in ("baseline", "trial")]
        print(name, a["pixels"], a["absolute"], b["absolute"])
    print("Raw changed on", len(changed["raw"]), "frames. Previous XY changed on", len(changed["flow"]))
    print(target/"comparison.json")
    return result


def run(args, case):
    template, anchors, steps, spec = case
    root = args.out.resolve()
    if args.resume:
        require(spec == read(root/"case.json"), "case, assets or executable changed")
    else:
        root.mkdir(parents=True, exist_ok=False)
        write(root/"case.json", spec)
    response = Response(spec["parts"], template.report["seed"])
    previous, completed = None, 0
    with closing(oc.CPU(args.embree)) as cpu, closing(oc.World(cpu, template, args.scene)) as world:
        for start, stop in blocks(spec):
            checkpoint = root/f"{start:03d}.json"
            if args.resume and checkpoint.exists():
                require(completed == 0, "non-contiguous restart history")
                obj, folder = load_block(root, spec, start, stop)
                require((obj["embree"], obj["dll"]) == (cpu.version, cpu.sha256),
                        "visibility library changed")
                for row in obj["records"]:
                    if row["frame"] in GEOMETRY:
                        read_saved(folder, row)
                    response.merge(row["frame"], row["sums"])
                    previous = row["payload"]
                continue
            since = perf_counter()
            ids = range(start-int(start > 0 and response.old is None), stop)
            limit = (68+2*16+80)*template.w*template.h*len(ids)
            require(disk_usage(root).free > limit, "insufficient temporary disk space")
            folder = Path(tempfile.mkdtemp(prefix=f"evidence-{start:03d}-", dir=root)).resolve()
            with tempfile.TemporaryDirectory(prefix="record-", dir=root) as work:
                tmp = Path(work).resolve(strict=True)
                require(tmp.parent == root and folder.parent == root, "unexpected scratch directory")
                live, refs, fresh = capture(tmp, args, case, ids)
                obj = block(folder, case, start, stop, live, refs, fresh, cpu, world, response, previous)
            obj.update(case=fingerprint(spec), folder=folder.name, elapsed=perf_counter()-since)
            obj["sha256"] = fingerprint(obj)
            write(checkpoint, obj)
            print(checkpoint, f"{obj['elapsed']:.2f} s", flush=True)
            completed += 1
            if args.limit and completed == args.limit and stop < len(steps):
                print("Partial run. Resume with the same options and --resume.")
                return
    grade(root)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument("--plan", action="store_true", help="verify anchors and print budget, no capture")
    action.add_argument("--run", type=Path, metavar="EXE", help="launch native renderer in blocks")
    action.add_argument("--regrade", action="store_true", help="read complete archived evidence on CPU")
    action.add_argument("--trial", type=Path, metavar="EXE", help="new analysis on archived support")
    action.add_argument("--trial-live", type=Path, help="existing analysis on archived support")
    p.add_argument("--comparison", type=Path, help="fresh directory for either trial mode")
    p.add_argument("--sparse", action="store_true", help="trial on 15 moving frames and two controls")
    p.add_argument("--scene", type=Path, default=Path("out/seated/grain.json"))
    p.add_argument("--control", type=Path, default=Path("out/hd/live"))
    p.add_argument("--reference", type=Path, default=Path("out/hd/refA"))
    p.add_argument("--also", type=Path, default=Path("out/hd/refB"))
    p.add_argument("--embree", type=Path, help="trusted absolute Embree directory for --run")
    p.add_argument("--block", type=int, default=12)
    p.add_argument("--limit", type=int, help="stop after N new blocks, for a short pilot")
    p.add_argument("--adapter", default="NVIDIA")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--fresh", action="store_true", help="retrace the 16 anchor pairs too")
    args = p.parse_args()
    if not args.run and (args.fresh or args.resume or args.limit is not None):
        p.error("--fresh, --resume and --limit require --run")
    if not (args.trial or args.trial_live) and (args.comparison or args.sparse):
        p.error("--comparison and --sparse require a trial")
    if args.trial or args.trial_live:
        if not args.comparison or not 1 <= args.block <= 32:
            p.error("a trial requires --comparison and block size 1 to 32")
        trial(args)
        return
    if args.regrade:
        grade(args.out.resolve(strict=True))
        return
    if args.run and (not args.embree or not args.embree.is_absolute()):
        p.error("--run needs an absolute --embree directory")
    if args.limit is not None and args.limit < 1:
        p.error("--limit must be positive")
    case = prepare(args)
    if args.run:
        run(args, case)
        return
    template, anchors, steps, spec = case
    missing_count = sum(len(missing(range(a, b), spec["reused_poses"])) for a, b in blocks(spec))
    estimate = sum(f.report["stats"][4]["mean"] for f in anchors)*missing_count
    print(f"{len(steps)} live, {missing_count} new paired frozen poses, {len(GEOMETRY)} CPU checks")
    print(f"{args.block*100*template.w*template.h/1e9:.3f} GB maximum regular block payload")
    print(f"{estimate/3.6e6:.2f} GPU h for references estimated from the sparse measurements")
    print("No files created")


if __name__ == "__main__":
    main()
