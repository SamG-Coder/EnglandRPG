"""BlenderCLI. Verify the H01 gate fittings, supports, walk and leaf sweep."""
from pathlib import Path
import sys

import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_charts
from holding_yard_gate import gate, fence
from holding_ground import Ground
from holding_yard_check import array, check, geometry, routes, seated


def native(obj, part):
    """The native seam must leave real corners, chart area and labels intact."""
    p, t = part
    attr = obj.data.attributes['holding_surface']
    original = array(attr.data, 'vector', 3)
    v, f = holding_charts.seam(obj.name, p, t.copy().ravel())
    tri = f.reshape(-1, 3)
    uv = holding_charts.CORNERS.get(obj.name, original)[tri]
    check(np.array_equal(v[tri], p[t]), 'Native position moved '+obj.name)
    check(np.array_equal(uv[..., 2], original[t, 2]), 'Native family changed '+obj.name)
    a, b, c = uv[..., :2].astype(float).transpose(1, 0, 2)
    x, y = b-a, c-a
    area = abs(x[:, 0]*y[:, 1]-x[:, 1]*y[:, 0])
    check(np.isfinite(area).all() and area.min() > 1.e-12, 'Bad native UV '+obj.name)
    return len(v)


def tree(part):
    p, t = part
    return BVHTree.FromPolygons(p.tolist(), t.tolist(), all_triangles=True, epsilon=.00015)


def islands(part):
    """Recover intact physical pieces across the cut and side grain seams."""
    xyz, t = part
    p, index = np.unique(xyz, axis=0, return_inverse=True)
    f = index.ravel()[t]
    reverse = f[:, [1, 2, 0]].ravel()
    edges = f.ravel()*len(p)+reverse
    check(np.array_equal(np.sort(edges), np.unique(reverse*len(p)+f.ravel())),
          'Open or duplicated edge')
    root = np.arange(len(p))
    while True:
        child = root.copy()
        np.minimum.at(root, f.ravel(), root[reverse])
        root = root[root]
        if np.array_equal(root, child):
            break
    labels = root[f[:, 0]]
    # Return in the same component order as the authored parts.
    _, first = np.unique(labels, return_index=True)
    for i in sorted(first):
        subset = f[labels == labels[i]]
        ids, remap = np.unique(subset.ravel(), return_inverse=True)
        faces = remap.reshape(-1, 3)
        q = p[ids].astype(float)
        a, b, c = q[faces].transpose(1, 0, 2)
        volume = np.einsum('ij,ij->', a-q[0], np.cross(b-a, c-a))
        check(volume > 0., f'Inverted part at {q.mean(0)}')
        yield q, faces


def hinges(iron, stock):
    pieces = list(islands(iron))
    check(len(pieces) == 4*12, 'Changed hardware grouping')
    timber = tree(stock)
    moving = []
    for i in range(0, len(pieces), 12):
        group = pieces[i:i+12]
        pin, seat, eye, strap, *nails = [tree(p) for p in group]
        check(pin.overlap(timber) and pin.overlap(seat), 'Unseated pintle')
        check(seat.overlap(eye) and eye.overlap(strap), 'Loose strap or washer')
        check(not pin.overlap(eye) and not pin.overlap(strap), 'Pin strikes the hinge')
        check(strap.overlap(timber), 'Strap misses timber')
        for head, shank in zip(nails[::2], nails[1::2]):
            check(head.overlap(strap) and head.overlap(shank) and shank.overlap(timber),
                  'Incomplete clench')
        moving.extend(p[0] for p in group[2:])
    return np.vstack(moving)


def frame(stock):
    members = list(islands(stock))
    check(len(members) == 2*31, f'Changed gate components {len(members)}')
    moving = []
    for side in (0, 31):
        leaf = members[side+5:side+31]
        left, right, *rest = [tree(item) for item in leaf]
        for i in range(0, 20, 5):
            rail, tenon, tongue, drive, peg = rest[i:i+5]
            for stile, end, pin in ((left, tenon, drive), (right, tongue, peg)):
                check(stile.overlap(end) and end.overlap(rail) and pin.overlap(stile)
                      and pin.overlap(end), 'Unpinned rail')
        moving.extend(p[0] for p in leaf)
    return np.vstack(moving)


def sweep(ground, parts):
    stock, iron, ties, _ = parts
    cords = ties[0][ties[0][:, 0] < -1.4]
    moving = np.vstack((hinges(iron, stock), frame(stock), cords))
    # Test the jambs and the open leaves together. Ignore only loose packing
    # at grade. The full 3.4 m aperture stays open beyond the lane turn.
    all_points = np.vstack([p for p, _ in parts])
    account = all_points[:, 2]-ground.height(*all_points[:, :2].T) > .084
    passage = 2.*np.min(abs(all_points[account, 1]-9.7))
    check(passage >= 3.4, 'Visual gate narrower than the passage')
    lift, seam = np.inf, np.inf
    for sign in (-1, 1):
        leaf = moving[(moving[:, 1]-9.7)*sign > 0.]
        p = np.array([-.161, 9.7+sign*1.75])
        xy = leaf[:, :2]-p
        open_angle = .046 if sign < 0 else .069
        u = xy @ [-np.cos(open_angle), sign*np.sin(open_angle)]
        v = xy @ [np.sin(open_angle), sign*np.cos(open_angle)]
        # Every vertex stays on its own side of the meeting line. A
        # radial check also bounds positions between two sampled poses.
        seam = min(seam, 2.*(1.75-np.hypot(u, v).max()))
        low = leaf[:, 2] < leaf[:, 2].min()+.172
        for a in np.linspace(open_angle, -np.pi/2., 121):
            x = p[0]-np.cos(a)*u[low]+np.sin(a)*v[low]
            y = p[1]+sign*(np.sin(a)*u[low]+np.cos(a)*v[low])
            lift = min(lift, (leaf[low, 2]-ground.height(x, y)).min())
    check(lift > .026 and seam > .0, f'Sweep clearance {lift}, meeting gap {seam}')
    print('Passage', passage, 'meeting gap', seam, 'lowest sampled clearance', lift)


def main():
    bench.reset()
    ground, boxes = Ground(), []
    groups = gate(ground, boxes)+fence(ground, boxes)[:1]
    parts = [geometry(obj) for obj in groups]
    routes(boxes)
    extra = sum(len(f) for _, f in parts)-312020
    check(extra <= 350_000, 'Gate and lane triangle budget')
    holding_charts.CORNERS.clear()
    vertices = sum(native(o, part) for o, part in zip(groups, parts))
    supported = seated(ground, parts[:3])+seated(ground, parts[3:])
    print('Native vertices', vertices, 'supported', supported, 'added triangles', extra)
    sweep(ground, parts)
    print('GATE PASS')


if __name__ == '__main__':
    main()
