"""What grows by the way: trees and bushes by the ground they stand on, the
hedges of the two sunk lanes, thickets, ferns and grass.

Every choice belongs to its own small square of land. So the same bush stands at
the same place, whichever part of the land is made."""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import floor  # noqa: E402
import way  # noqa: E402
from land import PROFILE  # noqa: E402
from weather import noise, smooth  # noqa: E402

# half the thickness of a stem that stops a man, at scale one
STEMS = {'oak': .34, 'elm': .30, 'elm-young': .19, 'ash': .27, 'ash-young': .13, 'birch': .15, 'alder': .18,
         'holly': .16, 'willow': .24, 'salix': .20, 'sallow': .22, 'rowan': .15, 'hazel': .30, 'thorn': .22,
         'thorn-open': .16, 'sloe': .18, 'elder': .14, 'thicket': .30}


def dice(i, j, salt):
    """A number from zero to one that belongs to a square."""
    h = (np.asarray(i, 'i8')*374761393+np.asarray(j, 'i8')*668265263+salt*1274126177) & 0xffffffff
    h = ((h ^ (h >> 13))*1274126177) & 0xffffffff
    h = ((h ^ (h >> 16))*2246822519) & 0xffffffff
    return ((h ^ (h >> 13)) & 0xffffff)/16777216.


def squares(cell, near, far, salt, stretch=(0., 1e9), jitter=.36):
    """One spot in every square whose middle lies so far from the road."""
    p = way.ROAD.points
    s = way.ROAD.metres
    p = p[(s >= stretch[0]-far) & (s <= stretch[1]+far)]
    lo, hi = np.floor((p.min(0)-far)/cell).astype(int), np.ceil((p.max(0)+far)/cell).astype(int)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]), indexing='ij'))
    x = (i+.5+jitter*2.*(dice(i, j, salt)-.5))*cell
    y = (j+.5+jitter*2.*(dice(i, j, salt+1)-.5))*cell
    d, run = way.ROAD.near(x, y)
    on = (abs(d) >= near) & (abs(d) < far) & (run >= stretch[0]) & (run <= stretch[1])
    return x[on], y[on], d[on], run[on], i[on], j[on]


def choose(shares, r):
    """The name of a kind for each number, by the shares of each spot."""
    names = list(shares)
    w = np.stack([np.broadcast_to(shares[n], r.shape) for n in names], 1).astype(float)
    w = np.cumsum(np.maximum(w, 0.), 1)
    w /= np.maximum(w[:, -1:], 1e-9)
    return np.array(names, dtype=object)[np.minimum((r[:, None] > w).sum(1), len(names)-1)]


def halves(s):
    return np.interp(s, PROFILE[:, 0], PROFILE[:, 1])


def reach(s):
    """How far from the road he can go before a thicket, a bank or water stops
    him."""
    A, B = way.A, way.B
    rows = np.array([(0., 3.4), (A[1]-10., 3.), (A[2]+8., 3.), (A[3]-12., 3.4), (A[3]+14., 14.), (A[3]+50., 34.),
                     (way.BROW-60., 38.), (way.BROW, 24.), (way.BROW+60., 15.), (way.FOOT-60., 17.), (way.FOOT+40., 28.),
                     (way.MEADOW-30., 32.), (way.MEADOW+30., 38.), (way.BRIDGE+20., 38.), (B[0]-10., 30.), (B[0]+22., 9.),
                     (B[1]-14., 3.), (B[2]+22., 3.), (B[3]-14., 3.2), (B[3]+8., 5.), (B[4], 5.4)])
    return np.interp(s, rows[:, 0], rows[:, 1])


def lane(s):
    """Where the road is one of the two sunk lanes, from none to all."""
    A, B = way.A, way.B
    return np.maximum(smooth((s-6.)/8.)*smooth((A[3]-4.-s)/8.), smooth((s-B[0]-14.)/9.)*smooth((B[3]+12.-s)/9.))


def edge(x, y, s):
    """The same as reach, but nowhere a smooth line."""
    p = np.stack([x, y, 0.*x], 1)
    r = reach(s)
    wild = np.clip((r-3.4)/12., 0., 1.)
    return r+wild*(9.*(noise(p, 17., 101)-.5)+4.*(noise(p, 6., 102)-.5))


class Grown:
    """The plants of the whole land, as arrays."""

    def __init__(self):
        self.rows = []

    def add(self, kind, x, y, scale, turn, lift):
        self.rows.append((np.asarray(kind, object), x, y, scale, turn, np.broadcast_to(lift, np.shape(x))))

    def arrays(self):
        return [np.concatenate([np.asarray(r[k]) for r in self.rows]) for k in range(6)]


def grow(land, stretch=(0., 1e9)):
    """Everything with a stem. stretch is the part of the road for which it is
    asked."""
    g = Grown()
    A, B = way.A, way.B

    def sizes(i, j, salt, low, high):
        return low+(high-low)*dice(i, j, salt), 2.*np.pi*dice(i, j, salt+7)

    # the trees of the woods
    for cell, near, far, salt in ((5.8, 0., 120., 1), (8.6, 120., 520., 31)):
        x, y, d, s, i, j = squares(cell, near, far, salt, stretch)
        wood = land.wooded(x, y)
        a = abs(d)
        z = land.base(x, y)
        p = np.stack([x, y, 0.*x], 1)
        crowd, sort = noise(p, 31., 103), noise(p, 23., 104)
        # A law of 1285 wants the ground beside a highway clear between the great
        # trees. Here that has been done now and then.
        apart = (1.-.95*land.light(x, y))*(.50+.45*smooth((a-9.)/22.))*(1.-.35*lane(s))
        on = (dice(i, j, salt+2) < wood*apart*np.clip(.72+.7*(crowd-.35), .4, .95)) & (a > halves(s)+1.5)
        on &= (a > halves(s)+2.8) | (lane(s) < .5)
        x, y, s, i, j, z, sort, wood, a = (v[on] for v in (x, y, s, i, j, z, sort, wood, a))
        slope = smooth((z+14.)/16.)                          # the chalk slope
        last = s > way.BRIDGE
        wet = smooth((-41.-z)/4.)*~last
        kinds = choose({'ash': .44*slope+.10*(1.-slope), 'ash-young': .16*slope+.05,
                        'elm': .15*slope, 'elm-young': .13*slope,
                        'oak': .10*slope+(1.-slope)*(.20+.55*smooth((sort-.38)/.2)),
                        'birch': (1.-slope)*(.10+.55*smooth((.45-sort)/.2)), 'holly': .05+.06*(1.-slope),
                        'alder': 1.9*wet, 'salix': .5*wet, 'rowan': .03}, dice(i, j, salt+3))
        size, turn = sizes(i, j, salt+4, .74, 1.26)
        g.add(kinds, x, y, size, turn, -.12)

    # the bushes under them, thick at the edges of the wood
    x, y, d, s, i, j = squares(2.7, 0., 95., 51, stretch)
    wood = land.wooded(x, y)
    p = np.stack([x, y, 0.*x], 1)
    brim = 4.*wood*(1.-wood)
    crowd = noise(p, 12., 105)
    a = abs(d)
    kept = (.12+.88*smooth((a-8.)/12.))*(1.-.7*land.light(x, y))
    want = (wood*(.08+.40*smooth((crowd-.45)/.2))+.75*brim)*kept
    on = (dice(i, j, 53) < want) & (a > halves(s)+1.5) & (lane(s) < .4)
    x, y, s, i, j, brim = (v[on] for v in (x, y, s, i, j, brim))
    z = land.base(x, y)
    wet = smooth((-41.-z)/4.)*(s < way.BRIDGE)
    kinds = choose({'hazel': .52, 'holly': .10, 'thorn': .10+.2*brim, 'thorn-open': .10, 'elder': .06+.1*brim,
                    'sloe': .05+.5*brim, 'ash-young': .06, 'sallow': .7*wet}, dice(i, j, 54))
    size, turn = sizes(i, j, 55, .72, 1.24)
    g.add(kinds, x, y, size, turn, -.08)

    # The thickets that stop him: two or three rows where his ground ends.
    x, y, d, s, i, j = squares(1.35, 4., 60., 71, stretch)
    a, rim = abs(d), edge(x, y, s)
    on = (a > rim+.5) & (a < rim+4.6) & (lane(s) < .5) & (abs(s-way.BRIDGE) > 21.) & (land.river.near(x, y)[0]**2 > 400.)
    on &= dice(i, j, 73) < .86
    x, y, s, i, j = (v[on] for v in (x, y, s, i, j))
    wood = land.wooded(x, y)
    kinds = choose({'sloe': .46, 'thorn': .10+.1*(1.-wood), 'thorn-open': .12, 'thicket': .16, 'hazel': .16*wood,
                    'holly': .10*wood, 'elder': .04, 'bramble': .10*(s > way.A[3])}, dice(i, j, 74))
    size, turn = sizes(i, j, 75, .72, 1.22)
    g.add(kinds, x, y, size, turn, -.07)

    # The two lanes: hedges on their banks, and behind them so much that nobody
    # sees through. Only what grows in the village stands there.
    x, y, d, s, i, j = squares(1.12, 0., 24., 91, stretch, .3)
    a, half, here = abs(d), halves(s), lane(s)
    over = a-half
    first = 1.5+.5*(noise(np.stack([x, y, 0.*x], 1), 3., 106)-.5)
    on = (here > .3) & (over > first) & (over < 3.+15.*here) & (dice(i, j, 93) < np.where(over < 6., .92, .68))
    x, y, s, i, j, over = (v[on] for v in (x, y, s, i, j, over))
    close = over < 3.2
    kinds = choose({'sloe': .50, 'thorn': .14+.05*close, 'thorn-open': .12, 'thicket': .10, 'hazel': .13, 'elder': .035,
                    'elm-young': .022*~close}, dice(i, j, 94))
    size, turn = sizes(i, j, 95, .74, 1.22)
    # by the last lane they are cut every few years
    low = np.where(s > way.BRIDGE, .78, 1.)
    g.add(kinds, x, y, size*np.where(close, .86, 1.)*low, turn, -.07)

    # single thorns on the sheepwalk, bushes on the common, willows by the river
    x, y, d, s, i, j = squares(9.5, 0., 230., 111, stretch, .45)
    a, wood = abs(d), land.wooded(x, y)
    water = abs(land.river.near(x, y)[0])
    heath = land.heath(x, y)
    top = x > 60.
    want = np.where(top, .05, .10+.30*heath)*(1.-wood)
    on = (dice(i, j, 113) < want) & (a > halves(s)+3.5) & (water > 19.) & (lane(s) < .2)
    kinds = choose({'thorn': np.where(top, .6, .16), 'thorn-open': np.where(top, .4, .12), 'birch': np.where(top, 0., .42),
                    'sallow': np.where(top, 0., .16), 'oak': np.where(top, 0., .05), 'sloe': .1}, dice(i, j, 114))
    size, turn = sizes(i, j, 115, .62, 1.2)
    g.add(kinds[on], x[on], y[on], size[on], turn[on], -.08)
    x, y, d, s, i, j = squares(6.2, 0., 420., 131, stretch, .45)
    water = abs(land.river.near(x, y)[0])
    on = (water > 14.8) & (water < 23.) & (dice(i, j, 133) < .42) & (abs(d) > 9.)
    kinds = choose({'alder': .42, 'willow': .2, 'salix': .22, 'sallow': .16}, dice(i, j, 134))
    size, turn = sizes(i, j, 135, .74, 1.22)
    g.add(kinds[on], x[on], y[on], size[on], turn[on], -.12)

    # ferns and brambles where some light comes in
    x, y, d, s, i, j = squares(1.05, 0., 44., 151, stretch, .45)
    wood = land.wooded(x, y)
    p = np.stack([x, y, 0.*x], 1)
    crowd, sort = noise(p, 9., 107), noise(p, 15., 108)
    a = abs(d)
    want = wood*smooth((crowd-.45)/.16)*np.where(a < 26., .75, .4)*smooth((a-halves(s)-.35)/1.2)
    heath = land.heath(x, y)
    want = np.maximum(want, .20*heath*(a > halves(s)+1.6))
    on = (dice(i, j, 153) < want) & (lane(s) < .3) & (abs(s-way.BRIDGE) > 24.)
    x, y, s, i, j, sort, heath = (v[on] for v in (x, y, s, i, j, sort, heath))
    kinds = choose({'bracken': .20+1.2*smooth((sort-.45)/.12)+heath, 'fern': .5*smooth((.52-sort)/.12), 'bramble': .30},
                   dice(i, j, 154))
    size, turn = sizes(i, j, 155, .66, 1.2)
    g.add(kinds, x, y, size, turn, -.04)
    return g.arrays()


# what covers open ground: names in the village, how many of each, share, size
SWARD = {'low': [('Pasture | Close bite', 5, .34, (.8, 1.15)), ('Pasture | Rising', 5, .30, (.75, 1.15)),
                 ('Pasture | Low sprays', 5, .16, (.8, 1.2)), ('Pasture | Combed', 4, .20, (.8, 1.2))],
         'tall': [('Dale | Rough chalk', 4, .40, (.75, 1.1)), ('Fields | Dale slope', 4, .30, (.75, 1.1)),
                  ('Wayside | Bent', 3, .20, (.7, 1.05)), ('Banks | Spent grass', 3, .10, (.38, .62))],
         'edge': [('Bank turf | Tread fringe', 2, .30, (.8, 1.2)), ('Pasture | Stubble', 4, .34, (.8, 1.3)),
                  ('Wayside | Short edge', 2, .22, (.8, 1.2)), ('Wayside | Ribwort', 2, .10, (.8, 1.1)),
                  ('Wayside | Burnet', 2, .04, (.8, 1.1))],
         'wet': [('Banks | Rush sprays', 3, .34, (.7, 1.1)), ('Banks | Sedge', 3, .36, (.8, 1.2)),
                 ('Dale | Rush sprays', 2, .14, (.7, 1.1)), ('Dale | Sedge', 3, .16, (.8, 1.2))]}


def sward(land, stretch=(0., 1e9), widest=62.):
    """Grass and herbs: name, place, turn, scale and slope of every patch."""
    out = []
    for cell, near, far, salt in ((.62, 0., 11., 171), (1.0, 11., 26., 191), (1.75, 26., 62., 211)):
        if near >= widest:
            continue
        x, y, d, s, i, j = squares(cell, near, min(far, widest), salt, stretch, .5)
        tone, share, rough, kind = land.cover(x, y)
        water = abs(land.river.near(x, y)[0])
        p = np.stack([x, y, 0.*x], 1)
        tuft = noise(p, 1.9, 109)*.6+noise(p, .6, 110)*.4
        on = (dice(i, j, salt+2) < share*1.25-.12) & (kind != 1) & (water > 13.6) & (abs(s-way.BRIDGE) > 13.5)
        x, y, s, d, i, j, share, water, tuft = (v[on] for v in (x, y, s, d, i, j, share, water, tuft))
        z = land.height(x, y)
        dx, dy = land.slope(x, y, .3)
        flat = np.hypot(dx, dy) < 1.3
        r = dice(i, j, salt+3)
        sort = np.where(water < 16.5+3.*tuft, 'wet', np.where(share < .55, 'edge', np.where(
            (tuft > .55) | (abs(d) > halves(s)+1.) & (lane(s) > .4) | (r < .06), 'tall', 'low')))
        size, turn, which = dice(i, j, salt+4), 2.*np.pi*dice(i, j, salt+5), dice(i, j, salt+6)
        for key, rows in SWARD.items():
            ids = np.where(flat & (sort == key))[0]
            pick = choose({k: row[2] for k, row in enumerate(rows)}, dice(i[ids], j[ids], salt+8))
            for k, (name, count, _, (low, high)) in enumerate(rows):
                own = ids[pick == k]
                n = np.minimum((which[own]*count).astype(int), count-1)
                for v in range(count):
                    q = own[n == v]
                    if len(q):
                        out.append((f'{name} {v+1:02}', np.stack([x[q], y[q], z[q], turn[q], low+(high-low)*size[q], dx[q],
                                                                  dy[q]], 1)))
    found = {}
    for name, rows in out:
        found.setdefault(name, []).append(rows)
    return {name: np.concatenate(rows) for name, rows in found.items()}


def fallen(land, stretch=(0., 1e9), widest=15.):
    """Leaves that lie loose on the floor of the wood, most of them where the
    wind has left them by a bank: name, place, turn, scale and slope."""
    x, y, d, s, i, j = squares(.72, 0., widest, 231, stretch, .5)
    _, _, _, kind = land.cover(x, y)
    p = np.stack([x, y, 0.*x], 1)
    a = abs(d)-halves(s)
    foot = np.exp(-((a-.25)/.5)**2)
    want = np.where(kind == 1, .16+.55*smooth((noise(p, 2.6, 111)-.45)/.2)+.35*foot, .10*(kind == 2)+.35*foot*(kind == 2))
    on = (dice(i, j, 233) < want) & (abs(s-way.BRIDGE) > 60.)
    x, y, i, j = (v[on] for v in (x, y, i, j))
    dx, dy = land.slope(x, y, .3)
    rows = np.stack([x, y, land.height(x, y)+.004, 2.*np.pi*dice(i, j, 234), .8+.5*dice(i, j, 235), dx, dy], 1)
    which = (dice(i, j, 236)*floor.DRIFTS).astype(int)
    flat = np.hypot(dx, dy) < .62
    return {f'Fallen leaves {k+1:02}': rows[flat & (which == k)] for k in range(floor.DRIFTS)}


def stops(land, plants, stretch=(0., 1e9), closed=(), limit=16000):
    """What stops him: thickets, hedges, water, slopes that are too steep, and
    stems. Upright boxes. The road itself ends where closed says so."""
    boxes = []
    for cell, narrow in ((.5, True), (1., False)):
        p = way.ROAD.points
        s = way.ROAD.metres
        p = p[(s >= stretch[0]) & (s <= stretch[1])]
        lo, hi = np.floor((p.min(0)-60.)/cell).astype(int), np.ceil((p.max(0)+60.)/cell).astype(int)
        i, j = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]), indexing='ij'))
        x, y = (i+.5)*cell, (j+.5)*cell
        d, run = way.ROAD.near(x, y)
        on = (abs(d) < 56.) & (run >= stretch[0]) & (run <= stretch[1])
        x, y, d, run, i, j = (v[on] for v in (x, y, d, run, i, j))
        a, rim = abs(d), edge(x, y, run)
        on = (lane(run) > .5) | (rim < 6.) | (abs(run-way.BRIDGE) < 24.)
        on = on if narrow else ~on
        # At the village's end the hedges begin a little later.
        shut = (a > rim) & (a < rim+(2.5 if narrow else 5.)) & (run > 7.)
        water = abs(land.river.near(x, y)[0])
        deck = (abs(run-way.BRIDGE) < 17.) & (a < 1.85)
        shut |= (water < 13.6) & ~deck
        near = abs(run-way.BRIDGE) < 17.
        shut |= near & (a > 1.8) & (a < 5.) & (water < 18.)
        some = np.where(on & ~shut & (a < rim))[0]
        if len(some):
            dx, dy = land.slope(x[some], y[some], .5)
            shut[some] |= (np.hypot(dx, dy) > 1.15) & (a[some] > halves(run[some])+1.)
        for end in closed:
            shut |= (abs(run-end) < 1.) & (a < rim+4.)
        shut &= on
        boxes += merged(i[shut], j[shut], cell)
    kinds, x, y, size, _, _ = plants
    d, run = way.ROAD.near(x, y)
    stem = np.array([STEMS.get(k, 0.) for k in kinds])*size
    keep = (stem > 0.) & (abs(d) < edge(x, y, run)+.3) & (run >= stretch[0]) & (run <= stretch[1])
    boxes += [(a-r, b-r, a+r, b+r) for a, b, r in zip(x[keep], y[keep], .86*stem[keep])]
    print('barriers', len(boxes))
    assert len(boxes) <= limit
    return np.array(boxes)


def merged(i, j, cell):
    """Squares joined to boxes."""
    if not len(i):
        return []
    i0, j0 = i.min(), j.min()
    grid = np.zeros((i.max()-i0+1, j.max()-j0+1), bool)
    grid[i-i0, j-j0] = True
    done, live = [], {}
    for col in range(grid.shape[1]):
        e = np.flatnonzero(np.diff(np.concatenate([[0], grid[:, col].view('i1'), [0]])))
        runs = set(zip(e[::2], e[1::2]))
        for key in list(live):
            if key not in runs:
                done.append((*key, live.pop(key), col))
        for key in runs:
            live.setdefault(key, col)
    done += [(*key, start, grid.shape[1]) for key, start in live.items()]
    return [((a+i0)*cell, (c+j0)*cell, (b+i0)*cell, (d+j0)*cell) for a, b, c, d in done]


def sized(rows):
    """The first of its kind sets how thick its leaves are drawn. So that both
    scenes draw them alike, the first is always the one nearest to scale one."""
    first = {}
    for k, row in enumerate(rows):
        best = first.setdefault(row['species'], k)
        if abs(row['scale']-1.) < abs(rows[best]['scale']-1.):
            first[row['species']] = k
    lead = set(first.values())
    return [rows[k] for k in sorted(lead)]+[row for k, row in enumerate(rows) if k not in lead]
