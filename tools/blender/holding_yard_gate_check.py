"""BlenderCLI. Verify the H01 gate fittings, supports, walk and leaf sweep."""
from pathlib import Path
import sys

import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_charts
from holding_yard_gate import gate, fence, opening
from holding_yard_surface import CORD
from holding_ground import Ground
from holding_loam import finish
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


def cut_depth(rail, stile, direction):
    """Measure how far a fitted rail shoulder projects into its stile."""
    along = rail @ direction
    close = rail[along > along.max()-.019]
    depth = []
    for point in close:
        hit = stile.ray_cast(point-.067*direction, direction, .088)
        if hit[0] is not None:
            depth.append(.067-hit[3])
    check(depth, 'No contact rays landed on the stile')
    return max(depth)


def unfolded(parts):
    """No two non-adjacent triangles of a physical piece can cross."""
    stock = []
    for p, f in parts:
        bvh = BVHTree.FromPolygons(p.tolist(), f.tolist(), all_triangles=True)
        i, j = np.asarray(bvh.overlap(bvh), np.int32).reshape(-1, 2).T
        adjacent = (f[i, None, :] == f[j, :, None]).any((1, 2))
        check(not ((i < j) & ~adjacent).any(), f'Folded surface near {p[0]}')
        stock.append(bvh)
    return stock


def panel_ties(obj, part):
    """No turns or tails can pass through a neighbouring panel tie."""
    p, f = part
    attr = obj.data.attributes['holding_surface']
    cord = array(attr.data, 'vector', 3)[:, 2] == CORD
    knots = [tree(piece) for piece in islands((p, f[cord[f[:, 0]]]))]
    check(len(knots) == 16, 'Missing hurdle turn or frayed apart')
    for i, knot in enumerate(knots):
        check(not any(knot.overlap(other) for other in knots[:i]),
              'Panel bindings run through one another')


def fixed_fittings(posts, pins, ties, hurdles):
    """The last hurdle and post share a lashing supported over its peg."""
    stakes = unfolded(islands(posts))
    fixed = unfolded(pins)
    cords = unfolded(islands(ties))
    rods = unfolded(islands(hurdles))
    check(len(stakes) == 10 and len(cords) == 52, 'Changed post assembly')
    for i in (0, 1):
        upright, *rind, peg = stakes[5*i:5*i+5]
        check(all(t.overlap(upright) for t in [peg, *rind]), 'Detached peg or rind')
        turns, frap, *ends = cords[26*i:26*i+10]
        check(turns.overlap(upright) and turns.overlap(peg) and frap.overlap(turns)
              and any(turns.overlap(rod) for rod in rods), 'Loose hurdle binding')
        for tail, *fray in (ends[:4], ends[4:]):
            check(frap.overlap(tail) and all(tail.overlap(t) for t in fray),
                  'Detached cord end')
    print('Fixed solids checked', len(stakes)+len(fixed)+len(cords)+len(rods))


def fitted_stock(parts, sign, turn):
    """Test the actual upright faces, omitting the tongues buried in the joints."""
    stock = unfolded(parts)
    for i, post, pin in ((23, 0, 5), (24, 1, 21)):
        check(stock[i].overlap(stock[post]) and stock[i].overlap(stock[22])
              and not stock[i].overlap(stock[pin]), 'Misplaced brace peg')
    along = np.r_[rotated([.0, -sign], -turn), .0]
    depths = []
    for i in (2, 7, 12, 17):
        for stile, outward in zip(stock[:2], (-along, along)):
            check(stile.overlap(stock[i]), 'Rail shoulder misses the stile')
            depths.append(cut_depth(parts[i][0], stile, outward))
    check(.0 < min(depths) and max(depths) < .002, 'Rail buried through the stile')
    print('Shoulder seats in mm', 1000.*min(depths), 1000.*max(depths))


def fittings(leaf, pins, posts, handle, south):
    """Trace every join on a single moving leaf, including the free tie."""
    parts = list(islands(leaf))
    check(len(parts) == (48 if south else 46), 'Changed leaf assembly')
    left, right, *stock = [tree(item) for item in parts[:25]]
    for i in range(0, 20, 5):
        rail, tenon, tongue, drive, peg = stock[i:i+5]
        for stile, end, pin in ((left, tenon, drive), (right, tongue, peg)):
            check(stile.overlap(end) and end.overlap(rail) and pin.overlap(stile)
                  and pin.overlap(end), 'Unpinned rail')
    for j in (0, 1):
        pin, seat = [tree(p) for p in pins[2*j:2*j+2]]
        eye, strap, *nails = [tree(p) for p in parts[25+10*j:35+10*j]]
        rail = stock[15*j]
        check(pin.overlap(posts) and pin.overlap(seat), 'Unseated pintle')
        check(seat.overlap(eye) and eye.overlap(strap), 'Loose strap or washer')
        check(not pin.overlap(eye) and not pin.overlap(strap), 'Pin strikes the hinge')
        check(strap.overlap(rail), 'Strap misses timber')
        for head, shank in zip(nails[::2], nails[1::2]):
            check(head.overlap(strap) and head.overlap(shank) and
                  (shank.overlap(rail) or shank.overlap(left)), 'Incomplete clench')
    horn = tree(parts[45])
    check(horn.overlap(right), 'Detached horn')
    hit = horn.find_nearest(handle)
    check(.01 < hit[3] < .023, 'Horn centre lies outside the shaft')
    if south:
        turns, hanging = map(tree, parts[46:])
        check(horn.overlap(turns) and turns.overlap(hanging), 'Detached tie')
    return parts


def rotated(xy, yaw):
    c, s = np.cos(yaw), np.sin(yaw)
    return xy @ np.array([[c, s], [-s, c]])


def clearance(fixed, leaf, pivot, turn, sign):
    """Separate every post, lashing, packing and hurdle triangle over the arc."""
    # A plane slightly oblique to the post separates it even from the
    # nearest corners of the iron eyes. Test all three vertices of every
    # fixed triangle reaching into this half of the opening at leaf height.
    direction = np.array([1., sign*.218])
    direction /= np.linalg.norm(direction)
    front = np.inf
    for points, faces in fixed:
        z = points[faces, 2].max(1) >= leaf[:, 2].min()
        y = ((points[faces, 1]-9.7)*sign).max(1) >= .0
        ids = np.unique(faces[z & y])
        if len(ids):
            front = min(front, ((points[ids, :2]-pivot[:2]) @ direction).min())
    # The maximum projection of a point on a circular arc is at an
    # endpoint, or where the radius points directly along the normal.
    xy = leaf[:, :2]-pivot[:2]
    angle = np.arctan2(direction[1], direction[0])-np.arctan2(xy[:, 1], xy[:, 0])
    inside = np.remainder(sign*angle, 2.*np.pi) <= abs(turn)
    peak = np.maximum(xy @ direction, rotated(xy, turn) @ direction)
    peak[inside] = np.linalg.norm(xy[inside], axis=1)
    return front-peak.max()


def sweep(ground, parts, meta):
    posts, iron, ties, south, north, hurdles = parts
    pins = list(islands(iron))
    check(len(pins) == 8, 'Missing fixed pins')
    fixed_fittings(posts, pins, ties, hurdles)
    stock = tree(posts)
    # Ignore only loose packing at grade for the open passage.
    all_points = np.vstack([p for p, _ in parts])
    account = all_points[:, 2]-ground.height(*all_points[:, :2].T) > .084
    passage = 2.*np.min(abs(all_points[account, 1]-9.7))
    check(passage >= 3.4, 'Visual gate narrower than the passage')
    lift, seam = np.inf, np.inf
    for i, (part, sign) in enumerate(((south, -1), (north, 1))):
        spec = meta[i]
        p, horn = np.array(spec['pivot']), np.array(spec['horn'])
        turn = spec['turn']
        pieces = fittings(part, pins[4*i:4*i+4], stock, horn, sign < 0)
        fitted_stock(pieces, sign, turn)
        check(np.allclose(p[:2], [-.161, 9.7+sign*1.75]) and
              np.pi/2. < turn*sign < 1.65, 'Unexpected swing')
        close = p[:2]+rotated(horn[:2]-p[:2], turn)
        check(np.allclose(close, [-.138, 9.7+.06*sign]), 'Closed horn misaligned')
        leaf = part[0].astype(float)
        xy = leaf[:, :2]-p[:2]
        shut = rotated(xy, turn)
        local = np.column_stack((-sign*shut[:, 1], -shut[:, 0], leaf[:, 2]-p[2]))
        check((local.min(0) >= [-.026, -.054, -.047]).all() and
              (local.max(0) <= [1.748, .165, 1.035]).all(), 'Outgrew collision box')
        # The radial bound covers every intervening angle and either order
        # of travel. It includes the cord tied to the south horn.
        seam = min(seam, 2.*(1.75-np.linalg.norm(xy, axis=1).max()))
        if sign < 0:
            cord = np.vstack([q for q, _ in pieces[46:]])
            gap = 1.75-np.linalg.norm(cord[:, :2]-p[:2], axis=1).max()
            check(gap > .02, 'Loop reaches the other leaf')
            print('Tie clear of centre by', gap)
        margin = clearance([posts, ties, hurdles], leaf, p, turn, sign)
        check(margin > .005, 'Jamb or hurdle strikes moving leaf')
        print(spec['part'], 'fixed stock clearance', margin)
        # Rotate the hooks back into the leaf frame. The bearing
        # washers are the intentional contact between static and moving.
        hooks = pins[4*i:4*i+4:2]
        bent = np.vstack([q for q, _ in hooks])
        faces = np.vstack([hooks[0][1], hooks[1][1]+len(hooks[0][0])])
        moving = tree(part)
        low = leaf[:, 2] < leaf[:, 2].min()+.172
        for a in np.linspace(0., turn, 181):
            q = bent.copy()
            q[:, :2] = p[:2]+rotated(bent[:, :2]-p[:2], -a)
            check(not tree((q, faces)).overlap(moving), 'Pintle strikes moving leaf')
            x, y = (p[:2]+rotated(xy[low], a)).T
            lift = min(lift, (leaf[low, 2]-ground.height(x, y)).min())
    check(lift > .026 and seam > .0, f'Sweep clearance {lift}, meeting gap {seam}')
    print('Passage', passage, 'meeting gap', seam, 'lowest sampled clearance', lift)


def main():
    bench.reset()
    ground, boxes = Ground(), []
    finish(ground)
    groups = gate(ground, boxes)
    check(len(boxes) == 2, 'Retain only the fixed gateposts in the static barriers')
    groups += fence(ground, boxes)[:1]
    parts = [geometry(obj) for obj in groups]
    panel_ties(groups[-1], parts[-1])
    routes(boxes)
    leaves = opening(ground)['leaves']
    check([o.name for o in groups[3:5]] == [item['part'] for item in leaves], 'Leaf names')
    extra = sum(len(f) for _, f in parts)-312020
    check(extra <= 350_000, 'Gate and lane triangle budget')
    holding_charts.CORNERS.clear()
    vertices = sum(native(o, part) for o, part in zip(groups, parts))
    supported = seated(ground, parts[:5])+seated(ground, parts[5:])
    print('Native vertices', vertices, 'supported', supported, 'added triangles', extra)
    sweep(ground, parts, leaves)
    print('GATE PASS')


if __name__ == '__main__':
    main()
