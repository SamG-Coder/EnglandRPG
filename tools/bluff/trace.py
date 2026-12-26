"""Reads the bare trees out of a picture: every limb and twig as a line with its
thickness, each fastened to the one it grew from.

  python tools/bluff/trace.py CANVAS ABOVE SHEET OUT.npz

CANVAS is the photograph, carried on ABOVE rows higher; SHEET shows whole trees
side by side on white. Both are references and lie outside Git, and so does what
comes out here.

A line of wood is darker than what lies on both of its sides. From the feet of
the trunks the darkest ways are followed upwards and outwards. A way belongs to
the first trunk that reaches it, and so nothing can be left that hangs free."""
import sys

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from scipy.ndimage import binary_fill_holes, convolve, gaussian_filter1d, map_coordinates, median_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from skimage.filters import apply_hysteresis_threshold
from skimage.morphology import remove_small_holes, remove_small_objects, skeletonize

import view

DEV = 'cuda'
SCALES = ((2., 3.), (3., 4.), (4.5, 5.5), (7., 7.5), (11., 10.), (17., 14.), (27., 20.), (43., 28.), (68., 40.))


def brightness(image):
    return image.astype(np.float32)/255.@np.array([.0722, .7152, .2126], np.float32)


def dark_lines(Y):
    """How much darker each point is than both of its sides, how wide the line
    there is and which way it runs."""
    high, wide = Y.shape
    L = torch.tensor(np.log2(np.maximum(cv2.GaussianBlur(Y, (0, 0), .7), .012)), device=DEV)[None, None]
    y, x = torch.meshgrid(torch.arange(high, device=DEV), torch.arange(wide, device=DEV), indexing='ij')

    def at(dx, dy):
        q = torch.stack([(x+dx+.5)/wide*2.-1., (y+dy+.5)/high*2.-1.], -1)[None]
        return F.grid_sample(L, q, padding_mode='border', align_corners=False)[0, 0]
    best, size, way = (torch.zeros(high, wide, device=DEV) for _ in range(3))
    for w, long in SCALES:
        for k in range(16):
            a = np.pi*k/16.
            t = np.array([np.cos(a), np.sin(a)])
            n = np.array([-t[1], t[0]])
            steps = np.linspace(-1., 1., 7)*long
            line = torch.stack([at(*(t*s)) for s in steps])
            one, two = (torch.stack([at(*(t*s+side*n*w)) for s in steps[::2]]).mean(0) for side in (1., -1.))
            # A line goes on; a speck or the rim of a cloud does not.
            r = torch.minimum(one, two)-(.6*line.mean(0)+.4*line.amax(0))
            on = r > best*1.12
            best = torch.where(on, r, best)
            size = torch.where(on, torch.full_like(best, w), size)
            way = torch.where(on, torch.full_like(best, a), way)
    return (q.cpu().numpy() for q in (best, size, way))


def solid(Y, mask, size, body):
    """The wood itself: what is nearer to the darkness of its line than to the
    light beside it."""
    L = np.log2(np.maximum(cv2.GaussianBlur(Y, (0, 0), .5), .012))
    light, near = np.zeros_like(L), cv2.dilate(size.astype(np.float32), np.ones((5, 5)))
    for least, k in ((0., 11), (4., 21), (9., 45), (15., 81), (25., 141), (40., 221)):
        disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        light = np.where(near > least, cv2.morphologyEx(L, cv2.MORPH_CLOSE, disc), light)
    dark = cv2.GaussianBlur(cv2.erode(L, np.ones((5, 5))), (0, 0), 2.)
    # The blue between two clouds is dark as well, and as wide as a limb.
    clear = (cv2.erode(size.astype(np.float32), np.ones((3, 3))) > 6.) & (cv2.GaussianBlur(Y, (0, 0), 1.5) > .34)
    wood = (mask & ~clear & (L < light-.5*np.maximum(light-dark, .3))) | body
    wood = cv2.morphologyEx(wood.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
    wood = remove_small_holes(wood, max_size=40)
    return remove_small_objects(wood, max_size=10)


def widths(p, linear, size):
    """How wide the wood is along a line: as much light as is missing across it."""
    soft = cv2.GaussianBlur(p.astype(np.float32), (1, 9), 0).astype(float)
    t = np.gradient(soft, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-6)
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    b = median_filter(size[p[:, 0].astype(int), p[:, 1].astype(int)], 9, mode='nearest').clip(2.)
    s = np.linspace(-1., 1., 25)[None]*(1.7*b[:, None]+1.)
    q = map_coordinates(linear, [p[:, :1]+n[:, :1]*s, p[:, 1:]+n[:, 1:]*s], order=1, mode='nearest')
    side = np.minimum(q[:, :3].mean(1), q[:, -3:].mean(1)).clip(.004)[:, None]
    dark = np.minimum(.030, .5*side)
    return np.clip((side-q)/(side-dark), 0., 1.).sum(1)*(s[:, 1]-s[:, 0])


def grown(Y, best, size, way, mask, trunks, feet, below=None, least=8, thick=None, limbs=()):
    """The lines of all trees. A trunk is a row of (x, y, width) from its foot
    upwards; a foot is where one begins that nobody has measured; limbs are rows
    like those of trunks, each with the number of its trunk."""
    high, wide = Y.shape
    linear = np.where(Y < .04045, Y/12.92, ((Y+.055)/1.055)**2.4)
    body, owner = np.zeros((high, wide), np.uint8), np.full((high, wide), -1)
    place = np.zeros((high, wide), int)
    lines = []
    for k, (mother, line) in enumerate([(-1, q) for q in trunks]+list(limbs)):
        x, y, w = np.asarray(line, float).T
        at = 0
        if mother >= 0:
            q = lines[mother]
            at = int(np.hypot(q['p'][:, 0]-y[0], q['p'][:, 1]-x[0]).argmin())
            x, y, w = np.r_[q['p'][at, 1], x], np.r_[q['p'][at, 0], y], np.r_[w[0], w]
        s = np.r_[0., np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
        q = np.arange(0., s[-1]+1., 1.)
        x, y, w = (np.interp(q, s, v) for v in (x, y, w))
        for a, b, c in zip(x, y, w):
            cv2.circle(body, (int(round(a)), int(round(b))), max(int(.46*c), 1), 1, -1)
        on = (x >= 0.) & (x < wide) & (y >= 0.) & (y < high)
        owner[y[on].astype(int), x[on].astype(int)] = k
        place[y[on].astype(int), x[on].astype(int)] = np.flatnonzero(on)
        lines.append(dict(tree=k if mother < 0 else mother, parent=mother, at=at, p=np.stack([y, x], 1), w=w))
    body = body > 0
    wood = solid(Y, mask, size, body if thick is None else body | thick)
    if below is not None:
        wood &= ~below
    deep = cv2.distanceTransform(np.pad(wood, 1, mode='edge').astype(np.uint8), cv2.DIST_L2, 5)[1:-1, 1:-1]
    bone = skeletonize(wood)
    for x, y in feet:
        k = len(lines)
        owner[y, x] = k
        lines.append(dict(tree=k, parent=-1, at=0, p=np.array([[y, x]], float), w=np.array([3.])))
    allowed = cv2.dilate((mask | body).astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    if below is not None:
        allowed &= ~below
    number = np.full((high, wide), -1)
    node = np.argwhere(allowed)
    number[allowed] = np.arange(len(node))
    # The middle of the wood is the easiest way, and through the air the hardest.
    price = np.where(bone, 1., np.where(wood, 5., np.where(mask, 14., 34.)))
    price[body] = 1.6
    rows, cols, cost = [], [], []
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
        q = node+[dy, dx]
        on = (q[:, 0] >= 0) & (q[:, 0] < high) & (q[:, 1] >= 0) & (q[:, 1] < wide)
        a, b = node[on], q[on]
        j = number[b[:, 0], b[:, 1]]
        on = j >= 0
        a, b, j = a[on], b[on], j[on]
        long = np.hypot(dy, dx)
        across = np.abs(np.sin(np.arctan2(dy, dx)-way[b[:, 0], b[:, 1]]))
        # Wood grows upwards and outwards. Down it goes only where it must.
        down = 1.+1.6*max(dy/long, 0.)
        c = long*.5*(price[a[:, 0], a[:, 1]]+price[b[:, 0], b[:, 1]])*(1.+1.5*across**2)*down
        rows.append(number[a[:, 0], a[:, 1]])
        cols.append(j)
        cost.append(c)
    graph = coo_matrix((np.concatenate(cost), (np.concatenate(rows), np.concatenate(cols))), (len(node), len(node))).tocsr()
    seed = np.argwhere((owner >= 0) & allowed)
    far, back, _ = dijkstra(graph, True, number[seed[:, 0], seed[:, 1]], return_predecessors=True, min_only=True)
    bone &= ~body & allowed
    ends = bone & (convolve(bone.astype(int), np.ones((3, 3), int), mode='constant') == 2)
    tips = number[ends]
    tips = tips[np.isfinite(far[tips])]
    tips = tips[np.argsort(-far[tips])]
    used, where = np.full(len(node), -1), np.zeros(len(node), int)
    own = number[seed[:, 0], seed[:, 1]]
    used[own], where[own] = owner[seed[:, 0], seed[:, 1]], place[seed[:, 0], seed[:, 1]]
    inside = body[node[:, 0], node[:, 1]]
    good = (mask | wood)[node[:, 0], node[:, 1]]
    half = deep[node[:, 0], node[:, 1]]
    for tip in tips:
        path = [tip]
        while used[path[-1]] < 0:
            path.append(back[path[-1]])
        path = np.array(path[::-1])
        parent, at = int(used[path[0]]), int(where[path[0]])
        p = node[path].astype(float)
        # A bump on a limb is no twig: it has to come out of the limb first.
        out = ~inside[path] & (np.linalg.norm(p-p[0], axis=1) > 1.15*half[path[0]]+1.)
        if out.sum() < least or good[path][out].mean() < .72:
            continue
        w = widths(p, linear, size)
        w = np.where(half[path] > 2.6, 2.*half[path]-.6, np.minimum(w, 2.*half[path]+1.))
        w[~out & (np.arange(len(w)) < np.argmax(out))] = np.median(w[out][:max(out.sum()//4, 4)])
        used[path[1:]], where[path[1:]] = len(lines), np.arange(1, len(path))
        lines.append(dict(tree=lines[parent]['tree'], parent=parent, at=at, p=p, w=w))
    # What a foot carries highest is its trunk, and the foot itself no line.
    for n in range(len(lines)):
        line = lines[n]
        w = median_filter(line['w'], 15, mode='nearest')
        if line['parent'] >= 0:
            mother = lines[line['parent']]
            limit = float(mother['w'][min(line['at'], len(mother['w'])-1)])*(1. if len(mother['p']) > 1 else 99.)
            w = np.minimum.accumulate(np.minimum(gaussian_filter1d(w, 4.), limit))
            w = np.maximum(w, .4)
        line['w'] = w
    return lines


def photograph(file, above):
    """The trees of the photograph and what goes on above it."""
    Y = brightness(cv2.imread(file))
    best, size, way = dark_lines(Y)
    high, wide = Y.shape
    x, rows = np.arange(wide), np.arange(high)[:, None]-above
    edge, ridge = (np.interp(x, *np.array(q, float).T) for q in (view.EDGE, view.RIDGE))
    # What the canvas does not cover is white, and its rim is no wood.
    empty = cv2.morphologyEx((cv2.imread(file).min(2) > 252).astype(np.uint8), cv2.MORPH_OPEN, np.ones((25, 25), np.uint8))
    empty[above-60:] = 0
    best[cv2.dilate(empty, np.ones((31, 31), np.uint8)) > 0] = 0.
    # The ridge and the far shore are dark lines too, but no wood.
    flat = np.abs(np.sin(way)) < .26
    best[flat & (rows > ridge[None]-7.) & (rows < 735.)] = 0.
    mask = np.where(rows < ridge[None]-2., apply_hysteresis_threshold(best, .16, .40), apply_hysteresis_threshold(best, .22, .50))
    below = rows >= edge[None]-1.
    mask = remove_small_objects(mask & ~below, max_size=14)
    trunks = [np.array(s.line)+[0., above, 0.] for s in view.STEMS]
    taken = np.zeros(wide, bool)
    for s in view.STEMS:
        on = abs(x-np.interp(edge[int(np.clip(s.line[0, 0], 0, wide-1))]-9., s.line[::-1, 1], s.line[::-1, 0])) < .5*s.line[0, 2]+4.
        taken |= on
    upright, feet, run = abs(abs(np.degrees(way))-90.) < 38., [], []
    for k in range(wide+1):
        on = k < wide and mask[int(edge[k])-9+above, k] and upright[int(edge[k])-9+above, k] and not taken[k]
        if on:
            run.append(k)
        elif run:
            if len(run) >= 3:
                feet += [(int(part[len(part)//2]), int(edge[part[len(part)//2]])-9+above) for part in np.array_split(np.array(run), max(1, round(len(run)/14)))]
            run = []
    thick = cv2.morphologyEx((Y < .36).astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))) > 0
    thick[above:] = False
    limbs = [(k, q+[0., above, 0.]) for k, s in enumerate(view.STEMS) for q in s.limbs]
    lines = grown(Y, best, size, way, mask, trunks, feet, below, thick=thick, limbs=limbs)
    for line in lines:
        line['p'][:, 0] -= above
    return lines


def sheet(file, feet=6):
    """Whole trees on white, side by side."""
    image = cv2.resize(cv2.imread(file), None, fx=2., fy=2., interpolation=cv2.INTER_CUBIC)
    Y = brightness(image)
    best, size, way = dark_lines(Y)
    mask = remove_small_objects(apply_hysteresis_threshold(best, .10, .30), max_size=20)
    dark = cv2.morphologyEx((Y < .66).astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    many, label, stats, _ = cv2.connectedComponentsWithStats(dark)
    big = sorted(sorted(range(1, many), key=lambda k: -stats[k, cv2.CC_STAT_AREA])[:feet], key=lambda k: stats[k, cv2.CC_STAT_LEFT])
    seeds = []
    below = np.zeros(Y.shape, bool)
    for k in big:
        x0, y0, w, h, _ = stats[k]
        row = y0+h-int(.075*h)-8
        on = np.flatnonzero(label[row] == k)
        seeds.append((int(on.mean()), row))
        below[row+2:, max(x0-60, 0):x0+w+60] = True
    mask &= ~below
    return grown(Y, best, size, way, mask, [], seeds, below, 9, binary_fill_holes((dark > 0) & ~below))


def packed(lines, name):
    begin = np.r_[0, np.cumsum([len(q['p']) for q in lines])]
    return {name+'_begin': begin, name+'_p': np.concatenate([q['p'] for q in lines]).astype('f4'), name+'_w': np.concatenate([q['w'] for q in lines]).astype('f4'),
            name+'_of': np.array([(q['tree'], q['parent'], q['at']) for q in lines], 'i4')}


def unpacked(file, name):
    d = np.load(file)
    begin, p, w, of = (d[f'{name}_{k}'] for k in ('begin', 'p', 'w', 'of'))
    return [dict(tree=int(t), parent=int(m), at=int(a), p=p[i:j].astype(float), w=w[i:j].astype(float)) for (t, m, a), i, j in zip(of, begin, begin[1:])]


def drawn(lines, shape, above, file):
    rng = np.random.default_rng(3)
    image, colour = np.full((*shape, 3), 255, np.uint8), rng.integers(10, 200, (4096, 3))
    for q in lines:
        p, w = q['p'][:, ::-1]+[0., above], q['w']
        for a in range(0, len(p), 12):
            part = p[a:a+13]
            cv2.polylines(image, [(part*8.).round().astype(np.int32)], False, tuple(int(v) for v in colour[q['tree']]), int(max(1, round(float(w[a:a+13].mean())))), cv2.LINE_AA, 3)
    cv2.imwrite(file, image)


if __name__ == '__main__':
    canvas, above, forms, out = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    a, b = photograph(canvas, above), sheet(forms)
    np.savez_compressed(out, **packed(a, 'photo'), **packed(b, 'sheet'))
    for name, lines in (('photo', a), ('sheet', b)):
        print(name, 'trees', len({q['tree'] for q in lines}), 'lines', len(lines), 'metres of pixels', round(sum(len(q['p']) for q in lines)/1000), 'thousand')
    drawn(a, (above+1100, 2000), above, out.replace('.npz', '-photo.png'))
    big = cv2.imread(forms)
    drawn(b, (2*big.shape[0], 2*big.shape[1]), 0, out.replace('.npz', '-sheet.png'))
