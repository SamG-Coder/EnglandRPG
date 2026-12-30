"""The smooth noise of weather.py, worked out in fewer steps. The land of a loch
asks for it many millions of times."""
import numpy as np

STEP = np.array([374761393, 668265263, 2147483647], 'i8')


def noise(p, size, seed=0):
    """Smooth noise from zero to one with bumps of about this size."""
    p = np.asarray(p, float)
    out = np.empty(len(p))
    # so much at a time as stays close to the processor
    for a in range(0, len(p), 1 << 16):
        out[a:a+(1 << 16)] = _some(p[a:a+(1 << 16)], size, seed)
    return out


def _some(p, size, seed):
    q = p/size+1000.
    cell = np.floor(q)
    f = q-cell
    f = f*f*(3.-2.*f)
    h = cell.astype('i8')*STEP
    x, y, z = h.T
    fx, fy, fz = f.T
    z = z+seed*1274126177

    def at(u, v, w):
        h = x+y+z+(u*STEP[0]+v*STEP[1]+w*STEP[2])
        h ^= h >> 13
        h *= 1274126177
        h &= 0xffffffff
        h ^= h >> 16
        h &= 0xffff
        return h.astype('f8')

    def level(w):
        a, b, c, d = at(0, 0, w), at(1, 0, w), at(0, 1, w), at(1, 1, w)
        a += (b-a)*fx
        c += (d-c)*fx
        a += (c-a)*fy
        return a
    low = level(0)
    if fz.any():
        low += (level(1)-low)*fz
    return low/65535.


def blots(p, size, seed=0):
    """The same without a grid in it: turned by an angle of its own and bent by a
    finer noise. For everything that has an edge, for that of a patch would
    otherwise run along x or y."""
    p = np.asarray(p, float)
    a = .7+2.399*(seed % 31)
    c, s = np.cos(a), np.sin(a)
    x, y = p[:, 0]*c-p[:, 1]*s, p[:, 0]*s+p[:, 1]*c
    q = np.stack([x, y, 0.*x], 1)
    bend = .62*size
    u, v = noise(q+[31., 7., 0.], .71*size, seed+401)-.5, noise(q+[5., 77., 0.], .71*size, seed+402)-.5
    f, g = noise(q, .29*size, seed+403)-.5, noise(q, .29*size, seed+404)-.5
    q = np.stack([x+bend*(u+.42*f), y+bend*(v+.42*g), p[:, 2]], 1)
    return noise(q, size, seed)
