"""Measure light leaking past a rim on a moving camera path.

Use a native 1080p takeover and its 4096/8192 path references. The default
is the first observed region. --full checks all directions over entire frames.
For --compare, only the reconstructed plane may change. Independent runs with
different material responses need separate references and invocations.
"""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_display_motion import display_rgb, ref_index, validate
from check_motion import Film, Y, matched, require
from check_takeover import CHECK, REST

MARKS = (58, 59, 67)
CROP = (1470, 865, 310, 97)  # x, y, width, height


def masks(tag, depth, a, b, ev, bowl, fruit):
    """Selection never reads live colour, history, confidence or residuals."""
    require(tag.shape == depth.shape == a.shape[:2] and a.shape == b.shape == (*tag.shape, 3)
            and tag.ndim == 2 and min(tag.shape) >= 13, 'bad bowl input shape')
    require(np.isfinite(depth[tag == bowl]).all() and (depth[tag == bowl] > 0).all(),
            'bad bowl depth')
    for ref in (a, b):
        require(np.isfinite(ref).all() and (ref >= 0).all(), 'invalid reference')
    first, second = display_rgb(a, ev) @ Y, display_rgb(b, ev) @ Y
    target = display_rgb((a+2*b)/3, ev) @ Y
    lip = np.zeros_like(tag, bool)
    lip[6:-6, 6:-6] = True  # discards every possible wraparound tap
    lip &= (tag == bowl) & (first < 60) & (second < 60) & (abs(first-second) < 5)
    low, high = target.copy(), target.copy()
    nearer = np.zeros_like(lip)
    for axis in (0, 1):
        for sign in (-1, 1):
            lip &= np.roll(tag, sign, axis) == bowl
            q = np.roll(target, sign, axis)
            low, high = np.minimum(low, q), np.maximum(high, q)
            for k in range(1, 7):
                nearer |= ((np.roll(tag, k*sign, axis) == bowl)
                           & (depth - np.roll(depth, k*sign, axis) > .04))
    lip &= nearer & (high-low < 15)
    return target, abs(first-second), dict(lip=lip, bowl=tag == bowl, fruit=tag == fruit)


def same_inputs(reference, candidate, frame):
    for k, name in ((0, "raw"), (2, "hits"), (3, "guides")):
        require(np.array_equal(reference[k].view("<u4"), candidate[k].view("<u4")),
                f"different {name} at {frame}")


def sums(d):
    x = d.astype(np.float64, copy=False)
    a = abs(x)
    return np.array([x.size, x.sum(), a.sum(), np.sum(x*x), (a > 20).sum(), (a > 40).sum()])


def metric(s):
    n, bias, absolute, square, over20, over40 = s
    if not n:
        return dict(n=0)
    return dict(n=int(n), bias=float(bias/n), mae=float(absolute/n), rms=float(np.sqrt(square/n)),
                over20=int(over20), over40=int(over40))


def grade(live, refs, scene, frames=MARKS, full=False, compare=()):
    require(frames and tuple(frames) == tuple(sorted(set(frames)))
            and set(frames) <= set((*CHECK, REST+11, REST+12)), 'invalid poses')
    validate(live, refs, [(i, i) for i in frames], scene)
    r = live.report
    names = [p.split(' |')[0] for p in r['parts']]
    require(names.count('Bowl') == names.count('Crop') == 1, 'wrong parts')
    bowl, fruit = names.index('Bowl')+1, names.index('Crop')+1
    locations = [str(f.path.resolve()) for f in (live, *compare)]
    require(len(locations) == len(set(locations)), "duplicate film")
    for film in compare:
        validate(film, refs, [(i, i) for i in frames], scene)
        matched(live, film)
        require(r["seed"] == film.report["seed"], "different seed")
    x, y, w, h = (0, 0, live.w, live.h) if full else CROP
    window = np.s_[y:y+h, x:x+w]
    totals = defaultdict(lambda: defaultdict(lambda: np.zeros(6)))
    rows, previous = [], {}
    ev = r['exposure']
    for i in frames:
        buf = live.load(i)
        tag = buf[2][window][..., 2].view('<u4') & 65535
        require(tag.max() <= len(names), 'invalid live tag')
        a, b = [f.load(ref_index(i))[0][window][..., :3] for f in refs]
        target, split, select = masks(tag, buf[3][window][..., 3], a, b, ev, bowl, fruit)
        lip = select['lip']
        row = dict(frame=i, n=int(lip.sum()), mask=sha256(lip).hexdigest(),
                   split_mae=float(split[lip].mean()) if lip.any() else None, stats={})
        for film in (live, *compare):
            name = str(film.path)
            stamp = buf if film is live else film.load(i)
            if film is not live:
                same_inputs(buf, stamp, i)
            frame = stamp[1][window]
            residual = display_rgb(frame[..., :3], ev) @ Y - target
            stats = {k: sums(residual[mask]) for k, mask in select.items()}
            stats['all'] = sums(residual)
            if rows and i == rows[-1]['frame']+1:
                stats['motion'] = sums(residual-previous[name])
            previous[name] = residual
            for key, values in stats.items():
                totals[name][key] += values
            row['stats'][name] = {k: metric(v) for k, v in stats.items()}
        rows.append(row)
    require(sum(q['n'] for q in rows) > 0, 'no dim bowl lip observations')
    return dict(scene=str(scene), window=[x, y, w, h], reference=[str(f.path) for f in refs],
                frames=rows, totals={k: {n: metric(d) for n, d in v.items()} for k, v in totals.items()})


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('live', type=Path)
    p.add_argument('--refs', type=Path, nargs=2, required=True)
    p.add_argument('--scene', type=Path)
    p.add_argument('--full', action='store_true')
    p.add_argument('--frames', type=int, nargs='+', default=MARKS)
    p.add_argument('--compare', type=Path, nargs='+', default=[])
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    live = Film(args.live, 'Analysis')
    result = grade(live, [Film(j, 'Reference') for j in args.refs],
                   args.scene or Path(live.report['scene']), args.frames, args.full,
                   [Film(j, 'Analysis') for j in args.compare])
    if args.out:
        with args.out.open('x', encoding='utf8') as f:
            json.dump(result, f, indent=2, allow_nan=False)
    print('film | dark lip | MAE | bias | RMS | >20 | >40 | all bowl MAE | fruit MAE | motion MAE')
    for name, scores in result['totals'].items():
        lip = scores['lip']
        print(name, lip['n'], *(round(lip[k], 4) for k in ('mae', 'bias', 'rms', 'over20', 'over40')),
              *(round(scores.get(k, {}).get('mae', float('nan')), 4) for k in ('bowl', 'fruit', 'motion')))


if __name__ == '__main__':
    main()
