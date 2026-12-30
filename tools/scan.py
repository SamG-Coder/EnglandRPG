"""Measure a finished scene. python tools/scan.py SCENE.json [--near x,y,r] [--out FOLDER]

The unit of a finding is a part (a prototype for copies), or a field for
squares. Report its worst example. Positions are world metres. A score is
potential screen size, without a test for occlusion or a particular gaze.
"""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass
import json
import os
import re
from pathlib import Path
import sys
import time

for key in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[key] = '1'

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from way.repeats import kind, surfaces

FOCAL = 720./np.tan(np.pi/6)
PIXELS, STRETCH, RUN = 4., 3., 12.
NEAR, SAME = 6.1, np.radians(3.)
BATCH = 300000
COLOURS = {'Coarse': '#bd3624', 'Squares': '#8638b9', 'Repeats': '#056ca4', 'Stretch': '#08705a'}


def dot(a, b):
    return np.einsum('ij,ij->i', a, b)


def length(a):
    return np.sqrt(dot(a, a))


def unit(a):
    return a/np.maximum(length(a), 1e-15)[:, None]


def batches(n):
    for i in range(0, n, BATCH):
        yield slice(i, min(n, i+BATCH))


def placed(p, rows):
    """As in site::drape, tilt in world axes."""
    c, s = np.cos(rows[:, 3])*rows[:, 4], np.sin(rows[:, 3])*rows[:, 4]
    x, y = c*p[..., 0]-s*p[..., 1], s*p[..., 0]+c*p[..., 1]
    return rows[:, :3]+np.column_stack([x, y, p[..., 2]*rows[:, 4]+rows[:, 5]*x+rows[:, 6]*y])


def tilted(n, rows):
    """Inverse transpose for a normal after draping."""
    c, s = np.cos(rows[:, 3]), np.sin(rows[:, 3])
    x, y, z = n.T
    return unit(np.column_stack([c*x-s*y-rows[:, 5]*z, s*x+c*y-rows[:, 6]*z, z]))


class Walk:
    def __init__(self, path, site, near):
        self.lower = np.array(site['lower'], float)
        self.pitch = site['pitch']
        self.near = near
        w, h = site['shape']
        self.upper = self.lower+self.pitch*np.array([w-1, h-1])
        if site.get('height_mm'):
            self.z = np.asarray(site.pop('height_mm'), np.int32).reshape(h, w)
        else:
            self.z = np.memmap(path.with_suffix('.heights'), '<i2', 'r', shape=(h, w))
        # Clearance at the site boundary and the rounded corners of rectangles
        # follows footing.rs. Only the rim is needed for a nearest point query.
        clear = np.ones((h, w), bool)
        pad = int(np.ceil(.22/self.pitch))
        clear[:pad] = clear[-pad:] = False
        clear[:, :pad] = clear[:, -pad:] = False
        rects = np.array(site['barriers']+site.get('deep', []), float).reshape(-1, 4)
        lo, hi = rects[:, :2]-self.lower, rects[:, 2:]-self.lower
        first = np.maximum(0, np.ceil((lo-.22)/self.pitch).astype(int))
        last = np.minimum([w, h], np.floor((hi+.22)/self.pitch).astype(int)+1)
        for (a, b), (c, d), (x, y), (u, v) in zip(first, last, lo, hi):
            if c <= a or d <= b:
                continue
            i, j = np.arange(a, c)*self.pitch, np.arange(b, d)*self.pitch
            dx, dy = np.maximum(0., np.maximum(x-i, i-u)), np.maximum(0., np.maximum(y-j, j-v))
            clear[b:d, a:c] &= dx**2+dy[:, None]**2 >= .22**2
        self.clear = clear
        rim = clear & ~ndimage.binary_erosion(clear, np.ones((3, 3)))
        self.tree = cKDTree(np.argwhere(rim)[:, ::-1])
        if not self.tree.n:
            raise ValueError('No clear height sample')

    def inside(self, xy, pad=0.):
        if self.near is None:
            return np.ones(len(xy), bool)
        x, y, r = self.near
        return (xy[:, 0]-x)**2+(xy[:, 1]-y)**2 <= (r+pad)**2

    def grid(self, p):
        q = (p[:, :2]-self.lower)/self.pitch
        i, j = np.rint(q).astype(int).T
        i = i.clip(0, self.z.shape[1]-1)
        j = j.clip(0, self.z.shape[0]-1)
        return q, i, j

    def stand(self, p):
        q, i, j = self.grid(p)
        blocked = ~self.clear[j, i]
        if blocked.any():
            k = self.tree.query(q[blocked])[1]
            i[blocked], j[blocked] = self.tree.data[k].T
        return np.column_stack([self.lower+self.pitch*np.column_stack([i, j]), .001*self.z[j, i]])

    def range(self, p):
        foot = self.stand(p)
        d = p-foot
        z = d[:, 2]
        z -= np.where(abs(z) <= .25, .5, 1.6)
        distance = np.maximum(length(d), .22)
        # A buried foot or a skirt under a join has no visible outline.
        _, i, j = self.grid(p)
        distance[p[:, 2] < self.z[j, i]*.001-.02] = np.inf
        return distance


@dataclass
class Hit:
    what: str
    name: str
    point: np.ndarray
    score: float
    detail: str

    def line(self):
        x, y = self.point[:2]
        z = f', {self.point[2]:.2f}' if len(self.point) > 2 else ''
        return f'{self.what}  ({x:.2f}, {y:.2f}{z})  {self.name}  {self.detail}'

    def pixels(self):
        found = re.search(r'([\d.]+) px', self.detail)
        return float(found[1]) if found else 0.


def groups(keys):
    order = np.argsort(keys, kind='stable')
    starts = np.flatnonzero(np.diff(keys[order], prepend=keys[order[0]]-1))
    for a, b in zip(starts, [*starts[1:], len(keys)]):
        yield keys[order[a]], order[a:b]


def packed(x, y):
    return (x.astype('i8') << 32) | (y.astype('i8') & 0xffffffff)


def outlines(xy, axis, step, walk):
    """Segment starts in mm. A one-cell run ends at a turn at both ends."""
    if len(xy) < 4:
        return
    x, y = xy.T
    start = packed(x, y)
    end = packed(x+step*(axis == 0), y+step*(axis == 1))
    across = [np.concatenate([start[axis == k], end[axis == k]]) for k in range(2)]
    on = np.zeros(len(x), bool)
    for k in (0, 1):
        i = axis == k
        ends, n = np.unique(across[k], return_counts=True)
        turns = np.intersect1d(ends[n == 1], across[1-k])
        on[i] = np.isin(start[i], turns) & np.isin(end[i], turns)
    centres = (xy+.5*step*np.column_stack([1-axis, axis]))*.001
    keep = walk.inside(centres)
    on &= keep
    # Require a connected stair, not two short ends of a long rectangle.
    both = np.intersect1d(np.r_[start[on & (axis == 0)], end[on & (axis == 0)]],
                          np.r_[start[on & (axis == 1)], end[on & (axis == 1)]])
    stairs = on & (np.isin(start, both) | np.isin(end, both))
    if stairs.sum() < 2:
        return
    p = centres[stairs]
    counts = cKDTree(p).query_ball_point(p, max(2., step*.003), return_length=True)
    # Find the worst reachable example. The denominator remains the whole
    # measured outline, including parts that lie beyond the playable area.
    foot = walk.stand(p)
    d = np.hypot(length(p-foot[:, :2]), .5)
    counts[d > min(NEAR, step*.001*FOCAL/24.)] = 0
    k = counts.argmax()
    return p[k], int(stairs.sum()), int(keep.sum()), int(counts[k])


def fields(walk, xy):
    """Find the pitch from successive neighbours on the same row or column."""
    q = np.rint(xy*1000).astype('i8')
    gaps = []
    for x, y in (q.T, q.T[::-1]):
        order = np.lexsort((x, y))
        d = np.diff(x[order])
        gaps.append(d[(np.diff(y[order]) == 0) & (d > 0)])
    if not all(map(len, gaps)):
        return
    step, counts = np.unique(np.concatenate(gaps), return_counts=True)
    step = step[counts.argmax()]
    if step < 50 or min(np.sum(d == step) for d in gaps) < 1:
        return
    # Different phases of the same lattice must not fill each other's gaps.
    phase = packed(*(q % step).T)
    u, n = np.unique(phase, return_counts=True)
    for key in u[n >= max(4, len(q)*.05)]:
        cells = q[phase == key]
        _, ids = np.unique(packed(*cells.T), return_index=True)
        cells = cells[ids]
        code = packed(*cells.T)
        around = sum(np.isin(packed(*(cells+v).T), code).astype(int)
                     for v in ([step, 0], [-step, 0], [0, step], [0, -step]))
        cells = cells[around > 0]
        if len(cells) < 4:
            continue
        code = packed(*cells.T)
        edges, axes = [], []
        for k in (0, 1):
            v = np.array([k, 1-k])*step
            for side in (-1, 1):
                free = ~np.isin(packed(*(cells+side*v).T), code)
                edges.append(cells[free]+(v if side > 0 else 0))
                axes.append(np.full(free.sum(), k))
        data = outlines(np.concatenate(edges)-step//2, np.concatenate(axes), step, walk)
        if data:
            yield step, data


def angles(a):
    return abs((a+np.pi) % (2*np.pi)-np.pi)


def nearby(p, k, foot):
    """Other occurrences of this mesh. Also catch evenly spaced triples
    with a regular change of heading, including alternating turns."""
    tree = cKDTree(p[:, :2])
    d, ix = tree.query(p[:, :2], k=min(13, len(p)), distance_upper_bound=NEAR)
    ix, d = ix[:, 1:], d[:, 1:]
    there = p[ix.clip(max=len(p)-1)]
    delta = there[:, :, 3]-p[:, None, 3]
    # Count every match around the viewer, including in dense grass.
    a, b = tree.query_pairs(NEAR, output_type='ndarray').T
    a, b = np.r_[a, b], np.r_[b, a]
    valid = (angles(p[a, 3]-p[b, 3]) <= SAME) & (length(foot[a, :2]-p[b, :2]) <= NEAR)
    valid &= length(p[a, :2]-p[b, :2]) > .01
    a, b = a[valid], b[valid]
    same = np.bincount(a, minlength=len(p))
    dist = np.full(len(p), np.inf)
    np.minimum.at(dist, a, length(p[a, :2]-p[b, :2]))
    order = np.zeros(len(p), bool)
    for j in range(1, ix.shape[1]):
        a, b = np.nonzero((abs(d[:, :j]-d[:, j:j+1]) < .025) & np.isfinite(d[:, j:j+1]))
        if not len(a):
            continue
        straight = length(there[a, b, :2]+there[a, j, :2]-2*p[a, :2]) < .025
        good = straight & (angles(delta[a, b]+delta[a, j]) <= SAME) & (d[a, j] > .05)
        good &= (length(there[a, b, :2]-foot[a, :2]) <= NEAR) & (length(there[a, j, :2]-foot[a, :2]) <= NEAR)
        order[a[good]] = True
        np.minimum.at(dist, a[good], d[a[good], j])
    score = (same+2*order)*k
    score[length(foot[:, :2]-p[:, :2]) > NEAR] = 0
    return score, same, order, dist

def welded(v):
    """UV cuts and hard normals duplicate positions. Check the hash before
    joining any, so they cannot turn into spurious open edges."""
    xyz = np.ascontiguousarray(v[:, :3]+np.float32(0.))
    x, y, z = xyz.view('u4').T.astype('u8')
    code = (x*0x3a1b7c39) ^ (y*0x57239417) ^ (z*0x729d5eab)
    _, first, back = np.unique(code, return_index=True, return_inverse=True)
    if len(first) == len(v):
        return np.arange(len(v), dtype='i4')
    ids = first[back]
    if not np.array_equal(xyz[ids], xyz):
        _, first, back = np.unique(xyz, axis=0, return_index=True, return_inverse=True)
        ids = first[back]
    return ids.astype('i4')


def edge_sets(f, weld):
    """Flat edge number is 3*triangle + first corner on that triangle."""
    a = weld[f]
    b = a[:, [1, 2, 0]]
    keys = packed(np.minimum(a, b), np.maximum(a, b)).ravel()
    del a, b
    order = np.argsort(keys).astype('i4')
    different = keys[order[1:]] != keys[order[:-1]]
    left, right = np.r_[True, different], np.r_[different, True]
    pair = np.flatnonzero(left[:-1] & right[1:] & ~different)
    yield order[left & right], None
    for s in batches(len(pair)):
        yield order[pair[s]], order[pair[s]+1]


def ends(f, side):
    i, j = divmod(side, 3)
    return f[i, j], f[i, (j+1) % 3]


def cuts(p, f, weld, edges):
    """A cut in the open has only one face. Follow the rim both ways.
    Right angles and straight ends do not show a rounded outline."""
    a, b = ends(f, edges)
    i, j = weld[a], weld[b]
    ids = np.r_[i, j]
    at = np.bincount(ids, minlength=len(p))
    line = p[b]-p[a]
    good = (at[i] == 2) & (at[j] == 2)
    if not good.any():
        return
    # At a vertex with two ends their sum less this edge gives the other.
    other = np.zeros(len(p), 'i4')
    np.add.at(other, ids, np.tile(np.arange(len(edges), dtype='i4'), 2))
    t = np.flatnonzero(good)
    u, w = other[i[t]]-t, other[j[t]]-t
    x = line[u]*np.where(i[u] == i[t], -1, 1)[:, None]
    y = line[w]*np.where(j[w] == j[t], -1, 1)[:, None]
    tangent = unit(line[t])
    cos = np.minimum(dot(unit(x), tangent), dot(unit(y), tangent))
    straight = np.maximum(dot(unit(x), tangent), dot(unit(y), tangent))
    ok = (cos > .25) & (straight < .992) & (u != w)
    if ok.any():
        k = t[ok]
        yield (p[a[k]]+p[b[k]])*.5, line[k], np.arccos(straight[ok]), a[k]


def stretches(a, b, c, d):
    """Singular value ratio of the two map derivatives. Metres on both
    sides, so a rectangular map at its native aspect has ratio one.
    The determinant cancels. A rank-one chart leaves a single stripe.
    """
    u = a*d[:, 1:]-b*c[:, 1:]
    v = b*c[:, :1]-a*d[:, :1]
    x, y, z = dot(u, u), dot(v, v), dot(u, v)
    large = .5*(x+y+np.hypot(x-y, 2*z))
    area = length(np.cross(a, b))
    det = abs(c[:, 0]*d[:, 1]-c[:, 1]*d[:, 0])
    ratio = large/np.maximum(area*det, 1.e-25)
    ratio[det == 0] = np.inf
    # Width in the direction of the long axis. Slivers should not win
    # just because one of their texture coordinates has rounded to zero.
    theta = .5*np.arctan2(2*z, x-y)
    axis = unit(u*np.cos(theta)[:, None]+v*np.sin(theta)[:, None])
    e, h = dot(a, axis), dot(b, axis)
    run = np.maximum(np.maximum(e, h), 0)-np.minimum(np.minimum(e, h), 0)
    return ratio, run, area


class Part:
    def __init__(self, scan, name, v, f, rows):
        self.scan, self.name, self.v, self.f, self.rows = scan, name, v, f, rows
        self.walk, self.p = scan.walk, v[:, :3]
        self.ground = name.startswith('Ground')
        self.seams = []
        self.hits = {}
        self.scale = 1.
        if rows is not None:
            self.scale = rows[:, 4].max()
            self.many = cKDTree(rows[:, :2]).query_ball_point(rows[:, :2], NEAR, return_length=True)

    def keep(self, what, point, score, detail):
        if what not in self.hits or score > self.hits[what].score:
            self.hits[what] = Hit(what, self.name, point.copy(), float(score), detail)

    def examples(self, centre, value):
        """All fixed faces. For copies carry the largest local measurements
        through every placement, keeping separate candidates across a mesh."""
        if self.rows is None:
            i = np.flatnonzero(self.walk.inside(centre))
            if len(i):
                yield i, centre[i], np.ones(len(i)), None
            return
        if len(centre)*len(self.rows) <= 12000 or len(self.rows) == 1:
            i = np.arange(len(centre))
        else:
            # Keep the best local sample in each octant and the largest overall.
            cell = ((centre > centre.mean(0))*[1, 2, 4]).sum(1)
            top = np.full(8, -np.inf)
            np.maximum.at(top, cell, value)
            i = np.flatnonzero(value >= top[cell])
            _, first = np.unique(cell[i], return_index=True)
            i = i[first]
        ix = np.repeat(np.arange(len(self.rows)), len(i))
        i = np.tile(i, len(self.rows))
        p = placed(centre[i], self.rows[ix])
        on = self.walk.inside(p)
        if on.any():
            yield i[on], p[on], self.rows[ix[on], 4], ix[on]

    def coarse(self, centre, chord, angle, mat, normals=None):
        # Circular arc with this chord and change of tangent. Across a fold
        # use the shorter face altitude, never the length of a long thin pole.
        miss = .5*length(chord)*np.tan(angle*.25)
        ok = miss*self.scale*FOCAL >= PIXELS*.1
        if not ok.any():
            return
        centre, chord, angle, mat, miss = (x[ok] for x in (centre, chord, angle, mat, miss))
        cut = normals is None
        for i, p, scale, ix in self.examples(centre, miss):
            distance = self.walk.range(p)
            span = length(chord[i])*scale
            turn = angle[i]
            if ix is not None:
                row = self.rows[ix]
                span = length(placed(chord[i], row)-row[:, :3])
                if not cut:
                    a, b = (tilted(n[ok][i], row) for n in normals)
                    turn = np.arccos(np.clip(dot(a, b), -1, 1))
            err = .5*span*np.tan(turn*.25)
            px = err*FOCAL/distance
            many = self.many[ix] if ix is not None else np.ones(len(p), int)
            score = np.where(px >= PIXELS, px*many, 0.)
            if cut:
                _, a, b = self.walk.grid(p)
                score[p[:, 2] < self.walk.z[b, a]*.001-.012] = 0.
            k = score.argmax()
            if score[k] > 0:
                label = self.scan.material(mat[i[k]])
                self.keep('Coarse', p[k], score[k],
                          f'{"open rim" if cut else "smooth fold"} {np.degrees(turn[k]):.1f} deg over {span[k]:.3f} m'
                          f' on {label}, {err[k]*1000:.1f} mm or {px[k]:.1f} px at {distance[k]:.2f} m, {many[k]} nearby')

    def edges(self):
        v, p, f = self.v, self.p, self.f
        weld = welded(v)
        normal = np.empty((len(f), 3), 'f4')
        area = np.empty(len(f), 'f4')
        for s in batches(len(f)):
            a, b, c = (p[t] for t in f[s].T)
            n = np.cross(b-a, c-a)
            area[s] = length(n)
            normal[s] = n/np.maximum(area[s], 1.e-14)[:, None]
        for one, two in edge_sets(f, weld):
            if two is None:
                if not self.ground and len(one):
                    for mid, chord, angle, ids in cuts(p, f, weld, one):
                        mat = v[ids, 14]
                        ok = ~np.isin(mat, self.scan.flat) & (v[ids, 15] <= 0)
                        self.coarse(mid[ok], chord[ok], angle[ok], mat[ok])
                continue
            if self.ground:
                self.boundary(one, two)
            i, j = one//3, two//3
            cos = dot(normal[i], normal[j])
            ok = (cos < .9998) & (cos > -.7) & (np.minimum(area[i], area[j]) > 1e-10)
            if self.ground:
                # Zero plan area is a hanging skirt between levels of detail.
                ok &= (abs(normal[i, 2]) > .001) & (abs(normal[j, 2]) > .001)
            if not ok.any():
                continue
            i, j, cos = i[ok], j[ok], cos[ok]
            a, b = ends(f, one[ok])
            c, d = ends(f, two[ok])
            flip = weld[a] != weld[c]
            c, d = np.where(flip, d, c), np.where(flip, c, d)
            smooth = (length(v[a, 4:7]-v[c, 4:7]) < .01) & (length(v[b, 4:7]-v[d, 4:7]) < .01)
            mat = v[a, 14]
            ok = smooth & ~np.isin(mat, self.scan.flat) & (v[a, 15] <= 0.)
            if not ok.any():
                continue
            a, b, i, j, cos, mat = (t[ok] for t in (a, b, i, j, cos, mat))
            side = p[b]-p[a]
            across = np.cross(normal[np.where(area[i] < area[j], i, j)], side)
            chord = across*(np.minimum(area[i], area[j])/np.maximum(dot(side, side), 1e-15))[:, None]
            self.coarse((p[a]+p[b])*.5, chord, np.arccos(cos), mat, (normal[i], normal[j]))
        if self.seams:
            self.ground_steps()

    def boundary(self, one, two):
        """Match both sides even when the ground changes vertex or chart."""
        v, f = self.v, self.f
        a, b = ends(f, one)
        c, d = ends(f, two)
        flip = (v[a, 0] != v[c, 0]) | (v[a, 1] != v[c, 1])
        c, d = np.where(flip, d, c), np.where(flip, c, d)
        mat = v[f[one//3, 0], 14] != v[f[two//3, 0], 14]
        def jump(a, b):
            return (abs(v[a, 8:11]-v[b, 8:11]).max(1) >= .15) | (abs(v[a, 15]-v[b, 15]) >= .4)
        seam = mat | (jump(a, c) & jump(b, d))
        # Also measure changes over a single edge on continuous sheets.
        ramp = jump(a, b) & ~seam
        for ids, across in ((seam, False), (ramp, True)):
            if not ids.any():
                continue
            x, y = v[a[ids], :2], v[b[ids], :2]
            delta = np.rint(abs(x-y)*1000).astype(int)
            aligned = (delta.min(1) == 0) & (delta.max(1) >= 50)
            width = delta[aligned].max(1)
            axis = delta[aligned].argmax(1) ^ int(across)
            xy = np.rint((x[aligned]+y[aligned])*500).astype(int)
            xy -= np.column_stack([1-axis, axis])*(width//2)[:, None]
            self.seams.append(np.column_stack([xy, axis, width, np.full(len(xy), across, int)]))

    def ground_steps(self):
        edges = np.concatenate(self.seams)
        for width in np.unique(edges[:, 3]):
            for k, label in enumerate(('ground seams', 'ground colour or cover ramps')):
                q = edges[(edges[:, 3] == width) & (edges[:, 4] == k)]
                data = outlines(q[:, :2], q[:, 2], width, self.walk)
                if data:
                    self.scan.squares(self.name, label, width, data)

    def maps(self):
        v, f = self.v, self.f
        addr = v[f[:, 0], 14].astype(int)
        use = np.where((addr >= 0) & (v[f[:, 0], 15] <= 1))[0]
        if not len(use):
            return
        for m, ids in groups(addr[use]):
            name, metres = self.scan.maps.get(m, (f'map {m}', [1., 1.]))
            g = f[use[ids]]
            # Components need compact indices for repeats.surfaces.
            if len(g) < len(f)//2 or self.walk.near is not None:
                used, back = np.unique(g, return_inverse=True)
                g = back.reshape(-1, 3).astype('i4')
                v1 = v[used]
            else:
                v1 = v
            p = v1[:, :3]
            uv = v1[:, 12:14]
            for s in batches(len(g)):
                a, b, c = g[s].T
                x, y = p[b]-p[a], p[c]-p[a]
                u, w = (uv[b]-uv[a])*metres, (uv[c]-uv[a])*metres
                ratio, run, area = stretches(x, y, u, w)
                bad = (ratio > STRETCH+1.e-5) & (run*self.scale > .002) & (area > 1.e-7)
                self.scan.stretched += int(bad.sum())
                if self.rows is None:
                    self.scan.samples(self.name, name, p, uv, g[s], area)
                elif self.rows[:, 5:].any():
                    # A shear may push a face over the limit. Its condition
                    # number bounds which local ratios could get there.
                    slope = length(self.rows[:, 5:]).max()
                    limit = STRETCH/(np.hypot(1., slope/2)+slope/2)**2
                    bad |= (ratio > limit) & (run*self.scale > .002) & (area > 1.e-7)
                if not bad.any():
                    continue
                centre = (p[a[bad]]+p[b[bad]]+p[c[bad]])/3
                ratio, run, width = ratio[bad], run[bad], area[bad]/run[bad]
                for i, at, scale, ix in self.examples(centre, run*(1.-1./ratio)):
                    by, reach, wide = ratio[i], run[i]*scale, width[i]*scale
                    if ix is not None and self.rows[:, 5:].any():
                        rows = self.rows[ix]
                        j = np.flatnonzero(bad)[i]
                        ax, ay = (placed(side[j], rows)-rows[:, :3] for side in (x, y))
                        by, reach, surface = stretches(ax, ay, u[j], w[j])
                        wide = surface/np.maximum(reach, 1e-12)
                    ppm = FOCAL/self.walk.range(at)
                    px = reach*ppm
                    score = np.where((by > STRETCH+1e-5) & (px >= RUN) & (wide*ppm >= 2),
                                     np.minimum(px, 2560.)*(1.-1./np.maximum(by, 1.)), 0.)
                    k = score.argmax()
                    if score[k] > 0:
                        factor = by[k]
                        desc = f'{factor:.2f}x' if np.isfinite(factor) else 'collapsed'
                        self.keep('Stretch', at[k], score[k], f'{name} {desc} over {reach[k]:.3f} m, {min(px[k], 2560.):.0f} px')
            self.charts(name, p, uv, g)

    def charts(self, name, p, uv, g):
        # Extend way/repeats.py with a location on each connected chart.
        # Split very large sheets in runs to bound the sparse graph.
        for start in range(0, len(g), 600000):
            f = g[start:start+600000]
            lo, hi = int(f.min()), int(f.max())+1
            q, chart, f = p[lo:hi], uv[lo:hi], f-lo
            if np.ptp(chart, axis=0).max() < 2.:
                continue
            area, period, span = surfaces(q, chart, f)
            yes = (span >= 2.) & (period <= NEAR) & (area >= .08)
            if not yes.any():
                continue
            from scipy.sparse import coo_matrix
            from scipy.sparse.csgraph import connected_components
            graph = coo_matrix((np.ones(len(f)*2, 'i1'), (f[:, :2].ravel(), f[:, 1:].ravel())), (len(q), len(q)))
            _, own = connected_components(graph, False)
            take = np.flatnonzero(yes[own] & (True if self.rows is not None else self.walk.inside(q)))
            if not len(take):
                continue
            if self.rows is None:
                d = self.walk.range(q[take])
                j = np.argmax(np.minimum(6., span[own[take]])*np.minimum(period[own[take]], 1.)/d)
                k, at, dist, scale = take[j], q[take[j]], d[j], 1.
            else:
                k = take[np.argmax(span[own[take]])]
                points = placed(q[k], self.rows)
                d = np.where(self.walk.inside(points), self.walk.range(points), np.inf)
                j = np.argmin(d)
                at, dist, scale = points[j], d[j], self.rows[j, 4]
            t = own[k]
            after = period[t]*scale
            if after <= NEAR and FOCAL*after/dist >= 24:
                self.keep('Repeats', at, min(span[t], 6.)*min(area[t]*scale**2, 16.)/after,
                          f'{name} chart spans {span[t]:.1f} tiles, mean pitch {after:.2f} m on {area[t]*scale**2:.2f} m2')

    def run(self):
        self.edges()
        self.maps()
        self.scan.hits.extend(self.hits.values())


class Scan:
    def __init__(self, path, near=None):
        path = Path(path)
        data = json.loads(path.read_bytes())
        site = data['site']
        self.name = path.stem
        self.walk = Walk(path, site, near)
        self.hits, self.fields = [], defaultdict(list)
        self.samples_by_map, self.names = defaultdict(list), []
        self.stretched = self.count = self.copies = 0
        self.maps = {}
        surface = path.with_suffix('.surfaces.json')
        if surface.exists():
            table = json.loads(surface.read_bytes())['maps']
            self.maps = {m['address']: (k, m['metres']) for k, m in table.items()}
        self.flat = [-2]+[m for m, (k, _) in self.maps.items() if k in ('plaster', 'render', 'limewash', 'glass')]
        patches = {k: np.array(v, float) for k, v in site.pop('patches', {}).items()}
        n = data['vertices']
        mesh = path.with_suffix('.bin')
        offset = n*64
        for part in data['parts']:
            name, size = part['name'], part['triangles']
            if size:
                faces = np.memmap(mesh, '<u4', 'r', offset=offset, shape=(size, 3))
                self.part(mesh, faces, patches.get(name), name)
            offset += size*12
        self.patterns()
        self.swatches()
        self.hits.sort(key=lambda h: -h.score)

    def material(self, m):
        return 'plain' if m < 0 else self.maps.get(int(m), (f'map {m:g}',))[0]

    def samples(self, name, label, p, uv, f, area):
        # Disconnected charts can use exactly the same swatch. Compare the
        # wrapped centres of substantial faces and the direction of increasing U.
        ids = np.flatnonzero(area >= .02)
        if not len(ids):
            return
        a, b, c = f[ids].T
        du, dv = uv[b]-uv[a], uv[c]-uv[a]
        det = du[:, 0]*dv[:, 1]-du[:, 1]*dv[:, 0]
        u = unit(((p[b]-p[a])*dv[:, 1:]-(p[c]-p[a])*du[:, 1:])*np.sign(det)[:, None])
        centre = (p[a]+p[b]+p[c])/3.
        chart = np.rint((uv[a]+uv[b]+uv[c])*(1024./3.)).astype(int) % 1024
        ok = (abs(det) > 1.e-8) & self.walk.inside(centre)
        ok &= self.walk.range(centre) <= NEAR
        if not ok.any():
            return
        code = chart[:, 0]*1024+chart[:, 1]
        self.samples_by_map[label].append(np.column_stack([code[ok], centre[ok], u[ok],
                                                          np.full(ok.sum(), len(self.names))]).astype('f4'))
        self.names.append(name)

    def swatches(self):
        charted = {(h.name, h.detail.split(' chart spans')[0]) for h in self.hits if h.what == 'Repeats'}
        for label, samples in self.samples_by_map.items():
            v = np.concatenate(samples)
            # Query in space and chart at once. A whole integer in the first
            # column is beyond reach even for two coincident samples.
            v[:, 0] *= 8.
            a, b = cKDTree(v[:, :4]).query_pairs(NEAR, output_type='ndarray').T
            gap = length(v[a, 1:4]-v[b, 1:4])
            on = (gap > .10) & (dot(v[a, 4:7], v[b, 4:7]) >= np.cos(SAME))
            if not on.any():
                continue
            a, b, gap = a[on], b[on], gap[on]
            count = np.bincount(np.r_[a, b], minlength=len(v))
            for part, i in groups(v[a, 7].astype(int)):
                if (self.names[part], label) in charted:
                    continue
                k = i[np.argmax(count[a[i]]+.01/gap[i])]
                j = a[k]
                self.hits.append(Hit('Repeats', self.names[part], v[j, 1:4].copy(), float(count[j]),
                                     f'{label} swatch, {count[j]+1} matching centres, gap {gap[k]:.2f} m'))
        self.samples_by_map.clear()

    def part(self, mesh, faces, rows, name):
        lo, hi = int(faces.min()), int(faces.max())+1
        v = np.asarray(np.memmap(mesh, '<f4', 'r', shape=(hi-lo, 16), offset=lo*64))
        f = np.asarray(faces, 'i4')-lo
        if rows is not None:
            if self.walk.near:
                radius = length(v[:, :2]).max()*rows[:, 4].max()
                rows = rows[self.walk.inside(rows, radius+NEAR)]
                if not len(rows):
                    return
            self.copies += len(rows)
            self.fields[kind(name) or name].append((name, rows, np.ptp(v[:, :3], axis=0).max()))
        elif self.walk.near:
            # Keep a collar of real neighbours. Never turn the clip circle into
            # an open edge. Compact the vertices of distant terrain sheets.
            x, y, r = self.walk.near
            q = v[:, :2]
            if (q.min(0) > [x+r+2, y+r+2]).any() or (q.max(0) < [x-r-2, y-r-2]).any():
                return
            take = self.walk.inside(q, 2.)
            f = f[take[f].any(1)]
            if not len(f):
                return
            ids, back = np.unique(f, return_inverse=True)
            v, f = v[ids], back.reshape(-1, 3).astype('i4')
        self.count += 1
        Part(self, name, v, f, rows).run()

    def squares(self, name, label, step, data):
        at, stairs, total, local = data
        foot = self.walk.stand(at[None])
        d = np.hypot(length(at[None]-foot[:, :2])[0], .5)
        if local >= 2 and step*.001*FOCAL/d >= 24:
            self.hits.append(Hit('Squares', name, at, local*step*.001,
                                 f'{label}, {step*.001:g} m cells, {stairs}/{total} edges ({stairs/total:.1%})'
                                 f' in steps, {local} here'))

    def patterns(self):
        # Different amounts of mud use different prototype families on the
        # same paving lattice. Measure the outer edge as well as each change.
        for size in ('', ' 1 m'):
            rows = [r for k in ('Cobbles', 'Dirty cobbles', 'Muddy cobbles')
                    for _, r, _ in self.fields.get(k+size, [])]
            if len(rows) > 1 and sum(k+size in self.fields for k in ('Cobbles', 'Dirty cobbles', 'Muddy cobbles')) > 1:
                q = np.concatenate(rows)
                for step, data in fields(self.walk, q[q[:, 3] == 0, :2]):
                    self.squares('Cobbles'+size, 'outer edge, all finishes', step, data)
        for field, pieces in self.fields.items():
            all_rows = np.concatenate([r for _, r, _ in pieces])
            if len(all_rows) < 2:
                continue
            turns = np.rint((all_rows[:, 3] % (2*np.pi))*10000).astype(int) % 62832
            u, n = np.unique(turns, return_counts=True)
            for turn in u[n >= 4]:
                rows = all_rows[turns == turn]
                for step, data in fields(self.walk, rows[:, :2]):
                    self.squares(field, f'fixed turn {turn*.0001:g} rad', step, data)
            variant = np.repeat(np.arange(len(pieces)), [len(r) for _, r, _ in pieces])
            tree = cKDTree(all_rows[:, :2])
            for name, rows, size in pieces:
                if len(rows) < 2:
                    continue
                foot = self.walk.stand(rows)
                with np.errstate(invalid='ignore'):
                    score, same, regular, gap = nearby(rows, size*rows[:, 4], foot)
                score[~self.walk.inside(rows)] = 0
                if not score.max():
                    continue
                distance = np.maximum(length(foot-rows[:, :3]), .5)
                score[size*rows[:, 4]*FOCAL/distance < 24] = 0
                k = score.argmax()
                if not score[k]:
                    continue
                at = rows[k, :3]
                around = tree.query_ball_point(foot[k, :2], NEAR)
                different = len(np.unique(variant[around]))
                if len(around) < 2:
                    continue
                how = 'regular triple' if regular[k] else 'same turn'
                detail = (f'{how}, gap {gap[k]:.2f} m, {same[k]+1} alike, {different} variants in {len(around)}'
                          f' within {NEAR} m of ({foot[k, 0]:.1f}, {foot[k, 1]:.1f})')
                self.hits.append(Hit('Repeats', name, at, score[k], detail))

    def lists(self):
        for key in COLOURS:
            items = [h for h in self.hits if h.what == key]
            if key == 'Coarse':
                # One cliff counts for more than its number: the largest first,
                # then again by how much of it there is.
                yield 'Coarse, the largest', sorted(items, key=Hit.pixels, reverse=True)[:12]
            if key != 'Repeats':
                yield key, items
            else:
                yield 'Repeated pieces', [h for h in items if ' variants in ' in h.detail]
                yield 'Repeated maps', [h for h in items if ' variants in ' not in h.detail]

    def report(self):
        yield f'{self.name} | {self.count} parts, {self.copies} placements examined'
        yield 'Limits: fold or rim 4 px, two adjoining steps of 24 px, repeat within 6.1 m or two map tiles, stretch >3x over 12 by 2 px.'
        yield 'World metres. Numbers on the picture mark the first two in each list.'
        yield 'Nearest clear height sample in plan. No occlusion test. Dense copies use local maxima in eight octants.'
        yield 'Shape repeats count placements. Per-copy shader colour and UV shifts can change the final appearance.'
        index = 0
        for key, items in self.lists():
            yield f'\n{key} ({len(items)})'
            for j, hit in enumerate(items[:20]):
                index += int(j < 2)
                yield (f'{index:2} ' if j < 2 else '   ')+hit.line()
        yield f'\nTotal {len(self.hits)} findings. {self.stretched} stored faces over 3x with more than 2 mm scaled reach and double area over 1e-7 m2.'

    def picture(self, path, marks=None):
        w = self.walk
        lo, hi = w.lower, w.upper
        if w.near:
            x, y, r = w.near
            lo, hi = np.array([x-r, y-r]), np.array([x+r, y+r])
        scale = 1500./max(hi-lo)
        wid, high = np.ceil((hi-lo)*scale).astype(int)
        def pixel(p):
            a, b = (p[:2]-lo)*scale
            return round(a)+36, high-round(b)+72
        x = np.linspace(lo[0], hi[0], wid)
        y = np.linspace(hi[1], lo[1], high)
        i, j = (np.rint((a-b)/w.pitch).astype(int).clip(0, n-1) for a, b, n in zip((x, y), w.lower, w.z.shape[::-1]))
        z = w.z[np.ix_(j, i)]*.001
        dy, dx = np.gradient(z)
        grey = (211+125*scale*(dx+dy)).clip(143, 245)
        grey[~w.clear[np.ix_(j, i)]] *= .57
        out = Image.new('RGB', (wid+72, high+132), 'white')
        out.paste(Image.fromarray(grey.astype('u1')), (36, 72))
        pen = ImageDraw.Draw(out)
        pen.text((36, 18), self.name, fill='#24313c', font_size=29)
        for n, (key, colour) in enumerate(COLOURS.items()):
            pen.text((310+n*230, 22), key, fill=colour, font_size=23)
        step = 10.**np.floor(np.log10(max(hi-lo)*.2))
        for a in np.arange(np.ceil(lo[0]/step)*step, hi[0], step):
            x, y = pixel(np.array([a, lo[1]]))
            pen.text((x, y+14), f'{a:g}', anchor='mt', fill='#24313c', font_size=16)
        for b in np.arange(np.ceil(lo[1]/step)*step, hi[1], step):
            x, y = pixel(np.array([lo[0], b]))
            pen.text((x+4, y), f'{b:g}', fill='#24313c', font_size=16)
        for h in reversed(self.hits):
            x, y = pixel(h.point)
            if 36 <= x <= wid+36 and 72 <= y <= high+72:
                pen.ellipse((x-3, y-3, x+3, y+3), COLOURS[h.what])
        seen = []
        for i, h in enumerate(marks or [h for _, items in self.lists() for h in items[:2]]):
            x, y = pixel(h.point)
            x, y = np.clip(x, 36, wid+36), np.clip(y, 72, high+72)
            colour = COLOURS[h.what]
            for r in range(20, 360, 20):
                a = np.arange(12)*np.pi/6
                tries = np.column_stack([x+r*np.cos(a), y+r*np.sin(a)])
                good = ((tries >= [20, 55]) & (tries <= [wid+50, high+83])).all(1)
                for old in seen:
                    good &= length(tries-old) > 35
                if good.any():
                    break
            p, q = tries[good.argmax()]
            seen.append(np.array([p, q]))
            pen.line((x, y, p, q), fill=colour, width=2)
            pen.ellipse((x-6, y-6, x+6, y+6), outline='white', fill=colour, width=2)
            pen.ellipse((p-16, q-16, p+16, q+16), fill=colour, outline='white', width=2)
            pen.text((p, q-1), str(i+1), fill='white', font_size=17, anchor='mm')
        out.save(path)


def main():
    parser = ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('scene', type=Path)
    parser.add_argument('--near', type=lambda a: tuple(map(float, a.split(','))))
    parser.add_argument('--out', type=Path, default=Path('.'))
    argv = sys.argv[1:]
    # argparse treats a negative x followed by a comma as an option.
    if '--near' in argv and argv.index('--near')+1 < len(argv):
        k = argv.index('--near')
        argv[k:k+2] = ['--near='+argv[k+1]]
    args = parser.parse_args(argv)
    if args.near and (len(args.near) != 3 or args.near[2] <= 0 or not np.isfinite(args.near).all()):
        parser.error('--near expects x,y,r in metres with a positive radius')
    start = time.monotonic()
    scan = Scan(args.scene, args.near)
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out/f'scan-{args.scene.stem}.png'
    scan.picture(path)
    print(f'{path.name} in {time.monotonic()-start:.1f} s')
    print('\n'.join(scan.report()))


if __name__ == '__main__':
    main()
