"""What one sees beside the road north besides its land: weeds where cattle and carts
stop, brambles at the edge of a wood, flocks on the open hills, and cairns that show
the way over the pass."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import ground as city_ground  # noqa: E402
import hem  # noqa: E402
import north  # noqa: E402
import stones  # noqa: E402
import weeds  # noqa: E402
from path import dice  # noqa: E402
from quick import blots  # noqa: E402
from weather import smooth  # noqa: E402

# Flocks: metres of the road, how far to the right, how wide they spread and how many
FLOCKS = [(720., 36., 13., 14), (1080., -38., 15., 20), (1310., 37., 12., 13), (1560., -34., 15., 17), (1640., 38., 16., 22), (1960., 35., 14., 14), (2500., -36., 12., 9)]
# Cairns on the pass: metres of the road, and how far to the right
CAIRNS = [(2850., -5.2), (2930., 4.8), (3010., 6.4), (3095., -5.0), (3230., 5.4), (3300., -6.0)]
# which weeds stand where: near a house, by the road through pastures, on the moor
NEAR = {'Nettle': .38, 'Dock': .20, 'Mugwort': .16, 'Mallow': .08, 'Fat hen': .10, 'Burdock': .08}
OPEN = {'Thistle': .32, 'Dock': .24, 'Ragwort': .18, 'Mugwort': .08, 'Nettle': .08, 'Dung': .10}


def settle(place, first, last):
    weeds_of(place)
    for s, off, wide, many in FLOCKS:
        if first < s < last:
            flock(place, s, off, wide, many)
    for s, off in CAIRNS:
        if first < s < last:
            cairn(place, s, off)


def weeds_of(place):
    from wildwood import choose, spots
    land = place.land
    for table, cell, salt, near in ((NEAR, .85, 3001, True), (OPEN, 1.9, 3011, False)):
        x, y, i, j = spots(cell, place.box(40.), salt)
        house, path = land.built(x, y)
        d = land.beside(x, y, 60.)
        on = ((house < 11.) & (house > .35) if near else (house > 9.) & (d < 32.)) & (d > .5) & (path > .4)
        x, y, i, j, house, d = (v[on] for v in (x, y, i, j, house, d))
        if not len(x):
            continue
        look = land.form(x, y)
        w = place.mixed(x, y)
        q = np.stack([x, y, 0.*x], 1)
        patch = smooth((blots(q, 5.5 if near else 13., salt+7)-.50)/.12)
        much = (.55*patch*smooth((12.-house)/8.) if near else .16*patch*(1.-w[:, north.NAMES.index('mounth')]))*(1.-.8*land.wooded(x, y, look['z']))
        on = (dice(i, j, salt+2) < much) & (look['bare'] < .45) & (look['stream'] < .2)
        x, y, i, j, z = (v[on] for v in (x, y, i, j, look['z']))
        dx, dy = land.slope(x, y, .3)
        kinds = choose((table, ), (1.+0.*x, ), dice(i, j, salt+3))
        for a, b, c, kind, k, m, u, v in zip(x, y, z, kinds, i, j, dx, dy):
            _, count, size = weeds.KINDS[kind]
            name = f'Weeds | {kind} {int(dice(k, m, salt+4)*count)+1:02}'
            place.prototype(name, lambda name=name: weeds.make(name)).append(
                [a, b, c-.02, 6.283*float(dice(k, m, salt+5)), size[0]+(size[1]-size[0])*float(dice(k, m, salt+6)), float(np.clip(u, -.8, .8)), float(np.clip(v, -.8, .8))])


def flock(place, s, off, wide, many):
    """Ewes that all graze more or less the same way."""
    land, rng = place.land, place.lone('flock', s)
    at = land.beside_road(s, off)
    way = rng.uniform(0., 6.28)
    left = many
    while left:
        p = at+rng.normal(0., 1., 2)*[wide, .6*wide]
        one = p[:, None]
        if land.beside(*one, 90.)[0] < 13. or land.beside(*one, 90.)[0] > rim(*one)[0]-3. or land.built(*one)[0][0] < 9. or land.wooded(*one, land.height(*one))[0] > .3 or min(q.out(*one)[0] for q in land.burns) < 4.:
            left -= rng.random() < .5
            continue
        k = int(rng.choice(4, p=[.42, .26, .14, .18]))
        name = ('Ewe grazes 1', 'Ewe grazes 2', 'Ewe looks', 'Ewe lies')[k]
        dx, dy = land.slope(*p, .5)
        place.prototype(name, lambda: hem.ewe(place.own('ewe', k), ('grazes', 'grazes', 'looks', 'lies')[k])).append(
            [*p, float(land.height(*p)), way+rng.normal(0., .9), rng.uniform(.80, 1.02), float(np.clip(dx, -.6, .6)), float(np.clip(dy, -.6, .6))])
        place.solid.append(city_ground.rectangle(p, (1., 0.), (.45, .45)))
        left -= 1


def cairn(place, s, off):
    """A heap that every traveller has laid a stone on."""
    land, rng = place.land, place.lone('cairn', s)
    at = land.beside_road(s, off)
    high = rng.uniform(.55, .95)
    k = 0
    while k < 9:
        z = high*k/9.
        r = .80*(1.-k/9.)**.8+.10
        n = max(1, int(6.4*r/.30))
        for a in rng.uniform(0., 6.28)+np.arange(n)*6.283/n:
            q = at+np.array([np.cos(a), np.sin(a)])*(r+rng.normal(0., .04))
            size = rng.uniform(.13, .20)*(1.-.35*k/9.)
            stones.block(place, *q, float(land.height(*q))+z+.35*size, size, float(rng.random()), float(rng.random()), float(rng.normal(0., .25)), float(rng.normal(0., .25)))
        k += 1
    place.solid.append(city_ground.rectangle(at, (1., 0.), (.85, .85)))


def rim(x, y):
    """How far from the middle of the road the thicket begins. For two hundred feet on
    both sides of a highway the underwood has to be gone, says a statute of 1285."""
    p = np.stack([x, y, 0.*x], 1)
    return np.clip(55.5+15.*(blots(p, 31., 3051)-.5)+5.*(blots(p, 7., 3052)-.5), 47., 61.)


# What the thicket is made of, in each of the six countries
THICK = ({'sloe': .26, 'thicket': .18, 'hazel': .22, 'holly': .14, 'thorn': .20}, {'sloe': .40, 'thicket': .18, 'thorn': .28, 'hazel': .14},
         {'sloe': .48, 'thicket': .14, 'thorn': .26, 'hazel': .12}, {'sloe': .28, 'hazel': .26, 'birch-low': .26, 'juniper': .20},
         {'juniper': .66, 'sallow': .22, 'birch-low': .12}, {'hazel': .34, 'holly': .24, 'birch-low': .20, 'juniper': .22})


def grown(piece):
    """Brambles and low thorns where a wood ends, and the thicket in which he gets stuck
    when he leaves the road too far."""
    land = piece.land
    p = lambda x, y: np.stack([x, y, 0.*x], 1)

    def deep(x, y):
        """How far in the thicket a spot lies."""
        d, s = land.road().at(x, y)
        return np.where(s > north.HEDGES+20., d-rim(x, y), -9.)

    def edge(x, y, look):
        w = land.wooded(x, y, look['z'])
        return smooth((w-.06)/.2)*smooth((.78-w)/.25)
    return [piece.stand(1.30, 74., 3041, lambda x, y, look, w: .97*(deep(x, y) > .9)*smooth((11.+5.*(blots(p(x, y), 19., 3053)-.5)-deep(x, y))/3.), THICK, (.55, 1.02), .05, 20.),
            piece.stand(1.7, 66., 3046, lambda x, y, look, w: .60*(1.-w[:, 4])*(abs(deep(x, y)-.6) < 1.1), {'bramble': 1.}, (.6, 1.2), .03, 20.),
            piece.stand(1.25, 60., 3021, lambda x, y, look, w: .55*edge(x, y, look)*smooth((blots(p(x, y), 7., 3022)-.46)/.1)*(1.-w[:, 4]), {'bramble': 1.}, (.6, 1.25), .03, 2.6),
            piece.stand(2.4, 60., 3031, lambda x, y, look, w: .26*edge(x, y, look)*smooth((blots(p(x, y), 15., 3032)-.48)/.1)*(1.-w[:, 4]), {'thorn': .4, 'hazel': .35, 'holly': .25}, (.30, .75), .06, 3.6)]


__all__ = ['settle', 'grown', 'rim']
