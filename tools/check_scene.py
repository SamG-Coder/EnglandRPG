"""check_scene.py SCENE.json: the rules by which the program judges every corner
of a scene (validate_vertices in src/scene.rs), on the finished file. It says
which part breaks them, which the program does not. It also counts corners,
faces and copies against the limits in src/site.rs."""

import json
import re
import sys
from pathlib import Path

import numpy as np

SOME = 1_000_000


def wrong(v, maps=None, fill=False):
    """Which rows of a scene's corners the program would not take.

    maps are the addresses of its maps, which are not looked at without them,
    and fill says whether the scene has a light that fills the shadows.
    """
    surface, share, light = v[:, 14], v[:, 15], v[:, 11]
    mapped, clear = surface >= 0., surface == -2.
    glass = clear | (mapped & (share > 1.))
    most = np.where(glass, 1e4, np.where(mapped, np.where(share > 0., 2.5, 2.), 1.))
    with np.errstate(invalid='ignore'):
        good = np.isfinite(v).all(1) & ((v[:, 4:7]**2).sum(1) > .5)
        good &= (v[:, 8:11] >= 0.).all(1) & ((v[:, 11] != 0.) | (v[:, 8:11].max(1) <= most))
        good &= (v[:, 7] >= 0.) & (v[:, 7] <= 1.) & (v[:, 3] >= 0.) & (v[:, 3] <= 1.)
        good &= np.where(glass, (share >= 1.) & (share <= 3.),
                         ((share >= 0.) & (share <= 1.)) | (mapped & (share >= -2.) & (share <= -1.)))
        good &= (light == 0.) | (light == 1.) | (fill & (light == 2.))
        good &= ~glass | (light == 0.)
        # Water says there how fast it runs, and how deep.
        good &= ~clear | ((v[:, 3] == 0.) & (v[:, 7] == 0.))
        if maps is not None:
            good &= (surface == -1.) | clear | np.isin(surface, maps)
    return ~good


def limits():
    """What src/site.rs lets a place have."""
    text = (Path(__file__).parents[1]/'src/site.rs').read_text(encoding='utf8')
    return {name: int(re.search(rf'const {name}: usize = ([0-9_]+);', text)[1])
            for name in ('VERTEX_BUDGET', 'TRIANGLE_BUDGET', 'INSTANCE_LIMIT', 'PLANT_LIMIT')}


def pieces():
    """How many different ones a place may have, when a crowd and what else
    comes with the game have taken their share (PARTS in src/scene.rs)."""
    text = (Path(__file__).parents[1]/'src/scene.rs').read_text(encoding='utf8')
    return int(re.search(r'const PARTS: usize = ([0-9_]+);', text)[1])-4100


def tree(path):
    """Corners and faces of a planted tree close by."""
    with open(path, 'rb') as f:
        size = int.from_bytes(f.read(8)[4:], 'little')
        parts = json.loads(f.read(size))['levels'][0]['parts']
    return sum(p['n'] for p in parts), sum(p['i'] for p in parts)//3


def amounts(path, desc):
    """What a place has of whatever is limited, by the name of the limit."""
    site = desc.get('site') or {}
    plants, patches = site.get('plants', []), site.get('patches', {})
    trees = [tree(path.parent/'trees'/f'{name}.treegen') for name in {p['species'] for p in plants}]
    patches = patches.values() if isinstance(patches, dict) else [p[1] for p in patches]
    return {
        'VERTEX_BUDGET': desc['vertices']+sum(t[0] for t in trees),
        'TRIANGLE_BUDGET': desc['triangles']+sum(t[1] for t in trees),
        'INSTANCE_LIMIT': len(desc['parts'])+sum(map(len, patches)),
        'PLANT_LIMIT': len(plants),
        'PARTS': len(desc['parts']),
    }


def main():
    path = Path(sys.argv[1])
    scene = json.loads(path.read_text(encoding='utf8'))
    n = scene['vertices']
    file = path.with_suffix('.bin')
    v = np.memmap(file, '<f4', 'r', shape=(n, 16))
    listed, maps = path.with_suffix('.surfaces.json'), None
    if listed.exists():
        listed = json.loads(listed.read_text(encoding='utf8'))['maps']
        maps = np.array([it['address'] for it in listed.values()], 'f4')
    fill = scene.get('fill') is not None
    bad = np.concatenate([a+np.where(wrong(np.asarray(v[a:a+SOME]), maps, fill))[0] for a in range(0, n, SOME)])
    print('corners', n, 'refused', len(bad))
    over, has = False, amounts(path, scene)
    for name, most in {**limits(), 'PARTS': pieces()}.items():
        have = has[name]
        over |= have > most
        print(f'{name.lower():16} {have:>11,} of {most:>11,}', 'TOO MANY' if have > most else '')
    if len(bad):
        faces = np.memmap(file, '<u4', 'r', offset=n*64, shape=(scene['triangles'], 3))
        end = 0
        for part in scene['parts']:
            start, end = end, end+part['triangles']
            much = int(np.isin(np.asarray(faces[start:end]), bad).any(1).sum())
            if much:
                print(' ', part['name'], much, 'triangles, for one', v[faces[start:end][np.isin(np.asarray(faces[start:end]), bad)][0]].round(3).tolist())
    if len(bad) or over:
        sys.exit(1)


if __name__ == '__main__':
    main()
