"""The roads that a carrier goes with his cart, for the game:
assets/life/routes.json.

    python tools/way/routes.py VILLAGE.json LANE.json WAY.json YORK.json

The days, the hours, the price and the words stand here. The lines come from
the road itself: the cart goes where wheels have worn the way before
(path.STRANDS), and in the open street it keeps to the left. The finished
scenes say what stands beside it."""
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import path  # noqa: E402
import way  # noqa: E402

ABOUT = ("The roads that a carrier goes with his cart, and when. A route has legs, each from one halt to the next, and after the last one he is where he began. A leg goes through several "
         "places. 'stretches' is the way of the horse in each of them, in the metres of that place. Two neighbours have the lock between them alike, so one goes on where the other one is "
         "left. He is ready at the hour 'ready' and leaves at 'leaves', counted in hours of the clock from sunrise or from sunset. With 'early' he goes as soon as somebody sits beside him. "
         "'days' are those of the week. On a day of rest nobody drives. 'rests' are the hours that the horse stands at the least. 'fare' is in pence for one leg, 'pace' in metres a second. "
         "'said' is what he says after so many metres. Made by tools/way/routes.py, so change it there. The basis says E for evidence, R for reconstruction and C for something we decided.")

# The street before Monk Bar and the road at the west end of the village: the
# middle of it from the place where he stands. Each in the metres of its place.
STREET = [(27.0, 36.6), (31.0, 41.0), (39.0, 49.0), (48.0, 58.0), (62.0, 71.2)]
VILLAGE = [(-136.0, 91.0), (-150.0, 92.0), (-160.0, 93.2), (-170.0, 95.9), (-180.0, 100.2), (-187.0, 106.4)]
# So far to the left of the middle he keeps there. The road of the village is
# hardly wider than his cart.
LEFT = dict(village=.5, york=1.6)
# How far beyond the locks each place shows the cart, in metres along the road
# (way.ROAD): the village as far as its lane is there, and York down to the first bend.
BEYOND = dict(village=way.station((-277.0, 50.4)+way.VILLAGE[:2]), york=way.station((229.0, 197.4)+way.YORK[:2]))
# Where the wall at each end of the way leaves off.
ENDS = 16.0, way.ROAD.metres[-1]-18.0
# Metres between two points of a line, and the room that the cart needs to each side.
STEP, ROOM = 3.0, 1.05


def worn(s):
    """How far to the left of the middle most wheels go."""
    share, off = np.full(len(s), 1e-3), np.zeros(len(s))
    main = [path.STRANDS[0], *[k for k in path.STRANDS[1:] if k.gauge and abs(k.rows[len(k.rows)//2, 1]) < 2.1 and k.rows[0, 0] > way.BRIDGE]]
    for k in main:
        used = k.used(s)
        share, off = share+used, off+used*k.off(s)
    return off/share


def soft(v, wide=6.0):
    """The same without what is shorter than so many metres."""
    x = np.arange(-3*wide, 3*wide+1)
    k = np.exp(-(x/wide)**2)
    return np.convolve(np.pad(v, int(3*wide), 'edge'), k/k.sum(), 'valid')


def beside(line, off):
    d = np.gradient(line, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return line+np.stack([-d[:, 1], d[:, 0]], 1)*np.reshape(off, (-1, 1))


def road(home):
    """The whole way from the one halt to the other in the metres of the way
    scene, a metre apart, and how many metres along way.ROAD each point is."""
    s = np.arange(0., way.ROAD.metres[-1]+.5)
    before, behind = way.spline(np.array(VILLAGE)+way.VILLAGE[:2]), way.spline(np.array(STREET)[::-1]+way.YORK[:2])
    line = np.concatenate([before, way.ROAD.at(s)[0], behind])
    along = np.concatenate([np.arange(-len(before), 0.), s, s[-1]+1.+np.arange(len(behind))])
    # In the lane there is room for one cart only.
    lane = [np.interp(along, [-9., 14.], [1., 0.]), np.interp(along, [s[-1]-30., s[-1]-6.], [0., 1.])]
    side = sum(share*LEFT[name] for share, name in zip(lane, ('village', 'york')))
    off = (-side if home else side)+worn(along)*(1.-lane[0]-lane[1])
    keep = np.concatenate([[True], np.linalg.norm(np.diff(line, axis=0), axis=1) > .3])
    line, along, off = line[keep], along[keep], soft(off[keep])
    line = beside(np.stack([soft(line[:, k], 3.) for k in (0, 1)], 1), off)
    return (line[::-1], along[::-1]) if home else (line, along)


def stretch(line, along, low, high, shift):
    """The part of it between two marks, with corners a few metres apart."""
    on = (along >= low) & (along <= high)
    p = line[on]
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    t = np.linspace(0., s[-1], int(round(s[-1]/STEP))+1)
    return np.round(np.stack([np.interp(t, s, p[:, k]) for k in (0, 1)], 1)-shift[:2], 2)


def least(line, *boxes):
    """How far the nearest thing is from the line, and where."""
    b = np.array([it for file in boxes for it in file], float)
    p = np.concatenate([np.linspace(u, v, 8, endpoint=False) for u, v in zip(line[:-1], line[1:])])
    near = np.stack([np.clip(p[:, k, None], b[None, :, k], b[None, :, k+2]) for k in (0, 1)], -1)
    far = np.linalg.norm(p[:, None]-near, axis=-1).min(1)
    return float(far.min()), np.round(p[far.argmin()], 1)


def say(after, line):
    return dict(after=after, line=line)


def write(name, data):
    text = json.dumps(data, ensure_ascii=False, indent=1)
    text = re.sub(r'\[\s+(-?[\d.]+),\s+(-?[\d.]+)\s+\]', r'[\1, \2]', text)
    # Some points of a line in each row.
    def rows(it):
        all = re.findall(r'\[[^\]]*\]', it[0])
        return ',\n        '.join(', '.join(all[i:i+8]) for i in range(0, len(all), 8))+'\n       '
    text = re.sub(r'(?:\[-?[\d.]+, -?[\d.]+\],?\s+)+', rows, text)
    (ROOT/'assets/life'/name).write_text(text+'\n', encoding='utf-8', newline='\n')


def main():
    village, lane, whole, york = (json.loads(Path(name).read_text()) for name in sys.argv[1:5])
    walls = dict(wharram=(village['site']['barriers'], lane['barriers']), way=(whole['site']['barriers'],), york=(york['site']['barriers'],))
    parts = [('wharram', -1e9, BEYOND['village'], way.VILLAGE), ('way', *ENDS, np.zeros(3)), ('york', BEYOND['york'], 1e9, way.YORK)]
    legs = []
    for home, about in enumerate((
            dict(to='York', ready=['sunrise', 1.5], leaves=['sunrise', 2.5], early=True,
                 said=[say(20., 'That was the last roof. Now we have the wind for company.'), say(560., 'Mind your hat under the bank. It is all downhill to the water from here.'),
                       say(1062., 'The Derwent. They still talk about the battle there, and that was three hundred years ago.'), say(1400., 'There is Monk Bar. I stop outside, the carts within stand in each other\'s way.')]),
            dict(to='Wharram', ready=['sunset', -4.0], leaves=['sunset', -3.0], early=True,
                 said=[say(24., 'Home, then. He knows the way better than I do.'), say(700., 'Halfway. You may shut your eyes if you like, I have got mine open.'),
                       say(1420., 'Smell that? Somebody has got a fire going. We are nearly there.')]))):
        line, along = road(bool(home))
        stretches = []
        for name, low, high, shift in parts[::-1] if home else parts:
            p = stretch(line, along, low, high, shift)
            far, at = least(p, *walls[name])
            print(about['to'], name, len(p), 'points,', round(float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())), 'm, the nearest thing is', round(far, 2), 'm away at', at)
            assert far > ROOM, 'the cart does not get through'
            stretches.append(dict(place=name, line=p.tolist()))
        legs.append(dict(to=about.pop('to'), **about, stretches=stretches))
    route = dict(id='york', driver='john-carter', horses=['bay', 'brown', 'grey'], wears=['halter', 'bridle'], days=['Tuesday', 'Thursday', 'Saturday'], rests=.5, fare=1, pace=1.5, legs=legs,
                 basis='C. R the fare, after 1¾d. a head for a day in 1319 (docs/history/highland-road.md). C John Carter has the only good cart of the village (assets/story/residents.json), '
                       'and his days and his words are ours')
    write('routes.json', dict(about=ABOUT, routes=[route]))


if __name__ == '__main__':
    main()
