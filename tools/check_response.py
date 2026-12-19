"""Compare quiet surfaces and responses to changing light in recorded replays.

Use two independent reference films at the same poses. Optional --compare films
must share the first analysis film's input and guides. See the limitations in
docs/engineering/motion/response.md before interpreting the lag projection.
"""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_motion import Film, LAMP, ReferencePair, Y, matched, neighborhood, ratio, require
from check_reveal import jitter

GLASS, LEAF = 0x10000, 0x40000


def unpack(field):
    return np.ascontiguousarray(field).view('<f2').reshape(*field.shape, 2).astype('f')


def cross(x):
    # All measurement masks exclude the outermost row and column.
    return np.stack((x, np.roll(x, -1, 0), np.roll(x, 1, 0),
                     np.roll(x, -1, 1), np.roll(x, 1, 1)))


@dataclass
class Pose:
    tag: np.ndarray
    normal: np.ndarray
    depth: np.ndarray
    interior: np.ndarray
    target: np.ndarray
    noise: np.ndarray

    @classmethod
    def read(cls, buf, pair, i, bark):
        ref, _, noise = pair.load(i)
        tag = buf[2, ..., 2].view('<u4')
        normal, depth = buf[3, ..., :3], buf[3, ..., 3]
        rough = unpack(buf[2, ..., 3])[..., 0]
        require(np.isfinite(buf[3]).all() and np.isfinite(rough).all(), 'invalid primary guide')
        shade = (tag > 0) & ((tag & LAMP) == 0) & (ref.max(axis=-1) < 1.)
        interior = shade & neighborhood(shade) & neighborhood(tag)
        interior &= ((tag & (GLASS | LEAF)) == 0) & (rough >= .35)
        for part in bark:
            interior &= (tag & 65535) != part
        return cls(tag, normal, depth, interior, ref @ Y, noise @ Y)


def previous_pose(now, old, motion, expected, power):
    """Bilinear sampling of the previous reference at pixel-centred coordinates."""
    h, w = now.tag.shape
    y, x = np.indices((h, w))
    px, py = x + motion[..., 0], y + motion[..., 1]
    x, y = np.floor(px).astype('i'), np.floor(py).astype('i')
    u, v = px - x, py - y
    weight, target, noise = np.zeros((3, h, w))
    for dx, dy in ((0, 0), (0, 1), (1, 0), (1, 1)):
        inside = (x+dx >= 0) & (x+dx < w) & (y+dy >= 0) & (y+dy < h)
        q = ((y+dy).clip(0, h-1), (x+dx).clip(0, w-1))
        good = inside & old.interior[q] & (old.tag[q] == now.tag)
        good &= (old.normal[q] * now.normal).sum(axis=2) > .95
        good &= np.abs(old.depth[q] - expected) <= .012 * old.depth[q] + .002
        tap = good * (u if dx else 1-u) * (v if dy else 1-v)
        weight += tap
        target += tap * old.target[q]
        noise += tap * old.noise[q]
    scale = power / np.maximum(weight, .001)
    return now.interior & (weight > .999), target * scale, noise * scale


def measure(now, old, buf, motion, gain, travel, pair, floor, outputs, totals):
    expected = buf[2, ..., 1]
    require(np.isfinite(motion).all() and np.isfinite(expected).all(), 'invalid motion or range')
    valid, prior, prior_noise = previous_pose(now, old, motion, expected, gain)
    target = now.target
    denom = np.maximum(target, floor)
    change = target - prior
    # The pair stores a pooled mean and a variance-matched difference. Recover
    # the two independent changes to avoid regressing against the same noise.
    diff = now.noise - prior_noise
    a, b = np.sqrt(pair.m / pair.n), np.sqrt(pair.n / pair.m)
    da, db = change + a * diff, change - b * diff
    disagreement = np.abs(da - db)
    patch = cross(target)
    detail = target - patch.mean(axis=0)
    detail_noise = now.noise - cross(now.noise).mean(axis=0)
    smooth = valid & (np.ptp(patch, axis=0) < .25 * denom) & (np.abs(detail) < .08 * denom)
    signal = smooth & (np.abs(change) > .05 * denom) & (np.abs(change) > 1.5 * disagreement)
    quiet = smooth & (np.abs(change) < .03 * denom) & (disagreement < .03 * denom)
    small = (np.linalg.norm(motion, axis=2) < 4.) & (travel < .00135)
    masks = dict(valid=valid, smooth=smooth, quiet=quiet, signal=signal,
                 bright=signal & (change > 0), dim=signal & (change < 0),
                 small=smooth & small, quiet_small=quiet & small, signal_small=signal & small)
    change_energy = da * db
    detail_energy = (detail + a * detail_noise) * (detail - b * detail_noise)
    for label, y in outputs.items():
        err = y - target
        signed = -err * np.sign(change)
        lag = -.5 * ((err - a * now.noise) * db + (err + b * now.noise) * da)
        contrast = (y - cross(y).mean(axis=0)) * detail
        for name, mask in masks.items():
            error = err[mask]
            totals[label][name] += (error.size, denom[mask].sum(), np.abs(error).sum(),
                                    np.abs(now.noise[mask]).sum(), signed[mask].sum(),
                                    lag[mask].sum(), change_energy[mask].sum(),
                                    contrast[mask].sum(), detail_energy[mask].sum())


def summary(row):
    count, d, err, noise, signed, lag, change, contrast, detail = row
    return dict(pixels=int(count), y_abs=ratio(err, d), reference_y_abs=ratio(noise, d),
                against_change=ratio(signed, d),
                lag_projection=ratio(lag, change) if change > 0 else None,
                detail_gain=ratio(contrast, detail) if detail > 0 else None)


def compare(analysis, reference, also, compare_to=(), floor=.01):
    require(np.isfinite(floor) and floor > 0., 'use a positive dark floor')
    live = Film(analysis, 'Analysis')
    other = [Film(path, 'Analysis') for path in compare_to]
    films = [live, *other]
    require(len({f.path.name for f in films}) == len(films), 'use distinct analysis folder names')
    first, second = Film(reference, 'Reference'), Film(also, 'Reference')
    matched(live, first)
    pair = ReferencePair(live, first, second, None, floor)
    for film in films:
        require(film.report['display'] in (0, 2), 'expected temporal or spatial display')
    for film in other:
        matched(live, film)
        ReferencePair(live, first, second, film, floor)
    bark = [i for i, s in enumerate(live.report['parts'], 1)
            if s.split(' |')[0].lower() == 'bark']
    totals = {f.path.name: defaultdict(lambda: np.zeros(9)) for f in films}
    seed = live.report['seed']
    raw_hash = sha256()
    old, measured = None, 0
    for i, frame in enumerate(live.frames):
        buf = live.load(i)
        raw_hash.update(buf[0])
        outputs = {live.path.name: buf[1, ..., :3] @ Y}
        for film in other:
            alt = film.load(i)
            require(np.array_equal(buf[0].view('<u4'), alt[0].view('<u4')) and
                    np.array_equal(buf[2:].view('<u4'), alt[2:].view('<u4')),
                    f'raw input or guides differ in {film.path} at {i}')
            outputs[film.path.name] = alt[1, ..., :3] @ Y
        now = Pose.read(buf, pair, i, bark)
        light = np.asarray(frame['light'])
        if old is not None and not frame['step']['cut']:
            power = light[3].max()
            prev = old_light[3].max()
            gain = power / prev if prev > 0 else 0.
            if .02 <= gain <= 50.:
                span = np.linalg.norm(light[1]) + np.linalg.norm(light[2])
                travel = np.linalg.norm(light[0] - old_light[0]) / max(span, .0001)
                motion = unpack(buf[2, ..., 0]) - jitter(i, seed) + jitter(i-1, seed)
                measure(now, old, buf, motion, gain, travel, pair, floor, outputs, totals)
                measured += 1
        old, old_light = now, light
    require(measured and totals[live.path.name]['valid'][0], 'no comparable interiors')
    return dict(width=live.w, height=live.h, scene=live.report['scene'], seed=seed, floor=floor,
                frame_count=len(live.frames), frame_pairs=measured, raw_sha256=raw_hash.hexdigest(),
                reference_samples=pair.samples,
                references=[dict(seed=r.report['seed'], samples=r.report['samples']) for r in pair.refs],
                results={label: {k: summary(v) for k, v in groups.items()}
                         for label, groups in totals.items()})


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('analysis', type=Path)
    p.add_argument('reference', type=Path)
    p.add_argument('--also', type=Path, required=True, help='second independent reference')
    p.add_argument('--compare', type=Path, nargs='+', default=[], help='other matched analysis films')
    p.add_argument('--floor', type=float, default=.01)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    data = compare(args.analysis, args.reference, args.also, args.compare, args.floor)
    args.out.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf8')
    print('film, group, pixels, Y absolute, reference noise, against change, lag projection, detail gain')
    for label, groups in data['results'].items():
        for name, row in groups.items():
            print(label, name, row['pixels'], *(f'{v:.5f}' if v is not None else '-'
                  for key, v in row.items() if key != 'pixels'))


if __name__ == '__main__':
    main()
