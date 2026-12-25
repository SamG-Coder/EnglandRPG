"""Which surfaces of a scene show the same piece of their map again and again.

python tools/way/repeats.py out/way/way.json [--least 2.0] [--area 6]

A board or a hewn stone begins anywhere on its map, so that two of them are never
alike. What one sees is a surface without a break that goes on over several copies
of its map. For every map and kind of piece this lists such surfaces: how many
square metres of them there are, after how many metres the map comes again, and
over how many copies the largest of them goes. Those that repeat after less than
LEAST metres and together cover more than AREA square metres are counted.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

# A surface that goes over fewer copies than this shows nothing twice in a row.
TWICE = 2.


def surfaces(at, chart, f):
    """For every surface whose corners hang together, on the piece and on the map:
    its area, after how many metres the map comes again, and over how many copies
    it goes the longer way."""
    ends = f[:, [0, 1]].ravel(), f[:, [1, 2]].ravel()
    count, own = connected_components(coo_matrix((np.ones(len(ends[0]), 'i1'), ends), (len(at), len(at))), False)
    mine = own[f[:, 0]]
    a, b = at[f[:, 1]]-at[f[:, 0]], at[f[:, 2]]-at[f[:, 0]]
    c, d = chart[f[:, 1]]-chart[f[:, 0]], chart[f[:, 2]]-chart[f[:, 0]]
    area = np.bincount(mine, .5*np.linalg.norm(np.cross(a, b), axis=1), count)
    lies = np.bincount(mine, .5*abs(c[:, 0]*d[:, 1]-c[:, 1]*d[:, 0]), count)
    order = np.argsort(own, kind='stable')
    starts = np.flatnonzero(np.diff(own[order], prepend=-1))
    span = np.maximum.reduceat(chart[order], starts)-np.minimum.reduceat(chart[order], starts)
    return area, np.sqrt(area/np.maximum(lies, 1e-12)), span.max(1)


def kind(name):
    """The name of a piece without its number and place."""
    return name.split('|')[0].rstrip('0123456789 .-')


def one(job):
    """The repeating surfaces of some pieces of a scene."""
    path, n, name, parts = job
    mesh, found = path.with_suffix('.bin'), []
    for part, first, count in parts:
        t = np.memmap(mesh, '<u4', 'r', 64*n+12*first, (count, 3))
        lo, hi = int(t.min()), int(t.max())+1
        v = np.asarray(np.memmap(mesh, '<f4', 'r', 64*lo, (hi-lo, 16)))
        f = np.asarray(t).astype('i8')-lo
        address = v[f[:, 0], 14]
        for k in np.unique(address):
            if int(k) not in name:
                continue
            used, g = np.unique(f[address == k], return_inverse=True)
            area, again, span = surfaces(v[used, :3].astype(float), v[used, 12:14].astype(float), g.reshape(-1, 3))
            on = span > TWICE
            if on.any():
                found.append((name[int(k)], kind(part), area[on].sum(), float(np.average(again[on], weights=area[on]+1e-9)), span[on].max()))
    return found


def survey(path, hands=6):
    data = json.loads(path.read_bytes())
    maps = json.loads(path.with_suffix('.surfaces.json').read_bytes())['maps']
    name = {row['address']: key for key, row in maps.items()}
    count = np.array([p['triangles'] for p in data['parts']])
    start = np.cumsum(count)-count
    # the largest first, each to whoever has the least so far
    shares, load = [[] for _ in range(hands)], np.zeros(hands)
    for i in np.argsort(-count):
        k = load.argmin()
        load[k] += count[i]
        shares[k].append((data['parts'][i]['name'], int(start[i]), int(count[i])))
    with ProcessPoolExecutor(hands) as pool:
        rows = [r for part in pool.map(one, [(path, data['vertices'], name, s) for s in shares if s]) for r in part]
    found = {}
    for m, piece, area, again, span in rows:
        old = found.get((m, piece), (0., 0., 0.))
        whole = old[0]+area
        found[m, piece] = whole, (old[1]*old[0]+again*area)/max(whole, 1e-9), max(old[2], span)
    return found


def main():
    ask = ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument('scene', type=Path)
    ask.add_argument('--least', type=float, default=2.)
    ask.add_argument('--area', type=float, default=6.)
    given = ask.parse_args()
    found = {k: v for k, v in survey(given.scene).items() if v[0] > given.area}
    print(f"{'map':12} {'piece':26} {'m2':>9} {'again after':>12} {'copies in a row':>16}")
    for (name, piece), (area, again, span) in sorted(found.items(), key=lambda q: q[1][1]):
        print(f'{name:12} {piece[:26]:26} {area:9.0f} {again:10.2f} m {span:16.1f}')
    print(sum(v[1] < given.least for v in found.values()), f'of them repeat after less than {given.least:g} m')


if __name__ == '__main__':
    main()
