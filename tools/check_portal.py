"""Measure portal proposals and check that incorrectly placed hints cannot hide light."""
import argparse
import json
from pathlib import Path
from shutil import copyfile
from subprocess import run
import numpy as np

from check_room import ROOT, Y, check, load_pfm, l2


def check_panel(exe, out):
    out.mkdir(exist_ok=True, parents=True)
    # Deliberately predict an opening under just part of a fully visible source.
    # The remaining area must keep support in both MIS directions.
    room = ROOT / "fixtures/room/room.json"
    header = json.loads(room.read_text(encoding="utf8"))
    header['portal'] = dict(center=[.06, 1, 1.86], half_size=[.19, .15], thickness=.04)
    decoy = out / "decoy.json"
    copyfile(room.with_suffix('.bin'), decoy.with_suffix('.bin'))
    decoy.write_text(json.dumps(header), encoding="utf8")
    report = {}
    for stage, scene, phases, size, count in (
            ('decoy', decoy, [0], 160, 8192),
            ('opening', ROOT/"fixtures/aperture/aperture.json", [0, .5, 1], 256, 4096)):
        for i, phase in enumerate(phases):
            key = f'{stage}-{i}'
            cases = {}
            images = {}
            for case, seed, args in (('uniform', 1, ['--uniform']),
                                     ('guided', 20001, []), ('four', 40001, ['--nee', '4'])):
                stem = out / f'{key}-{case}'
                run([exe, scene, '--width', str(size), '--samples', str(count),
                     '--batch', '8', '--depth', '18', '--validate', '--output', stem,
                     '--phase', str(phase), '--seed', str(seed), *args],
                    check=True, capture_output=True)
                m = json.loads(stem.with_suffix('.json').read_text(encoding="utf8"))
                check(m['portal'] == (case != 'uniform') and
                      m['primary_nee'] == (4 if case == 'four' else 1), 'proposal mismatch')
                cases[case] = dict(seed=seed, shadow_rays=m['shadow_rays'], paths=m['path_rays'])
                images[case] = load_pfm(stem.with_suffix('.pfm'))
            avg = sum(images.values())/3.
            mask = avg.max(axis=-1) < 1.
            ref = images['uniform']
            for name, rgb in images.items():
                v = rgb[mask]
                change = v.mean(axis=0)/ref[mask].mean(axis=0)-1.
                cases[name].update(mean_rgb=v.mean(axis=0).tolist(), rel_change=change.tolist(),
                                   luminance=float(np.mean(v@Y)), rel_l2=l2(rgb, ref, mask))
                check(abs(change).max() < .01, f'{key}/{name} average colour failed {change}')
            report[key] = dict(phase=phase, width=size, samples=count, depth=18,
                               pixels=int(mask.sum()), device=m['device'], cases=cases)
            print(key, {k: round(c['luminance'], 7) for k, c in cases.items()})
    (out/'comparison.json').write_text(json.dumps(report, indent=2)+'\n', encoding="utf8")


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe', type=Path)
    p.add_argument('out', type=Path)
    a = p.parse_args()
    check_panel(a.exe.resolve(), a.out.resolve())
