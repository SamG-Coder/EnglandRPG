"""Loose stones: those that lie on the shingle and in the turf, those that fell
from the cliffs, and the rough paving of the courts."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import boulders  # noqa: E402
import kit  # noqa: E402
import rubblework as rubble  # noqa: E402
import strone  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

PATCH, PAVINGS = .55, 5                 # half the width of a piece of paving, and how many there are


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
        n = int(u*boulders.MANY)
        place.prototype(f'Shore stone {n:02}', lambda n=n: red(place.own('shore stone', n), n)).append(
            [a, b, c-sink*s, 6.283*w, float(np.clip(s/boulders.SIZE, .11, 3.9)), float(np.clip(gx, -most, most)), float(np.clip(gy, -most, most))])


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
    d, f = boulders.ball(2)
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
        v = d*np.array([r*long, r/long**.3, r*.72])*(1.+.35*(noise(d+k, .8, 1401)-.5)[:, None])
        c, s = np.cos(turn), np.sin(turn)
        v = np.column_stack([v[:, 0]*c-v[:, 1]*s, v[:, 0]*s+v[:, 1]*c, v[:, 2]])
        # worn flat by feet and hooves
        top = r*rng.uniform(.30, .46)
        v[:, 2] = np.where(v[:, 2] > top, top+.22*(v[:, 2]-top), v[:, 2])
        rim = np.hypot(x, y)/PATCH
        v += [x, y, -.30*r+.004-.035*max(rim-.6, 0.)/.4]
        face = v[:, 2] > -.05
        g = f[face[f].any(1)]
        use, g = np.unique(g, return_inverse=True)
        w, n, uv, g = boulders.skin(v[use], g.reshape(-1, 3), rng, 1.)
        tone = rubble.TONES[rng.integers(len(rubble.TONES))]*np.exp(rng.normal(0., .16))*np.exp(.5*(noise(w, .03, 1402)-.5))[:, None]
        tone = .66*tone*(.45+.55*smooth((w[:, 2]+.010)/.02))[:, None]
        m.add(w, n, uv, tone, 'crag', g, .82)
    return m


def pave(place, line, half, share=1.):
    """Paving along a line in the courts, with holes where stones are gone."""
    line = np.asarray(line, float)
    d = np.linalg.norm(np.diff(line, axis=0), axis=1)
    m = np.concatenate([[0.], np.cumsum(d)])
    rng = place.lone('paving', *np.round(line[0], 1))
    step = PATCH*1.22
    for s in np.arange(0., m[-1], step):
        o = np.array([np.interp(s, m, line[:, k]) for k in (0, 1)])
        e = np.array([np.interp(min(s+.1, m[-1]), m, line[:, k])-np.interp(min(s+.1, m[-1])-.1, m, line[:, k]) for k in (0, 1)])
        e /= max(np.hypot(*e), 1e-6)
        side = np.array([-e[1], e[0]])
        n = max(1, int(round(2.*half/step)))
        for k in range(n):
            q = o+side*((k+.5)*2.*half/n-half)+rng.normal(0., .06, 2)
            p = np.array([[*q, 0.]])
            if blots(p, 2.6, 1411)[0]*.6+blots(p, .9, 1412)[0]*.4 > .34+.34*share:
                continue
            v = int(rng.integers(PAVINGS))
            z = float(place.land.height(*q))
            dx, dy = place.land.slope(*q, .5)
            place.prototype(f'Cobbles {v}', lambda v=v: paving(place.own('cobbles', v))).append([*q, z+.004, rng.uniform(0., 6.28), rng.uniform(.94, 1.1), float(dx), float(dy)])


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
    spread(place, .34, (-120., 100., -150., 130.), 1431, lambda x, y, look: shingle(x, y, look), (.035, .16))
    spread(place, .8, (-480., 100., -240., 520.), 1441, lambda x, y, look: shingle(x, y, look)*(1.-.0*x), (.05, .34))
    # what has fallen from the cliffs
    def fallen(x, y, look):
        z = level(look)
        steep = land.rock.at('steep', x, y)
        foot = smooth((z+1.3)/.5)*smooth((3.4-z)/1.2)
        return foot*smooth((np.maximum(steep, .3)-.32)/.3)*(np.abs(land.rock.at('share', x, y)) > .3)
    rows = spread(place, 1.25, (-60., 78., -118., 70.), 1451, lambda x, y, look: .55*fallen(x, y, look), (.14, .85), 2.0, .30)
    place.fallen = rows
    # the courts and the slopes: here and there one, and more where it is worn
    def court(x, y, look):
        free = np.ones(len(x), bool)
        for ring, _ in strone.ROOMS:
            free &= strone.signed(ring, x, y) < 0.
        return look['court']*(.10+.50*look['bare'])*free
    spread(place, .42, (-46., 56., -80., 46.), 1461, court, (.028, .085), 3.)
    spread(place, 3.1, (-420., 92., -226., 505.), 1471, lambda x, y, look: .28*(look['z'] > 1.5)*(look['court'] < .1)*(.4+2.*look['bare']), (.05, .42), 3., .35)
