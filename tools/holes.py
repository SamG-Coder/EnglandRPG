"""Find places where a scene has no ground.

    python tools/holes.py SCENE.json [PICTURE.png]

Every part whose name begins with "Ground" is drawn from above on a map with four
cells to a metre. A cell inside of the site that no triangle covers, and that no
water covers either, is a hole through which one sees the sky."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

CELL = .25


def covered(at, faces, lower, shape, cell=CELL):
    """Which cells have their middle in one of the triangles, seen from above."""
    out = np.zeros(shape, bool)
    p = (at[:, :2].astype('f8')-lower)/cell-.5
    a, b, c = (p[faces[:, k]] for k in range(3))
    lo = np.ceil(np.minimum(np.minimum(a, b), c)-1e-6).astype('i8')
    hi = np.floor(np.maximum(np.maximum(a, b), c)+1e-6).astype('i8')
    lo, hi = np.maximum(lo, 0), np.minimum(hi, np.array(shape)-1)
    size = hi-lo+1
    turn = (b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0]
    ok = (size > 0).all(1) & (abs(turn) > 1e-9)
    # Small ones together by the size of their box, all points of it at once.
    keys = size[:, 0]*100000+size[:, 1]
    for key in np.unique(keys[ok]):
        rows = np.flatnonzero(ok & (keys == key))
        nx, ny = divmod(int(key), 100000)
        u, v = (q.ravel() for q in np.meshgrid(np.arange(nx), np.arange(ny), indexing='ij'))
        for part in np.array_split(rows, max(1, len(rows)*len(u)//4_000_000)):
            x, y = lo[part, :1]+u, lo[part, 1:]+v
            inside = np.ones(x.shape, bool)
            s = np.sign(turn[part])[:, None]
            for q, r in ((a, b), (b, c), (c, a)):
                q, r = q[part], r[part]
                inside &= s*((r-q)[:, :1]*(y-q[:, 1:])-(r-q)[:, 1:]*(x-q[:, :1])) >= -1e-6
            out[x[inside], y[inside]] = True
    return out


def ground(path):
    """The parts of the ground of a scene, as places and triangles."""
    path = Path(path)
    scene = json.loads(path.read_text(encoding="utf8"))
    n = scene['vertices']
    data = np.memmap(path.with_suffix('.bin'), 'u1', 'r')
    at = data[:n*64].view('<f4').reshape(-1, 16)
    faces = data[n*64:n*64+scene['triangles']*12].view('<u4').reshape(-1, 3)
    start, found = 0, []
    for part in scene['parts']:
        count = part['triangles']
        name = part['name']
        if name.startswith('Ground'):
            f = np.array(faces[start:start+count])
            ids, f = np.unique(f, return_inverse=True)
            found.append((name, np.array(at[ids, :3]), f.reshape(-1, 3)))
        start += count
    return scene['site'], found


def holes(path, cell=CELL):
    """The map of what is not covered, and where it begins."""
    site, parts = ground(path)
    lower = np.array(site['lower'])
    shape = tuple(int(round(q*site['pitch']/cell)) for q in np.array(site['shape'])-1)
    full = np.zeros(shape, bool)
    for name, at, faces in parts:
        full |= covered(at, faces, lower, shape, cell)
    return ~full, lower


def main():
    empty, lower = holes(sys.argv[1])
    label, count = ndimage.label(empty)
    size = ndimage.sum_labels(empty, label, np.arange(1, count+1))*CELL**2
    print('holes', count, 'square metres', round(float(empty.sum()*CELL**2), 2))
    middle = np.array(ndimage.center_of_mass(empty, label, np.arange(1, count+1))).reshape(-1, 2)
    for k in np.argsort(-size)[:25]:
        print(f'{size[k]:9.2f} m2 at', (lower+(middle[k]+.5)*CELL).round(1).tolist())
    if len(sys.argv) > 2:
        from PIL import Image
        Image.fromarray((~empty.T[::-1]*255).astype('u1')).save(sys.argv[2])
    return count


if __name__ == '__main__':
    sys.exit(bool(main()))
