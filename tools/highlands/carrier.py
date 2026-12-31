"""The carrier's cart for the game, its body, its wheels and its load, and the boat
for the loch, as things that src/viewer/living/horses/carrier.rs can put anywhere.

    python tools/highlands/carrier.py VILLAGE HORSE

writes cart.bin, cart-wheel.bin, cart-load.bin, cart-harness.bin, cart-rein.bin,
ferry.bin and ferry-oar.bin into fixtures/life. VILLAGE is the prepared village without the ending of its file and
lends the maps. HORSE is the folder of a horse as tools/beasts fills it, for the
harness has to fit him. Sizes are those of docs/history/highland-road.md. x goes
to the horse, z is up from the road, and nought lies below the axle. The harness
has the axes of the horse: he looks along -y."""
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import furniture  # noqa: E402
import hulls  # noqa: E402
import kit  # noqa: E402
import street  # noqa: E402
import wares  # noqa: E402
from kit import OAK, UP, unit  # noqa: E402

LAYERS = {'timber': 'wood', 'endgrain': 'wood', 'iron': 'metal', 'linen': 'linen', 'cord': 'linen', 'hide': 'leather', 'wool': 'wool', 'straw': 'straw', 'osier': 'wood', 'plain': 'wood'}
LONG, WIDE, FLOOR, RAIL = 2.80, 1.14, .84, .66
RADIUS, TRACK, RIM = .70, 1.46, .090
SHAFTS = 2.15
GREY = np.array([.172, .140, .106])            # oak that has stood in the rain


def wheel():
    """One wheel about its nave, with its axle along y: eight spokes, a rim of
    eight pieces and as many strakes, each held by large nails."""
    m, rng = kit.Mesh(), np.random.default_rng(1411)
    n = 8
    a = np.arange(n)*2.*np.pi/n+.2
    ray = np.stack([np.cos(a), 0.*a, np.sin(a)], 1)
    side = np.stack([-np.sin(a), 0.*a, np.cos(a)], 1)
    # The spokes stand a little outwards, so that the wheel is a shallow dish.
    foot, head = ray*.10+[0., -.012, 0.], ray*(RADIUS-.075)+[0., .030, 0.]
    kit.beams(m, foot, head, .062, .040, kit.paint(GREY, rng, n, .12, .02), rng, up=side, cuts=5, hewn=.003, checks=1.2, edge=.012, taper=.86)
    # the rim
    b = np.linspace(0., 2.*np.pi, 65)
    t = np.stack([np.cos(b), 0.*b, np.sin(b)], 1)
    for i in range(n):
        q = t[8*i:8*i+9]*(RADIUS-.058)+[0., .030, 0.]
        q[0] += .003*unit(q[1]-q[0])
        q[-1] -= .003*unit(q[-1]-q[-2])
        kit.beams(m, q[:-1], q[1:], RIM, .092, kit.paint(GREY*1.05, rng, 1, .10, .02), rng, up=t[8*i:8*i+8], cuts=1, wander=0., caps=False, edge=.010)
        # a strake laps over each joint
        c = np.linspace(b[8*i]-.32, b[8*i]+.32, 9)
        s = np.stack([np.cos(c), 0.*c, np.sin(c)], 1)*(RADIUS-.006)+[0., .030, 0.]
        kit.beams(m, s[:-1], s[1:], RIM-.010, .012, street.IRON, rng, up=unit(s[:-1]-[0., .030, 0.]), cuts=1, wander=0., caps=False, kind='iron', edge=.003, rough=.62)
        for c in np.linspace(b[8*i]-.27, b[8*i]+.27, 6):
            r = np.array([np.cos(c), 0., np.sin(c)])
            for y in (-.024, .024):
                p = r*RADIUS+[0., .030+y, 0.]
                kit.rods(m, [p-r*.004], [p+r*.0085], .0125, street.IRON*.9, 'iron', 6, .5, .62)
    # the nave with its iron rings, thick in the middle
    y = np.array([-.21, -.20, -.10, -.04, .04, .10, .19, .20])
    r = np.array([.062, .078, .092, .118, .118, .092, .074, .058])
    around = np.linspace(0., 2.*np.pi, 25)
    ring = np.stack([np.cos(around), 0.*around, np.sin(around)], 1)
    for k in range(len(y)-1):
        p = np.concatenate([ring*r[k]+[0., y[k], 0.], ring*r[k+1]+[0., y[k+1], 0.]])
        slope = (r[k]-r[k+1])/(y[k+1]-y[k])
        normal = unit(np.concatenate([ring, ring])+[0., slope, 0.])
        i = np.arange(24)
        f = np.concatenate([np.stack([i, i+25, i+26], 1), np.stack([i, i+26, i+1], 1)])
        g = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
        f = np.where(((g*normal[f[:, 0]]).sum(1) < 0.)[:, None], f[:, ::-1], f)
        m.add(p, normal, np.stack([np.tile(around*.1, 2), np.repeat([y[k], y[k+1]], 25)], 1), GREY*.85, 'timber', f, .85)
    for at, big in ((-.150, .092), (-.075, .110), (.075, .110), (.150, .090)):
        kit.rods(m, [[0., at-.012, 0.]], [[0., at+.012, 0.]], big, street.IRON, 'iron', 24, .55)
    # the end of the axle with its linchpin
    kit.rods(m, [[0., -.02, 0.]], [[0., .285, 0.]], .036, OAK*.6, 'timber', 14, .8, .92)
    kit.rods(m, [[0., .245, -.065]], [[0., .245, .070]], .008, street.IRON, 'iron', 8, .5)
    return m


def body():
    """Frame, floor, open sides and shafts."""
    m, rng = kit.Mesh(), np.random.default_rng(1412)
    timber = lambda a, b, w, h, tone=GREY, **more: kit.beams(m, a, b, w, h, kit.paint(tone, rng, len(np.atleast_2d(a)), .13, .02), rng, hewn=.0045, checks=1.6,
                                                         **{'cuts': 6, 'edge': .010, **more})
    half = .5*WIDE
    # The axle lies under two long sills, which run out in front as the shafts.
    timber([[0., -.5*TRACK-.02, RADIUS]], [[0., .5*TRACK+.02, RADIUS]], .115, .125, OAK*.75)
    for s in (-1., 1.):
        kit.boxes(m, [[0., s*(.5*TRACK-.13), RADIUS+.066]], [.066, .085, .006], street.IRON, rng, kind='iron', bevel=.002, rough=.55)
        timber([[-.5*LONG-.10, s*(half-.07), FLOOR-.055]], [[.5*LONG+.05, s*(half-.075), FLOOR-.055]], .085, .105, cuts=9)
        # shafts: they rise to the shoulder of the horse and draw together
        x = np.linspace(.5*LONG-.12, .5*LONG+SHAFTS, 10)
        t = (x-x[0])/(x[-1]-x[0])
        p = np.stack([x, s*(half-.075-.13*np.sin(.5*np.pi*t)), FLOOR-.05+.20*t**1.4], 1)
        kit.beams(m, p[:-1], p[1:], .070, .078, GREY*1.05, rng, cuts=2, edge=.016, wander=.001, caps=False, hewn=.002)
        kit.rods(m, [p[-1]-[.02, 0., 0.]], [p[-1]+[.03, 0., 0.]], .036, GREY*1.05, 'timber', 10, .8)
        for u in (.62, .86):
            c = np.array([np.interp(u, t, p[:, k]) for k in range(3)])
            kit.rods(m, [c-[.012, 0., 0.]], [c+[.012, 0., 0.]], .049, street.IRON, 'iron', 12, .5)
    for x in (-.5*LONG+.02, -.62, .62, .5*LONG-.02):
        timber([[x, -half+.02, FLOOR-.045]], [[x, half-.02, FLOOR-.045]], .085, .080)
    n = 7
    y = np.linspace(-half+.09, half-.09, n)
    timber(np.stack([0.*y-.5*LONG-.04, y, 0.*y+FLOOR+.012], 1), np.stack([0.*y+.5*LONG+.02, y, 0.*y+FLOOR+.012], 1), (y[1]-y[0])-.010, .030, cuts=10)
    # the sides: staves in the sill, two rails, leaning out a little
    for s in (-1., 1.):
        x = np.linspace(-.5*LONG+.06, .5*LONG-.08, 12)
        low = np.stack([x, 0.*x+s*(half-.03), 0.*x+FLOOR-.04], 1)
        high = np.stack([x+rng.normal(0., .008, 12), 0.*x+s*(half+.10), FLOOR+RAIL+rng.normal(0., .010, 12)], 1)
        thick = np.where(np.isin(np.arange(12), (0, 4, 7, 11)), .024, .015)
        kit.rods(m, low, high, thick, kit.paint(GREY*1.1, rng, 12, .14, .02), 'timber', 9, .85, .9, rng)
        for z, off in ((.30, .030), (RAIL-.05, .090)):
            timber([[-.5*LONG-.06, s*(half+off), FLOOR+z]], [[.5*LONG+.02, s*(half+off), FLOOR+z]], .045, .060, cuts=10)
    # the front board, on which the carter sits when he does not walk, and the tail
    timber([[.5*LONG-.17, -half-.06, FLOOR+.43]], [[.5*LONG-.17, half+.06, FLOOR+.43]], .27, .042, OAK*.95)
    timber([[.5*LONG+.20, -half+.07, FLOOR-.045]], [[.5*LONG+.20, half-.07, FLOOR-.045]], .30, .032, OAK*.85)
    for z in (.12, .29):
        timber([[.5*LONG, -half+.02, FLOOR+z]], [[.5*LONG, half-.02, FLOOR+z]], .026, .150)
        timber([[-.5*LONG-.01, -half+.02, FLOOR+z]], [[-.5*LONG-.01, half-.02, FLOOR+z]], .026, .150)
    # on each side a tread that hangs from the sill, for those who climb up
    for s in (-1., 1.):
        timber([[1.23, s*.71, .405]], [[1.49, s*.71, .405]], .125, .030, OAK*.8, cuts=3)
        for x in (1.27, 1.45):
            kit.beams(m, [[x, s*(half-.045), FLOOR-.06], [x, s*(half+.055), .62]], [[x, s*(half+.055), .62], [x, s*.71, .392]], .030, .008, street.IRON, rng, cuts=1, wander=0., caps=False, kind='iron', edge=.002, rough=.6)
    # a chain for the tail, a bucket of grease under the axle and a prop
    kit.rods(m, [[-.42, -.34, FLOOR-.10]], [[-.42, -.34, RADIUS-.12]], .005, [.14, .11, .08], 'cord', 5, .9)
    kit.turned(m, (-.42, -.34, RADIUS-.34), [(0., 0.), (.075, 0.), (.088, .17), (.080, .17), (.068, .02), (0., .02)], OAK*.45, 'timber', 16, .8)
    timber([[-.9, .30, FLOOR-.13]], [[.25, .34, FLOOR-.13]], .05, .05)
    return m


def rein():
    """A quarter of a metre of a rein, along z."""
    m = kit.Mesh()
    z = np.linspace(0., .25, 4)
    tape(m, np.stack([0.*z, 0.*z, z], 1), np.tile([1., 0., 0.], (4, 1)), .019, .0042, np.array([.085, .054, .033]), across=np.array([0., 1., 0.]))
    return m


def ferry():
    """The boat in which somebody is rowed over the loch."""
    m = hulls.boat(np.random.default_rng(1415), 6.2, 1.85, .72, 6)
    # The grain runs along the planks of the hull: four corners for each of the 21
    # pieces between two ribs.
    for v in m.parts:
        if len(v) == 84 and np.ptp(v[:, 0]) > 5.:
            v[:, 10], v[:, 11] = np.hypot(v[:, 1], v[:, 2]), v[:, 0]
    return m


def oar():
    """An oar that turns about its zero: the blade is out along x."""
    m, rng = kit.Mesh(), np.random.default_rng(1416)
    ash = np.array([.36, .27, .165])
    kit.rods(m, [[-.80, 0., 0.]], [[-.66, 0., 0.]], .0175, ash*.9, 'timber', 12, .7)
    x = np.array([-.66, -.62, -.2, .3, 1., 1.52])
    r = np.array([.0175, .029, .030, .0275, .024, .021])
    a = np.linspace(0., 2.*np.pi, 15)
    p = np.stack([np.repeat(x, 15), np.outer(r, np.cos(a)).ravel(), np.outer(r, np.sin(a)).ravel()], 1)
    normal = np.tile(np.stack([0.*a, np.cos(a), np.sin(a)], 1), (len(x), 1))
    i, j = np.meshgrid(np.arange(len(x)-1), np.arange(14), indexing='ij')
    k = (i*15+j).ravel()
    f = np.concatenate([np.stack([k, k+15, k+16], 1), np.stack([k, k+16, k+1], 1)])
    away = (np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])*normal[f[:, 0]]).sum(1) < 0.
    f[away] = f[away][:, ::-1]
    m.add(p, normal, np.stack([np.tile(a*.028, len(x)), np.repeat(x, 15)], 1), ash, 'timber', f, .75)
    # a leather round it where it lies on the rim
    kit.rods(m, [[-.11, 0., 0.]], [[.11, 0., 0.]], .0325, [.080, .050, .030], 'hide', 14, .8)
    # the blade, upright in the water, thin at its edges
    n = 12
    u = np.linspace(0., 1., n)
    half = .022+.040*np.sin(np.minimum(u*1.35, 1.)*np.pi/2.)
    half[-1] *= .80
    x = 1.44+.70*u
    for s in (-1., 1.):
        ridge, low, high = (np.stack([x, 0.*x+y, z], 1) for y, z in ((s*(.019-.012*u), 0.*x), (s*.003, -half), (s*.003, half)))
        for p0, p1 in ((low, ridge), (ridge, high)):
            q = np.stack([p0[:-1], p0[1:], p1[1:], p1[:-1]], 1)
            kit.flat(m, q if s < 0. else q[:, ::-1], ash*.95, 'timber', .75)
    return m


def load():
    """Packs of cloth in waxed linen, sacks, a cask and a chest, roped down, with
    a hollow among them in which a man can sit with his back to the front board."""
    m, rng = kit.Mesh(), np.random.default_rng(1413)
    z = FLOOR+.028
    waxed = np.array([.33, .27, .17])
    packs = [((.86, -.28, z), (.56, .46, .40), .02), ((.85, .27, z), (.56, .44, .38), -.05), ((-.24, -.27, z), (.46, .46, .40), .03), ((-1.02, .22, z), (.58, .52, .44), .06), ((-1.05, -.30, z), (.50, .42, .36), -.04),
             ((-1.0, .24, z+.44), (.50, .40, .28), .3)]
    for (x, y, h), size, turn in packs:
        bale(m, rng, (x, y, h), size, turn, waxed*np.exp(rng.normal(0., .10)))
    for x, y, s in ((-.30, .33, .30), (.24, .38, .24)):
        street.sack(m, (x, y, z), rng, s)
    c = furniture.chest(rng, .62, .36, .34)
    m.join(c.placed((-1.0, -.26, z+.36), (0., 1.)))
    # straw to sit on
    k = 420
    foot = np.stack([rng.uniform(-.45, .55, k), rng.uniform(-.46, .46, k), z+rng.uniform(.0, .16, k)], 1)
    a, b = rng.uniform(0., 2.*np.pi, k), rng.normal(0., .25, k)
    way = np.stack([np.cos(a)*np.cos(b), np.sin(a)*np.cos(b), np.sin(b)], 1)*rng.uniform(.10, .34, k)[:, None]
    kit.rods(m, foot, foot+way, .0021, np.array([.42, .33, .17])*np.exp(rng.normal(0., .2, (k, 1))), 'plain', 4, .9)
    cloak = wares.bundle(rng, (.44, .28, .18))
    m.join(cloak.placed((-.62, -.30, z+.02), (.2, 1.)))
    return m


def bale(m, rng, at, size, turn, tone):
    """A pack of cloth, sewn into waxed linen and corded."""
    from quick import noise
    n = 15
    g = np.linspace(-1., 1., n)
    half = .5*np.asarray(size)
    c, s = np.cos(turn), np.sin(turn)
    spin = np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]])
    seed = int(rng.integers(900))
    for axis in range(3):
        for sign in (-1., 1.):
            u, v = np.meshgrid(g, g, indexing='ij')
            q = np.zeros((n, n, 3))
            q[..., axis], q[..., (axis+1) % 3], q[..., (axis+2) % 3] = sign, u, v
            # soft corners, and a waist where the cords go round
            r = (abs(q)**5.).sum(-1)**(-1./5.)
            q = q*r[..., None]
            waist = np.exp(-((abs(q[..., 0])-.42)/.075)**2)*.10+np.exp(-(q[..., 1]/.09)**2)*.08*(axis != 1)
            p = q*half*(1.-waist)[..., None]
            p = p*(1.+.09*(noise(p.reshape(-1, 3), .13, seed)-.5)+.05*(noise(p.reshape(-1, 3), .05, seed+1)-.5)).reshape(n, n, 1)
            normal = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
            normal = np.where((normal*p).sum(-1, keepdims=True) < 0., -normal, normal)
            i, j = np.meshgrid(np.arange(n-1), np.arange(n-1), indexing='ij')
            k = (i*n+j).ravel()
            f = np.concatenate([np.stack([k, k+n, k+n+1], 1), np.stack([k, k+n+1, k+1], 1)])
            w = p.reshape(-1, 3)
            away = (np.cross(w[f[:, 1]]-w[f[:, 0]], w[f[:, 2]]-w[f[:, 0]])*normal.reshape(-1, 3)[f[:, 0]]).sum(1) < 0.
            f[away] = f[away][:, ::-1]
            shade = np.exp(.35*(noise(w, .09, seed+2)-.5)-.5*waist.ravel())[:, None]
            m.add(p@spin.T+np.asarray(at)+UP*half[2], normal@spin.T, np.stack([u*half[(axis+1) % 3], v*half[(axis+2) % 3]], -1), tone*shade, 'linen', f, .9)
    a = np.linspace(0., 2.*np.pi, 41)
    for x in (-.42, .42):
        e = np.stack([0.*a+x, np.cos(a), np.sin(a)], 1)
        e[:, 1:] /= (abs(e[:, 1:])**5.).sum(1)[:, None]**.2
        p = (e*half*[1., .915, .915])@spin.T+np.asarray(at)+UP*half[2]
        kit.rods(m, p[:-1], p[1:], .0075, [.20, .15, .09], 'cord', 6, .95)


def outline(skin, at, normal, grow, bins=72):
    """The line in which a plane cuts the skin, so much away from it: points round
    its middle, seen along the normal."""
    normal = unit(np.asarray(normal, float))
    at = np.asarray(at, float)
    p = skin[abs((skin-at)@normal) < .010]
    side = unit(np.cross([0., 0., 1.] if abs(normal[2]) < .9 else [0., 1., 0.], normal))
    up = np.cross(normal, side)
    u, v = (p-at)@side, (p-at)@up
    turn, r = np.arctan2(v, u), np.hypot(u, v)
    a = np.linspace(-np.pi, np.pi, bins+1)
    k = np.clip(((turn+np.pi)/(2.*np.pi)*bins).astype(int), 0, bins-1)
    # what lies farthest out in each direction, but no leg and no ear
    out = np.array([np.percentile(r[k == i], 96) if (k == i).any() else np.nan for i in range(bins)])
    good = np.isfinite(out)
    out = np.interp(np.arange(bins), np.arange(bins)[good], out[good], period=bins)
    out = (np.roll(out, 1)+2.*out+np.roll(out, -1))/4.
    a = .5*(a[1:]+a[:-1])
    ray = np.cos(a)[:, None]*side+np.sin(a)[:, None]*up
    return at+ray*(out+grow)[:, None], ray


def tape(m, line, out, wide, thick, rgb, kind='hide', closed=False, across=None):
    """A strap that lies flat along a line. out is the way from what it lies on."""
    q = np.concatenate([line, line[:1]]) if closed else np.asarray(line)
    o = np.concatenate([out, out[:1]]) if closed else np.asarray(out)
    along = unit(np.gradient(q, axis=0))
    side = unit(np.cross(along, o)) if across is None else np.broadcast_to(across, q.shape)
    h, w = o*thick*.5, side*wide*.5
    ring = [q+h-w*.96, q+h+w*.96, q+w, q-h+w*.96, q-h-w*.96, q-w]
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    n, c = len(q), len(ring)
    p = np.stack(ring, 1)
    normal = unit(np.stack([o*.9-side*.3, o*.9+side*.3, side, -o*.9+side*.3, -o*.9-side*.3, -side], 1))
    uv = np.stack([np.broadcast_to(np.array([0., wide, wide+thick, wide*2., wide*3., wide*3.+thick]), (n, c)), np.broadcast_to(s[:, None], (n, c))], -1)
    i, j = np.meshgrid(np.arange(n-1), np.arange(c), indexing='ij')
    a, b = (i*c+j).ravel(), (i*c+(j+1) % c).ravel()
    f = np.concatenate([np.stack([a, b, b+c], 1), np.stack([a, b+c, a+c], 1)])
    v, g = p.reshape(-1, 3), normal.reshape(-1, 3)
    away = (np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])*g[f[:, 0]]).sum(1) < 0.
    f[away] = f[away][:, ::-1]
    m.add(p, normal, uv, np.asarray(rgb), kind, f, .82)


def harness(folder):
    """Collar with its wooden hames, a small cart saddle that carries the shafts, a
    girth, and the straps round the haunches that hold the cart back downhill."""
    from castle import links
    head = json.loads((folder/'horse.json').read_text(encoding="utf8"))
    first = next(it for it in head['items'] if it['asset'] == 'skin')
    skin = np.fromfile(folder/'skin.bin', '<f4', 16*first['vertices']).reshape(-1, 16)[:, :3].astype(float)
    m, rng = kit.Mesh(), np.random.default_rng(1414)
    dark, buff = np.array([.080, .050, .030]), np.array([.150, .098, .058])
    # the collar lies on the shoulders, in a plane that leans back at its top
    lean = np.array([0., -1., -.36])
    trunk = skin[(abs(skin[:, 0]) < .27) & (skin[:, 2] > .66)]
    line, ray = outline(trunk, (0., -.560, 1.045), lean, .020)
    for off, r, tone, kind in ((.020, .042, buff, 'hide'), (.058, .017, dark, 'hide')):
        c = line+ray*off
        n = 13
        t = np.linspace(0., 2.*np.pi, n)
        along = unit(np.roll(c, -1, 0)-np.roll(c, 1, 0))
        other = np.cross(along, ray)
        q = np.concatenate([c, c[:1]])[:, None]+r*(np.cos(t)[None, :, None]*np.concatenate([ray, ray[:1]])[:, None]+1.25*np.sin(t)[None, :, None]*np.concatenate([other, other[:1]])[:, None])
        normal = unit(q-np.concatenate([c, c[:1]])[:, None])
        k = len(q)
        i, j = np.meshgrid(np.arange(k-1), np.arange(n-1), indexing='ij')
        a = (i*n+j).ravel()
        f = np.concatenate([np.stack([a, a+1, a+n+1], 1), np.stack([a, a+n+1, a+n], 1)])
        v = q.reshape(-1, 3)
        away = (np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])*normal.reshape(-1, 3)[f[:, 0]]).sum(1) < 0.
        f[away] = f[away][:, ::-1]
        s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(q[:, 0], axis=0), axis=1))])
        m.add(q, normal, np.stack([np.broadcast_to(t*r, (k, n)), np.broadcast_to(s[:, None], (k, n))], -1), tone, kind, f, .85)
    # the hames: two bent pieces of ash along its front, laced together above
    for s in (-1., 1.):
        on = np.where((line[:, 0]*s > .035))[0]
        c = (line+ray*.085+unit(lean)*.022)[on]
        c = c[np.argsort(c[:, 2])]
        c = np.concatenate([c, [c[-1]+[-s*.012, .006, .085]]])
        kit.beams(m, c[:-1], c[1:], .030, .042, OAK*1.1, rng, cuts=1, wander=0., caps=False, edge=.010)
        k = np.argmin(abs(c[:, 2]-.99))
        kit.rods(m, [c[k]-[0., .018, 0.]], [c[k]+[0., .022, 0.]], .020, street.IRON, 'iron', 10, .55)
        links(m, c[k]+[s*.012, .02, 0.], np.array([s*.372, .02, .945]), rng, .034, .0045)
    # the saddle over the back, and what hangs from it
    ring, out = outline(skin[(abs(skin[:, 0]) < .30) & (skin[:, 2] > .60)], (0., -.150, 1.00), (0., 1., 0.), .012)
    top = np.where(ring[:, 2] > 1.13)[0]
    top = top[np.argsort(ring[top, 0])]
    tape(m, ring[top]+out[top]*.012, out[top], .19, .030, buff, across=np.array([0., 1., 0.]))
    kit.beams(m, (ring[top]+out[top]*.045)[:-1], (ring[top]+out[top]*.045)[1:], .050, .046, OAK*.9, rng, up=out[top][:-1], cuts=1, wander=0., caps=False, edge=.012)
    for s in (-1., 1.):
        end = (ring[top]+out[top]*.05)[0 if s < 0. else -1]
        links(m, end, np.array([s*.372, -.150, .955]), rng, .034, .0045)
    tape(m, ring, out, .062, .006, dark, closed=True, across=np.array([0., 1., 0.]))
    # the breeching round the haunches, and the strap over the croup that holds it
    band, away = outline(skin[(skin[:, 1] > -.2)], (0., .33, .90), (0., 0., 1.), .010)
    back = np.where(band[:, 1] > .20)[0]
    back = back[np.argsort(np.arctan2(band[back, 0], band[back, 1]-.2))]
    b, o = band[back], away[back]
    front = lambda s: np.array([[s*.372, .02, .915]])
    tape(m, np.concatenate([front(-1.), b, front(1.)]), np.concatenate([[[-1., 0., 0.]], o, [[1., 0., 0.]]]), .055, .007, dark, across=np.array([0., 0., 1.]))
    hip, up = outline(skin[(skin[:, 1] > .1) & (skin[:, 2] > .85)], (0., .36, 1.02), (0., 1., .12), .008)
    over = np.where(hip[:, 2] > .915)[0]
    over = over[np.argsort(hip[over, 0])]
    tape(m, hip[over], up[over], .030, .005, dark, across=unit(np.array([0., 1., .12])))
    return m


def packed(mesh, maps, table):
    """The surfaces of a mesh in the form that src/scene/objects.rs reads."""
    v, f = mesh.arrays()
    out = [None]
    kinds = v[:, 12].astype(int)
    for k in np.unique(kinds):
        name = kit.KINDS[k]
        own = f[kinds[f[:, 0]] == k]
        use, own = np.unique(own, return_inverse=True)
        q = v[use]
        if name == 'plain':
            w = h = 16
            planes = [np.full((16, 16, 4), 255, 'u1'), np.tile(np.array([128, 128, 255, 255], 'u1'), (16, 16, 1)), np.tile(np.array([255, 255, 0, 255], 'u1'), (16, 16, 1))]
            mean, dull, metres = np.ones(3), 1., np.array([1., 1.])
        else:
            row = table[name]
            a = row['address']
            w0, h0 = int(maps[a]), int(maps[a+1])
            planes = [np.array(maps[a+2+i*w0*h0:a+2+(i+1)*w0*h0]).view('u1').reshape(h0, w0, 4) for i in range(3)]
            w, h = (min(256, 2**int(np.log2(n))) for n in (w0, h0))
            planes = [np.asarray(Image.fromarray(p, 'RGBA').resize((w, h), Image.LANCZOS)) for p in planes]
            c = planes[0][..., :3]/255.
            mean = (((c+.055)/1.055)**2.4).reshape(-1, 3).mean(0)
            dull, metres = planes[2][..., 1].mean()/255., np.broadcast_to(np.asarray(row['metres'], float), 2)
        full = np.zeros((len(q), 16), '<f4')
        full[:, :3], full[:, 4:7] = np.round(q[:, :3]*1e5)/1e5, unit(q[:, 3:6])
        full[:, 3], full[:, 7] = np.clip(q[:, 9]/dull, .05, 1.), .04
        full[:, 8:11] = np.clip(q[:, 6:9]/mean, .001, 2.)
        full[:, 12:14], full[:, 14] = q[:, 10:12]/metres, -1.
        out.append(LAYERS[name].encode().ljust(16, b'\0')+struct.pack('<II', w, h)+b''.join(p.tobytes() for p in planes)
                   +struct.pack('<II', len(full), len(own.reshape(-1, 3)))+full.tobytes()+own.reshape(-1, 3).astype('<u4').tobytes())
    out[0] = struct.pack('<I', len(out)-1)
    return b'OB01'+zlib.compress(b''.join(out), 9)


def main():
    village, horse = map(Path, sys.argv[1:3])
    table = json.loads(village.with_suffix('.surfaces.json').read_text(encoding="utf8"))['maps']
    maps = np.memmap(village.with_suffix('.maps'), '<u4', 'r')
    kit.METRES.update({name: row['metres'] for name, row in table.items()})
    for name, make in (('cart', body), ('cart-wheel', wheel), ('cart-load', load), ('cart-harness', lambda: harness(horse)), ('cart-rein', rein), ('ferry', ferry), ('ferry-oar', oar)):
        mesh = make()
        v, f = mesh.arrays()
        file = ROOT/'fixtures'/'life'/f'{name}.bin'
        file.write_bytes(packed(mesh, maps, table))
        print(name, len(v), 'corners', len(f), 'triangles', np.round(v[:, :3].min(0), 2), np.round(v[:, :3].max(0), 2), file.stat().st_size//1024, 'KiB')


if __name__ == '__main__':
    main()
