"""Say who lives and trades in York and where each of them is at every hour.

    python tools/city/crowd.py

It reads assets/life/york-places.json and writes york-people.json and
york-rounds.json beside it, always the same for the same places. Nobody of them
stands in a document. The form is that of outsiders.json and rounds.json."""
import json
from pathlib import Path

import numpy as np

LIFE = Path(__file__).parents[2] / 'assets/life'
MEN = ('John William Thomas Robert Richard Henry Adam Roger Walter Nicholas Simon Hugh Peter Ralph Stephen Geoffrey '
       'Gilbert Alan Laurence Philip').split()
WOMEN = ('Alice Agnes Joan Margaret Isabel Emma Matilda Cecily Juliana Beatrice Katherine Elena Margery Christiana '
         'Lucy Edith').split()
BYNAMES = ('Askham Barker Bilton Bower Brand Catton Clerk Cundall Dalby Drax Easby Fenton Forester Garnet Hessle '
           'Holtby Ingram Kellet Kirkby Lofthouse Lockton Marsh Milner Naburn Newsham Oldstead Osgodby Plater Pudsey '
           'Raskelf Rudby Sandal Selby Skelton Stillington Strensall Sutton Tanner Thirsk Tollerton Ulleskelf Wake '
           'Warter Wheldrake Whixley Wistow Wykeham Yafforth').split()
# What is sold, how many of ten who sell it are women, and what they are called.
TRADES = {
    'bread': (6, 'baker'), 'cheese': (9, 'dairy seller'), 'eggs': (9, 'poulterer'), 'fruit': (8, 'fruit seller'),
    'roots': (8, 'gardener'), 'ale': (10, 'brewer'), 'pots': (4, 'potter'), 'baskets': (4, 'basket maker'),
    'meat': (1, 'butcher'), 'candles': (4, 'chandler'), 'cloth': (3, 'clothier'), 'fish': (5, 'fishmonger'), 'corn': (2, 'cornmonger'),
}
# The quarters besides the first, as wards.py names them.
WARDS = 'minster', 'ousegate', 'foss', 'micklegate'
REACH = 110.                     # metres that people of these go from home
SHOPS = ('girdler', 'cordwainer', 'glover', 'tailor', 'spurrier', 'saddler', 'pewterer', 'barber', 'cutler', 'mercer',
         'apothecary', 'locksmith')
BUYERS = ('housewife', 'maidservant', 'journeyman', 'widow', 'labourer', 'servant', 'merchant', 'housewife', 'craftsman',
          'maidservant', 'friar', 'countrywoman', 'vicar choral', 'housewife', 'mason', 'countryman',
          'spinster', 'poor man', 'maidservant', 'squire')
# How many of ten who sell behind a counter are women. Wives and widows kept such shops too. C
BEHIND = {'baker': 5, 'chandler': 4, 'draper': 3, 'tailor': 3, 'girdler': 3}
ONLY_WOMEN = {'housewife', 'maidservant', 'widow', 'countrywoman', 'spinster'}


class Town:
    def __init__(self, places):
        self.ids = [it['id'] for it in places['places']]
        self.ward, self.every = '', [it['id'] for it in places['houses']]
        self.doors = {it['id']: np.array(it['bed'][0][0]) for it in places['houses']}
        self.at = {it['id']: np.array(it['at']) for it in places['places']}
        self.sells = {it['id']: it['sells'] for it in places['places'] if 'sells' in it}
        # So many have room on its doorstep.
        self.beds = {it['id']: len(it['bed'])-(it['id'] == 'york-5') for it in places['houses']}
        self.size = {it['id']: self.room(it) for it in places['places']}
        self.people, self.days, self.rounds, self.names = [], [], [], set()
        self.lodgers, self.strangers = dict.fromkeys(self.every, 0), 0
        # How many people ever go to a place. More would not find room there.
        self.used, self.known = dict.fromkeys(self.ids, 0), {}

    @property
    def houses(self):
        """Those of the quarter whose people are added now."""
        return [it for it in self.every if it.startswith(self.ward or 'york-')]

    @staticmethod
    def room(place):
        return 5 if 'ring' in place else 1 + len(place.get('others', []))

    def haunts(self, who, places, some, rng):
        """The places among these where somebody is known, the emptier ones first."""
        known, near = self.known.setdefault(who, set()), sorted(set(places))
        full = lambda it: self.used[it]/((3 if self.size[it] > 4 else 1 if self.ward and self.size[it] > 1 else 2)*self.size[it])
        by = {it: (it not in known, full(it)+.4*rng.random()) for it in near}
        mine = [it for it in sorted(near, key=by.get) if it in known or full(it) < 1.][:some]
        for it in mine:
            self.used[it] += it not in known
        known.update(mine)
        return mine

    def of(self, kind):
        return [it for it in self.ids if it.startswith(f'{self.ward}{kind}-') or it == self.ward+kind]

    def lodges(self, n, shop=None):
        """Where somebody sleeps. Who keeps a shop lives behind it, and when he
        goes out he comes from the nearest door."""
        if shop:
            return min(self.houses, key=lambda it: np.hypot(*(self.doors[it]-self.at[shop])))
        free = [it for it in self.houses if self.lodgers[it] < self.beds[it]]
        return min(free, key=lambda it: (self.lodgers[it], (self.houses.index(it)*7+n) % len(self.houses)))

    def add(self, trade, women, day, rest=None, ages=(20, 62), outside=False, shop=None, office=None):
        """Somebody new. `day` and `rest` get his random numbers and the place
        where he sleeps, and say where he goes. Nobody has told the player his
        name, so he is called by what he does."""
        n = len(self.people)
        rng = np.random.default_rng([1368, n])
        woman = rng.random() < women/10
        while True:
            name = f'{rng.choice(WOMEN if woman else MEN)} {rng.choice(BYNAMES)}'
            if name not in self.names:
                break
        self.names.add(name)
        home = self.lodges(n, shop)
        bed = 'bed'
        if outside and self.of('to'):
            streets = self.of('to')
            bed = streets[self.strangers % len(streets)]
            self.strangers += 1
        # Strangers too have a place on that doorstep, though they never go there.
        self.lodgers[home] += shop is None
        who = 'york-'+name.lower().replace(' ', '-')
        self.people.append(dict(
            id=who, name=name, called='the '+trade, sex='f' if woman else 'm', age=int(rng.integers(*ages)),
            house=None, work=[trade], offices=[office] if office else [], reads=trade in ('merchant', 'friar', 'vicar choral'),
            kin={}, basis='C, invented. The trade is one of the city (docs/history/york.md)'))
        whose = dict(who=who, work=who, lodges=home)
        def pick(places, some):
            # In the other quarters one goes no farther than to the next street or two.
            if self.ward and len(places) > some:
                far = {it: np.hypot(*(self.at[it]-self.doors[home])) for it in places}
                near = [it for it in places if far[it] < REACH]
                if len(near) >= some and len(mine := self.haunts(who, near, some, rng)) == some:
                    return mine
            return self.haunts(who, places, some, rng)
        self.day(who, trade, day(rng, bed, pick))
        if rest is not None:
            self.day(who+'-holy', trade, rest(rng, bed, pick))
            whose['rest'] = who+'-holy'
        self.rounds.append(whose)

    def day(self, name, trade, legs):
        legs = [{'from': round(float(hour), 2), 'to': to} for hour, to in legs]
        assert all(a['from'] < b['from'] for a, b in zip(legs, legs[1:])), (name, legs)
        self.days.append(dict(id=name, basis=f'C, the day of a {trade}', legs=legs))


def stays(place, begins=(-.2, .7), ends=(10.4, 11.6)):
    """At one place from the morning until the evening."""
    def day(rng, bed, pick):
        return [(rng.uniform(*begins), *pick([place], 1)), (rng.uniform(*ends), bed)]
    return day


def goes(*kinds, first=(.4, 3.), last=(8.5, 11.4), stay=(.3, .9)):
    """From one place to another, never twice to the same one after itself. Of
    each kind of places he knows so many."""
    def day(rng, bed, pick):
        legs, hour, end, was = [], rng.uniform(*first), rng.uniform(*last), None
        mine = [it for places, some in kinds for it in pick(places, some)]
        while hour < end:
            near = [it for it in mine if it != was]
            # Every third time several are named, and the day decides.
            was = str(rng.choice(near))
            legs.append((hour, was if len(legs) % 3 else [was, str(rng.choice(near))]))
            hour += rng.uniform(*stay)
        return [*legs, (max(end, hour), bed)]
    return day


def keepers(town, talks, holy):
    """Whoever keeps the peace by day, as the two watchmen do at night, and whoever
    sits for having broken it. The city had serjeants for its wards (R). Their
    number is C."""
    keeps = dict(ages=(26, 48), office='serjeant')
    always = lambda place: lambda rng, bed, pick: [(0., place), (12., place)]
    for _ in range(2):
        town.add('serjeant', 0, stays('guard-bar', (-.6, -.2), (12.2, 12.5)), **keeps)
        town.add('serjeant', 0, stays('guard-market', (-.3, .3), (12., 12.4)), **keeps)
        town.add('serjeant', 0, stays('guard-round', (-.2, .4), (12., 12.6)), **keeps)
    for place, trade in (('cell-bench', 'labourer'), ('cell-window', 'poor man'), ('cell-wall', 'servant')):
        town.add(trade, 0, always(place), always(place), ages=(22, 55))


def quarter(town, ward):
    """Whoever lives, works and keeps the peace in one of the quarters that
    wards.py has laid out. The numbers are C."""
    town.ward = ward+'-'
    talks, buys, shops = town.of('talk'), town.of('buy'), town.of('shop')
    holy = goes((talks, 3), first=(2.5, 5.), last=(9., 11.), stay=(.8, 1.8))
    shut = lambda rng, bed, pick: [(0., bed), (12., bed)]
    keeps = dict(ages=(26, 48), office='serjeant')
    for place in town.of('bar-porter'):
        for _ in range(2):
            town.add('gate keeper', 0, stays(place, (-.4, 0.), (12., 12.4)), ages=(35, 60))
    for place in town.of('guard'):
        for _ in range(2):
            town.add("sheriff's man" if 'castle' in place else 'serjeant', 0, stays(place, (-.4, .1), (12., 12.5)), **keeps)
    for place in town.of('ward-round'):
        for _ in range(2):
            town.add('serjeant', 0, stays(place, (-.2, .4), (12., 12.6)), **keeps)
    for place in town.of('sells'):
        trade = town.sells[place]
        town.add(trade, BEHIND.get(trade, 1), stays(place), shut, shop=place)
    for place in town.of('stall'):
        women, trade = TRADES[place.split('-')[2]]
        town.add(trade, women, stays(place), holy, outside=trade in ('gardener', 'potter', 'poulterer', 'cornmonger'))
    for place in town.of('wagon'):
        town.add('carter', 0, stays(place, (.5, 1.5), (7., 9.)), outside=True)
    for kind, trades in (('staith', ('boatman', 'labourer', 'boatman', 'labourer')), ('castle-yard', ('mason', 'labourer', 'mason'))):
        for place in town.of(kind):
            for trade in trades[:town.size[place]]:
                town.add(trade, 0, stays(place, (0., .8), (9.5, 11.)), holy, ages=(20, 50))
    for kind, trade, women, some in (('street-round', 'hawker', 5, 1), ('water-round', 'water carrier', 4, 2), ('porter-round', 'labourer', 0, 2)):
        for place in town.of(kind):
            for _ in range(some):
                town.add(trade, women, stays(place, (.2, 1.2), (9., 10.5)), holy)
    for i in range(88):
        trade = BUYERS[i % len(BUYERS)]
        walk = town.of('stroll') if i % 3 == 1 else []
        ages = (45, 68) if trade == 'widow' else (20, 40) if trade in ('maidservant', 'squire', 'journeyman') else (22, 62)
        kinds = [it for it in ((buys, 2), (talks, 4), (shops, 3), (walk, 2)) if it[0]]
        town.add(trade, 10 if trade in ONLY_WOMEN else 0, goes(*kinds), holy, ages, outside=trade.startswith('country'))


def cathedral(town):
    """Whoever is in the Minster and in its yard. They come after everybody else,
    so that all the others stay who they were."""
    town.ward = 'minster-'
    inside = town.of('church-altar')+town.of('church-shrine')+['minster-church-shrine', 'minster-church-rood']
    about = town.of('church-talk')+town.of('yard-talk')+['minster-yard-door']
    altars = town.of('church-altar')
    say = lambda altar: lambda rng, bed, pick: [(rng.uniform(0., .3), altar), (rng.uniform(3., 3.6), 'minster-church-talk-2'), (rng.uniform(4.6, 5.2), 'minster-church-walk'),
                                                (rng.uniform(6.4, 7.), altar), (rng.uniform(9.4, 10.4), bed)]
    for altar in altars[:1]:             # more robes than one there are not yet, and two would meet their doubles
        town.add('vicar choral', 0, say(altar), say(altar), ages=(28, 60))
    for _ in range(2):
        town.add('labourer', 0, stays('minster-yard-grave', (.4, 1.2), (9., 10.)), goes((inside, 2), (about, 1), stay=(.8, 1.8)), ages=(24, 55))
        town.add('poor man', 0, stays('minster-yard-gate', (.6, 1.6), (9.4, 10.8)), stays('minster-yard-gate', (.3, 1.), (9.4, 10.8)), ages=(40, 66))
    prays = goes((['minster-church-shrine', 'minster-church-rood'], 2), (about, 2), first=(.2, 2.), last=(8.6, 10.8), stay=(.6, 1.7))
    for trade in ('widow', 'countrywoman', 'housewife', 'merchant', 'countryman', 'maidservant', 'friar', 'widow', 'mason', 'housewife'):
        town.add(trade, 10 if trade in ONLY_WOMEN else 0, prays, prays, (45, 66) if trade == 'widow' else (22, 60))


WEEK = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday')
# What there is to buy of each trade: the coins in the chest in farthings, one or more choices of (kind, how many, wear), on
# which days new ones come and what one costs, which sorts the trade takes for money and which it repairs. The other trades
# sell what nobody in the game can carry yet.
DEALS = {
    'baker': (96, [[('loaf', 14, 0)]], {'loaf': (WEEK, .75)}, [], []),
    'dairy seller': (48, [[('cheese', 6, 0)]], {'cheese': (('monday', 'thursday'), 1.5)}, [], []),
    'brewer': (72, [[('ale-cup', 16, 0)]], {'ale-cup': (('tuesday', 'friday'), .7)}, [], []),
    'chandler': (96, [[('torch', 4, 0), ('lantern', 1, 0)], [('torch', 6, 0)]], {'torch': (('monday',), 2), 'lantern': (('monday',), 9)}, [], []),
    'girdler': (120, [[('leather-girdle', 4, 0)], [('leather-girdle', 3, 0), ('scabbard', 1, 0)]],
                {'leather-girdle': (('wednesday',), 6), 'scabbard': (('wednesday',), 12)}, [], []),
    'cordwainer': (480, [[('laced-boots', 2, 0)], [('waxed-boots', 1, 0), ('laced-boots', 1, 0)]],
                   {'laced-boots': (('wednesday',), 126), 'waxed-boots': (('wednesday',), 126)}, [], []),
    'tailor': (480, [[('russet-cote', 1, 0), ('russet-hood', 2, 0), ('wool-hose', 1, 0)], [('blue-cote', 1, 0), ('madder-hood', 1, 0), ('grey-hood', 1, 0)],
                     [('grey-cote', 1, 0), ('grey-wool-hose', 2, 0), ('blue-hood', 1, 0)]],
               {'russet-cote': (('wednesday',), 108), 'blue-cote': (('wednesday',), 108), 'grey-cote': (('wednesday',), 108),
                'wool-hose': (('monday',), 24), 'grey-wool-hose': (('monday',), 24)}, ['clothes'], []),
    'draper': (480, [[('linen-shirt', 2, 0), ('braies', 3, 0)]], {'linen-shirt': (('monday',), 36), 'braies': (('monday',), 12)}, [], []),
    'cutler': (384, [[('castile', 1, .1), ('scabbard', 1, 0), ('whetstone', 2, 0)], [('durham', 1, .2), ('scabbard', 2, 0), ('whetstone', 1, 0)]],
               {'scabbard': (('monday',), 12), 'whetstone': (('monday',), 3)}, ['sword', 'scabbard', 'tool'], ['sword', 'tool']),
}


DEALS['clothier'] = DEALS['draper']


def stock(people, days, rounds):
    """The chests of all who sell at a counter or at a stall."""
    trade, legs = {it['id']: it['work'][0] for it in people}, {it['id']: it['legs'] for it in days}
    seen, houses = {}, []
    kinds = tuple(ward+kind for ward in ('', *(it+'-' for it in WARDS)) for kind in ('sells-', 'stall-'))
    for it in rounds:
        sells = any(isinstance(leg['to'], str) and leg['to'].startswith(kinds) for leg in legs[it['work']])
        deal = DEALS.get(trade[it['who']]) if sells else None
        if deal is None:
            continue
        coins, choices, comes, buys, repairs = deal
        n = seen[trade[it['who']]] = seen.get(trade[it['who']], -1)+1
        has = choices[n % len(choices)]
        new = [dict(kind=kind, on=day, up_to=count, costs=int(np.ceil(comes[kind][1]*count)), basis='C')
               for kind, count, _ in has if kind in comes for day in comes[kind][0]]
        house = dict(who=it['who'], coins=coins, has=[dict(kind=k, count=c, **(dict(worn=w) if w else {})) for k, c, w in has], comes=new)
        houses.append(house | ({'buys': buys} if buys else {}) | ({'repairs': repairs} if repairs else {}) | dict(basis='C, after the trade'))
    return houses


def main():
    places = json.loads((LIFE/'york-places.json').read_text(encoding='utf8'))
    town = Town(places)
    talks, buys = town.of('market-talk')+town.of('talk')+['cross'], town.of('buy')
    holy = goes((talks, 2), first=(2.5, 5.), last=(9., 11.), stay=(.8, 1.8))
    # On a holy day the shops are shut, and those who sell there stay in.
    shut = lambda rng, bed, pick: [(0., bed), (12., bed)]
    always = lambda rng, bed, pick: [(0., 'bar-porter'), (12., 'bar-porter')]
    town.add('porter', 0, always, always)
    town.add('toll keeper', 0, stays('bar-toll'), holy)
    stalls = town.of('stall')
    for helper in (0, 1):
        for i, stall in enumerate(stalls):
            if helper and (town.size[stall] < 2 or i % 3):
                continue
            women, trade = TRADES[stall.split('-')[1]]
            town.add(trade, women, stays(stall), holy, outside=trade in ('gardener', 'potter', 'poulterer') and not helper)
    for i, cart in enumerate(town.of('wagon')):
        town.add('carter', 0, goes(([cart, cart.replace(cart[-1], str(1+(i+1) % 4)), 'talk-bar', 'well'], 4), first=(.5, 1.5), last=(7., 9.), stay=(1., 2.)), outside=True)
    for _ in range(2):
        town.add('swineherd', 0, stays('pen', ends=(8., 10.)), outside=True)
        town.add('market keeper', 0, stays('market-keeper', (.6, .9), (9.8, 10.2)), holy, ages=(35, 60))
        town.add('water carrier', 4, stays('water-round', (0., .5), (9., 10.5)), holy)
        town.add('watchman', 0, lambda rng, bed, pick: [(1., bed), (6., *pick(talks, 1)), (8., bed), (12.4, 'street-watch')], ages=(25, 50), office='serjeant')
    town.add('hawker', 5, stays('street-round', (.8, 1.2), (9.5, 10.5)), holy)
    for shop, trade in zip(town.of('shop')[2::4], SHOPS):
        inside = shop.replace('shop', 'sells')
        if inside in town.sells:
            town.add(town.sells[inside], 2, stays(inside), shut, shop=inside)
        else:
            town.add(trade, 2, stays(shop), holy)
    for i in range(40):
        trade = BUYERS[i % len(BUYERS)]
        # The walk through the quarter has room for two.
        walk = ['stroll'] if i % 20 == 7 else []
        women = 10 if trade in ONLY_WOMEN else 0
        ages = (45, 68) if trade == 'widow' else (20, 40) if trade in ('maidservant', 'squire', 'journeyman') else (22, 62)
        town.add(trade, women, goes((buys, 5), (talks, 2), (town.of('shop'), 2), (walk, 1)), holy, ages, outside=trade.startswith('country'))
    # They come last, so that all others keep their names.
    for inside, trade in town.sells.items():
        if not town.used[inside] and inside.startswith('sells-'):
            town.add(trade, BEHIND.get(trade, 1), stays(inside), shut, shop=inside)
    keepers(town, talks, holy)
    for ward in WARDS:
        if any(it.startswith(ward+'-') for it in town.ids):
            quarter(town, ward)
    if 'minster-church-walk' in town.ids:
        cathedral(town)
    town.rounds.sort(key=lambda it: it['who'] != town.people[0]['id'])

    def write(name, **what):
        text = json.dumps(what, indent=1, ensure_ascii=False)
        (LIFE/name).write_text(text+'\n', encoding='utf8', newline='\n')
    write('york-people.json',
          about='People of York, in the form of outsiders.json. Made by tools/city/crowd.py, so change them there. '
                'All of them are invented (C), with names that were common then.',
          outsiders=town.people)
    write('york-rounds.json',
          about='Where the people of York are at which hour, in the form of rounds.json. Made by tools/city/crowd.py, so '
                'change it there. No list of anybody\'s hours has come down to us.',
          days=town.days, rounds=town.rounds)
    houses = stock(town.people, town.days, town.rounds)
    write('york-stock.json',
          about='What the shops and stalls of York sell, in the form of the houses in stock.json. Made by tools/city/crowd.py, '
                'so change it there. The prices are those of the kinds (things/). How much each of them has is a guess.',
          houses=houses)
    women = sum(it['sex'] == 'f' for it in town.people)
    print(len(town.people), 'people,', len(houses), 'of them sell,', women, 'women,', len(town.days), 'days, fullest house', max(town.lodgers.values()))


if __name__ == '__main__':
    main()
