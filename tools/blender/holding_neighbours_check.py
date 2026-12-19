"""CPU checks for the two interior studies. Optional native checkpoint argument."""
from pathlib import Path
import json
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
from holding_ground import Ground
from holding_neighbours import make
from holding_neighbours_forms import FLAX, FLEECE, LAVA, MEAL
from holding_yard_check import array, check, seated


def geometry(obj):
    d = obj.data
    d.calc_loop_triangles()
    xyz = array(d.vertices, 'co', 3)
    f = array(d.loop_triangles, 'vertices', 3, np.int32)
    uv = array(d.attributes['holding_surface'].data, 'vector', 3)
    tags = uv[f, 2]
    valid = [1, 2, 3, 6, 10, 11, 14, LAVA, FLEECE, FLAX, MEAL, 34]
    n = array(d.vertices, 'normal', 3)
    col = array(d.color_attributes['surface'].data, 'color', 4)
    rough = array(d.attributes['roughness'].data, 'value', 1)
    check(np.isfinite(uv).all() and (tags == tags[:, :1]).all() and np.isin(tags, valid).all(),
          "Invalid surface family "+obj.name)
    check((col >= 0.).all() and (col <= 1.).all() and (rough >= .1).all() and
          (rough <= 1.).all() and np.allclose(np.linalg.norm(n, axis=1), 1., atol=1.e-4),
          "Invalid material or normal "+obj.name)
    a, b, c = xyz[f].transpose(1, 0, 2)
    u, v, w = uv[f, :2].transpose(1, 0, 2)
    s, t = (v-u).T
    x, y = (w-u).T
    check(abs(s*y-t*x).min() > 2.e-10 and
          np.linalg.norm(np.cross(b-a, c-a), axis=1).min() > 2.e-10,
          "Degenerate chart or triangle "+obj.name)
    return xyz, f


def bvh(p, f):
    return BVHTree.FromPolygons(p.tolist(), f.tolist(), all_triangles=True, epsilon=.00012)


def contacts(parts):
    trees = [bvh(*part) for part in parts]
    for a, b in ((0, 1), (1, 3), (2, 3), (5, 7), (5, 8),
                 (7, 9), (5, 10), (7, 11)):
        check(trees[a].overlap(trees[b]), f"Missing bearing between {a} and {b}")
    check(not trees[1].overlap(trees[2]), "The two grinding faces interpenetrate")


def passages(boxes, old, paths):
    boxes = np.asarray(boxes, float)
    check(np.isfinite(boxes).all() and (boxes[:, :2] < boxes[:, 2:]).all(),
          "Invalid barrier")
    if len(old):
        old = np.asarray(old)
        low = np.maximum(boxes[:, None, :2], old[None, :, :2])
        high = np.minimum(boxes[:, None, 2:], old[None, :, 2:])
        check(not np.any(np.all(high > low, axis=2)), "Furniture overlaps earlier barrier")
    margin = np.inf
    for name in ('north', 'south'):
        way = np.asarray(paths[name])
        for p, q in zip(way, way[1:]):
            count = 1+int(np.ceil(np.linalg.norm(q-p)/.012))
            pts = np.linspace(p, q, count)[:, None]
            nearest = np.clip(pts, boxes[:, :2], boxes[:, 2:])
            gap = np.linalg.norm(pts-nearest, axis=2)
            margin = min(margin, gap.min()-.012)
    check(margin > .34, "An approach enters a new barrier")
    return margin


def checkpoint(path, parts, boxes):
    """Compare with render triangles as well as the solid rectangles."""
    data = json.loads(path.read_text(encoding='utf8'))
    n, m = data['vertices'], data['triangles']
    binary = path.with_suffix('.bin')
    v = np.memmap(binary, '<f4', 'r', shape=(n, 16))[:, :3]
    f = np.memmap(binary, '<u4', 'r', shape=(m, 3), offset=n*64)
    offset = 0
    exempt = []
    for part in data['parts']:
        end = offset+part['triangles']
        if part['name'].startswith(('Ground |', 'South meal |', 'North spinning |')):
            exempt.append(slice(offset, end))
        offset = end
    for group in (parts[:5], parts[5:]):
        xyz = np.vstack([p for p, _ in group])
        lo, hi = xyz.min(0)-.001, xyz.max(0)+.001
        # Cull a triangle only if all three corners are outside one plane.
        code = np.zeros(n, np.uint8)
        for j in range(3):
            code |= (v[:, j] < lo[j]).astype(np.uint8) << (2*j)
            code |= (v[:, j] > hi[j]).astype(np.uint8) << (2*j+1)
        hit = (code[f[:, 0]] & code[f[:, 1]] & code[f[:, 2]]) == 0
        for span in exempt:
            hit[span] = False
        if hit.any():
            selected, ids = np.unique(f[hit].ravel(), return_inverse=True)
            other = bvh(v[selected], ids.reshape(-1, 3))
            for p, tri in group:
                check(not other.overlap(bvh(p, tri)), "Existing native geometry overlap")
    old = list(data['site']['barriers'])
    # A full village export already contains these work stations. Exclude
    # precisely one matching barrier per piece and only in a furnished scene.
    if all(any(p['name'].startswith(prefix) for p in data['parts'])
           for prefix in ('South meal |', 'North spinning |')):
        for box in boxes:
            matches = np.flatnonzero(np.isclose(old, box, atol=1.e-6, rtol=0.).all(axis=1))
            check(matches.size == 1, "Station barrier missing or duplicated in native scene")
            old.pop(int(matches[0]))
    return old


def main():
    bench.reset()
    ground = Ground()
    boxes = make(ground)
    parts = [geometry(o) for o in bpy.context.scene.objects]
    check(len(parts) == 12, "Recheck neighbouring group order")
    contacts(parts)
    sections = sum(seated(ground, group) for group in (parts[:5], parts[5:]))
    paths = json.loads(Path('fixtures/holding/paths.json').read_text(encoding='utf8'))
    old = checkpoint(Path(sys.argv[1]), parts, boxes) if len(sys.argv) > 1 else []
    gap = passages(boxes, old, paths)
    print(f"NEIGHBOURS PASS  {sum(len(t) for _, t in parts[:5])} south + "
          f"{sum(len(t) for _, t in parts[5:])} north triangles, "
          f"{sections} supported sections, {len(boxes)} new barriers, "
          f"{gap:.3f} m approach clearance, {len(old)} earlier barriers checked")


if __name__ == "__main__":
    main()
