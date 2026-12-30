"""How much the maps are drawn out on the pieces of the way. A map that lies on
a steep bank as seen from above shows as stripes from its top to its foot."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

# A map may be so much longer one way than the other, and where it is more than
# that no stripe may be longer than this, in metres.
MOST, STRIPE = 1.5, .05


def stretch(v, f):
    """For each triangle how many times longer the map is one way than the
    other, how long the triangle is that way, and its area."""
    p, q = v[f][:, :, :3].astype(float), v[f][:, :, 10:12].astype(float)
    a, b = p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]
    u = a/np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
    n = np.cross(a, b)
    area = .5*np.linalg.norm(n, axis=1)
    w = np.cross(n/np.maximum(2.*area, 1e-15)[:, None], u)
    # metres on the piece for metres on the map
    side = np.stack([np.stack([(a*u).sum(1), (b*u).sum(1)], 1), np.stack([(a*w).sum(1), (b*w).sum(1)], 1)], 1)
    c, d = q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]
    det = c[:, 0]*d[:, 1]-d[:, 0]*c[:, 1]
    good = (abs(det) > 1e-12) & (area > 1e-9)
    back = np.zeros((len(f), 2, 2))
    back[good] = np.stack([np.stack([d[good, 1], -d[good, 0]], 1), np.stack([-c[good, 1], c[good, 0]], 1)], 1)/det[good, None, None]
    m = side@back
    # the axes of the ellipse that a circle on the map becomes
    e, h = .5*(m[:, 0, 0]+m[:, 1, 1]), .5*(m[:, 1, 0]-m[:, 0, 1])
    g, k = .5*(m[:, 0, 0]-m[:, 1, 1]), .5*(m[:, 1, 0]+m[:, 0, 1])
    one, two = np.hypot(e, h), np.hypot(g, k)
    long, short = one+two, np.maximum(abs(one-two), 1e-9)
    turn = .5*(np.arctan2(h, e)+np.arctan2(k, g))
    along = np.stack([np.cos(turn), np.sin(turn)], 1)
    run = np.einsum('ij,ijk->ik', along, side)
    reach = np.maximum(np.maximum(run[:, 0], run[:, 1]), 0.)-np.minimum(np.minimum(run[:, 0], run[:, 1]), 0.)
    return np.where(good, long/short, 1.), reach, np.where(good, area, 0.)


def alone(f, few=10):
    """Which triangles hang together with fewer than so many others."""
    corner, there = np.unique(f, return_inverse=True)
    there = there.reshape(-1, 3)
    n = len(f)
    links = coo_matrix((np.ones(3*n), (np.repeat(np.arange(n), 3), n+there.ravel())), (n+len(corner),)*2)
    _, part = connected_components(links, False)
    return np.bincount(part[:n], minlength=part.max()+1)[part[:n]] < few


def turned(at, chart, f, scale, most=MOST, stripe=.04, spots=True):
    """Give each triangle on which the map is drawn out a map from its own side.
    at are the corners, chart their places on the map, scale how much of the map
    goes on a metre. Without spots a few steep triangles by themselves stay as
    they are. Returns the triangles, which corner each of the added ones is a
    copy of, and the places of all corners on the map."""
    v = np.zeros((len(at), 12))
    v[:, :3], v[:, 10:12] = at, chart
    by, reach, _ = stretch(v, f)
    bad = np.where((by > most) & (reach > stripe))[0]
    if len(bad) and not spots:
        # One or two steep ones among others would look like tiles that somebody has dropped.
        bad = bad[~(alone(f[bad]) & (by[bad] < 2.2))]
    if not len(bad):
        return f, np.zeros(0, int), chart
    p = at[f[bad]]
    n = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)
    n *= np.where(n[:, 2:] < 0., -1., 1.)
    # few sides to look from, so that neighbours share theirs
    a = np.arange(12)*np.pi/6.
    sides = np.concatenate([[[0., 0., 1.]], *(np.stack([np.cos(a)*np.sin(t), np.sin(a)*np.sin(t), 0.*a+np.cos(t)], 1)
                                             for t in np.radians([28., 56., 84.]))])
    pick = (n@sides.T).argmax(1)
    key, back = np.unique(np.stack([f[bad].ravel(), np.repeat(pick, 3)], 1), axis=0, return_inverse=True)
    side = sides[key[:, 1]]
    u = np.cross([0., 0., 1.], side)
    u = np.where(key[:, 1:] == 0, [1., 0., 0.], u/np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-9))
    w, q = np.cross(side, u), at[key[:, 0]]
    f = f.copy()
    f[bad] = len(at)+back.reshape(-1, 3)
    own = scale*np.stack([(q*u).sum(1), (q*w).sum(1)], 1)+.37*key[:, 1:]
    return f, key[:, 0], np.concatenate([chart, own])


def check(parts, kinds, near=None):
    """Print the worst of each part, and how much of it is drawn out too far.
    near says which triangles one can come close to."""
    worst = {}
    for name, (v, f) in parts:
        f = f[np.isin(v[f[:, 0], 12].astype(int), kinds)]
        if near is not None and len(f):
            f = f[near(v[f].astype(float).mean(1)[:, :2])]
        if not len(f):
            continue
        by, reach, area = stretch(v, f)
        bad = (by > MOST) & (reach > STRIPE)
        kind = name.rstrip('0123456789 .')
        total, lost, most = worst.get(kind, (0., 0., 0.))
        worst[kind] = total+area.sum(), lost+area[bad].sum(), max(most, float((by*(area > 1e-6))[reach > STRIPE].max(initial=1.)))
    for kind, (total, lost, most) in sorted(worst.items(), key=lambda q: -q[1][1]):
        print(f'{kind:28} {total:10.1f} m2, too long {100.*lost/max(total, 1e-9):6.3f} %, worst {most:5.2f}')
    return worst
