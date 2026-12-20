"""Compare the native pond replay, linear transport and independent high-sample films.

    python -B tools/studio/check_pond_motion.py --movie out/holding/look/pondA --analysis out/holding/look/pondRawA out/holding/look/pondFlash0 --truth out/holding/look/pondTruthA --output out/pond-a.json

Use a held pose with evolving surface waves and the same engine settings for
each candidate. The analysis replay has no DLSS and a slightly different
vertical film angle. Metrics compare it separately, using its glass hits to
exclude the bank. Reported thresholds are diagnostics, never image edits.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image
from pond_motion import ANALYSIS, MOVIE, REFERENCE, route

LUMA = np.array([.2126, .7152, .0722], 'f')


def require(value, why):
    if not value:
        raise ValueError(why)


def camera_sample(step):
    return np.asarray([*step['eye'], *step['aim'], step['fov'], step['time']['wind']], dtype='f')


def report(root, mode, movie=None):
    data = json.loads((root/'report.json').read_text(encoding='utf8'))
    require(data['mode'] == mode and data['curve'] == 'filmic', 'wrong recording or curve')
    # Validate the full prelude. Dropping earlier views changes both the
    # jitter and the path RNG even when every retained pose looks right.
    planned = route()
    if mode == 'Reference':
        planned = [planned[k] for k in REFERENCE]
    require(len(data['frames']) == len(planned), 'unexpected route length')
    for i, (actual, target) in enumerate(zip(data['frames'], planned)):
        step = actual['step']
        require(np.array_equal(camera_sample(step), camera_sample(target)) and step['cut'] == target['cut']
                and step['gain'] is None, f'unexpected camera, wind, gain or cut at {i}')
    require(data['coverage'] == 0 and not data['filter'] and data['power'] == 1.,
            'different signal settings')
    if mode == 'Movie':
        require(list(indices(data)) == list(MOVIE) and data['temporal'] and data['samples'] == 1,
                'expected the complete held movie')
    if movie:
        for key in ('scene', 'plantings', 'power', 'exposure', 'depth', 'primary_nee', 'bounce_nee'):
            require(data.get(key) == movie.get(key), 'mismatched '+key)
        if mode == 'Analysis':
            require(data['render_size'] == movie['render_size'] and data['seed'] == movie['seed']
                    and data['temporal'], 'different analysis setup')
        else:
            disjoint = (data['seed'] >= movie['seed']+len(movie['frames']) or
                        movie['seed'] >= data['seed']+data['samples'])
            require(data['render_size'] == [movie['width'], movie['height']]
                    and data['samples'] > 1 and disjoint,
                    'expected independent full-resolution reference')
    return data


def indices(job):
    return job.get('keyframes') or range(len(job['frames']))


def same_pose(a, b, analysis=False):
    ok = a['step'] == b['step'] and a['light'] == b['light']
    # Internal and presentation aspect ratios differ by about 0.03%.
    return ok and np.allclose(a['axes'], b['axes'], rtol=.001 if analysis else 1.e-6, atol=1.e-7)


def capture(path, h, w):
    require(path.stat().st_size == 68*h*w, 'expected linear, filtered, hit, guide and display')
    return np.memmap(path, '<f4', 'r', shape=(4, h, w, 4))


def boxes(a, *radii):
    """Centred square sums from one shared integral image."""
    m = max(radii)
    b = np.pad(a, ((m+1, m),)*2)
    b = b.cumsum(axis=1, dtype=np.int32).cumsum(axis=0, dtype=np.int32)
    h, w = a.shape
    for radius in radii:
        p, q = m-radius, m+radius+1
        yield (b[q:q+h, q:q+w]-b[p:p+h, q:q+w]
               -b[q:q+h, p:p+w]+b[p:p+h, p:p+w])


def films(movie, roots, truth):
    width, height = movie['render_size']
    mask = np.ones((height, width), bool)
    raw, refs = {}, {}
    tags = set()
    for folder in roots:
        job = report(folder, 'Analysis', movie)
        for k in indices(job):
            require(k in indices(movie) and same_pose(movie['frames'][k], job['frames'][k], True),
                    'analysis pose mismatch')
            path = folder/f'{k:05d}.bin'
            frame = capture(path, height, width)
            tag = frame[2, ..., 2].view('<u4')
            water = (tag & 0x10000) != 0
            tags.update(np.unique(tag[water]).tolist())
            mask &= water
            raw[k] = path
    require(len(tags) == 1, 'expected one visible dielectric')
    require(sorted(raw) == list(ANALYSIS), 'missing or extra analysis keys')
    # Require a 17x17 patch of first-water hits in every analysis frame.
    mask = next(boxes(mask, 8)) == 17**2
    require(mask.sum() > 1000, 'insufficient persistent water coverage')
    x = ((np.arange(movie['width'])+.5)*width/movie['width']).astype(int)
    y = ((np.arange(movie['height'])+.5)*height/movie['height']).astype(int)
    core = mask[np.ix_(y, x)]
    core[:11] = core[-11:] = False
    core[:, :11] = core[:, -11:] = False
    reference = report(truth, 'Reference', movie)
    for i in indices(reference):
        frame = reference['frames'][i]
        matched = [k for k in indices(movie) if same_pose(frame, movie['frames'][k])]
        require(len(matched) == 1 and matched[0] not in refs, 'missing or ambiguous exact reference')
        refs[matched[0]] = truth/f'{i:05d}.bin'
    require(sorted(refs) == list(REFERENCE), 'missing or extra reference poses')
    return raw, mask, refs, core, reference


def display(linear, exposure):
    # Native report exposure is in EV. This exterior has zero indoor gain.
    v = np.clip(linear*(2.**exposure), 0., 1.e12)
    c = .919*v*(v+.216)/(v*(v+.815)+.333)+.081*v/(v+8.)
    return 255.*np.where(c < .0031308, 12.92*c, 1.055*c**(1./2.4)-.055)


def peak(field, mask):
    y, x = np.unravel_index(np.where(mask, field, -np.inf).argmax(), field.shape)
    return dict(value=float(field[y, x]), xy=[int(x), int(y)])


def radiometry(buffer, mask, samples):
    rgb, moment = buffer[..., :3], buffer[..., 3]
    y = rgb@LUMA
    require(np.isfinite(y[mask]).all() and np.isfinite(moment[mask]).all(), 'invalid radiance')
    # For non-negative samples, max(x) >= sum(x^2)/sum(x). Report a lower
    # bound on the fraction contributed by the brightest observation.
    fraction = moment[mask]/(samples*np.maximum(y[mask]**2, 1.e-20))
    point = peak(y, mask)
    x0, y0 = point['xy']
    point['rgb'] = rgb[y0, x0].astype(float).tolist()
    region = y[mask]
    return dict(mean=float(region.mean(dtype=float)), p99=float(np.percentile(region, 99.)),
                mean_within_pixel_variance=float(np.mean(moment[mask]-region**2, dtype=float)),
                peak=point, bright_gt2=int((region > 2.).sum()), bright_gt32=int((region > 32.).sum()),
                single_dominant_gt2=int(((region > 2.) & (fraction > .75)).sum()))


def check(folder, analysis, truth):
    movie = report(folder, 'Movie')
    order = list(indices(movie))
    h, w = movie['height'], movie['width']
    require(all(movie['frames'][k]['axes'] == movie['frames'][order[0]]['axes'] for k in order),
            'expected a stationary camera')
    raw, mask, refs, core, reference = films(movie, analysis, truth)
    rows = {}
    for k in order:
        rgb = np.asarray(Image.open(folder/f'{k:05d}.png').convert('RGB'))
        require(rgb.shape == (h, w, 3), 'wrong display dimensions')
        y = rgb@LUMA
        # A compact positive excursion, using the 3x3 centre compared to
        # a 21x21 annulus. High contrast alone does not prove a firefly.
        codes = np.rint(y).astype('i4')
        middle, outer, inner = boxes(codes, 1, 10, 6)
        delta = middle/9.-(outer-inner)/(21**2-13**2)
        row = dict(mean_code=float(y[core].mean()), compact=peak(delta, core),
                   compact_gt50=int((delta[core] > 50.).sum()))
        if k in raw:
            capture_data = capture(raw[k], *mask.shape)
            # Both live directions are followed at the first water hit.
            row['raw'] = radiometry(capture_data[0], mask, 2)
            row['filtered'] = peak(capture_data[1, ..., :3]@LUMA, mask)
        if k in refs:
            require(refs[k].stat().st_size == h*w*16, 'bad reference film')
            film = np.memmap(refs[k], '<f4', 'r', shape=(h, w, 4))
            row['truth'] = radiometry(film, core, reference['samples'])
            diff = y-display(film[..., :3], movie['exposure'])@LUMA
            row['reference_error'] = dict(peak=peak(diff, core), bias=float(diff[core].mean()),
                                          mae=float(abs(diff[core]).mean()))
        rows[k] = row
    peak_key = max(order, key=lambda k: rows[k]['compact']['value'])
    raw_key = max(raw, key=lambda k: rows[k]['raw']['peak']['value'])
    m = movie['stage_order']
    summary = dict(
        movie_frames=len(order), pixels=int(core.sum()), analysis_pixels=int(mask.sum()),
        mask_sha256=sha256(core).hexdigest(),
        peak_compact={**rows[peak_key]['compact'], 'frame': peak_key},
        frames_gt50=sum(int(row['compact_gt50'] > 0) for row in rows.values()),
        frames_gt80=[k for k in order if rows[k]['compact']['value'] > 80.],
        peak_raw={**rows[raw_key]['raw']['peak'], 'frame': raw_key},
        raw_frames=len(raw), raw_gt32=sum(rows[k]['raw']['bright_gt32'] for k in raw),
        raw_gt2=sum(rows[k]['raw']['bright_gt2'] for k in raw),
        mean_raw_linear=float(np.mean([rows[k]['raw']['mean'] for k in raw])),
        reference_frames=len(refs), reference_samples=reference['samples'],
        reference_single_dominant_gt2=sum(rows[k]['truth']['single_dominant_gt2'] for k in refs),
        mean_reference_linear=float(np.mean([rows[k]['truth']['mean'] for k in refs])),
        mean_reference_variance=float(np.mean([rows[k]['truth']['mean_within_pixel_variance'] for k in refs])),
        reference_bias_codes=float(np.mean([rows[k]['reference_error']['bias'] for k in refs])),
        reference_mae_codes=float(np.mean([rows[k]['reference_error']['mae'] for k in refs])),
        mean_display_code=float(np.mean([row['mean_code'] for row in rows.values()])),
        trace_ms_median=float(np.median([movie['frames'][k]['ms'][m.index('trace')] for k in order])),
        total_ms_median=float(np.median([movie['frames'][k]['ms'][m.index('gpu_total')] for k in order])))
    return dict(movie=str(folder), analysis=list(map(str, analysis)), truth=str(truth), scene=movie['scene'],
                seed=movie['seed'], reference_seed=reference['seed'], exposure=movie['exposure'],
                reconstruction=movie['reconstruction'], summary=summary, frames=rows)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--movie', type=Path, required=True)
    cli.add_argument('--analysis', type=Path, nargs='+', required=True)
    cli.add_argument('--truth', type=Path, required=True)
    cli.add_argument('--output', type=Path, required=True)
    args = cli.parse_args()
    output = check(args.movie, args.analysis, args.truth)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, allow_nan=False, indent=2)+'\n', encoding='utf8')
    print(json.dumps(output['summary'], indent=2))
