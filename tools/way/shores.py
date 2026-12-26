"""Where he can wade and swim along the way: the shore of each water, how high
it stands, and the boxes that keep everybody but him out of what is deep. The
sheets that one sees are in water.py; the game asks only for these."""
import cv2
import numpy as np

import path
import way
import wood

DEEP = .5       # metres into which nobody goes by himself
FINE = .125     # metres between the points at which a shore is looked for


def outline(mask, lo, step, near):
    """The shore round that water which lies nearest to a point: corners, once
    round, on the points of the grid where it is still wet."""
    count, parts = cv2.connectedComponents(mask.T.astype('u1'), connectivity=4)
    i, j = np.where(parts.T > 0)
    k = np.argmin(np.hypot(lo[0]+step*i-near[0], lo[1]+step*j-near[1]))
    own = (parts == parts.T[i[k], j[k]]).astype('u1')
    rings, _ = cv2.findContours(own, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    ring = cv2.approxPolyDP(max(rings, key=len), .6, True)[:, 0]
    return lo+step*ring


def spread(lo, hi, step):
    n = np.ceil((np.asarray(hi)-lo)/step).astype(int)+1
    i, j = np.meshgrid(np.arange(n[0]), np.arange(n[1]), indexing='ij')
    return lo[0]+step*i.ravel(), lo[1]+step*j.ravel(), n


def pool(land, k):
    """One of the ponds, or the spring."""
    px, py, reach, _, level = land.pools[k]
    lo = np.array([px, py])-2.*reach
    x, y, n = spread(lo, lo+4.*reach, FINE)
    wet = (land.height(x, y) < level) & (np.hypot(x-px, y-py) < 1.35*reach*path.shore(k, x-px, y-py))
    ring = outline(wet.reshape(n), lo, FINE, (px, py))
    return dict(outline=ring, levels=np.array([[px, py, level]]))


def stream(land, step=.5):
    """The brook from its spring to the river."""
    s = np.arange(path.SPRING[2]-1., land.stream.metres[-1], step)
    s = s[abs(land.river.near(*land.stream.at(s)[0].T)[0]) > 13.5]
    half, bend = land.running(s, 'half', 'bend')
    p, d = land.stream.at(s)
    aside = np.stack([-d[:, 1], d[:, 0]], 1)
    left, right = p+(bend+half)[:, None]*aside, p+(bend-half)[:, None]*aside
    fine = np.arange(s[0], s[-1], .25)
    q, _ = land.stream.at(fine)
    return dict(outline=np.concatenate([right, left[::-1]]), levels=np.column_stack([q, land.surface(fine, 0.*fine)]))


def river(land, lo, hi, step=.25):
    """The part of the river that lies within a box. It is shut in by the box,
    so its shore does not end there."""
    x, y, n = spread(np.asarray(lo)-6., np.asarray(hi)+6., step)
    far, run = land.river.near(x, y)
    on = np.where((abs(far) < 17.5) & (run > .5) & (run < land.river.metres[-1]-.5))[0]
    look = land.form(x[on], y[on])
    wet = np.zeros(len(x), bool)
    wet[on] = look['z'] < land.stands_at(far[on], run[on])
    at, _ = way.ROAD.at(way.BRIDGE)
    ring = outline(wet.reshape(n), np.asarray(lo)-6., step, at)
    m = land.river.metres
    q = land.river.points
    inside = (q > np.asarray(lo)-9.).all(1) & (q < np.asarray(hi)+9.).all(1)
    s = np.arange(m[inside].min(), m[inside].max(), 2.)
    crest = land.bridge-way.WEIR
    s = np.unique(np.concatenate([s, np.arange(max(crest-6., s[0]), min(crest+6., s[-1]), .5)]))
    q, _ = land.river.at(s)
    return dict(outline=ring, levels=np.column_stack([q, land.stands_at(0.*s, s)]))


def basins(land, lo, hi):
    rows = [pool(land, k) for k in range(len(land.pools))]+[stream(land), river(land, lo, hi)]
    return [{k: np.round(v, 3).tolist() for k, v in row.items()} for row in rows]


def drowned(land, cell=.5):
    """The boxes over water in which others would drown."""
    p = way.ROAD.points
    n = [np.floor((p.min(0)-60.)/cell).astype(int), np.ceil((p.max(0)+60.)/cell).astype(int)]
    boxes = []
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n[0][0], n[1][0]), np.arange(n[0][1], n[1][1]), indexing='ij'))
    x, y = (i+.5)*cell, (j+.5)*cell
    far, run = land.river.near(x, y)
    on = np.where((abs(far) < 19.) & (run > 0.) & (run < land.river.metres[-1]))[0]
    deep = np.zeros(len(x), bool)
    deep[on] = land.stands_at(far[on], run[on])-land.form(x[on], y[on])['z'] > DEEP
    off, along = way.ROAD.near(x[on], y[on])
    deep[on] &= ~((abs(along-way.BRIDGE) < 17.) & (abs(off) < 1.85))
    for k, (px, py, reach, _, level) in enumerate(land.pools):
        on = np.where(np.hypot(x-px, y-py) < 1.4*reach*path.shore(k, x-px, y-py))[0]
        deep[on] |= level-land.height(x[on], y[on]) > DEEP
    boxes += wood.merged(i[deep], j[deep], cell)
    return np.array(boxes)
