"""Resolve selected silhouette failures directly from the undeformed V01 mesh.

Project bounds solely to cull candidate triangles. Compute all intersections
using double-precision ray/triangle determinants and the packed leaf alpha.
No graphics APIs or Vulkan acceleration structures are used in this control.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_foliage import TREE
from check_motion import Film, Y, matched, require


def geometry():
    with TREE.open("rb") as f:
        require(f.read(4) == b"TGE1", "expected TGE1")
        header = json.loads(f.read(int.from_bytes(f.read(4), "little")))
        for m in header["materials"]:
            plane = m["maps"][0]
            h, w = plane["height"], plane["width"]
            maps = np.fromfile(f, "u1", 12*h*w).reshape(3, h, w, 4)
            if m["name"] == "leaf":
                alpha = maps[0, ..., 3].astype(float)/255
        pos, uv, index, ids = [], [], [], []
        start = 0
        for i, part in enumerate(header["levels"][0]["parts"]):
            n = part["n"]
            xyz = np.fromfile(f, "<f4", 3*n).reshape(-1, 3)
            pos.append(xyz[:, (0, 2, 1)]*[1., -1., 1.])
            f.seek(n*24, 1)  # normals and tint
            uv.append(np.fromfile(f, "<f4", 2*n).reshape(-1, 2))
            f.seek(n*4, 1)   # wind is zero at this pose
            index.append(np.fromfile(f, "<u4", part["i"]).reshape(-1, 3)+start)
            ids.append(np.full(part["i"]//3, i+1, dtype=np.uint8))
            start += n
        require(not f.read(1), "unexpected payload")
    return np.vstack(pos), np.vstack(uv), np.vstack(index), np.concatenate(ids), alpha


def dot(a, b):
    return np.einsum("...i,...i->...", a, b)


def covered(alpha, uv):
    h, w = alpha.shape
    p = np.clip(uv, 0, 1)*[w, h]-.5
    x, y = np.floor(p).astype(np.int32).T
    u, v = p.T-[x, y]
    a, b = x.clip(0, w-1), (x+1).clip(0, w-1)
    c, d = y.clip(0, h-1), (y+1).clip(0, h-1)
    top = (1-u)*alpha[c, a]+u*alpha[c, b]
    bottom = (1-u)*alpha[d, a]+u*alpha[d, b]
    return (1-v)*top+v*bottom >= .43


class Picker:
    def __init__(self, film):
        f, w, h = film.frames[0], film.w, film.h
        require(f["step"]["time"]["wind"] == 0, "bind pose required")
        eye, forward, right, up = np.array(f["axes"])[:, :3]
        center, u, v = np.array(f["light"])[:3, :3]
        pos, self.uv, self.faces, self.tag, self.alpha = geometry()
        xyz = pos-eye
        z = xyz@forward
        require(z.min() > 0, "unsupported near-plane crossing")
        plane = np.cross(u, v)
        require(((pos-center)@plane > 0).all(), "lamp must be behind the tree")
        self.w, self.h = w, h
        self.rays = np.array([forward-right+up, 2*right/w, -2*up/h])
        screen = np.column_stack(((xyz@right)/dot(right, right)/z+1,
                                  1-(xyz@up)/dot(up, up)/z))*[w/2, h/2]
        points = screen[self.faces]
        lo = np.maximum(np.floor(points.min(1)).astype(np.int32), [0, 0])
        hi = np.minimum(np.ceil(points.max(1)).astype(np.int32), [w, h])
        span = np.maximum(0, hi-lo)
        count = np.prod(span, axis=1)
        tid = np.repeat(np.arange(len(self.faces)), count)
        slot = np.arange(len(tid))-(np.cumsum(count)-count)[tid]
        pixel = lo[tid, 0]+slot % span[tid, 0]+(lo[tid, 1]+slot//span[tid, 0])*w
        order = np.argsort(pixel)
        self.triangle = tid[order]
        self.offsets = np.searchsorted(pixel[order], np.arange(w*h+1))
        a, b, c = np.moveaxis(xyz[self.faces], 1, 0)
        self.cross = np.stack([np.cross(b, c), np.cross(c, a), np.cross(a, b)], axis=1)
        self.det = dot(a, self.cross[:, 0])

    def trace(self, pixel, xy):
        n = len(pixel)
        count = self.offsets[pixel+1]-self.offsets[pixel]
        q = np.repeat(np.arange(n), count)
        offset = self.offsets[pixel]-np.cumsum(count)+count
        face = self.triangle[offset[q]+np.arange(len(q))]
        xy = xy+np.column_stack((pixel % self.w, pixel//self.w))
        direction = self.rays[0]+xy@self.rays[1:]
        weights = np.einsum("ijk,ik->ij", self.cross[face], direction[q])
        total = weights.sum(axis=1)
        mask = ((weights >= 0).all(1) | (weights <= 0).all(1)) & (self.det[face]*total > 0)
        face, q, total = face[mask], q[mask], total[mask]
        weights = weights[mask]/total[:, None]
        tag = self.tag[face]
        leaf = tag == 2
        uv = np.einsum("ij,ijk->ik", weights[leaf], self.uv[self.faces[face[leaf]]])
        visible = ~leaf
        visible[leaf] = covered(self.alpha, uv)
        t = self.det[face]/total
        z = np.full(n, np.inf)
        np.minimum.at(z, q[visible], t[visible])
        nearest = visible & (z[q] == t)
        ids = np.full(n, 4, dtype=np.uint8)
        ids[q[nearest]] = tag[nearest]
        return ids, z*np.linalg.norm(direction, axis=1)

    def footprint(self, pixel, pattern):
        counts = np.zeros(5, dtype=np.int64)
        for i in range(0, len(pattern), 4096):
            batch = pattern[i:i+4096]
            tags, _ = self.trace(np.full(len(batch), pixel), batch)
            counts += np.bincount(tags, minlength=5)
        return counts[[1, 2, 4]]/len(pattern)


def grid(size):
    return (np.indices((size, size)).reshape(2, -1).T+.5)/size


def probes(n):
    """The original, unpermuted pattern used to identify failure locations."""
    k = np.arange(n)
    stride = {64: 25, 32: 13, 16: 7}.get(n, 3)
    return (np.column_stack([k, (stride*k+n//4) % n])+.5)/n


def strip_check():
    """Worst empty strip found among 1,440 projected directions."""
    k = np.concatenate([np.arange(i, 32, 4) for i in (1, 2, 0, 3)])
    row = np.array([6, 14, 25, 31, 19, 4, 11, 0, 23, 28, 17, 8, 12, 3, 24, 20,
                    30, 13, 7, 1, 16, 21, 29, 10, 26, 2, 15, 22, 5, 9, 27, 18])
    require(np.array_equal(np.sort(row), np.arange(32)), "invalid row permutation")
    new = (np.column_stack([k, row[k]])+.5)/32
    old = probes(32)[k]
    # Projection of a uniform unit square is a convolution of two uniforms
    # with widths |cos| and |sin|. The cumulative area has a linear centre
    # and quadratic tails. Sort projected probes and include both endpoints.
    angle = np.arange(1440)*np.pi/1440
    axis = np.stack([np.cos(angle), np.sin(angle)])
    a, b = abs(axis).max(0), np.maximum(abs(axis).min(0), 1.e-12)
    result = {}
    for name, points in (("old", old), ("permuted", new)):
        x = (points-.5)@axis
        tail = (((a+b)/2-abs(x))**2)/(2*a*b)
        area = np.where(abs(x) <= (a-b)/2, .5+x/a, np.where(x > 0, 1-tail, tail))
        result[name] = {}
        for n in (16, 32):
            gaps = np.diff(np.sort(area[:n], axis=0), axis=0, prepend=0., append=1.)
            result[name][str(n)] = float(gaps.max())
    return result


def first_front_depth(path):
    """Check the original eight-probe search at the front-lit start pose."""
    film = Film(path, "Analysis")
    picker = Picker(film)
    frame = film.load(0)
    tags = frame[2, ..., 2].view("<u4") & 65535
    depth = frame[3, ..., 3]
    require(np.isin(tags, [1, 2, 3]).all(), "expected a front-lit pose")

    def neighbourhood(v):
        return np.lib.stride_tricks.sliding_window_view(np.pad(v, 1, mode="edge"), (3, 3))

    ids, ranges = neighbourhood(tags), neighbourhood(depth)
    edge = ((ids != tags[..., None, None]) |
            (abs(ranges-depth[..., None, None]) > .035*depth[..., None, None])).any((2, 3))
    pixels = np.flatnonzero(edge & (ids == 2).any((2, 3)))
    best = []
    for i in range(0, len(pixels), 512):
        block = pixels[i:i+512]
        q = np.repeat(block, 8)
        tag, distance = picker.trace(q, np.tile(probes(8), (len(block), 1)))
        x, y = q[tag == 2] % film.w, q[tag == 2]//film.w
        z = distance[tag == 2, None, None]
        gap = abs(ranges[y, x]-z)/z
        gap[ids[y, x] != 2] = np.inf
        best.append(gap.min(axis=(1, 2)))
    minimum = np.concatenate(best)
    return dict(leaf_hits=len(minimum), beyond={
        str(r): int((minimum > r).sum()) for r in (.012, .035, .08)})


def main(folder, label):
    film = Film(folder/label, "Analysis")
    require((film.w, film.h, film.report["seed"]) == (192, 108, 1), "use the standard V01 walk")
    picker = Picker(film)
    # First live sample for frame 0 and seed 1 is Halton index 2.
    pixels = np.arange(film.h*film.w)
    jitter = np.array([.25, np.float32(2/3)])
    tag, distance = picker.trace(pixels, np.tile(jitter, (len(pixels), 1)))
    primary = film.load(0)
    observed = (primary[2, ..., 2].view('<u4') & 65535).ravel()
    z = primary[3, ..., 3].ravel()
    both = (observed == tag) & (tag != 4)
    bad_depth = both & (abs(z-distance) > .001)
    report = dict(tree=sha256(TREE.read_bytes()).hexdigest(), primary_count=len(tag),
                  tag_mismatch=int((tag != observed).sum()), depth_over_mm=int(bad_depth.sum()),
                  fraction_order=["bark", "leaf", "lamp"], empty_strip=strip_check(), failures=[])
    power = np.array(film.frames[0]['light'][3][:3]) @ Y
    result = (primary[1, ..., :3]@Y)/power
    refs = []
    for r in ("ref37", "ref79"):
        ref = Film(folder/r, "Reference")
        matched(film, ref)
        refs.append((ref.load(0)[0, ..., :3]@Y)/power)
    # Fixed sample locations chosen from the first failing preview, including
    # both sorts of error. Keep the coordinates fixed on subsequent runs.
    for x, y in ((25, 24), (109, 49), (2, 83), (55, 94), (63, 46), (61, 44)):
        pixel = y*film.w+x
        values = {}
        for n in (64, 128):
            values[f"grid_{n}"] = picker.footprint(pixel, grid(n)).tolist()
        for n in (2, 8, 16, 64):
            values[f"open_{n}"] = float(picker.footprint(pixel, probes(n))[-1])
        block = observed.reshape(film.h, film.w)[y-1:y+2, x-1:x+2]
        report["failures"].append(dict(x=x, y=y, primary=block.tolist(),
                                      reference=[float(r[y, x]) for r in refs],
                                      predicted=float(result[y, x]), **values))
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('label')
    p.add_argument('--front', type=Path, help="also inspect the front-lit sequence at this path")
    p.add_argument('--out', type=Path, default=Path("out/foliage"))
    args = p.parse_args()
    summary = main(args.out, args.label)
    if args.front:
        summary["first_front_depth"] = first_front_depth(args.front)
    (args.out/args.label/"rays.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False)+"\n", encoding="utf8")
    print({k: v for k, v in summary.items() if k != 'failures'})
    for case in summary['failures']:
        print(case['x'], case['y'], np.round(case['grid_128'], 5),
              np.round([case['predicted'], *case['reference']], 5))
