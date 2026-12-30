"""The floor of a wood and the turf beside a road: last year's leaves, twigs, boughs
that the wind has broken, logs and stumps with moss on them, the roots of old
trees, ferns and young growth, and short grass up to the trodden earth."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import floor  # noqa: E402
import ground as city_ground  # noqa: E402
import kit  # noqa: E402
import strone  # noqa: E402
import turf  # noqa: E402
import verge  # noqa: E402
from kit import UP, unit  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

BARK, MOSS = np.array([[.125, .098, .074], [.098, .082, .066], [.155, .128, .098]]), np.array([.062, .082, .022])
DEAD = np.array([.205, .165, .118])
MANY = {'Twigs': 6, 'Bough': 6, 'Log': 4, 'Stump': 3, 'Roots': 6, 'Moss': 5}


def tube(mesh, path, radius, seed, moss=.5, around=11, tone=None, caps=True):
    """A stem along a path: bark with plates and furrows, and moss on its upper side."""
    path = np.asarray(path, float)
    n = len(path)
    d = unit(np.gradient(path, axis=0))
    u = unit(np.cross(d, [.13, .21, .97]))
    v = np.cross(d, u)
    a = np.linspace(0., 2.*np.pi, around+1)
    r = np.broadcast_to(np.asarray(radius, float), n)
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    ss, aa = np.meshgrid(s, a, indexing='ij')
    q = np.stack([ss.ravel()*3., np.cos(aa).ravel()*r.repeat(around+1)*12., np.sin(aa).ravel()*r.repeat(around+1)*12.], 1)+seed
    rough = 1.+(.34*(noise(q, 1.6, 1601)-.5)+.22*(noise(q*[.3, 1., 1.], .45, 1602)-.5)).reshape(aa.shape)
    out = np.cos(aa)[..., None]*u[:, None]+np.sin(aa)[..., None]*v[:, None]
    p = path[:, None]+out*(r[:, None]*rough)[..., None]
    normal = unit(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)))
    normal = np.where((normal*out).sum(-1, keepdims=True) < 0., -normal, normal)
    base = BARK[int(seed) % 3] if tone is None else np.asarray(tone)
    rgb = base*np.exp(.7*(noise(q, .5, 1603)-.5)+.6*(noise(q*[.3, 1., 1.], .3, 1604)-.5)).reshape(*aa.shape, 1)
    green = (smooth((normal[..., 2]-.15+1.1*(noise(q, .8, 1605).reshape(aa.shape)-.5))/.45)*moss)[..., None]
    rgb = rgb+(MOSS*np.exp(.8*(noise(q, .16, 1606)-.5)).reshape(*aa.shape, 1)-rgb)*green
    k = around+1
    i = np.add.outer(np.arange(n-1)*k, np.arange(around)).ravel()
    f = np.concatenate([np.stack([i, i+k, i+k+1], 1), np.stack([i, i+k+1, i+1], 1)])
    x = p.reshape(-1, 3)
    away = (np.cross(x[f[:, 1]]-x[f[:, 0]], x[f[:, 2]]-x[f[:, 0]])*normal.reshape(-1, 3)[f[:, 0]]).sum(1) < 0.
    f[away] = f[away][:, ::-1]
    mesh.add(p, normal, np.stack([aa*r[:, None], ss], -1), np.clip(rgb, .01, .8), 'bark', f, .92)
    if caps:
        for end, way in ((0, -1.), (-1, 1.)):
            if r[end] < .05:
                continue
            # broken, not sawn
            c = path[end]+d[end]*way*r[end]*.25
            ring = p[end, :-1]
            z = np.concatenate([[c], ring])
            j = np.arange(around)
            g = np.stack([0.*j, 1+j, 1+(j+1) % around], 1).astype(int)
            face = np.cross(z[g[:, 1]]-z[g[:, 0]], z[g[:, 2]]-z[g[:, 0]])
            if (face*(d[end]*way)).sum() < 0.:
                g = g[:, ::-1]
            m = np.broadcast_to(d[end]*way, z.shape)
            mesh.add(z, m, np.stack([(z-c)@u[end], (z-c)@v[end]], 1), DEAD*np.exp(.5*(noise(z*9.+seed, .6, 1607)-.5))[:, None], 'endgrain', g, .95)


def bent(rng, long, n=9, wander=.10):
    """A line of so many metres that lies as wood lies, and touches the ground."""
    x = np.linspace(-.5*long, .5*long, n)
    y = np.cumsum(rng.normal(0., wander*long/n, n))
    z = np.cumsum(rng.normal(0., .35*wander*long/n, n))
    z = z-np.minimum(np.interp(x, [x[0], x[-1]], [z[0], z[-1]]), z)
    return np.stack([x, y-y.mean(), z], 1)


def twigs(rng):
    m = kit.Mesh()
    k = int(rng.integers(16, 30))
    for _ in range(k):
        long, a = .07*(6.5**rng.random()), rng.uniform(0., 6.28)
        r = rng.uniform(.0018, .0055)*(.6+long)
        path = bent(rng, long, 5, .35)
        c, s = np.cos(a), np.sin(a)
        path = np.stack([path[:, 0]*c-path[:, 1]*s, path[:, 0]*s+path[:, 1]*c, path[:, 2]*.6], 1)+np.append(rng.normal(0., .28, 2), r*.8)
        kit.rods(m, path[:-1], path[1:], np.linspace(r, r*.6, 4), BARK[rng.integers(3)]*rng.uniform(.7, 1.5), 'bark', 5, .92)
    return m


def bough(rng):
    """A bough that fell some winters ago, with what is left of its branches."""
    m = kit.Mesh()
    long, r = rng.uniform(1.3, 3.0), rng.uniform(.020, .044)
    path = bent(rng, long, 11, .16)+[0., 0., r*.9]
    seed = float(rng.integers(1, 60))
    tube(m, path, np.linspace(r, r*.38, 11), seed, .7, 9)
    for _ in range(int(rng.integers(5, 10))):
        k = int(rng.integers(2, 10))
        side = rng.choice([-1., 1.])
        way = unit(np.array([rng.uniform(.3, .9), side*rng.uniform(.4, 1.), rng.uniform(-.05, .55)]))
        reach = rng.uniform(.18, .75)
        q = path[k]+way*np.linspace(0., reach, 5)[:, None]+rng.normal(0., .02, (5, 3))*np.linspace(0., 1., 5)[:, None]
        q[:, 2] = np.maximum(q[:, 2], .006)
        kit.rods(m, q[:-1], q[1:], r*rng.uniform(.22, .4)*np.linspace(1., .4, 4), BARK[rng.integers(3)]*rng.uniform(.8, 1.3), 'bark', 6, .92)
    return m


def log(rng):
    """A trunk that nobody has fetched: half sunk, half rotten, green on top."""
    m = kit.Mesh()
    long, r = rng.uniform(2.4, 4.2), rng.uniform(.13, .22)
    path = bent(rng, long, 19, .05)+[0., 0., r*.62]
    tube(m, path, r*np.interp(np.linspace(0., 1., 19), [0., .06, .5, .95, 1.], [.82, 1., .95, .84, .66]), float(rng.integers(1, 60)), 1., 22)
    for _ in range(int(rng.integers(1, 4))):
        k, a = int(rng.integers(3, 15)), rng.uniform(.2, 2.9)
        way = np.array([rng.normal(0., .3), np.cos(a), np.sin(a)])
        q = path[k]+unit(way)*np.linspace(r*.7, r+rng.uniform(.06, .28), 4)[:, None]
        tube(m, q, np.linspace(.040, .026, 4), float(rng.integers(1, 60)), .5, 8, DEAD*.8)
    return m


def spread(rng, r, count, long, low=.012):
    """Roots that go out from a stem of the radius r, over the earth and into it."""
    m = kit.Mesh()
    first = rng.uniform(0., 6.28)
    for k in range(count):
        a = first+2.*np.pi*(k+rng.uniform(-.25, .25))/count
        reach = long*rng.uniform(.6, 1.15)
        t = np.linspace(0., 1., 11)
        turn = a+np.cumsum(rng.normal(0., .13, 11))
        step = reach/10.
        xy = np.array([np.cos(a), np.sin(a)])*r*.72+np.concatenate([[[0., 0.]], np.cumsum(np.stack([np.cos(turn[1:]), np.sin(turn[1:])], 1)*step, 0)])
        thick = r*rng.uniform(.15, .24)*(1.-.78*t)
        z = r*.42*np.exp(-t*7.)+low+.020*np.sin(5.*t+k)-.075*t*t-.25*thick
        tube(m, np.column_stack([xy, z]), thick, float(rng.integers(1, 60)), .75, 8, caps=False)
    return m


def stump(rng):
    m = spread(rng, .22, 6, .62)
    high = rng.uniform(.22, .42)
    path = np.stack([np.linspace(0., .02, 7), 0.*np.arange(7), np.linspace(-.08, high, 7)], 1)
    tube(m, path, .22*np.interp(np.linspace(0., 1., 7), [0., .35, 1.], [1.25, 1.02, .94]), float(rng.integers(1, 60)), .9, 44)
    return m


def moss(rng):
    """A few cushions side by side."""
    m = kit.Mesh()
    for _ in range(int(rng.integers(3, 8))):
        at, r = rng.normal(0., .13, 2), rng.uniform(.05, .11)
        a, t = np.meshgrid(np.linspace(0., 2.*np.pi, 15), np.linspace(0., 1.35, 7), indexing='ij')
        q = np.stack([np.cos(a).ravel()*t.ravel()*r, np.sin(a).ravel()*t.ravel()*r, 0.*a.ravel()], 1)+[*at, float(rng.uniform(0., 30.))]
        edge = 1.+.5*(noise(np.stack([np.cos(a).ravel(), np.sin(a).ravel(), q[:, 2]], 1), .8, 1611)-.5)
        # Its rim goes down into the earth, so that no edge lies on it.
        z = .52*r*(1.-t.ravel()**2)+.016*(noise(q, .03, 1612)-.5)-.004
        p = np.stack([at[0]+(q[:, 0]-at[0])*edge, at[1]+(q[:, 1]-at[1])*edge, z], 1)
        grid = p.reshape(*a.shape, 3)
        n = unit(np.cross(np.gradient(grid, axis=1), np.gradient(grid, axis=0))+1e-9)
        n = np.where(n[..., 2:] < 0., -n, n)
        i = np.add.outer(np.arange(14)*7, np.arange(6)).ravel()
        m.add(p, n, p[:, :2]*2., MOSS*rng.uniform(.75, 1.5)*np.exp(1.1*(noise(q, .025, 1613)-.5))[:, None], 'ground', np.concatenate([np.stack([i, i+8, i+7], 1), np.stack([i, i+1, i+8], 1)]), .97, .9)
    return m


MAKES = {'Twigs': twigs, 'Bough': bough, 'Log': log, 'Stump': stump, 'Moss': moss, 'Roots': lambda rng: spread(rng, .30, int(rng.integers(6, 10)), 1.15)}


def put(place, kind, x, y, r, turn, size, sink=0.):
    """Copies of one kind of thing, laid on the slope."""
    if not len(x):
        return
    z = place.land.height(x, y)
    dx, dy = place.land.slope(x, y, .35)
    which = np.minimum((r*MANY[kind]).astype(int), MANY[kind]-1)
    rows = np.stack([x, y, z-sink, 2.*np.pi*turn, size, np.clip(dx, -1.3, 1.3), np.clip(dy, -1.3, 1.3)], 1)
    for k in range(MANY[kind]):
        if (which == k).any():
            place.prototype(f'{kind} {k+1}', lambda k=k: MAKES[kind](place.own(kind, k))).extend(rows[which == k].tolist())


def lie(place, far, box, reach=26.):
    """The floor of the woods as far as somebody comes near it. far(x, y) says how
    many metres it is to trodden ground."""
    from wildwood import spots, spun
    land = place.land

    def pick(cell, salt, much, most=reach):
        x, y, i, j = spots(cell, box, salt, .5)
        f = far(x, y)
        on = (f < most) & (f > .1)
        x, y, i, j, f = (v[on] for v in (x, y, i, j, f))
        look = land.form(x, y)
        wood = land.wooded(x, y, look['z'])*(look['bare'] < .5)*(1.-look['stream'])
        p = np.stack([x, y, 0.*x], 1)
        on = dice(i, j, salt+2) < much(p, wood, f)
        return (v[on] for v in (x, y, i, j))
    lot = lambda p, size, salt: smooth((noise(p, size, salt)-.42)/.22)
    leaves = {}
    for cell, salt, most in ((.60, 1621, 13.), (.95, 1631, reach)):
        x, y, i, j = pick(cell, salt, lambda p, w, f: w*(.26+.62*lot(p, 2.6, 1622))*((f < 13.) if cell < .7 else (f >= 13.)), most)
        dx, dy = land.slope(x, y, .3)
        rows = np.stack([x, y, land.height(x, y)+.004, 2.*np.pi*spun(i, j, salt), .85+.6*dice(i, j, salt+4), dx, dy], 1)
        k = (dice(i, j, salt+5)*floor.DRIFTS).astype(int)
        flat = np.hypot(dx, dy) < .9
        for n in range(floor.DRIFTS):
            leaves.setdefault(f'Fallen leaves {n+1:02}', []).append(rows[flat & (k == n)])
    place.leaves({k: np.concatenate(v) for k, v in leaves.items()})
    for kind, cell, salt, share, low, high, sink in (('Twigs', 1.3, 1641, .46, .8, 1.3, 0.), ('Moss', 1.25, 1651, .42, .8, 1.7, 0.), ('Bough', 4.2, 1661, .40, .8, 1.25, .01),
                                                     ('Log', 13., 1671, .34, .85, 1.2, .05), ('Stump', 15., 1681, .28, .8, 1.35, .02)):
        x, y, i, j = pick(cell, salt, lambda p, w, f: (w > .35)*share*(.5+lot(p, 6.*cell, salt+3))*(f > (1.6 if cell > 4. else .3)))
        size = low+(high-low)*dice(i, j, salt+6)
        put(place, kind, x, y, dice(i, j, salt+4), spun(i, j, salt), size, sink)
        if kind in ('Log', 'Stump'):
            turn = 2.*np.pi*spun(i, j, salt)
            for a, b, t, s in zip(x, y, turn, size):
                place.solid.append(city_ground.rectangle((a, b), (np.cos(t), np.sin(t)), (1.5*s, .2*s) if kind == 'Log' else (.26*s, .26*s)))
    # the roots of the trees that stand there
    from wildwood import STEMS
    kinds, x, y, size, turn = place.tall[:5]
    r = size*np.array([STEMS.get(str(k), 0.) for k in kinds])
    on = (r > .15) & (far(x, y) < reach+4.) & np.array([str(k) not in ('hazel', 'juniper', 'sallow', 'hazel-bare') for k in kinds], bool)
    x, y, r, turn = (v[on] for v in (x, y, r, turn))
    put(place, 'Roots', x, y, (turn*7.3) % 1., (turn/6.2831) % 1., np.clip(r/.30, .4, 2.2), .02)


def plants(land, far, box, reach=30.):
    """What grows on that floor: ferns, bracken where light comes in, brambles, and the
    seedlings of the trees above."""
    from wildwood import bare, spots
    x, y, i, j = spots(1.05, box, 1691, .48)
    f = far(x, y)
    on = (f > .7) & (f < reach)
    x, y, i, j, f = (v[on] for v in (x, y, i, j, f))
    look = land.form(x, y)
    wood = land.wooded(x, y, look['z'])*(look['bare'] < .3)*(1.-look['stream'])*(look['way'] > .5)
    p = np.stack([x, y, 0.*x], 1)
    r = dice(i, j, 1692)
    out = []
    low = 0.
    for name, share, size, patch, a, b in (('fern', .13, 7., 1693, .55, 1.25), ('bracken', .09, 13., 1694, .6, 1.15), ('bracken-dry', .13, 13., 1700, .6, 1.1), ('bramble', .09, 9., 1695, .6, 1.2),
                                           ('holly', .012, 20., 1696, .10, .30), ('hazel', .018, 20., 1697, .14, .36)):
        want = share*(.25+1.5*smooth((blots(p, size, patch)-.45)/.12))*(wood > .3)
        own = (r >= low) & (r < low+want)
        low = low+want
        out.append((np.full(own.sum(), name, object), x[own], y[own], a+(b-a)*dice(i, j, 1698)[own], 2.*np.pi*dice(i, j, 1699)[own], np.full(own.sum(), -.03)))
    if strone.WINTER:
        # ferns and brambles have died down
        out = [row for row in out if len(row[0]) and row[0][0] not in ('fern', 'bramble')]
    kinds, *rest = (np.concatenate(q) for q in zip(*out))
    return (bare(kinds), *rest)


def verges(place, far, box, reach=4.6):
    """Short turf up to the trodden earth, blade by blade, and its ragged edge."""
    from wildwood import spots, spun
    land = place.land
    x, y, i, j = spots(.46, box, 1701, .5)
    f = far(x, y)
    on = (f > -.45) & (f < reach)
    x, y, i, j, f = (v[on] for v in (x, y, i, j, f))
    look = land.form(x, y)
    p = np.stack([x, y, 0.*x], 1)
    grows = (1.-look['bare'])*(1.-look['rock'])*(1.-.72*land.wooded(x, y, look['z']))*(1.-look['stream'])*(1.-look['plough'])*(1.-look.get('peat', 0.*x))*(1.-look.get('snow', 0.*x))
    if land.wet:
        grows = grows*smooth((look['z']-.95)/.4)
    fade = 1.-.70*smooth((f-.5*reach)/(.5*reach))
    on = dice(i, j, 1703) < grows*fade*(.55+.75*smooth((blots(p, 3.1, 1704)-.30)/.3))
    x, y, i, j, f, grows, z = (v[on] for v in (x, y, i, j, f, grows, look['z']))
    p = np.stack([x, y, 0.*x], 1)
    dx, dy = land.slope(x, y, .16)
    dry = blots(p, 5., 1705)*.6+dice(i, j, 1706)*.4 > (.30 if strone.WINTER else land.lush)
    kind = np.where(grows < .62, 'Turf edge', np.where(dry, 'Dry turf', 'Turf'))
    flat = np.hypot(dx, dy) < 1.25
    for name, (count, _) in turf.KINDS.items():
        own = np.where((kind == name) & flat)[0]
        k = np.minimum((dice(i[own], j[own], 1707)*count).astype(int), count-1)
        rows = np.stack([x[own], y[own], z[own], 2.*np.pi*spun(i[own], j[own], 1708), .85+.4*dice(i[own], j[own], 1709), dx[own], dy[own]], 1)
        for n in range(count):
            if (k == n).any():
                full = f'{name} {n+1:02}'
                place.prototype(full, lambda full=full: turf.make(full)).extend(rows[k == n].tolist())


def tufts(land, far, box, reach=9.):
    """Grass beside trodden ground, as thick and as mixed as in the village, see verge.py."""
    from wildwood import spots, spun
    x, y, i, j = spots(.5, box, 1711, .46)
    f = far(x, y)
    on = (f > 0.) & (f < reach)
    x, y, i, j, f = (v[on] for v in (x, y, i, j, f))
    look = land.form(x, y)
    grows = (1.-look['bare'])*(1.-look['rock'])*(1.-.6*land.wooded(x, y, look['z']))*(1.-look['stream'])*(1.-look['plough'])*(1.-look.get('peat', 0.*x))*(1.-look.get('snow', 0.*x))
    if land.wet:
        grows = grows*smooth((look['z']-.95)/.4)
    p = np.stack([x, y, 0.*x], 1)
    loose = .62+.76*smooth((noise(p, 6., 332)*.6+noise(p, 1.6, 333)*.4-.30)/.36)
    on = dice(i, j, 1713) < .25*verge.much(f)*loose*grows
    x, y, i, j, f, z = (v[on] for v in (x, y, i, j, f, look['z']))
    dx, dy = land.slope(x, y, .3)
    names = verge.pick(f, dice(i, j, 1714), dice(i, j, 1715))
    low, high = verge.SIZE
    rows = np.stack([x, y, z-.004, 2.*np.pi*spun(i, j, 1716), low+(high-low)*dice(i, j, 1717), dx, dy], 1)
    flat = np.hypot(dx, dy) < 1.35
    return {name: rows[flat & (names == name)] for name in sorted(set(names[flat]))}


__all__ = ['lie', 'plants', 'verges', 'tufts', 'UP']
