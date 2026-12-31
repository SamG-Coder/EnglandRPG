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
import stone  # noqa: E402
import stones  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

PIERS = 7.3                      # from one pier of oak to the next
# Light that a metre of it takes away: brown from the peat of the hills.
TAKES = np.array([.75, 1.30, 2.90])
# The sandstone of the Wear, two hundred years in the smoke of rain and moss.
BUFF, MOSS, LICHEN = np.array([.265, .205, .138]), np.array([.060, .072, .026]), np.array([.36, .355, .295])


def water(mesh, q, height):
    """The sheet of a river. It says how deep it is, for one looks into it."""
    n, wide = len(q.at), 1.9*q.half
    u = np.linspace(-wide, wide, int(2.*wide/.9)+1)
    side = np.stack([-q.way[:, 1], q.way[:, 0]], 1)
    x, y = (q.at[:, None, k]+side[:, None, k]*u for k in (0, 1))
    z = np.broadcast_to(q.level[:, None]-.015, x.shape)
    deep = z.ravel()-height(x.ravel(), y.ravel())
    k = len(u)
    i = np.add.outer(np.arange(n-1)*k, np.arange(k-1)).ravel()
    f = np.concatenate([np.stack([i, i+k, i+k+1], 1), np.stack([i, i+k+1, i+1], 1)])
    f = f[(deep[f] > -.6).any(1)]
    p = np.stack([x, y, z], -1).reshape(-1, 3)
    turned = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])[:, 2] < 0.
    f[turned] = f[turned][:, ::-1]
    # Where it runs over the shallows it is rougher than in the deep.
    s = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)
    rough = .17+.14*smooth((.5-deep)/.4)+.10*(noise(s, 13., q.seed+7)-.5)
    use, f = np.unique(f, return_inverse=True)
    mesh.add(p[use], np.broadcast_to(kit.UP, (len(use), 3)), p[use, :2]*1.7, np.tile(TAKES, (len(use), 1)), 'ruffle',
             f.reshape(-1, 3), rough[use], np.clip((.30-deep[use])/.40, 0., 1.))


def aged(mesh, level, line, only=None):
    """Clean stone of York as that of the Wear, with everything that has grown on it.
    line says how far a point lies from the middle of the street, and how high over it,
    only which kinds of surface are stone."""
    v, f = mesh.arrays()
    v, was = v.copy(), v
    p, up = v[:, :3], np.clip(v[:, 5], 0., 1.)
    off, over = line(p)
    street = smooth((.12-abs(over))/.06)*smooth((2.0-off)/.1)
    tone = v[:, 6:9]*BUFF/stone.LIME*np.exp(.55*(noise(p, 2.3, 2941)-.5)+.35*(noise(p, .5, 2942)-.5))[:, None]
    # Black where the rain runs down, most under the coping and at the water.
    run = noise(p*[1., 1., .16], .32, 2943)
    tone *= (1.-.50*(1.-up)*smooth((run-.48)/.16)-.25*smooth((level+1.1-p[:, 2])/.9))[:, None]
    mix = lambda t, c, w: t+(c*np.exp(.5*(noise(p, .11, 2945)-.5))[:, None]-t)*w[:, None]
    tone = mix(tone, LICHEN, .75*smooth((noise(p, .16, 2946)-.60)/.05)*smooth((noise(p, 1.4, 2947)-.40)/.2)*(.35+.65*up)*(1.-street))
    damp = .8*smooth((noise(p, .34, 2948)-.56)/.10)*(.25+.75*up)+.55*smooth((level+.7-p[:, 2]+.5*(noise(p, .5, 2949)-.5))/.5)
    tone = mix(tone, MOSS, np.clip(damp, 0., .85)*(1.-street))
    # Earth from hooves and wheels lies on the street, thick at its sides.
    earth = np.array([.105, .078, .054])
    tone = mix(tone, earth, street*np.clip(.30+.75*smooth((noise(p, .8, 2950)-.42)/.18)+.5*smooth((off-1.2)/.6), 0., .93))
    v[:, 6:9] = tone
    v[:, 9] = np.maximum(v[:, 9], .82)
    if only:
        wood = ~np.isin(was[:, 12].astype(int), [kit.KIND[k] for k in only])
        v[wood] = was[wood]
    out = kit.Mesh()
    out.parts, out.faces, out.count, out.ledges = [v], [f], len(v), mesh.ledges
    return out


def settle(place, first, last):
    for q in place.land.burns:
        if first-60. < q.s < last+60.:
            shingle(place, q)
            for side in (-1., 1.):
                weir(place, q, side)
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
    along = lambda p: (p[:, :2]-it.a)@it.d
    line = lambda p: (abs((p[:, :2]-it.a)@it.b), p[:, 2]-it.rises(along(p)))
    place.part('Bridge | stone', aged(it.mesh(place.lone('stone bridge')), level(q), line))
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
    away = lambda p: (np.full(len(p), 9.), np.full(len(p), 9.))
    place.part('Bridge | oak', aged(mesh.placed((*(.5*(a+b)), deck), d), level(q), away, ('limestone', 'lime_mortar')))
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


def weir(place, q, side):
    """Stakes and wattle across the river, with a gap where a trap for salmon hangs.
    In 1365 the people of Stirling pulled down such ones of the monks."""
    land = place.land
    mid = len(q.at)//2
    k = np.arange(len(q.at)) if side > 0. else np.arange(len(q.at))[::-1]
    k = k[(k-mid)*side > 0]
    far, _ = land.road().at(*q.at[k].T)
    k = int(k[np.argmax(far > 49.)])
    at, way = q.at[k], q.way[k]
    across = np.array([-way[1], way[0]])
    wide = q.half*1.3+1.6
    # Both halves lean against the stream and leave a gap in the middle.
    for half in (-1., 1.):
        a, b = at+across*half*.45+way*.32*wide, at+across*half*wide
        d = kit.unit(b-a)
        long = float(np.linalg.norm(b-a))
        n = int(round(long/1.75))
        for i in range(n):
            place.hurdle(a+(b-a)*(i+.5)/n, d, long/n/1.80)
        place.solid.append(city_ground.rectangle(.5*(a+b), d, (.5*long, .12)))
    place.solid.append(city_ground.rectangle(at+way*.32*wide, across, (.6, .12)))
    # Stones hold its foot against the stream.
    rng = place.lone('weir', q.s, side)
    t = rng.uniform(-1., 1., int(14*wide))
    p = at+across*(t*wide)[:, None]+way*((1.-abs(t))*.32*wide+rng.normal(.15, .28, len(t)))[:, None]
    stones.lay(place, np.column_stack([p, rng.uniform(.08, .24, len(t)), rng.random((len(t), 2))]), .25)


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
        want = much*(.80*smooth((2.6-out)/2.2)*smooth((out+1.4)/1.)*(.35+.65*bar)+.50*smooth((-out-.6)/1.)+.10*smooth((6.-out)/3.))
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
