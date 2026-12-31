"""Fixed receivers under an off-camera shutter and source, using native replays.

See docs/engineering/motion/lightchange/README.md. All comparisons take place
in linear radiance. Reference repeats cover the unique poses once per seed.
"""

from argparse import ArgumentParser
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np

from check_motion import Film, Y, require
from check_room import opaque_response

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "fixtures/slit/slit.json"
SCENE_DATA = json.loads(SCENE.read_text(encoding="utf8"))
WIDTH, HEIGHT, FOV = 192, 128, 52.
EYES = [[-.20, 1.84, 1.95], [.30, 1.70, 1.95]]
FLOOR = .01
CAP = 12
SPP = 4096
REF_SEEDS = (10000, 30000)
DIRECT_SEED = 50000
LIVE_SEEDS = (1, 1001, 2001)
# Phase names and the first frame of each. Power settings are multiplicative.
HOLDS = {"opened": (16, 28), "closed": (28, 40), "after_open": (51, 64),
         "after_close": (75, 88), "quarter": (88, 96), "double": (96, 104),
         "off": (104, 112), "on": (112, 120), "cut": (120, 128),
         "west": (143, 160), "east": (175, 192)}
SWEEPS = {"opening": (40, 52), "closing": (64, 76),
          "to_west": (128, 144), "to_east": (160, 176)}
DIRECT = (0, 45, 51, 120, 143)


def route():
    for i in range(192):
        eye = EYES[int(i >= 120)]
        angle = (float(16 <= i < 28) if i < 40 else
                 min(1., (i-39)/12, max(0., (75-i)/12)))
        light = 1. if i < 128 else max(0., (143-i)/16, min(1., (i-159)/16))
        gain = [1., .25, 2., 0., 1.][min(4, max(0, (i-80)//8))]
        # The scene normally reduces power by 14% over the emitter translation.
        # Cancel this so that only the source position changes after the cut.
        gain *= .86/(1.-.14*light)
        yield dict(time=dict(rigid=angle, light=light), eye=eye,
                   aim=[eye[0], eye[1]-.13, 3.1], fov=FOV, gain=gain, cut=i == 120)


def slow_route():
    """Repeat the eastward sweep at 1/6th the rate. Score shared poses only."""
    for i in range(136):
        light = float(np.clip((i-15)/96, 0., 1.))
        yield dict(STEPS[143], time=dict(rigid=0., light=light), gain=.86/(1.-.14*light))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def unit(x):
    return x/np.linalg.norm(x)


def axes(step):
    eye = np.asarray(step['eye'])
    f = unit(np.asarray(step['aim']) - eye)
    r = unit(np.cross(f, [0, 0, 1]))
    k = np.tan(np.deg2rad(step['fov']*.5))
    return np.array([eye, f, r*k, np.cross(r, f)*k*HEIGHT/WIDTH])


def panel(step, scene):
    light = np.array(scene['light'])
    track = scene['track']
    t = step['time']['light']
    light[0] += np.array(track['light_delta'])*t
    light[3] *= (1.+t*(track['power_end']-1.))*step['gain']
    return light


def points(basis, x, y, z):
    eye, f, r, u = basis
    d = f + x[:, None]*r - y[:, None]*u
    return eye + d*((z-eye[2])/d[:, 2:3])


def shape_check(scene):
    """Derive slab extents and bound the continuous sweep from exported vertices."""
    buf = SCENE.with_suffix('.bin').read_bytes()
    vertices = np.frombuffer(buf, '<f4', scene['vertices']*16).reshape(-1, 16)
    tris = np.frombuffer(buf, '<u4', offset=vertices.nbytes).reshape(-1, 3)
    parts = {}
    offset = 0
    for p in scene['parts']:
        n = p['triangles']
        parts[p['name']] = vertices[tris[offset:offset+n].ravel()].astype(float)
        offset += n
    require(offset == len(tris), 'incomplete geometry')
    soffit = parts['Soffit']
    require(np.allclose(soffit[:, 2], 3.1) and np.allclose(soffit[:, 7], 0.)
            and np.allclose(soffit[:, 8:11], soffit[0, 8:11]), 'expected flat Lambert receiver')
    moving = {x['name']:x['motion'] for x in scene['parts'] if 'motion' in x}
    require(set(moving) == {'Shutter', 'Slider'} and moving['Slider']['degrees'] == 0,
            'changed moving parts')
    hinge = moving['Shutter']
    require(hinge['axis'] == [0, 0, 1] and hinge['translation'] == [0, 0, 0]
            and hinge['degrees'] == 84.,
            'expected vertical hinge')
    pivot = np.array(hinge['pivot'])
    leaf = parts['Shutter'][:, :3] - pivot
    low, high = leaf.min(axis=0), leaf.max(axis=0)
    require(np.all((leaf == low) | (leaf == high))
            and len(np.unique(leaf, axis=0)) == 8, "expected rectangular shutter")
    # The upper y plane of either pinhole frustum diverges monotonically
    # with z. Bound every moving vertex until the height of the soffit.
    x, y = np.array([[-1, -1, 1, 1], [-1, 1, -1, 1]])
    corners = np.vstack([points(axes(s), x, y, 3.1) for s in (STEPS[0], STEPS[120])])
    ymax = corners[:, 1].max()
    radius = np.linalg.norm(leaf[:, :2], axis=1).max()
    slider = moving['Slider']['translation']
    margins = dict(shutter_y=pivot[1]-radius-ymax,
                   slider_z=min(v[2] for v in EYES)-parts['Slider'][:, 2].max()-max(0, slider[2]),
                   emitter_y=parts['Emitter'][:, 1].min()-ymax
                   + min(0, scene['track']['light_delta'][1]))
    require(min(margins.values()) > .1, 'moving object may enter view')
    # Every ray from the observed ceiling area to either panel pose or any
    # interpolated pose stays in this convex hull. Use X and Y intervals and a
    # lower bound on Z to exclude all other obstacles from direct quadrature.
    delta = scene['track']['light_delta']
    lamps = parts['Emitter'][:, :3]
    lamps = np.vstack((lamps, lamps+delta))
    require(np.ptp(lamps[:, 1]) < 1e-6 and lamps[0, 1] > ymax,
            'expected vertical panel behind shutter')
    hull = np.vstack((corners, lamps))
    ymin = hull[:, 1].min()
    for name, part in parts.items():
        if name in ('Shutter', 'Emitter', 'Soffit'):
            continue
        q = part[:, :3]
        if name == 'Slider':
            q = np.vstack((q, q+slider))
        if np.any((q.min(axis=0) > hull.max(axis=0)) | (q.max(axis=0) < hull.min(axis=0))):
            continue
        t = (q[:, 1].max()-ymin)/(lamps[0, 1]-ymin)
        require(q[:, 2].max() < 3.1+t*(lamps[:, 2].min()-3.1),
                f"unaccounted direct occluder {name}")
    return margins, (low, high, pivot, hinge['degrees'], soffit[0, 8:11])


def samples(w, h):
    return np.stack(np.meshgrid((2*np.arange(w)+1)/w-1, (2*np.arange(h)+1)/h-1),
                    axis=0).reshape(2, -1)


def quadrature(scene, shape, step, grid):
    """Area integral for the primary, diffuse direct term, without the renderer.

    In this apparatus only the shutter can intersect a segment from the tested
    ceiling area to the source. Transform each segment to shutter-local space
    and intersect the three slab intervals. Distances are in metres.
    """
    low, high, pivot, degrees, rho = shape
    a = np.deg2rad(degrees*step['time']['rigid'])
    c, s = np.cos(a), np.sin(a)
    center, u, v, le = panel(step, scene)
    x, y = samples(grid, grid)
    lamps = center + x[:, None]*u + y[:, None]*v
    area = 4*np.linalg.norm(np.cross(u, v))
    total = []
    for p in points(axes(step), *samples(12, 8), 3.1):
        dx, dy, dz = (lamps-p).T
        r4 = np.square(dx*dx + dy*dy + dz*dz)
        px, py, pz = p-pivot
        origin = (px*c+py*s, -px*s+py*c, pz)
        delta = (dx*c+dy*s, -dx*s+dy*c, dz)
        first, last = 0., 1.
        for k in range(3):
            near = (low[k]-origin[k])/delta[k]
            far = (high[k]-origin[k])/delta[k]
            first = np.maximum(first, np.minimum(near, far))
            last = np.minimum(last, np.maximum(near, far))
        total.append(np.mean(np.where(first <= last, 0., -dz*dy/r4)))
    return float(rho*le @ Y) * area*np.mean(total)/np.pi


STEPS = list(route())
STATES = []
for step in STEPS:
    # The cut itself should affect only history, but include its exact entry.
    if step not in STATES:
        STATES.append(step)


def render(exe, path, poses, seed, mode, depth, nee=1):
    script = path.with_suffix('.json')
    script.write_text(json.dumps(poses, indent=2)+'\n', encoding='utf8')
    flags = (['--temporal', '--nee', str(nee)] if mode == 'analysis'
             else ['--samples', str(SPP), '--batch', '8', '--uniform'])
    subprocess.run([exe, SCENE, '--width', str(WIDTH), '--height', str(HEIGHT),
                    '--depth', str(depth), '--seed', str(seed), '--validate',
                    '--record', mode, '--route', script, '--sequence', path, *flags],
                   check=True)


def read(path, poses, seed, depth, nee=None):
    film = Film(path, 'Analysis' if nee else 'Reference')
    r = film.report
    require((film.w, film.h, len(film.frames)) == (WIDTH, HEIGHT, len(poses)), 'shape mismatch')
    require(r['seed'] == seed and r['depth'] == depth and r['power'] == 1
            and r['validation'] and r['samples'] == (1 if nee else SPP)
            and r['exposure'] == 0 and not r['reinhard'] and not r['filter']
            and r.get('display', 0) == 0 and not r.get('portal', False)
            and r.get('primary_nee', 1) == (nee or 1), 'settings mismatch')
    for frame, step in zip(film.frames, poses):
        require(np.allclose(np.array(frame['axes'])[:, :3], axes(step), atol=1e-6)
                and np.allclose(np.array(frame['light'])[:, :3], panel(step, SCENE_DATA), atol=1e-6)
                and frame['step']['cut'] == step['cut']
                and np.isclose(frame['step']['time']['rigid'], step['time']['rigid']),
                'camera, light, shutter or cut mismatch')
    return film


def stream_means(film):
    return np.stack([film.load(i)[0, ..., :3] @ Y for i in range(len(film.frames))])


def references(path, shape):
    refs = [read(path/f'ref{seed}', STATES, seed, CAP) for seed in REF_SEEDS]
    instant = [STEPS[i] for i in DIRECT]
    probe = read(path/'direct', instant, DIRECT_SEED, 1)
    opaque_response(probe.report, *(f.report for f in refs))
    values = [stream_means(f) for f in refs]
    direct = stream_means(probe)
    tests = []
    for i, step, y in zip(DIRECT, instant, direct):
        coarse = quadrature(SCENE_DATA, shape, step, 96)
        fine = quadrature(SCENE_DATA, shape, step, 192)
        tests.append(dict(i=i, coarse=coarse, fine=fine, native=float(y.mean()),
                          relative=float((y.mean()-fine)/fine)))
    a, b = values
    mean, noise = (a+b)*.5, np.abs(a-b)*.5
    scale = np.maximum(mean, FLOOR).mean((1, 2), dtype='d')
    gap = (a-b).mean((1, 2), dtype='d')/scale
    # Matching random paths in each reference stream isolate source power.
    # The independent streams use disjoint seed ranges.
    for film in values:
        unit_frame = film[STATES.index(STEPS[0])]
        for i in (88, 96, 104):
            at_step = film[STATES.index(STEPS[i])]
            require(np.allclose(at_step, unit_frame*STEPS[i]['gain'], rtol=1e-5, atol=0.),
                    'source power check failed')
    return mean, noise, tests, float(abs(gap).max()), probe.report


def quarter_band(error, level):
    """Amplitude of the four-pixel period along each axis inside 8×8 tiles.

    This diagnostic follows a visual inspection. It has no acceptance threshold.
    Remove the local linear trend so a slowly varying shadow contributes less.
    """
    x = np.arange(8)-3.5
    trend = np.column_stack((np.ones(8), x))
    detrend = np.eye(8)-trend@np.linalg.pinv(trend)
    dft = np.exp(-.5j*np.pi*x) @ detrend / 8.
    tiles = error.reshape(HEIGHT//8, 8, WIDTH//8, 8).transpose(0, 2, 1, 3)
    return [float(np.sqrt(np.mean(np.abs(tiles.mean(axis) @ dft)**2))/level)
            for axis in (2, 3)]


def measure(film, reference, noise, steps, raw_hash):
    rows = []
    previous = None
    soffit = film.report['parts'].index('Soffit')+1
    for i, step in enumerate(steps):
        a = film.load(i)
        raw_hash.update(a[0])
        ids = a[2].view('<u4')[..., 2]
        require((ids == soffit).all(), f"unexpected primary at {i}")
        if step not in STATES:
            previous = None
            continue
        index = STATES.index(step)
        target = reference[index]
        raw = a[0, ..., :3] @ Y
        y = a[1, ..., :3] @ Y
        age = a[1, ..., 3]
        if step['gain'] == 0.:
            display = np.memmap(film.path/f'{i:05d}.bin', 'u1', 'r', offset=64*WIDTH*HEIGHT,
                                shape=(HEIGHT, WIDTH, 4))
            require(not (a[:2, ..., :3] != 0.).any() and not target.any(),
                    f"nonzero black at {i}")
            require(not display[..., :3].any(), f"nonzero display black at {i}")
        if step['cut']:
            require(np.all(age == 1), 'cut retained history')
        denom = np.maximum(target, FLOOR)
        scale = np.mean(denom, dtype='d')
        err = y-target

        def norm(x):
            return float(np.mean(x, dtype='d')/scale)

        moving = previous is not None and not step['cut']
        delta = err-previous if moving else None
        fx, fy = quarter_band(err, target.mean()) if target.any() else (None, None)
        previous = err
        rows.append(dict(
            i=i, seed=film.report['seed'], reference_index=index,
            angle=step['time']['rigid']*84., light=step['time']['light'], gain=step['gain'],
            target=float(target.mean()), raw=float(raw.mean()), reconstructed=float(y.mean()),
            noise=norm(noise[index]), bias=norm(err), mae=norm(abs(err)),
            raw_bias=norm(raw-target), raw_mae=norm(abs(raw-target)),
            pixel_p95=float(np.quantile(abs(err)/denom, .95)),
            quarter_x=fx, quarter_y=fy,
            flicker=norm(abs(delta)) if moving else None, age=float(age.mean())))
    return rows


def settle(values):
    """Earliest offset at which all remaining frames of the hold pass."""
    failed = [i for i, x in enumerate(values) if abs(x) >= .1]
    n = failed[-1]+1 if failed else 0
    return n if n < len(values) else None


def diagnostics(runs, slow=False):
    measures, sweeps = {}, {}
    holds = {'slow_east': (111, 136)} if slow else HOLDS
    ramps = {'to_east_slow': (16, 112)} if slow else SWEEPS
    for name, (start, end) in holds.items():
        section = [[r for r in run if start <= r['i'] < end] for run in runs]
        require(all(len(run) == end-start for run in section), 'missing hold reference')
        worst_bias = [max(abs(r['bias']) for r in col) for col in zip(*section)]
        worst_mae = [max(r['mae'] for r in col) for col in zip(*section)]
        measures[name] = dict(
            start=start, samples_per_frame=HEIGHT*WIDTH, target=section[0][0]['target'],
            estimated_ref_mae=section[0][0]['noise'],
            bias_settle=settle(worst_bias), mae_settle=settle(worst_mae),
            bias_0=worst_bias[0], bias_4=worst_bias[4], bias_last=worst_bias[-1],
            mae_0=worst_mae[0], mae_4=worst_mae[4], mae_last=worst_mae[-1],
            signed_4=[run[4]['bias'] for run in section],
            history_at_step=[run[0]['age'] for run in section])
    for name, (start, end) in ramps.items():
        x = [r for run in runs for r in run if start <= r['i'] < end]
        require(len(x) == len(runs)*(16 if slow else end-start), 'missing ramp reference')
        sweeps[name] = dict(start=start, frames=end-start,
                            measured_per_run=len(x)//len(runs),
                            mean_bias=float(np.mean([r['bias'] for r in x])),
                            max_abs_bias=max(abs(r['bias']) for r in x),
                            mean_mae=float(np.mean([r['mae'] for r in x])),
                            mean_flicker=None if slow else float(np.mean([r['flicker'] for r in x])))
    band = None
    if not slow:
        frames = [0, 16, 28, 75, 112, 120, *range(128, 144), *range(160, 176)]
        band = {key:float(np.sqrt(np.mean([run[i][key]**2 for run in runs for i in frames])))
                for key in ('quarter_x', 'quarter_y')}
    return measures, sweeps, band


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new directory, or a previous run for reanalysis")
    parser.add_argument("--exe", type=Path, help="record a new trial")
    parser.add_argument("--references", type=Path, help="reuse validated high-sample streams")
    parser.add_argument("--nee", type=int, choices=(1, 2, 4, 8), default=1)
    parser.add_argument("--slow", action="store_true", help="repeat the eastbound light sweep over 96 steps")
    parser.add_argument("--strict", action="store_true", help="require all provisional recovery checks")
    args = parser.parse_args()
    steps = list(slow_route()) if args.slow else STEPS
    path = args.out
    ref = args.references or path
    margins, shape = shape_check(SCENE_DATA)
    hashes = [digest(f) for f in (SCENE, SCENE.with_suffix('.bin'))]
    if args.exe:
        path.mkdir(parents=True, exist_ok=False)
        build = dict(sha256=digest(args.exe), scene_sha256=hashes)
        (path/'build.json').write_text(json.dumps(build, indent=2)+'\n', encoding='utf8')
        if not args.references:
            for seed in REF_SEEDS:
                render(args.exe, path/f'ref{seed}', STATES, seed, 'reference', CAP)
            render(args.exe, path/'direct', [STEPS[i] for i in DIRECT],
                   DIRECT_SEED, 'reference', 1)
        for seed in LIVE_SEEDS:
            render(args.exe, path/f'live{seed}', steps, seed, 'analysis', CAP, args.nee)
        require(digest(args.exe) == build['sha256'], 'build changed during replay')
    build, ref_build = [json.loads((p/'build.json').read_text(encoding="utf8")) for p in (path, ref)]
    require(build['scene_sha256'] == ref_build['scene_sha256'] == hashes, 'scene changed')
    target, uncertainty, direct, reference_gap, control = references(ref, shape)
    runs = []
    raw_hash = sha256()
    for seed in LIVE_SEEDS:
        film = read(path/f'live{seed}', steps, seed, CAP, args.nee)
        opaque_response(film.report, control)
        runs.append(measure(film, target, uncertainty, steps, raw_hash))
    with (path/'timeline.csv').open('w', newline='', encoding='utf8') as fp:
        output = csv.DictWriter(fp, fieldnames=list(runs[0][0]), lineterminator='\n')
        output.writeheader()
        for run in runs:
            output.writerows(run)
    holds, sweeps, band = diagnostics(runs, args.slow)
    checks = dict(direct=all(abs(d['relative']) < .02 for d in direct),
                  mean=all(r['bias_settle'] is not None and r['bias_settle'] <= 4
                           for r in holds.values()),
                  absolute=all(r['mae_settle'] is not None and r['mae_settle'] <= 4
                               for r in holds.values()))
    summary = dict(device=film.report['device'], driver=film.report['driver_raw'],
                   build=build, reference_exe=ref_build['sha256'], live_seeds=LIVE_SEEDS,
                   raw_sha256=raw_hash.hexdigest(),
                   depth=CAP, resolution=[WIDTH, HEIGHT], frames=len(steps), nee=args.nee,
                   reference_spp=SPP, reference_seeds=REF_SEEDS, unique_states=len(STATES),
                   max_reference_mean_gap=reference_gap,
                   direct_seed=DIRECT_SEED, dark_floor=FLOOR, swept_margins_m=margins,
                   direct=direct, holds=holds, sweeps=sweeps, band=band, checks=checks)
    if "opaque_response" in control:
        summary["opaque_response"] = control["opaque_response"]
    (path/'summary.json').write_text(json.dumps(summary, indent=2, allow_nan=False)+'\n',
                                     encoding='utf8')
    for name, r in holds.items():
        print(f"{name:12} bias +4 {r['bias_4']:6.2%}    MAE +4 {r['mae_4']:6.2%}    "
              f"settled {r['bias_settle']} / {r['mae_settle']}")
    print(checks)
    if args.strict and not all(checks.values()):
        raise SystemExit("Review the failing light-change checks")


if __name__ == '__main__':
    main()
