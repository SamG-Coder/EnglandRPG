"""Grade transient shadow defects on the mapped room's short approach.

The last pose has a high-sample, independent native reference. The remaining
frames test continuity. Only the explicitly requested legacy probe analysis
assumes a subpixel pattern. Scores always use the captured display bytes.
"""

import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from check_rounded import counts as room_counts
from check_motion import Film, LEAF_NORMALS, Y, leaf_profile, match_leaves, matched, require
from walk_route import route


ROOM = Path("out/grain/grain.json")
TREE = Path("fixtures/elder/V01.treegen")
ROI = np.s_[335:405, :160]
SIZE = 720, 405
FLOOR, MARGINS, BOARD = 4, 5, 13
START, FINAL = 104, 115


def render(exe, live, reference, poses, seed, new_reference, leaf_normals=None, scene=ROOM):
    common = [exe.resolve(), scene, "--elder", TREE, "--width", "720", "--height", "405",
              "--exposure", "1.65", "--reinhard", "--validate", "--depth", "12"]
    if leaf_normals:
        common.extend(["--leaf-normals", leaf_normals])
    for dst, frames, flags in [
        (live, poses, ["--seed", str(seed), "--record", "analysis", "--temporal",
                       "--nee", "16", "--bounce-nee", "8", "--coverage", "4"]),
        (reference, poses[-1:], ["--seed", "230000", "--record", "reference",
                                 "--samples", "2048", "--batch", "8"]),
    ]:
        if dst == reference and not new_reference:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        path = dst.with_name(dst.name+".json")
        with path.open("x", encoding="utf8") as stream:
            json.dump(frames, stream, allow_nan=False)
        subprocess.run([*common, "--sequence", dst, "--route", path, *flags], check=True)


def recorded_path(value):
    # Windows captures can use either separator. Also accept them on other hosts.
    return Path(value.replace("\\", "/")).resolve()


def check_inputs(live, reference, poses, scene=None):
    vertices, triangles = room_counts(scene or ROOM, True)
    a, b = live.report, reference.report
    match_leaves(a, b)
    require((live.w, live.h) == SIZE and len(live.frames) == len(poses)
            and len(reference.frames) == 1, "expected 12 frames and a final reference")
    for key in ("scene", "elder"):
        require(a[key] and b[key] and recorded_path(a[key]) == recorded_path(b[key]),
                f"mismatched {key}")
    for key in ("width", "height", "parts", "depth",
                "exposure", "reinhard", "power", "portal"):
        require(a[key] == b[key], f"mismatched {key}")
    for key in ("triangles", "vertices", "blas_count"):
        require(a["as"][key] == b["as"][key], f"geometry mismatch at {key}")
    require(a["as"]["triangles"] == triangles and a["as"]["vertices"] == vertices
            and (scene is None or recorded_path(a["scene"]) == scene.resolve())
            and recorded_path(a["elder"]).name == TREE.name
            and recorded_path(a["scene"]).name == ROOM.name,
            "expected the mapped opening and full V01")
    require(a["depth"] == 12 and a["display"] == 0 and a["power"] == 1.
            and a["reinhard"] and np.isclose(a["exposure"], 1.65) and a["portal"]
            and a["primary_nee"] == 16 and a["bounce_nee"] == 8, "wrong live profile")
    require(b["samples"] >= 2048, "reference too short")
    require(b["primary_nee"] == b["bounce_nee"] == 1, "wrong reference profile")
    require(max(a["seed"]+len(poses), b["seed"]+b["samples"]) <= 2**32,
            "wrapping sample indices")
    require(a["seed"]+len(poses) <= b["seed"] or b["seed"]+b["samples"] <= a["seed"],
            "overlapping sample indices")
    for i, (frame, pose) in enumerate(zip(live.frames, poses, strict=True)):
        step = frame["step"]
        require(not step["cut"] and step["gain"] is None and step["fov"] == pose["fov"],
                f"unexpected cut, gain or lens at {i}")
        for key in ("eye", "aim"):
            require(np.allclose(step[key], pose[key], atol=2.e-6, rtol=0.), f"wrong {key} at {i}")
        for key, value in pose["time"].items():
            require(abs(step["time"][key]-value) < 2.e-6, f"wrong {key} at {i}")
    for key in ("axes", "light", "step"):
        require(live.frames[-1][key] == reference.frames[0][key], f"mismatched final {key}")


def display(film, i):
    return np.memmap(film.path/f"{i:05}.bin", "u1", "r", offset=film.w*film.h*64,
                     shape=(film.h, film.w, 4))[..., :3] @ Y


def tone(rgb, ev):
    """Apply the same shoulder and sRGB transfer. Do not round the reference."""
    c = rgb*2.**ev
    c = c/(1.+c)
    return (255*np.where(c <= .0031308, c*12.92, 1.055*c**(1/2.4)-.055)) @ Y


def score(live, reference, control):
    if control:
        matched(live, control)
        require(live.report["seed"] == control.report["seed"], "different live seed")
        for i in range(len(live.frames)):
            f, g = live.load(i), control.load(i)
            require(f[0].tobytes() == g[0].tobytes() and f[2:].tobytes() == g[2:].tobytes(),
                    f"raw or primary guide changed at {i}")
    i = len(live.frames)-1
    t = live.load(i)
    ref = reference.load(0)[0][ROI]
    target = tone(ref[..., :3], live.report["exposure"])
    y = ref[..., :3] @ Y
    err = np.sqrt(np.maximum(0., ref[..., 3]-y*y)/(reference.report["samples"]-1))
    estimated = t[1][ROI][..., :3] @ Y
    part = t[2][ROI][..., 2].view("<u4") & 65535
    require(np.isin(part, (FLOOR, MARGINS, BOARD)).all(), "unexpected primary in crop")
    u = display(live, i)[ROI]
    delta = u-target
    masks = dict(crop=np.ones_like(u, bool), margins=part == MARGINS, floor=part == FLOOR,
                 board=part == BOARD)
    if control:
        before = display(control, i)[ROI]
        masks["old_black"] = before == 0
        masks["old_bright"] = before > 40
    result = {}
    for key, mask in masks.items():
        if not mask.any():
            continue
        d = delta[mask]
        linear = estimated[mask] - y[mask]
        result[key] = dict(pixels=int(mask.sum()), black=int((u[mask] == 0).sum()),
                           over_40=int((u[mask] > 40).sum()),
                           abs_10=int((abs(d) >= 10).sum()), abs_16=int((abs(d) >= 16).sum()),
                           bias=float(d.mean()), mae=float(abs(d).mean()),
                           p999=float(np.percentile(abs(d), 99.9)), peak=float(abs(d).max()),
                           linear_bias=float(linear.mean()), linear_mae=float(abs(linear).mean()),
                           reference_se=float(err[mask].mean()))
    return result


def movement(live):
    """Nearest previous primary at a similar range at a floor or chip edge.

    There is no reference for the eleven transitions. This diagnostic also
    sees legitimate variation in the light, subpixel coverage and shading.
    """
    errors = []
    y, x = np.mgrid[335:405, :160]
    previous_id = previous_depth = previous_code = None
    for i in range(len(live.frames)):
        frame = live.load(i)
        hit = frame[2]
        ident = hit[..., 2].view("<u4") & 65535
        code = display(live, i)
        if i:
            mv = np.ascontiguousarray(hit[ROI][..., 0]).view("<f2").reshape(*x.shape, 2)
            dx, dy = np.rint(mv).astype(int).transpose(2, 0, 1)
            sx, sy = x+dx, y+dy
            inside = (sx >= 0) & (sy >= 0) & (sx < live.w) & (sy < live.h)
            rows = sy.clip(0, live.h-1), sx.clip(0, live.w-1)
            depth = hit[ROI][..., 1]
            now, before = ident[ROI], previous_id[rows]
            valid = inside & (abs(previous_depth[rows]-depth) < .012*depth)
            valid &= np.isin(now, (FLOOR, MARGINS)) & np.isin(before, (FLOOR, MARGINS))
            valid &= (now == MARGINS) | (before == MARGINS)
            errors.append(abs(code[ROI]-previous_code[rows])[valid])
        previous_id, previous_depth, previous_code = ident, frame[3, ..., 3], code
    delta = np.concatenate(errors)
    require(delta.size, "no moving margin samples")
    return dict(links=len(delta), change=float(delta.mean()), peak=float(delta.max()),
                delta_10=int((delta >= 10).sum()), delta_16=int((delta >= 16).sum()))


def room_mesh():
    scene = json.loads(ROOM.read_text(encoding="utf8"))
    binary = ROOM.with_suffix(".bin")
    v = np.fromfile(binary, "<f4", count=scene["vertices"]*16).reshape(-1, 16)
    tri = np.fromfile(binary, "<u4", offset=scene["vertices"]*64).reshape(-1, 3)
    tags = np.repeat(np.arange(1, len(scene["parts"])+1),
                     [p["triangles"] for p in scene["parts"]])
    return scene, v, tri, tags


def trace_roi(live, index, offsets, mesh):
    """Nearest static room hits in this patch for each subpixel offset.

    Use homogeneous frustum bounds for candidate culling, then determinant
    intersections in double precision. The moving panel, shutter and tree
    are outside this floor-facing patch. Cross-check every primary.
    """
    _, v, tri, tags = mesh
    eye, f, r, up = np.array(live.frames[index]["axes"])[:, :3]
    xyz = v[:, :3]-eye
    w, h = live.w, live.h
    sx, sy = xyz@r/(r@r), xyz@up/(up@up)
    z = xyz@f
    tx, ty = (sx+z)*(.5*w), (z-sy)*(.5*h)
    inside = ((z[tri].max(1) > 0) & (tx[tri].max(1) >= 0)
              & ((tx-160*z)[tri].min(1) <= 0) & ((ty-335*z)[tri].max(1) >= 0)
              & ((ty-405*z)[tri].min(1) <= 0))
    t, ids = tri[inside], tags[inside]
    require(set(np.unique(ids)) <= {1, FLOOR, MARGINS, BOARD} and (z[t] > 0).all(),
            "unexpected geometry in this local test")
    screen = np.stack((tx[t]/z[t], ty[t]/z[t]), axis=2)
    lo = np.maximum(np.floor(screen.min(1)).astype(int), (0, 335))
    hi = np.minimum(np.ceil(screen.max(1)).astype(int), (160, 405))
    span = np.maximum(hi-lo, 0)
    count = span.prod(1)
    candidate = np.repeat(np.arange(len(t)), count)
    j = np.arange(len(candidate))-(np.cumsum(count)-count)[candidate]
    x = lo[candidate, 0]+j % span[candidate, 0]
    y = lo[candidate, 1]+j//span[candidate, 0]
    row = x+(y-335)*160
    a, b, c = xyz[t].transpose(1, 0, 2)
    crosses = np.stack([np.cross(b, c), np.cross(c, a), np.cross(a, b)], axis=1)
    det = np.einsum("ij,ij->i", a, crosses[:, 0])
    for dx, dy in offsets:
        ray = f-r+up+(x+dx)[:, None]*(2*r/w)-(y+dy)[:, None]*(2*up/h)
        ray /= np.linalg.norm(ray, axis=1)[:, None]
        weights = np.einsum("ijk,ik->ij", crosses[candidate], ray)
        den = weights.sum(1)
        ok = (((weights >= 0).all(1) | (weights <= 0).all(1)) & (det[candidate]*den > 0))
        dist = det[candidate[ok]]/den[ok]
        depth = np.full(160*70, np.inf)
        np.minimum.at(depth, row[ok], dist)
        require(np.isfinite(depth).all(), "missing CPU hit")
        hit = depth[row[ok]] == dist
        first = np.empty(len(depth), int)
        first[row[ok][hit]] = np.flatnonzero(ok)[hit]
        yield ids[candidate[first]], depth, eye+ray[first]*depth[:, None], t[candidate[first]]


def jitter(n):
    def radical(base, i):
        f, value = 1., 0.
        while i:
            f /= base
            value += f*(i % base)
            i //= base
        return value
    return np.array([radical(base, (n & 65535)+1) for base in (2, 3)])


def witness(x, y, tag, depth, sub, ids, ranges, offset):
    """Identify the coverage shader's selected source, or an unsupported ray."""
    if ids[y, x] == tag and abs(ranges[y, x]-depth) < .012*depth:
        return x, y
    for radius in (1, 3):
        candidates = []
        for j in range(max(0, y-radius), min(ids.shape[0], y+radius+1)):
            for i in range(max(0, x-radius), min(ids.shape[1], x+radius+1)):
                if ids[j, i] == tag:
                    delta = [i-x, j-y]+offset-sub
                    dz = (ranges[j, i]-depth)/depth
                    candidates.append((delta@delta+2.e4*dz*dz, i, j))
        if candidates:
            return min(candidates, key=lambda entry: entry[0])[1:]
    return None


def previous(live, positions):
    """Map each static stem footprint back into the preceding display frame."""
    i = len(live.frames)-2
    eye, f, right, up = np.array(live.frames[i]["axes"])[:, :3]
    rel = positions-eye
    z = rel@f
    x = np.floor((1+rel@right/(right@right)/z)*live.w/2).astype(int)
    y = np.floor((1-rel@up/(up@up)/z)*live.h/2).astype(int)
    good = (x >= 0) & (y >= 0) & (x < live.w) & (y < live.h) & (z > 0)
    rows = y.clip(0, live.h-1), x.clip(0, live.w-1)
    prev = live.load(i)
    ids = prev[2, ..., 2].view("<u4")[rows] & 65535
    expected = np.linalg.norm(rel, axis=1)
    good &= (np.isin(ids, (FLOOR, MARGINS))
             & (abs(prev[3, ..., 3][rows]-expected) < .012*expected))
    return np.where(good, display(live, i)[rows], np.nan)


def scramble(u):
    u = ((u ^ (u >> 16))*0x7feb352d) & 0xffffffff
    u = ((u ^ (u >> 15))*0x846ca68b) & 0xffffffff
    return u ^ (u >> 16)


def shifted_set(x, y, sequence, domain):
    """The exact v37 24-bit camera-tile net for direct and BSDF proposals."""
    key = scramble(((x >> 3)+((y >> 3) << 16)) ^ scramble(sequence ^ domain))
    if domain:
        x, y = y, x
    rank = sum(((x >> j) & 1 | ((y >> j) & 1) << 1) << (2*j) for j in range(3))
    count = 1 if domain else 16
    for i in range(rank*count, (rank+1)*count):
        a, b, m = key, scramble(key ^ 0xf9216aec), 1 << 31
        for j in range(11):
            if i & (1 << j):
                a ^= 1 << (31-j)
                b ^= m
            m ^= m >> 1
        yield np.array([a >> 8, b >> 8])/16777216.


def first_ray(x, y, sequence, eye, pos, normal, material):
    """Sample the initial outgoing direction for the opaque margin materials."""
    state = scramble((y*SIZE[0]+x) ^ scramble(sequence))
    # Consume jitter and the two 2-D samples before the scattering choice.
    for _ in range(7):
        state = (state*747796405+2891336453) & 0xffffffff
    h = (((state >> ((state >> 28)+4)) ^ state)*277803737) & 0xffffffff
    event = ((h ^ (h >> 22)) >> 8)/16777216.
    def unit(v):
        return v/np.linalg.norm(v)
    n = unit(normal.astype(float))
    tangent = unit(np.cross([0, 0, 1] if abs(n[2]) < .99 else [0, 1, 0], n))
    basis = np.stack([tangent, np.cross(n, tangent), n], axis=1)
    u, v = next(shifted_set(x, y, sequence, 0x1e35a7bd))
    a, b = np.sqrt(u)*np.array([np.cos(2*np.pi*v), np.sin(2*np.pi*v)])
    require(np.all(material[:, 12:16] == [0, 0, -1, 0])
            and np.all(material[:, [3, 7]] == material[0, [3, 7]]), "unexpected margin material")
    if event >= material[0, 7]:
        return "diffuse", basis @ [a, b, np.sqrt(1-u)]
    wo = unit(eye-pos)
    p, q, r = material[:, :3]
    geom = unit(np.cross(q-p, r-p))
    require((geom@wo)*(geom@(2*(n@wo)*n-wo)) > .01, "expected uncorrected glossy normal")
    scale = np.array([material[0, 3]**2]*2+[1.])
    view = unit((basis.T@wo)*scale)
    t = unit(np.cross([0, 0, 1], view))
    w = .5*(1+view[2])
    b = (1-w)*np.sqrt(1-a*a)+w*b
    m = t*a+np.cross(view, t)*b+np.sqrt(max(0., 1-a*a-b*b))*view
    half = basis @ unit(m*scale)
    return "glossy", 2*(wo@half)*half-wo


def direct_blockers(x, y, sequence, pos, light, gate, geometry):
    """A single opaque blocker suffices. Only test static room triangles."""
    center, u, v = np.array(light)[:3, :3]
    require(u[0] > 0 and v[2] > 0 and center[1] > pos[1], "unexpected panel orientation")
    extent = np.array([u[0], v[2]])
    offset = (pos-center)[[0, 2]]/extent
    opening = np.array(gate["center"])-pos
    half = np.array(gate["half_size"])
    ratio = (center[1]-pos[1])/(opening[1]+np.array([-.5, .5])*gate["thickness"])
    lo = np.maximum(-1., np.max(offset+ratio[:, None]*(opening[[0, 2]]-half)/extent, 0))
    hi = np.minimum(1., np.min(offset+ratio[:, None]*(opening[[0, 2]]+half)/extent, 0))
    area = np.prod(np.maximum(0., (hi-lo)*.5))
    a, b, c = (geometry-pos).transpose(1, 0, 2)
    cross = np.stack([np.cross(b, c), np.cross(c, a), np.cross(a, b)], axis=1)
    det = np.einsum("ij,ij->i", a, cross[:, 0])
    blocked = 0
    for s, t in shifted_set(x, y, sequence, 0):
        if area < 1.e-5 or area >= .9999:
            d = np.array([s, t])*2.-1.
        elif s < .96:
            d = lo+(hi-lo)*[s/.96, t]
        else:
            d = 2.*np.array([(s-.96)/.04, t])-1.
        ray = center+d[0]*u+d[1]*v-pos
        w = np.einsum("ijk,k->ij", cross, ray)
        den = w.sum(1)
        hit = ((w >= 0).all(1) | (w <= 0).all(1)) & (det*den > 0)
        frac = det[hit]/den[hit]
        blocked += int(((frac > .00002) & (frac < .99998)).any())
    return blocked


def provenance(live):
    """Diagnose the original four-probe v37 capture of this particular pose."""
    i = len(live.frames)-1
    require(live.report["seed"] == 105 and live.report["coverage"] == 4,
            "legacy provenance requires the original capture")
    t = live.load(i)
    ids, ranges = t[2, ..., 2].view("<u4") & 65535, t[3, ..., 3]
    shown = display(live, i)[ROI].ravel()
    keys = np.flatnonzero((shown == 0) | (shown > 40))
    require(len(keys) == 29, "use the v37 baseline for legacy probe diagnostics")
    initial = jitter(live.report["seed"]+i)
    k = np.arange(4)
    probes = (np.stack((k, (3*k+1) % 4), axis=1)+.5)/4.
    mesh = room_mesh()
    scene, vertices, tri, parts = mesh
    trace = trace_roi(live, i, [initial, *probes], mesh)
    tags, depths, primary, faces = next(trace)
    gap = float(np.max(abs(depths-ranges[ROI].ravel())))
    require(np.array_equal(tags, ids[ROI].ravel()) and gap < 1.e-4,
            "different CPU primary hit")
    rows = [{"xy": [int(n % 160), int(335+n//160)], "sources": [], "margins": 0} for n in keys]
    points = np.zeros((len(keys), 3))
    sources = set()
    for sub, (tag, d, hit, _) in zip(probes, trace, strict=True):
        for j, n in enumerate(keys):
            record = rows[j]
            pick = witness(*record["xy"], tag[n], d[n], sub, ids, ranges, initial)
            require(pick is not None, "a probe lacks support")
            record["sources"].append(pick)
            if tag[n] == MARGINS:
                record["margins"] += 1
                points[j] += hit[n]
                sources.add(pick)
    require(all(r["margins"] for r in rows), "expected a margin probe")
    points /= np.array([r["margins"] for r in rows])[:, None]
    history = previous(live, points)
    for entry, now, prev in zip(rows, shown[keys], history, strict=True):
        entry.update(display=float(now), previous=float(prev) if np.isfinite(prev) else None)
    raw = t[0, ..., :3] @ Y
    normals = t[3, ..., :3]
    origins = []
    for x, y in sorted(sources):
        s = np.s_[y-1:y+2, max(0, x-1):x+2]
        ok = ((ids[s] == MARGINS) & (normals[s] @ normals[y, x] >= .92)
              & (abs(ranges[s]-ranges[y, x]) <= .04*ranges[y, x]))
        origins.append(dict(xy=[x, y], raw=float(raw[y, x]), age=float(t[1, y, x, 3]),
                            local_support=int(ok.sum())))
    fixed = np.isin(parts, (1, 2, 3, FLOOR, MARGINS, 7, 8, 9, 10, 11, BOARD))
    geometry = vertices[tri[fixed], :3]
    seq = live.report["seed"]+i
    eye = np.array(live.frames[i]["axes"][0][:3])
    light = live.frames[i]["light"]
    for entry in origins:
        if entry["raw"] <= 0.:
            continue
        x, y = entry["xy"]
        n = (y-335)*160+x
        require(0 <= x < 160 and 335 <= y < 405, "outside CPU crop")
        event, ray = first_ray(x, y, seq, eye, primary[n], normals[y, x], vertices[faces[n]])
        blocked = direct_blockers(x, y, seq, primary[n], light, scene["portal"], geometry)
        require(ray[1] < 0. and blocked == 16, "possible direct contribution")
        entry.update(event=event, outgoing_y=float(ray[1]), blocked=blocked)
    return dict(primary_depth_delta=gap, sites=rows, margin_origins=origins)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("live", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--exe", type=Path, help="record a fresh analysis")
    parser.add_argument("--leaf-normals", choices=LEAF_NORMALS, help="record or require a leaf profile")
    parser.add_argument("--new-reference", action="store_true")
    parser.add_argument("--seed", type=int, default=105, help="fresh capture seed")
    parser.add_argument("--control", type=Path, help="also check unchanged raw films and guides")
    parser.add_argument("--legacy-probes", action="store_true", help="diagnose the v37 control")
    parser.add_argument("--out", type=Path, help="new JSON summary")
    parser.add_argument("--scene", type=Path)
    args = parser.parse_args()
    if args.legacy_probes and args.scene and args.scene.resolve() != ROOM.resolve():
        parser.error("--legacy-probes requires the original grain room")
    require(args.live.resolve() != args.reference.resolve(), "use distinct output paths")
    poses = route(args.scene or ROOM, 240)[START:FINAL+1]
    if args.exe:
        render(args.exe, args.live, args.reference, poses, args.seed, args.new_reference,
               args.leaf_normals, args.scene or ROOM)
    elif args.new_reference:
        parser.error("provide --exe to generate a reference")
    live = Film(args.live, "Analysis")
    reference = Film(args.reference, "Reference")
    control = Film(args.control, "Analysis") if args.control else None
    check_inputs(live, reference, poses, args.scene)
    if control:
        check_inputs(control, reference, poses, args.scene)
    result = dict(**leaf_profile(live.report, args.leaf_normals),
                  live=str(args.live), reference=str(args.reference),
                  seed=live.report["seed"], scores=score(live, reference, control),
                  movement=movement(live))
    for name, row in result["scores"].items():
        print(f"{name:>10} {row['pixels']:5d} px, MAE {row['mae']:.3f}, "
              f"bias {row['bias']:+.3f}, peak {row['peak']:.2f}, black {row['black']}, "
              f">40 {row['over_40']}, abs>=10 {row['abs_10']}, abs>=16 {row['abs_16']}")
    motion = result["movement"]
    print(f"Margin links {motion['links']}, mean change {motion['change']:.3f}, "
          f"peak {motion['peak']:.2f}, delta>=16 {motion['delta_16']}")
    if args.legacy_probes:
        detail = result["legacy"] = provenance(control or live)
        count = sum(s.get("blocked", 0) for s in detail["margin_origins"])
        print(f"Max depth delta {detail['primary_depth_delta']*1.e6:.2f} micrometres, "
              f"{len(detail['margin_origins'])} distinct margin primaries, "
              f"{count} blocked direct proposals on nonzero paths")
    if args.out:
        args.out.parent.mkdir(exist_ok=True, parents=True)
        with args.out.open("x", encoding="utf8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")


if __name__ == "__main__":
    main()
