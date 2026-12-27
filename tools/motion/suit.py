"""The black suit with white balls on the joints, for the motion studio
(docs/engineering/motion-studio.md).

Usage: python tools/motion/suit.py RESIDENT_FOLDER OUT_FOLDER [ANATOMY_FOLDER]

It takes somebody as he is fitted for the game and writes the same person in a
suit from head to foot that leaves only the face free, with a headband over it.
Body, stature and gait are his own, so he moves as he does everywhere else. The
suit follows the joints as his bare skin does, and its feet are as thick below as his
boots, since his gait counts on them. Whatever it covers is not in the file. Whoever has no anatomy to fight with can borrow
that of somebody else: it says where a blow meets him, and nothing else here.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix, diags, identity
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

sys.path[:0] = [str(Path(__file__).resolve().parents[1]/'people')]
from mesh import unit, vertex, write_item  # noqa: E402

BLACK, WHITE = (.013, .013, .015), (.86, .86, .84)
BALL = .0085
NECK, SHAFT = (1.470, .981), .13   # metres, and the share of his height above the usual one
COLLAR = .13                       # so far to each side reaches what belongs to the hood
STAND = .0025
HEM = .018, .0045                  # over so much of its breadth it goes so deep under what lies beside it
CELL, BRIDGES = .0025, .016        # of the hood and the feet, and the gaps that they pass over
SCALP = .007
# Where the balls sit: a joint or a place between two, which way it looks from
# there, and how far from there it is at the most. The left side has the others.
MIDDLE = {
    'neck-back': ('C7', (0., 1., .15), .12), 'back': ('T10', (0., 1., 0.), .20), 'loin': ('L4', (0., 1., 0.), .20),
    'collar': ('notch', (0., -1., .2), .12), 'breastbone': ('T8', (0., -1., 0.), .20), 'belly': ('L3', (0., -1., 0.), .22),
}
SIDES = {
    'shoulder': ('shoulder', (.45, 0., 1.), .10), 'arm': ('arm', (1., 0., 0.), .09), 'elbow': ('elbow', (1., .35, 0.), .08),
    'forearm': ('forearm', (1., .2, 0.), .08), 'wrist': ('wrist', (.7, .7, 0.), .06), 'hand': ('hand', (1., .1, 0.), .06),
    'hip-front': ('hip-front', (.25, -1., 0.), .16), 'hip-side': ('hip', (1., 0., .1), .16), 'hip-back': ('hip-back', (.1, 1., 0.), .18),
    'thigh': ('thigh', (.3, -1., 0.), .13), 'knee': ('knee', (1., 0., 0.), .09), 'knee-front': ('knee', (0., -1., 0.), .09),
    'shin': ('shin', (.2, -1., 0.), .09), 'calf': ('calf', (0., 1., 0.), .10), 'ankle': ('ankle', (1., 0., .1), .07),
    'heel': ('heel', (0., 1., .1), .08), 'toe': ('toe', (.1, -.3, 1.), .07),
}

ARM = ('shoulder', 'arm', 'elbow', 'forearm', 'wrist', 'hand')


def places(h, inset):
    """The joints of whoever stands so much higher than the usual man, in the
    pose in which he was fitted (src/people/skeleton.rs)."""
    shoulder, elbow = inset
    p = dict(shoulder=(.204-shoulder, .019, 1.409+.956*h), elbow=(.220-elbow, .016, 1.111+.674*h),
             wrist=(.246, -.041, .854+.478*h), hip=(.087, .004, .876+.696*h), knee=(.086, -.015, .482+.414*h), ankle=(.087, .006, .069))
    p = {k: np.array(v) for k, v in p.items()}
    p['arm'], p['forearm'] = .5*(p['shoulder']+p['elbow']), .45*p['elbow']+.55*p['wrist']
    p['hand'] = p['wrist']-[0., .01, .075]
    p['thigh'], p['shin'] = .5*(p['hip']+p['knee']), .55*p['knee']+.45*p['ankle']
    p['calf'] = .7*p['knee']+.3*p['ankle']
    p['hip-front'], p['hip-back'] = p['hip']+[.03, 0., .09], p['hip']+[-.035, 0., .11]
    p['heel'], p['toe'] = np.array([.087, .04, .05]), np.array([.092, -.135, .03])
    for name, z in dict(C7=1.475, notch=1.425, T8=1.30, T10=1.24, L3=1.10, L4=1.06).items():
        p[name] = np.array([0., .02, z+.85*h])
    return p


def compact(v, t):
    used, t = np.unique(t, return_inverse=True)
    return v[used], t.reshape(-1, 3)


def read(folder, item):
    path = folder/f"{item['asset']}.bin"
    v = np.fromfile(path, '<f4', 16*item['vertices']).reshape(-1, 16)
    t = np.fromfile(path, '<u4', offset=v.nbytes).reshape(-1, 3)
    ends = np.cumsum([s['triangles'] for s in item['sections']])
    return v, np.split(t, ends[:-1])


def strands(v, t, fits):
    """The hairs of which every point fits."""
    first, t = t.min(), t-t.min()
    n = t.max()+1
    count, own = connected_components(coo_matrix((np.ones(2*len(t), bool), (t[:, [0, 1]].ravel(), t[:, [1, 2]].ravel())), (n, n)), False)
    out = np.zeros(count, bool)
    out[own[~fits(v[first:first+n, :3])]] = True
    return t[~out[own[t[:, 0]]]]+first


class Face:
    """What the hood leaves free: an oval round the eyes, the nose and the mouth."""

    def __init__(self, eyes, h):
        self.scale = 1.+1.3*(h-.015)
        self.high = eyes[2]-.030*self.scale
        self.front = eyes[1]

    def within(self, p, wider=0.):
        x, z = p[:, 0]/(.066*self.scale+wider), (p[:, 2]-self.high)/(.092*self.scale+wider)
        return (x*x+z*z < 1.) & (p[:, 1] < self.front+.085)


def welded(p):
    _, first, same = np.unique(np.rint(p*1e5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    return first, same.ravel()


def suit(p, t, hands):
    """A smooth cloth round this skin. Less smooth where he has hands."""
    first, same = welded(p)
    p, t = p[first], same[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    n = len(p)
    near = neighbours(t, n)
    side = np.concatenate([np.sort(t[:, k], 1) for k in ([0, 1], [1, 2], [2, 0])])
    side, count = np.unique(side, axis=0, return_counts=True)
    rim = np.zeros(n, bool)
    rim[side[count == 1]] = True
    soft = np.where(rim, 0., np.where(hands(p), .12, .6))[:, None]
    q = p.copy()
    for _ in range(60):
        q += soft*(near@q-q)
    way = np.zeros_like(q)
    face = np.cross(q[t[:, 1]]-q[t[:, 0]], q[t[:, 2]]-q[t[:, 0]])
    for k in range(3):
        np.add.at(way, t[:, k], face)
    way = unit(way)
    # It never lies under the skin.
    out = np.maximum(np.einsum('ij,ij->i', p-q, way), 0.)
    for _ in range(6):
        out = np.maximum(out, near@out)
    for _ in range(10):
        out = np.maximum(.5*(out+near@out), 0.)
    # Its edges go down into whatever lies beside them, so that none stands off.
    _, part = connected_components(near, directed=False)
    far = np.full(n, HEM[0])
    for k in np.unique(part[rim]):
        own = np.flatnonzero(part == k)
        far[own] = np.minimum(cKDTree(q[own[rim[own]]]).query(q[own])[0], HEM[0])
    e = far/HEM[0]
    return q+way*(out+STAND-HEM[1]*(1.-e*e*(3.-2.*e)))[:, None], way, t


def neighbours(t, n):
    """The mean of all corners next to each one, as a matrix."""
    i, j = t[:, [0, 1, 1, 2, 2, 0]].ravel(), t[:, [1, 0, 2, 1, 0, 2]].ravel()
    near = coo_matrix((np.ones(len(i)), (i, j)), (n, n)).tocsr()
    near.data[:] = 1.
    return diags(1./np.maximum(np.asarray(near.sum(1)).ravel(), 1.))@near


def tight(p, t, skin):
    """Loose linen laid close round him: near its hems it meets the skin, and
    where there is none it comes in as far as it does there."""
    first, same = welded(p)
    p, t = p[first], same[t]
    far, k = cKDTree(skin).query(p, k=8)
    rim = np.flatnonzero((far[:, 0] < .06) & (np.abs(skin[k[:, 0], 2]-p[:, 2]) < .008))
    k = k[rim]
    fixed = np.zeros(len(p), bool)
    fixed[rim] = True
    move = np.zeros_like(p)
    move[rim] = skin[k].mean(1)-p[rim]
    lap = (identity(len(p))-neighbours(t, len(p))).tocsr()
    free = np.flatnonzero(~fixed)
    move[free] = spsolve(lap[free][:, free].tocsc(), -(lap[free][:, rim]@move[rim]))
    return p+move, t


def shell(points, faces, stand, keep, cut):
    """A smooth skin so far outside of these faces, over all small gaps. They
    were cut off at their top, or at their bottom if `cut` is 0."""
    from skimage.measure import marching_cubes

    a, b, c = (points[faces[:, k]] for k in range(3))
    long = np.max([np.linalg.norm(p-q, axis=1) for p, q in ((a, b), (b, c), (c, a))], 0)
    count = np.ceil(long/(.7*CELL)).astype(int)
    dense = np.concatenate([(a+(b-a)*(i/n)+(c-a)*(j/n))[count == n]
                            for n in np.unique(count[count > 0]) for i in range(n+1) for j in range(n+1-i)])
    low = dense.min(0)-.04
    at = np.rint((dense-low)/CELL).astype(int)
    grid = np.zeros(np.rint((dense.max(0)+.04-low)/CELL).astype(int)+1, bool)
    grid[tuple(at.T)] = True
    ends = np.flatnonzero(grid.any((0, 1)))[[0, -1]]
    lid = ends[cut]+(1-2*cut)*np.arange(8, 12)   # the edge itself is ragged
    ring = ndimage.binary_closing(grid[:, :, lid].any(2), iterations=6)
    grid[:, :, lid[1]] = ndimage.binary_fill_holes(ring)
    away = ndimage.distance_transform_edt(~grid)*CELL
    # Out over the gaps, and back again from outside only.
    wide = away > BRIDGES
    part, _ = ndimage.label(wide)
    outside = part == part[0, 0, 0]
    back = ndimage.distance_transform_edt(~outside)*CELL
    field = np.where(outside, -ndimage.distance_transform_edt(outside)*CELL, back)
    field = ndimage.gaussian_filter(BRIDGES-field, 2.2)
    v, t, _, _ = marching_cubes(field, stand, gradient_direction='ascent')
    v = v*CELL+low
    t = t[keep(v)[t].all(1)]
    v, t = compact(v, t)
    way = np.zeros_like(v)
    face = np.cross(v[t[:, 1]]-v[t[:, 0]], v[t[:, 2]]-v[t[:, 0]])
    for k in range(3):
        np.add.at(way, t[:, k], face)
    way = unit(way)
    if np.einsum('ij,ij->', way, v-v.mean(0)) < 0.:
        way, t = -way, t[:, ::-1]
    return v, way, t


def ball(centre, radius):
    a, b = np.meshgrid(np.linspace(0., np.pi, 13), np.linspace(0., 2.*np.pi, 25), indexing='ij')
    n = np.stack([np.sin(a)*np.cos(b), np.sin(a)*np.sin(b), np.cos(a)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(12), np.arange(24), indexing='ij')
    q = (i*25+j).ravel()
    t = np.concatenate([np.stack([q, q+25, q+26], 1), np.stack([q, q+26, q+1], 1)])
    p = centre+radius*n
    t = t[np.linalg.norm(np.cross(p[t[:, 1]]-p[t[:, 0]], p[t[:, 2]]-p[t[:, 0]]), axis=1) > 1e-12]
    return p, n, t


def several(balls):
    v, t, at = [], [], 0
    for p, n, f in balls:
        v.append(vertex(p, n, WHITE, .55, .045))
        t.append(f+at)
        at += len(p)
    return np.concatenate(v), np.concatenate(t)


def seat(p, n, start, way, reach):
    """The point of the surface that one meets on this way from there."""
    way = np.array(way)/np.linalg.norm(way)
    d = p-start
    far = d@way
    off = np.linalg.norm(d-far[:, None]*way, axis=1)
    fits = (far > 0.) & (far < reach) & (n@way > .3)
    if not fits.any():
        raise ValueError(f'no surface near {start}')
    k = np.flatnonzero(fits)[np.argmin(off[fits])]
    return p[k]+n[k]*BALL*.8


def band(p, h):
    """A headband over the hair, with a ball on the forehead."""
    z = 1.672+h
    near = p[np.abs(p[:, 2]-z) < .016]
    mid = np.array([0., .5*(near[:, 1].min()+near[:, 1].max())])
    d = near[:, :2]-mid
    angle, far = np.arctan2(d[:, 1], d[:, 0]), np.hypot(*d.T)
    a = np.linspace(-np.pi, np.pi, 97)
    r = np.array([np.percentile(far[np.abs((angle-k+np.pi) % (2.*np.pi)-np.pi) < .09], 97.) for k in a[:-1]])
    r = np.convolve(np.tile(r, 3), np.ones(9)/9., 'same')[96:192]+.003
    r = np.append(r, r[0])
    flat = np.stack([np.cos(a), np.sin(a)], 1)
    rows = [(0., -.014), (.0015, -.0125), (.0015, .0125), (0., .014), (-.004, .014), (-.004, -.014)]
    v = np.stack([np.column_stack([mid+flat*(r+o)[:, None], np.full(97, z+u)]) for o, u in rows])
    q = np.arange(5)[:, None]*97+np.arange(96)[None]
    q = q.ravel()
    t = np.concatenate([np.stack([q, q+1, q+98], 1), np.stack([q, q+98, q+97], 1)])
    p = v.reshape(-1, 3)
    n = np.zeros_like(p)
    face = np.cross(p[t[:, 1]]-p[t[:, 0]], p[t[:, 2]]-p[t[:, 0]])
    for k in range(3):
        np.add.at(n, t[:, k], face)
    out = np.column_stack([np.tile(flat, (6, 1)), np.zeros(len(p))])
    if np.einsum('ij,ij->', n[97:291], out[97:291]) < 0.:
        n, t = -n, t[:, ::-1]
    balls = []
    for turn in (-90., -20., 200., 90.):
        k = np.argmin(np.abs((a-np.radians(turn)+np.pi) % (2.*np.pi)-np.pi))
        balls.append(ball(np.append(mid+flat[k]*(r[k]+BALL*.8), z), BALL))
    return vertex(p, unit(n), BLACK, .8, .035), t, balls


def link(source, target):
    if target.exists():
        target.unlink()
    os.link(source, target)


def seal(source, dest, text, motion):
    """What lies inside him, for this outfit (src/combat/anatomy.rs)."""
    for file in ('anatomy.hga', 'clothes.hga'):
        if (source/file).exists():
            data = bytearray((source/file).read_bytes())
            data[4:36] = hashlib.sha256(text).digest()
            data[36:44] = np.array([motion['stature'], motion.get('spread', 0.)], '<f4').tobytes()
            if file == 'clothes.hga':
                # Whatever a blade cuts there is the suit, his second item.
                np.frombuffer(data, '<u4', offset=44)[1::2] = 2
            (dest/file).write_bytes(data)


def make(source, dest, inside=None):
    raw = json.loads((source/'resident.json').read_text(encoding='utf8'))
    items = {item['slot']: item for item in raw['items'] if item.get('worn', True)}
    motion = raw['motion']
    h, sole = motion['stature'], motion['sole_z']
    at = places(h, motion.get('inset', (0., 0.)))
    dest.mkdir(parents=True, exist_ok=True)
    neck = NECK[0]+NECK[1]*h
    body = items['body']
    v, sections = read(source, body)
    kinds = [section['layer'] for section in body['sections']]
    skin = sections[kinds.index('skin')]
    white = next(t for section, t in zip(body['sections'], sections) if section.get('binding') == 'gaze')
    face = Face(v[np.unique(white), :3].mean(0), h)
    parts, linen = [], []
    for section, t in zip(body['sections'], sections):
        layer = section['layer']
        if layer == 'skin':
            # The lining of the mouth and the lids belong to the face.
            t = t[(v[t, 2] > neck-.05).all(1) & face.within(v[t[:, 0], :3], .02)]
        elif layer == 'hair':
            t = strands(v, t, lambda p: face.within(p, -.002))
        elif layer == 'cloth':
            linen.append((v[:, :3], t))
            continue
        if len(t):
            parts.append(((layer, section['binding']) if 'binding' in section else layer, *compact(v, t)))
    name = 'suit-body'
    out = [dict(write_item(dest, 'body', name, parts), surface=True)]
    link(source/f"{body['asset']}.maps", dest/f'{name}.maps')

    # Trunk and limbs. Of whoever has linen that hides the skin below it, the
    # linen is taken instead.
    # Broad shoulders are higher beside the hood than its lower edge.
    side = np.abs(v[:, 0]) > COLLAR-.03
    trunk = (v[:, 2] < neck+.06*side) & (v[:, 2] > SHAFT-.03)
    p, t = compact(v[:, :3], skin[trunk[skin].all(1)])
    if items['braies']['asset'] == 'linen-cover':
        u, (f,) = read(source, items['braies'])
        linen.append((u[:, :3], f))
    for u, f in linen:
        u, f = compact(u, f)
        if items['braies']['asset'] != 'linen-cover':
            u, f = tight(u.astype(float), f, p)
        p, t = np.concatenate([p, u]), np.concatenate([t, f+len(p)])
    wrist = at['wrist'][2]
    cloth = [suit(p.astype(float), t.astype(np.int64), lambda q: (q[:, 2] < wrist+.02) & (np.abs(q[:, 0]) > .17))]
    head = skin[(v[skin, 2] > neck-.08).all(1) & (np.abs(v[skin, 0]) < COLLAR+.03).all(1)]
    # The hood has room for hair, but not at the throat.
    q, n, f = shell(*compact(v[:, :3].astype(float), head), SCALP,
                    lambda q: ~face.within(q) & (q[:, 2] > neck-.035) & (np.abs(q[:, 0]) < COLLAR), 0)
    q -= n*np.interp(q[:, 2], [neck, neck+.11], [SCALP-STAND, 0.])[:, None]
    cloth.append((q, n, f))
    for sign in (-1., 1.):
        foot = skin[(v[skin, 2] < SHAFT+.05).all(1) & (v[skin, 0]*sign > 0.).all(1)]
        q, n, f = shell(*compact(v[:, :3].astype(float), foot), STAND, lambda q: q[:, 2] < SHAFT, 1)
        low = q[:, 2].min()
        q[:, 2] = np.where(q[:, 2] < .03, .03-(.03-q[:, 2])*(.03-sole)/(.03-low), q[:, 2])
        cloth.append((q, n, f))
    count = np.cumsum([0]+[len(q) for q, _, _ in cloth])
    p, n = np.concatenate([q for q, _, _ in cloth]), np.concatenate([n for _, n, _ in cloth])
    t = np.concatenate([f+k for (_, _, f), k in zip(cloth, count)])
    # Where it was drawn together a face can be left without a side.
    t = t[(np.linalg.norm(n[t], axis=2) > .9).all(1)]
    used, t = np.unique(t, return_inverse=True)
    p, n, t = p[used], n[used], t.reshape(-1, 3)
    out.append(write_item(dest, 'suit', 'motion-suit', [(('cloth', 'skin'), vertex(p, n, BLACK, .78, .035), t)]))

    upper = [ball(seat(p, n, at[joint], way, reach), BALL) for joint, way, reach in MIDDLE.values()]
    lower = []
    for name, (joint, way, reach) in SIDES.items():
        for sign in (-1., 1.):
            flip = np.array([sign, 1., 1.])
            one = ball(seat(p, n, at[joint]*flip, np.array(way)*flip, reach), BALL)
            # The hands hang beside the hips where he was fitted, and a ball
            # there must not be drawn out between the two.
            (upper if name in ARM else lower).append(one)
    out.append(write_item(dest, 'balls', 'motion-balls',
                          [(('cloth', 'body'), *several(upper)), (('cloth', 'lower'), *several(lower))]))
    bv, bt, balls = band(cloth[1][0], h)
    w, f = several(balls)
    out.append(write_item(dest, 'headband', 'motion-headband',
                          [(('cloth', 'head'), np.concatenate([bv, w]), np.concatenate([bt, f+len(bv)]))]))
    raw['items'] = out
    text = json.dumps(raw).encode()
    (dest/'resident.json').write_bytes(text)
    seal(inside or source, dest, text, motion)
    print(dest.name, {item['asset']: item['triangles'] for item in out})


if __name__ == '__main__':
    make(*map(Path, sys.argv[1:4]))
