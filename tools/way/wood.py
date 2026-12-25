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
from fence import HEDGE, PALE, THICKET, Room  # noqa: E402
from path import BRIDGE, GAP, INTO_FIELD, MOOR, SPLASH, STREET  # noqa: E402
from land import window  # noqa: E402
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


def squares(cell, near, far, salt, stretch=(0., 1e9), jitter=.36, land=None):
    """One spot in every square whose middle lies so far from the road, or from
    one of the other ways if the land is given."""
    p = way.ROAD.points
    s = way.ROAD.metres
    p = p[(s >= stretch[0]-far) & (s <= stretch[1]+far)]
    others = [t.line for t in land.others] if land is not None and stretch[1] > 1e8 else []
    p = np.concatenate([p]+[t.points for t in others])
    lo, hi = np.floor((p.min(0)-far)/cell).astype(int), np.ceil((p.max(0)+far)/cell).astype(int)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]), indexing='ij'))
    x = (i+.5+jitter*2.*(dice(i, j, salt)-.5))*cell
    y = (j+.5+jitter*2.*(dice(i, j, salt+1)-.5))*cell
    d, run = way.ROAD.near(x, y)
    a = abs(d)
    for t in others:
        a = np.minimum(a, abs(t.near(x, y)[0]))
    on = (a >= near) & (a < far) & (run >= stretch[0]) & (run <= stretch[1])
    return x[on], y[on], d[on], run[on], i[on], j[on]


def choose(shares, r):
    """The name of a kind for each number, by the shares of each spot."""
    names = list(shares)
    w = np.stack([np.broadcast_to(shares[n], r.shape) for n in names], 1).astype(float)
    w = np.cumsum(np.maximum(w, 0.), 1)
    w /= np.maximum(w[:, -1:], 1e-9)
    return np.array(names, dtype=object)[np.minimum((r[:, None] > w).sum(1), len(names)-1)]


def halves(land, d, s):
    """Half the width of the road's floor, on that side where the point is."""
    r = land.road.at(s)
    return np.where(d > 0., r['left'], r['right'])


def lane(s):
    """Where the road is one of the two sunk lanes, from none to all."""
    A, B = way.A, way.B
    return np.maximum(smooth((s-6.)/8.)*smooth((A[3]+4.-s)/8.), smooth((s-B[0]-14.)/9.)*smooth((B[3]+12.-s)/9.))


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
    room = Room(land)
    flat = lambda x, y: np.stack([x, y, 0.*x], 1)

    def sizes(i, j, salt, low, high):
        return low+(high-low)*dice(i, j, salt), 2.*np.pi*dice(i, j, salt+7)

    def plant(on, x, y, i, j, salt, shares, low, high, lift):
        """Plants on those spots where on says so."""
        pick = {k: (w[on] if np.ndim(w) else w) for k, w in shares.items()}
        size, turn = sizes(i[on], j[on], salt+5, low, high)
        g.add(choose(pick, dice(i[on], j[on], salt+4)), x[on], y[on], size, turn, lift)

    # the trees of the woods
    for cell, near, far, salt in ((5.8, 0., 120., 1), (8.6, 120., 520., 31)):
        x, y, d, s, i, j = squares(cell, near, far, salt, stretch)
        wood = land.wooded(x, y)
        a, half = abs(d), halves(land, d, s)
        z = land.base(x, y)
        p = flat(x, y)
        crowd, sort = noise(p, 31., 103), noise(p, 23., 104)
        # A law of 1285 wants the ground beside a highway clear between the great
        # trees. Here that has been done now and then.
        apart = (1.-.95*land.light(x, y))*(.50+.45*smooth((a-9.)/22.))*(1.-.35*lane(s))
        on = (dice(i, j, salt+2) < wood*apart*np.clip(.72+.7*(crowd-.35), .4, .95)) & (a > half+1.5)
        on &= (a > half+2.8) | (lane(s) < .5)
        slope = smooth((z+14.)/16.)                          # the chalk slope
        plant(on, x, y, i, j, salt-1,
              {'ash': .44*slope+.10*(1.-slope), 'ash-young': .16*slope+.05, 'elm': .15*slope, 'elm-young': .13*slope,
               'oak': .10*slope+(1.-slope)*(.20+.55*smooth((sort-.38)/.2)),
               'birch': (1.-slope)*(.10+.55*smooth((.45-sort)/.2)), 'holly': .05+.06*(1.-slope), 'rowan': .03},
              .74, 1.26, -.12)

    # the bushes under them, thick at the edges of the wood
    x, y, d, s, i, j = squares(2.7, 0., 95., 51, stretch)
    wood = land.wooded(x, y)
    brim = 4.*wood*(1.-wood)
    crowd = noise(flat(x, y), 12., 105)
    a = abs(d)
    kept = (.12+.88*smooth((a-8.)/12.))*(1.-.7*land.light(x, y))
    want = (wood*(.08+.40*smooth((crowd-.45)/.2))+.75*brim)*kept
    on = (dice(i, j, 53) < want) & (a > halves(land, d, s)+1.5) & (lane(s) < .4)
    on[on] = land.free(x[on], y[on]) > 1.4
    plant(on, x, y, i, j, 50, {'hazel': .52, 'holly': .10, 'thorn': .10+.2*brim, 'thorn-open': .10, 'elder': .06+.1*brim,
                               'sloe': .05+.5*brim, 'ash-young': .06}, .72, 1.24, -.08)

    # The thickets that stop him: two or three rows where his ground ends.
    x, y, d, s, i, j = squares(1.35, 4., 66., 71, stretch, land=land)
    inside, kind, _, _ = room.at(x, y)
    river = abs(land.river.near(x, y)[0])
    on = (kind == THICKET) & (inside < -.4) & (inside > -4.4) & (lane(s) < .5) & (abs(s-BRIDGE) > 21.) & (river > 20.)
    on &= (dice(i, j, 73) < .82) & (land.stream.near(x, y)[0]**2 > 1.)
    wood, moor = land.wooded(x, y), smooth((s-MOOR)/20.)*smooth((B[0]+20.-s)/20.)
    dry = (1.-moor)
    plant(on, x, y, i, j, 70, {'sloe': .46*dry, 'thorn': .10+.1*(1.-wood), 'thorn-open': .12, 'thicket': .16*dry,
                               'hazel': .16*wood*dry, 'holly': .10*wood*dry, 'elder': .04*dry, 'bramble': .10*(s > A[3]),
                               'sallow': .5*moor, 'birch': .10*moor}, .72, 1.22, -.07)

    # The two lanes: a hedge on the high side, and another that stands back
    # behind the path of those on foot. Only what grows in the village is there.
    x, y, d, s, i, j = squares(1.12, 0., 24., 91, stretch, .3)
    here = lane(s)
    beyond = -room.at(x, y)[0]
    first = .55+.6*(noise(flat(x, y), 3., 106)-.5)
    on = (here > .3) & (beyond > first) & (beyond < 1.5+6.6*here) & (dice(i, j, 93) < np.where(beyond < 3.4, .92, .62))
    on &= (abs(s-INTO_FIELD[0]) > INTO_FIELD[2]+.5) | (d < 0.)
    x, y, s, i, j, beyond = (v[on] for v in (x, y, s, i, j, beyond))
    close = beyond < 2.
    kinds = choose({'sloe': .50, 'thorn': .14+.05*close, 'thorn-open': .12, 'thicket': .10, 'hazel': .13, 'elder': .035,
                    'elm-young': .022*~close}, dice(i, j, 94))
    size, turn = sizes(i, j, 95, .74, 1.22)
    # by the last lane they are cut every few years
    low = np.where(s > BRIDGE, .78, 1.)
    g.add(kinds, x, y, size*np.where(close, .86, 1.)*low, turn, -.07)

    # Trees that were left to grow in the hedges of the fields, none on the top
    # where the wind goes over.
    x, y, d, s, i, j = squares(7.5, 6., 74., 121, stretch, .45, land)
    inside, kind, _, _ = room.at(x, y)
    river = abs(land.river.near(x, y)[0])
    top = window(s, A[3]-10., GAP+10., 20.)
    on = (inside < -.8) & (inside > -4.6) & (kind != PALE) & (lane(s) < .3) & (river > 24.) & (dice(i, j, 123) < .42*(1.-.93*top))
    slip = window(s, GAP, SPLASH, 20.)
    plant(on, x, y, i, j, 120, {'ash': .5*(1.-top), 'ash-young': .24, 'elm': .16*(1.-slip)*(1.-top), 'oak': .22*(1.-slip)*(1.-top),
                                'thorn': .3+top, 'elder': .06}, .66, 1.2, -.12)

    # Ash and thorn on the steep faces of the slips, where no plough goes and
    # the sheep leave a seedling here and there.
    x, y, d, s, i, j = squares(3.4, 0., 190., 111, stretch, .45)
    slip = window(s, GAP+14., SPLASH-20., 26.)*(1.-land.wooded(x, y))
    on = np.where(slip > .05)[0]
    want = np.zeros(len(x))
    q = flat(x[on], y[on])
    fall = np.hypot(land.base(x[on]+2., y[on])-land.base(x[on]-2., y[on]), land.base(x[on], y[on]+2.)-land.base(x[on], y[on]-2.))/4.
    want[on] = slip[on]*(.62*smooth((noise(q, 24., 112)-.56)/.10)*smooth((fall-.22)/.12)+.014)
    on = dice(i, j, 113) < want
    on[on] = land.free(x[on], y[on]) > 2.6
    plant(on, x, y, i, j, 110, {'ash': .20, 'ash-young': .26, 'thorn': .30, 'thorn-open': .16, 'sloe': .08}, .60, 1.16, -.10)

    # The old way down is grown over at its sides.
    old = land.others[0]
    x, y, d, s, i, j = squares(1.5, 0., 60., 161, stretch, .45)
    q, run = old.line.near(x, y)
    r = old.at(run)
    over = abs(q)-np.where(q > 0., r['left'], r['right'])
    deep = r['deep']
    crowd = noise(flat(x, y), 7., 162)
    on = (abs(s-520.) < 130.) & (over > .15) & (over < 3.4) & (run > 5.) & (run < old.line.metres[-1]-8.)
    on &= dice(i, j, 163) < smooth(deep/.8)*(.22+.9*smooth((crowd-.42)/.2))*np.where(over < .8, .5, 1.)
    on &= abs(d) > halves(land, d, s)+3.
    on[on] = abs(land.others[1].line.near(x[on], y[on])[0]) > 1.3
    low = over < 1.1
    plant(on, x, y, i, j, 160, {'bramble': .62+.3*low, 'fern': .20, 'sloe': .26*~low, 'thorn-open': .14*~low, 'thorn': .12*~low,
                                'elder': .06*~low, 'ash-young': .05*~low}, .60, 1.05, -.06)

    # single thorns on the balks of the top, bushes and birches on the moor
    x, y, d, s, i, j = squares(9.5, 0., 230., 181, stretch, .45)
    top, moor = window(s, A[3]+14., GAP, 20.), window(s, MOOR+4., B[0]+24., 20.)*(abs(d) < 200.)
    vale = smooth((s-SPLASH)/30.)*(1.-moor)*smooth((abs(d)-70.)/30.)
    wood = land.wooded(x, y)
    river = abs(land.river.near(x, y)[0])
    heath = land.heath(x, y)
    want = (.030*top+moor*(.14+.20*heath)+.022*vale)*(1.-wood)
    on = (dice(i, j, 183) < want) & (river > 22.) & (lane(s) < .2) & (abs(s-BRIDGE) > 24.)
    ids = np.where(on)[0]
    look = land.form(x[ids], y[ids])
    on[ids] = (look['free'] > 1.8) & (look['plough'] < .3) & (look['works'] < .5) & (look['pond'] > 1.2)
    plant(on, x, y, i, j, 180, {'thorn': .8*top+.10*moor+.2*vale, 'thorn-open': .2*top+.08*moor, 'birch': .48*moor, 'sallow': .20*moor,
                                'oak': .04*moor+.5*vale, 'ash': .3*vale, 'elm': .2*vale, 'sloe': .08*moor}, .58, 1.16, -.08)

    # alders and willows along the river, thicker on the side of the bar
    x, y, d, s, i, j = squares(6.2, 0., 420., 131, stretch, .45)
    river, run = land.river.near(x, y)
    a = abs(river)
    sill = land.bridge-run-way.WEIR
    on = np.where(river > 0., (a > 15.2) & (a < 21.), (a > 21.) & (a < 31.)) & (dice(i, j, 133) < np.where(river > 0., .30, .40))
    on &= (abs(d) > 11.) & (abs(sill+8.) > 15.)
    on[on] = land.free(x[on], y[on]) > 2.
    plant(on, x, y, i, j, 130, {'alder': .46, 'willow': .22, 'salix': .20, 'sallow': .12}, .74, 1.22, -.12)

    # and along the stream and round the spring
    x, y, d, s, i, j = squares(3.6, 0., 130., 141, stretch, .45)
    q, run = land.stream.near(x, y)
    px, py, reach = land.pools[2][:3]
    a = np.minimum(abs(q), np.hypot(x-px, y-py)-reach-.6)
    crowd = noise(flat(x, y), 19., 142)
    on = (a > 1.2) & (a < 5.6) & (abs(d) > 7.) & (run < land.stream.metres[-1]-24.)
    on &= dice(i, j, 143) < .08+.60*smooth((crowd-.44)/.16)
    on[on] = land.free(x[on], y[on]) > 2.
    plant(on, x, y, i, j, 140, {'alder': .46, 'salix': .16, 'sallow': .26, 'willow': .12}, .62, 1.12, -.10)

    # old oaks in the park
    x, y, d, s, i, j = squares(13., 0., 170., 191, stretch, .42)
    on = (d > 14.) & (s > SPLASH+34.) & (s < STREET+30.) & (dice(i, j, 193) < .52) & (land.wooded(x, y) < .3)
    on &= room.at(x, y)[0] < -4.
    plant(on, x, y, i, j, 190, {'oak': 1.}, .72, 1.18, -.14)

    # ferns and brambles where some light comes in, and bracken on the moor
    x, y, d, s, i, j = squares(1.05, 0., 44., 151, stretch, .45)
    p = flat(x, y)
    wood, heath = land.wooded(x, y), land.heath(x, y)
    crowd, sort = noise(p, 9., 107), noise(p, 15., 108)
    a = abs(d)
    want = wood*smooth((crowd-.45)/.16)*np.where(a < 26., .75, .4)
    want = np.maximum(want, .30*heath*smooth((crowd-.40)/.2))
    on = (dice(i, j, 153) < want) & (lane(s) < .3) & (abs(s-BRIDGE) > 24.)
    ids = np.where(on)[0]
    look = land.form(x[ids], y[ids])
    on[ids] = (dice(i[ids], j[ids], 157) < smooth((look['free']-.3)/1.1)) & (look['wet'] < .3) & (look['pond'] > 1.2)
    plant(on, x, y, i, j, 150, {'bracken': .20+1.2*smooth((sort-.45)/.12)+3.*heath, 'fern': .5*smooth((.52-sort)/.12),
                                'bramble': .30}, .66, 1.2, -.04)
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
        x, y, d, s, i, j = squares(cell, near, min(far, widest), salt, stretch, .5, land)
        look = land.form(x, y)
        tone, share, rough, kind = land.cover(x, y, None, look)
        p = np.stack([x, y, 0.*x], 1)
        tuft = noise(p, 1.9, 109)*.6+noise(p, .6, 110)*.4
        dry = look['z'] > land.water(look['run'])-60.*(abs(look['river']) > 40.)+.02
        # On stubble and on the moor less of it stands up.
        thin = 1.-.62*look['plough']-.45*land.heath(x, y, s, abs(d), p)
        on = (dice(i, j, salt+2) < (share*1.25-.12)*thin) & (kind != 1) & dry & (abs(s-BRIDGE) > 13.5) & (look['pond'] > 1.)
        x, y, s, d, i, j, share, tuft = (v[on] for v in (x, y, s, d, i, j, share, tuft))
        wet, z, field = damp(land, x, y, look, on), look['z'][on], look['plough'][on] > .4
        dx, dy = land.slope(x, y, .3)
        flat = np.hypot(dx, dy) < 1.3
        r = dice(i, j, salt+3)
        # Sheep bite the turf short as far down as the spring.
        bitten = window(s, way.A[3]+4., SPLASH-20., 14.) > dice(i, j, salt+9)
        beside_ = look['free'][on] > 1.
        sort = np.where(wet > .45+.5*tuft, 'wet', np.where((share < .55) | field, 'edge', np.where(
            ((tuft > .55) | beside_ & (lane(s) > .4)) & ~bitten | (r < .06), 'tall', 'low')))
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


def damp(land, x, y, look, on):
    """How wet the ground is for what grows there, from none to all."""
    out = np.zeros(len(x))
    river = abs(look['river'][on])
    out = np.maximum(out, smooth((19.-river)/3.))
    out = np.maximum(out, smooth((2.6-abs(land.stream.near(x, y)[0]))/1.6))
    out = np.maximum(out, smooth((1.7-look['pond'][on])/.5))
    splash = np.hypot(look['s'][on]-SPLASH, .8*look['far'][on])
    out = np.maximum(out, .75*smooth((26.-splash)/12.))
    return np.maximum(out, 1.2*look['wet'][on])


def fallen(land, stretch=(0., 1e9), widest=15.):
    """Leaves that lie loose on the floor of the wood, most of them where the
    wind has left them by a bank: name, place, turn, scale and slope."""
    x, y, d, s, i, j = squares(.72, 0., widest, 231, stretch, .5)
    _, _, _, kind = land.cover(x, y)
    p = np.stack([x, y, 0.*x], 1)
    a = abs(d)-halves(land, d, s)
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
    """What stops him: thickets, hedges, pales, deep water, slopes that are too
    steep, and stems. Upright boxes. The road itself ends where closed says so."""
    boxes = []
    room = Room(land)
    whole = stretch[1] > 1e8
    for cell, narrow in ((.5, True), (1., False)):
        p, s = way.ROAD.points, way.ROAD.metres
        p = p[(s >= stretch[0]) & (s <= stretch[1])]
        lo, hi = room.box(8.) if whole else (p.min(0)-20., p.max(0)+20.)
        lo, hi = np.floor(lo/cell).astype(int), np.ceil(hi/cell).astype(int)
        i, j = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]), indexing='ij'))
        x, y = (i+.5)*cell, (j+.5)*cell
        inside, kind, d, run = room.at(x, y)
        river = abs(land.river.near(x, y)[0])
        on = (inside > -6.) & (run >= stretch[0]) & (run <= stretch[1])
        fine = (lane(run) > .5) | (abs(run-BRIDGE) < 24.) & (abs(d) < 26.) | (kind == PALE)
        on &= fine if narrow else ~fine
        x, y, d, run, i, j, inside, river, kind = (v[on] for v in (x, y, d, run, i, j, inside, river, kind))
        a = abs(d)
        # At the village's end the hedges begin a little later.
        deep = np.where(narrow, 2.5, np.where(kind == HEDGE, 1.6, 5.))
        shut = (inside < 0.) & (inside > -deep) & (run > 7.)
        some = np.where(river < 19.)[0]
        look = land.form(x[some], y[some])
        drowned = land.water(look['run'])-look['z'] > .5
        deck = (abs(run[some]-BRIDGE) < 17.) & (a[some] < 1.85)
        shut[some] |= drowned & ~deck
        near = abs(run-BRIDGE) < 17.
        shut |= near & (a > 1.8) & (a < 5.) & (river < 18.)
        some = np.where(~shut & (inside > 0.) & (a < 30.))[0]
        if len(some):
            dx, dy = land.slope(x[some], y[some], .5)
            shut[some] |= (np.hypot(dx, dy) > 1.25) & (land.free(x[some], y[some]) > .7)
        for end in closed:
            shut |= (abs(run-end) < 1.) & (inside > -4.)
        boxes += merged(i[shut], j[shut], cell)
    kinds, x, y, size, _, _ = plants
    inside, _, _, run = room.at(x, y)
    stem = np.array([STEMS.get(k, 0.) for k in kinds])*size
    keep = (stem > 0.) & (inside > -.3) & (run >= stretch[0]) & (run <= stretch[1])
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
