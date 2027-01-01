"""The mud of a wall as one sheet: what was pressed into the joints between the stones, what
was smeared over some of them, and the coat on the bricks above. Where it ends on a stone,
and where the coat has fallen off the bricks, its edge is round and crumbly.

The sheet is a net of triangles that halves itself where something happens: at such an
edge it is as fine as a grain of gravel, and on a plain stretch a hand wide. Every halving
is shared by both sides of an edge, so it has no cracks. Lengths are in metres."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/q) for q in ('highlands', 'city', 'way')]
import evenly  # noqa: E402
from kit import UP, unit  # noqa: E402
from quick import noise  # noqa: E402
from weather import smooth  # noqa: E402

HALVES = 5                                    # so many times a square of the net can be halved
WIDE, HID = .115, .24                         # its longest sides on a coat, and where most of it lies behind stones


def ruler(marks, long, cell):
    """Places along a line, so many to each square, with every mark at the rim of a square."""
    marks = np.unique(np.round([0., *(m for m in marks if .02 < m < long-.02), long], 4))
    keep = [marks[0]]
    for m in marks[1:]:
        if m-keep[-1] > .015:
            keep.append(m)
    keep[-1] = long
    n = 1 << HALVES
    out = [np.linspace(a, b, max(1, int(np.ceil((b-a)/(cell*n))))*n+1)[:-1] for a, b in zip(keep[:-1], keep[1:])]
    return np.append(np.concatenate(out), long)


def halved(high, zone, s, z, off, wide):
    """Which points of the net are needed: those where the height of the sheet is not what lies
    between its neighbours by more than off, which has a value for each of them, those of the
    zone, and all on which these hang. No side is longer than wide, which has a value for each place too."""
    need = zone.copy()
    ds, dz = np.gradient(s), np.gradient(z)
    for h in (1 << k for k in range(HALVES)):
        w = 2*h
        odd, even = slice(h, None, w), slice(0, None, w)
        # the middles of the sides of the squares
        for a, b, one, two in (((even, odd), dz[odd][None], high[even, :-1:w], high[even, w::w]), ((odd, even), ds[odd][:, None], high[:-1:w, even], high[w::w, even])):
            it = need[a]
            it |= (abs(high[a]-.5*(one+two)) > off[a]) | (w*b > wide[a]*1.02)
            if h > 1:
                q = h//2
                pad = np.pad(need, h)
                i, j = (np.arange(need.shape[k])[a[k]]+h for k in (0, 1))
                for u in (-q, q):
                    for v in (-q, q):
                        it |= pad[np.ix_(i+u, j+v)]
            need[a] = it
        # and the middles of the squares
        it = need[odd, odd]
        for one, two in ((high[:-1:w, :-1:w], high[w::w, w::w]), (high[:-1:w, w::w], high[w::w, :-1:w])):
            it |= abs(high[odd, odd]-.5*(one+two)) > off[odd, odd]
        it |= (w*ds[odd][:, None] > wide[odd, odd]*.72) | (w*dz[odd][None] > wide[odd, odd]*.72)
        it |= need[:-1:w, odd] | need[w::w, odd] | need[odd, :-1:w] | need[odd, w::w]
        need[odd, odd] = it
    return need


def triangles(need, squares):
    """The net itself. squares says which of the large squares are there. The third corner of
    each triangle is the one with the right angle."""
    n = 1 << HALVES
    i, j = np.where(squares)
    i, j = i*n, j*n
    p = lambda u, v: np.stack([i+u*n, j+v*n], 1)
    a, b, c = (np.concatenate(q) for q in ((p(0, 0), p(1, 1)), (p(1, 1), p(0, 0)), (p(1, 0), p(0, 1))))
    done = []
    while len(a):
        twice = a+b
        whole = (twice % 2 == 0).all(1)
        m = twice//2
        cut = whole & need[m[:, 0], m[:, 1]]
        done.append(np.stack([a[~cut], b[~cut], c[~cut]], 1))
        a, b, c, m = a[cut], b[cut], c[cut], m[cut]
        a, b, c = np.concatenate([c, b]), np.concatenate([a, c]), np.concatenate([m, m])
    return np.concatenate(done)


def faces_of(stones, s, z):
    """On the net: which stone lies there, how far its face stands out, and how far from its rim."""
    at = lambda v, line: np.interp(v, line, np.arange(len(line)))
    if not any(len(ring) for ring, _ in stones):
        none = np.zeros((len(s), len(z)))
        return none > 0., none-.05, none, none+9.
    image = Image.new('I', (len(s), len(z)))
    draw = ImageDraw.Draw(image)
    rings, planes = [], []
    for ring, plane in stones:
        rings += list(ring)
        planes += list(plane)
    for k, ring in enumerate(rings):
        draw.polygon([(float(u), float(v)) for u, v in zip(at(ring[:, 0], s), at(ring[:, 1], z))], fill=k+1)
    own = np.asarray(image).T.astype(int)
    planes = np.array(planes).reshape(-1, 5)
    step = float(np.median(np.diff(s))), float(np.median(np.diff(z)))
    out, near = ndimage.distance_transform_edt(own == 0, sampling=step, return_indices=True)
    into = ndimage.distance_transform_edt(own > 0, sampling=step)
    q = planes[np.maximum(own[near[0], near[1]]-1, 0)]
    face = q[..., 2]+q[..., 3]*(s[near[0]]-q[..., 0])+q[..., 4]*(z[near[1]]-q[..., 1])
    return own > 0, face, into, out


def sheet(mesh, shape, long, low, high, seed, stones, tone, cell, holes=(), top=None, floor=None, line=None, wall=None, off=.0022, smear=.165):
    """The mud of one side of a wall. stones are the outlines of its stones and the planes of
    their faces. wall is an adobe.Wall whose coat begins at the height that line gives along it.
    The greater smear is, the less of the mud lies over the stones."""
    flat = [o for o in holes if o.rise is None and not o.ring]
    marks = [v for o in flat for v in (o.at-o.half, o.at+o.half)]
    s0 = ruler(marks, long, cell)
    z0 = low+ruler([v-low for o in flat for v in (o.sill, o.spring)], high-low, cell)
    s, z = np.meshgrid(s0, z0, indexing='ij')
    level = np.full(len(s0), high) if top is None else np.minimum(np.asarray(top(s0), float), high)
    z = np.minimum(z, level[:, None])
    shown = s.shape
    p = np.stack([s.ravel()+.51*seed, z.ravel(), 0.*s.ravel()], 1)
    wave = lambda size, k: noise(p, size, k).reshape(shown)-.5
    solid, face, into, out = faces_of(stones, s0, z0)
    joint = np.minimum(-.018+.024*wave(.62, 621)+.014*wave(.17, 622), .002)
    # Some of it was smeared over the stones with the hand.
    over = (.66*wave(.23, 631)+.24*wave(.085, 632)+.05*wave(.030, 633)-smear)/.060
    mark, coat, rough, own = np.full(shown, -1.), joint+.012, np.zeros(shown), np.zeros(shown)
    if wall is not None:
        begun = (z-line(s0)[:, None])/.080
        above = begun+1.5*wave(.21, 634)+.65*wave(.070, 635)+.20*wave(.026, 636)
        over = np.maximum(over, above)
        on = begun > -3.2
        hold = .34*smooth((2.6-above[on])/1.8)
        d, mark[on], rough[on], own[on] = wall.field(s[on], z[on], hold)
        coat[on] = d
    covered = smooth(.5+.5*over)
    # Within the rim of a stone the mud lies well behind its face, or well over it.
    behind = np.where(solid, np.minimum(joint, face-.011*smooth(into/.006)), joint)
    lies = face+.0085-.055*smooth((out-.008)/.030)
    lies = ndimage.gaussian_filter(lies, .009/cell)
    k = .006
    before = np.maximum(coat, lies)+k*np.log1p(np.exp(-abs(coat-lies)/k))
    d = behind+(before-behind)*covered
    end = np.minimum(np.minimum(s, long-s), (level[:, None]-z) if wall is not None and not wall.roofed else 9.)
    d = d-.030*smooth((.045-end)/.045)**2
    below = z < (-9e9 if floor is None else np.asarray(floor(s0), float)[:, None]-.10)
    # Where something ends the net is as fine as it can be.
    bare = mark > 0.
    edge = np.zeros(shown, bool)
    edge[:-1] |= bare[:-1] != bare[1:]
    edge[:, :-1] |= bare[:, :-1] != bare[:, 1:]
    zone = ndimage.binary_dilation(edge)
    zone |= solid & (abs(d-face) < .0045) & (into > .004) & (covered > .10) & (covered < .97)
    if wall is not None and wall.sort == 'lime':
        ends = covered > .5
        edge[:] = False
        edge[:-1] |= ends[:-1] != ends[1:]
        edge[:, :-1] |= ends[:, :-1] != ends[:, 1:]
        zone |= edge
    # Under a stone nobody sees the mud, and between stones and on bare bricks the eye has other things to hold on to.
    fair = np.where(bare, 2.5*off, np.where(covered > .98, off, 2.*off))
    fair[(solid & (d < face-.003)) | below] = 9.
    zone &= ~below
    wide = np.where(covered > .02, WIDE if cell < .02 else 1.4*WIDE, HID)
    need = halved(d, zone, s0, z0, fair, wide)
    n = 1 << HALVES
    cs, cz = .5*(s0[n::n]+s0[:-1:n])[:, None], .5*(z0[n::n]+z0[:-1:n])[None]
    squares = np.broadcast_to(z0[n::n][None] > (-9e9 if floor is None else np.asarray(floor(cs[:, 0]), float)[:, None]-.14), (cs.shape[0], cz.shape[1])).copy()
    for o in flat:
        squares &= ~((abs(cs-o.at) < o.half) & (cz > o.sill) & (cz < o.spring))
    f = triangles(need, squares)
    f = f[..., 0]*len(z0)+f[..., 1]
    u, v = s.ravel(), z.ravel()
    # What lies above a sloping head has shrunk to nothing.
    area = abs((u[f[:, 1]]-u[f[:, 0]])*(v[f[:, 2]]-v[f[:, 0]])-(u[f[:, 2]]-u[f[:, 0]])*(v[f[:, 1]]-v[f[:, 0]]))
    f = f[area > 1e-8]
    for o in holes:
        if o.rise is not None or o.ring:
            f = f[abs(u[f].mean(1)-o.at) > o.width(v[f].mean(1), .5*o.ring)]
    if not len(f):
        return None
    use, f = np.unique(f, return_inverse=True)
    f = f.reshape(-1, 3)
    # The net is seen from behind until it is turned round.
    f = f if shape.turned else f[:, ::-1]
    slope_s, slope_z = np.gradient(d, s0, axis=0).ravel()[use], np.gradient(d, z0, axis=1).ravel()[use]
    u, v, high_, p = u[use], v[use], d.ravel()[use], p[use]
    along, front = (np.broadcast_to(q, (len(use), 3)) for q in shape.axes(u))
    normal = unit(front-np.clip(slope_s, -2., 2.)[:, None]*along-np.clip(slope_z, -2., 2.)[:, None]*UP)
    rgb = np.asarray(tone)*np.exp(.34*(noise(p, .8, 623)-.5)+.34*(noise(p, .12, 624)-.5))[:, None]
    much = covered.ravel()[use]
    if wall is not None:
        gone = smooth((mark.ravel()[use]+.009)/.018)
        rgb += (wall.paint(u, v, gone, rough.ravel()[use], own.ravel()[use])-rgb)*(much*smooth((z.ravel()[use]-line(u)+.2)/.2))[:, None]
    more = np.column_stack([shape.at(u, v, high_), normal, rgb, u+1.7*seed, v, u, v, mark.ravel()[use], much-.5])
    pick = np.zeros(len(f), int)
    names = ('mudcoat', 'mudbrick')
    if wall is not None:
        more, f, pick = evenly.parted(more, f, pick, 13, 1)
        if wall.sort == 'lime':
            # Above the stones the coat is lime, and only there.
            whole = pick == 1
            lime, g, side = evenly.parted(more, f[~whole], np.zeros((~whole).sum(), int), 14, 2)
            f, pick, more = np.concatenate([f[whole], g]), np.concatenate([pick[whole], side]), lime
            names = ('mudcoat', 'mudbrick', 'limewash')
    for k, kind in enumerate(names):
        g = f[pick == k]
        if len(g):
            q, g = np.unique(g, return_inverse=True)
            w = more[q]
            mesh.add(w[:, :3], unit(w[:, 3:6]), w[:, 11:13] if kind == 'mudbrick' else w[:, 9:11], w[:, 6:9], kind, g.reshape(-1, 3), .95)
    # How far it stands out anywhere, for whatever joins it.
    return lambda a, b: ndimage.map_coordinates(d, [np.interp(a, s0, np.arange(len(s0))), np.interp(b, z0, np.arange(len(z0)))], order=1, mode='nearest')


__all__ = ['sheet']
