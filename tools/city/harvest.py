"""Corn in September, cut and uncut: sheaves for the stooks in the fields, what lies on the
ground beside them, and wheat and barley that still stand.

Every stalk is a round one of its own with a knot in it, and every ear is made of its husks,
because people walk up to them. outland.py says where all of it goes. A sheaf leans towards +y
from its foot at the origin, so that the ones of a stook need only be turned.

E: bread wheat and rivet wheat grew at Wharram, and the second has a beard (S. Wrathmell, A
History of Wharram Percy, 2012, p. 320), and barley. E, for the same hills in 1641: twelve
sheaves to a stook, nine of them on their feet in three rows of three with their heads
together and three laid over the top, for wheat and for barley alike; bands were twisted from
the corn itself; ripe barley hangs its ears straight down with the beard stiff and wide (H.
Best, Rural Economy in Yorkshire in 1641, Surtees Society 33, 1857, pp. 43 to 45, 53 and 54).
R: that it was done in the same way in 1368. C: every measure and colour below, and that some
stooks have not got their three upper sheaves yet."""
import numpy as np

import kit
import weeds
from kit import unit
from weather import noise, smooth

TAU, UP = 2.*np.pi, kit.UP
# Straw of one field is never of one colour: bleached, golden, and grey or brown where rain
# and earth got at it. Linear red, green and blue.
STRAW = np.array([(.560, .372, .135), (.500, .310, .095), (.610, .430, .185), (.440, .262, .086), (.480, .335, .150), (.530, .325, .108), (.360, .222, .082), (.330, .250, .150)])
HUSK = np.array([(.540, .372, .150), (.590, .425, .195), (.470, .312, .118), (.550, .395, .190)])
BLADE = np.array([(.430, .335, .190), (.370, .275, .145), (.480, .390, .240), (.300, .225, .125)])            # dry leaves
PALE = np.array([(.560, .415, .190), (.600, .450, .215), (.510, .365, .150), (.540, .400, .200)])   # barley
OF = dict(barley=PALE, oats=PALE)                                 # the others have straw and husks of two kinds
KNOT, FOOT = np.array([.105, .056, .022]), np.array([.215, .150, .078])
# How far it is round a sheaf from its foot to its ears, as shares of its length.
SHARE = 0., .10, .26, .43, .50, .57, .72, .87, 1.
ROUND = .186, .164, .142, .120, .114, .121, .148, .176, .186
BAND = .50


def dice(*seeds):
    return np.random.default_rng([1369, 77, *seeds])


def tones(rng, k, of=STRAW, spread=.13):
    """k different stalks, a few of them much darker than the rest."""
    own = of[rng.integers(len(of), size=k)]*np.exp(rng.normal(0., spread, (k, 1)))
    return own*np.where(rng.random((k, 1)) < .10, .66, 1.)


def pieces(mesh, p, n, rgb, faces, rough=.62, through=0.):
    """Many pieces with the same faces: p has pieces, corners, xyz."""
    k, m = p.shape[:2]
    f = (np.asarray(faces)[None]+np.arange(k)[:, None, None]*m).reshape(-1, 3)
    mesh.add(p, unit(n), 0.*p[..., :2], np.clip(rgb, .004, .80), 'blades' if through else 'plain', f, rough, through)


def tubes(mesh, path, radius, rgb, sides=3, rough=.58, end=None):
    """Round stalks along paths of k, rings, xyz. rgb has a colour for each ring. With end they
    are cut off there and one looks into the hollow."""
    k, rings, _ = path.shape
    ahead = unit(np.gradient(path, axis=1))
    # one side for the whole stalk, so that it does not twist
    away = unit(np.cross(path[:, -1]-path[:, 0], np.where(abs(ahead[:, :1, 2]) > .8, [[1., 0., 0.]], [[0., 0., 1.]])))
    e = unit(np.cross(ahead, np.broadcast_to(away[:, None], path.shape)))
    g = np.cross(ahead, e)
    a = np.arange(sides)*TAU/sides
    ring = e[:, :, None]*np.cos(a)[:, None]+g[:, :, None]*np.sin(a)[:, None]
    radius = np.broadcast_to(radius, (k, rings))[..., None, None]
    q = path[:, :, None]+ring*radius
    tone = np.broadcast_to(np.broadcast_to(rgb, (k, rings, 3))[:, :, None], q.shape)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(rings-1), np.arange(sides), indexing='ij'))
    u = (j+1) % sides
    f = np.concatenate([np.stack([i*sides+j, i*sides+u, (i+1)*sides+u], 1), np.stack([i*sides+j, (i+1)*sides+u, (i+1)*sides+j], 1)])
    pieces(mesh, q.reshape(k, -1, 3), ring.reshape(k, -1, 3), tone.reshape(k, -1, 3), f, rough)
    for at, way in ((0, -1.), (rings-1, 1.)):
        if end is None or at not in (end if isinstance(end, tuple) else (end % rings,)):
            continue
        # the wall of the stalk is light, and its inside dark
        mid = path[:, at][:, None]
        c = np.concatenate([q[:, at], mid], 1)
        face = [(s, (s+1) % sides, sides) for s in range(sides)]
        pieces(mesh, c, np.broadcast_to(way*ahead[:, at][:, None], c.shape), np.concatenate([tone[:, at]*1.12, tone[:, at, :1]*.32], 1), face, .85)


def crowns(mesh, foot, ahead, out, long, wide, rgb, three=True):
    """Spikelets: a hollow shell round the axis of an ear that ends in three tips or in two."""
    ahead = unit(ahead)
    side = unit(np.cross(ahead, out)+1e-9)
    out = np.cross(side, ahead)
    if three:
        form = (0, 0, 0), (.44, -1, 0), (.46, -.44, .74), (.46, .44, .74), (.44, 1, 0), (.93, -.86, .10), (1., 0, .62), (.93, .86, .10)
        look = (-.7, 0, 1), (0, -1, .15), (0, -.4, 1), (0, .4, 1), (0, 1, .15), (.5, -.8, .4), (.6, 0, 1), (.5, .8, .4)
        tint = .52, .84, .96, .96, .84, 1.18, 1.26, 1.18
        faces = (0, 1, 2), (0, 2, 3), (0, 3, 4), (1, 5, 2), (2, 6, 3), (3, 7, 4)
    else:
        form = (0, 0, 0), (.46, -1, 0), (.48, 0, .78), (.46, 1, 0), (.95, -.70, .20), (.95, .70, .20)
        look = (-.7, 0, 1), (0, -1, .2), (0, 0, 1), (0, 1, .2), (.5, -.7, .6), (.5, .7, .6)
        tint = .52, .84, 1., .84, 1.18, 1.18
        faces = (0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 5, 3)
    form, look = np.array(form, float), np.array(look, float)
    axes = np.stack([ahead, side, out], 1)
    size = np.stack([long, wide, wide], 1)
    p = foot[:, None]+np.einsum('kj,cj,cjx->ckx', form, size, axes)
    pieces(mesh, p, np.einsum('kj,cjx->ckx', look, axes), rgb[:, None]*np.array(tint)[None, :, None], faces, .64)


def awns(mesh, foot, way, out, rgb, wide=.00042):
    """The beard: narrow blades with an edge along their middle, from a husk to a fine point."""
    ahead = unit(way)
    side = unit(np.cross(ahead, out)+1e-9)
    out = np.cross(side, ahead)
    p = np.stack([foot-wide*side, foot+.9*wide*out, foot+wide*side, foot+way], 1)
    n = np.stack([out-side, out, out+side, out], 1)
    pieces(mesh, p, n, rgb[:, None]*np.array([.9, 1., .9, 1.25])[None, :, None], ((0, 1, 3), (1, 2, 3)), .6)


def ears(mesh, rng, foot, ahead, rgb, long, places=16, beard=None, sag=0., three=True, thick=1., open_=0.):
    """Ears of corn: spikelets in two rows. beard is the length of it for each ear, or nothing,
    and sag how far the tip hangs below the way ahead, as a share of the length."""
    k = len(foot)
    if not k:
        return
    ahead, long, sag = unit(ahead), np.broadcast_to(long, (k,)), np.broadcast_to(sag, (k,))
    face = rng.normal(0., 1., (k, 3))
    across = unit(np.cross(ahead, face))
    t = (np.arange(places)+.3)/places
    row = np.where(np.arange(places) % 2, 1., -1.)
    fall = -UP[None]*(sag*long)[:, None]
    mid = foot[:, None]+ahead[:, None]*(t*long[:, None])[..., None]+fall[:, None]*(t**2)[None, :, None]
    way = unit(ahead[:, None]+fall[:, None]*2.*t[None, :, None]/long[:, None, None])
    size = np.interp(t, [0., .12, .35, .75, 1.], [.70, .92, 1., .90, .66])*long[:, None]/.082
    out = across[:, None]*row[None, :, None]
    lean = .22+open_+rng.normal(0., .05, (k, places))
    to = way*np.cos(lean)[..., None]+out*np.sin(lean)[..., None]+rng.normal(0., .05, (k, places, 3))
    n = k*places
    at, to, out, size = (mid+.0006*out).reshape(n, 3), unit(to.reshape(n, 3)), np.broadcast_to(out, (k, places, 3)).reshape(n, 3), size.ravel()
    tone = np.repeat(rgb, places, 0)*rng.uniform(.84, 1.12, (n, 1))
    reach = .0132*size*rng.uniform(.92, 1.10, n)
    crowns(mesh, at, to, out, reach, .0041*thick*size*rng.uniform(.92, 1.08, n), tone, three)
    if beard is not None:
        far = np.repeat(np.broadcast_to(beard, (k,)), places)
        has = far > 0.
        d = unit(to+.12*out+rng.normal(0., .09, (n, 3)))*(far*rng.uniform(.72, 1.1, n))[:, None]
        awns(mesh, (at+to*.9*reach[:, None])[has], d[has], out[has], tone[has]*1.08)


def panicles(mesh, rng, foot, ahead, out, rgb, long, many=11):
    """Ears of oats: thin branches to all sides, each with a spikelet that hangs from it."""
    k = len(foot)
    n = k*many
    t = np.tile(np.linspace(.12, 1., many), k)+rng.normal(0., .03, n)
    own, long = np.repeat(np.arange(k), many), np.broadcast_to(long, (k,))
    fall = unit(out*[1., 1., 0.]+rng.normal(0., .25, (k, 3))*[1., 1., 0.])
    axis = lambda s: foot[own]+ahead[own]*(s*long[own])[:, None]+(fall[own]*.30-UP*.32)*(long[own]*s**2)[:, None]
    s = np.linspace(0., 1., 4)
    line = foot[:, None]+ahead[:, None]*(s*long[:, None])[..., None]+(fall*.30-UP*.32)[:, None]*(long[:, None]*s**2)[..., None]
    tubes(mesh, line, np.array([[.0012, .0010, .0007, .0004]]), rgb[:, None], 3)
    turn = rng.uniform(0., TAU, n)
    way = unit(np.stack([np.cos(turn), np.sin(turn), rng.uniform(-.2, .7, n)], 1)+.5*fall[own])
    far = rng.uniform(.022, .060, n)*(1.15-.7*t)
    root = axis(t)
    tip = root+way*far[:, None]-UP*(.45*far)[:, None]
    tone = rgb[own]*rng.uniform(.88, 1.12, (n, 1))
    awns(mesh, root, tip-root, way, tone*.9, .00050)
    hang = unit(-UP+.35*way+rng.normal(0., .18, (n, 3)))
    crowns(mesh, tip, hang, way, rng.uniform(.019, .026, n), rng.uniform(.0030, .0042, n), tone*1.08, False)


def neck(p, d, nod, out, long, rings=4):
    """How the stalk goes on to the ear: it bends down towards out, by nod from 0 to 1."""
    k = len(p)
    aim = unit(np.asarray(out, float)*.55-UP)
    q, way = [p], []
    for s in np.linspace(0., 1., rings):
        w = (np.broadcast_to(nod, (k,))*s**1.3)[:, None]
        way.append(unit(d*(1.-w)+aim*w))
        q.append(q[-1]+way[-1]*(np.broadcast_to(long, (k,))/rings)[:, None])
    return np.stack(q, 1), way[-1]


def leaves(mesh, rng, foot, way, long, wide, rgb, droop=.6, rings=4):
    """Dry blades, folded along their middle, that hang and curl."""
    k = len(foot)
    if not k:
        return
    s = np.linspace(0., 1., rings)
    way = unit(way)
    q = foot[:, None]+way[:, None]*(long[:, None]*s)[..., None]*(1.-.25*np.broadcast_to(droop, (k,))[:, None, None]*s[None, :, None])
    q = q-UP*((np.broadcast_to(droop, (k,))*long)[:, None]*s**2)[..., None]
    ahead = unit(np.gradient(q, axis=1))
    side = unit(np.cross(ahead, UP)+1e-6)
    out = np.cross(side, ahead)
    turn = rng.normal(0., .7, (k, 1))+rng.normal(0., 1.3, (k, 1))*s
    c, d = np.cos(turn)[..., None], np.sin(turn)[..., None]
    side, out = c*side+d*out, c*out-d*side
    half = (.5*np.broadcast_to(wide, (k,))[:, None]*np.interp(s, [0., .2, .6, 1.], [.7, 1., .8, .06]))[..., None]
    p = np.stack([q-half*side+.45*half*out, q, q+half*side+.45*half*out], 2)
    n = np.stack([out+.5*side, out, out-.5*side], 2)
    tone = np.broadcast_to(rgb[:, None, None]*np.linspace(.88, 1.12, rings)[None, :, None, None], p.shape)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(rings-1), np.arange(2), indexing='ij'))
    a = 3*i+j
    f = np.concatenate([np.stack([a, a+1, a+4], 1), np.stack([a, a+4, a+3], 1)])
    pieces(mesh, p.reshape(k, -1, 3), n.reshape(k, -1, 3), tone.reshape(k, -1, 3), f, .8, .09)


# Sheaves


class Sheaf:
    """What is bound together: its axis, and how far it is round it at each share of it."""

    def __init__(self, rng, axis, long, thick=1., stands=True, flat=1.):
        """axis holds points of the middle line from the foot to the ears. One that lies on
        others is not as high as it is wide, by flat."""
        self.long, self.stands, self.flat = long, stands, flat
        self.line, self.thick = np.asarray(axis, float), thick
        self.phase = rng.uniform(0., TAU, 5)
        self.twist = rng.normal(0., .22)
        d = unit(np.gradient(self.line, axis=0))
        self.ahead = d
        side = unit(np.cross(d, np.broadcast_to([0., d[0, 2], -d[0, 1]], d.shape)))
        self.side, self.over = side, np.cross(d, side)

    def frame(self, t):
        s = np.clip(t, 0., 1.)*(len(self.line)-1)
        i = np.minimum(s.astype(int), len(self.line)-2)
        u = (s-i)[..., None]
        at = lambda v: v[i]*(1.-u)+v[i+1]*u
        beyond = (t-np.clip(t, 0., 1.))[..., None]*self.long
        ahead = unit(at(self.ahead))
        return at(self.line)+ahead*beyond, ahead, unit(at(self.side)), unit(at(self.over))

    def round(self, t, a):
        r = np.interp(t, SHARE, ROUND)*self.thick
        free = np.clip(abs(t-BAND)/.3, 0., 1.)
        p = self.phase
        return r*(1.+.05*np.cos(2.*a+p[0])+free*(.045*np.cos(3.*a+p[1]+3.*t)+.030*np.cos(5.*a+p[2]-4.*t)+.020*np.cos(9.*a+p[3])))

    def at(self, t, a, deep=1.):
        """Points, and the way outwards."""
        c, _, x, y = self.frame(t)
        b = a+self.twist*(t-BAND)
        way = np.cos(b)[..., None]*x+self.flat*np.sin(b)[..., None]*y
        return c+way*(deep*self.round(t, b))[..., None], unit(np.cos(b)[..., None]*x+np.sin(b)[..., None]*y/self.flat)

    def foot(self, a, deep):
        """At which share a stalk begins. That of one which stands is as level as the ground,
        however much it leans."""
        if not self.stands:
            return 0.*a
        z = lambda t: self.at(t+0.*a, a, deep)[0][..., 2]
        low = z(0.)
        return -.10*low/np.maximum(z(.10)-low, .02)


def stalks(b, mesh, rng, k, crop, deep, high, seen=True, sides=3, stout=1., knots=True):
    """k stalks on the outside of a sheaf or within it, from the cut end to where the ear
    begins. Returns their ends, the way they go there, and the way outwards."""
    # Where a stalk has its knot one sees it, and above it the foot of a leaf is wrapped round it.
    knot = np.where(rng.random(k) < .5, rng.uniform(.12, .40, k), rng.uniform(.60, .84, k))[:, None]
    base = np.array([0., .20, .43, .57, .76, 1.] if seen and knots else [0., .24, .50, .74, 1.] if seen else [0., .45, .70, 1.])
    t = np.repeat(base[None], k, 0)
    if seen and knots:
        t = np.sort(np.concatenate([t, knot-.0045, knot, knot+.0045], 1), 1)
    share = t
    a, d = rng.uniform(0., TAU, (k, 1)), deep[0]+(deep[1]-deep[0])*rng.random((k, 1))
    foot = b.foot(a, d)[:, 0]+np.abs(rng.normal(0., .014, k))-.006
    end = high+.045*np.clip(rng.normal(0., 1., k), -2.4, 1.5)
    t = foot[:, None]+(end-foot)[:, None]*t
    free = np.clip(abs(t-BAND)/.38, 0., 1.)
    # None is quite straight, and none follows its neighbour.
    wave = lambda size: rng.normal(0., size, (k, 1))*np.sin(np.pi*np.clip(2.*abs(t-BAND), 0., 1.))+rng.normal(0., size, (k, 1))*(t-BAND)*1.6
    a = a+free*(wave(.10)+rng.normal(0., .010, t.shape))
    out_ = np.minimum(.05*rng.normal(0., 1., (k, 1))**2, .26)*free**1.5
    d = d+free*wave(.035)+out_*seen
    p, out = b.at(t, a, d)
    own = tones(rng, k, OF.get(crop, STRAW))
    # stained by earth at the foot, bleached above
    rgb = own[:, None]*np.interp(share, [0., .10, .35, 1.], [.70, .90, 1., 1.06])[..., None]
    rgb = rgb+(FOOT-rgb)*(np.clip(1.-share/.10, 0., 1.)*rng.uniform(.1, .8, (k, 1)))[..., None]
    wrap = (share > knot)*(share < knot+rng.uniform(.06, .20, (k, 1)))*(rng.random((k, 1)) < .7)
    rgb = rgb+(rgb*[.86, .95, 1.22]*1.05-rgb)*wrap[..., None]
    r = stout*rng.uniform(.00170, .00255, (k, 1))*np.interp(share, [0., .6, 1.], [1.06, .96, .66])*(1.+.22*wrap)
    if seen and knots:
        on = abs(share-knot) < 1e-9
        rgb[on], r = KNOT*rng.uniform(.8, 1.8, (int(on.sum()), 1)), np.where(on, r*1.32, r)
    tubes(mesh, p, r, rgb, sides, end=0 if seen else None)
    return p[:, -1], unit(p[:, -1]-p[:, -2]), out[:, -1]


def headed(mesh, rng, crop, p, d, out, rgb, fine=True, big=1.):
    """Ears on the ends of stalks. Those of barley hang, and all of them have beards."""
    k = len(p)
    if crop == 'oats':
        q, way = neck(p, d, rng.uniform(.05, .45, k), out, rng.uniform(.03, .06, k), 2)
        tubes(mesh, q, np.linspace(.0013, .0011, q.shape[1])[None], rgb[:, None], 3)
        panicles(mesh, rng, q[:, -1], way, out, rgb, rng.uniform(.13, .20, k), 11 if fine else 7)
        return
    if crop == 'barley':
        nod, long, places, reach = rng.uniform(.55, 1.05, k), rng.uniform(.066, .092, k), 13, rng.uniform(.085, .135, k)
        q, way = neck(p, d, nod, out+rng.normal(0., .5, (k, 3))*[1., 1., 0.], rng.uniform(.05, .09, k), 4 if fine else 2)
        ears_ = dict(places=places if fine else 9, beard=reach, sag=.12, three=fine, thick=.84, open_=-.06)
    else:
        nod, long, places = np.clip(rng.gamma(1.6, .16, k), 0., .9), rng.uniform(.072, .104, k), 16
        q, way = neck(p, d, nod, out+rng.normal(0., .6, (k, 3))*[1., 1., 0.], rng.uniform(.03, .06, k), 3 if fine else 1)
        # Some of the wheat in such a field was bearded, and some was not.
        reach = np.where(rng.random(k) < (.30 if crop == 'wheat' else .85), rng.uniform(.05, .095, k), 0.)
        ears_ = dict(places=places if fine else 11, beard=reach, sag=rng.uniform(0., .16, k), three=fine)
    tubes(mesh, q, np.linspace(.00125, .00100, q.shape[1])[None], rgb[:, None], 3)
    ears(mesh, rng, q[:, -1], way, rgb*rng.uniform(.88, 1.08, (k, 1)), long*big, **ears_)


def core(b, mesh, rng, crop, low=.022, high=.90, deep=.86, columns=112, shut=.70):
    """What lies within, where one looks between the stalks: pressed straw in the dark."""
    t = np.array([low, .10, .22, .36, .46, .54, .66, high-.12, high-.04, high])
    a = np.arange(columns)*TAU/columns
    rib = np.where(np.arange(columns) % 2, 1., .950)*(1.+rng.normal(0., .012, columns))
    d = deep*rib[None]*np.interp(t, [low, .62, min(high-.05, .80), high], [1., 1., .5*(.93+shut), shut])[:, None]
    t = np.maximum(t[:, None], b.foot(a, d[0])[None]+low+.004*np.arange(len(t))[:, None])
    p, out = b.at(t, np.repeat(a[None], len(t), 0), d)
    own = tones(rng, columns, OF.get(crop, STRAW), .3)*.34*np.where(np.arange(columns) % 2, 1.30, .62)[:, None]
    i, j = (v.ravel() for v in np.meshgrid(np.arange(len(t)-1), np.arange(columns), indexing='ij'))
    k, u = i*columns+j, i*columns+(j+1) % columns
    f = np.concatenate([np.stack([k, u, u+columns], 1), np.stack([k, u+columns, k+columns], 1)])
    pieces(mesh, p.reshape(1, -1, 3), out.reshape(1, -1, 3), np.broadcast_to(own[None], p.shape).reshape(1, -1, 3), f, .9)
    # closed at both ends
    for row, way in ((0, -1.), (len(t)-1, 1.)):
        c = b.frame(np.array([t[row].mean()]))[1]
        q = np.concatenate([p[row], p[row].mean(0)[None]+way*.012*c])
        pieces(mesh, q[None], np.broadcast_to(way*c, (1, columns+1, 3)), np.concatenate([own, own[:1]])[None]*.45, [(k, (k+1) % columns, columns) for k in range(columns)], .9)


def bound(b, mesh, rng, crop, thick=.0165, wide=.026, strands=5, n=44):
    """The band: a twist of the same straw drawn round it, its ends turned round each other
    and pushed under."""
    turns = 10
    a = np.linspace(0., TAU, n+1)+rng.uniform(0., TAU)
    slack = 1.+.012*np.sin(2.*a+rng.uniform(0., 6.))
    t = np.full(n+1, BAND)+.010*np.sin(a+rng.uniform(0., 6.))
    p, out = b.at(t, a, slack)
    c, ahead, _, _ = b.frame(t)
    p = p+out*.45*thick
    for k in range(strands):
        w = TAU*(k/strands+turns*np.arange(n+1)/n)+rng.normal(0., .12, n+1)
        q = p+out*(.52*thick*np.cos(w)*rng.uniform(.85, 1.1))[:, None]+ahead*(.40*wide*np.sin(w))[:, None]
        own = tones(rng, 1, OF.get(crop, STRAW))[0]
        tubes(mesh, q[None], rng.uniform(.0040, .0050), own*np.exp(rng.normal(0., .10, (1, n+1, 1))), 3)
    # the ends, twisted together and tucked in beside the band
    m = 14
    s = np.linspace(0., 1., m)
    a0 = a[0]+.75*s
    q0, out0 = b.at(BAND+.018*np.sin(np.pi*s)*rng.choice([-1., 1.]), a0, 1.+0.*s)
    q0 = q0+out0*(thick*(1.55-1.35*smooth((s-.55)/.45))*smooth((s+.25)/.4))[:, None]
    up = b.frame(np.full(m, BAND))[1]
    for k in range(5):
        w = TAU*(k/5+2.2*s)
        q = q0+out0*(.48*thick*np.cos(w))[:, None]+up*(.34*wide*np.sin(w))[:, None]
        tubes(mesh, q[None], .0040, tones(rng, 1, OF.get(crop, STRAW))[0]*np.ones((1, m, 1)), 4)
    k = 18
    way = unit(q0[-4]-q0[-6]+1e-6)
    d = unit(way+rng.normal(0., .45, (k, 3))+.35*out0[-4])
    s = np.linspace(0., 1., 4)
    long = rng.uniform(.04, .15, k)
    q = q0[-4]+rng.normal(0., .005, (k, 1, 3))+d[:, None]*(long[:, None]*s)[..., None]-UP*(.35*long[:, None]*s**2)[..., None]
    tubes(mesh, q, .0018, tones(rng, k)[:, None], 3, end=-1)


def loose(b, mesh, rng, crop, blades_=46, broken=16):
    """Dry leaves that hang between the stalks, and stalks that broke and stand out."""
    t, a = rng.uniform(.10, .92, blades_), rng.uniform(0., TAU, blades_)
    t = np.where(abs(t-BAND) < .07, t+.14, t)
    p, out = b.at(t, a, .99)
    ahead = b.frame(t)[1]
    side = np.cross(ahead, out)
    leaves(mesh, rng, p, ahead*rng.choice([-1., 1., 1.], (blades_, 1))*.9+out*rng.uniform(.15, .8, (blades_, 1))+side*rng.normal(0., .5, (blades_, 1)), rng.uniform(.07, .20, blades_), rng.uniform(.004, .008, blades_),
           tones(rng, blades_, BLADE), rng.uniform(.2, .9, blades_), 6)
    k = broken
    t, a = np.where(rng.random(k) < .5, rng.uniform(.04, .40, k), rng.uniform(.60, .86, k)), rng.uniform(0., TAU, k)
    p, out = b.at(t, a, .97)
    ahead = b.frame(t)[1]
    way = unit(ahead*np.where(t < BAND, -1., 1.)[:, None]+rng.normal(0., .35, (k, 3)))
    far = unit(way*.55+out*rng.uniform(.35, 1.2, (k, 1))-UP*.15)
    q = np.stack([p-way*.05, p, p+far*.006, p+far*rng.uniform(.05, .17, (k, 1))], 1)
    tubes(mesh, q, .0019, tones(rng, k)[:, None], 3, end=-1)


def upright(lean, long):
    """The middle line of a sheaf on its feet, which gives way a little under its ears."""
    s = np.linspace(0., 1., 12)
    a = lean*(1.+.55*(s-.3))
    step = np.stack([0.*s, np.sin(a), np.cos(a)], 1)*long/11.
    return np.concatenate([[[0., 0., 0.]], np.cumsum(step[:-1], 0)])


def draped(long, high=1.07, back=-.46):
    """That of one which lies over the heads of the others, its cut end a little higher than
    they are and its ears hanging down on the far side."""
    s = np.linspace(0., 1., 14)
    a = .10-1.18*s**1.7
    step = np.stack([0.*s, np.cos(a), np.sin(a)], 1)*long/13.
    return np.concatenate([[[0., back, high]], [0., back, high]+np.cumsum(step[:-1], 0)])


def flat(long, high=.105, rise=.055):
    """That of one which lies, its cut end a little lower than its ears."""
    s = np.linspace(0., 1., 8)
    return np.stack([0.*s, long*s, high+rise*s-.02*np.sin(np.pi*s)], 1)


def sheaf(rng, crop='wheat', lean=.16, stems=430, within=90, butts=1500, dry=46):
    """A sheaf of wheat, of 'rivet' wheat, which is bearded, of barley or of oats. It leans by so much,
    or hangs 'over' the heads of others, or 'lies' in a heap or in a rick. One that is 'held'
    has the middle of its band at the origin and its ears towards +z."""
    mesh = kit.Mesh()
    long = rng.uniform(1.02, 1.10)*dict(barley=.93, oats=.95).get(crop, 1.)
    if lean == 'held':
        long = .98
        line = upright(0., long)-[0., 0., BAND*long]
    else:
        line = draped(long) if lean == 'over' else flat(long) if lean == 'lies' else upright(lean, long)
    stands = not isinstance(lean, str)
    b = Sheaf(rng, line, long, rng.uniform(.96, 1.06)*(1.10 if lean == 'held' else 1.), stands, .60 if lean == 'lies' else 1.)
    core(b, mesh, rng, crop, high=.80 if lean == 'lies' else .90, columns=112 if stems > 400 else 84, shut=.15 if lean == 'held' else .70, deep=.92 if lean == 'held' else .86)
    light = lean == 'held' or stems < 250
    p, d, out = stalks(b, mesh, rng, stems, crop, (.85, 1.03), .965, stout=1.2 if light else 1., knots=not light)
    # The ears that one sees are on these stalks, and others fill the space between them.
    k = int((.27 if light else .32)*stems)
    own = OF.get(crop, HUSK)
    headed(mesh, rng, crop, p[:k], d[:k], out[:k], tones(rng, k, own, .10), not light)
    p, d, out = stalks(b, mesh, rng, within, crop, (.10, .80), .985, seen=False)
    headed(mesh, rng, crop, p, unit(d+.10*out), out, tones(rng, within, own, .10)*.9, fine=False)
    bound(b, mesh, rng, crop, n=30 if light else 44)
    loose(b, mesh, rng, crop, dry, dry//3)
    if not stands:
        # one looks at its cut end
        a, r = rng.uniform(0., TAU, butts), .98*np.sqrt(rng.random(butts))
        t = np.stack([rng.uniform(-.014, .012, butts)*(rng.random(butts) < .85)-.02*(rng.random(butts) < .05), np.full(butts, .05)], 1)
        q, _ = b.at(t, np.repeat(a[:, None], 2, 1), np.repeat(r[:, None], 2, 1))
        wide = np.sqrt(1500./butts)*(.60 if lean == 'lies' else 1.)**.5
        tubes(mesh, q, rng.uniform(.0024, .0036, (butts, 1))*min(wide, 1.7), (tones(rng, butts, spread=.20)*rng.uniform(.75, 1.20, (butts, 1)))[:, None], 4 if butts > 500 else 3, end=0)
    return mesh


def litter(rng, reach=1.0, many=95):
    """What lies on the stubble round a stook: stalks, a few ears and leaves."""
    mesh = kit.Mesh()
    at = lambda k: (lambda a, r: np.stack([r*np.cos(a), r*np.sin(a)], 1))(rng.uniform(0., TAU, k), reach*rng.uniform(.10, 1., k)**.6)
    c, turn, long = at(many), rng.uniform(0., TAU, many), rng.uniform(.10, .62, many)
    d = np.stack([np.cos(turn), np.sin(turn)], 1)*.5*long[:, None]
    bend = np.stack([-d[:, 1], d[:, 0]], 1)*rng.normal(0., .16, (many, 1))
    z = rng.uniform(.012, .055, (many, 3))
    q = np.stack([np.column_stack([c-d, z[:, 0]]), np.column_stack([c+bend, z[:, 1]]), np.column_stack([c+d, z[:, 2]])], 1)
    own = tones(rng, many)*rng.uniform(.62, 1.05, (many, 1))
    tubes(mesh, q, rng.uniform(.0017, .0024, (many, 1)), own[:, None], 3, end=-1)
    k = many//5
    ears(mesh, rng, q[:k, -1], q[:k, -1]-q[:k, -2], own[:k], rng.uniform(.07, .10, k), 14, np.where(rng.random(k) < .4, .07, 0.))
    k = 34
    c, turn = at(k), rng.uniform(0., TAU, k)
    leaves(mesh, rng, np.column_stack([c, rng.uniform(.015, .04, k)]), np.stack([np.cos(turn), np.sin(turn), 0.*turn+.1], 1), rng.uniform(.06, .18, k), rng.uniform(.005, .009, k), tones(rng, k, BLADE)*.8, .1)
    return mesh


# The different ones: what is in them, and how far they lean or how they lie.
SHEAVES = dict(wheat=(('wheat', .05), ('wheat', .17), ('rivet', .21), ('wheat', .25), ('wheat', 'over')),
               barley=(('barley', .07), ('barley', .20), ('barley', 'over')),
               oats=(('oats', .12), ('oats', .20), ('oats', .27)))
LITTER, LYING = 3, 2


def named(crop, k):
    return f'Sheaf of {crop} {k+1}'


def make(crop, k):
    from wares import righted
    return righted(sheaf(dice(1, k, len(crop)), *SHEAVES[crop][k]))


def lying(k):
    """What has fallen on the ground."""
    from wares import righted
    return righted(litter(dice(2, k)))


def lain(k):
    """A sheaf in a rick or in a heap."""
    from wares import righted
    return righted(sheaf(dice(5, k), 'rivet' if k == 1 else 'wheat', 'lies', 290, 56, 850, 24))


def held():
    """The one that somebody carries, with fewer and thicker stalks."""
    from wares import righted
    return righted(sheaf(dice(6), 'wheat', 'held', 315, 40, 105, 14))


def plain(rng, crop='wheat', lean=.18):
    """One that is only seen from some way off, with a sixth of the triangles."""
    return sheaf(rng, crop, lean, 140, 6, 0, 3)


def rows(rng, crop, pairs=3, apart=.34):
    """A stook of the simplest kind: two rows that lean head to head, as stook() has it."""
    out, forms = [], len(SHEAVES[crop])
    for k in range(2*pairs):
        side = 1. if k % 2 else -1.
        at = np.array([(k//2-.5*(pairs-1))*apart, side*.235])+rng.normal(0., .026, 2)
        out.append((int(rng.integers(forms)), *at, (np.pi if side > 0. else 0.)+rng.normal(0., .16), float(rng.uniform(.94, 1.06)), 0.))
    return out


def stook(rng, crop):
    """Where the sheaves of one stook stand: which one, x and y, the way it leans, and how
    large it is. Nine stand in a square with their heads together, and three lie over them."""
    forms = SHEAVES[crop]
    outer, top = list(range(1, len(forms)-1)), len(forms)-1
    apart, out, covered = rng.uniform(.310, .345), [], rng.random() < .55
    many = 9 if rng.random() < .8 else 8
    for n, (i, j) in enumerate(sorted(((i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)), key=lambda q: abs(q[0])+abs(q[1]))[:many]):
        at = np.array([i, j])*apart+rng.normal(0., .026, 2)
        far = abs(i)+abs(j)
        turn = np.arctan2(-at[1], -at[0])+rng.normal(0., .20) if far else rng.uniform(0., TAU)
        out.append((int(rng.choice(outer)) if far else 0, *at, turn-.5*np.pi, float(rng.uniform(.94, 1.06)*(.95 if covered else 1.)), 0.))
    if covered:
        for i in (-1, 0, 1):
            out.append((top, i*.30+rng.normal(0., .03), rng.normal(0., .05), rng.normal(0., .13), float(rng.uniform(.95, 1.05)), .03*(i == 0)+rng.normal(0., .015)))
    return out


# Corn that still stands


def stems(mesh, rng, crop, root, high, bend, turn, fine):
    """Standing stalks with their ears and dry leaves. bend is how far each has gone over, from
    0 to about 1.2 for those that the rain has laid down, and turn the way it went."""
    k = len(root)
    s = np.array([0., .16, .34, .52, .70, .86, 1.]) if fine else np.array([0., .30, .62, 1.])
    d = np.stack([np.cos(turn), np.sin(turn), 0.*turn], 1)
    # One that is laid down gives way near the ground, and its upper end rises again a little.
    a = np.clip(bend[:, None]*np.where(bend[:, None] > .5, smooth(s/.30)*(1.-.22*s), s**1.4), 0., 1.42)
    step = np.diff(s, prepend=0.)
    q = root[:, None]+np.cumsum((d[:, None]*np.sin(a)[..., None]+UP*np.cos(a)[..., None])*(high[:, None]*step)[..., None], 1)
    q[:, 1:] += rng.normal(0., .006, (k, len(s)-1, 3))*[1., 1., .3]
    own = tones(rng, k, OF.get(crop, STRAW), .10)
    rgb = own[:, None]*np.interp(s, [0., .3, .8, 1.], [.42, .72, .95, 1.])[None, :, None]
    tubes(mesh, q, rng.uniform(.0016, .0023, (k, 1))*np.interp(s, [0., .7, 1.], [1.1, .95, .62]), rgb, 3)
    ahead = unit(q[:, -1]-q[:, -2])
    headed(mesh, rng, crop, q[:, -1], ahead, d, tones(rng, k, OF.get(crop, HUSK), .10), fine, 1.04)
    n = 3 if fine else 2
    of, at = np.tile(np.arange(k), n), np.repeat([.36, .62, .83][-n:], k)+rng.normal(0., .05, n*k)
    i = np.clip(np.searchsorted(s, at)-1, 0, len(s)-2)
    u = ((at-s[i])/(s[i+1]-s[i]))[:, None]
    foot, along = q[of, i]*(1.-u)+q[of, i+1]*u, unit(q[of, i+1]-q[of, i])
    round_ = rng.uniform(0., TAU, len(of))
    out = np.stack([np.cos(round_), np.sin(round_), 0.*round_], 1)
    keep = rng.random(len(of)) < .78
    leaves(mesh, rng, foot[keep], (along*.8+out*rng.uniform(.3, 1., (len(of), 1)))[keep], rng.uniform(.12, .30, len(of))[keep], rng.uniform(.007, .013, len(of))[keep],
           (tones(rng, len(of), BLADE*.95, .16)*np.interp(at, [.3, .9], [.62, 1.])[:, None])[keep], rng.uniform(.4, 1.1, len(of))[keep], 6 if fine else 3)


def standing(rng, crop, size, thick, fine=True, laid=False):
    """A square of corn as it stands, thick stalks to the square metre, everywhere alike, so
    that one square goes on in the next."""
    mesh = kit.Mesh()
    k = int(thick*size**2)
    n = int(np.ceil(np.sqrt(k)))
    # sown by hand: nowhere in rows, but nowhere a hole either
    c = np.stack(np.meshgrid(np.arange(n), np.arange(n), indexing='ij'), -1).reshape(-1, 2)[rng.permutation(n*n)[:k]]
    root = np.column_stack([((c+rng.uniform(-.1, 1.1, (k, 2)))/n-.5)*size, np.full(k, -.012)])
    tall = 1.02 if crop == 'barley' else 1.17
    high = tall*np.clip(rng.normal(1., .055, k), .70, 1.10)-.06
    late = rng.random(k) < .10
    high[late] *= rng.uniform(.55, .85, int(late.sum()))
    if laid:
        bend, turn = np.clip(rng.normal(1.02, .16, k), .4, 1.35), rng.normal(0., .30, k)
    else:
        bend, turn = np.clip(rng.gamma(2.2, .055, k), 0., .5), rng.uniform(0., TAU, k)
        # all of them lean a little away from the wind
        lean = np.stack([bend*np.cos(turn)+.05, bend*np.sin(turn)], 1)
        bend, turn = np.hypot(*lean.T), np.arctan2(lean[:, 1], lean[:, 0])
    stems(mesh, rng, crop, root, high, bend, turn, fine)
    return mesh


def poppy(rng):
    """Field poppies gone to seed: bristly dry stems and heads like small pepper pots."""
    mesh = kit.Mesh()
    k = int(rng.integers(6, 10))
    turn, high = rng.uniform(0., TAU, k), rng.uniform(.38, .72, k)
    s = np.linspace(0., 1., 7)
    lean = rng.uniform(.05, .32, k)
    d = np.stack([np.cos(turn), np.sin(turn)], 1)
    foot = rng.normal(0., .035, (k, 2))
    q = np.concatenate([foot[:, None]+d[:, None]*(high*lean)[:, None, None]*(s**1.6)[None, :, None], (high[:, None]*s)[..., None]-.01], 2)
    q[:, 1:-1, :2] += rng.normal(0., .008, (k, 5, 2))
    own = tones(rng, k, np.array([(.300, .235, .105), (.235, .190, .085), (.340, .250, .120)]), .1)
    tubes(mesh, q, .0014, own[:, None], 4)
    n = 10
    a = np.arange(n)*TAU/n
    form = np.array([(.10, 0.), (.55, .10), (.92, .42), (1., .70), (.86, .90), (.70, .95), (1.08, 1.), (.98, 1.07), (.12, 1.11)])
    for p, way, tone in zip(q[:, -1], unit(q[:, -1]-q[:, -2]), own):
        big = rng.uniform(.0052, .0078)
        e = unit(np.cross(way, [1., .2, .1]))
        g = np.cross(way, e)
        ring = np.cos(a)[:, None]*e+np.sin(a)[:, None]*g
        c = p+form[:, 0, None, None]*big*ring[None]+way*(form[:, 1]*big*2.1)[:, None, None]
        normal = unit(np.cross(np.gradient(c, axis=1), np.gradient(c, axis=0))+1e-9)
        normal = normal*np.sign((normal*(ring[None]+.0)).sum(-1, keepdims=True)+1e-9)
        rgb = np.broadcast_to(tone*np.array([.8, 1., 1.15, 1.1, .8, .45, .9, .75, .55])[:, None, None]*(1.+.12*np.cos(5.*a))[None, :, None], c.shape)
        i, j = (v.ravel() for v in np.meshgrid(np.arange(len(form)-1), np.arange(n), indexing='ij'))
        f = np.concatenate([np.stack([i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n], 1), np.stack([i*n+j, (i+1)*n+(j+1) % n, (i+1)*n+j], 1)])
        pieces(mesh, c.reshape(1, -1, 3), normal.reshape(1, -1, 3), rgb.reshape(1, -1, 3), f, .7)
    m = 14
    t = rng.uniform(0., TAU, m)
    leaves(mesh, rng, np.column_stack([rng.normal(0., .03, (m, 2)), rng.uniform(.01, .25, m)]), np.stack([np.cos(t), np.sin(t), rng.uniform(.1, .9, m)], 1), rng.uniform(.06, .14, m), rng.uniform(.010, .022, m),
           tones(rng, m, np.array([(.210, .170, .075), (.150, .150, .060)])), .8)
    return mesh


def cockle(rng):
    """Corncockle, as tall as the corn: its seed in ribbed urns with five long teeth, and now
    and then a last flower."""
    mesh = kit.Mesh()
    hue = np.array([(.250, .225, .120), (.300, .250, .130), (.200, .200, .105)])
    for _ in range(int(rng.integers(2, 4))):
        high, turn = rng.uniform(.72, .98), rng.uniform(0., TAU)
        line = weeds.bent(rng, np.append(rng.normal(0., .04, 2), -.01), high, rng.uniform(.04, .16), turn, 6)
        own = tones(rng, 1, hue, .1)[0]
        tubes(mesh, line[None], np.linspace(.0024, .0013, 7)[None], own, 4)
        tips = [(line[-1], unit(line[-1]-line[-2]))]
        for i in range(int(rng.integers(3, 6))):
            s, a = rng.uniform(.42, .82), rng.uniform(0., TAU)
            p = weeds.on(line, [s])[0]
            d = unit(np.array([np.cos(a)*.45, np.sin(a)*.45, 1.]))
            long = rng.uniform(.14, .30)
            side = np.stack([p, p+d*long*.5, p+unit(d+[0., 0., .5])*long])
            tubes(mesh, side[None], np.array([[.0016, .0013, .0011]]), own, 3)
            tips.append((side[-1], unit(side[-1]-side[-2])))
        for p, way in tips:
            e = unit(np.cross(way, [1., .3, .1]))
            g = np.cross(way, e)
            n, long = 10, rng.uniform(.015, .019)
            a = np.arange(n)*TAU/n
            form = np.array([(.22, 0.), (.80, .18), (1., .48), (.86, .80), (.60, 1.)])
            ring = np.cos(a)[:, None]*e+np.sin(a)[:, None]*g
            rib = np.where(np.arange(n) % 2, .90, 1.06)[None, :, None]
            c = p+form[:, 0, None, None]*.0068*ring[None]*rib+way*(form[:, 1]*long)[:, None, None]
            i, j = (v.ravel() for v in np.meshgrid(np.arange(4), np.arange(n), indexing='ij'))
            f = np.concatenate([np.stack([i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n], 1), np.stack([i*n+j, (i+1)*n+(j+1) % n, (i+1)*n+j], 1)])
            rgb = np.broadcast_to(own*1.25*np.where(np.arange(n) % 2, .72, 1.1)[None, :, None], c.shape)
            pieces(mesh, c.reshape(1, -1, 3), np.broadcast_to(ring[None], c.shape).reshape(1, -1, 3), rgb.reshape(1, -1, 3), f, .8)
            b = np.arange(5)*TAU/5+.2
            out = np.cos(b)[:, None]*e+np.sin(b)[:, None]*g
            open_ = rng.random() < .14
            leaves(mesh, rng, p+way*long*.95+out*.0042, unit(way*(1.1 if not open_ else .5)+out*.55), np.full(5, rng.uniform(.020, .032)), np.full(5, .0030), np.repeat(own[None]*1.1, 5, 0), .1, 3)
            if open_:
                leaves(mesh, rng, p+way*long+out*.002, unit(way*.35+out), np.full(5, .021), np.full(5, .019), np.repeat([[.330, .075, .205]], 5, 0)*rng.uniform(.8, 1.1, (5, 1)), .1, 4)
    return mesh


# What stands: how many stalks grow on a square metre, whether one comes close to it, and
# whether the rain has laid it. The breeze moves whatever has one of the names that
# src/accel/meadow.rs knows, by its share of the height, so the corn goes by one of them.
STANDING = {'wheat': ((215, True, False), (215, True, False), (200, True, True), (185, False, False)),
            'barley': ((230, True, False),)}
SWAYS, WEEDS = 'Fields | Dale slope', dict(Poppy=3, Corncockle=3)


def number(crop, k):
    """The village has the first ones of that name itself."""
    return 40+10*list(STANDING).index(crop)+k


def square(crop, k, size=1.15):
    from wares import righted
    return righted(standing(dice(3, k, len(crop)), crop, size, *STANDING[crop][k]))


def weed(kind, k):
    from wares import righted
    return righted(dict(Poppy=poppy, Corncockle=cockle)[kind](dice(4, k, len(kind))))


# A rick that is being built


def twigs(rng, reach=1.78, many=190):
    """The bed of brushwood that keeps a rick from the wet ground."""
    mesh = kit.Mesh()
    a, off = rng.uniform(0., TAU, many), rng.uniform(-.96, .96, many)*reach
    half = np.sqrt(np.maximum(reach**2-off**2, .05))
    long, along = rng.uniform(.7, 1.9, many), rng.uniform(-1., 1., many)
    # Most of them reach a little beyond the sheaves.
    mid = np.sign(along)*np.maximum(half+rng.uniform(-.05, .24, many)-.5*long, 0.)*np.where(rng.random(many) < .75, 1., abs(along))
    d, e = np.stack([np.cos(a), np.sin(a), 0.*a], 1), np.stack([-np.sin(a), np.cos(a), 0.*a], 1)
    s = np.linspace(-.5, .5, 6)
    q = e[:, None]*off[:, None, None]+d[:, None]*(mid[:, None]+long[:, None]*s)[..., None]
    q = q+e[:, None]*(rng.normal(0., .05, (many, 1))*np.cos(np.pi*s)+rng.normal(0., .010, (many, 6)))[..., None]
    q[..., 2] = rng.uniform(.012, .135, (many, 1))+rng.normal(0., .010, (many, 6))
    bark = np.array([(.115, .082, .052), (.150, .112, .072), (.085, .066, .048), (.170, .135, .095)])
    own = tones(rng, many, bark, .14)
    thick = rng.uniform(.0045, .013, (many, 1))
    tubes(mesh, q, thick*np.linspace(1.15, .55, 6), own[:, None], 5, .85, end=0)
    k = 3*many
    of, at = rng.integers(many, size=k), rng.integers(1, 6, size=k)
    p = q[of, at]
    way = unit(unit(q[of, at]-q[of, at-1])+rng.normal(0., .5, (k, 3))*[1., 1., .35])
    far = rng.uniform(.10, .34, k)[:, None]
    side = np.stack([p, p+way*.5*far+rng.normal(0., .010, (k, 3)), p+unit(way+rng.normal(0., .3, (k, 3))*[1., 1., .4])*far], 1)
    side[..., 2] = np.clip(side[..., 2], .006, .19)
    tubes(mesh, side, np.array([[.0030, .0022, .0011]]), own[of][:, None]*1.1, 3, .85)
    return mesh


def heart(rng, wide=1.22, high=1.00, low=.12):
    """What fills its middle: pressed straw, uneven on top, where people have trodden."""
    mesh = kit.Mesh()
    n, a = 9, np.arange(56)*TAU/56
    r = np.concatenate([[wide, wide*1.02], np.linspace(1., .06, n)*wide])
    z = np.concatenate([[low, high-.10], np.full(n, high)])
    q = np.stack([r[:, None]*np.cos(a), r[:, None]*np.sin(a), z[:, None]+0.*a], -1)
    flat_ = q.reshape(-1, 3)
    q[1:, :, 2] += (.16*(noise(flat_, .42, 11)-.5)+.07*(noise(flat_, .13, 12)-.5)).reshape(q.shape[:2])[1:]
    up = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
    up = up*np.sign((up*np.stack([np.cos(a), np.sin(a), 0.*a+.6], 1)[None]).sum(-1, keepdims=True))
    tone = np.array([.150, .098, .040])*np.exp(.9*(noise(flat_, .06, 13)-.5)).reshape(*q.shape[:2], 1)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(len(r)-1), np.arange(56), indexing='ij'))
    k, u = i*56+j, i*56+(j+1) % 56
    pieces(mesh, q.reshape(1, -1, 3), up.reshape(1, -1, 3), tone.reshape(1, -1, 3), np.concatenate([np.stack([k, u, u+56], 1), np.stack([k, u+56, k+56], 1)]), .9)
    # Loose stalks and ears all over it, trodden flat.
    m = 700
    c, far, turn, long = rng.uniform(0., TAU, m), wide*np.sqrt(rng.random(m))*.98, rng.uniform(0., TAU, m), rng.uniform(.12, .55, m)
    at = np.stack([far*np.cos(c), far*np.sin(c)], 1)
    from scipy.interpolate import griddata
    top = griddata(q[2:].reshape(-1, 3)[:, :2], q[2:].reshape(-1, 3)[:, 2], at, 'nearest')
    d = np.stack([np.cos(turn), np.sin(turn)], 1)*.5*long[:, None]
    z = top[:, None]+rng.uniform(.004, .060, (m, 3))
    p = np.stack([np.column_stack([at-d, z[:, 0]]), np.column_stack([at+rng.normal(0., .02, (m, 2)), z[:, 1]]), np.column_stack([at+d, z[:, 2]])], 1)
    own = tones(rng, m)*rng.uniform(.65, 1.05, (m, 1))
    tubes(mesh, p, rng.uniform(.0018, .0027, (m, 1)), own[:, None], 3, end=-1)
    k = 110
    ears(mesh, rng, p[:k, -1], p[:k, -1]-p[:k, -2]+UP*.02, own[:k], rng.uniform(.07, .10, k), 12, np.where(rng.random(k) < .4, .07, 0.), three=False)
    return mesh


def ladder(rng, long=3.3, rungs=10):
    """Two poles of ash with rungs of split oak through them, lying on its back."""
    mesh = kit.Mesh()
    s = np.linspace(-.5, .5, 15)
    grey = np.array([.235, .200, .155])
    for side in (-1., 1.):
        y = side*(.205-.035*s)+.006*np.sin(5.*s+side)
        q = np.stack([long*s, y, .040+.006*np.sin(4.*s+side)], 1)
        tubes(mesh, q[None], np.linspace(.027, .022, 15)[None]*(1.+rng.normal(0., .02, (1, 15))), grey*np.exp(rng.normal(0., .10, (1, 15, 1))), 10, .8, end=(0, 14))
    x = np.linspace(-.46, .45, rungs)*long+rng.normal(0., .008, rungs)
    half = .205-.035*x/long+.040
    q = np.stack([np.stack([x+rng.normal(0., .004, rungs), t*half, np.full(rungs, .042)], 1) for t in (-1., -.4, .4, 1.)], 1)
    tubes(mesh, q, np.array([[.011, .0145, .0145, .011]]), tones(rng, rungs, np.array([(.200, .150, .100), (.250, .205, .150)]), .1)[:, None], 7, .75, end=(0, 3))
    return mesh


COURSE, COURSES = .165, 6


def rick(rng, wide=1.80):
    """Where the sheaves of a round one lie that is as high as a man's chest: which, x, y and z,
    the way it turns and its size. Their butts look outwards, and every course reaches a
    little further out than the one below. The last ring goes only half way round."""
    out = []
    for c in range(COURSES+1):
        r = wide-.15+.030*c
        n = int(round(TAU*r/.33))
        first = rng.uniform(0., TAU)
        for k in range(n):
            a = first+TAU*k/n+rng.normal(0., .015)
            # it was begun on the side of the heap, which lies towards -x
            if c == COURSES and not 1.1 < a % TAU < 4.5:
                continue
            far = r+rng.normal(0., .028)
            out.append((int(rng.integers(LYING)), far*np.cos(a), far*np.sin(a), .125+COURSE*c+rng.normal(0., .010), a+.5*np.pi+rng.normal(0., .06), float(rng.uniform(.95, 1.05))))
    # the filling in the middle
    for k in range(13):
        a, far = rng.uniform(0., TAU), .50*np.sqrt(rng.random())
        turn = rng.uniform(0., TAU)
        x, y = far*np.cos(a)+.5*np.sin(turn), far*np.sin(a)-.5*np.cos(turn)
        out.append((int(rng.integers(LYING)), x, y, 1.03+.045*(k // 4)+rng.normal(0., .012), turn, float(rng.uniform(.95, 1.04))))
    return out


def heap(rng, wide=1.05, deep=1.40):
    """The same for loose sheaves that a cart has left: most of them side by side, and fewer
    in each layer above."""
    out = []
    for layer, (n, m, share, high) in enumerate(((3, 5, 1., 0.), (2, 5, .74, .125), (2, 3, .52, .245), (1, 1, .15, .355))):
        for i in range(n):
            for j in range(m):
                at = np.array([(i+.5)/n-.5, (j+.5)/m-.5])*2.*share*[wide, deep]+rng.normal(0., .09, 2)
                # They lie across the heap, now one way round and now the other.
                turn = .5*np.pi*rng.choice([-1., 1.])+rng.normal(0., .26 if layer < 2 else .5)
                way = np.array([-np.sin(turn), np.cos(turn)])
                out.append((int(rng.integers(LYING)), *(at-.52*way), high+rng.normal(0., .010), float(turn), float(rng.uniform(.94, 1.05))))
    return out


def pile(kind):
    from wares import righted
    return righted(dict(Brushwood=twigs, Filling=heart, Ladder=ladder)[kind](dice(7, len(kind))))
