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
    'meat': (1, 'butcher'), 'candles': (4, 'chandler'), 'cloth': (3, 'clothier'),
}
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
        self.houses = [it['id'] for it in places['houses']]
        self.doors = {it['id']: np.array(it['bed'][0][0]) for it in places['houses']}
        self.at = {it['id']: np.array(it['at']) for it in places['places']}
        self.sells = {it['id']: it['sells'] for it in places['places'] if 'sells' in it}
        # So many have room on its doorstep.
        self.beds = {it['id']: len(it['bed'])-(it['id'] == 'york-5') for it in places['houses']}
        self.size = {it['id']: self.room(it) for it in places['places']}
        self.people, self.days, self.rounds, self.names = [], [], [], set()
        self.lodgers, self.strangers = dict.fromkeys(self.houses, 0), 0
        # How many people ever go to a place. More would not find room there.
        self.used, self.known = dict.fromkeys(self.ids, 0), {}

    @staticmethod
    def room(place):
        return 5 if 'ring' in place else 1 + len(place.get('others', []))

    def haunts(self, who, places, some, rng):
        """The places among these where somebody is known, the emptier ones first."""
        known, near = self.known.setdefault(who, set()), sorted(set(places))
        full = lambda it: self.used[it]/((4 if self.size[it] > 4 else 2)*self.size[it])
        by = {it: (it not in known, full(it)+.4*rng.random()) for it in near}
        mine = [it for it in sorted(near, key=by.get) if it in known or full(it) < 1.][:some]
        for it in mine:
            self.used[it] += it not in known
        known.update(mine)
        return mine

    def of(self, kind):
        return [it for it in self.ids if it.startswith(kind+'-') or it == kind]

    def lodges(self, n, shop=None):
        """Where somebody sleeps. Who keeps a shop lives behind it, and when he
        goes out he comes from the nearest door."""
        if shop:
            return min(self.houses, key=lambda it: np.hypot(*(self.doors[it]-self.at[shop])))
        free = [it for it in self.houses if self.lodgers[it] < self.beds[it]]
        return min(free, key=lambda it: (self.lodgers[it], (self.houses.index(it)*7+n) % len(self.houses)))

    def add(self, trade, women, day, rest=None, ages=(20, 62), outside=False, shop=None):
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
        if outside:
            streets = self.of('to')
            bed = streets[self.strangers % len(streets)]
            self.strangers += 1
        # Strangers too have a place on that doorstep, though they never go there.
        self.lodgers[home] += shop is None
        who = 'york-'+name.lower().replace(' ', '-')
        self.people.append(dict(
            id=who, name=name, called='the '+trade, sex='f' if woman else 'm', age=int(rng.integers(*ages)),
            house=None, work=[trade], offices=[], reads=trade in ('merchant', 'friar', 'vicar choral'),
            kin={}, basis='C, invented. The trade is one of the city (docs/history/york.md)'))
        whose = dict(who=who, work=who, lodges=home)
        pick = lambda places, some: self.haunts(who, places, some, rng)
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
        town.add('watchman', 0, lambda rng, bed, pick: [(1., bed), (6., *pick(talks, 1)), (8., bed), (12.4, 'street-watch')], ages=(25, 50))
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
        if not town.used[inside]:
            town.add(trade, BEHIND.get(trade, 1), stays(inside), shut, shop=inside)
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
    women = sum(it['sex'] == 'f' for it in town.people)
    print(len(town.people), 'people,', women, 'women,', len(town.days), 'days, fullest house', max(town.lodgers.values()))


if __name__ == '__main__':
    main()
