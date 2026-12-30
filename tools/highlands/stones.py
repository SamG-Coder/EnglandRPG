"""Loose stones: those that lie on the shingle and in the turf, those that fell
from the cliffs, and the rough paving of the courts."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import boulders  # noqa: E402
import fallen  # noqa: E402
import kit  # noqa: E402
import rubblework as rubble  # noqa: E402
import strone  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

PATCH, PAVINGS = .55, 7                 # half the width of a piece of paving, and how many there are


def red(rng, k):
    """A stone of this shore: the shape is that of the river's, the colour is not."""
    m = boulders.boulder(rng, k)
    v, _ = m.arrays()
    tone = rubble.TONES[int(rng.integers(len(rubble.TONES)))]*.84
    own = v[:, 6:9].mean(0)
    grey = v[:, 6:9].mean(1, keepdims=True)/own.mean()
    v[:, 6:9] = np.clip(tone*grey**.85, .012, .8)
    v[:, 12] = kit.KIND['crag']
    return m


def lay(place, rows, sink=.22, most=.9):
    """Stones at these places: x, y, half their length, and two numbers of chance."""
    if not len(rows):
        return
    x, y, r, one, two = rows.T
    z = place.land.height(x, y)
    dx, dy = place.land.slope(x, y, .3)
    for a, b, c, s, u, w, gx, gy in zip(x, y, z, r, one, two, dx, dy):
        if s > .13:
            # the larger ones have come from the cliffs, some of them long ago
            block(place, a, b, c-sink*s*.6, s, u, w, .8*gx, .8*gy)
            continue
        n = int(u*boulders.MANY)
        place.prototype(f'Shore stone {n:02}', lambda n=n: red(place.own('shore stone', n), n)).append(
            [a, b, c-sink*s, 6.283*w, float(np.clip(s/boulders.SIZE, .11, 3.9)), float(np.clip(gx, -most, most)), float(np.clip(gy, -most, most))])


def cobble(place, x, y, z, r, one, two):
    """One rounded stone, laid by hand on something level."""
    n = int(one*boulders.MANY)
    place.prototype(f'Shore stone {n:02}', lambda: red(place.own('shore stone', n), n)).append([x, y, z, 6.283*two, r/boulders.SIZE, 0., 0.])


def block(place, x, y, z, s, one, two, dx=0., dy=0.):
    """One of the blocks of fallen.py, half its length being s, as it lies at such a height."""
    # few of them have lain long enough in one place to be white
    kind = 'wet' if z < .05 else 'white' if z < 1.9 and one*13.7 % 1. < .38 else 'dry'
    v = int(one*fallen.LIES[kind][0])
    place.prototype(f'Fallen {kind} {v}', lambda: fallen.block(place.own('fallen', kind, v), v+10*list(fallen.LIES).index(kind), kind)).append(
        [x, y, z, 6.2831*two, s/fallen.SIZE, float(np.clip(dx, -.8, .8)), float(np.clip(dy, -.8, .8))])


def spread(place, cell, box, salt, much, size, power=2.4, sink=.22):
    """Stones over a piece of land. much says how likely one lies at a place, size
    is from the smallest to the largest half length."""
    from wildwood import spots
    x, y, i, j = spots(cell, box, salt, .48)
    look = place.land.form(x, y)
    on = dice(i, j, salt+2) < much(x, y, look)
    x, y, i, j = (v[on] for v in (x, y, i, j))
    r = size[0]*(size[1]/size[0])**(dice(i, j, salt+3)**power)
    rows = np.stack([x, y, r, dice(i, j, salt+4), dice(i, j, salt+5)], 1)
    lay(place, rows, sink)
    return rows


def paving(rng):
    """Cobbles of the shore set in earth, as much as two hands can reach."""
    m = kit.Mesh()
    balls = {q: boulders.ball(q) for q in (2, 3)}
    at = []
    while len(at) < 1500:
        q = rng.uniform(-PATCH, PATCH, 2)
        # the large ones first, the small ones fill what is left
        r = rng.uniform(.058, .092) if len(at) < 260 else rng.uniform(.022, .05)
        if np.hypot(*q) > PATCH*(.86+.14*np.sin(3.*np.arctan2(q[1], q[0])+1.)) or any(np.hypot(*(q-p[:2])) < .97*(r+p[2]) for p in at):
            at.append((9., 9., 0.))
            continue
        at.append((*q, r))
    k = 0
    for x, y, r in at:
        if r <= 0.:
            continue
        k += 1
        turn, long = rng.uniform(0., 6.28), rng.uniform(1., 1.35)
        d, f = balls[3 if r > .045 else 2]
        v = d*np.array([r*long, r/long**.3, r*.72])*(1.+.35*(noise(d+k, .8, 1401)-.5)[:, None])
        c, s = np.cos(turn), np.sin(turn)
        v = np.column_stack([v[:, 0]*c-v[:, 1]*s, v[:, 0]*s+v[:, 1]*c, v[:, 2]])
        # worn flat by feet and hooves
        top = r*rng.uniform(.30, .46)
        v[:, 2] = np.where(v[:, 2] > top, top+.22*(v[:, 2]-top), v[:, 2])
        rim = np.hypot(x, y)/PATCH
        # trodden into the earth, so that not more than two fingers of it stand out
        v += [x, y, rng.uniform(.004, .017)-top-.035*max(rim-.6, 0.)/.4]
        face = v[:, 2] > -.05
        g = f[face[f].any(1)]
        use, g = np.unique(g, return_inverse=True)
        w, n, uv, g = boulders.skin(v[use], g.reshape(-1, 3), rng, 1.)
        tone = rubble.TONES[rng.integers(len(rubble.TONES))]*np.exp(rng.normal(0., .16))*np.exp(.5*(noise(w, .03, 1402)-.5))[:, None]
        tone = .66*tone*(.45+.55*smooth((w[:, 2]+.010)/.02))[:, None]
        m.add(w, n, uv, tone, 'crag', g, .82)
    return m


def pave(place, lines, half):
    """Paving along the paths of the courts. In the middle it is whole. At its sides
    the stones sink into the earth, and here and there a few have gone down."""
    from path import dice as chance
    step = PATCH*1.10
    done = getattr(place, 'paved', None)
    if done is None:
        done = place.paved = set()
    for line in lines:
        line = np.asarray(line, float)
        # every place on a net of its own gets one piece at the most, so that paths may meet
        lo, hi = line.min(0)-half-1., line.max(0)+half+1.
        i, j = (v.ravel() for v in np.meshgrid(np.arange(int(lo[0]//step), int(hi[0]//step)+2), np.arange(int(lo[1]//step), int(hi[1]//step)+2), indexing='ij'))
        x, y = (i+.5*(j % 2)+.16*(chance(i, j, 1413)-.5))*step, (j+.16*(chance(i, j, 1414)-.5))*step
        off = abs(strone.Line(line).near(x, y)[1])
        p = np.stack([x, y, 0.*x], 1)
        rim = half*(1.+.22*(blots(p, 2.3, 1411)-.5))-off
        on = (rim > -.30) & ((place.land.rock.court(x, y) > .35) | (np.hypot(x, y) < 5.5))
        for ring, _ in strone.ROOMS[:1]+strone.ROOMS[1:2]+strone.ROOMS[3:]:
            on &= strone.signed(ring, x, y) < -.12
        x, y, i, j, rim, p = (v[on] for v in (x, y, i, j, rim, p))
        sunk = .050*smooth((.22-rim)/.50)+.010*smooth((blots(p, 1.7, 1412)-.66)/.14)
        z, dx, dy, over = seat(place.land, x, y, .42)
        for a, b, c, d, e, f, g, h in zip(x, y, z, sunk+.25*over, i, j, dx, dy):
            if (int(e), int(f)) in done:
                continue
            done.add((int(e), int(f)))
            v = int(chance(e, f, 1415)*PAVINGS)
            place.prototype(f'Cobbles {v}', lambda v=v: paving(place.own('cobbles', v))).append(
                [a, b, c+.006-d, 6.2831*float(chance(e, f, 1416)), .96+.12*float(chance(e, f, 1417)), float(np.clip(g, -1.3, 1.3)), float(np.clip(h, -1.3, 1.3))])


def seat(land, x, y, r):
    """How a flat piece of this width lies on the land: height, slopes, and how far
    its rim would hang in the air at the worst place."""
    turn = np.arange(8)*.7853982
    rim = np.stack([land.height(x+r*np.cos(a), y+r*np.sin(a)) for a in turn], 1)
    z = .5*rim.mean(1)+.5*land.height(x, y)
    dx, dy = 2.*(rim*np.cos(turn)).mean(1)/r, 2.*(rim*np.sin(turn)).mean(1)/r
    over = z[:, None]+r*(dx[:, None]*np.cos(turn)+dy[:, None]*np.sin(turn))-rim
    return z, dx, dy, over.max(1)


def beaches(place, box):
    """Shingle along the water, stone beside stone, where the shore is not too
    steep for it. Up the bank it thins out and sinks into the turf. Where the bank
    bends the pieces are small, and so are the stones: waves drop those there."""
    from wildwood import spun
    land, step = place.land, fallen.WIDE*1.18
    n = [np.arange(int(np.floor(a/step)), int(np.ceil(b/step))+1) for a, b in (box[:2], box[2:])]
    i, j = (v.ravel() for v in np.meshgrid(*n, indexing='ij'))
    x, y = (i+.5*(j % 2)+.30*(dice(i, j, 1481)-.5))*step, (j*.87+.30*(dice(i, j, 1482)-.5))*step
    near = np.hypot(x, y) < 560.
    z = np.full(len(x), 99.)
    z[near] = land.base(x[near], y[near])
    z[land.rock.court(x, y) > -9e3] = 0.
    x, y, i, j = (v[abs(z) < 2.6] for v in (x, y, i, j))
    size = np.ones(len(x))
    z, dx, dy, over = seat(land, x, y, .52)
    bent = over > .022
    a, b, c, d = x[bent], y[bent], i[bent], j[bent]
    few = [(a+(u+.5*(dice(c, d, 1501+k)-.5))*.29, b+(v+.5*(dice(c, d, 1511+k)-.5))*.29, c*3+k, d*3+k*k) for k, (u, v) in enumerate(((0., 0.), (1., .35), (-.35, 1.), (-1., -.35), (.35, -1.), (1.05, -.95), (-1.05, .95)))]
    x, y, i, j = (np.concatenate([v[~bent], *(q[k] for q in few)]) for k, v in enumerate((x, y, i, j)))
    size = np.concatenate([size[~bent], np.full(7*len(a), .46)])
    z, dx, dy, over = (np.concatenate([v[~bent], w]) for v, w in zip((z, dx, dy, over), seat(land, x[-7*len(a):], y[-7*len(a):], .25)))
    p = np.stack([x, y, 0.*x], 1)
    high = 1.30+.70*(blots(p, 5.5, 1483)-.5)+.40*(blots(p, 1.9, 1484)-.5)
    rim = np.minimum((high-z)/.22, (z+.95)/.2)
    on = (rim > 0.) & (np.hypot(dx, dy) < .75) & (land.rock.at('held', x, y) < .30)
    for at, way, long, wide in place.keels:
        u, v = (x-at[0])*way[0]+(y-at[1])*way[1], (y-at[1])*way[0]-(x-at[0])*way[1]
        on &= (abs(u) > long) | (abs(v) > wide)
    sink = .05*(1.-np.minimum(rim, 1.))+.6*over
    for a, b, c, d, e, f, g, h, s in zip(*(v[on] for v in (x, y, z, sink, i, j, dx, dy, size))):
        # waves leave the coarse ones on top
        k = int(np.clip((c+.55)/1.5+.55*(dice(e, f, 1485)-.5), 0., .999)*4)+4*int(dice(e, f, 1486) < .5)
        place.prototype(f'Shingle {k}', lambda k=k: fallen.beach(place.own('shingle', k), k)).append(
            [a, b, c+.004-d, 6.2831*float(spun(e, f)), s*(.94+.14*float(dice(e, f, 1488))), float(np.clip(g, -1.3, 1.3)), float(np.clip(h, -1.3, 1.3))])
    print('shingle', int(on.sum()), 'pieces', int((on & (size < 1.)).sum()), 'of them small', flush=True)


def blocks(place):
    """What has fallen from the cliffs lies at their foot, half in the gravel or in
    the earth, and no block lies on another."""
    rock, land = place.land.rock, place.land
    lo, hi, step = np.array([-62., -112.]), np.array([78., 74.]), .8
    i, j = (v.ravel() for v in np.meshgrid(*(np.arange(int(a/step), int(b/step)) for a, b in zip(lo, hi)), indexing='ij'))
    x, y = (i+.7*(dice(i, j, 1491)-.5))*step, (j+.7*(dice(i, j, 1492)-.5))*step
    # how much bare rock stands above a place
    over = np.max([rock.at('held', x+r*np.cos(a), y+r*np.sin(a))*(rock.at('z', x+r*np.cos(a), y+r*np.sin(a)) > rock.at('z', x, y)+.55*r)
                   for r in (1., 2., 3.2) for a in np.arange(0., 6.28, .785)], 0)
    z = land.height(x, y)
    dx, dy = land.slope(x, y, .5)
    lies = smooth((z+1.25)/.5)*smooth((3.6-z)/1.6)
    on = (dice(i, j, 1493) < .75*smooth((blots(np.stack([x, y, 0.*x], 1), 4.2, 1498)-.40)/.16)*lies*smooth((over-.3)/.4)) & (rock.at('held', x, y) < .25) & (np.hypot(dx, dy) < 1.) & (rock.court(x, y) < -1.)
    x, y, z, dx, dy, i, j = (v[on] for v in (x, y, z, dx, dy, i, j))
    size = .10*(1.05/.10)**(dice(i, j, 1494)**2.2)
    kept = []
    for k in np.argsort(-size):
        if all(np.hypot(x[k]-x[m], y[k]-y[m]) > .74*(size[k]+size[m]) for m in kept):
            kept.append(k)
    rows = []
    for k in kept:
        s = float(size[k])
        block(place, x[k], y[k], z[k]+.10*s, s, float(dice(i[k], j[k], 1496)), float(dice(i[k], j[k], 1497)), .7*dx[k], .7*dy[k])
        rows.append((x[k], y[k], s, 0., 0.))
    print('fallen blocks', len(rows), flush=True)
    return np.array(rows).reshape(-1, 5)


def shore(place):
    """Along the loch, at the foot of the cliffs and in the bare rock of the ditch."""
    land = place.land
    level = lambda look: look['z']
    near = lambda x, y: np.hypot(np.asarray(x)-10., np.asarray(y)+10.) < 330.
    # shingle: many small ones, thicker in bands where the waves have left them
    def shingle(x, y, look):
        z = level(look)
        band = smooth((z+.75)/.35)*smooth((1.15-z)/.35)
        p = np.stack([x, y, 0.*x], 1)
        return band*(.30+.75*smooth((blots(p, 3.4, 1421)-.40)/.2))*near(x, y)
    spread(place, .46, (-120., 100., -150., 130.), 1431, lambda x, y, look: .55*shingle(x, y, look)*(land.rock.at('held', x, y) < .05), (.035, .13), 2.8)
    spread(place, .9, (-480., 100., -240., 520.), 1441, lambda x, y, look: .7*shingle(x, y, look), (.05, .30))
    # what has crumbled from the rock lies in its clefts
    cleft = lambda x, y, look: .62*(land.rock.at('held', x, y) > .3)*(land.rock.at('lies', x, y) < .4)*smooth((blots(np.stack([x, y, 0.*x], 1), 2.6, 1455)-.34)/.2)
    spread(place, .42, (-60., 78., -118., 70.), 1451, cleft, (.035, .125), 2.2, .3)
    beaches(place, (-130., 100., -150., 505.))
    place.fallen = blocks(place)
    # the courts and the slopes: here and there one, and more where it is worn
    def court(x, y, look):
        free = np.ones(len(x), bool)
        for ring, _ in strone.ROOMS:
            free &= strone.signed(ring, x, y) < 0.
        return look['court']*(.10+.50*look['bare'])*free
    spread(place, .42, (-46., 56., -80., 46.), 1461, court, (.028, .085), 3.)
    spread(place, 3.1, (-420., 92., -226., 505.), 1471, lambda x, y, look: .28*(look['z'] > 1.5)*(look['court'] < .1)*(.4+2.*look['bare']), (.05, .42), 3., .35)
