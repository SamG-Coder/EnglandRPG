"""check_scene.py SCENE.json: the rules by which the program judges every corner
of a scene (validate_vertices in src/scene.rs), on the finished file. It says
which part breaks them, which the program does not."""

import json
import sys
from pathlib import Path

import numpy as np

SOME = 1_000_000


def wrong(v):
    """Which rows of a scene's corners the program would not take."""
    surface, share = v[:, 14], v[:, 15]
    mapped = surface >= 0.
    glass = (surface == -2.) | (mapped & (share > 1.))
    most = np.where(glass, 1e4, np.where(mapped, np.where(share > 0., 2.5, 2.), 1.))
    with np.errstate(invalid='ignore'):
        good = np.isfinite(v).all(1) & ((v[:, 4:7]**2).sum(1) > .5)
        good &= (v[:, 8:11] >= 0.).all(1) & ((v[:, 11] != 0.) | (v[:, 8:11].max(1) <= most))
        good &= (v[:, 7] >= 0.) & (v[:, 7] <= 1.) & (v[:, 3] >= 0.) & (v[:, 3] <= 1.)
        good &= np.where(glass, (share >= 1.) & (share <= 3.),
                         ((share >= 0.) & (share <= 1.)) | (mapped & (share >= -2.) & (share <= -1.)))
    return ~good


def main():
    path = Path(sys.argv[1])
    scene = json.loads(path.read_text(encoding='utf8'))
    n = scene['vertices']
    file = path.with_suffix('.bin')
    v = np.memmap(file, '<f4', 'r', shape=(n, 16))
    bad = np.concatenate([a+np.where(wrong(np.asarray(v[a:a+SOME])))[0] for a in range(0, n, SOME)])
    print('corners', n, 'refused', len(bad))
    if len(bad):
        faces = np.memmap(file, '<u4', 'r', offset=n*64, shape=(scene['triangles'], 3))
        end = 0
        for part in scene['parts']:
            start, end = end, end+part['triangles']
            much = int(np.isin(np.asarray(faces[start:end]), bad).any(1).sum())
            if much:
                print(' ', part['name'], much, 'triangles, for one', v[faces[start:end][np.isin(np.asarray(faces[start:end]), bad)][0]].round(3).tolist())
        sys.exit(1)


if __name__ == '__main__':
    main()
