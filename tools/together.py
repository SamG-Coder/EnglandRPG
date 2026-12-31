"""A prepared village with its additions as one scene, for the searches.

    python tools/together.py VILLAGE.json OUT.json ADDITION.json ...

An addition has no heights of the land round it, takes maps and copies from the village
and clears away what grew where it stands. This lays each of them over the village as
src/scene/annex.rs does when the game starts, and writes what comes of it as a scene of
its own, with all its corners. The maps are not copied: OUT.surfaces.json says what they
are, which is all that the searches ask."""
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

import walkable

UNDER = 4.                       # metres that the old ground sinks where a new one takes its place
NEW = 14                         # the number in a corner that says which map it has


class Outlines:
    """Closed outlines, most of them small ones."""

    def __init__(self, all_):
        self.all = [(np.min(q, 0), np.max(q, 0), np.asarray(q, float)) for q in all_ if len(q)]

    def hold(self, p):
        p = np.asarray(p, float).reshape(-1, 2)
        out = np.zeros(len(p), bool)
        for low, high, q in self.all:
            some = np.flatnonzero(((p >= low) & (p <= high)).all(1) & ~out)
            if len(some):
                out[some] = inside(q, p[some])
        return out


def inside(q, p):
    a, b = np.roll(q, 1, 0), q
    x, y = p[:, :1], p[:, 1:]
    over = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide='ignore', invalid='ignore'):
        left = x < a[:, 0]+(y-a[:, 1])/(b[:, 1]-a[:, 1])*(b[:, 0]-a[:, 0])
    return (over & left).sum(1) % 2 == 1


def full(field):
    """Heights of a field at every point of the village's own, though it names only some."""
    step, (w, h) = field.get('step', 1), field['shape']
    z = np.array(field['height_mm'], float).reshape(h, w)
    if step > 1:
        i, j = np.arange((w-1)*step+1), np.arange((h-1)*step+1)
        a, b, u, v = i//step, j//step, (i % step)/step, ((j % step)/step)[:, None]
        c, d = np.minimum(a+1, w-1), np.minimum(b+1, h-1)
        four = [z[np.ix_(q, p)] for q in (b, d) for p in (a, c)]
        none = np.min([np.where(k > 0., q, 0.) for q, k in zip(four, ((1-u)*(1-v), u*(1-v), (1-u)*v, u*v))], 0) < -3e5
        z = np.where(none, -4e5, (four[0]*(1-u)+four[1]*u)*(1-v)+(four[2]*(1-u)+four[3]*u)*v)
    return np.rint(z).astype(int)


def opened(boxes, holes):
    """The boxes that stop him without these holes, as annex.rs cuts them."""
    boxes = np.asarray(boxes, float).reshape(-1, 4)
    for x0, y0, x1, y1 in holes:
        met = (boxes[:, 0] < x1) & (boxes[:, 2] > x0) & (boxes[:, 1] < y1) & (boxes[:, 3] > y0)
        if not met.any():
            continue
        a, b, c, d = boxes[met].T
        low, high, same = np.maximum(b, y0), np.minimum(d, y1), np.ones(len(a))
        left = np.concatenate([np.stack(q, 1) for q in ((a, b, c, y0*same), (a, y1*same, c, d), (a, low, x0*same, high), (x1*same, low, c, high))])
        boxes = np.concatenate([boxes[~met], left[(left[:, 2] > left[:, 0]) & (left[:, 3] > left[:, 1])]])
    return boxes


def widened(site, field):
    """The heights of the site on a grid in which the field lies. Its edge goes on level."""
    at = np.rint((np.array(field['lower'])-site['lower'])/site['pitch']).astype(int)
    low, high = np.minimum(at, 0), np.maximum(at+(np.array(field['shape'])-1)*field.get('step', 1)+1, site['shape'])
    if (high-low != site['shape']).any():
        n = high-low
        i, j = (np.clip(np.arange(n[k])+low[k], 0, site['shape'][k]-1) for k in (0, 1))
        site['height_mm'] = site['height_mm'][np.ix_(j, i)]
        site['lower'], site['shape'] = (np.array(site['lower'])+low*site['pitch']).tolist(), n.tolist()


def raised(site, field, sunk):
    i, j = np.rint((np.array(field['lower'])-site['lower'])/site['pitch']).astype(int)
    new = full(field)
    h, w = new.shape
    old = site['height_mm'][j:j+h, i:i+w]
    x, y = np.meshgrid(field['lower'][0]+np.arange(w)*site['pitch'], field['lower'][1]+np.arange(h)*site['pitch'])
    # Two holdings can lie so close that the box of one reaches into the house
    # of the other. What it does not name stays as it is (raise in annex.rs).
    only = new > -3e5
    if not field.get('only'):
        only &= sunk.hold(np.stack([x.ravel(), y.ravel()], 1)).reshape(h, w)
    old[:] = np.where(only, new, np.maximum(new, old))


class Whole:
    def __init__(self, village):
        self.path = Path(village)
        self.head = json.loads(self.path.read_text(encoding='utf8'))
        site = self.head['site']
        n, m = self.head['vertices'], self.head['triangles']
        self.maps = json.loads(self.path.with_suffix('.surfaces.json').read_text(encoding='utf8'))
        self.corners = [np.array(np.memmap(self.path.with_suffix('.bin'), '<f4', 'r', shape=(n, 16)))]
        self.faces = [np.array(np.memmap(self.path.with_suffix('.bin'), '<u4', 'r', offset=64*n, shape=(m, 3)))]
        site['height_mm'] = np.array(walkable.millimetres(self.path, site), int)
        self.count = n

    def add(self, file):
        file, site = Path(file), self.head['site']
        head = json.loads(file.read_text(encoding='utf8'))
        n, m = head['vertices'], head['triangles']
        v = np.array(np.memmap(file.with_suffix('.bin'), '<f4', 'r', shape=(n, 16)))
        f = np.array(np.memmap(file.with_suffix('.bin'), '<u4', 'r', offset=64*n, shape=(m, 3)))
        # Its own number for a map becomes the address that the village has for it. Charts of
        # its own have none, and count as plain here.
        address = np.array([self.maps['maps'][name]['address'] for name, _ in head['maps']]+[-1.]*len(head.get('charts', [])), 'f4')
        some = v[:, NEW] >= 0.
        v[some, NEW] = address[v[some, NEW].astype(int)]
        # The tone that brings a chart to its colour is brighter than any plain colour may be.
        plain = v[:, NEW] == -1.
        v[plain, 8:11] = np.minimum(v[plain, 8:11], 1.)
        self.sink(Outlines(head.get('sunk', [])))
        self.clear(Outlines(head['bare']))
        for name, rows in head['patches'].items():
            site['patches'].setdefault(name, []).extend(rows)
            if name in site.get('looks', {}):
                site['looks'][name] += [0]*(len(site['patches'][name])-len(site['looks'][name]))
        for field in (head['ground'], *head.get('fields', [])):
            widened(site, field)
            raised(site, field, Outlines(head.get('sunk', [])))
        if head.get('open'):
            site['barriers'] = opened(site['barriers'], head['open']).tolist()
        for key in ('plants', 'barriers', 'interiors', 'smokes', 'lamps', 'seats'):
            if head.get(key):
                site.setdefault(key, []).extend(head[key])
        site.setdefault('solids', {}).update(head.get('solids', {}))
        twice = {p['name'] for p in self.head['parts']} & {p['name'] for p in head['parts']}
        assert not twice, f'{file.name} brings what is there already: {sorted(twice)[:4]}'
        self.head['parts'] += head['parts']
        self.corners.append(v)
        self.faces.append(f+np.uint32(self.count))
        self.count += n

    def sink(self, sunk):
        """The old ground goes out of sight where a new one takes its place."""
        if not sunk.all:
            return
        start, faces = 0, self.faces[0]
        for part in self.head['parts']:
            end = start+part['triangles']
            if part['name'].startswith('Ground |') and end <= len(faces):
                ids = np.unique(faces[start:end])
                self.corners[0][ids[sunk.hold(self.corners[0][ids, :2])], 2] -= UNDER
            start = end

    def clear(self, bare):
        site = self.head['site']
        for name, rows in site['patches'].items():
            keep = ~bare.hold(np.array(rows, float).reshape(-1, 7)[:, :2])
            for of in (site['patches'], site.get('looks', {})):
                if name in of:
                    of[name] = [r for r, k in zip(of[name], keep) if k]
        plants = site.get('plants', [])
        gone = bare.hold([p['root'][:2] for p in plants]) if plants else np.zeros(0, bool)
        stems = np.array([p['root'][:2] for p, g in zip(plants, gone) if g]).reshape(-1, 2)
        site['plants'] = [p for p, g in zip(plants, gone) if not g]
        if len(stems):
            b = np.array(site['barriers'], float).reshape(-1, 4)
            middle = .5*(b[:, :2]+b[:, 2:])
            near = np.array([np.abs(stems-q).max(1).min() < 1e-3 for q in middle])
            site['barriers'] = [r for r, q in zip(site['barriers'], near) if not q]

    def write(self, out):
        out = Path(out)
        if out.with_suffix('').resolve() == self.path.with_suffix('').resolve():
            raise SystemExit(f'{out} is the scene itself, choose another place')
        out.parent.mkdir(parents=True, exist_ok=True)
        site = self.head['site']
        empty = [name for name, rows in site['patches'].items() if not rows]
        assert not empty, f'nothing left of {empty}'
        site['height_mm'] = site['height_mm'].ravel().tolist()
        self.head['vertices'], self.head['triangles'] = self.count, sum(map(len, self.faces))
        with out.with_suffix('.bin').open('wb') as to:
            for chunk in (*self.corners, *self.faces):
                chunk.tofile(to)
        out.write_text(json.dumps(self.head), encoding='utf8')
        shutil.copy(self.path.with_suffix('.surfaces.json'), out.with_suffix('.surfaces.json'))
        # Its trees lie beside it.
        for tree in (self.path.parent/'trees').glob('*.treegen'):
            here = out.parent/'trees'/tree.name
            here.parent.mkdir(exist_ok=True)
            if not here.exists():
                try:
                    os.link(tree, here)
                except OSError:
                    shutil.copy(tree, here)
        return out


def joined(village, out, added):
    whole = Whole(village)
    for file in added:
        whole.add(file)
    return whole.write(out)


if __name__ == '__main__':
    joined(sys.argv[1], sys.argv[2], sys.argv[3:])
