"""Say who lives at Urquhart and where each of them is at every hour.

    python tools/highlands/people.py out/highlands/urquhart/urquhart.json [--story FILE]

It takes the beds, the stools and the doors from the scene and writes
highlands-people.json, highlands-places.json and highlands-rounds.json in
assets/life, always the same for the same scene. Nobody of them stands in a
document: the rolls name the keeper, Sir Robert Chisholm, and he is not here.
The names are those of the north in charters of the time."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import glen  # noqa: E402
import strone  # noqa: E402

LIFE = HERE.parents[1]/'assets/life'
# Id, name, what they call him, sex, age, house, and his trade.
PEOPLE = [
    ('north-fergus', 'Fergus Mor', 'the porter', 'm', 44, 'garrison', 'keeps the gate and the bridge'),
    ('north-malcolm', 'Malcolm Beg', 'the old serjeant', 'm', 57, 'garrison', 'has the watch and the keys at night'),
    ('north-gillanders', 'Gillanders', 'the guard on the bridge', 'm', 29, 'garrison', 'stands guard'),
    ('north-angus', 'Angus of Cluanie', 'the guard on the wall', 'm', 35, 'garrison', 'walks the north wall'),
    ('north-colin', 'Colin Roy', 'the red guard', 'm', 24, 'garrison', 'walks the west wall'),
    ('north-mariota', 'Mariota', 'the cook', 'f', 48, 'kitchen-loft', 'cooks for the castle'),
    ('north-nechtan', 'Nechtan', 'the kitchen boy', 'm', 17, 'kitchen-loft', 'carries water and peat to the kitchen'),
    ('north-donald', 'Donald', 'the groom', 'm', 31, 'garrison', 'sees to the horses'),
    ('north-gilbert', 'Gilbert Gow', 'the smith', 'm', 46, 'smith', 'mends iron in the castle and in the glen'),
    ('north-affrica', 'Affrica', "the smith's wife", 'f', 41, 'smith', 'brews and spins'),
    ('north-iain', 'Iain', "the smith's man", 'm', 22, 'smith', 'strikes for the smith'),
    ('north-finlay', 'Finlay', 'the herdsman', 'm', 41, 'herds', 'herds the cattle of the houses'),
    ('north-eva', 'Eva', "the herdsman's wife", 'f', 37, 'herds', 'milks, and makes butter and cheese'),
    ('north-christina', 'Christina', "the boatman's wife", 'f', 33, 'boatman', 'mends nets and dries fish'),
    ('north-eoghan', 'Eoghan', 'the old man with the ponies', 'm', 63, 'ponies', 'lets ponies to travellers'),
    ('north-derbail', 'Derbail', "the old man's daughter", 'f', 21, 'ponies', 'fetches the ponies from the hill'),
    ('north-ferquhard', 'Ferquhard', 'the peat cutter', 'm', 38, 'croft-2', 'cuts and carries peat'),
    ('north-marjory', 'Marjory', "the peat cutter's wife", 'f', 34, 'croft-2', 'digs, spins and carries'),
    ('north-ethoc', 'Ethoc', 'the old woman above the bay', 'f', 66, 'croft-4', 'knows herbs, and lays out the dead'),
    ('north-patrick', 'Patrick', 'the young fisherman', 'm', 20, 'croft-4', 'fishes on the loch'),
]
# Days: from which hour after sunrise he is where. Several places mean one or another of them.
DAYS = {
    'north-fergus': [(0., 'gate-porter'), (6., 'hall-low'), (6.8, 'gate-porter'), (12., 'guard-room'), (14.2, 'bed')],
    'north-malcolm': [(.6, 'nether-talk'), (2.5, 'north-walk'), (4., 'nether-talk'), (6., 'hall-low'), (7., 'guard-room'), (9., 'gate-porter'), (10.5, 'nether-talk'), (12., 'hall-low'), (13.5, 'bed')],
    'north-gillanders': [(.2, 'bridge-guard'), (5.8, 'hall-low'), (6.8, 'bridge-guard'), (11.8, 'hall-low'), (13., 'guard-room'), (14.4, 'bed')],
    'north-angus': [(.4, 'north-walk'), (6.2, 'hall-low'), (7., 'north-walk'), (12.2, 'hall-low'), (13.6, 'bed')],
    'north-colin': [(-.4, 'west-walk'), (5.4, 'hall-low'), (6.4, ['nether-talk', 'smithy-talk']), (8.2, 'west-walk'), (12.4, 'hall-low'), (13.8, 'bed')],
    'north-mariota': [(-.8, 'kitchen-fire'), (2., 'kitchen-table'), (4.4, 'kitchen-fire'), (6.6, 'kitchen-table'), (8., ['kitchen-door', 'nether-talk']), (9.2, 'kitchen-fire'), (12.6, 'kitchen-table'), (14., 'bed')],
    'north-nechtan': [(-.6, 'kitchen-wood'), (1., 'landing-water'), (2.4, 'kitchen-table'), (4., 'landing-water'), (5.2, 'kitchen-wood'), (7., 'landing-water'), (8.4, 'kitchen-door'), (9.6, 'kitchen-wood'), (13.8, 'bed')],
    'north-donald': [(-.3, 'stable-work'), (3., 'stable-door'), (4.4, 'stable-work'), (6., 'hall-low'), (7., 'stable-work'), (9.8, ['stable-door', 'smithy-talk']), (11.2, 'stable-work'), (12.4, 'hall-low'), (14., 'bed')],
    'north-gilbert': [(.8, 'smithy-anvil'), (5.9, 'smithy-talk'), (6.8, 'smithy-anvil'), (11.2, 'table'), (13.6, 'bed')],
    'north-affrica': [(.4, 'yard'), (2., 'burn-washing'), (4., 'table'), (6.4, 'yard'), (8.6, ['well-talk', 'yard']), (10.4, 'table'), (13.4, 'bed')],
    'north-iain': [(.8, 'smithy-bellows'), (5.9, 'smithy-talk'), (6.8, 'smithy-bellows'), (11.2, 'table'), (13., ['well-talk', 'table']), (13.8, 'bed')],
    'north-finlay': [(-.4, 'yard'), (.6, 'cattle-low'), (5.8, 'cattle-rest'), (6.8, 'cattle-high'), (11., 'yard'), (12., 'table'), (13.6, 'bed')],
    'north-eva': [(-.6, 'yard'), (.8, 'table'), (2.6, 'yard'), (4.4, 'kale'), (6., 'table'), (7.4, ['well-talk', 'kale']), (9.6, 'yard'), (11.6, 'table'), (13.6, 'bed')],
    'north-christina': [(.4, 'nets'), (3.4, 'table'), (4.8, 'nets'), (6.4, 'table'), (7.6, ['well-talk', 'nets']), (9.4, 'nets'), (11., 'table'), (13.4, 'bed')],
    'north-eoghan': [(1., 'yard'), (3., 'ponies-by-road'), (6., 'table'), (7.2, 'ponies-by-road'), (10., 'well-talk'), (11., 'table'), (13., 'bed')],
    'north-derbail': [(-.2, 'ponies-by-road'), (2.4, 'yard'), (4., 'burn-washing'), (6., 'table'), (7., 'ponies-by-road'), (9.6, ['well-talk', 'yard']), (11.2, 'table'), (13.4, 'bed')],
    'north-ferquhard': [(.4, 'peats'), (5.8, 'cattle-rest'), (6.8, 'peats'), (11., 'yard'), (11.8, 'table'), (13.6, 'bed')],
    'north-marjory': [(.2, 'yard'), (1.6, 'kale'), (4.2, 'table'), (6.6, 'peats'), (9.8, 'yard'), (11.4, 'table'), (13.6, 'bed')],
    'north-ethoc': [(1.4, 'yard'), (3.6, 'herbs'), (5.8, 'table'), (7.4, 'well-talk'), (9.8, 'yard'), (10.8, 'table'), (12.8, 'bed')],
    'north-patrick': [(-.6, 'boats'), (4.8, 'nets'), (6.2, 'table'), (7.2, 'boats'), (10.8, 'nets'), (12., 'table'), (13.6, 'bed')],
}
# On Sundays and holy days all hear mass and work as little as they can.
REST = {
    'castle': [(0., '='), (2.4, 'chapel-people'), (3.6, 'nether-talk'), (6., 'hall-low'), (8., '='), (12., 'hall-low'), (13.8, 'bed')],
    'houses': [(.4, 'yard'), (2., 'chapel-people'), (3.6, 'nether-talk'), (5.6, 'table'), (8., 'well-talk'), (10.4, 'yard'), (11.6, 'table'), (13.6, 'bed')],
}
CASTLE = 'garrison', 'kitchen-loft'
WEEK = 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'


def comes(kind, days, up_to, costs):
    return [dict(kind=kind, on=day, up_to=up_to, costs=costs, basis='C') for day in days]


# What they sell for coins, and what they burn. Coins were rare there, so nobody has many (R).
STOCK = [
    dict(who='north-mariota', coins=60, has=[dict(kind='loaf', count=8), dict(kind='salt-beef', count=4), dict(kind='ale-cup', count=8)], comes=comes('loaf', WEEK, 8, 7)+comes('salt-beef', ('monday', 'thursday'), 4, 8)+comes('ale-cup', ('tuesday', 'friday'), 8, 6),
         fuel=dict(room=8, burns=3, on=['monday', 'wednesday', 'friday'], basis='R, the kitchen of a castle takes fuel. C how much'), basis='C, she sells what the household does not eat'),
    dict(who='north-eva', coins=16, has=[dict(kind='cheese', count=4)], comes=comes('cheese', ('tuesday', 'saturday'), 4, 6), basis='R, cattle and their milk were what the glen lived on'),
    dict(who='north-affrica', coins=24, has=[dict(kind='ale-cup', count=8), dict(kind='loaf', count=3)], comes=comes('ale-cup', ('wednesday', 'saturday'), 8, 6)+comes('loaf', ('monday', 'thursday'), 3, 3), basis='R, wives brewed'),
    dict(who='north-gilbert', coins=48, buys=['sword', 'scabbard', 'tool'], repairs=['sword', 'tool'], has=[dict(kind='hatchet', count=1), dict(kind='whetstone', count=2)], comes=comes('whetstone', ('saturday', ), 2, 2), basis='C, a smith repairs what iron there is'),
    dict(who='north-derbail', coins=12, buys=['clothes'], basis='C'),
]
# The people of the story who live here. They stand in assets/story, so their days go there too:
# --story FILE writes them. Who, where he sleeps, and his hours.
STORY = {
    'ruari': ('ewen', [(-.6, 'yard'), (.4, 'cattle-high'), (5.8, 'cattle-rest'), (6.8, 'cattle-low'), (10.8, 'yard'), (11.8, 'table'), (13.4, 'bed')]),
    'mor': ('ewen', [(1.2, 'table'), (3., 'yard'), (5.6, 'table'), (8., ['well-talk', 'yard']), (9.6, 'table'), (12.6, 'bed')]),
    'ewen': ('ewen', [(-.4, 'cattle-low'), (5.8, 'cattle-rest'), (6.8, 'ponies-by-road'), (10., 'yard'), (11.8, 'table'), (13.6, 'bed')]),
    'adam': ('adam', [(.2, 'west-walk'), (3.4, 'yard'), (5.8, 'hall-low'), (7., 'north-walk'), (10.6, 'yard'), (11.6, 'table'), (13.8, 'bed')]),
    'muriel': ('adam', [(-.2, 'yard'), (1.4, 'stable-door'), (3., 'table'), (5., 'landing-water'), (6.4, 'table'), (8.6, ['kitchen-door', 'yard']), (10.6, 'table'), (13.4, 'bed')]),
    'duncan': ('garrison', [(.8, 'hall-roll'), (3., 'nether-talk'), (4.4, 'gate-porter'), (5.8, 'hall-low'), (7., 'hall-roll'), (10., 'nether-talk'), (12., 'hall-low'), (13.6, 'bed')]),
    'maurice': ('garrison', [(-.2, 'chapel-altar'), (1.2, 'hall-roll'), (5.6, 'hall-low'), (6.6, 'hall-roll'), (10.2, 'chapel-altar'), (11.6, 'hall-low'), (13., 'bed')]),
}
# where hazel is cut for rods, about: the next free spot is taken
HAZEL = [(-183., 116.), (-206., 128.), (-172., 74.), (-226., 78.), (-150., -52.), (-60., 178.), (-128., 236.), (-196., 236.)]


class Scene:
    """Points of the scene by the axes of the things that stand there."""

    def __init__(self, path, land=None):
        site = json.loads(Path(path).read_text(encoding="utf8"))['site']
        self.seats = {s['id']: s for s in site['seats']}
        self.known = {s['house'] for s in site['seats']}
        self.land = land or glen.Glen()
        lo, self.pitch = np.array(site['lower']), site['pitch']
        self.lower, nx, ny = lo, *site['shape']
        high = site.get('height_mm')
        if high is None:
            high = Path(path).with_suffix('.heights')
            high = np.fromfile(high, '<i2' if high.stat().st_size == 2*nx*ny else '<i4')
        self.z = np.array(high, float).reshape(ny, nx).T/1000.
        shut = np.zeros((nx, ny), bool)
        for a, b, c, d in np.array(site['barriers']+site.get('deep', []), float):
            i, j = np.maximum(np.floor((np.array([a, b])-lo)/self.pitch).astype(int), 0), np.ceil((np.array([c, d])-lo)/self.pitch).astype(int)
            shut[i[0]:j[0]+1, i[1]:j[1]+1] = True
        self.free = ndimage.distance_transform_edt(~shut)*self.pitch
        gx, gy = np.gradient(ndimage.gaussian_filter(self.z, 2.), self.pitch)
        self.fall = gx, gy

    def spot(self, x, y, room=1.7, most=.34):
        """The next place to a point that is free all round and not steep, and the way uphill."""
        i, j = np.where((self.free > room) & (np.hypot(*self.fall) < most))
        k = np.argmin(np.hypot(self.lower[0]+i*self.pitch-x, self.lower[1]+j*self.pitch-y))
        i, j = i[k], j[k]
        up = np.array([self.fall[0][i, j], self.fall[1][i, j]])
        return [self.flat(self.lower+np.array([i, j])*self.pitch), self.flat(up/max(np.hypot(*up), 1e-6))]

    def seat(self, *names):
        """Where one stands before these seats, and the side he looks to there."""
        return [[self.flat(self.seats[n]['feet']), self.flat(self.seats[n]['front'])] for n in names]

    @staticmethod
    def flat(p):
        return [round(float(v), 2) for v in p[:2]]

    def by(self, k, u, v, look):
        """A point beside a house in its own axes: x along it, y to its back."""
        at, d, _, _, _, _ = self.land.steads[k]
        s = np.array([-d[1], d[0]])
        way = look[0]*d+look[1]*s
        return [self.flat(at+u*d+v*s), self.flat(way/np.hypot(*way))]


def door_of(k, long):
    """Where the door of a house is along it: the same numbers as in steading.py."""
    import build as city_build
    rng = city_build.City.lone(type('P', (), dict(seed=SEED))(), 'house', k)
    rng.uniform(1.36, 1.52)
    return rng.uniform(-.17, -.04)*long


SEED = None


def main(path):
    global SEED
    import build as city_build
    SEED = city_build.City.seed if hasattr(city_build.City, 'seed') else 1369
    scene = Scene(path)
    homes = scene.land.steads
    names = {0: 'boatman', 1: 'croft-2', 2: 'ponies', 3: 'croft-4', 4: 'ewen', 5: 'herds', 6: 'smith', len(homes)-1: 'adam'}
    houses = []
    for k, name in names.items():
        long, deep = homes[k][3:5]
        x = door_of(k, long)
        front = -.5*deep
        yard = [scene.by(k, x+a, front-b, way) for a, b, way in ((1.0, 1.6, (-.3, 1.)), (-1.3, 1.9, (.4, 1.)), (2.4, 2.2, (-1., .3)), (-2.6, 1.5, (1., .1)))]
        if name in scene.known:
            beds = [s for s in (f'{name}-bed-1', f'{name}-bed-2') if s in scene.seats]
            stools = [s for s in (f'{name}-bench-1', f'{name}-stool-1', f'{name}-bench-2', f'{name}-stool-2', f'{name}-stool-3') if s in scene.seats]
            row = dict(id=name, bed=scene.seat(*beds), table=scene.seat(*stools), yard=yard, basis='C, one of the houses outside the ditch' if name != 'adam' else 'C, a small house in the upper court')
        else:
            step = [scene.by(k, x+a, front-.75-b, (0., 1.)) for a, b in ((0., 0.), (.7, .1), (-.7, .1), (.35, .8))]
            row = dict(id=name, bed=step, table=step, yard=yard, basis='C, one of the houses outside the ditch. Nobody sees its inside, the spots are on its doorstep')
        houses.append(row)
    beds = [f'lodging-bed-{n+1}' for n in range(8)]
    low = [f'hall-long-{s}-{n}' for s in ('a', 'b') for n in (2, 3, 4, 1, 5)]
    houses.append(dict(id='garrison', bed=scene.seat(*beds), table=scene.seat(*low), yard=[[[8., -10.], [.4, -.9]]], basis='R, the men of the castle slept in one of its houses. C which'))
    houses.append(dict(id='kitchen-loft', bed=[[[24.6, -14.4], [-.1, 1.]], [[25.6, -14.3], [-.1, 1.]]], table=scene.seat('kitchen-stool'), yard=[[[20.6, -10.4], [0., 1.]]], basis='C, whoever cooks sleeps where it is warm'))
    x = lambda *p: [round(float(v), 2) for v in p]
    gate = strone.CAUSEWAY.points[:, :2]
    d = (gate[2]-gate[1])/np.hypot(*(gate[2]-gate[1]))
    side = np.array([d[1], -d[0]])
    walk = lambda a, b, t, off=-1.15: x(*(np.array(a)+(np.array(b)-np.array(a))*t+off*np.array([(np.array(b)-a)[1], -(np.array(b)-a)[0]])/np.hypot(*(np.array(b)-a))))
    out = lambda a, b: x(*(np.array([(np.array(b)-a)[1], -(np.array(b)-a)[0]])/np.hypot(*(np.array(b)-a))))
    n, w = strone.NORTH, strone.WEST
    places = [
        dict(id='gate-porter', at=x(-2.2, 2.6), faces=x(*-d), does='work', basis='R, a porter kept the gate of every castle'),
        dict(id='bridge-guard', at=x(*(gate[1]-d*1.9+side*1.05)), faces=x(*(-d+.2*side)), does='watch', basis='R, a guard at the outer end of the bridge'),
        dict(id='guard-room', at=scene.seat('guard-stool')[0][0], faces=scene.seat('guard-stool')[0][1], does='rest', others=scene.seat('guard-bench-1', 'guard-bench-2'), basis='R'),
        dict(id='nether-talk', at=x(12.4, -7.2), faces=x(1., .1), ring=1.0, does='rest', basis='C'),
        dict(id='north-walk', at=walk(n[1], n[2], .75), faces=out(n[1], n[2]), does='watch', basis='R, a watch on the wall over the road',
             then=[[walk(n[0], n[1], .55), out(n[0], n[1])], [walk(n[2], n[3], .35), out(n[2], n[3])], [walk(n[2], n[3], .85), out(n[2], n[3])]], every=7.),
        dict(id='west-walk', at=walk(w[1], w[2], .55), faces=out(w[1], w[2]), does='watch', basis='R', then=[[walk(w[1], w[2], .25), out(w[1], w[2])]], every=9.),
        dict(id='hall-low', at=scene.seat('hall-long-a-3')[0][0], faces=scene.seat('hall-long-a-3')[0][1], does='eat', others=scene.seat('hall-long-b-3', 'hall-long-a-2', 'hall-long-b-2', 'hall-long-a-4', 'hall-long-b-4', 'hall-long-a-1', 'hall-long-b-1'),
             basis='R, the household ate in the hall'),
        dict(id='hall-roll', at=scene.seat('hall-high-left')[0][0], faces=scene.seat('hall-high-left')[0][1], does='work', basis='R, somebody wrote the accounts that the Exchequer had'),
        dict(id='chapel-altar', at=x(20.0, 11.1), faces=x(.55, .83), does='pray', basis='R'),
        dict(id='chapel-people', at=x(17.4, 7.2), faces=x(.55, .83), does='pray', row=4, next=x(.62, -.42), back=x(-.45, -.70), basis='R'),
        dict(id='kitchen-fire', at=x(24.15, -17.6), faces=x(.98, -.2), does='work', basis='R'),
        dict(id='kitchen-table', at=x(21.4, -16.4), faces=x(.1, -1.), does='work', others=[[x(20.6, -20.2), x(-.1, 1.)]], basis='R'),
        dict(id='kitchen-wood', at=x(27.6, -20.2), faces=x(1., -.3), does='work', basis='R'),
        dict(id='kitchen-door', at=x(22.6, -11.2), faces=x(.1, 1.), does='rest', basis='C'),
        dict(id='landing-water', at=x(33.4, -40.4), faces=x(.7, -.7), does='work', basis='R, the castle has no known well, so water came from the loch'),
        dict(id='smithy-anvil', at=x(1.8, -40.9), faces=x(.95, .2), does='work', basis='C, a workshop in the upper court'),
        dict(id='smithy-bellows', at=x(2.2, -38.8), faces=x(.7, -.7), does='work', basis='C'),
        dict(id='smithy-talk', at=x(-1.8, -42.2), faces=x(1., .2), ring=.9, does='rest', basis='C'),
        dict(id='stable-work', at=x(-13.0, -68.6), faces=x(-.1, -1.), does='work', basis='C, a stable in the upper court', then=[[x(-16.2, -68.4), x(-.1, -1.)], [x(-10.4, -68.8), x(-.1, -1.)]], every=8.),
        dict(id='stable-door', at=x(-13.4, -66.0), faces=x(.2, 1.), does='rest', basis='C'),
        dict(id='nets', at=scene.by(0, 5.6, -5.2, (-1., .2))[0], faces=scene.by(0, 0., 0., (-1., .2))[1], does='work', others=[scene.by(0, 5.4, -6.4, (-1., .3))], basis='C, nets dried by the bay'),
        dict(id='boats', at=x(-17.6, 93.1), faces=x(.9, .4), does='work', basis='R, boats lay in the bay'),
        dict(id='well-talk', at=x(-104.5, 101.0), faces=x(1., .2), ring=1.1, does='rest', basis='C, where the ways of the houses meet'),
        dict(id='burn-washing', at=x(-41.6, 82.4), faces=x(.7, .7), does='work', others=[[x(-43.2, 83.8), x(.7, .6)]], basis='C, washing by the loch'),
        dict(id='kale', at=scene.by(5, 11.7, -5.6, (0., 1.))[0], faces=scene.by(5, 0., 0., (0., 1.))[1], does='work', others=[scene.by(5, 13.4, -5.7, (0., 1.))], basis='C'),
        dict(id='peats', at=x(-176., 46.), faces=x(-.8, .4), does='work', others=[[x(-178.4, 48.2), x(-.5, .8)]], basis='R, peat was cut above the fields'),
        dict(id='cattle-low', at=x(-72., 120.), faces=x(1., .2), does='work', basis='R', then=[[x(-60., 134.), x(.8, .5)], [x(-84., 152.), x(-.4, 1.)]], every=26.),
        dict(id='cattle-high', at=x(-196., 160.), faces=x(1., .3), does='work', basis='R', then=[[x(-184., 184.), x(.4, 1.)], [x(-214., 176.), x(1., 0.)]], every=26.),
        dict(id='cattle-rest', at=x(-128., 104.), faces=x(.8, -.6), ring=.9, does='rest', basis='C'),
        dict(id='ponies-by-road', at=x(-128., 176.), faces=x(1., .1), does='work', others=[[x(-130.4, 180.2), x(1., -.2)]], basis='C'),
        dict(id='shieling', at=scene.by(len(strone.HOMES), 0., -4.2, (0., -1.))[0], faces=scene.by(len(strone.HOMES), 0., 0., (0., -1.))[1], ring=1.6, does='work', basis='R, summer huts are in charters from the 1100s on. C where'),
        dict(id='march-gate', at=x(-463.2, 386.0), faces=x(-1., 0.), does='watch', basis='C, the gap in the dyke'),
        dict(id='herbs', at=x(-206., 104.), faces=x(-.8, .6), does='work', basis='C'),
    ]
    for place in places:
        if 'house' in place or place['id'].startswith(('hall', 'guard', 'chapel', 'kitchen', 'smithy', 'north-walk', 'west-walk')):
            continue
        for row in [place, *place.get('others', []), *place.get('then', [])]:
            at = row['at'] if isinstance(row, dict) else row[0]
            new = scene.spot(*at, room=.45, most=.9)[0]
            if np.hypot(*(np.array(new)-at)) > .6:
                print('moved', place['id'], at, new)
            at[:] = new
    simple = lambda way: [[round(float(a), 2), round(float(b), 2)] for a, b in np.asarray(way, float)[:, :2]]
    lanes = [('The road from the glen', simple(strone.WAYS[0][0])), ('Over the bridge into the nether court', simple(np.concatenate([gate, [[0., 0.], [3.5, -2.6], [9., -6.]]]))),
             ('Down to the bay', simple(strone.WAYS[1][0])), ('To the water gate', simple(np.concatenate([[[9., -6.], [4., -13.]], np.array(strone.WAYS[2][0])]))),
             ('Past the houses', simple(strone.WAYS[3][0])), ('Up the slope', simple(strone.WAYS[4][0])), ('To the summer huts', simple(strone.WAYS[5][0])), ('Through the nether court', simple(strone.WAYS[6][0])),
             ('To the upper court', simple(strone.WAYS[7][0])), ('Up to the mound', simple(strone.WAYS[8][0]))]
    people = [dict(id=i, name=name, called=called, sex=sex, age=age, **{'from': 'Glen Urquhart'}, house=house, work=[work], offices=[], reads=False, kin={},
                   basis='C, invented. No list of the people of the castle in 1369 is known') for i, name, called, sex, age, house, work in PEOPLE]
    of = {p['id']: p['house'] for p in people}
    days, rounds = [], []
    leg = lambda rows, own: [{'from': h, 'to': own if to == '=' else to} for h, to in rows]
    for who, rows in DAYS.items():
        first = next(to for _, to in rows)
        own = first if isinstance(first, str) else first[0]
        days.append(dict(id=who, basis=f'C, the day of {dict((p["id"], p["called"]) for p in people)[who]}', legs=leg(rows, own)))
        days.append(dict(id=f'{who}-holy', basis='R, mass and rest. C for the hours', legs=leg(REST['castle' if of[who] in CASTLE else 'houses'], own)))
        rounds.append(dict(who=who, work=who, rest=f'{who}-holy'))

    def write(name, **what):
        (LIFE/f'highlands-{name}.json').write_text(json.dumps(what, indent=1, ensure_ascii=False)+'\n', encoding='utf-8', newline='\n')
    write('people', about='People of Urquhart, in the form of outsiders.json. Made by tools/highlands/people.py, so change them there. All of them are invented (C), with names of the north from charters of the time (R).', outsiders=people)
    write('places', about='Where people of Urquhart are, and the lanes between, in the form of places.json. Made by tools/highlands/people.py from the scene, so change it there. Metres east and north of the middle of the gate passage. '
          'The basis says R for reconstruction and C for something we decided. docs/history/highlands.md has the sources.', lanes=[dict(name=a, points=b) for a, b in lanes], houses=houses, places=places)
    write('rounds', about='The days of the people of Urquhart, in the form of rounds.json. Made by tools/highlands/people.py, so change it there. No list of anybody\'s hours has come down to us.', days=days, rounds=rounds)
    write('stock', about='What people of Urquhart sell and buy, in the form of the houses in stock.json. Made by tools/highlands/people.py, so change it there. The prices are those of the kinds (things/). How much each of them has is a guess.', houses=STOCK)
    stools = [scene.spot(*q) for q in HAZEL]
    write('wood', about='Hazel that he may cut on the slope of Urquhart, in the form of wood.json. Made by tools/highlands/people.py, so change it there.',
          stools=[dict(id=f'glen-{k+1}', at=at, faces=way, basis='C, hazel stood on the lower slopes (R), and the castle burnt a great deal of wood') for k, (at, way) in enumerate(stools)])
    if '--story' in sys.argv:
        days = [dict(id=who, basis='C', legs=leg(rows, rows[0][1])) for who, (_, rows) in STORY.items()]
        rounds = [dict(who=who, work=who, rest=who, lodges=home) for who, (home, _) in STORY.items()]
        Path(sys.argv[sys.argv.index('--story')+1]).write_text(json.dumps(dict(urquhart=dict(places=[], days=days, rounds=rounds)), indent=1)+'\n', encoding='utf-8', newline='\n')
    print(len(people), 'people', len(places), 'places', len(houses), 'houses')
    return places, houses


if __name__ == '__main__':
    main(sys.argv[1])
