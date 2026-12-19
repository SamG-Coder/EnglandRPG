"""Optional fruit placement for the frozen aperture mesh. All offsets are millimetres."""

import numpy as np

from grain_layout import array


# Generation order from aperture_board.crop. Each fruit includes its stem.
OFFSETS = {5: (8., -2., .189255),
           6: (16.774409, -6.316045, -23.803395),
           7: (-1.983199, 18.819236, -5.844255)}
CROP = "Crop | September fruit"
BOWL = "Bowl | turned wood and eccentric drying"


def part(header, triangles, name):
    first = 0
    for obj in header['parts']:
        end = first+obj['triangles']
        if obj['name'] == name:
            return triangles[first:end]
        first = end
    raise ValueError(f"Missing {name}")


def crop(header, triangles):
    faces = part(header, triangles, CROP).reshape(8, 1796, 3)
    first = int(faces.min())
    # 25 rings of 34 vertices plus caps, then 8 rings of 6 plus caps.
    for i, apple in enumerate(faces):
        start = first+902*i
        if not (np.array_equal(np.unique(apple[:1700]), np.arange(start, start+852)) and
                np.array_equal(np.unique(apple[1700:]), np.arange(start+852, start+902))):
            raise ValueError(f"Fruit or stem topology changed at {i}")
    return slice(first, first+8*902), faces


def check_packed(obj, positions, faces):
    mesh = obj.data
    mesh.calc_loop_triangles()
    if not (np.array_equal(obj.matrix_world, np.eye(4)) and
            np.array_equal(array(mesh.vertices, 'co', 3, np.float32), positions) and
            np.array_equal(array(mesh.loop_triangles, 'vertices', 3), faces)):
        raise ValueError("Fruit position, transform or triangulation differs from native geometry")


def translate(header, vertices, triangles, scene=None):
    region, faces = crop(header, triangles)
    xyz = vertices[region, :3]
    local = faces.reshape(-1, 3)-region.start
    if scene is not None:
        obj = scene.objects[CROP]
        check_packed(obj, xyz, local)
    for i, shift in OFFSETS.items():
        xyz[i*902:(i+1)*902] += np.array(shift)*.001
    if scene is not None:
        obj.data.vertices.foreach_set("co", xyz.ravel())
        obj.data.update()
        check_packed(obj, xyz, local)


def dot(a, b):
    return np.sum(a*b, axis=-1)


def closest(a, b, limit=.5):
    """Closest pair up to limit mm on two disjoint triangle soups."""
    # Prune by body bounds then by individual triangle bounds. Clipping by
    # an inflated box retains every pair at Euclidean distance <= limit.
    low, high = a.min(1), a.max(1)
    lo, hi = b.min(1), b.max(1)
    i = np.flatnonzero(((low <= hi.max(0)+limit) & (high >= lo.min(0)-limit)).all(1))
    j = np.flatnonzero(((lo <= high.max(0)+limit) & (hi >= low.min(0)-limit)).all(1))
    if not len(i) or not len(j):
        return None
    u, v = np.nonzero(((low[i, None] <= hi[j]+limit) & (high[i, None] >= lo[j]-limit)).all(2))
    if not len(u):
        return None
    a, b = a[i[u]].transpose(1, 0, 2), b[j[v]].transpose(1, 0, 2)
    best = None

    def keep(p, q):
        nonlocal best
        if len(p):
            dist = np.linalg.norm(p-q, axis=1)
            k = dist.argmin()
            if dist[k] <= limit and (best is None or dist[k] < best[0]):
                best = float(dist[k]), p[k], q[k]

    def face(p, x, y, z):
        n = np.cross(y-x, z-x)
        inside = np.ones(len(p), bool)
        for s, t in ((x, y), (y, z), (z, x)):
            inside &= dot(np.cross(t-s, p-s), n) >= -1.e-10
        q = p-n*(dot(n, p-x)/dot(n, n))[:, None]
        return p[inside], q[inside]

    # The minimum on disjoint triangles lies on a vertex and a face, or
    # on two edges. Edge endpoints also cover vertex-edge and vertex pairs.
    for k in range(3):
        keep(*face(a[k], *b))
        keep(*face(b[k], *a)[::-1])
        for h in range(3):
            p, q = a[k], b[h]
            x, y, w = a[k-1]-p, b[h-1]-q, p-q
            xx, xy, yy = dot(x, x), dot(x, y), dot(y, y)
            xw, yw = dot(x, w), dot(y, w)
            s = np.clip((xy*yw-yy*xw)/np.maximum(xx*yy-xy*xy, 1.e-20), 0, 1)
            t = np.clip((xy*s+yw)/yy, 0, 1)
            s = np.clip((xy*t-xw)/xx, 0, 1)
            keep(p+s[:, None]*x, q+t[:, None]*y)
    return best


def centre(fruit):
    """Centroid of the closed fruit body assuming constant density. Ignore its stem."""
    origin = fruit.mean((0, 1))
    a, b, c = (fruit-origin).transpose(1, 0, 2)
    volume6 = dot(a, np.cross(b, c))
    return origin+((a+b+c)*volume6[:, None]).sum(0)/(4*volume6.sum())


def margin(points, origin):
    """Smallest signed distance to the three edges of the support triangle in XY."""
    p = (np.array(points)-origin)[:, :2]
    edge = np.roll(p, -1, axis=0)-p
    side = (p[:, 0]*edge[:, 1]-p[:, 1]*edge[:, 0])/np.linalg.norm(edge, axis=1)
    return float(max(side.min(), -side.max()))


def project(point, axes, size):
    eye, forward, right, up = axes[:, :3]
    ray = point*.001-eye
    return .5*size*(1+np.array([ray@right/(right@right), -ray@up/(up@up)])/(ray@forward))


def measure(model, views, seated):
    from mathutils.bvhtree import BVHTree

    header, vertices, triangles = model
    _, faces = crop(header, triangles)
    xyz = vertices[:, :3].astype(float)*1000.
    # Each stem must still cross its own apple, and no other body or bowl.
    groups = [part(header, triangles, BOWL), *faces[:, :1700], *faces[:, 1700:]]
    bodies, trees = [], []
    for indices in groups:
        unique, local = np.unique(indices, return_inverse=True)
        trees.append(BVHTree.FromPolygons(xyz[unique].tolist(), local.reshape(-1, 3).tolist(),
                                          all_triangles=True))
        bodies.append(xyz[indices])
    centres = [centre(a) for a in bodies[1:9]]
    contacts, supports = [], [[] for _ in range(8)]
    near_stem = []
    for i, body in enumerate(bodies):
        for j in range(i):
            attached = i >= 9 and j == i-8
            if bool(trees[i].overlap(trees[j])) != attached:
                raise ValueError(f"Unexpected overlap or detached stem at sections {i}, {j}")
            if attached:
                continue
            pair = closest(body, bodies[j])
            if pair is None:
                continue
            gap, p, q = pair
            if i >= 9:
                if gap < .3:
                    raise ValueError(f"Stem {i-9} too close to section {j}")
                other = "bowl" if not j else (f"apple {j-1}" if j <= 8 else f"stem {j-9}")
                near_stem.append(dict(stem=i-9, other=other, gap_mm=gap))
                continue
            supports[i-1].append(p)
            pixels = {k: float(np.linalg.norm(project(p, *v)-project(q, *v))) for k, v in views.items()}
            lever = float(np.linalg.norm((p-centres[i-1])[:2]))
            contacts.append(dict(apple=i-1, support=j-1 if j else "bowl", gap_mm=gap,
                                 lever_mm=lever, gap_px=pixels))
    expected = [(i, "bowl") for i in range(6)]
    expected += ([(6, 0), (6, 4), (6, 5), (7, 2), (7, 3), (7, 6)] if seated else [(6, 4), (7, 2)])
    if [(c["apple"], c["support"]) for c in contacts] != expected:
        raise ValueError("Unexpected support configuration")
    for c in contacts:
        low, high = (.049, .051) if seated and c["apple"] >= 6 else (.15, .26)
        if not low <= c["gap_mm"] <= high:
            raise ValueError(f"Support clearance outside tolerance at {c}")
    margins = {i: margin(supports[i], centres[i]) for i in (6, 7)} if seated else {}
    if seated and (margins[6] < 6 or margins[7] < 9):
        raise ValueError("Upper fruit lost its support margin")
    return dict(contacts=contacts, stems_within_half_mm=near_stem, support_margin_mm=margins)


def verify(model, control, scene, view_path):
    from hashlib import sha256
    import json

    header, vertices, triangles = model
    region, faces = crop(header, triangles)
    obj = scene.objects[CROP]
    check_packed(obj, vertices[region, :3], faces.reshape(-1, 3)-region.start)
    pigment = array(obj.data.color_attributes['surface'].data, "color", 4, np.float32)
    roughness = array(obj.data.attributes["roughness"].data, "value", dtype=np.float32)
    if not (np.array_equal(pigment, vertices[region][:, [8, 9, 10, 7]]) and
            np.array_equal(roughness, vertices[region, 3])):
        raise ValueError("Packed fruit materials differ")
    restored = vertices.copy()
    restored[region, :3] = control[1][region, :3]
    digest = sha256(restored.tobytes())
    digest.update(triangles.tobytes())
    views = {}
    if view_path:
        film = json.loads(view_path.read_text(encoding="utf8"))
        size = np.array([film["width"], film["height"]])
        if len(film["frames"]) <= 413 or np.any(size <= 0):
            raise ValueError("Expected a walk with positive image dimensions and at least 414 frames")
        for i in (275, 413):
            views[i] = np.array(film["frames"][i]["axes"]), size
    return dict(restored_sha256=digest.hexdigest(), offsets_mm=OFFSETS,
                original=measure(control, views, False), seated=measure(model, views, True))
