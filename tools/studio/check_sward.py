"""Matched grass and soil diagnostics for the same held in-game camera path.

    python -B tools/studio/check_sward.py BEFORE AFTER --embree DLL_DIRECTORY --frames 95 191 287 --output out/sward.json

Pass --guide FRAME IMAGE for an optional illustrative reference. Each
recording should include the same held movie poses and sidecar planting.
Set --before-scene and --after-scene if a recording used a scratch slot
that has since been rebuilt. Supply the exact archived geometry.

Camera, exposure, seed, sampling, wind and the whole prelude must match. The
optional visual guide is illustrative only. Its ground zones are approximate
and never used for geometry, matched pixel differences or pass/fail tests.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path

import numpy as np
from PIL import Image
from sward_visibility import CPU, Scene

LUMA = np.array([.2126, .7152, .0722], 'f')
XYZ = np.array([[.4124564, .3575761, .1804375],
                [.2126729, .7151522, .0721750],
                [.0193339, .1191920, .9503041]]) / np.array([[.95047], [1.], [1.08883]])
SETTINGS = ('device', 'mode', 'width', 'height', 'render_size', 'power', 'exposure',
            'temporal', 'curve', 'reinhard', 'seed', 'samples', 'primary_nee', 'bounce_nee',
            'depth', 'coverage', 'sky_coverage', 'keyframes', 'plantings', 'filter',
            'portal', 'reconstruction', 'warmup', 'ray_order', 'batch')


def matched(a, b):
    for k in SETTINGS:
        if a[k] != b[k]:
            raise ValueError('different recording settings at '+k)
    if len(a['frames']) != len(b['frames']):
        raise ValueError('different motion prelude lengths')
    for i, (fa, fb) in enumerate(zip(a['frames'], b['frames'])):
        if any(fa[k] != fb[k] for k in ('axes', 'light', 'step')):
            raise ValueError('different motion, sun or camera at frame '+str(i))


def boxes(field, r):
    integral = np.pad(field, ((r+1, r), (r+1, r))).cumsum(1, dtype=float).cumsum(0)
    d = 2*r+1
    return integral[d:, d:]+integral[:-d, :-d]-integral[:-d, d:]-integral[d:, :-d]


def mean_in_mask(y, mask, r):
    wt = boxes(mask, r)
    return boxes(y*mask, r)/np.maximum(1., wt), wt/(2*r+1)**2


def lab(rgb):
    """D65 display sRGB to Lab. Hue of the mean chromatic vector avoids angle wrap."""
    code = np.asarray(rgb, dtype=float)/255.
    linear = np.where(code <= .04045, code/12.92, ((code+.055)/1.055)**2.4)
    xyz = linear@XYZ.T
    d = 6./29.
    x, y, z = np.where(xyz > d**3, np.cbrt(xyz), xyz/(3.*d*d)+4./29.).T
    return 116*y-16, 500*(x-y), 200*(y-z)


def display(path):
    with Image.open(path) as image:
        rgb = np.asarray(image.convert('RGB'))
    return rgb, rgb@LUMA


def stats(image, mask):
    """Luma in display codes. 5 and 25 px box footprints at 1920 width."""
    rgb, luma = image
    count = int(mask.sum())
    if count < 128:
        return dict(n=count)
    y, x = np.nonzero(mask)
    ys, xs = slice(y.min(), y.max()+1), slice(x.min(), x.max()+1)
    colour = rgb[y, x]
    _, a, b = lab(colour)
    a0, b0 = float(a.mean()), float(b.mean())
    chroma = np.hypot(a0, b0)
    result = dict(n=count, mean_rgb=colour.mean(0).round(3).tolist(),
                  hue_degrees=float(np.degrees(np.arctan2(b0, a0)) % 360.) if chroma >= 2. else None,
                  chroma=float(chroma), a_star=a0, b_star=b0,
                  y10_y50_y90=np.percentile(luma[y, x], [10, 50, 90]).round(3).tolist())
    values, local = luma[ys, xs], mask[ys, xs]
    scale = mask.shape[1]/1920.
    small, sw = mean_in_mask(values, local, max(1, round(2.*scale)))
    large, lw = mean_in_mask(values, local, max(2, round(12.*scale)))
    ok = local & (sw >= .55) & (lw >= .40)
    result['detail_pixels'] = int(ok.sum())
    if ok.sum() >= 128:
        result['fine'] = float(np.mean(abs(values[ok]-small[ok])))
        result['medium'] = float(np.mean(abs(small[ok]-large[ok])))
    return result


def geometry(m, choose):
    k = choose & m['visible']
    leaf = k & (m['grass'] > 0)
    count = int(k.sum())
    if not count:
        return dict(n=0)
    return dict(n=count, vegetation=float(np.mean(m['grass'][k] > 0)),
                pasture_grazing=float(np.mean(m['grass'][k] == 2)),
                away_from_sun=float(np.mean(m['against'][leaf])) if leaf.any() else None)


def guide_masks(common, shape):
    # Leave a margin along the projected prop silhouettes. The guide can
    # change boundaries and crop. Never claim agreement at individual pixels.
    h, w = common.shape
    gh, gw = shape
    if abs((gw/gh)/(w/h)-1.) > .01:
        raise ValueError('guide requires the same approximate camera framing')
    ix = np.ix_(((np.arange(gh)+.5)*h/gh).astype(int), ((np.arange(gw)+.5)*w/gw).astype(int))
    r = max(2, round(.006*w))
    return (boxes(common, r) == (2*r+1)**2), ix


def by_chart(mask, image):
    """Short-range displayed brightness on each planted chart. No ground."""
    ok = mask['visible'] & (mask['distance'] >= 1.) & (mask['distance'] < 12.) & (mask['grass'] > 0)
    charts = {}
    for address in np.unique(mask['address'][ok]):
        select = ok & (mask['address'] == address)
        values = image[1][select]
        charts[int(address)] = dict(pixels=len(values), y_below_60=int((values < 60.).sum()),
                                    y10_y50_y90=np.percentile(values, [10, 50, 90]).round(3).tolist())
    return charts


def compare(masks, images, guide):
    left, right = masks
    common = left['visible'] & right['visible']
    if not common.any():
        raise ValueError('no shared field pixels')
    grass = (left['grass'] > 0) & (right['grass'] > 0)
    clear = (left['grass'] == 0) & (right['grass'] == 0)
    edges, indices = guide_masks(common, guide[1].shape) if guide is not None else (None, None)
    cover, t = left['cover'], left['distance']
    bands = {'turf_1_4': (cover >= .87) & (t >= 1) & (t < 4),
             'turf_4_7': (cover >= .87) & (t >= 4) & (t < 7),
             'turf_7_11': (cover >= .87) & (t >= 7) & (t < 11),
             'turf_11_15': (cover >= .87) & (t >= 11) & (t < 15),
             'fringe_1_11': (cover > .35) & (cover < .87) & (t >= 1) & (t < 11),
             'soil_1_11': (cover <= .01) & (t >= 1) & (t < 11)}
    geometry_by_zone, signals = {}, {}
    y0, y1 = [s[1] for s in images]
    for name, zone in bands.items():
        select = common & zone
        if select.sum() < 128:
            continue
        geometry_by_zone[name] = [geometry(m, select) for m in masks]
        views = [(name, select)]
        if name in ('turf_4_7', 'turf_7_11', 'fringe_1_11', 'soil_1_11'):
            views.extend([(name+'_exposed', select & clear), (name+'_leaf', select & grass)])
        for label, mask in views:
            if mask.sum() < 128:
                continue
            row = dict(matched=[stats(im, mask) for im in images],
                       mean_abs_change=float(np.mean(np.abs(y0[mask]-y1[mask]))))
            if guide is not None and label == name:
                safe = mask & edges
                row['guide_zone'] = [stats(im, safe) for im in images]+[stats(guide, safe[indices])]
            signals[label] = row
    return dict(geometry=geometry_by_zone, display=signals,
                chart_word_addresses=[by_chart(m, im) for m, im in zip(masks, images)])


def timings(report):
    rows = {}
    for name in ('trace', 'gpu_total'):
        i = report['stage_order'].index(name)
        ms = [f['ms'][i] for f in report['frames']]
        rows[name] = np.percentile(ms, [50, 90]).round(4).tolist()
    return rows


def check(args):
    paths = (args.before, args.after)
    a, b = [json.loads((q/'report.json').read_bytes()) for q in paths]
    matched(a, b)
    width, height = a['width'], a['height']
    if width <= 0 or height <= 0 or width*height > 16777216:
        raise ValueError('unsupported film size')
    frames = args.frames or a['keyframes']
    if not frames or any(i not in a['keyframes'] or i < 0 or i >= len(a['frames']) for i in frames):
        raise ValueError('expected captured keyframes')
    guide = {int(i): Path(p) for i, p in args.guide}
    if not set(guide).issubset(frames):
        raise ValueError('guide supplied for an unchecked frame')
    scenes = []
    for path, report in zip((args.before_scene, args.after_scene), (a, b)):
        scene_path = path or Path(report['scene'])
        scene = scenes[0] if scenes and scenes[0].path == scene_path else Scene(scene_path)
        if scene.moving != report['as']['swaying_patches']:
            raise ValueError('wind template count differs from recording')
        scenes.append(scene)
    results = dict(reports=list(map(str, paths)), film=[width, height],
                   scene_mesh_sha256=[x.identity for x in scenes],
                   order=['before', 'after'], time_p50_p90_ms=[timings(r) for r in (a, b)],
                   guide_paths={k: str(v) for k, v in guide.items()}, frames={})
    with closing(CPU(args.embree)) as cpu:
        for i in frames:
            frame = a['frames'][i]
            images = [display(d/f'{i:05d}.png') for d in paths]
            if any(im[1].shape != (height, width) for im in images):
                raise ValueError('image / report film mismatch')
            masks = [scenes[0].masks(cpu, frame, width, height, 15., args.cache)]
            masks.append(masks[0] if scenes[0].identity == scenes[1].identity else
                         scenes[1].masks(cpu, frame, width, height, 15., args.cache))
            row = compare(masks, images, display(guide[i]) if i in guide else None)
            results['frames'][i] = row
            for name, cases in row['geometry'].items():
                samples = row['display'][name]['matched']
                print(i, name, 'vegetation %', [round(100.*m['vegetation'], 1) for m in cases],
                      'fine', [round(m.get('fine', -1.), 2) for m in samples],
                      'hue', [round(m['hue_degrees'], 1) if m['hue_degrees'] is not None else None
                              for m in samples], flush=True)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(results, allow_nan=False, indent=2)+'\n', encoding="utf8")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--embree', type=Path, required=True, help='trusted BlenderCLR DLL directory')
    parser.add_argument('--cache', type=Path, help='reuse CPU masks by camera, light and actual mesh hashes')
    parser.add_argument('--before-scene', type=Path, help='archived original scene path')
    parser.add_argument('--after-scene', type=Path, help='archived candidate scene path')
    parser.add_argument('--frames', type=int, nargs='+')
    parser.add_argument('--guide', nargs=2, action='append', default=[], metavar=('FRAME', 'IMAGE'))
    parser.add_argument('--output', type=Path, required=True)
    check(parser.parse_args())
