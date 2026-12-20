"""Measure the moving ewer against independent current and preceding films.

    python -B tools/studio/check_jug_motion.py ROOT live gate --embree D:/BlenderCLR/install/blender.shared

ROOT contains the dynamics.py reference, live replays and a second reference
called previous. Render previous exactly like reference, with cut=True at
motion.json indices 197, 209, 233 and 248 in that order. No GPU work here.

Errors use display luma on the 0-255 scale. The signed fraction of previous
contrast is a diagnostic, not an estimate of elapsed time. Spatial blur,
noise and highlights can also contribute to it. Pass --out for per-frame
scores and counts of errors over 20 codes toward or away from the old value.
The two inside rims are measured in screen coordinates even as the ewer
reverses direction. The final held pose provides a stationary comparison.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from check_dynamics import movie, report, require, target, verify
from dynamics import HEIGHT, MARKS, MOVING, WIDTH, routes
from verify_room import check_rig, intersector, load

# Exclude the two near-stationary endpoints. Test both directions of travel.
PREVIOUS = {k-1: i for i, k in enumerate(MOVING)}
HELD = MARKS["stop"][-1]
Y = np.array([.2126, .7152, .0722], dtype="f4")
JUG = "J01 | Ewer"


def silhouettes(scene, axes, steps, library):
    """Intersect a 4x4 sample grid per pixel with the native animated mesh."""
    meta, vertices, _, parts = load(scene)
    check_rig(meta, vertices, parts)
    faces = parts.pop(JUG)
    motion = next(p["motion"] for p in meta["parts"] if p["name"] == JUG)
    delta = np.asarray(motion["translation"])
    eye, forward, right, up = np.asarray(axes)[:, :3]
    # Project both endpoints of the translation to bound the whole sweep.
    points = vertices[np.unique(faces), :3] - eye
    rays = np.concatenate([points, points + delta])
    depth = rays @ forward
    require(depth.min() > 0., "jug behind camera")
    px = WIDTH * .5 * (1. + (rays @ right) / ((right @ right) * depth))
    py = HEIGHT * .5 * (1. - (rays @ up) / ((up @ up) * depth))
    crop = np.s_[int(py.min())-4:int(py.max())+5, int(px.min())-4:int(px.max())+5]
    require(all(0 <= s.start < s.stop <= n for s, n in zip(crop, (HEIGHT, WIDTH))),
            "jug outside the film")
    y, x = np.mgrid[crop]
    counts = {k: np.zeros(x.shape, dtype="u1") for k in (HELD, *MOVING, *PREVIOUS)}
    # Everything except the ewer stays fixed. Move the camera origin in
    # the ewer's local space and test depth against all actual occluders.
    xyz = vertices[:, :3]
    with intersector(xyz, faces, library) as jug, \
            intersector(xyz, np.concatenate(list(parts.values())), library) as room:
        for j, i in np.ndindex(4, 4):
            u = (x + (i + .5) / 4.) * 2. / WIDTH - 1.
            v = (y + (j + .5) / 4.) * 2. / HEIGHT - 1.
            rays = (forward + u[..., None]*right - v[..., None]*up).reshape(-1, 3)
            _, background = room(eye, rays)
            for k, count in counts.items():
                face, distance = jug(eye - steps[k]["prop"]*delta, rays)
                count += ((face >= 0) & (distance < background)).reshape(count.shape)
    return crop, counts


def measure(error, change):
    require(error.size > 0, "empty geometry mask")
    row = dict(pixels=int(error.size), mae=float(np.abs(error).mean()),
               p95=float(np.percentile(np.abs(error), 95)), bias=float(error.mean()))
    if change is not None:
        # Projection on the old-minus-new signal. Current truth scores
        # zero and a 25% mixture of preceding truth scores +0.25.
        strong = np.abs(change) > 30.
        d, e = change[strong], error[strong]
        require(d.size > 0, "no contrasting edge samples")
        directed = e * np.sign(d)
        row.update(contrasting=int(d.size), previous_fraction=float((e @ d) / (d @ d)),
                   toward_20=int((directed > 20.).sum()), away_20=int((directed < -20.).sum()))
    return row


def rims(now):
    # Horizontal excursion is about 3 pixels per step. The projected crop
    # has four empty columns on either side, so wrapped taps cannot contribute.
    return {"left_rim": (now >= 15) & np.roll(now <= 1, 3, axis=1),
            "right_rim": (now >= 15) & np.roll(now <= 1, -3, axis=1)}


def score(root, replay, crop, counts, current, previous):
    held = movie(root/replay, HELD)[crop] @ Y - current[HELD]
    rows = {HELD: {name: measure(held[mask], None) for name, mask in rims(counts[HELD]).items()}}
    pooled = {}
    for k in MOVING:
        error = movie(root/replay, k)[crop] @ Y - current[k]
        change = previous[k] - current[k]
        before, now = counts[k-1], counts[k]
        # Allow one outlying subpixel on each side of a transition.
        masks = {"reveal": (before >= 15) & (now <= 1),
                 "cover": (before <= 1) & (now >= 15),
                 "body": (before == 16) & (now == 16),
                 "background": (before == 0) & (now == 0), **rims(now)}
        rows[k] = {}
        for name, mask in masks.items():
            e = error[mask]
            d = change[mask] if name in ("reveal", "cover") else None
            rows[k][name] = measure(e, d)
            pooled.setdefault(name, []).append((e, d))
    rows["all"] = {}
    for name, samples in pooled.items():
        e, d = zip(*samples)
        row = measure(np.concatenate(e), None if d[0] is None else np.concatenate(d))
        rows["all"][name] = row
        detail = (f" previous {row['previous_fraction']:+.2%} on {row['contrasting']}"
                  if "previous_fraction" in row else "")
        if name in rows[HELD]:
            detail += f" held MAE {rows[HELD][name]['mae']:.3f}"
        print(f"{replay} {name:10s} {row['pixels']:6d}  MAE {row['mae']:.3f}"
              f"  p95 {row['p95']:.3f}{detail}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("replay", nargs="+")
    parser.add_argument("--embree", type=Path, required=True, help="trusted absolute Embree directory")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    ref, prior = report(args.root/"reference"), report(args.root/"previous")
    scene = Path(ref["scene"])
    steps, _, slots = routes(json.loads(scene.read_bytes()))
    for name in args.replay:
        live = report(args.root/name)
        verify(live, ref, steps, slots)
        verify(live, prior, steps, PREVIOUS)
        axes = ref["frames"][slots[MOVING[0]]]["axes"]
        require(all(live["frames"][k]["axes"] == axes for k in (HELD, *MOVING, *PREVIOUS)),
                "expected fixed camera during jug motion")
    crop, counts = silhouettes(scene, axes, steps, args.embree)
    current = {k: target(args.root/"reference", slots[k], ref["exposure"])[crop] @ Y
               for k in (HELD, *MOVING)}
    previous = {k: target(args.root/"previous", PREVIOUS[k-1], prior["exposure"])[crop] @ Y
                for k in MOVING}
    rows = {n: score(args.root, n, crop, counts, current, previous) for n in args.replay}
    if args.out:
        with args.out.open("x", encoding="utf8") as out:
            json.dump(rows, out, allow_nan=False, indent=2)


if __name__ == "__main__":
    main()
