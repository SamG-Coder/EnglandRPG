"""Split fixed-camera-sample motion error by part, support and chart boundary.

CPU only. The recorded first-hit ranges locate the triangles on static room
surfaces. Preserve the same reveal definition and masks as check_motion.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from check_motion import Film, Visibility, LAMP, Y, matched, neighborhood, require


# Keep the four direct neighbours first. The last column is the centre.
DX = np.array([-1, 1, 0, 0, -1, 1, -1, 1, 0])
DY = np.array([0, 0, -1, 1, -1, -1, 1, 1, 0])
SURFACES = {"Opening", "Working board", "Walls", "Comparator", "Bowl", "Crop", "Linen"}


def jitter(i, seed):
    """The known camera offset from renderer.rs, in a [0,1] pixel."""
    def digit(base):
        n = ((i + seed) & 65535) + 1
        value, scale = 0., 1.
        while n:
            scale /= base
            value += (n % base) * scale
            n //= base
        return value
    return np.array([digit(2), digit(3)])


def dot(a, b):
    return np.einsum("...i,...i->...", a, b)


def components(tris):
    """Join by identical positions within each assembly, including UV duplicates."""
    xyz, key = np.unique(tris.reshape(-1, 3), axis=0, return_inverse=True)
    links = key.reshape(-1, 3)
    parent = np.arange(len(xyz))
    while True:
        labels = parent[links]
        lower = labels.min(1)
        if np.array_equal(lower, labels.max(1)):
            return labels[:, 0]
        for column in labels.T:
            np.minimum.at(parent, column, lower)
        parent = parent[parent]


def candidates(tris, positions):
    """Index the untransformed mesh by small 3D cells around each recorded hit."""
    def key(v):
        return v[:, 0] + 16384*v[:, 1] + 16384**2*v[:, 2]

    lo = np.floor((tris.min(1)-1e-5)/.02).astype("i8")
    hi = np.floor((tris.max(1)+1e-5)/.02).astype("i8")
    require(max(abs(lo).max(), abs(hi).max()) < 8192, "unexpected scene bounds")
    shape = hi-lo+1
    n = np.prod(shape, axis=1)
    tri = np.repeat(np.arange(len(tris)), n)
    rank = np.arange(len(tri))-(np.cumsum(n)-n)[tri]
    x, y, _ = shape[tri].T
    slots = key(lo[tri] + np.column_stack([rank % x, rank // x % y, rank // (x*y)]))
    order = np.argsort(slots)
    cells = key(np.floor(positions/.02).astype("i8"))
    sorted_keys = slots[order]
    start = np.searchsorted(sorted_keys, cells)
    sizes = np.searchsorted(sorted_keys, cells, side="right")-start
    hits = np.repeat(np.arange(len(cells)), sizes)
    offsets = np.arange(len(hits))+(start-np.cumsum(sizes)+sizes)[hits]
    return hits, tri[order[offsets]]


def recover(vertices, faces, origin, ray, depth):
    """Select a witness by triangle containment and the saved Euclidean depth."""
    tris = vertices[faces, :3].astype("d")
    components_by_face = components(tris)
    hits, ids = candidates(tris, origin + depth[:, None]*ray)
    error = np.full(len(depth), np.inf)
    which = np.zeros(len(depth), dtype="i4")
    uv = np.zeros((len(depth), 2))
    for start in range(0, len(hits), 250000):
        points = hits[start:start+250000]
        ids_now = ids[start:start+250000]
        a, b, c = np.moveaxis(tris[ids_now], 1, 0)
        first, second, pos = b-a, c-a, origin[points]-a
        p = np.cross(ray[points], second)
        q = np.cross(pos, first)
        det = dot(first, p)
        with np.errstate(divide="ignore", invalid="ignore"):
            x, y = dot(pos, p)/det, dot(ray[points], q)/det
            z = dot(second, q)/det
        bary = np.column_stack([1.-x-y, x, y])
        # A bound in m plus 0.1 m per unit of negative barycentric weight.
        score = abs(z-depth[points]) + .1*np.maximum(-bary.min(1), 0.)
        score[~np.isfinite(score)] = np.inf
        np.minimum.at(error, points, score)
        keep = (score == error[points]) & np.isfinite(score)
        rows, selected = points[keep], ids_now[keep]
        which[rows] = selected
        coords = vertices[faces[selected], 12:14]
        uv[rows] = np.einsum("ni,nij->nj", bary[keep], coords)
    require(error.max() <= 2e-5, f"no close triangle for {error.max():g} m witness")
    valid = vertices[faces[which, 0], 14] >= 0.
    uv[~valid] = 0.
    require(np.isfinite(uv).all(), "invalid texture sample")
    return components_by_face[which], uv.clip(0., 1.).astype("f2").astype("f"), error


def replay_images(root, name):
    """One or more independent replays sharing the same jitter and geometry."""
    main = Film(root/name, "Analysis")
    extra = [Film(root/f"{name}s{seed}", "Analysis") for seed in (65537, 131073, 196609)]
    spatial = Film(root/f"{name}sp", "Analysis")
    refs = [Film(root/k, "Reference") for k in ("refA", "refB")]
    for f in [*extra, *refs, spatial]:
        matched(main, f)
    require(spatial.report["display"] == 2, "missing spatial ablation")
    require(all(o.report["display"] == 0 for o in [main, *extra]), "unexpected preview mode")
    require(main.report["seed"] == spatial.report["seed"] == 1, "expected first seed 1")
    for f in extra:
        require(f.report["seed"] % 65536 == 1, "different primary jitter")
    for f in [*extra, spatial]:
        for key in ("primary_nee", "bounce_nee", "coverage", "portal", "rebuild"):
            require(f.report[key] == main.report[key], f"mismatched {key}")
    intervals = sorted((f.report["seed"], f.report["seed"] +
                        (len(f.frames) if f.analysis else f.report["samples"]))
                       for f in [main, *extra, *refs])
    require(all(u[1] <= v[0] for u, v in zip(intervals, intervals[1:])), "overlapping seeds")
    return main, extra, spatial, refs


def analyze(main, extra, spatial, refs, compare):
    visible = Visibility(main.h, main.w)
    rows = []
    for i, frame in enumerate(main.frames):
        buf, still = main.load(i), spatial.load(i)
        other = [o.load(i) for o in extra]
        trial = compare.load(i) if compare else None
        require(np.array_equal(buf[0], still[0]), "different spatial raw sample")
        for alt in [still, *other] + ([trial] if compare else []):
            require(np.array_equal(alt[2:].view("u4"), buf[2:].view("u4")),
                    f"mismatched primary geometry at frame {i}")
        visible.observe(buf, frame["step"]["cut"])
        rgb = np.stack([f.load(i)[0, ..., :3] for f in refs])
        shade = (visible.id > 0) & ((visible.id & LAMP) == 0) & (rgb.mean(0).max(2) < 1.)
        mask = (visible.age == 4) & shade & neighborhood(shade) & neighborhood(visible.id)
        y, x = np.where(mask)
        nbr = y[:, None] + DY, x[:, None] + DX
        tag = visible.id[mask]
        normal, depth = buf[3, ..., :3], visible.depth
        same = visible.id[nbr] == tag[:, None]
        abrupt = (dot(normal[nbr], normal[mask][:, None]) < .85).any(1)
        gap = abs(depth[nbr]-depth[mask][:, None]) > .035*depth[mask][:, None]
        guide = np.ascontiguousarray(buf[2, ..., 0]).view("<f2").reshape(main.h, main.w, 2)
        velocity = guide[mask] - jitter(i, 1) + jitter(i-1, 1)
        rows.append(dict(frame=x*0+i, x=x, y=y, part=tag & 65535, reference=rgb[:, mask] @ Y,
                         confidence=buf[1, ..., 3][mask], depth=depth[nbr], same=same,
                         speed=np.linalg.norm(velocity, axis=1),
                         edge=(gap | ~same).any(1), abrupt=abrupt,
                         signals=np.array([a[1, ..., :3][mask] @ Y for a in [buf, *other]]),
                         spatial=still[1, ..., :3][mask] @ Y,
                         trial=(trial if compare else buf)[1, ..., :3][mask] @ Y))
    return {key: np.concatenate([row[key] for row in rows],
                                 axis=-1 if key in ("signals", "reference") else 0)
            for key in rows[0]}


def boundaries(main, events):
    header = Path(main.report["scene"])
    data = json.loads(header.read_text(encoding="utf8"))
    require(data["maps"] and data["triangles"] == main.report["as"]["triangles"] and
            data["vertices"] == main.report["as"]["vertices"], "expected mapped room")
    names = [part["name"] for part in data["parts"]]
    require(names == main.report["parts"], "assembly order")
    with header.with_suffix(".bin").open("rb") as source:
        vertices = np.fromfile(source, "<f4", 16*data["vertices"]).reshape(-1, 16)
        faces = np.fromfile(source, "<u4").reshape(-1, 3)
    require(len(faces) == data["triangles"], "triangle count")
    # Count the centre and only those neighbours that hit the same assembly.
    f = np.broadcast_to(events["frame"][:, None], events["depth"].shape)
    key = np.stack([f, events["x"][:, None] + DX, events["y"][:, None] + DY], -1)
    cross = np.zeros(len(f), bool)
    uv_jump = np.zeros(len(f), bool)
    basis = np.array([view["axes"] for view in main.frames])[:, :, :3]
    sample = np.array([jitter(i, main.report["seed"]) for i in range(len(main.frames))])
    start = 0
    tests = {}
    for j, part in enumerate(data["parts"], 1):
        end = start + part["triangles"]
        label = part["name"].split(" |")[0]
        if label in SURFACES and (events["part"] == j).any():
            require(not part.get("motion"), "static geometry expected")
            keep = events["same"] & (events["part"] == j)[:, None]
            unique, first, back = np.unique(key[keep], axis=0, return_index=True, return_inverse=True)
            k, x, y = unique.T
            eye, forward, right, up = np.moveaxis(basis[k], 1, 0)
            vx = 2.*(x+sample[k, 0])/main.w-1.
            vy = 2.*(y+sample[k, 1])/main.h-1.
            rays = forward + vx[:, None]*right - vy[:, None]*up
            rays /= np.linalg.norm(rays, axis=1, keepdims=True)
            groups, uv, error = recover(vertices, faces[start:end], eye, rays, events["depth"][keep][first])
            tests[label] = dict(unique_hits=len(unique), max_score=float(error.max()))
            island = np.full(f.shape, -1)
            island[keep] = groups[back]
            coords = np.zeros((*f.shape, 2), "f")
            coords[keep] = uv[back]
            cross |= (keep & (island != island[:, -1:])).any(1)
            jump = np.linalg.norm(coords - coords[:, -1:], axis=-1)
            uv_jump |= (keep & (jump > .06)).any(1)
        start = end
    return cross, uv_jump, tests


def measure(folder, label, candidate=None):
    main, extra, spatial, refs = replay_images(folder, label)
    compare = Film(candidate, "Analysis") if candidate else None
    if compare:
        matched(main, compare)
        require(compare.report["seed"] == 1 and compare.report["display"] == 0,
                "candidate must use seed 1")
    e = analyze(main, extra, spatial, refs, compare)
    cross, uv_jump, tests = boundaries(main, e)
    target = e["reference"].mean(0)
    weight = np.maximum(.01, target)
    delta = e["signals"]-target
    absolute = abs(delta).mean(0)
    marked = e["abrupt"] | uv_jump
    missed = ~e["edge"] & (cross | e["abrupt"])
    names = [part.split(" |")[0] for part in main.report["parts"]]
    require(set(tests) == SURFACES, "missing static test surface")

    def metrics(sel):
        if not sel.any():
            return None
        den = weight[sel].sum(dtype="d")

        def pct(v):
            return float(100.*v[sel].sum(dtype="d")/den)

        out = dict(n=int(sel.sum()), mass=float(100.*den/weight.sum(dtype="d")),
                   share=float(100.*absolute[sel].sum(dtype="d")/absolute.sum(dtype="d")),
                   error=pct(absolute), bias=pct(delta.mean(0)),
                   mean_image=pct(abs(delta.mean(0))), sd=pct(delta.std(0)),
                   seed1=pct(abs(delta[0])), spatial=pct(abs(e["spatial"]-target)),
                   reference_half_gap=pct(.5*abs(e["reference"][0]-e["reference"][1])),
                   confidence=float(e["confidence"][sel].mean()),
                   speed=float(e["speed"][sel].mean()))
        if compare:
            out["trial"] = pct(abs(e["trial"]-target))
        return out

    output = dict(seed=[f.report["seed"] for f in [main, *extra]],
                  references=[(r.report["seed"], r.report["samples"]) for r in refs],
                  witnesses=tests, parts={}, groups={})
    for j, name in enumerate(names, 1):
        part = e["part"] == j
        if not part.any():
            continue
        details = dict(whole=metrics(part), abrupt=metrics(part & e["abrupt"]))
        if name in SURFACES:
            across = part & cross & ~e["edge"]
            details.update(across=metrics(part & cross), same=metrics(part & ~cross),
                           unflagged_crossings=int(across.sum()),
                           normal=int((across & e["abrupt"]).sum()),
                           uv=int((across & uv_jump).sum()),
                           either=int((across & marked).sum()),
                           new_flags=int((part & ~e["edge"] & marked).sum()))
            if across.any():
                k = int(np.argmax(across*absolute))
                details["largest_crossing"] = dict(
                    frame=int(e["frame"][k]), x=int(e["x"][k]), y=int(e["y"][k]),
                    reference=float(target[k]), four_seed_mean=float(e["signals"][:, k].mean()),
                    normal=bool(e["abrupt"][k]), uv=bool(uv_jump[k]))
        output["parts"][name] = details
    for label, sel in [
        ("all", np.ones(len(target), bool)), ("edge", e["edge"]),
        ("missed", missed), ("smooth", ~missed & ~e["edge"]),
        ("normal_or_uv", ~e["edge"] & marked),
        ("history_below_2", e["confidence"] < 2),
        ("history_3.8_plus", e["confidence"] >= 3.8),
        ("speed_below_0.5", e["speed"] < .5), ("speed_0.5_plus", e["speed"] >= .5),
    ]:
        output["groups"][label] = metrics(sel)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="mapped films and two references")
    parser.add_argument("--label", default="v32")
    parser.add_argument("--candidate", type=Path, help="optional matched seed-1 analysis film")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    results = measure(args.folder, args.label, args.candidate)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("x", encoding="utf8") as dst:
        json.dump(results, dst, indent=2, allow_nan=False)
        dst.write("\n")
    print("Group     Observations  Weight%  Error%  Bias%  Seed1%  Candidate%")
    for key, row in results["groups"].items():
        if row is not None:
            print(f"{key:20} {row['n']:6} {row['mass']:7.2f} "
                  f"{row['error']:6.2f} {row['bias']:6.2f} {row['seed1']:6.2f}",
                  f"{row['trial']:6.2f}" if "trial" in row else "")
