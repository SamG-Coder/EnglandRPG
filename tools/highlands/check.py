"""Whether one can walk to everything at Urquhart, and nowhere off the map.

    python tools/highlands/check.py out/highlands/urquhart/urquhart.json

It walks from the end of the road over the map of heights, as wide as the game
lets a man be, and says which places it did not reach."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import strone  # noqa: E402

RADIUS = .22
# where one has to come: a point, and how high its floor lies, if that says something
PLACES = {
    'gate passage': (0., 0., 13.0), 'guard room': (4.2, 3.6, 13.0), 'nether court': (14., -8., None), 'hall': (43., -9., 14.0), 'high table': (48.0, -5.6, 14.17), 'kitchen': (21., -18., 13.6),
    'chapel': (19., 7.4, 17.05), 'lodging': (5., -61.5, 12.75), 'upper court': (-6., -50., None), 'mound': (-36., -50., None), 'north walk': (26., 34.3, 20.89),
    'north walk, west end': (10.9, 19.2, 20.69), 'west walk': (-22.5, -25.0, 23.29), 'water gate': (4.6, -28.4, None), 'landing': (31., -40., None), 'smithy': (1.9, -40., None), 'stable': (-14., -68.2, None),
    'bay': (-21., 100.6, None), 'road': (-470., 385., None), 'south slope': (-150., -70., None), 'summer huts': (-412., 197., None), 'gate in the dyke': (-463., 386., None), 'stair at the water gate': (-.1, -27.2, None)}


def solid(site, z):
    """The points of the map on which nobody can stand."""
    lo, pitch = np.array(site['lower']), site['pitch']
    ny, nx = z.shape
    out = np.zeros((ny, nx), bool)
    for a, b, c, d in np.array(site['barriers']+site.get('deep', []), float):
        i0, j0 = np.ceil((np.array([a, b])-RADIUS-lo)/pitch).astype(int)
        i1, j1 = np.floor((np.array([c, d])+RADIUS-lo)/pitch).astype(int)
        out[max(j0, 0):j1+1, max(i0, 0):i1+1] = True
    return out


def main(path):
    site = json.loads(Path(path).read_text())['site']
    nx, ny = site['shape']
    z = np.array(site['height_mm'], float).reshape(ny, nx)/1000. if site.get('height_mm') else np.fromfile(Path(path).with_suffix('.heights'), '<i2').reshape(ny, nx)/1000.
    lo, pitch = np.array(site['lower']), site['pitch']
    free = ~solid(site, z)
    # He goes with dry feet: what can only be waded to counts as shut off.
    parts, _ = ndimage.label(free & (z > -.10))
    cell = lambda x, y: (int(round((y-lo[1])/pitch)), int(round((x-lo[0])/pitch)))

    def near(x, y, reach=6):
        j, i = cell(x, y)
        box = np.s_[max(j-reach, 0):j+reach+1, max(i-reach, 0):i+reach+1]
        jj, ii = np.where(free[box])
        if not len(jj):
            return None
        k = np.argmin(np.hypot(jj-min(j, reach), ii-min(i, reach)))
        return jj[k]+max(j-reach, 0), ii[k]+max(i-reach, 0)
    start = near(-440., 386.5)
    home = parts[start]
    walk = parts == home
    wrong = []
    spots = dict(PLACES)
    for name in strone.ENTER:
        spots[f'house of {name}'] = None
    for name, spot in spots.items():
        if spot is None:
            seat = next((s for s in site.get('seats', []) if s['id'].startswith(name.split()[-1])), None)
            spot = (*seat['feet'], seat['at'][2]-seat.get('high', 0.)) if seat else None
            if spot is None:
                wrong.append(f'{name}: no seat')
                continue
            spot = (*spot[:2], None)
        at = near(*spot[:2])
        if at is None or not walk[at]:
            wrong.append(f'{name}: not reached')
        elif spot[2] is not None and abs(z[at]-spot[2]) > .12:
            wrong.append(f'{name}: the floor lies at {z[at]:.2f}, not at {spot[2]:.2f}')
        else:
            print(f'ok  {name:24} {z[at]:6.2f}')
    for s in site.get('seats', []):
        at = near(*s['feet'], 3)
        if at is None or not walk[at]:
            wrong.append(f'seat {s["id"]}: nobody can come to it')
    # where the people of the place are at their hours
    life = HERE.parents[1]/'assets/life/highlands-places.json'
    if site['place'] == 'urquhart' and life.exists():
        data = json.loads(life.read_text(encoding='utf-8'))
        points = [(p['id'], at) for p in data['places'] for at in [p['at'], *(q[0] for q in p.get('others', []) + p.get('then', []))]]
        points += [(f'{h["id"]} {k}', q[0]) for h in data['houses'] for k in ('bed', 'table', 'yard') for q in h[k]]
        for name, spot in points:
            at = near(*spot, 2)
            if at is None or not walk[at]:
                wrong.append(f'place {name} at {spot}: nobody can stand there')
    print(f'{walk.sum()*pitch**2:.0f} m2 can be walked on, {(free & ~walk).sum()*pitch**2:.0f} m2 more are free and shut off')
    for row in wrong:
        print('NOT', row)
    return walk, z, wrong


if __name__ == '__main__':
    sys.exit(bool(main(sys.argv[1])[2]))
