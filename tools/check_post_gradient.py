"""Measure the moving timber corner and the transition onto its adjoining flat.

The same two geometric boundary lines occur on the seated and rounded meshes.
Read the post vertices, project their two edges at the recorded camera offsets
and grade against the matching pair of independent native references.
"""
from argparse import ArgumentParser
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from check_display_motion import data, display_rgb, ref_index, validate
from check_motion import Film, Y, require
from check_reveal import jitter
from check_rounded import BASE, NEW, OLD, RINGS, ROUNDED, SEATED, START, counts, digest, read

POSES = (24, 25)
W, H = 1920, 1080


@lru_cache(maxsize=2)
def tangents(scene):
    require(scene.resolve() in (SEATED.resolve(), ROUNDED.resolve()), "unsupported room")
    rounded = scene.resolve() == ROUNDED.resolve()
    if not rounded:
        for ext, expected in BASE.items():
            require(digest(scene.with_suffix(ext)) == expected, f"changed seated control at {ext}")
    _, vertices, faces = read(scene, counts(scene))
    sides, last = (NEW, 46) if rounded else (OLD, 16)
    stock = faces[START:START+2*RINGS*sides]
    ids = np.unique(stock)
    require(len(ids) == (RINGS+2)*sides+RINGS+2, 'unexpected near timber topology')
    rings = vertices[ids[:RINGS*sides], :3].reshape(RINGS, sides, 3)
    edges = rings[:, [14, last]].astype(float)
    require((np.diff(edges[..., 2], axis=0) > 0.).all(), 'non-monotone upright')
    if rounded:
        require(np.array_equal(edges, tangents(SEATED)), 'different tangent boundary positions')
    return edges


def project(edges, axes, offset):
    eye, forward, right, up = np.asarray(axes, float)[:, :3]
    v = edges-eye
    depth = v@forward
    require((depth > 0.).all(), 'post crosses eye')
    x = W*.5*(1.+(v@right)/(right@right)/depth)-offset[0]
    y = H*.5*(1.-(v@up)/(up@up)/depth)-offset[1]
    require((np.diff(y, axis=0) < 0.).all() and (y[0] >= H-1).all() and (y[-1] <= 0.).all(),
            'post no longer covers all scanlines')
    # The projected mesh edges are straight between successive ring vertices.
    cols = [np.ceil(np.interp(np.arange(H), y[::-1, j], x[::-1, j])).astype(int)
            for j in (0, 1)]
    lo, hi = cols
    require(((lo >= 6) & (hi <= W-6) & (hi-lo >= 18) & (hi-lo <= 21)).all(),
            'unexpected curved span')
    return lo, hi


def profile(live, i, datum, extra=None):
    """Accept check_display_motion.data and return the two compact profiles."""
    require(i in POSES and live.report['seed'] == 1, 'wrong takeover or jitter')
    lo, hi = project(tangents(Path(live.report['scene'])), live.frames[i]['axes'], jitter(i, 1))
    tag, shown, target = datum
    require(tag.shape == shown.shape == target.shape == (H, W), 'bad film shape')
    yy = np.arange(H)[:, None]
    xx = hi[:, None]+np.arange(-6, 6)
    require((tag[yy, xx] == 8).all(), 'wrong receiver at bright joint')
    dx = np.arange(W)[None, :]
    region = (dx >= lo[:, None]-6) & (dx < hi[:, None]+6)
    require((tag[region] == 8).all(), 'not all pixels on near timber')
    curve = (dx >= lo[:, None]) & (dx < hi[:, None])
    result = {}
    planes = {'live': shown, 'reference': target, 'error': shown-target}
    if extra is not None:
        require(extra.shape == tag.shape, 'bad split film')
        planes['split'] = extra
    for key, values in planes.items():
        joint = values[yy, xx].astype(float)
        delta = np.diff(values, axis=1)
        row = {'joint': metrics(joint), 'columns': joint.mean(axis=0).tolist()}
        for name, mask in [('curve', curve), ('padded', region)]:
            row[name+'_dx'] = metrics(delta[mask[:, :-1] & mask[:, 1:]])
        row['median_peak_rise'] = float(np.median(np.diff(joint, axis=1).max(axis=1)))
        result[key] = row
    return result, xx


def metrics(values):
    require(np.isfinite(values).all() and values.size > 0, 'invalid comparison')
    v = values.astype(float)
    a = abs(v)
    return dict(n=int(v.size), bias=float(v.mean()), mae=float(a.mean()),
                rms=float(np.sqrt((v*v).mean())), p95=float(np.percentile(a, 95)),
                over20=int((a > 20.).sum()), over40=int((a > 40.).sum()))


def displacement(a, b, x, z):
    """Error in change at fixed pixels near either projected boundary."""
    require(((x[:, -1] < z[:, 0]) | (z[:, -1] < x[:, 0])).all(), 'overlapping joint bands')
    rows = np.arange(H)[:, None]
    cols = np.column_stack((x, z))
    for datum in (a, b):
        require((datum[0][rows, cols] == 8).all(), 'moving edge overlaps a different part')
    return metrics((b[1]-b[2])[rows, cols] - (a[1]-a[2])[rows, cols])


def grade(live, refs):
    scene = Path(live.report['scene'])
    validate(live, refs, [POSES], scene)
    result = dict(scene=str(scene), live=str(live.path), references=[str(f.path) for f in refs])
    records, limits = [], []
    for i in POSES:
        datum = data(live, refs, i)
        a, b = (display_rgb(f.load(ref_index(i))[0, ..., :3], live.report['exposure']) for f in refs)
        result[str(i)], xx = profile(live, i, datum, (b-a)@Y)
        records.append(datum)
        limits.append(xx)
    result['motion'] = displacement(*records, *limits)
    return result


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('live', type=Path)
    p.add_argument('refs', type=Path, nargs=2)
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    result = grade(Film(args.live, 'Analysis'), [Film(f, 'Reference') for f in args.refs])
    if args.out:
        with args.out.open('x', encoding='utf8') as f:
            json.dump(result, f, indent=2, allow_nan=False)
    print('pose | joint MAE | reference split | median peak rise, live and reference')
    for i in POSES:
        row = result[str(i)]
        print(i, *(round(row[k]['joint']['mae'], 3) for k in ('error', 'split')),
              *(round(row[k]['median_peak_rise'], 3) for k in ('live', 'reference')))
    print('Motion', result['motion'])


if __name__ == '__main__':
    main()
