"""Find steep ramps, spikes and creases in an exported Village terrain.

Run with a scene manifest. Coordinates are local metres, Z up. Scores are
for finding places to inspect, not an instruction to flatten every scarp.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/"blender"))
from holding_ground import Ground


def load_scene(path, ground=None):
    """The walk grid and one ground mesh, or every one whose name begins with
    `ground`, joined to one with their edges left apart."""
    data = json.loads(path.read_bytes())
    site = data["site"]
    h = np.asarray(site.pop("height_mm"), dtype=np.float32).reshape(site["shape"][::-1])
    if not np.isfinite(h).all() or site["pitch"] <= 0:
        raise ValueError("Invalid walk grid")
    n = data["vertices"]
    start, spans = 0, []
    for part in data["parts"]:
        if part["name"].startswith(ground) if ground else part["name"] == Ground.mesh_name:
            spans.append((start, part["triangles"]))
        start += part["triangles"]
    if not spans or (len(spans) != 1 and not ground) or start != data["triangles"]:
        raise ValueError("Expected one complete ground mesh")
    mesh = path.with_suffix(".bin")
    points, faces, held = [], [], 0
    for first, count in spans:
        t = np.memmap(mesh, "<u4", "r", 64*n+12*first, (count, 3))
        a, b = int(t.min()), int(t.max())+1
        if b > n:
            raise ValueError("Invalid terrain indices")
        v = np.memmap(mesh, "<f4", "r", 64*a, (b-a, 16))
        points.append(v[:, :3].copy())
        faces.append((t-a+held).astype(np.int32))
        held += b-a
    return np.concatenate(points), np.concatenate(faces), h*.001, site


def profile(h, pitch, radius, stride=1):
    """Fit a plane to nine samples over a square with half-width radius.

    RMS is the square root of the height variance after removing the
    fitted plane. An unbroken steep ramp has high grade but zero RMS.
    Signed rise compares the centre to the mean of the four axial tips.
    All measurements use full neighbourhoods, including at tile seams.
    """
    r = round(radius/pitch)
    if r < 1 or 2*r >= min(h.shape) or not np.isclose(r*pitch, radius):
        raise ValueError("Radius must span whole cells and fit the walk grid")
    rows, cols = np.subtract(h.shape, 2*r)
    z = [h[j:j+rows:stride, i:i+cols:stride].astype(float)
         for j in (0, r, 2*r) for i in (0, r, 2*r)]
    sw, s, se, w, c, e, nw, n, ne = z
    x = (se+e+ne-sw-w-nw)/6.
    y = (nw+n+ne-sw-s-se)/6.
    mean = sum(z)/9.
    variance = sum((p-mean-(i-1)*x-(j-1)*y)**2
                   for p, (j, i) in zip(z, np.ndindex(3, 3)))/9.
    return np.hypot(x, y)/radius, np.sqrt(variance), c-(s+w+e+n)*.25


def facets(xyz, tri):
    """Measure actual face grades and the break across each interior edge.

    The crease depth is the departure of the edge from the chord across
    two neighbouring planes at their centroids. Unlike normal angle alone
    this score gives little weight to small rut and soil details.
    """
    a, b, c = xyz[tri].transpose(1, 0, 2)
    normal = np.cross(b-a, c-a)
    if not np.isfinite(normal).all() or (normal[:, 2] <= 0).any():
        raise ValueError("Inverted or degenerate face")
    slope = normal[:, :2]/normal[:, 2:]
    grade = np.linalg.norm(slope, axis=1)
    centre = (a+b+c)/3.
    # Match undirected edges by vertex index, skipping the open outer rim.
    n = len(xyz)
    lo = tri.ravel()
    hi = tri[:, [1, 2, 0]].ravel()
    key = np.minimum(lo, hi).astype(np.int64)*n+np.maximum(lo, hi)
    order = np.argsort(key)
    hit = np.flatnonzero(np.diff(key[order]) == 0)
    if np.any(np.diff(hit) == 1):
        raise ValueError("Non-manifold edge")
    ia = order[hit]
    ib = order[hit+1]
    if (lo[ia] != hi[ib]).any():
        raise ValueError("Inconsistent winding")
    p, q = xyz[lo[ia]], xyz[hi[ia]]
    length = np.linalg.norm(p[:, :2]-q[:, :2], axis=1)
    left, right = ia//3, ib//3
    # The perpendicular distance from each centroid to the shared edge
    # is a third of that triangle's altitude.
    u = normal[left, 2]/(3.*length)
    v = normal[right, 2]/(3.*length)
    jump = np.linalg.norm(slope[left]-slope[right], axis=1)
    return centre, grade, (p+q)*.5, jump*u*v/(u+v)


def report(x, y, scores, count, spacing):
    """Pick local maxima separated in metres, independent of mesh density."""
    x, y, scores = x.ravel(), y.ravel(), scores.ravel()
    if not len(scores) or not np.isfinite(scores).all():
        raise ValueError("Missing or non-finite scores")
    order = np.argsort(-np.abs(scores), kind="stable")
    peaks = []
    for k in order:
        if all((x[k]-a)**2+(y[k]-b)**2 >= spacing**2 for a, b, _ in peaks):
            peaks.append((float(x[k]), float(y[k]), float(scores[k])))
            if len(peaks) == count:
                break
    return dict(p99=float(np.percentile(abs(scores), 99)), peaks=peaks)


def survey(xyz, triangles, h, site, count=8, maps=None):
    """Check the native geometry everywhere and sample travel every 0.5 m."""
    pitch = site["pitch"]
    low = np.asarray(site["lower"])
    high = low+pitch*(np.asarray(h.shape[::-1])-1)
    centres, grade, edges, crease = facets(xyz, triangles)
    results = {}
    for loc, score, name in ((centres, grade, "face_grade"), (edges, crease, "crease_m")):
        x, y = loc[:, :2].T
        walk = ((loc[:, :2] >= low) & (loc[:, :2] <= high)).all(axis=1)
        near = np.maximum(abs(x), abs(y)) < 600.
        for label, mask, space in (("walk", walk, 9.), ("near", near & ~walk, 25.),
                                   ("hills", ~near & ~walk, 80.)):
            if np.any(mask):
                results[label+"_"+name] = report(x[mask], y[mask], score[mask], count, space)
    stride = max(1, round(.5/pitch))
    for radius in (.5, 1., 2., 5.):
        grade, rms, rise = profile(h, pitch, radius, stride)
        r = round(radius/pitch)
        y, x = np.mgrid[r:h.shape[0]-r:stride, r:h.shape[1]-r:stride]
        x, y = low[0]+pitch*x, low[1]+pitch*y
        # Rank sustained ramps separately. An RMS residual of 10% of
        # the radius halves the score for an otherwise equal incline.
        ramp = grade/(1.+(rms/(.10*radius))**2)
        bands = dict(grade=grade, ramp=ramp, rms_m=rms, rise_m=rise)
        if maps is not None:
            maps[radius] = (x, y, bands)
        for key, field in bands.items():
            results[f"walk_{radius:g}m_{key}"] = report(x, y, field, count, 10.)
    return results


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("--ground", help="Take every mesh whose name begins so, for scenes with several")
    parser.add_argument("--report", type=Path, help="Save scores and ranked coordinates as JSON")
    parser.add_argument("--maps", type=Path, help="Save heat map arrays including local XY in NPZ")
    args = parser.parse_args()
    maps = {} if args.maps else None
    results = survey(*load_scene(args.scene, args.ground), maps=maps)
    for name, summary in results.items():
        x, y, val = summary["peaks"][0]
        print(f"{name:20s}  p99 {summary['p99']:8.4f}  largest {val:+8.4f} at {x:8.2f} {y:8.2f}")
    if args.report:
        args.report.write_text(json.dumps(results, indent=2)+"\n", encoding="utf8")
    if args.maps:
        np.savez_compressed(args.maps, **{
            f"r{r:g}_{k}": a.astype("f") for r, (x, y, fields) in maps.items()
            for k, a in dict(x=x, y=y, **fields).items()})


if __name__ == "__main__":
    main()
