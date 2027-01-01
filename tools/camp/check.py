"""Look over the village of the camp without drawing it: whether everybody finds room where
the story wants him, whether walls run through each other or over a lane, whether their
feet reach the earth, and whether the evening sun still falls on the two who fight.

    python tools/camp/check.py FOLDER/camp.json

It changes nothing, and it ends with 1 if something is wrong."""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE, ROOT = Path(__file__).parent, Path(__file__).parents[2]
sys.path[:0] = [str(HERE)]
import plain  # noqa: E402
import village  # noqa: E402
from village import DAY, sun  # noqa: E402

MOST = 12_000_000


def deep(a, b):
    """How far two polygons without hollows run into each other."""
    best = 9e9
    for p in (a, b):
        p = np.array(p)
        for d in np.roll(p, -1, 0)-p:
            n = np.array([-d[1], d[0]])/max(np.hypot(*d), 1e-9)
            u, v = np.array(a)@n, np.array(b)@n
            best = min(best, min(u.max(), v.max())-max(u.min(), v.min()))
    return best


def people():
    """Every place where the story or the days of the archers set somebody down."""
    out = dict(village.SPOTS)
    # It names the middle of the house there, and nobody stands in it.
    # and the well and the fire are solid themselves
    for name in ('last_house', 'well', 'fire'):
        out.pop(name)
    book = json.loads((ROOT/'assets'/'story'/'rounds.json').read_text(encoding='utf-8'))['camp']
    for place in book['places']:
        for k, at in enumerate([place['at'], *(q[0] for q in place.get('others', []))]):
            out[f'{place["id"]} {k+1}'] = at
    scene = json.loads((ROOT/'assets'/'story'/'scenes'/'camp.json').read_text(encoding='utf-8'))
    for k, stand in enumerate(scene['stands']):
        for who, (at, _) in stand['who'].items():
            out[f'scene {k+1} {who}'] = at
    for act in scene['acts']:
        for k, at in enumerate(act.get('to', ())):
            out[f'{act["id"]} {k+1}'] = at
    return out


def main(path):
    site = json.loads(Path(path).read_text(encoding='utf-8'))
    triangles, site = site['triangles'], site['site']
    wrong = []

    def ask(good, words):
        print('  ' if good else '! ', words)
        if not good:
            wrong.append(words)
    ask(triangles <= MOST, f'{triangles/1e6:.2f} million triangles')

    # The map on which he walks, with everything that is solid in the finished scene.
    lower, (nx, ny), pitch, clear = np.array(site['lower']), site['shape'], site['pitch'], site['clear']
    high = np.array(site['height_mm']).reshape(ny, nx).T/1000.
    fine = 4
    step = pitch/fine
    shut = np.zeros(((nx-1)*fine, (ny-1)*fine), bool)
    for a, b, c, d in np.array(site['barriers'], float):
        i, j = (np.array([[a, c], [b, d]])-lower[:, None])/step
        shut[max(int(np.floor(i[0]+.5)), 0):int(np.ceil(i[1]-.5)), max(int(np.floor(j[0]+.5)), 0):int(np.ceil(j[1]-.5))] = True
    free = ndimage.distance_transform_edt(~shut)*step
    name, _ = ndimage.label(free > clear-.02)
    cell = lambda at: tuple(((np.array(at[:2], float)-lower)/step).astype(int))
    home = name[cell((.4, -16.))]
    ask(home > 0, 'the street is open where the day begins')
    area = (name == home).sum()*step*step
    ask(area > 900., f'{area:.0f} square metres to go about in')
    spots = {**people(), 'lower gate': (-17.5, -43.7), 'upper gate': (36.45, 43.7), 'before the upper gate': (42., 45.2), 'church door': (24.6, 34.9), 'north lane': (-9.3, 33.6), 'west lane': (-12., 7.6),
             'back lane': (-16.4, -12.), 'church lane': (14.2, 26.), 'west plot': (-23., 10.9), 'north floor': (44.5, 51.5), 'south floor': (47.5, 37.5)}
    near = name == home
    far = ndimage.distance_transform_edt(~near)*step
    lost = {k: round(float(far[cell(at)]), 2) for k, at in spots.items() if far[cell(at)] > .32}
    ask(not lost, f'{len(spots)} places can be reached from the street'+(f', but not {lost}' if lost else ''))
    bad = [q['id'] for q in site['seats'] if far[cell(q['feet'])] > .45]
    ask(not bad, f'{len(site["seats"])} seats and beds have room before them'+(f', but not {bad}' if bad else ''))
    gaps = abs(np.diff(high, axis=0)).max(), abs(np.diff(high, axis=1)).max()
    ask(max(gaps) < .25, f'no step on the way is higher than {max(gaps)*100:.0f} cm')

    # the plan
    solids = village.solids()
    known = lambda a, b: a.split()[:2] == b.split()[:2] and 'ruin' in a or {a.split()[0], b.split()[0]} <= {'village', 'gate', 'upper', 'lower', 'tower'} or {a, b} == {'chancel', 'apse'}
    through = {f'{a} and {b}': round(deep(p, q), 2) for (a, p), (b, q) in itertools.combinations(solids.items(), 2) if not known(a, b) and deep(p, q) > (.40 if 'wall' in a and 'wall' in b else .22)}
    ask(not through, f'none of {len(solids)} walls and houses runs through another'+(f', but {through}' if through else ''))
    import strone
    over = []
    for lane, (half, line) in {**village.LANES, **village.PAVED}.items():
        line = np.array(line)
        t = np.linspace(0., len(line)-1., 400)
        p = np.stack([np.interp(t, np.arange(len(line)), line[:, k]) for k in (0, 1)], 1)
        for who, ring in solids.items():
            most = strone.signed(np.array(ring), *p.T).max()
            if most > -.55*half and not who.startswith('gate'):
                over.append(f'{who} on {lane} ({most:.2f})')
    ask(not over, 'every lane is open'+(f', but {over}' if over else ''))
    trees = [(q['species'], *q['root'][:2]) for q in site['plants'] if q['species'] not in ('brome', 'feather-grass', 'mallow', 'vine')]
    inside = [t for t in trees if abs(t[1]) < 95. and abs(t[2]) < 80. and any(strone.signed(np.array(ring), np.array([t[1]]), np.array([t[2]]))[0] > -.35 for ring in solids.values())]
    ask(not inside, f'none of {len(trees)} trees grows in a wall'+(f', but {inside}' if inside else ''))

    # the sun on the bout: what stands in its way, from a map of all heights
    land = plain.laid()
    for way in land.ways:
        way.settle(land.height)
    view = village.Sight(land.height)
    to = sun(DAY, 18.6)
    x, y = (v.ravel() for v in np.meshgrid(np.linspace(-3., 4., 29), np.linspace(-4., 7., 45), indexing='ij'))
    x, y = x+village.SPOTS['bout'][0]-.4, y
    lit = {}
    for at in (.1, 1.0, 1.7):
        lit[at] = view.lit(x, y, land.height(x, y)+at, to, 130.)
    ring = np.hypot(x-village.SPOTS['bout'][0], y-village.SPOTS['bout'][1]) < 1.6
    share = {at: round(float(v[ring].mean()), 2) for at, v in lit.items()}
    ask(share[1.0] > .5 and share[.1] > .25, f'the sun stands {np.degrees(np.arcsin(to[2])):.1f} degrees high at 18:36 and reaches so much of the place of the bout, by height: {share}')
    print('all is well' if not wrong else f'{len(wrong)} things are wrong')
    return len(wrong) > 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
