"""Stream the 1100 by 900 front-lit V01 study. No frame interpolation or age score."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from check_foliage import TREE
from check_foliage_front import face_route, total
from check_motion import Film, Visibility, Y, leaf_profile, matched, neighborhood, ratio, require

REST = 108
POSES = (20, 21, 54, 55, 58, 59, 91, 92, REST)
KEEP = POSES + (109, 110, 119)
PARTS = ["bark", "leaf", "Sweep", "Emitter"]
SOURCES = (47001, 88001)
FLOOR = .01


def check_rays(film, selected):
    rays = np.array([film.frames[i]["rays"] for i in selected])
    require(rays.shape == (len(selected), 4) and rays.dtype.kind in "iu" and
            (rays >= 0).all() and (rays[:, 0] >= film.w*film.h*film.report["samples"]).all()
            and rays.sum(0).tolist() == film.report["ray_totals_for_captured_frames"],
            f"ray counts differ for {film.path}")


def check_live(film):
    expected = face_route()
    require(len(film.frames) == len(expected), "expected the full 120-step replay")
    require(film.report.get("keyframes") == list(KEEP), "wrong retained indices")
    for i, (frame, pose) in enumerate(zip(film.frames, expected)):
        step = frame["step"]
        require(not step["cut"] and step["gain"] is None and
                step["time"]["camera"] == step["time"]["rigid"] == 0, f"override at {i}")
        for got, want in ((step, pose), (step["time"], pose["time"])):
            for k in want.keys()-{"time"}:
                require(np.array_equal(np.float32(got[k]), np.float32(want[k])), f"bad {k} at {i}")
        eye = np.asarray(pose["eye"])
        forward = pose["aim"]-eye
        forward /= np.linalg.norm(forward)
        right = np.cross(forward, [0., 0., 1.])
        right *= np.tan(np.radians(pose["fov"])*.5)/np.linalg.norm(right)
        up = np.cross(right, forward)*film.h/film.w
        axes, light = np.asarray(frame["axes"]), np.asarray(frame["light"])
        require(axes.shape == light.shape == (4, 4) and np.isfinite(light).all()
                and np.allclose(axes[:, :3], [eye, forward, right, up], rtol=0, atol=1e-6)
                and np.array_equal(axes[:, 3], [1, 0, 0, 0]), f"bad axes or light at {i}")
        if i > REST:
            require(all(frame[k] == film.frames[REST][k] for k in ("step", "axes", "light")),
                    f"moving hold at {i}")
        require((frame["rays"] is not None) == (i in KEEP), f"readback mismatch at {i}")
        updates = [0, 1] if i == 0 else [2, 1] if i <= REST else [0, 0]
        require(frame["updates"] == updates, f"incorrect geometry updates at {i}")
    check_rays(film, KEEP)


def validate(film, refs, control, size, samples):
    require(len(refs) == 2, "two independent references required")
    for f in [film, *refs] + ([control] if control else []):
        r = f.report
        require((f.w, f.h) == size and (r["width"], r["height"]) == size, "incorrect film size")
        require(r["validation"] and not r["filter"] and r["warmup"] == r["display"] == 0 and
                r["depth"] == 12 and r["power"] == 1 and r["exposure"] == .75 and
                not r["reinhard"] and not r["portal"] and not r["elder"] and r["parts"] == PARTS and
                Path(r["scene"]).resolve() == TREE.resolve(), "unexpected V01 study settings")
        require(leaf_profile(r, "surface") == leaf_profile(film.report) and
                all(r[k] == film.report[k] for k in ("device", "driver_raw", "reinhard", "ray_order")),
                "film profiles differ")
        a = r["as"]
        require(r["update_order"] == ["blas", "tlas"] and
                (a["vertices"], a["triangles"], a["blas_count"], a["deforming_blas"]) ==
                (202725, 234461, 4, 2) and all(a[k] == film.report["as"][k]
                for k in ("opacity_level", "opacity_unique", "opacity_bytes")),
                "geometry or opacity mismatch")
    check_live(film)
    seed = film.report["seed"]
    require(type(seed) is int and 0 <= seed < 2**32, "invalid analysis seed")
    used = {(seed+i) % 2**32 for i in range(len(film.frames))}
    for f, start in zip(refs, SOURCES):
        r = f.report
        require((r["samples"], r["seed"], r["primary_nee"], r["bounce_nee"], r["coverage"]) ==
                (samples, start, 1, 1, 0) and len(f.frames) == len(POSES), "incorrect raw profile")
        require(used.isdisjoint(range(start, start+samples)), "shared path seeds")
        used.update(range(start, start+samples))
        check_rays(f, range(len(POSES)))
        for i, ref in zip(POSES, f.frames):
            for k in ("step", "light", "axes", "updates"):
                require(ref[k] == film.frames[i][k], f"reference {k} differs at {i}")
    if control:
        matched(film, control)
        check_live(control)
        require(all(film.report[k] == control.report[k] for k in ("seed", "primary_nee", "bounce_nee")),
                "control sampling differs")


def adjacent(mask):
    """Cross-neighbour test, ignoring positions beyond the image."""
    out = np.zeros_like(mask)
    out[1:] |= mask[:-1]
    out[:-1] |= mask[1:]
    out[:, 1:] |= mask[:, :-1]
    out[:, :-1] |= mask[:, 1:]
    return out


def masks_for(tag):
    leaf, bark, sweep = tag == 2, tag == 1, tag == 3
    require((leaf | bark | sweep).all(), "studio misses or emitter hits")
    return dict(all=tag > 0, leaf=leaf, bark=bark, sweep=sweep,
                leaf_edge=leaf & adjacent(~leaf), bark_edge=bark & adjacent(~bark),
                leaf_bark=leaf & adjacent(bark), leaf_sweep=leaf & adjacent(sweep),
                bark_leaf=bark & adjacent(leaf), bark_sweep=bark & adjacent(sweep))


def score(values):
    count, ref, mass, bias, absolute, noise, raw, pairs, delta, paired = values
    return dict(pixels=int(count), error=ratio(absolute, mass), bias=ratio(bias, ref),
                noise=ratio(noise, mass), raw_error=ratio(raw, mass), linked_pairs=int(pairs),
                flicker=ratio(delta, paired))


def fixed_pixel(fixed, switches, phase, masks, tag, ids, image, then, mass):
    """Separate the same-tag screen comparison from subpixel hit changes."""
    delta = abs(image-then)
    same = ids == tag
    for name, mask in masks.items():
        take = mask & same
        fixed[phase, name] += (take.sum(), total(delta[take]), total(mass[take]))
    old, new = ids & 65535, tag & 65535
    changed = old != new
    include = dict(screen=masks["all"], changed=changed,
                   changed_bark=changed & ((old == 1) | (new == 1)),
                   changed_leaf_sweep=changed & (old != 1) & (new != 1))
    for name, take in include.items():
        switches[phase, name] += (take.sum(), total(delta[take]), total(mass[take]))


def summarize(entries, phase):
    return {k: dict(pairs=int(n), flicker=ratio(e, mass))
            for (p, k), (n, e, mass) in entries.items() if p == phase}


def evaluate(film, refs, control=None, size=(1100, 900), samples=256):
    validate(film, refs, control, size, samples)
    sums = {name: defaultdict(lambda: np.zeros(10)) for name in ("moving", "held")}
    fixed = defaultdict(lambda: np.zeros(3))
    switches = defaultdict(lambda: np.zeros(3))
    v = Visibility(film.h, film.w)
    previous = anchor = None
    steps = []
    for i in KEEP:
        j = POSES.index(min(i, REST))
        a, b = (f.load(j)[0, ..., :3] @ Y for f in refs)
        target, half = .5*(a+b), .5*abs(a-b)
        mass = np.maximum(FLOOR, target)
        buf = film.load(i)
        if control:
            other = control.load(i)
            for k in (0, 2, 3):
                require(np.array_equal(buf[k].view("<u4"), other[k].view("<u4")),
                        f"raw input or guide plane {k} changed at {i}")
            del other
        raw, image = buf[:2, ..., :3] @ Y
        error = image-target
        contiguous = previous is not None and previous[0]+1 == i
        v.observe(buf, cut=not contiguous)
        del buf
        flat = neighborhood(v.id)
        masks = masks_for(v.id & 65535)
        part = "moving" if i < REST else "held"
        if contiguous:
            _, prior, old_error, old_flat, old_tag = previous
            # Exactly the same interior support as the full front-lit checker.
            linked = v.same & flat & old_flat[v.links]
            delta = abs(error-old_error[v.links])
            steps.append((i-1, i))
        for name, mask in masks.items():
            row = sums[part][name]
            err = error[mask]
            row[:7] += (err.size, total(target[mask]), total(mass[mask]), total(err),
                        total(abs(err)), total(half[mask]), total(abs(raw[mask]-target[mask])))
            if contiguous:
                take = linked & mask
                row[7:] += (take.sum(), total(delta[take]), total(mass[take]))
        if i > REST:
            # The final gap is compared against the first frozen pose, never against 110.
            then, ids = (prior, old_tag) if contiguous else anchor
            phase = "adjacent" if contiguous else "endpoint"
            fixed_pixel(fixed, switches, phase, masks, v.id, ids, image, then, mass)
        if i == REST:
            anchor = image, v.id
        previous = i, image, error, flat, v.id

    info = {k: film.report[k] for k in ("device", "driver_raw", "width", "height", "seed", "depth",
                                        "primary_nee", "bounce_nee", "coverage", "exposure", "ray_order")}
    counts = np.array(film.report["ray_totals_for_captured_frames"])
    info.update(leaf_profile(film.report))
    info.update(retained=KEEP, frozen_poses=POSES, reference_seed_spp=[[s, samples] for s in SOURCES],
                matched_control=str(control.path) if control else None, consecutive_pairs=steps,
                rays_per_pixel=(counts/(len(KEEP)*film.w*film.h)).tolist(), floor=FLOOR,
                groups={k: score(x+sums["held"][k]) for k, x in sums["moving"].items()})
    for section, group in sums.items():
        info[section] = {k: score(x) for k, x in group.items()}
    info["held_transitions"] = {}
    for phase in ("adjacent", "endpoint"):
        info[phase] = summarize(fixed, phase)
        info["held_transitions"][phase] = summarize(switches, phase)
    return info


def write_routes(root):
    """Prepare route inputs without starting the renderer or replacing existing files."""
    route = face_route()
    root.mkdir(parents=True, exist_ok=True)
    for name, poses in (("route", route), ("frozen", [route[i] for i in POSES])):
        dst = root / f"{name}.json"
        if dst.exists():
            require(json.loads(dst.read_text(encoding="utf8")) == poses, f"route changed at {dst}")
        else:
            with dst.open("x", encoding="utf8") as stream:
                json.dump(poses, stream, indent=2, allow_nan=False)
                stream.write("\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("version", nargs="?", help="analysis recording name under --root")
    p.add_argument("--write-routes", action="store_true", help="only prepare route.json and frozen.json")
    p.add_argument("--root", type=Path, default=Path("out/native_front"))
    p.add_argument("--control", help="require bit-identical raw inputs and guides")
    p.add_argument("--output", type=Path, help="new JSON file for complete results")
    args = p.parse_args()
    if args.write_routes:
        if args.version or args.control or args.output:
            p.error("--write-routes only takes --root")
        write_routes(args.root)
        return
    if not args.version:
        p.error("provide an analysis recording name or --write-routes")
    movie = Film(args.root/args.version, "Analysis")
    refs = [Film(args.root/k, "Reference") for k in ("refA", "refB")]
    control = Film(args.root/args.control, "Analysis") if args.control else None
    data = evaluate(movie, refs, control)
    if args.output:
        with args.output.open("x", encoding="utf8") as dst:
            json.dump(data, dst, allow_nan=False, indent=2)

    def fmt(v):
        return "      --" if v is None else f"{v:8.2%}"

    print("moving           pixels    abs Y      bias     noise  linked  hold abs  hold end")
    for name, g in data["moving"].items():
        print(f"{name:13} {g['pixels']:9}", *map(fmt, (g["error"], g["bias"], g["noise"],
              g["flicker"], data["adjacent"][name]["flicker"], data["endpoint"][name]["flicker"])))
    print("rays/px", np.round(data["rays_per_pixel"], 3))


if __name__ == "__main__":
    main()
