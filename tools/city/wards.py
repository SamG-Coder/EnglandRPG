"""Where people stand and walk in the four quarters that town.py draws, in the
form of people.py and measured in the same way.

Each quarter has streets, homes, shops, stalls and places to talk of its own,
and whoever lives there stays there. So no two of those who share a body in the
game (docs/production/more-people.md) are ever in sight at once. The name of
every place begins with that of its quarter."""
import numpy as np

import people
import plan
import town

# Which quarter a street belongs to. Coney Street and Walmgate have two lines,
# and a lane without a name goes with the nearest that has one.
WARDS = {
    'minster': ('Petergate', 'Stonegate', 'Blake Street', 'Davygate', 'Coney Street 2', 'Swinegate', 'Finkle Street', 'Ogleforth', 'Bootham',
                'Gillygate'),
    'ousegate': ('Coney Street', 'Ousegate', 'Pavement', 'Coppergate', 'Castlegate', 'Spurriergate', 'Nessgate', 'Shambles', 'Feasegate',
                 'Jubbergate', 'Patrick Pool', 'Newgate', 'Silver Street', 'Water Lanes', 'Water Lanes 2', 'Water Lanes 3'),
    'foss': ('Colliergate', 'Fossgate', 'Aldwark', 'St Andrewgate', 'Bedern', 'St Saviourgate', 'Peasholme', 'Hungate', 'Walmgate', 'Walmgate 2'),
    'micklegate': ('Micklegate', 'Skeldergate', 'North Street', 'Tanner Row', 'Toft Green', 'Trinity Lane', 'Bishophill', 'Bishophill 2',
                   'Blossom Street'),
}
HOMES, SHOPS, RINGS = 36, 17, 32  # so many of each has a quarter at the most
# Where people meet: the open corners, the churches and the bridges.
TALKS = {
    'minster': [(-306, -112), (-379, -50), (-377, -266), (-399, -212), (-424, -14), (-492, 56), (-456, -268), (-279, -170)],
    'ousegate': [(-291, -494), (-246, -556), (-211, -589), (-98, -458), (-60, -432), (-146, -544), (-104, -730), (-75, -845), (-100, -840), (-290, -676)],
    'foss': [(27, -543), (-46, -416), (42, -329), (98, -266), (156, -284), (60, -587), (158, -646), (280, -705), (405, -779), (102, -206)],
    'micklegate': [(-392, -601), (-430, -616), (-541, -606), (-622, -607), (-722, -668), (-510, -434), (-537, -712), (-427, -863), (-838, -800)],
}
# Who keeps the peace, where and looking which way: two at each. The porters of
# the other bars stand before the barbicans, as at Monk Bar.
GUARDS = {
    'minster': [('bar', (-419.5, -13.), (.707, -.707))],
    'ousegate': [('bridge', (-306., -581.), (.97, .22)), ('castle', (-43., -743.5), (-.2, .98)), ('market', (-76., -441.), (-.8, -.6))],
    'foss': [('bar', (491.5, -832.), (-.8, .55))],
    'micklegate': [('bar', (-799.5, -751.), (.65, .76)), ('market', (-520., -606.), (1., 0.))],
}
PORTERS = {'minster': ['Bootham Bar'], 'foss': ['Walmgate Bar'], 'micklegate': ['Micklegate Bar']}
# Where one leaves the city, for those who come in from the country.
OUT = {'minster': [('bootham', (-553, 107), (-.77, .64)), ('gillygate', (-370, 140), (.6, .8))],
       'ousegate': [], 'foss': [('walmgate', (527, -860), (.82, -.57))], 'micklegate': [('blossom-street', (-876, -848), (-.62, -.78))]}
# Work that is done somewhere: what, where, which way and how many.
WORKS = {
    'minster': [],
    'ousegate': [('staith', (-294., -663.), (-.93, -.36), 4), ('staith-carts', (-276., -701.), (-.93, -.36), 3), ('castle-yard', (-40., -846.), (0., 1.), 3)],
    'foss': [('staith', (13., -562.), (.67, -.74), 3)],
    'micklegate': [],
}
# Rounds: which way, how often he stands at each stop, and what for.
ROUNDS = {
    'minster': [('street', ['Petergate', 'Stonegate', 'Blake Street'], 'C, a hawker who goes through the streets'),
                ('ward', ['Bootham', 'Petergate', 'Stonegate', 'Coney Street 2'], 'R, the serjeants went about their wards. C for the way'),
                ('stroll', ['Bootham', 'Petergate', 'Davygate', 'Blake Street'], 'C, somebody who goes to look at the shops')],
    'ousegate': [('street', ['Coney Street', 'Spurriergate', 'Ousegate', 'Pavement'], 'C, a hawker who goes through the streets'),
                 ('ward', ['Pavement', 'Ousegate', 'Spurriergate', 'Coney Street'], 'R, the serjeants went about their wards. C for the way'),
                 ('porter', ['King Staith', 'Water Lanes', 'Nessgate', 'Ousegate', 'Pavement'], 'R, goods were carried up from the staith. C for the way'),
                 ('water', ['King Staith', 'Water Lanes 3', 'Castlegate', 'Coppergate'], 'R, water was carried to the houses. C for the way'),
                 ('stroll', ['Castlegate', 'Coppergate', 'Pavement', 'Shambles'], 'C, somebody who goes to look at the shops')],
    'foss': [('street', ['Fossgate', 'Walmgate'], 'C, a hawker who goes through the streets'),
             ('ward', ['Walmgate', 'Fossgate', 'Colliergate'], 'R, the serjeants went about their wards. C for the way'),
             ('porter', ['Staith by the Foss', 'Fossgate', 'Colliergate'], 'R, goods were carried up from the staith. C for the way'),
             ('stroll', ['Aldwark', 'St Saviourgate', 'Colliergate', 'Fossgate'], 'C, somebody who goes to look at the shops')],
    'micklegate': [('street', ['Micklegate', 'North Street'], 'C, a hawker who goes through the streets'),
                   ('ward', ['Micklegate', 'Skeldergate'], 'R, the serjeants went about their wards. C for the way'),
                   ('water', ['Skeldergate', 'Trinity Lane'], 'R, water was carried to the houses. C for the way'),
                   ('stroll', ['Blossom Street', 'Micklegate', 'Tanner Row'], 'C, somebody who goes to look at the shops')],
}


def streets():
    """Every street line with a name that is its own, its width and quarter."""
    seen, out = {}, []
    of = {name: ward for ward, names in WARDS.items() for name in names}
    for name, _, wide, line in town.STREETS:
        seen[name] = seen.get(name, 0)+1
        title = name if name is None or seen[name] == 1 else f'{name} {seen[name]}'
        out.append([title, name, wide, np.array(line, float), of.get(title)])
    known = [(ward, plan.resample(line, 3.)) for _, name, _, line, ward in out if name]
    for row in out:
        if row[4] is None:
            assert row[1] is None, row[0]
            c = plan.resample(row[3], 3.).mean(0)
            row[4] = min(known, key=lambda it: np.linalg.norm(it[1]-c, axis=1).min())[0]
    return out


def lanes(book, rows):
    """A lane on each side of a street, or one down a narrow one. Back come all
    of the lanes of each quarter."""
    f, out, lines = book.floor, {ward: [] for ward in WARDS}, {}
    for number, (title, name, _, line, ward) in enumerate(rows):
        mid = plan.resample(line, 4.)
        good = np.array([f.near_to(p, 3.) for p in mid])
        if good.sum() < 2:
            print('no lane in', title or 'a lane')
            continue
        mid = mid[good]
        both = people.sides(f, mid)
        both = both[:1] if both[0] is both[1] else both
        begin = len(book.lanes)
        for k, points in enumerate(both):
            name = title or f'A lane {number}'
            try:
                book.lane(name+(', the other side' if k else ''), points)
            except ValueError as why:
                # One side of it is enough, if a church narrows the street.
                if not k and title:
                    raise
                print(name, why)
        new = [np.array(q['points']) for q in book.lanes[begin:]]
        out[ward] += new
        if title:
            lines[title] = new
    for name, points in (('King Staith', [(-300., -632.), (-268., -716.)]), ('Staith by the Foss', [(11., -565.), (22., -552.)]),
                         ('Way to the castle', [(-102., -706.), (-98., -722.), (-60., -734.), (-44., -742.), (-39.5, -758.), (-36., -775.), (-50., -830.),
                                                (-100., -845.)]),
                         ('Ouse Bridge', [(-313., -583.), (-347., -591.), (-383., -599.)]), ('Foss Bridge', [(29., -547.), (45., -570.)])):
        book.lane(name, [p for a, b in zip(points[:-1], points[1:]) for p in plan.resample([a, b], 5.)])
        lines[name] = [np.array(book.lanes[-1]['points'])]
        out['foss' if 'Foss' in name else 'ousegate'].append(lines[name][0])
    return out, lines


def spread(rows, most, apart):
    """So many of these at the most, evenly over the whole, none near another."""
    chosen = []
    for row in rows:
        if all(np.hypot(*(row[0]-q[0])) >= apart for q in chosen):
            chosen.append(row)
    if len(chosen) > most:
        chosen = [chosen[i] for i in np.linspace(0, len(chosen)-1, most).round().astype(int)]
    return chosen


def along(near, at):
    """Which of those points is nearest, and how far it is."""
    d = np.linalg.norm(near-at, axis=1)
    return int(d.argmin()), float(d.min())


def homes(book, ward, near, doors):
    f, rows = book.floor, []
    for at, out in doors:
        k, far = along(near, at)
        if far > 5.5:
            continue
        side = np.array([-out[1], out[0]])
        spots = [f.settle(at+out*.45+side*s, out, .8) for s in (0., .75, -.75, 1.5, -1.5)]
        spots = [p for p in spots if p is not None]
        if len(spots) >= 3 and np.hypot(*(spots[0]-at)) < 1.1:
            rows.append((k, at, out, spots))
    rows.sort(key=lambda it: it[0])
    for i, (at, out, spots) in enumerate(spread([it[1:] for it in rows], HOMES, 13.), 1):
        bed = [[p, -out] for p in spots]
        book.houses.append(people.clean(dict(id=f'{ward}-{i}', bed=bed, table=bed, yard=[[p, out] for p in spots],
                                             basis='C, one of the doors. The spots are on its doorstep')))


def shops(book, ward, near, city):
    rows = []
    for at, out in city.counters:
        k, far = along(near, at)
        front, place, look, trade = min(city.sellers, key=lambda q: np.hypot(*(q[0]-at)))
        if far < 6. and np.hypot(*(front-at)) < 1.2:
            rows.append((k, at, out, place, look, trade))
    rows.sort(key=lambda it: it[0])
    n = 0
    for at, out, place, look, trade in spread([it[1:] for it in rows], SHOPS, 9.):
        side = np.array([-out[1], out[0]])
        spots = [(book.floor.settle(at+out*.4+side*s, out, .4), -out) for s in (-.4, .4, 1.15)]
        if book.several(f'{ward}-shop-{n+1}', spots, 'rest', 'R, shops had boards that fold down. C for this one', 2):
            n += 1
            book.put(f'{ward}-sells-{n}', place, look, 'work', 'C, the free floor behind the board', sells=trade)


def points(line, count):
    """So many of the points of a lane, without its ends."""
    p = plan.resample(line, 2.)
    return [p[i] for i in np.linspace(min(3, len(p)//4), len(p)-1-min(3, len(p)//4), count).round().astype(int)]


def rounds(book, ward, lines, own):
    for kind, names, why in ROUNDS[ward]:
        stops = []
        for name in names:
            long = np.linalg.norm(np.diff(lines[name][0], axis=0), axis=1).sum()
            some = points(lines[name][0], int(np.clip(long/60., 1, 5)))
            if stops and np.hypot(*(some[-1]-stops[-1])) < np.hypot(*(some[0]-stops[-1])):
                some = some[::-1]
            stops += some
        # And back on the other side, where there is one.
        for name in names[::-1][1:]:
            some = points(lines[name][-1], 2)
            if np.hypot(*(some[-1]-stops[-1])) < np.hypot(*(some[0]-stops[-1])):
                some = some[::-1]
            stops += some
        does = {'ward': 'watch', 'stroll': 'rest'}.get(kind, 'work')
        book.walk(f'{ward}-{kind}-round' if kind != 'stroll' else f'{ward}-stroll', stops, 7 if kind == 'stroll' else 5, does, why)
    # And up and down every longer street.
    n = 0
    for name, (one, *_, other) in ((k, v) for k, v in lines.items() if len(v) > 1 and k in own):
        long = np.linalg.norm(np.diff(one, axis=0), axis=1).sum()
        if long > 70.:
            some = int(np.clip(long/30., 3, 9))
            up, down = points(one, some), points(other, some)
            if np.hypot(*(down[0]-up[-1])) > np.hypot(*(down[-1]-up[-1])):
                down = down[::-1]
            # The stops of a walk have numbers, so the walks have letters.
            n += 1
            book.walk(f'{ward}-stroll-{chr(96+n)}', up+down, 5, 'rest', 'C, somebody who goes about in the street')


def make(city, doors, counters, sellers):
    """The book of the four quarters: the places in it, the houses and the lanes."""
    class New:
        pass
    new = New()
    new.counters, new.sellers = counters, sellers
    book = people.Book(people.Floor(city.boxes, town.LOWER, town.UPPER))
    f, rows = book.floor, streets()
    near, lines = lanes(book, rows)
    of = {title: ward for title, _, _, _, ward in rows if title}
    first = np.concatenate([plan.resample(q, 2.) for q in FIRST])
    for ward in WARDS:
        line = np.concatenate([plan.resample(q, 1.) for q in near[ward]])
        # What stands in the first quarter belongs to that one.
        line = line[[along(first, p)[1] > 9. for p in line]]
        homes(book, ward, line, doors)
        shops(book, ward, line, new)
        count = {}
        for goods, at, out in (it for it in city.boards if of[it[3]] == ward for it in [it[:3]]):
            n = count[goods] = count.get(goods, 0)+1
            if not people.stall(book, f'{ward}-', goods, n, at, out, .7, .012):
                print('no room at the stall of', goods, 'at', np.round(at, 1))
        for i, (at, way) in enumerate((it[:2] for it in city.wains if of[it[2]] == ward), 1):
            people.wagon(book, f'{ward}-wagon-{i}', at, way)
        rings = [np.array(at, float) for at in TALKS[ward]]
        # and here and there in the streets that are wide enough
        wide = np.concatenate([plan.resample(line, 6.) for _, _, across, line, own in rows if own == ward and across >= 5.])
        busy = [np.array(p['at']) for p in book.places if p['id'].startswith((f'{ward}-stall', f'{ward}-buy'))]
        for at in wide[np.random.default_rng(len(wide)).permutation(len(wide))]:
            if len(rings) < RINGS and min(np.hypot(*(at-q)) for q in rings) > 29. and all(np.hypot(*(at-q)) > 9. for q in busy) and along(first, at)[1] > 12.:
                rings.append(at)
        for i, at in enumerate(rings, 1):
            book.ring(f'{ward}-talk-{i}', at, 'C, people who talk in the open street')
        for name, at, way in GUARDS[ward]:
            side = np.array([-way[1], way[0]])
            spots = [(f.around(np.array(at)+side*s, .05, 2.5), np.array(way)) for s in (-1.1, 1.1)]
            book.several(f'{ward}-guard-{name}', spots, 'watch', 'R, the gates and the wards had their keepers. C for the place', 2)
        for at, way in (town.BARS[name] for name in PORTERS.get(ward, ())):
            way = np.array(way)/np.hypot(*way)
            side = np.array([way[1], -way[0]])
            spots = [(f.around(np.array(at)+way*19.6+side*s, .02, 2.), way) for s in (-1.5, 1.5)]
            book.several(f'{ward}-bar-porter', spots, 'watch', 'R, the bars were kept and shut at night')
        for name, at, way, many in WORKS[ward]:
            side = np.array([-way[1], way[0]])
            spots = [(f.around(np.array(at)+side*s, .05, 2.5), np.array(way)) for s in 1.6*(np.arange(many)-.5*(many-1))]
            book.several(f'{ward}-{name}', spots, 'work', 'R, goods came by water, and the castle had its household. C for the place', 2)
        for name, at, way in OUT[ward]:
            side = np.array([-way[1], way[0]])
            spots = [(f.around(np.array(at, float)+side*s, .05, 5.), np.array(way)) for s in (0., 1.1, -1.1, 2.2)]
            book.several(f'{ward}-to-{name}', spots, 'away', 'C, here the scene ends. The road goes on', 2)
        rounds(book, ward, lines, [title for title, its in of.items() if its == ward])
    return book


# The streets of the first quarter, which people.py has looked after.
FIRST = [plan.middle(plan.EAST+plan.EAST_2+plan.EAST_3, plan.WEST[1:]+plan.WEST_2+plan.WEST_3+plan.LADY_ROW+plan.WEST_4),
         plan.middle(plan.GIRDLER_N, plan.GIRDLER_S), np.array([plan.field(*q) for q in ((-15., 0.), (-15., 28.), (25., 28.), (25., 0.), (-15., 0.))]),
         np.array(plan.ROAD[:6], float)]
