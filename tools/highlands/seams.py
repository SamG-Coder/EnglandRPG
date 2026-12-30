"""Where earth meets rock. The earth is a net of cells a hand wide, and where it
cuts the rock at a shallow angle its triangles would stand out like the teeth of
a saw. So they are parted there into smaller ones, that follow the land and keep
clear of the rock on one side or the other."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import crags  # noqa: E402
import kit  # noqa: E402
from quick import noise  # noqa: E402

STEP = .05


def tops(rock, v):
    """How high the rock stands in each cell of a map, -99 where there is none."""
    n = np.round((rock.UPPER-rock.LOWER)/STEP).astype(int)
    cell = np.floor((v[:, :2]-rock.LOWER)/STEP).astype(int)
    on = ((cell >= 0) & (cell < n)).all(1)
    high = np.full(n, -99., 'f4')
    np.maximum.at(high, tuple(cell[on].T), v[on, 2])
    return np.where(high > -90., high, ndimage.maximum_filter(high, 5))


def lattice(n):
    """The points of a triangle that is parted n times along each side, as shares
    of its corners, and the small triangles."""
    at = {(i, j): k for k, (i, j) in enumerate((i, j) for i in range(n+1) for j in range(n+1-i))}
    small = [(at[i, j], at[i+1, j], at[i, j+1]) for i, j in at if i+j < n]+[(at[i+1, j], at[i+1, j+1], at[i, j+1]) for i, j in at if i+j < n-1]
    w = np.array([(n-i-j, i, j) for i, j in at], int)
    return w, np.array(small)


def parted(v, f, times, lift):
    """Part each triangle as often as times says. New corners may move by what
    lift returns for them, but none on a side whose neighbour is parted otherwise,
    or there would be a gap."""
    many = len(v)
    sides = np.sort(np.stack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], 1).reshape(-1, 2), 1).astype('i8')
    code = sides[:, 0]*many+sides[:, 1]
    use, back, count = np.unique(code, return_inverse=True, return_counts=True)
    n = np.repeat(times, 3)
    low, high = np.full(len(use), 99), np.zeros(len(use), int)
    np.minimum.at(low, back.ravel(), n)
    np.maximum.at(high, back.ravel(), n)
    same = ((low == high) & (count == 2))[back.ravel()].reshape(-1, 3)
    corners, faces, free, first = [v], [f[times == 1]], [np.zeros(many, bool)], many
    for k in np.unique(times[times > 1]):
        w, small = lattice(int(k))
        t = f[times == k]
        if not len(t):
            continue
        # A corner is known by the corners of the triangle and their shares.
        ids = np.sort(np.where(w[None] > 0, t[:, None]*64+w[None], 0), 2).reshape(-1, 3)
        _, one, own = np.unique(ids, axis=0, return_index=True, return_inverse=True)
        own = own.ravel()
        tri, node = one//len(w), one % len(w)
        new = np.einsum('ni,nic->nc', w[node]/float(k), v[t[tri]])
        # which side of its triangle it lies on
        side = np.select([w[node, 2] == 0, w[node, 0] == 0, w[node, 1] == 0], [0, 1, 2], 3)
        loose = np.where(side == 3, True, same[times == k][tri, np.minimum(side, 2)]) & ((w[node] == k).sum(1) == 0)
        corners.append(new)
        free.append(loose)
        faces.append((own.reshape(len(t), -1)[:, small]+first).reshape(-1, 3))
        first += len(new)
    v, f, free = np.concatenate(corners), np.concatenate(faces), np.concatenate(free)
    if free.any():
        v[free] = lift(v[free])
    return v, f


def mended(land, rock, sheet):
    """The same earth, with finer triangles along the rock wherever an eye can come."""
    v, f = sheet.arrays()
    r = land.rock
    high = tops(r, rock)
    p = v[f][:, :, :3].astype(float)
    on = np.where(((p[:, :, :2].min(1) > r.LOWER+.3) & (p[:, :, :2].max(1) < r.UPPER-.3)).all(1))[0]
    at = lambda q: high[tuple(np.floor((q[..., k]-r.LOWER[k])/STEP).astype(int) for k in (0, 1))]
    w, _ = lattice(4)
    q = np.einsum('ki,nic->nkc', w/4., p[on])
    top = at(q)
    has = top > -90.
    over = q[..., 2]-top
    crosses = (np.where(has, over, 9.).min(1) < .03) & (np.where(has, over, -9.).max(1) > -.03) & (has.sum(1) > 2)
    on = on[crosses]
    if not len(on):
        return sheet
    near = crags.reach(r, p[on].mean(1))
    times = np.ones(len(f), int)
    times[on] = np.where(near < 2.2, 4, np.where(near < 4.4, 2, 1))
    drop = float(np.median(v[f[on], 2]-land.height(*v[f[on]].reshape(-1, v.shape[1])[:, :2].astype(float).T).reshape(-1, 3)))

    def lift(new):
        x, y = new[:, :2].astype(float).T
        flat = np.stack([x, y, 0.*x], 1)
        z = land.height(x, y)+drop+.016*(noise(flat, .07, 1801)-.5)
        top = at(np.stack([x, y], 1))
        off = z-top
        z = z+np.where(top > -90., .024*np.tanh(off/.012)*np.exp(-(off/.09)**2), 0.)
        dx, dy = land.slope(x, y, .05)
        new = new.copy()
        new[:, 2] = z
        new[:, 3:6] = kit.unit(np.stack([-dx, -dy, np.ones(len(x))], 1))
        return new
    v, f = parted(v.astype('f8'), f.astype('i8'), times, lift)
    v[:, 3:6] = kit.unit(v[:, 3:6])
    use, f = np.unique(f, return_inverse=True)
    out = kit.Mesh()
    out.parts, out.faces, out.count = [v[use].astype('f4')], [f.reshape(-1, 3).astype('u4')], len(use)
    print('seam', int((times > 1).sum()), 'triangles, corners', len(sheet.arrays()[0]), 'to', out.count, flush=True)
    return out


__all__ = ['lattice', 'mended', 'parted', 'tops']
