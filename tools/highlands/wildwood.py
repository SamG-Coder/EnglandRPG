"""What grows at Strone in the middle of October: oak, birch, hazel and alder on
the lower slopes and by the water, pine above, and bracken, heather and moor
grass where nothing else does. Those that stand near are trees of TreeGen, those
beyond the loch one cover of crowns."""
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import heights  # noqa: E402
import kit  # noqa: E402
import strone  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

# So far from the castle single trees stand, in metres.
REAL = 900.
# half the thickness of the stem of a tree of scale one, in metres
STEMS = {'pine': .24, 'pine-old': .32, 'pine-young': .08, 'birch-gold': .11, 'birch-low': .09, 'birch': .12, 'oak': .38, 'alder': .16,
         'rowan-red': .08, 'hazel': .30, 'holly': .10, 'juniper': .34, 'ash-wide': .36, 'sallow': .30}
# and so far round the place in the wood where the road from the south comes in
ROUND, SOUTH = 280., strone.WAYS[0][0][0]
# what a wood is made of: the shares low down by the water, on the slope and high up
LOW = {'alder': .50, 'birch-gold': .21, 'hazel': .20, 'oak': .06, 'holly': .02, 'rowan-red': .01}
SLOPE = {'oak': .27, 'birch-gold': .25, 'birch-low': .13, 'hazel': .17, 'rowan-red': .02, 'holly': .06, 'pine-young': .04, 'pine': .06}
HIGH = {'pine': .43, 'birch-low': .23, 'birch-gold': .16, 'pine-young': .12, 'juniper': .05, 'rowan-red': .01}


# what stands for each of them in winter
BARE = {'birch-gold': 'birch-bare', 'birch-low': 'birch-low-bare', 'rowan-red': 'rowan-bare', 'hazel': 'hazel-bare', 'oak': 'oak-bare', 'alder': 'alder-bare', 'bracken': 'bracken-dead', 'bracken-dry': 'bracken-dead'}
if strone.WINTER:
    STEMS.update({b: STEMS[a] for a, b in BARE.items() if a in STEMS})


def bare(kinds):
    return np.array([BARE.get(k, k) for k in kinds], object) if strone.WINTER else kinds


def single(x, y):
    """Where single trees stand."""
    return (np.hypot(x, y) < REAL) | (np.hypot(x-SOUTH[0], y-SOUTH[1]) < ROUND)


def spots(cell, box, salt, jitter=.42):
    """One place in each square of a box, away from its middle."""
    x0, x1, y0, y1 = box
    i, j = (v.ravel() for v in np.meshgrid(np.arange(int(x0//cell), int(x1//cell)+1), np.arange(int(y0//cell), int(y1//cell)+1), indexing='ij'))
    return (i+.5+2.*jitter*(dice(i, j, salt)-.5))*cell, (j+.5+2.*jitter*(dice(i, j, salt+1)-.5))*cell, i, j


def choose(tables, share, r):
    """A kind for each place: share says how much of each table counts there."""
    names = sorted({k for table in tables for k in table})
    much = np.stack([sum(w*table.get(k, 0.) for table, w in zip(tables, share)) for k in names])
    much = np.cumsum(much, 0)
    much /= much[-1]
    return np.array(names, object)[(r[None] > much).sum(0).clip(0, len(names)-1)]


# so many metres round the walls were kept clear
OPEN = 42.


def trees(land):
    """Kind, place, size and turn of every tree and bush."""
    out = []

    def add(kind, x, y, size, turn, sink=.10):
        out.append((kind, x, y, size, turn, np.full(len(x), -sink)))

    box = (-REAL-ROUND, REAL, -REAL, REAL)
    x, y, i, j = spots(6.1, box, 701)
    z = land.height(x, y)
    p = np.stack([x, y, 0.*x], 1)
    much = land.wooded(x, y, z)
    groups = .55*blots(p, 21., 702)+.45*blots(p, 9., 703)
    on = single(x, y) & (dice(i, j, 704) < much*np.clip(1.9*(groups-.18), .15, 1.)) & (z > .7)
    on &= clear(land, x, y) > 3.
    x, y, z, i, j = (v[on] for v in (x, y, z, i, j))
    high, low = smooth((z-70.-60.*(noise(p[on], 80., 705)-.5))/110.), smooth((9.-z)/6.)
    kind = choose((LOW, SLOPE, HIGH), (low, (1.-low)*(1.-high), high*(1.-low)), dice(i, j, 706))
    add(kind, x, y, .72+.62*dice(i, j, 707), 2.*np.pi*dice(i, j, 708))
    # Single ones and small groups stand in the pasture, bent birches, thorny holly
    # and rowans that no beast has bitten off, and juniper.
    x, y, i, j = spots(13., (-560., 140., -310., 550.), 721)
    z = land.height(x, y)
    p = np.stack([x, y, 0.*x], 1)
    near = np.hypot(x, y+20.)
    on = (dice(i, j, 722) < .30*smooth((blots(p, 48., 723)-.48)/.12)+.02) & (z > .8) & (near > 95.) & (clear(land, x, y) > 4.)
    kind = choose(({'birch-low': .38, 'birch-gold': .20, 'rowan-red': .05, 'holly': .07, 'hazel': .10, 'juniper': .20}, ), (1.+0.*x, ), dice(i, j, 724))
    add(kind[on], x[on], y[on], .70+.6*dice(i, j, 725)[on], 2.*np.pi*dice(i, j, 726)[on])
    # Alders and sallows along the water, not where boats are drawn up.
    x, y, i, j = spots(4.2, (-520., 100., -340., 550.), 731)
    z = land.height(x, y)
    p = np.stack([x, y, 0.*x], 1)
    band = smooth((z-.75)/.5)*smooth((3.8-z)/1.4)
    gap = smooth((np.hypot(x+18., y-96.)-34.)/14.)*smooth((np.hypot(x-32., y+40.)-24.)/10.)
    # None grows within bow shot of the walls that could hide a man.
    gap = gap*smooth((-land.rock.court(x, y)-OPEN)/8.)
    on = (dice(i, j, 732) < .62*band*gap*smooth((blots(p, 26., 733)-.38)/.16)) & (clear(land, x, y) > 2.)
    kind = choose(({'alder': .72, 'hazel': .09, 'birch-low': .16, 'rowan-red': .03}, ), (1.+0.*x, ), dice(i, j, 734))
    add(kind[on], x[on], y[on], .55+.65*dice(i, j, 735)[on], 2.*np.pi*dice(i, j, 736)[on])
    # Bushes hold on to the sides of the ditch where it is far from the walls.
    x, y, i, j = spots(2.3, (-64., 78., -116., 66.), 737)
    z = land.height(x, y)
    p = np.stack([x, y, 0.*x], 1)
    steep, share = land.rock.at('steep', x, y), land.rock.at('share', x, y)
    band = smooth((steep-.48)/.25)*smooth((z-1.6)/1.2)*(share > .6)*(land.rock.court(x, y) < -2.2)
    band = band*smooth((-land.rock.court(x, y)-OPEN)/8.)
    on = (dice(i, j, 738) < .42*band*smooth((blots(p, 11., 739)-.42)/.12)) & (clear(land, x, y) > -7.5) & (abs(strone.causeway(x, y)[1]) > 6.)
    kind = choose(({'hazel': .32, 'birch-low': .22, 'juniper': .30, 'holly': .10, 'rowan-red': .06}, ), (1.+0.*x, ), dice(i, j, 740))
    add(kind[on], x[on], y[on], (.30+.32*dice(i, j, 741)[on])*np.where(kind[on] == 'juniper', 1.8, 1.), 2.*np.pi*dice(i, j, 742)[on], .16)
    kinds, x, y, size, turn, lift = (np.concatenate(q) for q in zip(*out))
    # None stands in another.
    order = np.argsort(-size*np.array([STEMS.get(k, .1) for k in kinds]), kind='stable')
    kinds, x, y, size, turn, lift = (v[order] for v in (kinds, x, y, size, turn, lift))
    keep = np.ones(len(x), bool)
    for a, b in cKDTree(np.stack([x, y], 1)).query_pairs(2.4, output_type='ndarray'):
        if keep[min(a, b)]:
            keep[max(a, b)] = False
    return tuple(v[keep] for v in (bare(kinds), x, y, size, turn, lift))


def clear(land, x, y):
    """How far the next way is, or the castle."""
    out = np.maximum(-land.rock.court(x, y), -1.)-9.
    for way in land.ways:
        on, off, _ = way.near(x, y, 12.)
        out[on] = np.minimum(out[on], abs(off)-way.half)
    for burn in getattr(land, 'burns', ()):
        on, off, _ = burn.near(x, y, 6.)
        out[on] = np.minimum(out[on], abs(off)-burn.half-.6)
    for at, half, way, _ in strone.FIELDS if land.steads else ():
        a = np.asarray(way, float)/np.hypot(*way)
        u, v = (x-at[0])*a[0]+(y-at[1])*a[1], (y-at[1])*a[0]-(x-at[0])*a[1]
        out = np.minimum(out, np.maximum(abs(u)-half[0], abs(v)-half[1])-2.)
    for at, d, _, long, deep, _ in land.steads:
        u, v = (x-at[0])*d[0]+(y-at[1])*d[1], (y-at[1])*d[0]-(x-at[0])*d[1]
        out = np.minimum(out, np.maximum(abs(u)-.5*long, abs(v)-.5*deep)-5.)
    return out


def low(land):
    """Bracken, heather, rushes and moor grass: name of a plant and where it stands."""
    def loose(x, y, look):
        return (look['way'] > .5) & (look['z'] > .9) & (look['rock'] < .4) & (look['bare'] < .2) & (clear(land, x, y) > -4.2)
    out = []
    box = land.ways[0].points[0][0], 105., -268., 512.
    x, y, i, j = spots(1.15, box, 741)
    p = np.stack([x, y, 0.*x], 1)
    rough = land.rock.court(x, y) < -1.
    x, y, i, j, p = (v[rough] for v in (x, y, i, j, p))
    look = land.form(x, y)
    z = look['z']
    free = loose(x, y, look)
    fern = np.maximum(land.bracken(x, y, z), .55*smooth((blots(p, 9., 757)-.54)/.08)*(land.rock.court(x, y) > -OPEN)*(land.rock.at('steep', x, y) > .3))
    r = dice(i, j, 742)
    near = land_near(x, y)
    on = free & (r < .62*fern*near)
    # Half of it has turned.
    old = blots(p, 23., 752)*.55+dice(i, j, 753)*.45 > .47
    out.append(('bracken-dry', on & old, .62, 1.18))
    out.append(('bracken', on & ~old, .62, 1.18))
    edge = land.wooded(x, y, z)
    wet = smooth((blots(p, 14., 746)*.6+blots(p, 4., 747)*.4-.60)/.06)*smooth((-land.rock.court(x, y)-30.)/10.)
    on2 = free & ~on & (r < .30*wet*near*(1.-fern))
    out.append(('rush', on2 & (dice(i, j, 748) < .6), .38, .78))
    out.append(('moor-grass', on2 & (dice(i, j, 748) >= .6), .6, 1.2))
    # brambles and ferns in the clefts of the rock and at the edge of the woods
    cleft = smooth((land.rock.at('steep', x, y)-.5)/.2)*(land.rock.at('share', x, y) > .6)*(np.hypot(x-5., y+15.) < 130.)
    fern = (look['z'] > 1.6) & ~on & ~on2 & (look['way'] > .5) & (look['bare'] < .3)
    # On the floor of the woods stand ferns, bracken where light comes in, and young growth.
    shade = fern & (edge > .35)
    out.append(('fern', shade & (r < .105*smooth((blots(p, 7., 755)-.40)/.12)), .5, 1.15))
    thick = shade & (r > .105) & (r < .105+.20*smooth((blots(p, 12., 756)-.48)/.08))
    out.append(('bracken', thick & ~old, .6, 1.15))
    out.append(('bracken-dry', thick & old, .6, 1.1))
    out.append(('hazel', shade & (r > .988), .16, .34))
    out.append(('fern', fern & (edge <= .35) & (r < .34*cleft*smooth((blots(p, 5., 754)-.40)/.12)), .55, 1.2))
    out.append(('bramble', fern & (r > 1.-.09*np.maximum(cleft, .5*edge*(edge < .8))*near), .6, 1.1))
    rows = [(np.full(q.sum(), name, object), x[q], y[q], a+(b-a)*dice(i, j, 749)[q], 2.*np.pi*dice(i, j, 750)[q], np.full(q.sum(), -.03)) for name, q, a, b in out]
    # Heather closes over the ground, bush by bush.
    x, y, i, j = spots(.74, box, 745)
    on = land.rock.court(x, y) < -1.
    x, y, i, j = (v[on] for v in (x, y, i, j))
    look = land.form(x, y)
    on = loose(x, y, look) & (dice(i, j, 758) < .80*land.ling(x, y, look['z'])*land_near(x, y))
    x, y, i, j = (v[on] for v in (x, y, i, j))
    rows.append((np.full(len(x), 'heather', object), x, y, .70+.80*dice(i, j, 759), 2.*np.pi*dice(i, j, 760), np.full(len(x), -.03)))
    if strone.WINTER:
        # ferns and brambles have died down
        rows = [row for row in rows if len(row[0]) and row[0][0] not in ('fern', 'bramble')]
    kinds, *rest = (np.concatenate(q) for q in zip(*rows))
    return (bare(kinds), *rest)


def spun(i, j, salt=0):
    """A share of a full turn for each place of a net, as if by chance, but none
    comes again within eleven places of itself: two tufts of one kind that stand
    the same way beside each other are seen to be one."""
    return ((np.asarray(i, 'i8')+82*np.asarray(j, 'i8')+37*salt) % 113)/113.


# grass of the village: names, how many of each, share and size
SWARD = {'bitten': [('Pasture | Close bite', 5, .34, (.8, 1.15)), ('Pasture | Rising', 5, .24, (.75, 1.15)), ('Pasture | Low sprays', 5, .14, (.8, 1.2)),
                    ('Pasture | Combed', 4, .20, (.8, 1.2)), ('Wayside | Grazed', 3, .08, (.8, 1.2))],
         'long': [('Dale | Rough chalk', 4, .30, (.75, 1.1)), ('Fields | Dale slope', 4, .26, (.75, 1.1)), ('Wayside | Bent', 3, .22, (.7, 1.1)),
                  ('Banks | Spent grass', 3, .22, (.45, .85))],
         'edge': [('Bank turf | Tread fringe', 2, .30, (.8, 1.2)), ('Pasture | Stubble', 4, .34, (.8, 1.3)), ('Wayside | Short edge', 2, .24, (.8, 1.2)),
                  ('Wayside | Ribwort', 2, .12, (.8, 1.1))],
         'field': [('Pasture | Stubble', 4, .8, (.8, 1.4)), ('Wayside | Short edge', 2, .2, (.7, 1.1))],
         'wet': [('Banks | Rush sprays', 3, .34, (.7, 1.1)), ('Banks | Sedge', 3, .36, (.8, 1.2)), ('Dale | Rush sprays', 2, .14, (.7, 1.1)),
                 ('Dale | Sedge', 3, .16, (.8, 1.2))]}


if strone.WINTER:
    # Nothing is green but what stands low.
    SWARD['bitten'] = [('Banks | Spent grass', 3, .40, (.30, .55)), ('Pasture | Stubble', 4, .34, (.7, 1.1)), ('Pasture | Close bite', 5, .14, (.7, 1.)), ('Wayside | Bent', 3, .12, (.5, .8))]
    SWARD['long'] = [('Banks | Spent grass', 3, .62, (.5, .95)), ('Wayside | Bent', 3, .38, (.7, 1.1))]


def sward(land, near, walk):
    """The grass, thicker the nearer one comes to it: name and rows of copies."""
    found = {}
    box = walk[0][0]-30., walk[1][0]+10., walk[0][1]-30., walk[1][1]+20.
    close, first, second = getattr(land, 'close', 1.), *getattr(land, 'broad', (7.5, 20.))
    for cell, a, b, salt in ((.53*close, 0., first, 771), (.95*close, first, second, 781), (1.7*close, second, 36., 791)):
        x, y, i, j = spots(cell, box, salt, .5)
        far = near(x, y)
        on = (far >= a) & (far < b) & land.dry(x, y)
        x, y, i, j, far = (v[on] for v in (x, y, i, j, far))
        look = land.form(x, y)
        z = look['z']
        p = np.stack([x, y, 0.*x], 1)
        tuft = noise(p, 2.1, 772)*.6+noise(p, .65, 773)*.4
        # by the loch none grows where the waves reach
        much = (1.-look['bare'])*(1.-.55*look['rock'])*(smooth((z-.95)/.4) if land.wet else 1.)*(1.-.45*land.wooded(x, y, z))
        much *= .45+.35*(close < 1.)+.75*smooth((blots(p, 6.5, 774)*.6+blots(p, 1.7, 775)*.4-.30)/.36)
        on = dice(i, j, salt+2) < much*1.15-.08
        x, y, z, i, j, tuft = (v[on] for v in (x, y, z, i, j, tuft))
        way, wet, bare = (look[k][on] for k in ('way', 'wet', 'bare'))
        dx, dy = land.slope(x, y, .3)
        flat = np.hypot(dx, dy) < 1.9
        q = p[on]
        rank = blots(q, 19., 776)*.5+blots(q, 5., 777)*.5
        damp = smooth((blots(q, 14., 746)*.6+blots(q, 4., 747)*.4-.55)/.06)*smooth((-land.rock.court(x, y)-30.)/10.)
        r = dice(i, j, salt+3)
        field = look['plough'][on] > .4
        sort = np.where(field, 'field', np.where(damp > .5, 'wet', np.where((way < .7) | (bare > .3), 'edge', np.where((rank+.35*(tuft-.5) > .53) | (r < .08), 'long', 'bitten'))))
        for key, table in SWARD.items():
            ids = np.where(flat & (sort == key))[0]
            share = np.cumsum([row[2] for row in table])
            pick = (dice(i[ids], j[ids], salt+4)[None]*share[-1] > share[:, None]).sum(0).clip(0, len(table)-1)
            for k, (name, count, _, (low_, high)) in enumerate(table):
                own = ids[pick == k]
                n = np.minimum((dice(i[own], j[own], salt+5)*count).astype(int), count-1)
                for v in range(count):
                    s = own[n == v]
                    if len(s):
                        row = np.stack([x[s], y[s], z[s]-.004, 2.*np.pi*spun(i[s], j[s], salt), low_+(high-low_)*dice(i[s], j[s], salt+7), np.clip(dx[s], -1.35, 1.35), np.clip(dy[s], -1.35, 1.35)], 1)
                        found.setdefault(f'{name} {v+1:02}', []).append(row)
    return {name: np.concatenate(v) for name, v in found.items()}


# the road before the dyke, beside which alone he walks there
WEST = strone.Line(strone.WAYS[0][0][:9])


def land_near(x, y):
    """Fewer of them the farther one is from where anybody walks."""
    far = np.maximum(np.maximum(-290.-x, x-90.), np.maximum(-198.-y, y-492.))
    return (1.-.6*smooth(far/60.))*np.where(x < -390., smooth((60.-abs(WEST.near(x, y)[1]))/25.), 1.)


def canopy(land, eye=(-20., 32., 28.), first=REAL):
    """The woods beyond, as far as one sees single crowns in them: a cover of domes
    on rays from the castle, and only what does not lie behind a hill."""
    turn = np.linspace(0., 2.*np.pi, 3770)[:-1]
    out = [first-60.]
    while out[-1] < 7000.:
        out.append(out[-1]+max(1.9, .0021*out[-1]))
    r = np.array(out)
    a, r = np.meshgrid(turn, r, indexing='ij')
    x, y = r*np.sin(a), r*np.cos(a)
    shape = x.shape
    x, y, r = x.ravel(), y.ravel(), r.ravel()
    ground = np.concatenate([land.height(x[k:k+200000], y[k:k+200000]) for k in range(0, len(x), 200000)])
    wood = np.concatenate([land.wooded(x[k:k+200000], y[k:k+200000], ground[k:k+200000]) for k in range(0, len(x), 200000)])
    if first == REAL:
        wood = np.where((r > REAL) & single(x, y), 0., wood)
    # what lies behind a hill, with some room since he does not always stand there
    lift = np.arctan2(ground+11.-eye[2], r).reshape(shape)
    # On open ground no wood stands in the way of the next one.
    hides = lift if first == REAL else np.arctan2(ground+np.where(wood > .30, 11., 0.)-eye[2], r).reshape(shape)
    top = np.maximum.accumulate(hides-.0125, 1)
    seen = (lift >= np.concatenate([top[:, :1]-1., top[:, :-1]], 1)).ravel()
    keep = seen & (wood > .30)
    grid = keep.reshape(shape)
    for axis in (0, 1):
        grid = grid | np.roll(grid, 1, axis) | np.roll(grid, -1, axis)
    grid[:, -1] = False
    need = grid.ravel()
    x, y, r, ground, wood = (v[need] for v in (x, y, r, ground, wood))
    # The farther away, the larger the domes: there they stand for a few trees.
    cell = np.where(r < 2600., 8.5, np.where(r < 4300., 13., 20.))
    high, tint, tall = np.full(len(x), -9.), np.zeros(len(x)), np.zeros(len(x))
    i, j = np.floor(x/cell).astype(int), np.floor(y/cell).astype(int)
    for u in (-1, 0, 1):
        for v in (-1, 0, 1):
            k, m = i+u, j+v
            cx, cy = (k+.5+.7*(dice(k, m, 761)-.5))*cell, (m+.5+.7*(dice(k, m, 762)-.5))*cell
            far = np.hypot(x-cx, y-cy)/(cell*(.52+.40*dice(k, m, 763)))
            top = (6.+8.*dice(k, m, 764))*np.clip(1.-far**2.2, 0., 1.)**.75
            own = (far < 1.) & (top > high) & (dice(k, m, 765) < wood*1.5)
            high[own], tint[own], tall[own] = top[own], dice(k, m, 766)[own], dice(k, m, 767)[own]
    p3 = np.stack([x, y, 0.*x], 1)
    # Within a wood the crowns close, and one sees no ground between them.
    close = 5.6*smooth((wood-.42)/.3)
    z = ground+np.where(np.maximum(high, close) > 0., np.maximum(high, close)+1.1*(noise(p3, 5.3, 768)-.5), -.8)
    ids = np.full(len(need), -1)
    ids[need] = np.arange(need.sum())
    ids = ids.reshape(shape)
    ids = np.concatenate([ids, ids[:1]], 0)
    a, b, c, d = ids[:-1, :-1].ravel(), ids[1:, :-1].ravel(), ids[1:, 1:].ravel(), ids[:-1, 1:].ravel()
    on = (np.stack([a, b, c, d]).min(0) >= 0)
    a, b, c, d = (q[on] for q in (a, b, c, d))
    wooded = np.maximum(high, close) > 0.
    on = wooded[np.stack([a, b, c, d])].any(0)
    a, b, c, d = (q[on] for q in (a, b, c, d))
    f = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    q = np.stack([x, y, z], 1)
    g = np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]])
    f[g[:, 2] < 0.] = f[g[:, 2] < 0.][:, ::-1]
    g = np.where(g[:, 2:] < 0., -g, g)
    n = np.zeros_like(q)
    for k in range(3):
        np.add.at(n, f[:, k], g)
    n = kit.unit(n)
    # Pine keeps its green, oak is olive and brown, birch gold.
    up = smooth((ground-90.)/110.)
    kinds = np.array([[.030, .040, .020], [.105, .080, .026], [.066, .058, .022], [.092, .054, .024]])
    pine, gold, olive = .20+.34*up, .34, .32-.14*up
    pick = np.where(tint < pine, 0, np.where(tint < pine+gold, 1, np.where(tint < pine+gold+olive, 2, 3)))
    if strone.WINTER:
        # twigs, violet on birches and grey on oaks
        kinds = np.array([[.028, .038, .020], [.078, .050, .046], [.070, .058, .046], [.062, .050, .040]])
    tone = kinds[pick]*np.exp(.7*(tall-.5)+.7*(noise(p3, 2.4, 769)-.5))[:, None]
    use, f = np.unique(f, return_inverse=True)
    mesh = kit.Mesh()
    mesh.add(q[use], n[use], q[use, :2], tone[use], 'plain', f.reshape(-1, 3), 1.)
    return mesh


def rows(land, plants):
    kinds, x, y, size, turn, lift = plants
    # On a slope the foot of a stem goes deeper into the earth.
    dx, dy = land.slope(x, y, .5)
    foot = 1.15*np.asarray(size, float)*np.array([STEMS.get(str(k), 0.) for k in kinds])
    z = land.height(x, y)+lift-foot*np.minimum(np.hypot(dx, dy), 1.4)
    return [dict(species=str(k), root=[round(float(a), 3), round(float(b), 3), round(float(c), 3)], angle=round(float((t+np.pi) % (2.*np.pi)-np.pi), 3),
                 scale=round(float(np.clip(s, .26, 2.9)), 3)) for k, a, b, c, t, s in zip(kinds, x, y, z, turn, size)]


__all__ = ['trees', 'low', 'canopy', 'rows', 'heights']
