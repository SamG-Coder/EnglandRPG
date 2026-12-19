"""Compare native one-path films on two devices, with optional shadow controls.

Run from the project root. This reads existing analysis films and launches no
GPU work. Signed differences are second device minus first. Neither is truth.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_motion import Film, LAMP, Visibility, Y, matched, neighborhood, require
from check_foliage_rays import geometry, covered, dot


def check_pair(left, right, same_device=False):
    matched(left, right)
    a, b = left.report, right.report
    require(a["validation"] and b["validation"], "validation was disabled")
    require((a["device"] == b["device"]) == same_device, "unexpected device pairing")
    require(a["as"]["deforming_blas"] == b["as"]["deforming_blas"], "different deforming geometry")
    for key in ("scene", "elder", "seed", "filter", "display", "temporal", "warmup",
                "rebuild", "coverage", "portal", "primary_nee", "bounce_nee", "ray_order"):
        require(a[key] == b[key], f"different {key}")
    require(len(left.frames) > 0, "no frames")
    for i, (x, y) in enumerate(zip(left.frames, right.frames)):
        require(x["updates"] == y["updates"], f"different geometry updates at frame {i}")
    for film in (left, right):
        counts = np.array([frame["rays"] for frame in film.frames])
        require(counts.shape == (len(film.frames), 4) and np.all(counts >= 0)
                and np.array_equal(counts.sum(0), film.report["ray_totals_for_captured_frames"]),
                f"incomplete ray counts at {film.path}")


def device(film):
    r = film.report
    return dict(device=r["device"], driver=r["driver_raw"], memory=r["memory"],
                opacity_level=r["as"]["opacity_level"], triangles=r["as"]["triangles"],
                rays=r["ray_totals_for_captured_frames"])


def motion(frame):
    xy = np.ascontiguousarray(frame[2, ..., 0])
    return xy.view("<f2").reshape(*xy.shape, 2).astype("f")


def weighted(numerator, denominator):
    total = denominator.sum(dtype="d")
    return float(numerator.sum(dtype="d")/total) if total else None


def compare(a, b, control=None):
    check_pair(a, b)
    if control:
        check_pair(a, control, True)
        require(a.report["as"]["opacity_level"] > 0 == control.report["as"]["opacity_level"]
                and a.report["driver_raw"] == control.report["driver_raw"], "invalid mask control")
    va, vb = [Visibility(a.h, a.w) for _ in range(2)]
    digest = [sha256(), sha256()]
    depth, mv, rgb, surface, shade, stable = [], [], [], [], [], []
    previous = prior_inside = None
    count, unequal, bad_depth, bad_motion = 0, 0, 0, 0
    for i, pose in enumerate(a.frames):
        x, y = a.load(i), b.load(i)
        if control:
            name = f"{i:05d}.bin"
            require((a.path/name).read_bytes() == (control.path/name).read_bytes()
                    and pose["rays"] == control.frames[i]["rays"],
                    f"mask changed film or ray counts at {i}")
        cut = pose["step"]["cut"]
        for v, f, h in zip((va, vb), (x, y), digest):
            v.observe(f, cut)
            h.update(f)
        equal = va.id == vb.id
        count += equal.size
        unequal += int((~equal).sum())
        hit = equal & (va.id > 0)
        z = abs(va.depth-vb.depth)
        d = np.linalg.norm(motion(x)-motion(y), axis=-1)
        depth.append(z[hit])
        mv.append(d[hit])
        bad_depth += int((hit & (z > .001)).sum())
        bad_motion += int((hit & (d > .1)).sum())
        # Keep every pixel in the main statistics, including unmatched hits.
        values = np.stack([x[:2, ..., :3], y[:2, ..., :3]]).astype("d")
        rgb.append(values)
        surface.append(np.where(equal, va.id & 65535, 0))
        # A symmetric mask for interior comparisons. Exclude edge mixtures
        # receiving emitter radiance even if the central primary hit a wall.
        inside = hit & (z <= .001) & ((va.id & LAMP) == 0)
        inside &= values[:, 1].max(axis=(0, 3)) < 1.
        inside &= neighborhood(va.id) & neighborhood(vb.id) & neighborhood(inside)
        shade.append(inside)
        now = values @ Y
        if previous is not None and not cut:
            sy, sx = va.links
            ty, tx = vb.links
            link = inside & va.same & vb.same & (sy == ty) & (sx == tx) & prior_inside[sy, sx]
            # Both devices must point back to the same valid preceding pixel.
            sy, sx = sy[link], sx[link]
            delta = now[:, :, link]-previous[:, :, sy, sx]
            stable.append(np.stack([abs(delta[1]-delta[0]), np.maximum(.01, now[0][:, link])]))
        previous, prior_inside = now, inside
    values = np.stack(rgb, axis=2)
    shade, ids = np.stack(shade), np.stack(surface)
    depth, mv = np.concatenate(depth), np.concatenate(mv)
    require(len(mv) and shade.any(), "no joint hit or shaded interior")
    out = dict(first=device(a), second=device(b), shape=[len(a.frames), a.h, a.w],
               pixels=count, tag_disagreements=unequal,
               matching_hits=len(depth), range_gt_1mm=bad_depth, range_peak_m=float(depth.max()),
               motion_gt_point1px=bad_motion, motion_peak_px=float(mv.max()),
               motion_p999_px=float(np.quantile(mv, .999)), interior_pixels=int(shade.sum()),
               linear_and_guide_sha256=[h.hexdigest() for h in digest],
               identical_mask_control=True if control else None)
    jumps = np.concatenate(stable, axis=2) if stable else np.empty((2, 2, 0))
    out["motion_links"] = jumps.shape[-1]
    for j, name in enumerate(("raw", "reconstructed")):
        x, y = values[:, j]
        v, u = x @ Y, y @ Y
        error = u-v
        ab = abs(error)
        loc = tuple(map(int, np.unravel_index(np.argmax(ab), ab.shape)))
        energy = weighted((x-y)**2, x*x)
        require(energy is not None, f"empty {name} film on {a.path}")
        stats = dict(rgb_l2=energy**.5, y_abs=weighted(ab, v),
                     y_bias=weighted(error, v), y_abs_p999=float(np.quantile(ab, .999)),
                     y_gt_point1=int((ab > .1).sum()), peak_fyx=loc, peak_y=[v[loc], u[loc]],
                     interior_abs=weighted(ab[shade], np.maximum(.01, v[shade])),
                     linked_abs=weighted(*jumps[:, j]))
        stats["parts"] = {}
        for label, part in enumerate(a.report["parts"], start=1):
            subset = ids == label
            if subset.any():
                stats["parts"][part] = dict(pixels=int(subset.sum()),
                    y_abs=weighted(ab[subset], v[subset]), y_bias=weighted(error[subset], v[subset]),
                    y_gt_point1=int((ab[subset] > .1).sum()))
        out[name] = stats
    return out


def scramble(n):
    x = np.asarray(n, dtype="u4")
    with np.errstate(over="ignore"):
        x = (x ^ (x >> 16))*np.uint32(0x7feb352d)
        x = (x ^ (x >> 15))*np.uint32(0x846ca68b)
    return x ^ (x >> 16)


def first_sample(x, y):
    """First direct light sample for one proposal, seed 1, frame 0."""
    tile = (x >> 3)+((y >> 3) << 16)
    key = scramble(tile ^ scramble(1))
    rank = ((x & 1) | ((y & 1) << 1) | ((x & 2) << 1) | ((y & 2) << 2)
            | ((x & 4) << 2) | ((y & 4) << 3))
    a, b, v = 0, 0, 1 << 31
    for j in range(6):
        bit = (rank >> j) & 1
        a ^= bit << (31-j)
        b ^= bit*v
        v ^= v >> 1
    return [((k ^ shift) >> 8)/2**23-1. for k, shift in
            ((a, key), (b, scramble(key ^ 0xf9216aec)))]


def direct(film, pixels):
    """Reconstruct the camera and emitter sample on the matte studio sweep."""
    r, frame = film.report, film.frames[0]
    require(r["depth"] == r["primary_nee"] == r["seed"] == 1 and not r["portal"]
            and frame["step"]["time"]["wind"] == 0. and r["parts"][2] == "Sweep"
            and Path(r["scene"]).name == "V01.treegen", "expect V01 in its rest pose")
    eye, forward, right, up = np.array(frame["axes"])[:, :3]
    center, u, v, radiance = np.array(frame["light"])[:, :3]
    y, x = np.unravel_index(pixels, (film.h, film.w))
    # Halton index 2. The measured primary range and normal are the only
    # inputs from hardware intersections. No light sample or visibility is read.
    ray = (forward+np.outer((x+.25)*2/film.w-1, right)
           - np.outer((y+np.float32(2/3))*2/film.h-1, up))
    guide = film.load(0)[3, y, x]
    origin = eye+ray*(guide[:, 3]/np.linalg.norm(ray, axis=1))[:, None]
    k, l = first_sample(x.astype("u4"), y.astype("u4"))
    delta = center+np.outer(k, u)+np.outer(l, v)-origin
    distance = np.linalg.norm(delta, axis=1)
    direction = delta/distance[:, None]
    normal = np.cross(u, v)
    incident = np.maximum(0., dot(guide[:, :3], direction))
    solid_angle = 4*np.maximum(0., -direction@normal)/distance**2
    y_clear = ((radiance*[.32, .315, .30])@Y)*incident*solid_angle/np.pi
    return origin, direction, distance, y_clear


class Tree:
    """Finite segments through the original wind-zero TGE1 triangles."""
    def __init__(self):
        vertices, self.uv, self.faces, self.ids, self.alpha = geometry()
        tris = vertices[self.faces]
        self.lo, self.hi = tris.min(1), tris.max(1)
        self.minimum, self.maximum = self.lo.min(0), self.hi.max(0)
        self.a, b, c = tris.transpose(1, 0, 2)
        self.u, self.v = b-self.a, c-self.a

    def test(self, origin, ray, distance):
        # Cull by the entire tree, then by each triangle's box before
        # evaluating double-precision ray/triangle determinants.
        inv = np.divide(1., ray, out=np.full(3, 1e100), where=ray != 0.)
        left, right = (self.minimum-origin)*inv, (self.maximum-origin)*inv
        if np.minimum(left, right).max() > np.maximum(left, right).min():
            return "outside"
        near, far = .000025, distance-.00005
        k = slice(None)
        for axis in range(3):
            a, b = (self.lo[k, axis]-origin[axis])*inv[axis], (self.hi[k, axis]-origin[axis])*inv[axis]
            n = np.maximum(near, np.minimum(a, b))
            f = np.minimum(far, np.maximum(a, b))
            keep = n <= f
            k = k[keep] if axis else np.flatnonzero(keep)
            near, far = n[keep], f[keep]
        p = np.cross(ray, self.v[k])
        det = dot(self.u[k], p)
        q = origin-self.a[k]
        s = np.cross(q, self.u[k])
        with np.errstate(invalid="ignore", divide="ignore"):
            x, y, t = dot(q, p)/det, dot(s, ray)/det, dot(self.v[k], s)/det
        hit = (x >= 0) & (y >= 0) & (x+y <= 1) & (t > .000025) & (t < distance-.00005)
        if not hit.any():
            return "clear"
        x, y, k = x[hit], y[hit], k[hit]
        if (self.ids[k] == 1).any():
            return "bark"
        weights = np.column_stack((1-x-y, x, y))
        st = np.einsum("ij,ijk->ik", weights, self.uv[self.faces[k]])
        return "leaf" if covered(self.alpha, st).any() else "cutout"


def sweep(a, b, probe):
    check_pair(a, b)
    require(a.report["depth"] == 1 and a.report["primary_nee"] == 1
            and a.report["parts"][2] == "Sweep", "need depth-one studio pair")
    counts = []
    diagnostic = None
    for i in range(len(a.frames)):
        x, y = a.load(i), b.load(i)
        same = (x[2, ..., 2].view("u4") == 3) & (y[2, ..., 2].view("u4") == 3)
        x, y = x[0, ..., :3][same]@Y, y[0, ..., :3][same]@Y
        lost = (x > .01) & (y < .00001)
        gained = (y > .01) & (x < .00001)
        counts.append([int(same.sum()), int(lost.sum()), int(gained.sum())])
        if not i and probe:
            pixels = np.flatnonzero(same)
            o, d, t, expected = direct(a, pixels)
            tree = Tree()
            clear = (x > .01) & (y > .01)
            blocked = (x < .00001) & (y < .00001) & (expected > .01)
            diagnostic = {}
            for name, mask in [("lost", lost), ("gained", gained), ("clear", clear), ("blocked", blocked)]:
                chosen = np.flatnonzero(mask)
                if name in ("clear", "blocked"):
                    chosen = chosen[::max(1, len(chosen)//125)]
                hits = Counter(tree.test(o[j], d[j], t[j]) for j in chosen)
                error = abs(np.maximum(x, y)[chosen]-expected[chosen])
                diagnostic[name] = dict(tested=len(chosen), segments=dict(hits),
                                        matches_clear=int((error < .00001).sum()),
                                        dominant_x=int((abs(d[chosen]).argmax(1) == 0).sum()))
    return dict(frame0=counts[0], total=np.sum(counts, axis=0).tolist(), first_sample=diagnostic)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path, help="parent directory of the first device's films")
    parser.add_argument("second", type=Path, help="equivalent directory on the other device")
    parser.add_argument("--case", nargs="+", choices=("slit", "glass", "elder", "combined"),
                        default=["slit", "glass", "elder", "combined"])
    parser.add_argument("--control", type=Path, help="first device with micromaps off, both tree films")
    parser.add_argument("--sweep", action="store_true", help="depth-one elder sweep comparison only")
    parser.add_argument("--probe", action="store_true", help="CPU shadow audit on the first sweep frame")
    parser.add_argument("--out", type=Path, help="optional new JSON report")
    args = parser.parse_args()
    require(not args.probe or args.sweep, "use --probe with --sweep")
    data = {}
    for name in (["elder"] if args.sweep else args.case):
        a, b = [Film(path/name, "Analysis") for path in (args.first, args.second)]
        if args.sweep:
            data[name] = sweep(a, b, args.probe)
            print(name, "common Sweep pixels, lit to dark, dark to lit", data[name])
            continue
        control = None
        if args.control and name in ("elder", "combined"):
            control = Film(args.control/name, "Analysis")
        data[name] = s = compare(a, b, control)
        print(name, s["pixels"], "tag differences", s["tag_disagreements"],
              "same-tag distance > 1 mm", s["range_gt_1mm"], "links", s["motion_links"])
        for mode in ("raw", "reconstructed"):
            u = s[mode]
            print(f"  {mode} RGB L2 {u['rgb_l2']:.5%}, Y bias {u['y_bias']:+.5%}, "
                  f"|Y| > .1 {u['y_gt_point1']}, linked difference {u['linked_abs']}")
    if args.out:
        with args.out.open("x", encoding="utf8") as dst:
            json.dump(data, dst, indent=2, allow_nan=False)
            dst.write("\n")


if __name__ == "__main__":
    main()
