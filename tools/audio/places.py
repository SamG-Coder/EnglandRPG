"""Where one hears what in each place, and at which hours: writes assets/audio/places/*.json.

python tools/audio/places.py

Towers, streets, quays, woods and the river come from the numbers from which
the places are made. The recordings are in the same folder, see takes.json.
R: the hours follow the prayers of the church and a curfew; how many strokes
each bell has and how far one hears it are C.
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).parents[2]
sys.path[:0] = [str(ROOT/'tools/way'), str(ROOT/'tools/city')]
import plan  # noqa: E402
import stamford  # noqa: E402
import town  # noqa: E402
import way  # noqa: E402

RATE = 48
TAKES = json.loads(Path(__file__).with_name('takes.json').read_text(encoding='utf8'))['places']['sources']
# prime, terce, sext, none, vespers, compline and matins, with their strokes
PRAYERS = [[6, 9], [9, 5], [12, 5], [15, 5], [18, 9], [20, 5], [0, 7]]
# a parish rings for its mass, at noon and for vespers, and the curfew
PARISH = [[7, 12], [12.05, 6], [18.1, 9], [21, 20]]


def line(points, step, high=0.):
    """Points along a line, not more than step metres apart."""
    p = np.array(points, float)[:, :2]
    s = np.r_[0., np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    t = np.linspace(0., s[-1], max(2, int(s[-1]/step)+1))
    return [[round(float(np.interp(q, s, p[:, k])), 1) for k in (0, 1)]+[high] for q in t]


# the gable of Santa María, see tools/camp/village.py
CAMP_BELL = [19.5, 32., 8.5]


def call(file, **row):
    return dict(file=file, takes=[[max(0, a)*RATE, b*RATE] for a, b in TAKES[file]['takes_ms']], **row)


def town_night(level):
    return dict(file='night', level=level, hours=[20.5, 5.5], rain=0., gusts=.2)


# in the middle of the Minster, and in the inn
ORGAN = [(-262., -53.), (-206., -53.)]
INN = [-70.6, -109.6, 2.2]


def york():
    # A street can stand there in several pieces.
    street = {}
    for name, _, _, piece in town.STREETS:
        street.setdefault(name, []).append(piece)
    great = [p for q in plan.streets()[:2] for p in line(q, 15., 1.5)]
    for name in ('Petergate', 'Coney Street', 'Ousegate', 'Micklegate', 'Walmgate', 'Fossgate'):
        for piece in street.get(name, ()):
            great += line(piece, 15., 1.5)
    market = line([(-203., -323.), (-242., -359.)], 9., 1.5)
    towers = [[*at, high] for _, at, _, _, _, high in town.CHURCHES if high]
    trees = [[*at, 16.] for _, at, *_ in town.CHURCHES]
    return dict(
        beds=[
            dict(file='street', level=.34, hours=[5.5, 20.5], rain=.45),
            town_night(.42),
            dict(file='market', level=1.05, near=15., hours=[6.5, 18.5], rain=.35, **{'from': market}),
            dict(file='market', level=.85, near=12., hours=[6.5, 18.], rain=.35, **{'from': [p for piece in street['Pavement'] for p in line(piece, 12., 1.5)]}),
            dict(file='river', level=.85, near=16., **{'from': line(town.OUSE, 40., town.OUSE_WATER)}),
            dict(file='river', level=.50, near=14., **{'from': line(town.FOSS, 40., town.POOL_WATER)}),
            # An organ at terce and at vespers, and a dance in the inn.
            *(dict(file='minster', level=1.3, near=16., hours=hours, **{'from': line(ORGAN, 15., 4.)}) for hours in ([9.05, 9.9], [18.05, 19.])),
            dict(file='alehouse', level=.70, near=3., hours=[15., 22.5], **{'from': [INN]}),
            dict(file='alehouse-dance', level=.95, near=2.4, hours=[19., 22.], **{'from': [INN]}),
        ],
        calls=[
            call('minster-bell', level=1.5, every=[4.4, 4.4], metres=[45, 2200], tolls=PRAYERS, **{'from': [[*plan.MINSTER, 48.]]}),
            call('parish-bell', level=1.2, every=[2.1, 2.1], metres=[25, 900], tolls=PARISH, **{'from': towers}),
            call('crows', level=.55, every=[25, 120], metres=[25, 190], hours=[5.5, 19.5], rain=.3, gusts=.2, **{'from': trees}),
            call('cock', level=.62, every=[35, 170], metres=[35, 130], hours=[3.5, 9.]),
            call('dog', level=.60, every=[60, 260], metres=[30, 150]),
            call('cart', level=.75, every=[60, 230], metres=[18, 75], hours=[6., 19.], rain=.5, **{'from': great}),
        ])


def ways():
    p, m = way.ROAD.points, way.ROAD.metres
    part = lambda a, b: p[(m >= a) & (m <= b)]
    ground = -42.
    wood = line(part(way.WOODS-130., way.WOODS+130.), 30., ground+6.)
    homes = line(part(way.STREET-60., way.STREET+60.), 30., ground+2.)
    chapel = [[-268., 129., ground+7.]]
    return dict(
        beds=[
            dict(file='fields', level=.52, hours=[4.5, 20.5], rain=.15, gusts=.45),
            town_night(.50),
            dict(file='wood', level=1., near=45., hours=[4., 20.5], rain=.25, gusts=.35, **{'from': wood}),
            dict(file='river', level=1.15, near=13., **{'from': line(way.RIVER, 25., ground-2.)}),
        ],
        calls=[
            call('parish-bell', level=1.1, every=[2.1, 2.1], metres=[25, 900], tolls=PARISH, **{'from': chapel}),
            call('crows', level=.60, every=[30, 150], metres=[30, 200], hours=[5.5, 19.5], rain=.3, gusts=.3),
            call('cock', level=.55, every=[40, 200], metres=[35, 260], hours=[3.5, 9.], **{'from': homes}),
            call('dog', level=.55, every=[80, 300], metres=[30, 260], **{'from': homes}),
        ])


def village():
    houses = [[13., 22., 2.], [-10., -22., 2.], [9., -55., 2.], [-14., 55., 2.], [-54., 125., 3.]]
    return dict(
        beds=[
            dict(file='fields', level=.46, hours=[4.5, 20.5], rain=.15, gusts=.45),
            town_night(.50),
            dict(file='alehouse', level=.55, near=2.6, hours=[16., 22.5], **{'from': [[-6., -24.5, 1.4]]}),
            dict(file='alehouse-dance', level=.8, near=2.2, hours=[19.5, 21.5], **{'from': [[-6., -24.5, 1.4]]}),
        ],
        calls=[
            call('parish-bell', level=1.15, every=[2.1, 2.1], metres=[25, 900], tolls=PARISH, **{'from': [[-45.7, -218.6, 6.]]}),
            call('crows', level=.55, every=[30, 140], metres=[30, 200], hours=[5.5, 19.5], rain=.3, gusts=.3),
            call('cock', level=.62, every=[35, 170], metres=[25, 220], hours=[3.5, 9.], **{'from': houses}),
            call('dog', level=.58, every=[70, 280], metres=[25, 220], **{'from': houses}),
        ])


def camp():
    fire, square = [1.3, -13.3, 1.2], [1.5, 0., 1.4]
    roofs = [[-16., -24., 3.], [18., 2., 3.], [-12., 26., 3.], [16., 24., 3.]]
    return dict(
        beds=[
            # Wind over the dry fields, and men who talk by the fire and where they are paid.
            dict(file='fields', level=.50, hours=[4.5, 20.5], rain=.15, gusts=.55),
            town_night(.50),
            dict(file='alehouse', level=.34, near=3.2, hours=[16., 22.], **{'from': [fire]}),
            dict(file='market', level=.30, near=5., hours=[16., 20.2], rain=.3, **{'from': [square]}),
        ],
        calls=[
            call('parish-bell', level=.95, every=[2.3, 2.3], metres=[25, 900], tolls=[[6, 9], [12.05, 6], [19., 9], [21, 12]], **{'from': [CAMP_BELL]}),
            call('crows', level=.50, every=[35, 150], metres=[40, 220], hours=[5., 19.5], rain=.3, gusts=.3),
            call('cock', level=.60, every=[25, 110], metres=[25, 200], hours=[3.5, 9.], **{'from': roofs}),
            call('dog', level=.52, every=[60, 220], metres=[35, 240], **{'from': roofs}),
        ])


def country():
    return dict(
        beds=[dict(file='fields', level=.52, hours=[4.5, 20.5], rain=.15, gusts=.5), town_night(.50)],
        calls=[call('crows', level=.55, every=[30, 150], metres=[30, 220], hours=[5.5, 19.5], rain=.3, gusts=.3)])


def main():
    out = ROOT/'assets/audio/places'
    for name, plan_ in (('york', york()), ('way', ways()), ('village', village()), ('camp', camp()), ('country', country())):
        (out/f'{name}.json').write_text(json.dumps(plan_, separators=(',', ':'))+'\n', encoding='utf8', newline='\n')
        print(name, len(plan_['beds']), 'steady', len(plan_['calls']), 'single')


if __name__ == '__main__':
    main()
