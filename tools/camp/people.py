"""Ten archers who lie in the street of the camp: who they are, and where each of them
is in the evening and in the morning.

    python tools/camp/people.py FOLDER/camp.json

Reads where the straw and the seats are from the finished scene. Writes the ten into
assets/life/road-people.json and their days into assets/story/rounds.json under
"camp". They have no lines of their own. All of it is C, but for the names, which are
of the kind that people had on the Wolds (R)."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

ROOT = Path(__file__).parents[2]
PEOPLE, ROUNDS = ROOT/'assets'/'life'/'road-people.json', ROOT/'assets'/'story'/'rounds.json'
#: Name, age, where he is from, and what he does there.
MEN = [('Robert Thwing', 34, 'Thwing', 'sick'), ('John Weverthorp', 22, 'Weaverthorpe', 'sick'), ('Thomas Raynald', 41, 'Sledmere', 'fire'), ('William Fyssher', 27, 'Burton Fleming', 'fire'),
       ('Henry Sledmere', 45, 'Sledmere', 'cook'), ('Roger Kirkeby', 30, 'Kirby Grindalythe', 'watch'), ('Ralph Langtoft', 24, 'Langtoft', 'watch'), ('Geoffrey Helperthorp', 33, 'Helperthorpe', 'pay'),
       ('Simon Butterwyk', 26, 'Butterwick', 'pay'), ('Laurence Cowlam', 38, 'Cowlam', 'pay')]
#: The days, by the hours that people counted from sunrise to sunset.
DAYS = {
    'sick': ('he has the flux and cannot get up', [(0., 'camp-sick'), (6., 'camp-sick')]),
    'fire': ('he sits by the fire in the evening, and in the morning he packs', [(-.4, 'camp-pack'), (4., 'camp-fire'), (13.1, 'camp-straw')]),
    'cook': ('he looks after the pot and the fire, by night as well', [(-.4, 'camp-pack'), (3.5, 'camp-pot'), (13.4, 'camp-pot')]),
    'watch': ('he watches whoever fights for sport', [(-.4, 'camp-pack'), (9.5, 'camp-bout'), (13.0, 'camp-straw')]),
    'pay': ('he waits for his ten shillings', [(-.4, 'camp-pack'), (9.8, 'camp-pay'), (13.2, 'camp-straw')]),
}
#: Three of the story, for the hours in which no scene sends them anywhere.
STORY = {
    'stephen': ('he waits for the order to march, and in the evening he bets on whoever fights', [(-.4, 'camp-road'), (6., 'camp-bench')]),
    'john-dune': ('he packs, and in the evening he bets against Stephen', [(-.4, 'camp-pack'), (6., 'camp-bench')]),
    'adam': ('he is ill in the morning', [(-.4, 'camp-bed-side'), (6., 'camp-with-blades')]),
}
#: The one who pays them: his name, how old he is, and his day.
CLERK = ('Edmund Wykford', 44, ('he counts the money under the cloth in the evening, and in the morning he rides ahead', [(-.4, 'camp-ahead'), (6., 'camp-counts')]))
KEPT = 'gillecrist'          # somebody of the list whose record shows its fields


def main(path):
    site = json.loads(Path(path).read_text(encoding='utf-8'))['site']
    seats = {s['id']: s for s in site['seats']}
    lower, (nx, ny), pitch = np.array(site['lower']), site['shape'], site['pitch']
    shut = np.zeros((nx, ny), bool)
    for a, b, c, d in np.array(site['barriers'], float):
        i, j = np.maximum(np.floor((np.array([a, b])-lower)/pitch).astype(int), 0), np.ceil((np.array([c, d])-lower)/pitch).astype(int)
        shut[i[0]:j[0]+1, i[1]:j[1]+1] = True
    free = ndimage.distance_transform_edt(~shut)*pitch
    flat = lambda p: [round(float(v), 2) for v in p[:2]]

    def spot(x, y, tx, ty):
        """The next free place to a point, and the side where the other one is."""
        i, j = np.where(free > .45)
        at = lower+np.stack([i, j], 1)*pitch
        at = at[np.argmin(np.hypot(at[:, 0]-x, at[:, 1]-y))]
        way = np.array([tx, ty])-at
        return [flat(at), flat(way/np.hypot(*way))]

    def seat(name):
        """Where he stands before he sits or lies down, and the side he looks to."""
        q = seats[f'camp-{name}']
        return [[round(float(v), 3) for v in q['feet']], [round(float(v), 3) for v in q['front']]]
    fire, clerk = (1.30, -13.3), (4.4, -2.9)
    spots = {
        'camp-sick': ('sleep', [seat('bed-8'), seat('bed-5')], 'C, two of those who cannot march'),
        'camp-straw': ('sleep', [seat(f'bed-{n}') for n in (1, 6, 9, 10, 4, 7, 11)], 'C, straw along the walls'),
        'camp-fire': ('rest', [seat('seat-on-a-block-1'), seat('seat-on-a-block-2')], 'C'),
        'camp-bout': ('rest', [seat('seat-on-a-block-4'), seat('seat-on-a-block-5'), seat('seat-on-a-block-3'), seat('seat-on-a-block-6')], 'C, where they can see the two who fight'),
        'camp-bench': ('rest', [seat('seat-on-the-bench-1'), seat('seat-on-the-bench-2')], 'C, where they can see the two who fight'),
        'camp-bed-side': ('rest', [seat('seat-by-the-bed')], 'C'),
        'camp-with-blades': ('work', [spot(.2, 3.4, .3, 1.)], 'C'),
        'camp-road': ('work', [spot(18., 38., 8., 33.)], 'C, on the road out of the village'),
        'camp-pot': ('work', [spot(1.9, -12.1, *fire)], 'C'),
        'camp-pay': ('work', [spot(2.4, -4.2, *clerk), spot(1.7, -5.0, *clerk), spot(1.5, -6.1, *clerk)], 'C, before the cloth of the clerk'),
        'camp-counts': ('work', [spot(5.1, -2.9, *clerk)], 'C, behind his table'),
        'camp-ahead': ('work', [spot(20.5, 38.0, 22.5, 40.8)], 'C, on the road out of the village'),
        'camp-pack': ('work', [spot(-1.4, -24.0, -2.9, -24.8), spot(1.9, -22.4, 3.3, -22.9), spot(2.0, -14.9, 3.5, -14.7), spot(-1.3, -9.8, -2.3, -10.3), spot(2.2, -10.9, 3.7, -11.6), spot(2.0, -17.6, 3.3, -17.0),
                               spot(-1.2, -14.6, -2.5, -15.0), spot(-1.1, -7.4, -2.3, -7.8)], 'C, beside what they have to carry'),
    }
    places = [dict(id=name, at=all_[0][0], faces=all_[0][1], does=does, **(dict(others=all_[1:]) if len(all_) > 1 else {}), basis=basis) for name, (does, all_, basis) in spots.items()]
    days = [dict(id=f'camp-{name}', basis=f'C, {why}', legs=[dict([('from', hour), ('to', to)]) for hour, to in legs]) for name, (why, legs) in {**DAYS, **STORY, 'clerk': CLERK[2]}.items()]
    rounds = [dict(who=f'camp-{k}', work=f'camp-{does}', rest=f'camp-{does}', lodges='camp') for k, (_, _, _, does) in enumerate(MEN, 1)]
    rounds += [dict(who=who, work=f'camp-{who}', rest=f'camp-{who}', lodges='camp') for who in STORY]
    rounds.append(dict(who='road-clerk', work='camp-clerk', rest='camp-clerk', lodges='camp'))
    book = json.loads(ROUNDS.read_text(encoding='utf-8'))
    book['camp'] = dict(places=places, days=days, rounds=rounds)
    ROUNDS.write_text(json.dumps(book, indent=1, ensure_ascii=False)+'\n', encoding='utf-8', newline='\n')

    people = json.loads(PEOPLE.read_text(encoding='utf-8'))
    said = ' Ten archers of the camp near Valladolid in 1367 are here as well (tools/camp/people.py).'
    people['about'] = people['about'].replace(said, '')+said
    old = [q for q in people['outsiders'] if not q['id'].startswith('camp-') and q['id'] != 'road-clerk']
    fields = list(next(q for q in old if q['id'] == KEPT))
    for k, (name, age, home, does) in enumerate(MEN, 1):
        row = dict(id=f'camp-{k}', name=name, called=name, sex='m', age=age, **{'from': f'{home}, on the Yorkshire Wolds'}, house=None, work=['shoots with the bow for sixpence a day, when he is paid'],
                   offices=[], reads=False, kin={}, wants='to go home', knows='What the clerk has in his box.', speaks='little', basis=f'C, invented. {DAYS[does][0].capitalize()}. R for a name of that kind')
        old.append({q: row[q] for q in fields if q in row})
    name, age, (does, _) = CLERK
    row.update(id='road-clerk', name=name, called='the clerk', age=age, **{'from': 'Westminster'}, work=["pays the king's archers"], reads=True, wants='to be done before it is dark',
               knows='What is in his box, and for how many it was meant.', basis=f'C, invented. {does[0].upper()+does[1:]}.')
    old.append({q: row[q] for q in fields if q in row})
    people['outsiders'] = old
    PEOPLE.write_text(json.dumps(people, indent=1, ensure_ascii=False)+'\n', encoding='utf-8', newline='\n')
    for name, (_, all_, _) in spots.items():
        print(name, all_)


if __name__ == '__main__':
    main(sys.argv[1])
