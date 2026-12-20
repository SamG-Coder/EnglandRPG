"""Rebuild the moving-water witness and print PowerShell capture/check commands.

    python -B tools/studio/pond_motion.py --output out/pond/test01

Use a fresh directory per run. The eleven preceding views deliberately advance
the native jitter and RNG sequence. The final camera holds as the waves travel.
This script does not launch the renderer.
"""
import argparse
import json
from pathlib import Path

# Eye, aim and horizontal field of view. Preserve the original survey samples.
VIEWS = (
    ((2.59085, 10.28782, .62872), (-5.4201, 4.31565, 1.0261), 78),
    ((6.88, 6.42, .013693333), (3.1802988, 7.914777, -.26533255), 80.),
    ((.82, 9.7, .7494443), (-2.2064528, 7.1605043, 1.3751822), 80.),
    ((-3.95, 9.66, 1.0273954), (-6.7745504, 12.48455, .8180515), 80.),
    ((-5.57, 9.7, 1.1727825), (-7.684514, 13.083929, .8937566), 80.),
    ((-2.31, -42.1, -2.0688128), (-2.0431662, -45.9159, -3.2382996), 80.),
    ((-1.6, -53.7, -3.768992), (2.339373, -54.253643, -4.1871057), 80.),
    ((-79.55, -225.6, -5.3434806), (-78.010826, -229.22609, -6.0380735), 80.),
    ((-56.45, -233.6, -11.491276), (-55.353493, -229.77602, -11.073162), 80.),
    ((-53.0885, -222.3965, -11.499999), (-49.22715, -223.43115, -11.639597), 80.),
    ((-66.92, -290.9, -13.040777), (-65.1374, -294.39853, -13.804013), 80.),
    ((-64.80000305175781, -300.79998779296875, -13.920000076293945),
     (-61.325329303741455, -299.2159585952759, -15.110586285591125), 73.),
)
START, STOP = 1056, 1204
MOVIE = range(START, STOP)
ANALYSIS = (1056, 1090, *range(1137, 1154), 1166, 1203)
REFERENCE = (1056, 1090, *range(1149, 1154), 1166, 1203)


def route():
    return [dict(eye=eye, aim=aim, fov=fov, time=dict(wind=15.+k/60.), cut=k == 0)
            for i, (eye, aim, fov) in enumerate(VIEWS)
            for k in range(96 if i < len(VIEWS)-1 else STOP-START)]


def quote(path):
    return "'"+str(path).replace("'", "''")+"'"


def prepare(args):
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    steps = route()
    film, samples = out/'water.json', out/'water-samples.json'
    for path, records in ((film, steps), (samples, [steps[k] for k in REFERENCE])):
        path.write_text(json.dumps(records, allow_nan=False)+'\n', encoding='utf8')
    base = (f'& {quote(args.exe)} {quote(args.scene)} --plantings {quote(args.plantings)}'
            ' --depth 8 --nee 2 --bounce-nee 1 --coverage 0 --leaf-normals surface'
            ' --filmic --exposure 0.95')
    live = base+' --seed 1 --samples 1 --warmup 16 --temporal --route '+quote(film)
    for mode, keys, flags in (('movie', MOVIE, '--width 1600 --height 900 --dlss quality --sky-coverage 8'),
                              ('analysis', ANALYSIS, '--width 1067 --height 600')):
        print(live, flags, '--record', mode, '--keyframes', quote(','.join(map(str, keys))),
              '--sequence', quote(out/mode))
    for seed in (9820, 10500):
        ref = out/f'truth-{seed}'
        print(base, '--width 1600 --height 900 --samples 256 --batch 8 --record reference --seed',
              seed, '--route', quote(samples), '--sequence', quote(ref))
        print('python -B tools/studio/check_pond_motion.py --movie', quote(out/'movie'),
              '--analysis', quote(out/'analysis'), '--truth', quote(ref),
              '--output', quote(out/f'check-{seed}.json'))
    print('python -B tools/studio/check_pond_sampling.py --report', quote(out/'movie'/'report.json'))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, default=Path('out/pond/test01'))
    cli.add_argument('--exe', type=Path, default=Path('target/release/englandrpg.exe'))
    cli.add_argument('--scene', type=Path, default=Path('out/holding_world/village30.json'))
    cli.add_argument('--plantings', type=Path, default=Path('out/forest/forest15000.json'))
    prepare(cli.parse_args())
