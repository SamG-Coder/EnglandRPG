"""Compare scene-linear Vulkan replays. No image processing or display transform.

A visibility age is measured independently from the filter's confidence. Follow
the renderer's barycentric motion into the *observed* preceding hit buffer. An
in-bounds foreground hit at least 2 cm closer marks a reveal at age zero.
Propagate each event on the same visible material until the next occlusion.
"""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

Y = np.array([.2126, .7152, .0722], dtype=np.float32)
LAMP = 0x20000
AGE_LIMIT = 8
LEAF_NORMALS = ("authored", "surface")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def leaf_profile(report, requested=None):
    """Identify all surface responses that can contribute to a camera path."""
    profile = {}
    if "opaque_response" in report:
        opaque = report["opaque_response"]
        require(isinstance(opaque, str) and opaque, "invalid opaque_response")
        profile["opaque_response"] = opaque
    if not (report.get("elder") or str(report.get("scene", "")).lower().endswith(".treegen")
            or "leaf" in report.get("parts", ())):
        return profile
    # Original films used the authored normals and pre-correction tangent map.
    normals = report.get("leaf_normals", "authored")
    response = report.get("leaf_response", "legacy")
    require(normals in LEAF_NORMALS, "unknown leaf_normals")
    require(isinstance(response, str) and response, "invalid leaf_response")
    require(requested is None or requested == normals, "requested leaf_normals differ from film")
    # An indirect path can reach bark even from a room or leaf primary.
    # Earlier recordings rejected the mapped slope at a fixed angle.
    bark = report.get("bark_response", "hard_cutoff")
    require(isinstance(bark, str) and bark, "invalid bark_response")
    return dict(**profile, leaf_normals=normals, leaf_response=response, bark_response=bark)


def match_leaves(a, b):
    left, right = leaf_profile(a), leaf_profile(b)
    for key in left.keys() | right.keys():
        require(left.get(key) == right.get(key), f"mismatched {key}")


def ratio(num, den):
    return float(num / den) if den else None


def rms(num, den):
    return float(np.sqrt(num / den)) if den else None


class Film:
    def __init__(self, path, mode):
        self.path = Path(path)
        self.report = r = json.loads((self.path / "report.json").read_text(encoding="utf8"))
        self.w, self.h = r['width'], r['height']
        self.frames = r['frames']
        require(r['version'] == 1 and r['mode'] == mode, f"{mode} needed at {path}")
        self.analysis = mode == "Analysis"
        if self.analysis:
            require(r['temporal'] and r['samples'] == 1, "expected live one-sample replay")
        else:
            require(r['samples'] >= 64 and not r['temporal'], "reference must be accumulated")

    def load(self, i):
        path = self.path / f'{i:05d}.bin'
        n = 4 if self.analysis else 1
        require(path.stat().st_size == (68 if self.analysis else 16)*self.h*self.w, str(path))
        a = np.memmap(path, '<f4', 'r', shape=(n, self.h, self.w, 4))
        require(np.isfinite(a[:min(n, 2)]).all() and (a[:min(n, 2)] >= 0.).all(),
                f"invalid linear film {path}")
        return a


def same_scene(left, right):
    """Identical part counts and cameras can still hide a moved object."""
    for key in ("scene", "elder"):
        a, b = left.get(key), right.get(key)
        require(a == b or (a and b and Path(a).resolve() == Path(b).resolve()),
                f"mismatched {key}")
    for key in ("portal", "lens"):
        require(left.get(key) == right.get(key), f"mismatched {key}")


def matched(a, b):
    match_leaves(a.report, b.report)
    same_scene(a.report, b.report)
    for key in ('width', 'height', 'depth', 'power', 'exposure', 'reinhard', 'parts', 'as'):
        if key == 'as':
            for field in ('triangles', 'vertices', 'blas_count'):
                require(a.report[key][field] == b.report[key][field], "geometry mismatch")
        else:
            require(a.report[key] == b.report[key], f"mismatched {key}")
    require(len(a.frames) == len(b.frames), 'length mismatch')
    for i, (x, z) in enumerate(zip(a.frames, b.frames)):
        for key in ('step', 'axes', 'light'):
            require(x[key] == z[key], f"different {key} at {i}")


def neighborhood(x):
    """Require four equal immediate neighbours. Coordinates wrap nowhere."""
    result = np.zeros_like(x, dtype=bool)
    q = x[1:-1, 1:-1]
    result[1:-1, 1:-1] = ((q == x[:-2, 1:-1]) & (q == x[2:, 1:-1]) &
                           (q == x[1:-1, :-2]) & (q == x[1:-1, 2:]))
    return result


class Visibility:
    def __init__(self, h, w):
        self.y, self.x = np.indices((h, w), dtype=np.int32)
        self.age = np.full((h, w), -1, dtype=np.int16)
        self.id = self.depth = None
        self.same = self.links = None

    def observe(self, a, cut):
        h, w = self.x.shape
        hit = a[2].view('<u4')
        tag = hit[..., 2].copy()
        depth = a[3, ..., 3].copy()
        expected = a[2, ..., 1]
        mv = np.ascontiguousarray(a[2, ..., 0]).view('<f2').reshape(h, w, 2).astype('f')
        require(np.isfinite(mv).all() and np.isfinite(depth).all()
                and np.isfinite(expected).all(), 'invalid motion or depth')
        age = np.full((h, w), -1, dtype=np.int16)
        self.same = np.zeros((h, w), dtype=bool)
        if self.id is not None and not cut:
            qx = self.x + np.rint(mv[..., 0]).astype(np.int32)
            qy = self.y + np.rint(mv[..., 1]).astype(np.int32)
            inside = (qx >= 0) & (qy >= 0) & (qx < w) & (qy < h) & (tag > 0)
            self.links = link = (qy.clip(0, h-1), qx.clip(0, w-1))
            prev = self.id[link]
            gap = expected - self.depth[link]
            self.same = inside & (prev == tag) & (np.abs(gap) <= .02+.01*expected)
            event = inside & (prev > 0) & (tag != prev) & (gap > .02)
            prior = self.age[link]
            follow = self.same & (prior >= 0) & (prior < AGE_LIMIT)
            age[follow] = prior[follow] + 1
            age[event] = 0
        self.id, self.depth, self.age = tag, depth, age

    def flicker(self, diff, previous, flat, last, denom):
        same = self.same & flat & last[self.links]
        return diff[same] - previous[self.links][same], denom[same]


class Metrics:
    def __init__(self, floor):
        self.floor = floor
        self.err = defaultdict(float)
        self.ages = {k: np.zeros((AGE_LIMIT+1, 6), dtype='d')
                     for k in ('all', 'shade', 'interior', 'source')}
        self.previous = None

    def sample(self, v, rgb, ref, target, crop, shade, flat, lamp, cut):
        """Accumulate matched support, including silhouettes in the main error."""
        delta = rgb - ref
        y = rgb @ Y
        diff = y - target
        square, truth = (delta*delta).sum(axis=2), (ref*ref).sum(axis=2)
        e = self.err
        out = {}
        for k, mask in [('frame', slice(None)), ('centre', crop), ('shade', shade),
                        ('interior', flat)]:
            x = square[mask].sum(dtype='d')
            p = truth[mask].sum(dtype='d')
            out[k] = rms(x, p)
            e[k+'_error'] += x
            e[k+'_mass'] += p
        denom = np.maximum(target, self.floor)
        absolute = np.abs(diff)
        e['shade_abs'] += absolute[shade].sum(dtype='d')
        e['shade_sum'] += diff[shade].sum(dtype='d')
        e['shade_y'] += denom[shade].sum(dtype='d')
        e['flat_abs'] += absolute[flat].sum(dtype='d')
        e['flat_y'] += denom[flat].sum(dtype='d')
        if self.previous is not None and not cut:
            flicker, divisor = v.flicker(diff, self.previous, flat, self.last, denom)
            e['flicker_abs'] += np.abs(flicker).sum(dtype='d')
            e['flicker_y'] += divisor.sum(dtype='d')
            e['flicker_sq'] += (flicker*flicker).sum(dtype='d')
            e['flicker_y2'] += (divisor*divisor).sum(dtype='d')
            e['flicker_n'] += flicker.size
            out['flicker'] = ratio(np.abs(flicker).sum(dtype='d'), divisor.sum(dtype='d'))
        self.previous = diff
        self.last = flat
        for k, mask in [('all', v.age >= 0), ('shade', (v.age >= 0) & shade),
                        ('interior', (v.age >= 0) & flat), ('source', (v.age >= 0) & lamp)]:
            idx = v.age[mask]
            for j, values in enumerate((None, target, y, absolute, denom, diff)):
                weights = values[mask] if values is not None else None
                self.ages[k][:, j] += np.bincount(idx, weights, minlength=AGE_LIMIT+1)
        return out

    def summary(self):
        e = self.err
        result = {k+'_rgb_l2': rms(e[k+'_error'], e[k+'_mass'])
                  for k in ('frame', 'centre', 'shade', 'interior')}
        result.update(shade_y_abs=ratio(e['shade_abs'], e['shade_y']),
                      shade_y_bias=ratio(e['shade_sum'], e['shade_y']),
                      interior_y_abs=ratio(e['flat_abs'], e['flat_y']),
                      flicker_abs=ratio(e['flicker_abs'], e['flicker_y']),
                      flicker_rms=rms(e['flicker_sq'], e['flicker_y2']),
                      flicker_pixels=int(e['flicker_n']))
        for k, table in self.ages.items():
            result['new_'+k] = [
                dict(age=i, pixels=int(n), reference=ratio(t, n), mean=ratio(y, n),
                     absolute=ratio(a, d), bias=ratio(delta, d))
                for i, (n, t, y, a, d, delta) in enumerate(table)]
        return result


class ReferencePair:
    """Pool independent raw films and estimate noise on the pooled support."""

    def __init__(self, live, first, second, spatial, floor):
        matched(live, second)
        self.refs = first, second
        self.floor = floor
        self.totals = defaultdict(lambda: np.zeros(6))
        self.previous = None
        self.flicker_abs = self.flicker_y = 0.
        for film in (first, second, spatial):
            if film is None:
                continue
            same_scene(live.report, film.report)
        if spatial:
            require(live.report['seed'] == spatial.report['seed'], 'different spatial seed')
        for key in ('primary_nee', 'bounce_nee', 'coverage', 'filter'):
            require(first.report.get(key) == second.report.get(key),
                    f'different reference {key}')
        ranges = []
        for film in (live, first, second):
            seed = film.report['seed']
            count = len(film.frames) if film.analysis else film.report['samples']
            require(type(seed) is int and type(count) is int and 0 <= seed < seed+count <= 2**32,
                    'invalid or wrapping path seed range')
            require(all(seed >= end or seed+count <= start for start, end in ranges),
                    'overlapping path seed ranges')
            ranges.append((seed, seed+count))
        self.n, self.m = (film.report['samples'] for film in self.refs)
        self.samples = self.n + self.m

    def load(self, i):
        a, b = (film.load(i)[0].astype(float) for film in self.refs)
        # For per-path variance V, Var(A-B) = V*(1/n+1/m). Scale to V/(n+m).
        residual = (a[..., :3] - b[..., :3]) * (np.sqrt(self.n*self.m) / self.samples)
        pooled = (self.n*a + self.m*b) / self.samples
        return pooled[..., :3], pooled[..., 3], residual

    def measure(self, v, ref, target, moment, residual, crop, shade, flat, cut):
        denom = np.maximum(target, self.floor)
        diff = residual @ Y
        absolute = np.abs(diff)
        se = np.sqrt(np.maximum(0., moment-target**2) / (self.samples-1))
        error, mass = (residual**2).sum(axis=2), (ref**2).sum(axis=2)
        for name, mask in [('centre', crop), ('shade', shade), ('interior', flat),
                           ('interior_age4', flat & (v.age == 4))]:
            d = denom[mask]
            self.totals[name] += (d.size, d.sum(), absolute[mask].sum(),
                                  se[mask].sum(), error[mask].sum(), mass[mask].sum())
        # The reference uses the same seed range at consecutive poses.
        if self.previous is not None and not cut:
            flicker, divisor = v.flicker(diff, self.previous, flat, self.last, denom)
            self.flicker_abs += np.abs(flicker).sum()
            self.flicker_y += divisor.sum()
        self.previous, self.last = diff, flat

    def summary(self):
        result = {name: dict(pixels=int(count), y_abs=ratio(delta, denom),
                             y_se=ratio(se, denom), rgb_l2=rms(error, mass))
                  for name, (count, denom, delta, se, error, mass) in self.totals.items()}
        result['interior']['flicker_abs'] = ratio(self.flicker_abs, self.flicker_y)
        return result


def compare(path, reference, spatial=None, floor=.01, also=None):
    a, b = Film(path, 'Analysis'), Film(reference, 'Reference')
    require(np.isfinite(floor) and floor > 0., "use a positive dark floor")
    matched(a, b)
    rs, ss = b.report['seed'], a.report['seed']
    if not also:
        require(rs >= ss+len(a.frames) or ss >= rs+b.report['samples'],
                'overlapping path seed ranges')
    ablation = None
    names = ['raw', 'reconstructed']
    if spatial:
        ablation = Film(spatial, 'Analysis')
        require(ablation.report.get('display') == 2, 'expected --display spatial')
        matched(a, ablation)
        names.append('spatial')
    pair = ReferencePair(a, b, Film(also, 'Reference'), ablation, floor) if also else None
    w, h = a.w, a.h
    crop = np.s_[h//4:3*h//4, w//4:3*w//4]
    v = Visibility(h, w)
    metrics = {name: Metrics(floor) for name in names}
    raw_hash = sha256()
    frames = []
    for i, frame in enumerate(a.frames):
        buf = a.load(i)
        if pair:
            ref, moment, residual = pair.load(i)
        else:
            ref = b.load(i)[0, ..., :3]
        now = [buf[0, ..., :3], buf[1, ..., :3]]
        raw_hash.update(buf[0])
        if spatial:
            comp = ablation.load(i)
            require(np.array_equal(buf[0], comp[0]) and np.array_equal(buf[2:].view('u4'),
                    comp[2:].view('u4')), f'ablation input differs at {i}')
            now.append(comp[1, ..., :3])
        cut = frame['step']['cut']
        v.observe(buf, cut)
        target = ref @ Y
        lamp = (v.id & LAMP) != 0
        shade = (ref.max(axis=-1) < 1.) & ~lamp & (v.id > 0)
        flat = shade & neighborhood(v.id) & neighborhood(shade)
        if pair:
            pair.measure(v, ref, target, moment, residual, crop, shade, flat, cut)
        output = {'i': i, 'reveal': int((v.age == 0).sum()),
                  'mean_confidence': float(buf[1, ..., 3].mean()),
                  'traced_pixels': int((v.id > 0).sum()), 'shade_pixels': int(shade.sum())}
        if 'Needle' in a.report['parts']:
            n = a.report['parts'].index('Needle') + 1
            rod = (v.id & 65535) == n
            output['needle_rows'] = int(rod.any(axis=1).sum())
            output['needle_pixels'] = int(rod.sum())
        for k, rgb in zip(names, now):
            output[k] = metrics[k].sample(v, rgb, ref, target, crop, shade, flat, lamp, cut)
        frames.append(output)
    info = {key: a.report[key] for key in ('device','driver_raw','width','height','scene',
                                          'samples','depth','seed','exposure','power')}
    info.update(leaf_profile(a.report))
    info.update(floor=floor, reference_samples=b.report['samples'], reference_seed=rs,
                raw_sha256=raw_hash.hexdigest(), frame_count=len(frames),
                results={name:m.summary() for name,m in metrics.items()}, frames=frames)
    if pair:
        info.update(reference_samples=pair.samples,
                    references=[dict(seed=f.report['seed'], samples=f.report['samples'])
                                for f in pair.refs],
                    reference_noise=pair.summary())
    return info


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('analysis', type=Path)
    p.add_argument('reference', type=Path)
    p.add_argument('--also', type=Path, help='pool a second independent reference and estimate noise')
    p.add_argument('--spatial', type=Path)
    p.add_argument('--floor', type=float, default=.01)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    data = compare(args.analysis, args.reference, args.spatial, args.floor, args.also)
    args.out.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n', encoding='utf8')
    for k, m in data['results'].items():
        print(k, {field: float(f'{m[field]:.5f}') if m[field] is not None else None
                  for field in ('frame_rgb_l2', 'centre_rgb_l2', 'shade_rgb_l2',
                                'shade_y_abs', 'shade_y_bias', 'interior_y_abs', 'flicker_abs')})
        print('at reveal+4', m['new_interior'][4])
    if args.also:
        print('pooled reference spp', data['reference_samples'])
        for name, stats in data['reference_noise'].items():
            print('reference noise', name, stats)


if __name__ == '__main__':
    main()
