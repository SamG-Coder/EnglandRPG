"""Where the road north goes over a river: a bridge of stone over the Wear, one of
oak over the Tay, and fords. And the banks of all of them, with gravel, stones,
rushes and alders. docs/history/highland-road.md has the bridges of the time."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import bridge  # noqa: E402
import ground as city_ground  # noqa: E402
import hulls  # noqa: E402
import kit  # noqa: E402
import spans  # noqa: E402
import stones  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

PIERS = 7.3                      # from one pier of oak to the next


def settle(place, first, last):
    for q in place.land.burns:
        if first-60. < q.s < last+60.:
            shingle(place, q)
        if first < q.s < last:
            if q.over:
                dict(stone=arched, oak=timber)[q.over](place, q)
            elif q.boat:
                ferry(place, q)


def level(q):
    return float(q.level[len(q.level)//2])


def arched(place, q):
    """Three arches with a parapet on both sides."""
    land = place.land
    a, b = (land.beside_road(q.s+s*q.span, 0.) for s in (-1., 1.))
    high = lambda x, y: land.height(x, y)
    under = SimpleNamespace(height=high, water=None, beds=lambda _, x, y: np.full(len(x), level(q)), deep=lambda x, y: high(x, y))
    it = spans.Span('Wear', (a, b), 1.95, .85, 3, under)
    place.part('Bridge | stone', it.mesh(place.lone('stone bridge')))
    walks(place, it.a, it.d, it.long, it.half, lambda s: float(it.rises(s)))
    for side in (-1., 1.):
        c = it.a+it.d*.5*it.long+it.b*side*(it.half+.5*spans.WALL)
        place.solid.append(city_ground.rectangle(c, it.d, (.5*it.long, .5*spans.WALL+.04)))


def timber(place, q):
    """Oak on piers of stone, as wide as a cart."""
    land = place.land
    a, b = (land.beside_road(q.s+s*q.span, 0.) for s in (-1., 1.))
    d = kit.unit(b-a)
    deck = level(q)+q.lift
    n = int(2.*q.span/PIERS)
    piers = tuple((k-.5*(n-2))*2.*q.span/n for k in range(n-1))
    mesh = bridge.make(place.lone('timber bridge'), -q.lift, 1., 1., q.span, piers)
    place.part('Bridge | oak', mesh.placed((*(.5*(a+b)), deck), d))
    walks(place, a-d*.4, d, 2.*q.span+.8, bridge.WIDE, lambda s: deck)
    side = np.array([-d[1], d[0]])
    for s in (-1., 1.):
        place.solid.append(city_ground.rectangle(.5*(a+b)+s*(bridge.WIDE+.10)*side, d, (q.span+.2, .10)))


def walks(place, a, d, long, half, high):
    """What he goes on, in pieces that rise and fall with it."""
    side = np.array([-d[1], d[0]])
    s = np.linspace(-.1, long+.1, max(2, int(long/1.2)))
    for u, v in zip(s[:-1], s[1:]):
        ring = [a+d*u-half*side, a+d*u+half*side, a+d*v+half*side, a+d*v-half*side]
        place.levels.append(([tuple(p) for p in ring], high(u), high(v)))


def ferry(place, q):
    """The flat boat that takes the carts, at the near bank."""
    land = place.land
    at = land.beside_road(q.s-q.half+.6, -4.6)
    ahead = kit.unit(land.beside_road(q.s, 0.)-land.beside_road(q.s-q.half, 0.))
    mesh = hulls.boat(place.lone('ferry'), 8.6, 2.6, .78, 6)
    place.part('Ferry', mesh.placed((*at, level(q)), ahead))
    place.solid.append(city_ground.rectangle(at, ahead, (4.3, 1.3)))


def shingle(place, q, reach=95.):
    """Gravel and stones where the water has left them: most at its edge and on the
    bars, larger ones in the bed."""
    from wildwood import spots
    p = q.at[len(q.at)//2]
    box = p[0]-reach, p[0]+reach, p[1]-reach, p[1]+reach
    for cell, salt, size, much in ((.40, 2901, (.035, .12), 1.), (1.5, 2911, (.12, .46), .55)):
        x, y, i, j = spots(cell, box, salt, .48)
        out = q.out(x, y)
        on = (out < 6.) & (out > -3.4) & (np.hypot(x-p[0], y-p[1]) < reach)
        x, y, i, j, out = (v[on] for v in (x, y, i, j, out))
        bar = smooth((blots(np.stack([x, y, 0.*x], 1), 11., salt+5)-.38)/.2)
        want = much*(.80*smooth((2.6-out)/2.2)*smooth((out+1.4)/1.)*(.35+.65*bar)+.22*smooth((-out-.6)/1.)+.10*smooth((6.-out)/3.))
        d, s = place.land.road().at(x, y)
        # On the ford the large ones have been taken out of the way.
        own = (dice(i, j, salt+2) < want) & ((d > 2.4) | (cell < 1.))
        if q.over:
            own &= (d > 3.2) | (abs(s-q.s) > q.span+1.)
        x, y, i, j, d = (v[own] for v in (x, y, i, j, d))
        r = size[0]*(size[1]/size[0])**(dice(i, j, salt+3)**2.)
        r = np.where(d < 2.6, np.minimum(r, .07), r)
        stones.lay(place, np.stack([x, y, r, dice(i, j, salt+4), dice(i, j, salt+6)], 1), .28)
        for a, b, c, e in zip(x, y, r, d):
            if c > .24 and e < 64.:
                place.solid.append(city_ground.rectangle((a, b), (1., 0.), (.75*c, .65*c)))


def grown(piece):
    """What stands on the banks: rushes in the wet, alders and sallows behind them."""
    land = piece.land
    out = lambda x, y: np.min([q.out(x, y) for q in land.burns], 0)
    p = lambda x, y: np.stack([x, y, 0.*x], 1)
    band = lambda v, a, b, c, d: smooth((v-a)/(b-a))*smooth((d-v)/(d-c))
    clear = lambda x, y: ~land.spanned(x, y, 5.)
    reeds = lambda x, y, look, w: .85*band(out(x, y), .9, 1.5, 3., 5.5)*smooth((blots(p(x, y), 8., 2921)-.42)/.10)*clear(x, y)
    trees = lambda x, y, look, w: .62*band(out(x, y), 3.6, 5., 11., 17.)*smooth((blots(p(x, y), 31., 2931)-.46)/.10)*clear(x, y)
    return [piece.stand(.38, 90., 2921, reeds, {'rush': 1.}, (.40, .95), .02, 1.2),
            piece.stand(3.4, 300., 2931, trees, {'alder': .62, 'sallow': .26, 'birch-gold': .12}, (.55, 1.12), .1, 6.)]


__all__ = ['settle', 'grown', 'noise']
