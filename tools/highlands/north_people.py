"""Who lives and works beside the road north, for the game: people in
assets/life/road-people.json, their houses, places and days in
assets/life/road-places.json, and what they sell in assets/life/road-stock.json.

    python tools/highlands/north_people.py FOLDER

FOLDER is that of north_scene.py. The beds and seats come from the finished scenes,
all other places from the land."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import carriage  # noqa: E402
import north  # noqa: E402
import people  # noqa: E402

LIFE = people.LIFE
# where each stop lies, and the name of its house
AT = {'cross': 'wear', 'ferry': 'tweed', 'carter': 'tay', 'hut': 'mounth'}

PEOPLE = [
    ('road-hostess', 'Agnes atte Cros', 'the woman at the cross', 'f', 43, 'the hill before Durham', 'brews, and lets a bed', 'a new roof before the snow',
     'Whoever comes up the hill from the south is tired, and whoever comes down is drunk.', 'fast, with her hands full',
     'C. R People on the road slept in houses where ale was sold. E the bishop\'s road came over this hill, and the cross on it stood there before 1346'),
    ('road-hind', 'Wilkin Rudd', 'the lad at the cross', 'm', 22, 'the hill before Durham', 'sees to the horses', 'to ride one of them once',
     'Which horse has been ridden too hard.', 'to the horses first', 'C'),
    ('road-ferryman', 'Robert Paxton', 'the ferryman', 'm', 51, 'the Tweed, above Berwick', 'takes carts over the river', 'the king and the bishop to agree about his fares',
     'How high the water stood in every flood since the plague.', 'over the noise of the water, even indoors', 'C. E King and bishop quarrelled over the fares of the ferry at Berwick'),
    ('road-ferrywife', 'Alice Paxton', "the ferryman's wife", 'f', 45, 'the Tweed, above Berwick', 'salts fish, and lets a bed', 'her sons back from the war',
     'What the Scots pay for salt, and what the English pay for salmon.', 'evenly, and counts while she does it', 'C'),
    ('road-boy', 'Colum', "Bethoc's boy", 'm', 16, 'Moulin, above Dunkeld', 'feeds the ponies', 'to go over the Mounth himself this year',
     'The name of every pony and what it did last winter.', 'before anybody has asked', 'C'),
    ('road-hutman', 'Gilleoin', 'the keeper of the hut', 'm', 62, 'the head of the Garry', 'keeps a fire for whoever is on the pass', 'somebody to talk to',
     'Where the path lies under the snow.', 'slowly, for he has had nobody to talk to since Sunday', 'C. R houses for travellers stood on the passes of the north, most of them kept by monks'),
]
# their days: hours of the sun as in rounds.json, and where they go. 'in' is the bench by the fire.
DAYS = {
    'road-hostess': ('cross', [(-.6, 'cross-door'), (1.6, 'table'), (3., 'cross-yard'), (6., 'table'), (7.4, 'cross-door'), (10.6, 'table'), (14.4, 'bed')]),
    'road-hind': ('cross', [(-.8, 'cross-pen'), (2., 'table'), (3.2, 'cross-pen'), (6.2, 'table'), (7.2, 'cross-yard'), (9.6, 'cross-pen'), (11.8, 'table'), (13.8, 'bed')]),
    'road-ferryman': ('ferry', [(-.4, 'ferry-water'), (5.8, 'table'), (6.8, 'ferry-water'), (11.4, 'table'), (13.6, 'bed')]),
    'road-ferrywife': ('ferry', [(-.2, 'ferry-door'), (1.8, 'table'), (3., 'ferry-pen'), (5.4, 'table'), (7.6, 'ferry-door'), (10.8, 'table'), (13.8, 'bed')]),
    'bethoc': ('carter', [(-.6, 'carter-pen'), (2., 'carter-door'), (5.8, 'table'), (7., 'carter-pen'), (10.8, 'table'), (13.6, 'bed')]),
    'road-boy': ('carter', [(-.9, 'carter-pen'), (1.8, 'table'), (2.8, 'carter-yard'), (6., 'table'), (7., 'carter-pen'), (11., 'table'), (13.2, 'bed')]),
    'road-hutman': ('hut', [(.6, 'hut-door'), (2.6, 'table'), (4., 'hut-pen'), (6., 'table'), (8., 'hut-door'), (9.8, 'table'), (13., 'bed')]),
}
WEEK = people.WEEK


class Land:
    """Points of a piece by the metres of the road and by the axes of its houses."""

    def __init__(self, folder, place):
        self.place = place
        self.land = north.North(north.NAMES.index(place))
        self.zero = np.array(json.loads((folder/place/'zero.json').read_text()))
        self.scene = people.Scene(folder/place/f'{place}.json', self.land)

    def flat(self, p):
        return people.Scene.flat(np.asarray(p, float)-self.zero[:2])

    def beside(self, s, off, look):
        """So far along the road and to the right of it. look is a way along and to the right."""
        a, b = self.land.beside_road(s, 0.), self.land.beside_road(s, 1.)
        right = b-a
        ahead = np.array([-right[1], right[0]])
        way = look[0]*ahead+look[1]*right
        return [self.flat(self.land.beside_road(s, off)), people.Scene.flat(way/np.hypot(*way))]

    def by(self, stop, u, v, look):
        at, d, *_ = self.land.steads[[q.name for q in north.STOPS].index(stop)]
        side = np.array([-d[1], d[0]])
        way = look[0]*d+look[1]*side
        return [self.flat(at+u*d+v*side), people.Scene.flat(way/np.hypot(*way))]


def house(land, name):
    """A house with its beds and seats, and what lies before its door."""
    stop = next(q for q in north.STOPS if q.name == name)
    long, front = stop.long, -.5*stop.deep
    door = (-.13 if stop.kind == 'croft' else -.17)*long
    seats = land.scene.seats
    beds = [s for s in (f'{name}-bed-2', f'{name}-bed-1') if s in seats]
    stools = [s for s in (f'{name}-bench-1', f'{name}-stool-1', f'{name}-bench-2', f'{name}-stool-2', f'{name}-stool-3') if s in seats]
    yard = [land.by(name, door+a, front-b, way) for a, b, way in ((1.2, 2.0, (-.3, 1.)), (-1.0, 2.6, (.4, 1.)), (2.8, 2.6, (-1., .3)))]
    spot = lambda what, at, does, basis, **more: dict(id=f'{name}-{what}', at=at[0], faces=at[1], does=does, basis=basis, **more)
    places = [spot('door', land.by(name, door+.9, front-1.0, (0., -1.)), 'rest', 'C, before the door'),
              spot('yard', land.by(name, .1*long, front-2.2, (.8, .4)), 'work', 'C'),
              spot('pen', land.by(name, .5*long+3.0, front+.2, (.2, 1.)), 'work', 'C, where the horses stand')]
    row = dict(id=name, bed=land.scene.seat(*beds), table=land.scene.seat(*stools), yard=yard, basis='C, a house beside the road. R that people slept in such ones')
    return row, places


def at(folder):
    """The houses, places and days of each piece."""
    out = {}
    for place in north.NAMES:
        land = Land(folder, place)
        rows = dict(houses=[], places=[], days=[], rounds=[])
        for stop, its in AT.items():
            if its != place:
                continue
            row, places = house(land, stop)
            rows['houses'].append(row)
            rows['places'] += places
        spot = lambda name, where, does, basis, **more: rows['places'].append(dict(id=name, at=where[0], faces=where[1], does=does, basis=basis, **more))
        still = {}
        if place == 'vale':
            spot('road-toll', land.beside(400., 3.4, (-.2, -1.)), 'watch', 'R, the forester at the road')
            spot('road-robber-1-waits', land.beside(520., 21., (0., -1.)), 'away', 'C, behind the oaks')
            spot('road-robber-2-waits', land.beside(527., 17.5, (0., -1.)), 'away', 'C, behind the oaks')
            still = {'road-forester': 'road-toll', 'road-robber-1': 'road-robber-1-waits', 'road-robber-2': 'road-robber-2-waits'}
        if place == 'tweed':
            spot('ferry-water', land.beside(1800., -3.4, (1., -.2)), 'work', 'C, where the boat for the carts lies', then=[land.beside(1796., -5.4, (.4, 1.))], every=9.)
            bar = land.beside(1786., 2.6, (-.6, -1.))
            spot('road-bar', bar, 'watch', 'R, a watch on the road at the river', others=[land.beside(1783., 4.2, (-.3, -1.))])
            still = {'road-watch-1': 'road-bar', 'road-watch-2': 'road-bar'}
        # each of them stands where nothing is in the way
        for it in rows['places']:
            if it['does'] != 'away':
                for q in [it, *it.get('others', ()), *it.get('then', ())]:
                    p = q['at'] if isinstance(q, dict) else q[0]
                    p[:] = land.scene.spot(*p, room=.45, most=.9)[0]
        for who, (stop, legs) in DAYS.items():
            if AT[stop] == place:
                rows['days'].append(dict(id=who, basis='C', legs=[{'from': h, 'to': to} for h, to in legs]))
                rows['rounds'].append(dict(who=who, work=who, rest=who, lodges=stop))
        for who, to in still.items():
            rows['days'].append(dict(id=who, basis='C', legs=[{'from': 0., 'to': to}, {'from': 12., 'to': to}]))
            rows['rounds'].append(dict(who=who, work=who, rest=who, lodges='road', pace=1.25))
        if rows['rounds']:
            out[place.capitalize()] = rows
    return out


def main():
    folder = Path(sys.argv[1])
    file = LIFE/'road-people.json'
    data = json.loads(file.read_text(encoding='utf8'))
    own = {row[0] for row in PEOPLE}
    data['outsiders'] = [q for q in data['outsiders'] if q['id'] not in own]+[
        {'id': i, 'name': name, 'called': called, 'sex': sex, 'age': age, 'from': home, 'house': None, 'work': [work], 'offices': [], 'reads': False, 'kin': {},
         'wants': wants, 'knows': knows, 'speaks': speaks, 'basis': basis} for i, name, called, sex, age, home, work, wants, knows, speaks, basis in PEOPLE]
    carriage.write('road-people.json', data)
    data = json.loads((LIFE/'road-places.json').read_text(encoding='utf8'))
    data['at'] = {k: v for k, v in data['at'].items() if k.lower() not in north.NAMES}|at(folder)
    carriage.write('road-places.json', data)
    print({k: (len(v.get('houses', [])), len(v['places']), len(v['rounds'])) for k, v in data['at'].items()})


if __name__ == '__main__':
    main()
