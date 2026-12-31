"""Where the way goes on each leg of the journey, for the game:
assets/life/highlands-legs.json.

    python tools/highlands/carriage.py YORK.json DRUMOCHTER.json

The words and the numbers of the journey stand here. The lines and the heights
come from the land itself, those in York from its finished scene, and the finished
scene of the pass has the stones that the ponies go round."""
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import glen  # noqa: E402
import stretch  # noqa: E402

# Bootham, from the gate to where the road goes on into the fields: the middle of
# the street, and how far to the right of it the cart keeps, for people stand about
# in the middle and there are stalls on both sides.
BOOTHAM = [((-450.5, 19.5), 1.5), ((-461.0, 28.8), 2.4), ((-470.0, 36.6), 1.9), ((-480.0, 45.1), 1.1), ((-492.0, 55.6), 2.4), ((-508.0, 68.8), 1.0), ((-524.0, 82.2), .6),
           ((-536.0, 92.2), 1.6), ((-546.0, 100.6), 2.5), ((-553.0, 106.5), 2.4)]
# The last stretch on the loch: from the north before the rock into the bay beside
# it, where the boat comes round and lies along the shingle.
LOCH = [(80., 330.), (72., 296.), (63., 262.), (52., 228.), (38., 196.), (21., 166.), (5., 142.), (-9., 123.), (-16., 113.5), (-20.3, 108.3), (-21.4, 106.2), (-20.9, 104.5), (-19.6, 102.9), (-17.85, 100.7)]
ABOUT = ("The journey from York to Castle Urquhart and home again, leg by leg northward. 'line' is the way of the axle of the cart, of the pony or of the boat, in the "
         "metres of the place, and 'levels' how high the ground or the water lies at its two ends. 'days' and 'kilometres' lie between the leg before and this one. 'hours' "
         "are those of the clock when he sees it, on the way north and on the way home. Made by tools/highlands/carriage.py, so change it there. "
         "docs/history/highland-road.md has the sources; E is evidence, R reconstruction and C something we decided.")


PLACES = ("What the people of the journey need in the places through which it goes, beside those of the place itself: where they stand, their days and who they are, in the "
          "form of places.json and rounds.json. Whoever is away waits where nobody sees him until something happens. Made by tools/highlands/carriage.py, so change it there. "
          "The basis says E for evidence, R for reconstruction and C for something we decided.")
# Where the cart stands before it sets out: metres from the axle to the horse, and
# from the start of its line to that. Both as in src/viewer/living/horses/cart.rs.
HITCH, STANDS = 2.60, 3.4
# So far from the middle of a pony there is no stone, in metres.
ROOM = 1.15


def say(after, north=None, home=None):
    return {k: v for k, v in dict(after=after, north=north, home=home).items() if v}


def comes(what, north, home, odds, *who):
    return dict(what=what, after=[north, home], odds=odds, who=list(who))


def legs():
    simon, carter = 'simon-tait', dict(guide='simon-tait', horse='carrier', by='cart')
    return [
        dict(place='york', **carter, fare=36, days=0., kilometres=0., hours=[7.2, 14.6], pace=1.25,
             said=[say(14., 'Hold on to the rail, because there are more holes in Bootham than there are houses.', "That's York. You can smell the river from here already."),
                   say(62., "We'll be at Easingwold by tonight, if they let us through the forest.")],
             basis='C. R A carter with a cart of his own, for a common carrier with a fixed road is not proved before about 1420'),
        dict(place='galtres', **carter, fare=36, weather='overcast', days=.35, kilometres=18., hours=[14.2, 9.6], pace=1.15,
             said=[say(14., 'This is the forest of Galtres, so put your purse under your shirt and leave it there.', "We're back in Galtres. It's half a day from here, and then you can sleep in a bed again."),
                   say(54., "There was a knight who used to rob people along here, and the king's pardoned him for it."), say(118., "The road gets drier once we're past Thirsk, and so do we.")],
             events=[comes('toll', 57., 92., .34, 'road-forester'), comes('robbers', 72., 74., .22, 'road-robber-1', 'road-robber-2'), comes('wheel', 100., 40., .25)],
             basis='E Sir Thomas Ughtred was pardoned in October 1366 for robberies here. R a cart paid for its way through a forest. C the words'),
        dict(place='border', **carter, fare=36, weather='clearing', days=10., kilometres=225., hours=[10.4, 16.2], pace=1.25,
             said=[say(12., "That's the sea over there. Berwick's just behind the next hill.", "We're back in England now, and you'll notice it by the ale."),
                   say(56., "The warden's men will look under the cloth. They want bows and corn and armour, and English money."), say(122., "There's been no bridge at Berwick for as long as I can remember, so we'll wait for the ferry.")],
             events=[comes('search', 95., None, 1., 'road-watch-1', 'road-watch-2'), comes('wheel', None, 88., .25)],
             basis='E The order of January 1368 against taking coin, corn, bows and armour to Scotland, and the broken bridge. R the watch on the road'),
        dict(place='drumochter', guide='bethoc', horse='bethocs', his='garron', by='pony', fare=12, weather='fair', days=13., kilometres=265., hours=[11.8, 13.2], pace=1.05,
             said=[say(8., "The cart has to stay at Perth. There's nothing up here that a wheel could go on."), say(70., "There isn't a house now for two days, so drink something while there's water.", "It's warmer down there. You'll feel it as soon as we're off the hill.")],
             basis='R Carts went as far as Perth. E Parliament called the men of Atholl and Badenoch rebels in 1366. C the words'),
        dict(place='urquhart', guide='gillecrist', by='boat', fare=4, days=4., kilometres=122., hours=[13.6, 8.4], pace=1.5,
             said=[say(20., "The wind's behind us, so it won't take us more than half a day.", "Sit still in the middle, and don't lean over to look at anything."), say(190., "That's the castle. From down here you'd think that a hundred men lived in it.")],
             basis='R No record of a boat on the loch in that century has been found, but heavy goods came to a castle on the water by water'),
    ]


def halts(york, galtres, border):
    """Who is where, for those whom the clock leads. Simon goes round his cart and
    ties the load down as long as he waits before Bootham Bar."""
    def at(line, metres, ahead=0., left=0.):
        s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        p = lambda m: np.array([np.interp(m, s, line[:, k]) for k in (0, 1)])
        d = p(metres+.5)-p(metres-.5) if metres > .5 else p(1.)-p(0.)
        d /= np.linalg.norm(d)
        return p(metres)+d*ahead+np.array([-d[1], d[0]])*left, d
    spot = lambda q, f: [np.round(q, 2).tolist(), np.round(f, 2).tolist()]
    still = lambda name, to, basis: dict(id=name, basis=basis, legs=[{'from': 0., 'to': to}, {'from': 12., 'to': to}])
    whose = lambda who, day, home='road': dict(who=who, work=day, rest=day, lodges=home, pace=1.25)
    place = lambda name, q, f, does, basis, **more: dict(id=name, at=np.round(q, 2).tolist(), faces=np.round(f, 2).tolist(), does=does, basis=basis, **more)
    axle, d = at(york, STANDS-HITCH)
    left = np.array([-d[1], d[0]])
    side = [spot(axle-2.35*d, d), spot(axle-.9*d+1.45*left, -left), spot(axle+3.5*d+.95*left, -left), spot(axle+1.2*d+1.35*left, -left)]
    away = lambda who, q, f, basis: place(f'{who}-waits', q, f, 'away', basis)
    q = {k: at(np.asarray(v), m) for k, v, m in (('toll', galtres, 60.), ('wood', galtres, 78.), ('bar', border, 98.))}
    on = lambda k, ahead, left: q[k][0]+q[k][1]*ahead+np.array([-q[k][1][1], q[k][1][0]])*left
    east = lambda k: np.array([-q[k][1][1], q[k][1][0]])
    # The clearing beside the way from the village to York, in the measures of that scene.
    burns = dict(places=[place('road-heap', (-119.5, 138.), (-.95, .31), 'work', 'R, the heap of a collier in the wood')],
                 days=[still('burns', 'road-heap', 'R')], rounds=[whose('road-collier', 'burns')])
    return dict(way=burns, york=dict(places=[place('bootham-cart', *side[0], 'work', 'C, the cart of the carrier before Bootham Bar', every=6., then=side[1:]),
                                  ],
                          days=[dict(id='carrier', basis='C, he loads by day and sleeps in the next street', legs=[{'from': -1., 'to': 'bootham-cart'}, {'from': 13., 'to': 'bed'}])],
                          rounds=[whose('simon-tait', 'carrier', 'york-HOUSE')]),
                galtres=dict(places=[place('road-seat', on('toll', -20., 6.), -east('toll'), 'work', 'C'),
                                     place('road-toll', on('toll', 0., -4.6), east('toll'), 'watch', 'R, the forester at the road'),
                                     *(away(f'road-robber-{k}', on('wood', a, b), east('wood'), 'C, behind the oaks') for k, a, b in ((1, 2., -21.), (2, 8.0, -17.5)))],
                             days=[still('drives', 'road-seat', 'C'), still('toll', 'road-toll', 'R'), still('robs-1', 'road-robber-1-waits', 'C'), still('robs-2', 'road-robber-2-waits', 'C')],
                             rounds=[whose('road-forester', 'toll'), whose('simon-tait', 'drives'), whose('road-robber-1', 'robs-1'), whose('road-robber-2', 'robs-2')]),
                border=dict(places=[place('road-seat', on('bar', -30., 6.), -east('bar'), 'work', 'C'),
                                    place('road-bar', on('bar', -1.2, -2.3), east('bar'), 'watch', 'R, a watch on the road', others=[spot(on('bar', .4, -4.4), east('bar'))])],
                            days=[still('drives', 'road-seat', 'C'), still('searches', 'road-bar', 'R')],
                            rounds=[whose('road-watch-1', 'searches'), whose('simon-tait', 'drives'), whose('road-watch-2', 'searches')]),
                drumochter=dict(places=[place('road-seat', (3.4, -60.), (-1., 0.), 'work', 'C')],
                                days=[still('leads', 'road-seat', 'C')], rounds=[whose('bethoc', 'leads')]),
                urquhart=dict(places=[place('bay-boat', (-20.6, 98.4), (.69, .72), 'work', 'C, the boatman at his boat in the bay')],
                              days=[still('rows', 'bay-boat', 'C')], rounds=[whose('gillecrist', 'rows')]))


def goes_round(line, boxes, room=ROOM, turns=4000, enough=1., keeps=False):
    """The same way, bent softly aside wherever something stands too near to it.
    Both ends stay where they are. With 'keeps' it cuts no bend where nothing stands."""
    line = np.array(line, float)
    own = line.copy()
    def off(p):
        near = np.stack([np.clip(p[:, k, None], boxes[None, :, k], boxes[None, :, k+2]) for k in (0, 1)], -1)
        by = p[:, None]-near
        far = np.linalg.norm(by, axis=-1)
        i = far.argmin(1)
        k = np.arange(len(p))
        middle = .5*(boxes[i, :2]+boxes[i, 2:])
        way = np.where(far[k, i, None] > 1e-3, by[k, i], p-middle)
        return far[k, i], way/np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    for turn in range(turns):
        far, way = off(line)
        push = np.maximum(room+.05-far, 0.)[:, None]*way
        soft = line-own if keeps else line
        line[1:-1] += .5*push[1:-1]+.12*(.5*(soft[:-2]+soft[2:])-soft[1:-1])+.004*(own-line)[1:-1]
    dense = np.concatenate([np.linspace(a, b, 8, endpoint=False) for a, b in zip(line[:-1], line[1:])])
    least = off(dense)[0].min()
    print('  the nearest stone is', round(float(least), 2), 'm away, and the way goes', round(float(np.abs(line-own).max()), 2), 'm aside')
    # ride.py keeps them off the path, and a pony is .7 wide.
    assert least > enough
    return line


def main():
    york = json.loads(Path(sys.argv[1]).read_text(encoding="utf8"))['site']
    high = york.get('height_mm') or np.fromfile(Path(sys.argv[1]).with_suffix('.heights'), '<i2')
    high = np.asarray(high).reshape(york['shape'][::-1])
    low, pitch = np.array(york['lower']), york['pitch']
    in_york = lambda p: float(high[tuple(np.rint((np.asarray(p)-low)/pitch).astype(int)[::-1])])*.001
    out = []
    for leg in legs():
        name = leg['place']
        if name == 'york':
            line, height = np.array([p for p, _ in BOOTHAM])+[off*np.array([.65, .76]) for _, off in BOOTHAM], in_york
        elif name == 'urquhart':
            line, height = LOCH, lambda p: 0.
            land = glen.Glen()
            deep = [float(land.height(*np.array(p))) for p in LOCH]
            assert max(deep[:-5]) < -.8 and max(deep) < -.2, deep
        else:
            land = stretch.KINDS[name]()
            way = land.road()
            way.settle(land.height)
            on = np.linspace(stretch.START, stretch.END, 80 if leg['by'] == 'pony' else 24)
            line = np.stack([np.interp(on, way.points[:, 1], way.points[:, 0]), on], 1)
            if leg['by'] == 'pony':
                line = goes_round(line, np.array(json.loads(Path(sys.argv[2]).read_text(encoding="utf8"))['site']['barriers'], float))
            height = lambda p, land=land: float(land.height(*np.asarray(p)))
        line = np.round(np.asarray(line, float), 2)
        out.append(dict(leg, line=line.tolist(), levels=[round(height(line[0]), 3), round(height(line[-1]), 3)]))
        print(name, len(line), 'points', round(float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum()), 1), 'm', out[-1]['levels'])
    lines = {leg['place']: np.asarray(leg['line']) for leg in out}
    near = min(york_houses(), key=lambda it: np.hypot(it[1][0]-lines['york'][0, 0], it[1][1]-lines['york'][0, 1]))[0]
    where = halts(lines['york'], lines['galtres'], lines['border'])
    where['york']['rounds'][0]['lodges'] = near
    write('highlands-legs.json', dict(about=ABOUT, legs=out))
    write('road-places.json', dict(about=PLACES, at={name.capitalize(): it for name, it in where.items()}))


def york_houses():
    """The houses of York that have a doorstep, and where that is."""
    data = json.loads((ROOT/'assets'/'life'/'york-places.json').read_text(encoding='utf8'))
    return [(it['id'], it['bed'][0][0]) for it in data['houses'] if it.get('bed')]


def write(name, data):
    text = json.dumps(data, indent=1, ensure_ascii=False)
    # points on one line each
    number = r'(-?[\d.]+|null)'
    text = re.sub(rf'\[\s+{number},\s+{number}\s+\]', r'[\1, \2]', text)
    (ROOT/'assets'/'life'/name).write_text(text+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
