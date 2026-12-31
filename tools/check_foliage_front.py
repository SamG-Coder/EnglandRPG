"""Evaluate a front-lit eye-height walk against two instantaneous V01 films."""

import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from check_foliage import TREE, same_input
from check_motion import Film, LEAF_NORMALS, Y, Visibility, leaf_profile, matched, neighborhood, require


def face_route():
    poses = []
    for i in range(120):
        u = min(i, 108)/108
        t = .5-.5*np.cos(2*np.pi*u)
        poses.append(dict(eye=[-2.85+1.62*t, -3.45+.32*t, 1.6],
                          aim=[-1.12+.22*t, -.3, 2.23+.26*t], fov=44.,
                          time=dict(wind=3.6*u, light=.2+.65*u)))
    return poses


def capture(args):
    folder = args.out
    folder.mkdir(exist_ok=True, parents=True)
    route = folder/"route.json"
    if route.exists():
        require(json.loads(route.read_text(encoding="utf8")) == face_route(), "route changed")
    else:
        route.write_text(json.dumps(face_route(), indent=2)+"\n", encoding="utf8")
    command = [args.exe.resolve(), TREE, "--validate", "--route", route, "--width", "192",
               "--height", "108", "--exposure", ".75", "--depth", "12"]
    if args.leaf_normals:
        command.extend(["--leaf-normals", args.leaf_normals])
    command.append("--sequence")
    if args.references:
        for name, seed in (("refA", 47001), ("refB", 88001)):
            subprocess.run([*command, folder/name, "--record", "reference", "--samples", "128",
                            "--seed", str(seed), "--batch", "8"], check=True)
    subprocess.run([*command, folder/args.label, "--temporal", "--record", "analysis",
                    "--display", args.display, "--coverage", str(args.coverage),
                    "--seed", str(args.seed),
                    "--nee", str(args.nee), "--bounce-nee", str(args.bounce_nee)], check=True)


def total(a):
    return a.sum(dtype=np.float64)


def grade(selection, output, target, half, delta, linked):
    a, b = output[selection], target[selection]
    require(a.size and total(b) > 0, "empty or unlit support")
    e = a-b
    denom = total(np.maximum(.01, b))
    track = selection & linked
    pairs = int(track.sum())
    return dict(pixels=int(a.size), mean=float(a.mean()), target=float(b.mean()),
                error=total(abs(e))/denom, bias=total(e)/total(b),
                l2=float(np.sqrt(total(e*e)/total(b*b))),
                noise=total(half[selection])/denom, linked_pairs=pairs,
                flicker=total(delta[track])/total(np.maximum(.01, target[track])) if pairs else None)


def split_error(folder, pair, film, refs, preview, target, half, masks):
    # Two independent live estimates with identical jitter. Independent
    # references permit subtracting their uncertainty in expectation.
    other = Film(folder/pair, "Analysis")
    matched(film, other)
    seed = other.report["seed"]
    require(seed != film.report["seed"] and seed % 65536 == film.report["seed"] % 65536,
            "use independent paths with the same primary jitter")
    require(all(other.report[k] == film.report[k] for k in
                ("coverage", "primary_nee", "bounce_nee", "display")), "pair settings differ")
    require(all(seed+len(film.frames) <= r.report["seed"]
                or seed >= r.report["seed"]+r.report["samples"] for r in refs),
            "paired run overlaps reference")
    second = np.empty_like(preview)
    for i in range(len(film.frames)):
        a, b = film.load(i), other.load(i)
        require(np.array_equal(a[2:].view('u4'), b[2:].view('u4')),
                f"paired primary observation differs at {i}")
        second[i] = b[1, ..., :3]@Y
    variance = .5*(preview-second)**2
    noise = half**2
    repeated = (.5*(preview+second)-target)**2-.5*variance-noise
    # Unclamped estimates can be negative on small or nearly exact patches.
    result = {"paired_seed": seed}
    for k in ("all", "leaf", "near", "far", "bark", "sweep"):
        mask = masks[k]
        denom = total(variance[mask])+total(noise[mask])+total(repeated[mask])
        if denom > 0.:
            result[k] = dict(paths=total(variance[mask])/denom, reference=total(noise[mask])/denom,
                             repeatable=total(repeated[mask])/denom)
    return result


def evaluate(folder, label, control=None, pair=None, leaf_normals=None):
    movie = Film(folder/label, "Analysis")
    profile = leaf_profile(movie.report, leaf_normals)
    if control:
        same_input(movie, Film(folder/control, "Analysis"))
    refs = [Film(folder/k, "Reference") for k in ("refA", "refB")]
    for ref in refs:
        matched(movie, ref)
    expected = face_route()
    require(len(movie.frames) == len(expected) and movie.report['display'] in (0, 2)
            and movie.report['parts'] == ['bark', 'leaf', 'Sweep', 'Emitter'], "unexpected walk")
    require(all(f.report['validation'] for f in [movie, *refs]), "validation required")
    require(refs[0].report['samples'] == refs[1].report['samples'], "unequal reference counts")
    spans = [(movie.report['seed'], len(expected))]
    spans.extend((r.report['seed'], r.report['samples']) for r in refs)
    spans.sort()
    require(all(a+n <= b for (a, n), (b, _) in zip(spans, spans[1:])), "shared random paths")

    shape = (len(expected), movie.h, movie.w)
    target, half, preview, raw, delta, depth = np.empty((6, *shape), dtype=np.float32)
    tag = np.empty(shape, dtype=np.uint8)
    flat, revealed, linked = np.zeros((3, *shape), dtype=bool)
    v = Visibility(movie.h, movie.w)
    delta[0] = 0.
    for i, frame in enumerate(movie.frames):
        step, pose = frame['step'], expected[i]
        require(all(np.allclose(step[k], pose[k]) for k in ('eye', 'aim', 'fov'))
                and all(np.isclose(step["time"][k], x) for k, x in pose['time'].items())
                and not step['cut'], f"unexpected camera or wind at {i}")
        a, b = [film.load(i)[0, ..., :3]@Y for film in refs]
        target[i] = .5*(a+b)
        half[i] = .5*abs(a-b)
        buf = movie.load(i)
        v.observe(buf, False)
        raw[i], preview[i] = buf[:2, ..., :3]@Y
        tag[i] = v.id & 65535
        depth[i] = v.depth
        flat[i] = neighborhood(v.id)
        revealed[i] = (v.age == 4) & flat[i]
        if i:
            linked[i] = v.same & flat[i] & flat[i-1][v.links]
            now = preview[i]-target[i]
            then = preview[i-1]-target[i-1]
            delta[i] = abs(now-then[v.links])
    require(np.isin(tag, [1, 2, 3]).all(), "unexpected hit")
    leaf = tag == 2
    masks = dict(all=tag > 0, interior=flat, bark=tag == 1, sweep=tag == 3,
                 leaf=leaf, leaf_interior=leaf & flat, near=leaf & (depth < 2.),
                 far=leaf & (depth >= 2.), reveal=revealed,
                 leaf_reveal=leaf & revealed, sweep_reveal=(tag == 3) & revealed)
    groups = {k: grade(mask, preview, target, half, delta, linked) for k, mask in masks.items()}
    # At rest the reference is constant. Stay on the same screen pixel.
    hold = leaf[109:] & leaf[108:-1]
    hold_mae = total(abs(np.diff(preview[108:], axis=0))[hold])
    stats = {k: movie.report[k] for k in ("width", "height", "depth", "seed", "exposure", "device",
                                         "driver_raw", "coverage", "primary_nee", "bounce_nee", "display")}
    stats.update(profile)
    stats.update(frame_count=len(expected), groups=groups, matched_control=control,
                 reference_seed_spp=[[r.report["seed"], r.report["samples"]] for r in refs],
                 leaf_hold_pairs=int(hold.sum()),
                 leaf_hold_flicker=hold_mae/total(np.maximum(.01, target[109:][hold])),
                 rays_per_pixel=(np.array([f["rays"] for f in movie.frames]).sum(0)/raw.size).tolist(),
                 raw_leaf_error=total(abs(raw[leaf]-target[leaf]))/total(np.maximum(.01, target[leaf])))
    if pair:
        stats["squared_error_share"] = split_error(
            folder, pair, movie, refs, preview, target, half, masks)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('label', help="recording name under --out")
    parser.add_argument('--out', type=Path, default=Path("out/foliage/front"))
    parser.add_argument('--exe', type=Path, help="record a new walk")
    parser.add_argument('--leaf-normals', choices=LEAF_NORMALS, help="record or require a leaf profile")
    parser.add_argument('--references', action="store_true", help="also record both references")
    parser.add_argument('--control', help="check for identical raw paths and guides")
    parser.add_argument('--coverage', type=int, default=4)
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--pair', help="repeat with independent paths and identical jitter")
    parser.add_argument('--nee', type=int, default=1)
    parser.add_argument('--bounce-nee', type=int, default=1)
    parser.add_argument('--display', choices=["final", "spatial"], default="final")
    options = parser.parse_args()
    if options.references and not options.exe:
        parser.error("--references needs --exe")
    if options.exe:
        capture(options)
    data = evaluate(options.out, options.label, options.control, options.pair, options.leaf_normals)
    (options.out/options.label/"front.json").write_text(
        json.dumps(data, indent=2, allow_nan=False)+"\n", encoding="utf8")
    print("part             pixels    abs Y      bias     noise   flicker")
    for key, item in data["groups"].items():
        flicker = "      n/a" if item["flicker"] is None else f"{item['flicker']:9.2%}"
        print(f"{key:15s} {item['pixels']:7d} {item['error']:8.2%} {item['bias']:+9.2%} "
              f"{item['noise']:8.2%} {flicker}")
    print(f"leaf hold {data['leaf_hold_flicker']:.2%}, rays per pixel {data['rays_per_pixel']}")
    if options.pair:
        print("leaf squared error fractions", data["squared_error_share"]["leaf"])
