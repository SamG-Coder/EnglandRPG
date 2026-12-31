"""Test missed subpixel surfaces and count actual rays without timing claims.

Keep the original failure coordinates fixed by deriving them from the first
primary observation and the 7x7 search / probe policy under review. Assess a
new renderer on those same positions, even if its current policy is different.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

import numpy as np

from check_foliage import TREE, route
from check_foliage_rays import Picker, probes
from check_motion import Film, Y, matched, require


def cases():
    steps = route()
    return {"authored": {"time": {}},
            "near": dict(eye=[-.71, -2.19, 4.54], aim=[-.54, -1.57, 4.1], fov=34, time={}),
            "walk": steps[0], "turn": steps[54]}


def capture(exe, folder, name, steps, width=192, height=108, mode="analysis", samples=1):
    stem = folder/name
    if exe:
        path = folder/(name+".json")
        path.write_text(json.dumps(steps, indent=2)+"\n", encoding="utf8")
        opts = (["--batch", "8", "--seed", "97001", "--samples", str(samples)]
                if mode == "reference" else ["--temporal"])
        subprocess.run([exe.resolve(), TREE, "--validate", "--route", path, "--sequence", stem,
                        "--record", mode, "--width", str(width), "--height", str(height),
                        "--depth", "12", *opts], check=True, stdout=subprocess.DEVNULL)
    if mode == "timing":
        data = json.loads((stem/"report.json").read_text(encoding="utf8"))
        require((data["width"], data["height"], data["samples"]) == (width, height, 1)
                and len(data["frames"]) == 1 and data["validation"], "expected one timed frame")
        return data["frames"][0]["rays"]
    return Film(stem, mode.capitalize())


def neighbourhood(a, r):
    return np.lib.stride_tricks.sliding_window_view(
        np.pad(a, r, mode="edge"), (2*r+1, 2*r+1))


def support(film, back):
    """Re-evaluate the baseline probe policy against the actual triangles."""
    guide = film.load(0)
    tag = guide[2, ..., 2].view('<u4') & 65535
    depth = guide[3, ..., 3]
    n = neighbourhood(tag, 1)
    edge = ((n != tag[..., None, None]) |
            (abs(neighbourhood(depth, 1)-depth[..., None, None]) >
             .035*depth[..., None, None])).any((2, 3))
    leaf = (n == 2).any((2, 3))
    lamp = (n == 4).any((2, 3))
    require(np.isin(tag, [1, 2, 4 if back else 3]).all(), "unexpected background")
    count = np.where(lamp | (leaf & back), np.where(leaf, 32, np.where(edge, 64, 16)),
                     np.where(edge, np.where(leaf, 2, 4), 0))
    absent = {i: ~(neighbourhood(tag, 3) == i).any((2, 3)) for i in (1, 2, 3)}
    # The walked pose sees the lamp through the tree, so a gap can be
    # evaluated explicitly. The authored pose instead sees the grey sweep.
    want = absent[1] | absent[2] | (False if back else absent[3])
    picker = Picker(film)
    hits = []
    for k in [2, 4, 16, 32, 64]:
        idx = np.flatnonzero(want & (count == k))
        pattern = probes(k)
        for block in np.array_split(idx, max(1, k*len(idx)//7000)):
            if not block.size:
                continue
            xy = np.tile(pattern, (len(block), 1))
            q = np.repeat(block, k)
            ids, z = picker.trace(q, xy)
            if not back:
                ids[ids == 4] = 3
            for i, bad in absent.items():
                mask = (ids == i) & bad.ravel()[q]
                for pixel, sub, t in zip(q[mask], xy[mask], z[mask]):
                    hits.append((int(pixel % film.w), int(pixel//film.w), i, sub, t, k))
    return picker, hits, int(count.sum())


def spots(film, picker, hits, back):
    """Narrow the native lens onto representative fragments without a tag."""
    frame = film.frames[0]
    eye, fw, right, up = np.array(frame["axes"])[:, :3]
    used = Counter()
    pixels = Counter(item[:3] for item in hits)
    base = np.indices((5, 5)).reshape(2, -1).T-2
    # Test the footprint plus a margin for finite precision and lens roll.
    offsets = base*(.000016/np.linalg.norm(right)*film.w*.5/2)
    for (x, y, tag), count in pixels.most_common():
        if used[tag] >= 12:
            continue
        for xx, yy, k, sub, t, n in hits:
            if (x, y, tag) != (xx, yy, k):
                continue
            ids, depth = picker.trace(np.full(len(offsets), x+film.w*y), offsets+sub)
            if not back:
                ids[ids == 4] = 3
            if not np.all(ids == tag) or (tag != 3 and abs(depth-t).max() > .15):
                continue
            u, v = (np.array([x, y])+sub)/[film.w, film.h]*2-1
            direction = fw+u*right-v*up
            pose = dict(time=frame["step"]["time"], eye=eye.tolist(),
                        aim=(eye+direction*5.).tolist(), fov=1.)
            yield dict(x=x, y=y, tag=tag, sub=sub.tolist(), probes=n, absent=count, pose=pose)
            used[tag] += 1
            break


def measure(exe, folder):
    counts, results, targets = {}, {}, []
    for name, step in cases().items():
        counts[name] = capture(exe, folder, "counts-"+name, [step], 1920, 1080, "timing")
        if name not in ("authored", "walk"):
            continue
        film = capture(exe, folder, name, [step])
        ref = capture(exe, folder, name+"-ref", [step], mode="reference", samples=8192)
        matched(film, ref)
        require(film.report["seed"] == 1 and ref.report["samples"] == 8192
                and film.report["validation"] and ref.report["validation"], "bad control")
        back = name == "walk"
        picker, hits, expected = support(film, back)
        observed = film.load(0)[1, ..., :3]@Y
        truth = ref.load(0)[0, ..., :3]@Y
        result = dict(baseline_probes=expected, actual_probes=film.frames[0]["rays"][-1])
        for tag, label in ((1, "bark"), (2, "leaf"), (3, "Sweep")):
            pixels = [(x, y) for x, y, k, *_ in hits if k == tag]
            if not pixels:
                continue
            x, y = np.array(sorted(set(pixels))).T
            u, t = observed[y, x], truth[y, x]
            result[label] = dict(missing=len(pixels), affected=len(t),
                                 preview=float(u.mean()), reference=float(t.mean()),
                                 mae=float(abs(u-t).mean()))
        results[name] = result
        for item in spots(film, picker, hits, back):
            x, y = item["x"], item["y"]
            targets.append(dict(camera=name, preview=float(observed[y, x]),
                                pixel=float(truth[y, x]), **item))

    poses = [t.pop('pose') for t in targets]
    require(poses, "no witnesses")
    test = capture(exe, folder, "witness", poses, 1025, 1)
    energy = capture(exe, folder, "witness-ref", poses, 1025, 1, "reference", 1024)
    matched(test, energy)
    for i, t in enumerate(targets):
        tag = int(test.load(i)[2, 0, 512, 2].view('<u4') & 65535)
        require(tag == t['tag'], f"unexpected surface at {i}")
        t["narrow"] = float(energy.load(i)[0, 0, 512, :3]@Y)
    report = dict(ray_order=test.report["ray_order"], rays_1080p=counts, probes=results,
                  targets=targets)
    (folder/"support.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n",
                                       encoding="utf8")
    print(json.dumps(results, indent=2))
    print("narrowest witness", targets[0])
    print("1080p coverage", {k: v[-1] for k, v in counts.items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--exe", type=Path, help="record fresh controls in an empty folder")
    args = p.parse_args()
    if args.exe:
        args.folder.mkdir(exist_ok=True, parents=True)
        require(not any(args.folder.iterdir()), "use an empty output folder")
    measure(args.exe, args.folder)
