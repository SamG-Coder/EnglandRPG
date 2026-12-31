"""Check the bark and leaves four frames after a reveal in the takeover walk.

Only reads captured files. The optional CPU test poses V01 at the recorded wind
time and resolves tiny openings and the bark pigment over the pixel footprint.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_dark import jitter, room_mesh
from check_foliage_layout import pattern
from check_foliage_rays import covered, dot
from check_motion import Film, LAMP, Visibility, Y, matched, neighborhood, require
from check_takeover import CHECK, ELDER, REST, route, verify


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1.e-20)


def rotation(angle):
    # Row vectors in the room's Z-up coordinate system.
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[c, s, 0.], [-s, c, 0.], [0., 0., 1.]])


def check_window(room, film, i, x, y):
    """Conservative frustum test on every static or hinged room triangle."""
    scene, vertices, faces, tags = room
    eye, d, r, u = np.array(film.frames[i]["axes"])[:, :3]
    xyz = vertices[:, :3].astype(float)
    t = film.frames[i]["step"]["time"]["rigid"]
    for k, part in enumerate(scene["parts"], 1):
        if motion := part.get("motion"):
            require(motion["axis"] == [0, 0, 1] and not any(motion["translation"]),
                    "unsupported room motion")
            vs = np.unique(faces[tags == k].ravel())
            pivot = motion["pivot"]
            angle = np.radians(motion["degrees"] * t)
            xyz[vs] = (xyz[vs] - pivot) @ rotation(angle) + pivot
    xyz -= eye
    z = xyz @ d
    px = film.w*.5*(z + (xyz @ r)/(r @ r))
    py = film.h*.5*(z - (xyz @ u)/(u @ u))
    emitter = film.report["parts"].index("Emitter") + 1
    # Every triangle on one side of an entire pixel cone is excluded. The
    # panel was moved at load time and is checked directly against each ray.
    keep = (tags != emitter) & (z[faces].max(1) > 0)
    for q in (px - x.min()*z, (x.max()+1)*z - px, py - y.min()*z, (y.max()+1)*z - py):
        keep[keep] = q[faces[keep]].max(1) >= -1.e-4
    a, b, c = px[faces[keep]], py[faces[keep]], z[faces[keep]]
    for xx, yy in zip(x, y):
        candidate = np.logical_and.reduce([q.max(1) >= -1.e-4 for q in
                                          (a-xx*c, (xx+1)*c-a, b-yy*c, (yy+1)*c-b)])
        require(not candidate.any(), f"possible room blocker at {i} ({xx},{yy})")


class Elder:
    """Read the original opaque bark colour, leaf alpha and motion recipe."""

    def __init__(self):
        def z_up(a):
            return a.reshape(-1, 3)[:, (0, 2, 1)] * [1., -1., 1.]

        digest = json.loads(ELDER.with_name("recipe.json").read_text(encoding="utf8"))["sha256"]
        require(sha256(ELDER.read_bytes()).hexdigest() == digest, "V01 has changed")
        with ELDER.open("rb") as f:
            require(f.read(4) == b"TGE1", "V01 required")
            header = json.loads(f.read(int.from_bytes(f.read(4), "little")))
            for m in header["materials"]:
                w, h = (m["maps"][0][k] for k in ("width", "height"))
                data = np.fromfile(f, "u1", 4*w*h).reshape(h, w, 4) / 255.
                f.seek(w*h*8, 1)
                if m["name"] == "leaf":
                    self.alpha = data[..., 3]
                else:
                    v = data[..., :3]
                    self.pigment = np.where(v < .04045, v/12.92, ((v+.055)/1.055)**2.4)
            fields, first = [], 0
            for p in header["levels"][0]["parts"]:
                n = p["n"]
                pos = z_up(np.fromfile(f, "<f4", n*3))
                f.seek(12*n, 1)
                tint = np.fromfile(f, "<f4", n*3).reshape(-1, 3)
                uv = np.fromfile(f, "<f4", n*2).reshape(-1, 2)
                wind = np.fromfile(f, "<u4", n)
                tri = np.fromfile(f, "<u4", p["i"]).reshape(-1, 3) + first
                fields.append((pos, tint, uv, wind, tri))
                first += n
            require(not f.read(1), "extra bytes")
        self.rest, self.tint, self.uv, self.wind, self.tri = (np.concatenate(z) for z in zip(*fields))
        self.leaf = (self.wind >> 24) != 0
        self.h = self.rest[:, 2].max()
        self.share = min(.8, self.h/np.linalg.norm(self.rest[:, :2], axis=1).max())
        self.pivot, self.axis = self.bind()

    def endpoint(self, ids, weight):
        ids = ids[(self.wind[ids] & 255) == weight]
        u = self.uv[ids, 0]
        if weight in (0, 255) and u.max() > u.min():
            mid = np.flatnonzero(abs(u - .5*(u.min()+u.max())) < 1.e-6)
            if mid.size:
                return self.rest[ids[mid[0]]]
        v = self.rest[ids]
        offsets = v - v[0]
        return v[0] + offsets.sum(0)/(1 + np.count_nonzero(offsets.any(1)))

    def bind(self):
        # A repeated phase/flex/span describes one continuous run of vertices.
        # Accumulate face normals once per triangle to find the shoot hinge.
        p, tri = self.rest, self.tri
        a, b, c = tri[self.leaf[tri[:, 0]]].T
        area = np.zeros_like(p)
        np.add.at(area, a, np.cross(p[b]-p[a], p[c]-p[a]))
        words = self.wind >> 8
        start = np.r_[0, np.flatnonzero(words[1:] != words[:-1])+1, len(words)]
        pivot, axis = p.copy(), np.zeros_like(p)
        for x, y in zip(start, start[1:]):
            if not self.leaf[x]:
                continue
            ids = np.arange(x, y)
            weight = self.wind[ids] & 255
            lo, hi = (self.endpoint(ids, z) for z in [weight.min(), weight.max()])
            e = unit(np.cross(hi-lo, area[x:y].sum(0)))
            if e @ e > .9:
                pivot[x:y], axis[x:y] = lo, e
        return pivot, axis

    def pose(self, t):
        """Evaluate the stem arc, branch sway, hinge and branch rotation in metres."""
        def rotate(v, axis, a, b):
            return v + np.cross(axis, a[:, None]*v + b[:, None]*np.cross(axis, v))

        p, h, leaf = self.pivot, self.h, self.leaf
        d = np.array([.96, -.28, 0.])
        a, b = np.array([.35, -.22, .06]), np.array([-.15, .17, .91])
        require(0. <= t <= 86400., "invalid wind time")
        u = min(1., min(t, 86400.-t)/.28)
        ramp = u*u*(3.-2.*u)
        amp = min(.14, .024*h)*ramp
        upper = amp*(1.-self.share)
        phase = .29 + .68*np.sin(1.72*t+.06*h) + .31*np.sin(2.45*t+.91*h)
        q = amp*self.share*phase/(h*(11/12))
        u = np.clip(p[:, 2]/(h/6.), 0., 1.)
        top = np.maximum(0., p[:, 2]-h/6.)
        i = (h/6.)*u**3*(1.-.5*u) + top
        j = (h/6.)*u**5*(1.8-2.*u+(4/7)*u*u) + top
        s = q*u*u*(3.-2.*u)
        s, c = unit(np.column_stack([s, 1.-.5*s*s])).T
        pa, pb = 1.72*t + p @ a, 2.45*t + p @ b
        sway = .29 + .68*np.sin(pa) + .31*np.sin(pb)
        f = np.clip(p[:, 2]/h, 0., 1.)
        gradient = f[:, None]**2*((.68*np.cos(pa))[:, None]*a + (.31*np.cos(pb))[:, None]*b)
        gradient[:, 2] += 2.*f*sway/h
        gradient *= upper
        tmp = p + d*(upper*f*f*sway)[:, None]
        x = tmp @ d
        out = tmp + d*(q*i+x*(c-1.))[:, None]
        out[:, 2] -= .5*q*q*j+x*s
        flex = ((self.wind[leaf] >> 16) & 255) / 255.
        phi = ((self.wind[leaf] >> 8) & 255) / 255. * 2*np.pi
        rate = 8.+7.*flex
        angle = (.042+.065*flex)*ramp*(np.sin(rate*t+phi)+.31*np.sin(1.71*rate*t+2.71*phi))
        delta = rotate(self.rest[leaf]-p[leaf], self.axis[leaf], np.sin(angle), 2*np.sin(.5*angle)**2)
        w = np.cross(gradient[leaf], d)
        k = 2. + gradient[leaf] @ d
        r = np.sqrt(k*k + dot(w, w))
        delta = rotate(delta, w, 1./r, 1./(r*(r+k)))
        x = delta @ d
        turn = delta + d*((c[leaf]-1.)*x + s[leaf]*delta[:, 2])[:, None]
        turn[:, 2] = c[leaf]*delta[:, 2] - s[leaf]*x
        out[leaf] += turn
        return out @ rotation(-.25) + [-.15, 2.6, 0.]

    def albedo(self, face, bary, uv):
        """Repeat bark UVs. Interpolate opaque linear RGB, then apply vertex tint."""
        h, w = self.pigment.shape[:2]
        p = uv*[w, h] - .5
        x, y = np.floor(p).astype(int).T
        u, v = (p - np.floor(p)).T[..., None]
        l, r, a, b = x % w, (x+1) % w, y % h, (y+1) % h
        c = self.pigment
        colour = (1-v)*((1-u)*c[a, l]+u*c[a, r])+v*((1-u)*c[b, l]+u*c[b, r])
        tint = np.einsum("ij,ijk->ik", bary, self.tint[self.tri[face]])
        return np.minimum(1., colour*tint) @ Y


class Project:
    """Use screen-space bounds to cull only. Intersect rays in world space."""

    def __init__(self, film, i, mesh):
        f = film.frames[i]
        eye, d, r, u = np.array(f["axes"])[:, :3]
        center, self.u, self.v = np.array(f["light"])[:3, :3]
        self.delta, self.mesh = center-eye, mesh
        self.rays = np.array([d-r+u, 2*r/film.w, -2*u/film.h])
        xyz = mesh.pose(f["step"]["time"]["wind"]) - eye
        plane = np.cross(self.u, self.v)
        require(((xyz-self.delta) @ plane > 0).all(), "tree behind panel")
        z = xyz @ d
        # Empty bounds across the eye plane are unsafe. Keep those triangles.
        points = np.column_stack([(xyz @ r)/(r @ r)/z+1, 1.-(xyz @ u)/(u @ u)/z])
        tri = mesh.tri
        pixel = points[tri]*[film.w/2, film.h/2]
        lo, hi = pixel.min(1), pixel.max(1)
        cross_eye = (z[tri] <= 0).any(1)
        lo[cross_eye], hi[cross_eye] = 0., [film.w, film.h]
        self.xlo, self.ylo = lo.T
        self.xhi, self.yhi = hi.T
        a, b, c = xyz[tri].transpose(1, 0, 2)
        self.cross = np.stack([np.cross(b, c), np.cross(c, a), np.cross(a, b)], 1)
        self.det = dot(a, self.cross[:, 0])

    def cast(self, x, y, pattern):
        mesh = self.mesh
        hit = np.flatnonzero((self.xlo < x+1) & (self.ylo < y+1) & (self.xhi > x) & (self.yhi > y))
        cross, det = self.cross[hit], self.det[hit]
        count = len(pattern)
        depth = np.full(count, np.inf)
        kind = np.full(count, 19)
        pigment = np.zeros(count)
        for start in range(0, count, 2048):
            sub = pattern[start:start+2048]
            rays = unit(self.rays[0] + (sub+[x, y]) @ self.rays[1:])
            normal = np.cross(self.u, self.v)
            t = (normal @ self.delta)/(rays @ normal)
            off = rays*t[:, None] - self.delta
            require((t > 0).all() and (abs(off @ self.u) <= self.u @ self.u).all()
                    and (abs(off @ self.v) <= self.v @ self.v).all(), "ray outside light")
            weights = np.einsum("ijk,ok->oij", cross, rays)
            den = weights.sum(2)
            ok = ((weights >= 0).all(2) | (weights <= 0).all(2)) & (den*det > 0)
            i, j = np.nonzero(ok)
            face = hit[j]
            dist = det[j]/den[i, j]
            bary = weights[i, j]/den[i, j, None]
            tex = np.einsum("ij,ijk->ik", bary, mesh.uv[mesh.tri[face]])
            leaf = mesh.leaf[mesh.tri[face, 0]]
            keep = ~leaf
            keep[leaf] = covered(mesh.alpha, tex[leaf])
            i += start
            np.minimum.at(depth, i[keep], dist[keep])
            best = keep & (depth[i] == dist)
            kind[i[best]] = np.where(leaf[best], 21, 20)
            wood = best & ~leaf
            pigment[i[wood]] = mesh.albedo(face[wood], bary[wood], tex[wood])
        return kind, depth, pigment


def reverse_grid(n):
    require(n >= 1024 and n & (n-1) == 0, "expected a power of two >= 1024")
    k = np.arange(n)
    row = np.zeros(n, int)
    for j in range(n.bit_length()-1):
        row = row*2 + ((k >> j) & 1)
    return (np.column_stack([k, row])+.5)/n


def test_points():
    # Include both adaptive prefixes from the backlit test. A point absent
    # from the whole set will also be absent from either prefix.
    order = np.concatenate([np.arange(i, 32, 4) for i in (1, 2, 0, 3)])
    row = [6, 14, 25, 31, 19, 4, 11, 0, 23, 28, 17, 8, 12, 3, 24, 20,
           30, 13, 7, 1, 16, 21, 29, 10, 26, 2, 15, 22, 5, 9, 27, 18]
    wood = [12, 5, 2, 8, 14, 0, 10, 6, 3, 11, 15, 7, 1, 13, 4, 9]
    return np.vstack([pattern([1, 3, 0, 2]), pattern(wood), pattern(row)[order], reverse_grid(1024)])


def probe(view, xy, y_ref, moment, tag, depth, offset, dense):
    x, y = xy
    kind, dist, pigment = view.cast(x, y, np.vstack([offset, test_points()]))
    delta = abs(dist[0]-depth)
    require(tag == kind[0] and delta < .0001, f"CPU primary mismatch at ({x}, {y})")
    result = dict(delta=delta, all_wood=(kind == 20).all(), center=pigment[0],
                  four=pigment[1:5].mean(), sixteen=pigment[5:21].mean(),
                  pigment=pigment[53:].mean(), open_16=(kind[21:37] == 19).mean(),
                  open_32=(kind[21:53] == 19).mean(), open_1024=(kind[53:] == 19).mean(),
                  refined=-1.)
    if dense is not None and tag == 21 and moment > 5.*y_ref:
        result["refined"] = (view.cast(x, y, dense)[0] == 19).mean()
    return result


def select(films, refs, geometry, dense):
    base = next(iter(films.values()))
    vis = Visibility(base.h, base.w)
    n = sum(f.report["samples"] for f in refs)
    if geometry:
        room, mesh = room_mesh(), Elder()
    blocks = []
    exact = {name: True for name in films}
    for i in range(len(base.frames)):
        buf = base.load(i)
        obs = {name: f.load(i) if f is not base else buf for name, f in films.items()}
        for name, v in obs.items():
            if v is buf:
                continue
            require(np.array_equal(buf[2:].view("<u4"), v[2:].view("<u4")),
                    f"primary guides differ in {name} at {i}")
            exact[name] &= np.array_equal(buf[0], v[0])
        vis.observe(buf, False)
        if i >= REST or i not in CHECK:
            continue
        j = CHECK.index(i)
        ref = sum(r.load(j)[0].astype(float)*r.report["samples"] for r in refs)/n
        shade = (vis.id > 0) & ((vis.id & LAMP) == 0) & (ref[..., :3].max(2) < 1.)
        part = vis.id & 65535
        interior = shade & neighborhood(shade) & neighborhood(vis.id)
        y, x = np.nonzero((vis.age == 4) & interior & np.isin(part, [20, 21]))
        if not len(x):
            continue
        target = ref[y, x, :3] @ Y
        moment = ref[y, x, 3]
        offset = jitter(i+base.report["seed"])
        _, d, right, up = np.array(base.frames[i]["axes"])[:, :3]
        rays = unit(d + right*(2*(x+offset[0])/base.w-1)[:, None]
                    - up*(2*(y+offset[1])/base.h-1)[:, None])
        entry = dict(frame=np.full(len(x), i), x=x, y=y, tag=part[y, x],
                     view=-dot(rays, buf[3, y, x, :3]), history=buf[1, y, x, 3],
                     target=target, moment=moment, ref_var=np.maximum(0., moment-target**2)/(n-1))
        for name, q in obs.items():
            entry["score_"+name] = q[1, y, x, :3] @ Y
        if geometry:
            check_window(room, base, i, x, y)
            view = Project(base, i, mesh)
            rows = [probe(view, p, t, m, k, z, offset, dense) for p, t, m, k, z in
                    zip(zip(x, y), target, moment, part[y, x], vis.depth[y, x])]
            entry.update({k: np.array([q[k] for q in rows]) for k in rows[0]})
        blocks.append(entry)
    require(len(blocks) > 0, "no tree reveals")
    return {k: np.concatenate([b[k] for b in blocks]) for k in blocks[0]}, exact


def run(args):
    labels = [args.base, *args.repeat, *args.compare, *args.channels]
    if args.no_coverage:
        labels.append(args.no_coverage)
    require(len(set(labels)) == len(labels), "duplicate control")
    films = {name: Film(args.root/name/"live", "Analysis") for name in labels}
    base = films[args.base]
    refs = [Film(args.root/args.base/key, "Reference") for key in ("reference", "referenceB")]
    steps = route()
    for film in refs:
        verify(base, film, steps)
        r = film.report
        require(r["warmup"] == r["display"] == r["coverage"] == 0 and not r["filter"]
                and r["primary_nee"] == r["bounce_nee"] == 1, "expected raw references")
    require((base.w, base.h) == (320, 180) and base.report["parts"][18:] == ["Emitter", "bark", "leaf"]
            and base.report["seed"] == 1 and base.report["leaf_normals"] == "surface"
            and base.report["leaf_response"] in ("paired_lift", "groove_v1"), "use surface-normal takeover")
    ranges = [(r.report["seed"], r.report["samples"]) for r in refs]
    for name, film in films.items():
        matched(base, film)
        for key in ("scene", "elder"):
            require(Path(film.report[key]).resolve() == Path(base.report[key]).resolve(),
                    f"mismatched {key} in {name}")
        r = film.report
        channel = args.channels.index(name)+5 if name in args.channels else 0
        require(r["warmup"] == 0 and r["portal"] and r["display"] == channel,
                f"wrong capture for {name}")
        if name not in args.compare:
            require(r["primary_nee"] == 16 and r["bounce_nee"] == 8
                    and r["coverage"] == (0 if name == args.no_coverage else 4),
                    f"wrong settings for {name}")
        if name in args.repeat:
            require(r["seed"] % 65536 == 1, f"changed jitter in {name}")
        else:
            require(r["seed"] == 1, f"wrong seed for {name}")
        if name == args.base or name in args.repeat:
            ranges.append((r["seed"], len(film.frames)))
    ranges.sort()
    require(all(0 <= a < a+n <= 2**32 for a, n in ranges), "invalid seed range")
    require(all(a+n <= b for (a, n), (b, _) in zip(ranges, ranges[1:])), "overlapping paths")
    dense = reverse_grid(args.dense) if args.dense else None
    rows, exact = select(films, refs, args.geometry, dense)
    scores = {label: rows["score_"+label] for label in labels}
    for label in [*args.channels, args.no_coverage]:
        require(not label or exact[label], "changed raw path for display control")
    if args.channels:
        layers = np.stack([scores[k] for k in args.channels])
        require(np.allclose(layers.sum(0), scores[args.base], atol=2.e-6), "component sum differs")
    target = rows["target"]
    mass = np.maximum(.01, target)
    repeats = np.stack([scores[k] for k in (args.base, *args.repeat)])
    diff = repeats-target
    wood, leaf = rows["tag"] == 20, rows["tag"] == 21
    high = rows["moment"] > 5.*target
    masks = dict(bark=wood, leaf=leaf, bark_short=wood & (rows["history"] < 2.),
                 bark_retained=wood & (rows["history"] >= 2.),
                 bark_grazing=wood & (rows["view"] < .3), bark_front=wood & (rows["view"] >= .65),
                 leaf_tail=leaf & high, other_leaf=leaf & ~high)
    report = dict(seeds=[films[k].report["seed"] for k in (args.base, *args.repeat)],
                  references=[(r.report["seed"], r.report["samples"]) for r in refs],
                  raw_matches=exact, groups={})
    if args.geometry:
        masks["pure_bark"] = pure = rows["all_wood"]
        require(pure.any(), "no pure bark")
        truth = rows["pigment"][pure]
        report["bark_pigment"] = {
            key: dict(mae=np.abs(rows[key][pure]-truth).sum()/truth.sum(),
                      correlation=np.corrcoef(rows[key][pure], target[pure])[0, 1])
            for key in ["center", "four", "sixteen", "pigment"]}
        report["max_depth_error_m"] = rows["delta"].max()
        report["dense_probes"] = args.dense
        report["gaps"] = []
        for k in np.flatnonzero(leaf & (high | (rows["open_1024"] > 0))):
            entry = {s: rows[s][k] for s in ("open_16", "open_32", "open_1024", "refined")}
            if entry["refined"] < 0:
                del entry["refined"]
            report["gaps"].append(dict(frame=int(rows["frame"][k]), x=int(rows["x"][k]),
                                       y=int(rows["y"][k]), reference=target[k],
                                       live=float(repeats[0, k]),
                                       comparison={v: float(scores[v][k]) for v in args.compare}, **entry))
    print("                 hits   mean abs       bias   mean image     path SSE     ref SSE")
    for name, mask in masks.items():
        if not mask.any():
            continue
        den = mass[mask].sum()
        e = diff[:, mask]
        sq = (e**2).mean(0).sum()
        item = dict(n=int(mask.sum()), mass=den, mean_abs=abs(e).sum(1).mean()/den,
                    bias=e.sum(1).mean()/den, mean_image=abs(e.mean(0)).sum()/den,
                    ref_share=rows["ref_var"][mask].sum()/sq if sq else None,
                    films={k: abs(value[mask]-target[mask]).sum()/den for k, value in scores.items()
                           if k not in args.channels})
        var = None
        if len(e) > 1 and sq:
            item["path_share"] = e.var(0, ddof=1).sum()/sq
            var = f'{item["path_share"]:.2%}'
        if args.channels:
            item["light_shares"] = (layers[:, mask].sum(1)/layers[:, mask].sum()).tolist()
        report["groups"][name] = item
        noise = f'{item["ref_share"]:.2%}' if sq else "-"
        print(f'{name:15s} {item["n"]:5} {item["mean_abs"]:10.2%} {item["bias"]:+10.2%} '
              f'{item["mean_image"]:12.2%} {var or "-":>12} {noise:>11}')
    for label in (args.base, *args.compare, args.no_coverage):
        if label is None:
            continue
        print(label, " ".join(f'{s} {report["groups"][s]["films"][label]:.2%}' for s in ("bark", "leaf")))
    return report


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("base", help="baseline directory containing live, reference and referenceB")
    parser.add_argument("--root", type=Path, default=Path("out/takeover"))
    parser.add_argument("--repeat", nargs="+", default=[], help="same jitter and independent paths")
    parser.add_argument("--channels", nargs=3, default=[], metavar=("DIRECT", "INDIRECT", "GLOSSY"))
    parser.add_argument("--no-coverage", help="same raw paths with coverage zero")
    parser.add_argument("--compare", nargs="+", default=[], help="further builds with matching poses")
    parser.add_argument("--geometry", action="store_true", help="CPU wind, texture and visibility probes")
    parser.add_argument("--dense", type=int, help="refine high-moment leaf pixels with a power of two probes")
    parser.add_argument("--out", type=Path)
    options = parser.parse_args()
    if options.dense is not None and options.dense < 1024:
        parser.error("use a power of two of at least 1024")
    if options.dense and not options.geometry:
        parser.error("--dense needs --geometry")
    result = run(options)
    if options.out:
        options.out.parent.mkdir(parents=True, exist_ok=True)
        options.out.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
