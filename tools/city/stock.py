"""What the shops of a town sell, the tools of each trade and its work in hand.

Every piece is a mesh of its own that the shops share as copies (shops.py). What
stands has its foot at the origin, what hangs has its peg or rail there. A wall
is behind it at y zero, and whoever looks stands at negative y."""
import numpy as np

import furniture as made
import kit
import market
import street
import wares
from furniture import IRON, board, leg, stain, tube
from kit import UP, Mesh, unit
from weather import noise, smooth

RED, FAT = np.array([.150, .034, .026]), np.array([.47, .37, .255])
BONE = np.array([.52, .46, .36])
STEEL, LATTEN = np.array([.27, .27, .265]), np.array([.36, .235, .075])
HIDES = np.array([[.185, .098, .046], [.255, .150, .075], [.085, .050, .030], [.300, .205, .115], [.150, .042, .028]])
TALLOW, WAX = np.array([.66, .58, .42]), np.array([.56, .37, .11])
FELL = np.array([.44, .33, .20])


def single(draw, *args, **how):
    """What another module draws into a mesh, alone at the origin."""
    mesh = Mesh()
    draw(mesh, np.zeros(3), *args, **how)
    return mesh


def ring(mesh, at, r, thick, tone, u, v, kind='iron', rough=.5, around=15):
    """A closed ring in the plane of two directions."""
    a = np.linspace(0., 2*np.pi, around)[:, None]
    q = np.asarray(at, float)+r*(np.cos(a)*np.asarray(u, float)+np.sin(a)*np.asarray(v, float))
    tube(mesh, q, thick, tone, kind, 6, rough, caps=False)


def plate(mesh, outline, thick, tone, kind='plain', rough=.35):
    """A flat piece of any outline that lies on its back, given in its plane."""
    q = np.asarray(outline, float)
    p = np.concatenate([q, np.zeros((len(q), 1))], 1)
    kit.flat(mesh, p+UP*thick, tone, kind, rough)
    kit.flat(mesh, p[::-1], tone, kind, rough)
    a, b = p, np.roll(p, -1, 0)
    kit.flat(mesh, np.stack([a, b, b+UP*thick, a+UP*thick], 1), np.asarray(tone)*.8, kind, rough)


def upright(mesh, turn=0.):
    """What was drawn lying, stood up so that its y points up."""
    v, f = mesh.arrays()
    spin = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])
    v = v.copy()
    v[:, :3], v[:, 3:6] = v[:, :3]@spin.T, v[:, 3:6]@spin.T
    out = Mesh()
    out.parts, out.faces, out.count = [v], [f], len(v)
    return out.placed((0., 0., 0.), (np.cos(turn), np.sin(turn)))


def lying(mesh, thing, at, turn=0.):
    mesh.join(thing.placed(at, (np.cos(turn), np.sin(turn))))


# butcher

def side(rng):
    return single(market.flank, rng.uniform(.62, .76), rng.uniform(.150, .178), rng, RED, FAT)


def haunch(rng):
    return single(market.leg, rng.uniform(.50, .62), rng.uniform(.095, .12), rng, RED, FAT)


def hooked(piece, top=.10):
    """A piece that was made to lie along x, its thin end up, on a hook."""
    v, f = piece.arrays()
    v = v.copy()
    high = v[:, 0].max()
    mid = v[v[:, 0] > high-.02, 1:3].mean(0)
    for k in (0, 3):
        x, y, z = v[:, k:k+3].T.copy()
        v[:, k:k+3] = np.stack([y, z, x], 1)
    v[:, :3] -= [mid[0], mid[1], high+top]
    mesh = Mesh()
    mesh.parts, mesh.faces, mesh.count = [v], [f], len(v)
    market.hook(mesh, np.zeros(3))
    return mesh


def bare(rng):
    """A hook from which something has been sold."""
    return single(market.hook)


def joint(rng, r=.09):
    """A round of the leg or the loin with its bone, long or short in shape."""
    mesh = single(market.joint, r*rng.uniform(.92, 1.08), rng, RED, FAT)
    v, _ = mesh.arrays()
    long = rng.uniform(.82, 1.32), rng.uniform(.85, 1.1), rng.uniform(.62, 1.15)
    v[:, :3] *= long
    v[:, 3:6] = unit(v[:, 3:6]/long)
    return mesh


def grid(mesh, q, tone, rough=.5, kind='plain'):
    """A skin over a grid of points, seen from outside."""
    normal = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
    middle = q.reshape(-1, 3).mean(0)
    normal *= np.sign((normal*(q-middle)).sum(-1).mean())
    mesh.add(q, normal, q[..., :2], tone, kind, made.grid(*q.shape[:2]), rough)


def marbled(q, lean, rng, size=.030):
    """Colours of meat: lean says how red it is at each point."""
    p = q.reshape(-1, 3)+rng.uniform(0., 9., 3)
    grain = (.6*noise(p, size, 61)+.4*noise(p, .4*size, 62)).reshape(q.shape[:-1])
    m = np.clip(lean*(.35+1.3*grain), 0., 1.)[..., None]
    return RED*rng.uniform(.8, 1.15)*m+FAT*rng.uniform(.9, 1.02)*(1.-m)


def shoulder(rng):
    """A shoulder of mutton: thick at the cut, thin at the knuckle, the bone out of
    both ends."""
    mesh = Mesh()
    a, t = np.meshgrid(np.linspace(0., 2*np.pi, 37), np.linspace(0., 1., 27), indexing='ij')
    long, w = rng.uniform(.25, .33), rng.uniform(0., 6., 4)
    wide = np.interp(t, [0., .02, .18, .42, .70, .90, 1.], [0., .072, .088, .082, .048, .027, 0.])
    wide = wide*(1.+.10*np.sin(2.*a+w[0])+.07*np.sin(3.*a+w[1]+3.*t))
    x = (t-.45)*long+.012*np.sin(a+w[2])*(t < .1)
    y = wide*np.cos(a)*rng.uniform(1.1, 1.4)+.035*np.sin(2.2*t+w[3])
    high = .62*wide*np.sin(a)
    q = np.stack([x, y, high+np.interp(t, [0., .2, .7, 1.], [.052, .054, .036, .026])], -1)
    q[..., 2] = np.maximum(q[..., 2], .001)
    grid(mesh, q, marbled(q, np.interp(t, [0., .03, .08, .45, .8, 1.], [1.2, 1.15, .50, .42, .75, .8])+.25*np.sin(a+w[1])*(t > .05), rng, .045))
    end = np.array([x[0, -1], y[:, -1].mean(), .027])
    leg(mesh, end-[.02, 0., 0.], end+[rng.uniform(.030, .055), .004, -.004], .0125, BONE, rng, swell=.1, tip=1.25)
    cut = np.array([x[:, 1].min()-.001, y[:, 1].mean()+.012, .056])
    kit.rods(mesh, [cut+[.02, 0., 0.]], [cut-[.004, 0., 0.]], .0135, BONE, 'plain', 10, .5)
    return mesh


def ribs(rng):
    """A rack of ribs, laid with the bones up."""
    mesh = Mesh()
    many, gap = int(rng.integers(5, 9)), rng.uniform(.027, .033)
    half = .5*many*gap
    a, t = np.meshgrid(np.linspace(0., 2*np.pi, 25), np.array([0., .001, .04, .35, .65, .96, .999, 1.]), indexing='ij')
    # the eye of the meat behind, and the flank that runs out over the bones
    r = np.interp(t, [0., .001, .04, .96, .999, 1.], [0., .9, 1., 1., .9, 0.])
    y = .045+r*np.where(np.cos(a) > 0., .042, .105)*np.cos(a)
    z = .036+r*np.sin(a)*np.interp(y, [-.07, -.03, .02, .09], [.008, .013, .030, .032])
    q = np.stack([(2.*t-1.)*half+.004*np.sin(3.*a), y, z+np.interp(y, [-.08, .03], [.012, 0.])], -1)
    ends = (t < .03) | (t > .97)
    grid(mesh, q, marbled(q, np.where(ends, 1.2, np.where(np.sin(a) > .2, .65, .25)), rng))
    for k in range(many):
        x = -half+(k+.5)*gap
        s = np.linspace(0., 1., 6)
        p = np.stack([x+rng.normal(0., .002)+.004*s, .035-.175*s, .052+.020*np.sin(2.4*s)+rng.normal(0., .001)], 1)
        tube(mesh, p, .0058, BONE*rng.uniform(.9, 1.05), 'plain', 7, .5, squash=.8)
    return mesh


def chops(rng):
    """Chops cut from the loin, each leaning on the last."""
    mesh = Mesh()
    many = int(rng.integers(4, 7))
    for k in range(many):
        one = joint(rng, .052)
        v, _ = one.arrays()
        v[:, 2] *= .26
        v[:, 3:5] *= .26
        lean = -rng.uniform(.75, .95)*(k > 0)
        c, s = np.cos(lean), np.sin(lean)
        for i in (0, 3):
            v[:, i], v[:, i+2] = v[:, i]*c-v[:, i+2]*s, v[:, i]*s+v[:, i+2]*c
        v[:, 3:6] = unit(v[:, 3:6])
        v[:, 2] -= v[:, 2].min()
        mesh.join(one.placed([(k-.5*many)*.034, rng.normal(0., .008), 0.], (1., rng.normal(0., .12))))
    return mesh


def shank(rng, size=1.):
    """A leg of mutton that lies on its side, cut at the hip."""
    mesh, one = Mesh(), Mesh()
    long, r = size*rng.uniform(.30, .38), size**.8*rng.uniform(.066, .080)
    line = np.array([(0., .010), (.55, 0.), (.90, .03), (1., .16), (.96, .34), (.70, .55), (.44, .72), (.30, .84), (.22, .90), (.20, .985), (.12, 1.), (0., 1.)])
    # more rings than corners, so that no edge shows in the skin
    t = np.linspace(0., len(line)-1., 27)
    line = np.stack([np.interp(t, np.arange(len(line)), line[:, k]) for k in (0, 1)], 1)
    line[2:-3] = .25*line[1:-4]+.5*line[2:-3]+.25*line[3:-2]
    kit.turned(one, [0., 0., 0.], line*[r, long], RED, 'plain', 24, .5, rng.uniform(0., 6.), soft=True, wobble=.07)
    v, _ = one.arrays()
    # lean where it is cut, then fat with the red shining through it, then bone
    high, shift = v[:, 2]/long, rng.uniform(0., 9., 3)
    grain = .6*noise(v[:, :3]*[1., 1., .5]+shift, .034, 61)+.4*noise(v[:, :3]+shift, .012, 62)
    lean = np.interp(high, [0., .031, .10, .3, .55, .72, .84, .90], [1., .9, .30, .20, .30, .45, .35, .05])*(.45+1.1*grain)
    lean = np.clip(lean, 0., 1.)[:, None]
    v[:, 6:9] = np.where(high[:, None] > .87, BONE, RED*rng.uniform(.8, 1.15)*lean+FAT*rng.uniform(.88, 1.)*(1.-lean))
    v[:, 1] *= .82
    v[:, 4] /= .82
    v[:, 3:6] = kit.unit(v[:, 3:6])
    # lay it down along x, a little bent at the knee
    v[:, :3] = np.stack([v[:, 2]-.45*long, v[:, 0]+.9*(np.maximum(v[:, 2]-.55*long, 0.))**2/long, v[:, 1]+.82*r], 1)
    v[:, 3:6] = v[:, [5, 3, 4]]
    v[:, 2] -= np.maximum(v[:, 0]-.05*long, 0.)*.14
    mesh.join(one)
    return mesh


def puddings(rng):
    """Blood puddings in their skins, tied off and hung over a hook."""
    mesh = Mesh()
    for k in range(3):
        long, wide, links = rng.uniform(.34, .52), rng.uniform(.035, .07), int(rng.integers(5, 8))
        s = np.linspace(0., 1., links*8+1)
        x = wide*np.sin(np.pi*(s-.5))*np.sin(np.pi*s)**.4
        z = -long*np.sin(np.pi*s)**.8
        thick = .0185*(.22+.78*abs(np.sin(np.pi*links*s))**.45)
        tone = np.array([.082, .030, .022])*rng.uniform(.8, 1.3)
        p = np.stack([x+rng.uniform(-.02, .02), -.03-.028*k+.01*np.sin(5.*s), z], 1)
        tube(mesh, p, thick, tone, 'plain', 8, .42, rng=rng)
    market.hook(mesh, np.array([0., -.05, -.02]))
    return mesh


def cleaver(mesh, at, turn, rng):
    """A cleaver whose edge stands in the wood."""
    blade, haft = Mesh(), Mesh()
    kit.boxes(blade, [[0., 0., .040]], [.098, .0022, .048], STEEL*.8, rng, bevel=.0012, kind='plain', rough=.3)
    leg(haft, [.09, 0., .066], [.235, 0., .088], .0135, made.WOODS['oak'], rng, swell=.15, tip=.9)
    blade.join(haft)
    mesh.join(blade.placed(at, (np.cos(turn), np.sin(turn))))


def chopping(rng):
    """The block, hollow with use, a cleaver in it and a joint half cut up."""
    mesh = Mesh()
    r, high = rng.uniform(.22, .26), .70
    kit.turned(mesh, [0., 0., 0.], [(r*1.05, 0.), (r, .10), (r*.98, high-.02), (r*.95, high)], [.150, .118, .085], 'bark', 26, .9, wobble=.03)
    a, s = np.meshgrid(np.linspace(0., 2*np.pi, 27), np.linspace(0., 1., 9), indexing='ij')
    q = np.stack([r*.95*s*np.cos(a), r*.95*s*np.sin(a), high-.022*(1.-s*s)], -1)
    blood = smooth((noise(q.reshape(-1, 3)*[1., 1., 0.]+rng.uniform(0., 90., 3), .10).reshape(a.shape)-.52)/.14)
    tone = np.array([.36, .26, .165])*(1.-.7*blood[..., None])+np.array([.13, .028, .020])*.7*blood[..., None]
    mesh.add(q, np.broadcast_to(UP, q.shape), q[..., :2], tone, 'endgrain', made.grid(27, 9, True), .6)
    market.joint(mesh, np.array([-.07, .05, high-.018]), .10, rng, RED, FAT)
    cleaver(mesh, [.07, -.06, high-.024], rng.uniform(-.6, .3), rng)
    return mesh


def cutting(rng):
    """A side on the bench, partly boned, with the knife and what came off."""
    mesh = Mesh()
    stain(mesh, [.05, 0., .0004], .17, [.13, .030, .022], rng, .28)
    mesh.join(joint(rng, .115).placed([-.17, .03, 0.], (1., .3)))
    mesh.join(ribs(rng).placed([.09, .08, 0.], (1., rng.uniform(-.5, .3))))
    mesh.join(joint(rng, .046).placed([.27, .03, 0.], (.5, 1.)))
    lying(mesh, wares.bones(rng, 4), [.02, -.15, .001], 1.)
    lying(mesh, wares.knife(rng, .32), [.17, -.13, .001], rng.uniform(2.6, 3.4))
    return mesh


def brine(rng):
    """Salt beef in its tub."""
    mesh = made.tub(rng, .46, .25, .30, water=[.062, .028, .022])
    for x, y in ((-.08, .05), (.09, -.04), (.02, .12)):
        market.joint(mesh, np.array([x, y, .335]), rng.uniform(.07, .09), rng, RED*.8, FAT*.8)
    return mesh


# baker

def loaf(rng, white=False, cut=0, long=1.):
    """A loaf as the hand shaped it and the floor of the oven left it. cut is
    how the top was opened: not at all, once, in a cross or in three."""
    mesh = Mesh()
    r = (.066 if white else .100)*rng.uniform(.90, 1.08)
    crust = kit.paint([.36, .22, .10] if white else [.215, .115, .048], rng, 1, .20, .06)[0]
    pale = np.array([.46, .33, .19])
    a, t = np.meshgrid(np.linspace(0., 2*np.pi, 31), np.linspace(0., 1., 15), indexing='ij')
    out = np.interp(t, [0., .06, .16, .30, .46, .64, .82, 1.], [.90, .97, 1., .97, .84, .60, .30, 0.])
    up = np.interp(t, [0., .06, .16, .30, .46, .64, .82, 1.], [0., .05, .18, .36, .53, .65, .71, .73])*rng.uniform(.78, 1.1)
    w = rng.uniform(0., 6., 4)
    lump = 1.+.035*np.sin(2.*a+w[0])+.025*np.sin(3.*a+w[1])+.018*np.sin(5.*a+w[2])
    x, y = out*lump*np.cos(a)*long, out*lump*np.sin(a)/long**.35
    ways = {0: [], 1: [(0., 0.)], 2: [(0., 0.), (.5*np.pi, 0.)], 3: [(1.2, d) for d in (-.34, 0., .34)]}[cut]
    open_ = np.zeros_like(x)
    for turn, off in ways:
        d = x*np.sin(turn)-y*np.cos(turn)+off*(1. if long < 1.1 else 1.2)
        end = abs(x*np.cos(turn)+y*np.sin(turn))
        open_ = np.maximum(open_, np.exp(-(d/.075)**2)*smooth((.78-end)/.2))
    q = r*np.stack([x, y, up*(1.+.05*np.sin(a+w[3]))-.055*open_*(t > .25)], -1)
    grain = noise(q.reshape(-1, 3)+rng.uniform(0., 9., 3), .035, 63).reshape(x.shape)
    dark = np.interp(t, [0., .1, .3, .6, 1.], [.75, .95, 1.1, .92, .84])*(.78+.44*grain)
    tone = crust*dark[..., None]
    tone += (.75*open_*(t > .25))[..., None]*(pale-tone)
    # flour from the board
    tone += (.30*smooth((grain-.55)/.2)*(t > .3))[..., None]*(np.array([.58, .52, .42])-tone)
    grid(mesh, q, tone, .85, 'dough')
    return mesh


def loaves(rng, white=False):
    """A few loaves set down together, now and then one on the others."""
    mesh = Mesh()
    r, many = .064 if white else .094, int(rng.integers(2, 5))
    turn = rng.uniform(0., 6.)
    far = r*{2: 1.02, 3: 1.16, 4: 1.42}[many]
    for k in range(many):
        a = turn+2.*np.pi*k/many+rng.normal(0., .06)
        at = [far*np.cos(a), far*np.sin(a), 0.]
        mesh.join(loaf(rng, white, int(rng.integers(4)), rng.uniform(1., 1.12)).placed(at, (np.cos(3.*a), np.sin(3.*a))))
    if many > 2:
        a = rng.uniform(0., 6.)
        mesh.join(loaf(rng, white, int(rng.integers(4)), rng.uniform(1., 1.25)).placed([.2*r*np.cos(a), .2*r*np.sin(a), .60*r], (np.cos(a), np.sin(a))))
    return mesh


def batch(rng):
    """Dough shaped and set on a board to rise, the last row still to come."""
    mesh = Mesh()
    board(mesh, [-.45, 0., .012], [.45, 0., .012], .35, .022, made.wood('scrubbed', rng), rng, worn=.6)
    for i, x in enumerate(np.linspace(-.36, .36, 6)):
        for y in (-.085, .085):
            if i > 4 and y < 0.:
                continue
            r = rng.uniform(.057, .066)
            line = np.array([(0., 0.), (.90, .01), (1., .16), (.93, .40), (.66, .60), (.30, .68), (0., .69)])*r
            kit.turned(mesh, [x+rng.normal(0., .005), y+rng.normal(0., .005), .023], line, kit.paint([.58, .50, .37], rng, 1, .04, .02)[0],
                       'dough', 16, .7, rng.uniform(0., 6.), soft=True, wobble=.02)
    k = 160
    p = np.stack([rng.uniform(-.48, .48, k), rng.uniform(-.2, .2, k), np.full(k, .0245)], 1)
    p[abs(p[:, 1]) > .17, 2] = .001
    wares.chaff(mesh, p, rng.uniform(.002, .008, k), np.tile([.62, .57, .47], (k, 1)), rng)
    return mesh


def trough(rng):
    """The kneading trough on its legs, dough in it under a cloth that has
    slipped."""
    mesh = Mesh()
    tone = made.wood('elm', rng)
    low, high, half = .56, .80, .47
    board(mesh, [-half+.04, 0., low], [half-.04, 0., low], .30, .024, tone, rng)
    for s in (-1., 1.):
        out = unit([0., s*.92, -.38])
        board(mesh, [-half, s*.196, .5*(low+high)], [half, s*.196, .5*(low+high)], .27, .022, tone, rng, up=out, worn=.5)
        board(mesh, [s*(half-.03), 0., low-.01], [s*(half-.03), 0., high-.01], .44, .024, tone*.95, rng, up=[s, 0., 0.], worn=.3)
        for y in (-.17, .17):
            leg(mesh, [s*(half-.10), 1.25*y, 0.], [s*(half-.12), .8*y, low], .021, tone*.9, rng)
    x, y = np.meshgrid(np.linspace(-1., 1., 23), np.linspace(-1., 1., 13), indexing='ij')
    round_ = np.clip(1.-abs(x)**3., 0., 1.)**.5*np.clip(1.-y*y, 0., 1.)**.5
    lump = noise(np.stack([x*.4, y*.2, 0*x], -1).reshape(-1, 3)+rng.uniform(0., 90., 3), .14).reshape(x.shape)
    q = np.stack([.37*x-.05, (.125+.055*round_)*y, low+.015+.185*round_+.04*(lump-.5)*round_], -1)
    n = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    mesh.add(q, n, q[..., :2], np.array([.57, .49, .36])*np.ones(q.shape), 'dough', made.grid(23, 13), .62)
    s, t = np.meshgrid(np.linspace(0., 1., 15), np.linspace(-1., 1., 25), indexing='ij')
    w = rng.uniform(0., 6., 3)
    over = np.maximum(abs(t)*.42-.25, 0.)
    q = np.stack([.10+.33*s+.02*np.sin(4.*t+w[0]), np.sign(t)*np.minimum(abs(t)*.42, .25+.05*over),
                  high+.012+.02*np.cos(np.pi*t*.8)-over*1.25+.006*np.sin(9.*s+w[1]+3.*t)], -1)
    wares.cloth(mesh, q, wares.aged(s.shape, [.52, .47, .37], rng), 'linen', .002)
    return mesh


def peel(rng):
    """The shovel for the oven, leant against the wall."""
    mesh = Mesh()
    tone = made.wood('ash', rng)
    long = rng.uniform(1.62, 1.80)
    leg(mesh, [0., 0., 0.], [0., 0., long-.30], .0145, tone, rng, swell=.05, tip=1.)
    board(mesh, [0., 0., long-.36], [0., 0., long], .235, .013, tone*.85, rng, up=[0., -1., 0.], worn=.3)
    return made.leaning(mesh, [0., -.34, 0.], [0., -.03, long])


def flour(rng):
    """A sack of flour, some of which is on it and round it."""
    mesh = Mesh()
    street.sack(mesh, np.zeros(3), rng, rng.uniform(.31, .36))
    k = 120
    a, r = rng.uniform(0., 6.28, k), .22+abs(rng.normal(0., .10, k))
    p = np.stack([r*np.cos(a), r*np.sin(a), np.full(k, .002)], 1)
    wares.chaff(mesh, p, rng.uniform(.004, .013, k), np.tile([.55, .50, .42], (k, 1)), rng)
    return mesh


def sieve(rng):
    """A hoop with cloth of hair, for the bran."""
    mesh = Mesh()
    r = rng.uniform(.17, .20)
    kit.turned(mesh, [0., 0., 0.], [(r-.006, 0.), (r, 0.), (r, .095), (r-.006, .095), (r-.006, 0.)], made.wood('ash', rng), 'timber', 28)
    kit.turned(mesh, [0., 0., .022], [(r-.006, 0.), (0., -.006)], [.40, .35, .26], 'linen', 28, .9)
    return mesh


def scales(rng):
    """A beam with two pans on cords, hung from the origin. Something is being
    weighed, so it is not level."""
    mesh = Mesh()
    half, drop, tip = .235, .34, rng.uniform(.012, .03)
    kit.rods(mesh, [[0., 0., 0.]], [[0., 0., -.10]], .0032, IRON, 'iron', 6)
    ends = np.array([[-half, 0., -.105+tip], [half, 0., -.105-tip]])
    tube(mesh, [ends[0], [0., 0., -.098], ends[1]], [.0045, .0085, .0045], IRON, 'iron', 7, .5)
    for e in ends:
        kit.turned(mesh, e-UP*drop, [(0., 0.), (.045, .002), (.078, .014), (.080, .016), (.045, .006), (0., .004)], LATTEN*.8, 'latten', 20, .4, soft=True)
        a = np.arange(3)*2.0944+rng.uniform(0., 2.)
        rim = e+np.stack([.079*np.cos(a), .079*np.sin(a), np.full(3, .016-drop)], 1)
        kit.rods(mesh, rim, np.tile(e, (3, 1)), .0013, [.40, .34, .23], 'cord', 4)
    kit.turned(mesh, ends[1]-UP*(drop-.006), [(.019, 0.), (.019, .026), (.007, .027), (.007, .036), (0., .037)], IRON, 'iron', 12, .5)
    return mesh


# cordwainer

def shoes(rng, high=.12):
    # tanned with bark, and most of them blackened or greased
    tone = HIDES[int(rng.choice([0, 1, 2, 4], p=[.35, .15, .4, .1]))]*rng.uniform(.62, .95)
    return wares.boots(rng, tone, high)


def last(rng, long=.25):
    """A foot of wood that the shoe is sewn on, its toes to negative y."""
    mesh = Mesh()
    s = np.array([0., .10, .28, .50, .72, .88, 1.])
    p = np.stack([.012*np.sin(3.*s), .05-long*s, .034+.012*np.cos(2.2*s)], 1)
    tube(mesh, p, np.interp(s, [0., .1, .28, .5, .72, .88, 1.], [.020, .031, .029, .035, .038, .029, .010]), made.wood('scrubbed', rng), 'timber', 12,
         .55, squash=[1.2, 1.25, 1.2, .95, .72, .62, .6], rng=rng)
    kit.turned(mesh, [.004, .020, .058], [(.026, 0.), (.024, .028), (0., .032)], made.wood('scrubbed', rng), 'timber', 12, .55)
    return mesh


def lasts(rng):
    """Pairs of lasts on cords from a peg."""
    mesh = Mesh()
    for k in range(4):
        one = upright(last(rng, rng.uniform(.20, .27)), 0.)
        v, _ = one.arrays()
        v[:, 2] *= -1.
        v[:, 5] *= -1.
        x, z = (k-1.5)*.066+rng.normal(0., .006), -.14-.05*(k % 2)-rng.uniform(0., .05)
        turn = rng.normal(0., .5)
        mesh.join(one.placed([x, -.07-.02*(k % 2), z-.05], [np.cos(turn), np.sin(turn)]))
        kit.rods(mesh, [[x, -.07-.02*(k % 2), z]], [[.15*x, -.045, 0.]], .0016, [.33, .27, .17], 'cord', 4)
    return wares.righted(mesh)


def hide(rng):
    """A tanned skin on two nails, legs and neck still on it."""
    mesh = Mesh()
    long, tone = rng.uniform(.88, 1.12), HIDES[int(rng.integers(4))]
    s, t = np.meshgrid(np.linspace(-1., 1., 27), np.linspace(0., 1., 31), indexing='ij')
    half = np.interp(t, [0., .06, .13, .20, .30, .62, .76, .84, .93, 1.], [.15, .19, .33, .37, .25, .27, .31, .39, .36, .13])
    w = rng.uniform(0., 6., 6)
    ragged = 1.+.05*np.sin(17.*t+w[0]+s)+.03*np.sin(31.*t+w[1])
    x = s*half*ragged+.02*np.sin(3.*t+w[2])
    y = -.016-.022*t*(1.+np.sin(5.*s+w[3]+1.5*t))-.012*np.sin(11.*s*t+w[4])*t
    z = -long*t-.05*(1.-abs(s))*np.exp(-t/.10)+.02*np.sin(6.*s+w[5])*t
    wares.cloth(mesh, np.stack([x, y, z], -1)[::-1], wares.aged(s.shape, tone, rng, amount=.24)[::-1], 'hide', .003, .62)
    return mesh


def rolled(rng, many=3, long=.62):
    """Hides rolled up with a cord round each, lying on each other."""
    mesh = Mesh()
    r = rng.uniform(.046, .062, many)
    x = -r.sum()
    for i, q in enumerate(r):
        top = i == many-1 and many > 2
        at = np.array([0. if top else x+q, 0., r[0]*1.55+q*.72 if top else q])
        x += 2.*q+.006
        tone = HIDES[int(rng.integers(4))]*rng.uniform(.85, 1.15)
        half = .5*long*rng.uniform(.88, 1.)
        s = np.linspace(-half, half, 9)
        tube(mesh, np.stack([at[0]+0*s, s, at[2]+0*s], 1), q*(1.+rng.normal(0., .025, 9)), tone, 'hide', 16, .6, rng=rng)
        a = np.linspace(0., 2*np.pi*3.2, 52)
        c = np.stack([at[0]+q*a/20.6*np.cos(a), np.full(52, -half-.002), at[2]+q*a/20.6*np.sin(a)], 1)
        kit.rods(mesh, c[:-1], c[1:], .0015, tone*.35, 'plain', 4)
        ring(mesh, [at[0], rng.uniform(-.1, .1), at[2]], q+.003, .003, [.34, .27, .16], made.X, UP, 'cord', .9)
    return mesh


def shoemaking(rng):
    """A shoe on its last whose sole is half sewn, the half-moon knife, awls,
    thread and wax, and a sole that has been cut."""
    mesh = Mesh()
    lying(mesh, last(rng, .24), [-.12, .05, .010], .5)
    upper = Mesh()
    s = np.linspace(0., 1., 6)
    foot = np.stack([0.*s, .065-.205*s, .040+.004*np.cos(3.*s)], 1)
    tube(upper, foot, [.030, .038, .038, .043, .040, .030], HIDES[0], 'hide', 14, .6, squash=[.9, .92, .95, .80, .66, .6], caps=False, rng=rng)
    lying(mesh, upper, [-.12, .05, .010], .5)
    # the thread still hangs from the seam
    p = np.array([[-.04, -.07, .03], [.01, -.10, .004], [.06, -.06, .003], [.10, -.10, .003], [.14, -.055, .003]])
    tube(mesh, p, .0011, [.50, .44, .32], 'cord', 4)
    kit.turned(mesh, [.165, -.05, 0.], [(0., 0.), (.017, .004), (.024, .022), (.017, .040), (0., .044)], [.45, .39, .28], 'cord', 12, .9, soft=True)
    a = np.linspace(-1.25, 1.25, 11)
    moon = np.concatenate([np.stack([.082*np.sin(a), -.075*np.cos(a)], 1), [[.03, -.005], [-.03, -.005]]])
    knife = Mesh()
    plate(knife, moon, .0022, STEEL)
    leg(knife, [0., -.01, .008], [0., .095, .010], .011, made.WOODS['oak'], rng, swell=.2, tip=.9)
    lying(mesh, knife, [.16, .11, .001], rng.uniform(-.7, .7))
    for k in range(2):
        q = np.array([.02+.05*k, .13+.02*k, .007])
        way = np.array([np.cos(.3+k), np.sin(.3+k), 0.])
        leg(mesh, q, q+way*.055, .0085, made.WOODS['ash'], rng, swell=.5, tip=.8, around=8)
        kit.rods(mesh, [q+way*.055], [q+way*.115], .0016, STEEL, 'plain', 5, .3, tip=.2)
    s = np.linspace(0., 2*np.pi, 18, endpoint=False)
    sole = np.stack([(.032+.010*np.sin(s))*np.cos(s), .118*np.sin(s)], 1)
    piece = Mesh()
    plate(piece, sole, .005, HIDES[3]*.9, 'hide', .7)
    lying(mesh, piece, [.28, .02, .001], 1.2)
    lying(mesh, piece, [.30, .05, .0065], 1.5)
    return mesh


# draper and tailor

def shears(mesh, at, turn, rng, long=.27):
    """Two blades on one bow of springy steel, as they lie."""
    one = Mesh()
    for s in (-1., 1.):
        q = np.array([[0., .004], [.02, .021], [.56*long, .008], [.58*long, .001], [.02, .001]])*[1., s]
        blade = Mesh()
        plate(blade, q[::int(s)], .002, STEEL)
        lying(one, blade, [0., s*.003, .003+.0015*s])
        tube(one, [[.01, s*.013, .0045], [-.05, s*.015, .005], [-.095, s*.021, .005]], .0042, STEEL*.75, 'iron', 6, .4)
    a = np.linspace(-.5*np.pi, .5*np.pi, 9)
    tube(one, np.stack([-.095-.026*np.cos(a), .021*np.sin(a), np.full(9, .005)], 1), .0042, STEEL*.75, 'iron', 6, .4)
    lying(mesh, one, at, turn)


def folded(rng, dye, high=None, wide=None, deep=None):
    """A cloth folded by hand: each fold is round and lies a little beside the
    last, the pile is thickest in the middle and sinks towards its corners."""
    mesh = Mesh()
    wide, deep = .5*(wide or rng.uniform(.25, .31)), .5*(deep or rng.uniform(.33, .38))
    high = high or rng.uniform(.055, .10)
    layers = max(3, int(round(high/.021)))
    each = high/layers
    tone = kit.paint(dye, rng, 1, .10, .03)[0]
    shift = rng.uniform(0., 9., 3)
    a = np.linspace(0., 2*np.pi, 41)
    a = a+.17*np.sin(4.*a)       # closer together at the corners
    square = (abs(np.cos(a))**6+abs(np.sin(a))**6)**(-1./6.)

    def lie(x, y, z):
        """How it sinks at the rim and ripples, more so higher up."""
        far = np.clip(np.maximum(abs(x)/wide, abs(y)/deep), 0., 1.1)
        p = np.stack([x, y, 0.*x], -1).reshape(-1, 3)+shift
        wave = (noise(p, .11, 64)-.5).reshape(x.shape)*.016+(noise(p, .040, 65)-.5).reshape(x.shape)*.005
        return z*(1.-.22*far**4)+wave*np.clip(z/high, 0., 1.)**.7

    for k in range(layers):
        off, w = rng.normal(0., .0045, 2), rng.uniform(0., 6., 3)
        rim = square*(1.+.012*np.sin(3.*a+w[0])+.010*np.sin(5.*a+w[1])+.006*np.sin(9.*a+w[2]))
        rows = []
        for f, h in ((.88, .06), (.965, .10), (.995, .30), (1., .52), (.99, .75), (.955, .93), (.86, .99)):
            x, y = f*wide*rim*np.cos(a)+off[0], f*deep*rim*np.sin(a)+off[1]
            rows.append(np.stack([x, y, lie(x, y, np.full_like(x, (k+h)*each))], -1))
        if k == layers-1:
            for f in (.66, .42, .18, 0.):
                x, y = f*wide*rim*np.cos(a)+off[0], f*deep*rim*np.sin(a)+off[1]
                rows.append(np.stack([x, y, lie(x, y, np.full_like(x, (k+1.)*each))], -1))
        q = np.stack(rows, 1)
        normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
        normal *= np.sign(normal[:, 3, 0]@np.cos(a))
        if k == layers-1:
            normal[:, -1] = unit(normal[:, -2].mean(0))
        dim = np.interp(np.arange(q.shape[1]), [0., 1., 2., 3., 6.], [.45, .62, .88, 1., 1.])[None, :, None]
        mesh.add(q, normal, np.stack([q[..., 0], q[..., 1]+q[..., 2]], -1), np.broadcast_to(tone*rng.uniform(.95, 1.04)*dim, q.shape), 'wool',
                 made.grid(*q.shape[:2]), .95)
    return wares.righted(mesh)


def bolt(rng, dye):
    """A cloth rolled up, lying with its end to the street."""
    mesh = Mesh()
    r = rng.uniform(.050, .066)
    market.roll(mesh, np.array([0., -.27, r]), r, .54, kit.paint(dye, rng, 1, .1, .03)[0], rng)
    return mesh


def drape(rng, dye):
    """A cloth hung over a rail to show its colour and fall."""
    mesh = Mesh()
    market.drape(mesh, -.29, .29, kit.paint(dye, rng, 1, .1, .03)[0], rng)
    return mesh.placed([0., -.53, -2.22], (1., 0.))


def measuring(rng, dye):
    """Cloth drawn off its pile along the ell, with the shears beside it. A cut
    has been begun."""
    mesh = Mesh()
    mesh.join(folded(rng, dye, .085, .30, .37).placed([-.42, .05, 0.], (1., 0.)))
    tone = kit.paint(dye, rng, 1, .06, .02)[0]
    s, t = np.meshgrid(np.linspace(0., 1., 33), np.linspace(-1., 1., 15), indexing='ij')
    w = rng.uniform(0., 6., 4)
    rise = .092*np.exp(-(s/.10)**2)
    z = .005+rise+.010*(1.+np.sin(13.*s+w[0]+1.2*t))*smooth(s/.2)*(.5+.5*np.sin(5.*s+w[1]))+.004*np.sin(9.*t+w[2])
    q = np.stack([-.30+.80*s, .05+.175*t+.014*np.sin(6.*s+w[3]), z], -1)
    wares.cloth(mesh, q, wares.aged(s.shape, tone, rng, amount=.08), 'wool', .003)
    kit.boxes(mesh, [[.06, -.165, .012]], [.57, .010, .006], made.wood('oak', rng), rng, bevel=.0015, kind='timber', lay=0)
    for x in np.arange(-.48, .60, .0714):
        kit.boxes(mesh, [[x, -.165, .0183]], [.0011, .0102, .0004], IRON, rng, bevel=.0001, kind='iron')
    shears(mesh, [.36, -.06, .030], 2.6, rng)
    kit.boxes(mesh, [[.47, -.09, .006]], [.017, .010, .006], [.62, .60, .55], rng, bevel=.003, kind='plain')
    return mesh


def gown(rng, dye, hood=False):
    return wares.cloak(rng, rng.uniform(.95, 1.12), rng.uniform(.40, .48), dye, hood)


def cote(rng, dye, sleeves=2):
    """A coat on a short pole in its shoulders, hung by a cord from the origin.
    With one sleeve the other has still to be sewn in."""
    mesh = Mesh()
    tone = kit.paint(dye, rng, 1, .08, .02)[0]
    top, long = -.20, rng.uniform(.88, 1.04)
    leg(mesh, [-.215, -.10, top], [.215, -.10, top], .011, made.WOODS['ash'], rng, swell=.05, tip=1.)
    kit.rods(mesh, [[-.12, -.10, top], [.12, -.10, top]], [[0., -.06, 0.], [0., -.06, 0.]], .0022, [.36, .29, .18], 'cord', 5)
    a, t = np.meshgrid(np.linspace(0., 2*np.pi, 57), np.linspace(0., 1., 27), indexing='ij')
    w = rng.uniform(0., 6., 4)
    w_ = np.interp(t, [0., .06, .18, .42, .55, 1.], [.105, .195, .200, .170, .180, .285])
    d_ = np.interp(t, [0., .06, .2, .42, 1.], [.022, .040, .062, .060, .105])
    fold = smooth((t-.42)/.4)*(.55*np.cos(11.*a+w[0])+.45*np.cos(7.*a+w[1]))*.20
    x = w_*np.cos(a)*(1.+.5*fold)
    y = -.10+d_*np.sin(a)*(1.+fold)+.02*t*np.sin(3.*a+w[2])
    z = top+.035*np.interp(t, [0., .06, 1.], [1., .2, 0.])-long*t+.012*np.sin(4.*a+w[3])*t
    shade = wares.aged(a.shape, tone, rng, amount=.12)*(1.+.25*fold)[..., None]
    wares.cloth(mesh, np.stack([x, y, z], -1), shade, 'wool', .003, back=2)
    for s in (-1., 1.)[:sleeves]:
        k = np.linspace(0., 1., 15)
        at = [0., .10, .22, .40, .60, .80, 1.]
        out = np.interp(k, at, [.110, .182, .228, .254, .266, .268, .258])+.007*np.sin(9.*k+w[0]+s)
        arm = np.stack([s*out, -.10-.02*k+.012*np.sin(5.*k+w[1]+s), top+np.interp(k, at, [-.022, -.050, -.115, -.225, -.350, -.475, -.60])], 1)
        wide = np.interp(k, at, [.036, .058, .062, .057, .050, .044, .039])*(1.+.05*np.sin(23.*k+w[1]))
        tube(mesh, arm, wide, tone*.97, 'wool', 16, .95, squash=1.12, caps=False, rng=rng)
    return wares.righted(mesh)


def sewing(rng, dye):
    """Pieces cut for a coat, a sleeve pinned together, shears and thread."""
    mesh = Mesh()
    tone = kit.paint(dye, rng, 1, .06, .02)[0]
    for k, (x, y, turn, long, wide) in enumerate(((-.20, .02, .12, .52, .34), (-.14, .05, -.22, .44, .26))):
        s, t = np.meshgrid(np.linspace(-1., 1., 21), np.linspace(-1., 1., 13), indexing='ij')
        w = rng.uniform(0., 6., 3)
        cut = 1.-.30*smooth((s-.1)/.8)-.16*np.exp(-((s+.35)/.25)**2)
        z = .004+.006*k+.007*(1.+np.sin(6.*s+w[0]+2.*t))*(.4+.6*abs(np.sin(2.*t+w[1])))
        q = np.stack([.5*long*s, .5*wide*t*cut, z], -1)
        one = Mesh()
        wares.cloth(one, q, wares.aged(s.shape, tone*(1.-.06*k), rng, amount=.06), 'wool', .003)
        lying(mesh, one, [x, y, 0.], turn)
    s = np.linspace(0., 1., 10)
    arm = np.stack([.10+.34*s, .09-.07*s+.02*np.sin(5.*s), .030+0*s], 1)
    tube(mesh, arm, np.interp(s, [0., 1.], [.066, .046])*(1.+.06*np.sin(19.*s)), tone*1.03, 'wool', 14, .95, squash=.42, caps=False, rng=rng)
    for x, y, c in ((.30, -.10, [.50, .45, .34]), (.36, -.13, [.20, .05, .035]), (.25, -.14, dye)):
        kit.turned(mesh, [x, y, 0.], [(.008, 0.), (.017, .003), (.013, .018), (.017, .033), (.008, .036), (0., .036)], np.asarray(c)*1.1, 'cord', 12, .9)
    shears(mesh, [.12, -.13, .001], rng.uniform(2.9, 3.5), rng, .25)
    kit.boxes(mesh, [[-.02, -.16, .006]], [.019, .009, .006], [.62, .60, .55], rng, bevel=.003, kind='plain')
    return mesh


# lorimer and spurrier

def bit(mesh, at, rng, curb=False):
    """A horse's bit that hangs by one ring: a jointed bar, and with a curb a
    long branch at each end."""
    at = np.asarray(at, float)
    tone = STEEL*rng.uniform(.55, 1.)
    r, z = rng.uniform(.030, .040), 0.
    spots = [at-UP*r, at-UP*(3.*r+.125)]
    for q in spots:
        ring(mesh, q, r, .0038, tone, made.X, UP)
    a, b = spots[0]-UP*r, spots[1]+UP*r
    m = .5*(a+b)+[.007, 0., 0.]
    tube(mesh, [a, .6*a+.4*m, m], [.0045, .0072, .0050], tone, 'iron', 7, .45)
    tube(mesh, [m, .4*b+.6*m, b], [.0050, .0072, .0045], tone, 'iron', 7, .45)
    if curb:
        for q in (a, b):
            s = np.linspace(-1., 1., 9)
            p = q+np.stack([.085*s, -.004+0*s, .014*np.sin(np.pi*s)], 1)
            tube(mesh, p, .0042, tone, 'iron', 6, .45)
            ring(mesh, p[-1]+[.011, 0., 0.], .011, .0024, tone, made.X, UP)


def spur(mesh, at, rng, down=True):
    """A rowel spur by its heel band. It hangs from a peg or lies on a board."""
    one = Mesh()
    tone = (LATTEN*.7 if rng.random() < .2 else STEEL*rng.uniform(.55, 1.05))
    a = np.linspace(-1., 1., 13)
    p = np.stack([.040*np.sin(.5*np.pi*a), -.078*np.cos(.5*np.pi*a)**.8+.07, .010*(1.-abs(a))], 1)
    tube(one, p, np.interp(abs(a), [0., 1.], [.0058, .0032]), tone, 'iron', 6, .42)
    for s in (-1., 1.):
        ring(one, [s*.040, .078, 0.], .008, .0021, tone, made.X, made.Y, around=9)
    tube(one, [[0., -.008, .010], [0., -.034, .017], [0., -.050, .017]], [.0052, .0044, .0050], tone, 'iron', 6, .42)
    n = int(rng.choice([6, 8]))
    k = np.arange(2*n)*np.pi/n
    star = np.stack([np.cos(k), np.sin(k)], 1)*np.where(np.arange(2*n) % 2, .006, .019)[:, None]
    rowel = Mesh()
    plate(rowel, star, .0018, tone, 'iron', .4)
    rowel = upright(rowel, .5*np.pi)
    lying(one, rowel, [-.0009, -.060, .017])
    if down:
        # the band rides on the peg and its ends point to the floor
        one = one.placed([0., 0., 0.], [-1., 0.])
        one = upright(one)
    lying(mesh, one, at, 0. if down else rng.uniform(0., 6.3))


def stirrup(mesh, at, rng):
    """An iron for the foot, its eye at the point it hangs from."""
    tone = STEEL*rng.uniform(.5, .9)
    a = np.linspace(-1., 1., 15)
    p = np.stack([.062*np.sin(.5*np.pi*a)*(1.-.15*(1.-abs(a))), 0*a, -.012-.128*(1.-np.cos(.5*np.pi*a))], 1)
    tube(mesh, np.asarray(at, float)+p, np.interp(abs(a), [0., 1.], [.0052, .0044]), tone, 'iron', 7, .45)
    kit.boxes(mesh, [np.asarray(at, float)+[0., 0., -.141]], [.066, .017, .0032], tone, rng, bevel=.0015, kind='iron', rough=.45)
    ring(mesh, np.asarray(at, float)-UP*.004, .014, .0036, tone, made.X, UP, around=11)


def bits(rng):
    """A rail with bits and stirrups, no two of one size."""
    mesh, tips = made.pegs(rng, .92, 5, 'old oak')
    for i, p in enumerate(tips):
        if i % 2 and rng.random() < .7:
            leather = HIDES[int(rng.integers(3))]
            q = p-UP*rng.uniform(.10, .22)
            for s in (-1., 1.):
                kit.beams(mesh, [p+[s*.004, 0., 0.]], [q+[s*.004, 0., 0.]], .021, .0025, leather, rng, up=[0., -1., 0.], cuts=1, edge=.0006,
                          wander=.001, kind='hide', rough=.6)
            stirrup(mesh, q, rng)
        else:
            bit(mesh, p, rng, rng.random() < .5)
    return mesh


def spurs(rng):
    """Spurs hung by their bands, in pairs."""
    mesh, tips = made.pegs(rng, .86, 6, 'old oak')
    for p in tips:
        for d in (0., -.022):
            spur(mesh, p+[rng.normal(0., .004), d+.02, .004], rng)
    return mesh


def ironware(rng):
    """Bits, spurs and buckles laid on a cloth for a buyer."""
    mesh = Mesh()
    s, t = np.meshgrid(np.linspace(-1., 1., 17), np.linspace(-1., 1., 11), indexing='ij')
    w = rng.uniform(0., 6., 3)
    q = np.stack([.24*s+.008*np.sin(4.*t+w[0]), .165*t+.006*np.sin(5.*s+w[1]), .003+.002*np.sin(8.*s+5.*t+w[2])], -1)
    wares.cloth(mesh, q, wares.aged(s.shape, wares.DYES[int(rng.integers(len(wares.DYES)))], rng), 'wool', .003)
    for x, y in ((-.15, .05), (-.15, -.08), (.0, .06)):
        spur(mesh, [x+rng.normal(0., .01), y, .010], rng, False)
    one = Mesh()
    bit(one, [0., 0., 0.], rng, rng.random() < .5)
    v, _ = one.arrays()
    v[:, [1, 2]], v[:, [4, 5]] = v[:, [2, 1]], v[:, [5, 4]]
    lying(mesh, wares.righted(one), [.14, .13, .012], rng.normal(0., .3))
    for k in range(7):
        x, y = .02+.05*(k % 4)+rng.normal(0., .006), -.09-.035*(k//4)
        ring(mesh, [x, y, .009], rng.uniform(.010, .015), .0026, (LATTEN if k % 3 else STEEL)*rng.uniform(.7, 1.), made.X, made.Y, around=9)
    return mesh


def hammer(mesh, at, turn, rng, long=.27, head=.038):
    one = Mesh()
    leg(one, [-.5*long, 0., .014], [.5*long, 0., .017], .0105, made.WOODS['ash'], rng, swell=.1, tip=.85)
    kit.boxes(one, [[.5*long-.012, 0., .017]], [.0135, head, .0135], np.array(IRON)*1.6, rng, bevel=.003, kind='iron', rough=.45)
    lying(mesh, one, at, turn)


def anvil(rng):
    """A small anvil let into a block, a half-made spur on it, hammer and tongs,
    and scale from the iron round its foot."""
    mesh = Mesh()
    high = .56
    kit.turned(mesh, [0., 0., 0.], [(.225, 0.), (.210, .08), (.205, high-.012), (.195, high)], [.125, .096, .068], 'bark', 24, .9, wobble=.03)
    kit.turned(mesh, [0., 0., high], [(.195, 0.), (0., 0.)], [.20, .145, .090], 'endgrain', 24)
    tone = np.array(IRON)*1.35
    kit.boxes(mesh, [[0., 0., high+.020], [0., 0., high+.060], [0., 0., high+.112]], np.array([[.062, .045, .020], [.036, .030, .030], [.098, .034, .026]]),
              tone, rng, bevel=.004, kind='iron', rough=.42)
    s = np.linspace(0., 1., 6)
    tube(mesh, np.stack([.092+.095*s, 0*s, high+.118+.010*s], 1), .031*(1.-s)**.7+.003, tone, 'iron', 10, .42, squash=.8)
    spur(mesh, [-.02, .0, high+.141], rng, False)
    hammer(mesh, [-.10, -.115, high+.001], rng.uniform(-.4, .4), rng)
    lying(mesh, wares.tongs(rng, .40), [.03, .135, high+.002], rng.uniform(2.9, 3.3))
    k = 130
    a, r = rng.uniform(0., 6.28, k), .22+abs(rng.normal(0., .15, k))
    p = np.stack([r*np.cos(a), r*np.sin(a), np.full(k, .002)], 1)
    wares.chaff(mesh, p, rng.uniform(.003, .008, k), np.tile([.045, .042, .042], (k, 1)), rng)
    return mesh


def rack(rng):
    """Hammers, punches, files and pincers stuck behind a strap on a board."""
    mesh = Mesh()
    board(mesh, [-.40, -.010, 0.], [.40, -.010, 0.], .10, .020, made.wood('old oak', rng), rng, up=[0., -1., 0.])
    x = np.linspace(-.36, .36, 9)
    s = np.linspace(-.385, .385, 37)
    y = -.024-.014*np.exp(-(((s[:, None]-x)/.020)**2)).sum(1)
    kit.beams(mesh, np.stack([s[:-1], y[:-1], 0*s[1:]], 1), np.stack([s[1:], y[1:], 0*s[1:]], 1), .030, .003, HIDES[2], rng, up=[0., -1., 0.], cuts=1,
              edge=.0008, wander=0., kind='hide', rough=.6)
    for i, q in enumerate(x):
        at = np.array([q, -.029, 0.])
        what = i % 4 if rng.random() < .75 else int(rng.integers(4))
        wood_ = made.wood('ash', rng)
        if what == 0:
            long = rng.uniform(.17, .25)
            leg(mesh, at-UP*long, at+UP*.06, .0095, wood_, rng, swell=.1, tip=.9, around=8)
            kit.boxes(mesh, [at+UP*.062], [rng.uniform(.026, .044), .012, .0125], np.array(IRON)*1.5, rng, bevel=.003, kind='iron', rough=.45)
        elif what == 1:
            leg(mesh, at+UP*.015, at+UP*.10, .0095, wood_, rng, swell=.4, tip=.8, around=8)
            kit.boxes(mesh, [at-UP*.07], [rng.uniform(.006, .012), .003, .085], np.array(IRON)*1.9, rng, bevel=.001, kind='iron', rough=.7)
        elif what == 2:
            kit.rods(mesh, [at-UP*rng.uniform(.06, .10)], [at+UP*.055], .0052, np.array(IRON)*1.7, 'iron', 8, .45, tip=1.25)
        else:
            for d in (-1., 1.):
                p = at+np.array([[d*.004, 0., .075], [d*.016, 0., .052], [-d*.002, 0., .026], [-d*.013, 0., -.05], [-d*.011, 0., -.145]])
                tube(mesh, p, [.0045, .0058, .0062, .0045, .0038], np.array(IRON)*1.5, 'iron', 6, .5)
    return mesh


# girdler

def strip(mesh, path, out, wide, tone, rng, thick=.0028):
    """A strap of leather along a line, its face to the side out."""
    p = np.asarray(path, float)
    kit.beams(mesh, p[:-1], p[1:], wide, thick, tone, rng, up=out, cuts=1, edge=.0007, wander=0., kind='hide', rough=.55)


def girdle(mesh, top, rng, long, done=1.):
    """A girdle hung by its buckle, set with bars or roundels of latten or tin
    as far as the work has gone."""
    top = np.asarray(top, float)
    tone, wide = HIDES[int(rng.integers(len(HIDES)))]*rng.uniform(.8, 1.2), rng.uniform(.017, .027)
    metal = (LATTEN if rng.random() < .6 else wares.PEWTER*1.3)*rng.uniform(.8, 1.1)
    s = np.linspace(0., 1., 13)
    w = rng.uniform(0., 6., 2)
    p = top+np.stack([.010*np.sin(3.*s+w[0])*s, -.004-.012*s*np.sin(4.*s+w[1])**2, -.03-long*s], 1)
    strip(mesh, p, [0., -1., 0.], wide, tone, rng)
    ring(mesh, top-UP*.016, .5*wide+.005, .0028, metal, made.X, UP, 'latten', .35, 13)
    kit.rods(mesh, [top+[0., -.002, -.030]], [top+[0., -.003, .002]], .0016, metal, 'latten', 5, .35)
    pitch, bars = rng.uniform(.028, .044), rng.random() < .5
    z = np.arange(.07, long*done-.03, pitch)
    if len(z):
        q = np.stack([np.interp(z, long*s, p[:, c]) for c in range(3)], 1)+[0., -.0030, 0.]
        if bars:
            kit.boxes(mesh, q, np.tile([.44*wide, .0016, .0026], (len(q), 1)), metal, rng, bevel=.0008, kind='latten', rough=.35)
        else:
            kit.rods(mesh, q+[0., .001, 0.], q-[0., .0022, 0.], .27*wide, metal, 'latten', 8, .35, tip=.55)
    if done == 1.:
        kit.boxes(mesh, [p[-1]+[0., -.001, .010]], [.5*wide+.001, .0032, .024], metal, rng, bevel=.0012, kind='latten', rough=.35)


def girdles(rng):
    """A rail of girdles, long and short."""
    mesh, tips = made.pegs(rng, .80, 6, 'oak')
    for p in tips:
        girdle(mesh, p+[0., 0., -.004], rng, rng.uniform(.62, 1.02))
    return mesh


def coil(rng):
    """A girdle rolled up on its edge, buckle outwards."""
    mesh = Mesh()
    tone, wide = HIDES[int(rng.integers(len(HIDES)))]*rng.uniform(.8, 1.2), rng.uniform(.018, .028)
    metal = (LATTEN if rng.random() < .6 else wares.PEWTER*1.3)*rng.uniform(.8, 1.1)
    a = np.linspace(0., 2*np.pi*rng.uniform(3.2, 4.6), 80)
    r = .014+.0043*a/(2*np.pi)*1.6
    p = np.stack([r*np.cos(a), r*np.sin(a), np.full(80, .5*wide+.0005)], 1)
    end = p[-1]+unit(p[-1]-p[-2])*np.linspace(.01, .07, 5)[:, None]
    p = np.concatenate([p, end])
    out = unit(p*[1., 1., 0.])
    kit.beams(mesh, p[:-1], p[1:], wide, .0026, tone, rng, up=out[:-1], cuts=1, edge=.0006, wander=0., kind='hide', rough=.55)
    k = np.arange(52, len(a), 4)
    kit.rods(mesh, p[k]+out[k]*.001, p[k]+out[k]*.0034, .24*wide, metal, 'latten', 7, .35, tip=.6)
    way = unit(end[-1]-end[0])
    ring(mesh, end[-1]+way*.012, .5*wide+.004, .0026, metal, way, UP, 'latten', .35, 11)
    return mesh


def studding(rng):
    """A strap stretched on a board, half of its bars riveted on, with the
    punch, the hammer and a dish of bars."""
    mesh = Mesh()
    board(mesh, [-.36, .03, .014], [.36, .03, .014], .13, .026, made.wood('scrubbed', rng), rng)
    strip(mesh, np.stack([np.linspace(-.40, .42, 9), np.full(9, .03), np.interp(np.linspace(0., 1., 9), [0., .06, .94, 1.], [.014, .0295, .0295, .012])], 1),
          UP, .024, HIDES[4], rng)
    x = np.arange(-.32, .06, .030)
    kit.boxes(mesh, np.stack([x, np.full(len(x), .03), np.full(len(x), .0325)], 1), np.tile([.0026, .0105, .0016], (len(x), 1)), LATTEN, rng,
              bevel=.0008, kind='latten', rough=.35)
    hammer(mesh, [.12, -.11, .001], rng.uniform(-.3, .5), rng, .22, .028)
    kit.rods(mesh, [[.085, .055, .030]], [[.17, .085, .034]], .0050, np.array(IRON)*1.8, 'iron', 8, .4, tip=1.2)
    lying(mesh, wares.dish(rng, .070, LATTEN*.5), [-.18, -.13, .0])
    p = np.stack([rng.normal(-.18, .026, 40), rng.normal(-.13, .026, 40), rng.uniform(.012, .018, 40)], 1)
    kit.boxes(mesh, p, np.tile([.0026, .0100, .0015], (40, 1)), LATTEN, rng, axes=np.stack([kit.heading([np.cos(a), np.sin(a)]) for a in rng.uniform(0., 6.3, 40)]),
              bevel=.0006, kind='latten', rough=.35)
    return mesh


# chandler

def hung(mesh, at, rng, many=13, thick=.0095, long=.27):
    """Candles by their wicks on a rod along x."""
    at = np.asarray(at, float)
    half = .024*many
    kit.rods(mesh, [at-[half+.05, 0., 0.]], [at+[half+.05, 0., 0.]], .0085, made.WOODS['ash'], 'timber', 7)
    x = at[0]+(np.arange(many)-.5*(many-1))*.046+rng.normal(0., .0035, many)
    top = np.stack([x, at[1]+rng.normal(0., .002, many), np.full(many, at[2]-.008)], 1)
    kit.rods(mesh, top, top-UP*.032, .0013, [.52, .47, .36], 'cord', 4)
    kit.rods(mesh, top-UP*.032, top-UP*(long*rng.uniform(.95, 1.05, (many, 1))), thick, kit.paint(TALLOW, rng, many, .05, .02), 'plain', 9, .42, tip=1.14)


def rod(rng, thick=.0095):
    mesh = Mesh()
    hung(mesh, [0., 0., 0.], rng, 12, thick)
    return mesh


def drying(rng):
    """The frame on which candles harden between two dippings."""
    mesh = Mesh()
    tone = made.wood('grey', rng)
    for s in (-1., 1.):
        board(mesh, [s*.36, 0., 0.], [s*.36, 0., 1.34], .055, .035, tone, rng, up=[s, 0., 0.], worn=.2)
        board(mesh, [s*.36, -.22, .02], [s*.36, .22, .02], .06, .04, tone*.9, rng, worn=.2)
        for z in (.62, .98, 1.32):
            kit.rods(mesh, [[s*.36, -.07, z-.012]], [[s*.36, .07, z-.012]], .008, tone, 'timber', 7)
    board(mesh, [-.36, 0., .30], [.36, 0., .30], .05, .03, tone, rng, up=[0., -1., 0.], worn=.2)
    for z, y, thick in ((.62, -.05, .0045), (.62, .05, .0045), (.98, -.05, .0070), (.98, .05, .0070), (1.32, 0., .0098)):
        hung(mesh, [0., y, z], rng, 12, thick, .26)
    return mesh


def vat(rng):
    """The tub of melted tallow with a rod of thin candles that has just been
    dipped, and drips down the staves."""
    mesh = made.tub(rng, .52, .25, .27, tone='grey', ears=False)
    level = .45
    kit.turned(mesh, [0., 0., level], [(.262, 0.), (.255, .003), (0., .001)], TALLOW*.98, 'plain', 26, .22)
    kit.rods(mesh, [[-.33, .02, .535]], [[.33, .05, .535]], .0085, made.WOODS['ash'], 'timber', 7)
    x = np.linspace(-.19, .19, 9)
    top = np.stack([x, .035+.045*x, np.full(9, .527)], 1)
    kit.rods(mesh, top, top-UP*.024, .0013, [.52, .47, .36], 'cord', 4)
    kit.rods(mesh, top-UP*.024, top-UP*.08, .0052, TALLOW, 'plain', 8, .3)
    for a in rng.uniform(0., 6.28, 9):
        r = .283
        p = np.array([[r*np.cos(a), r*np.sin(a), .52], [(r-.004)*np.cos(a), (r-.004)*np.sin(a), .52-rng.uniform(.08, .26)]])
        tube(mesh, [p[0], .5*(p[0]+p[1]), p[1]], [.009, .006, .008], TALLOW, 'plain', 7, .35, squash=.6)
    return mesh


def candles(rng):
    """A bundle of candles, wicks forward, tied for sale by the pound."""
    mesh = Mesh()
    p = [(x, r) for r in range(3) for x in np.arange(5-r)-.5*(4-r)]
    o = np.array([[.0205*x, .125, .0105+.0178*r] for x, r in p])
    n = len(o)
    o[:, 1] += rng.normal(0., .004, n)
    tone = kit.paint(TALLOW, rng, n, .05, .02)
    kit.rods(mesh, o, o-[[0., .25, 0.]], .0100, tone, 'plain', 9, .42, tip=.90)
    kit.rods(mesh, o-[[0., .25, 0.]], o-[[0., .278, 0.]], .0013, [.50, .45, .35], 'cord', 4)
    for y in (-.05, .06):
        half = np.array([[0., .0015], [.044, .0015], [.0525, .009], [.049, .020], [.034, .050], [.026, .0580], [0., .0582]])
        q = np.concatenate([half, half[-2::-1]*[-1., 1.]])
        tube(mesh, np.stack([q[:, 0], np.full(len(q), y), q[:, 1]], 1), .0018, [.38, .31, .19], 'cord', 5, caps=False)
    return mesh


def cord(rng):
    """Cord for wicks in a coil."""
    mesh = Mesh()
    a = np.linspace(0., 2*np.pi*6, 6*16)
    r = .078+.007*np.sin(a*.37)+rng.normal(0., .001, len(a))
    q = np.stack([r*np.cos(a), r*np.sin(a), .010+.0062*a/(2*np.pi)], 1)
    kit.rods(mesh, q[:-1], q[1:], .0056, kit.paint([.44, .38, .26], rng, 1, .12, .03), 'cord', 5)
    return mesh


def wax(rng):
    """A cake of beeswax as it came out of the pan, a piece broken off it."""
    mesh = Mesh()
    r = rng.uniform(.095, .12)
    tone = kit.paint(WAX, rng, 1, .12, .04)[0]
    line = [(0., 0.), (r*.84, 0.), (r*.98, .045), (r, .058), (r*.95, .064), (0., .062)]
    kit.turned(mesh, [0., 0., 0.], line, tone, 'plain', 26, .38, soft=True, wobble=.01)
    kit.turned(mesh, [r+.06, -.03, 0.], [(0., 0.), (.040, .004), (.046, .026), (.030, .044), (0., .046)], tone*1.08, 'plain', 6, .45)
    return mesh


# potter and turner

def jug(rng, size, ware=None):
    return single(street.pot, size, rng, 'jug', ware)


def crock(rng, size, kind, ware):
    return single(street.pot, size, rng, kind, ware)


def crate(rng):
    """A hamper of straw from which jugs are being unpacked."""
    mesh = street.basket(rng, .44, .29)
    market.straw(mesh, np.array([0., 0., .39]), rng, .27, 150)
    for x, y, kind in ((-.12, .06, 'jug'), (.10, .09, 'jar'), (.05, -.12, 'jug')):
        street.pot(mesh, np.array([x, y, .33]), rng.uniform(.075, .095), rng, kind)
    market.straw(mesh, np.array([-.34, -.16, .02]), rng, .22, 70)
    street.pot(mesh, np.array([-.42, -.10, 0.]), .09, rng, 'jug')
    return mesh


def bowls(rng, many=5, size=.10, tall=.62, over=False):
    """Bowls of one turning, set into each other as they came. over is with
    the feet up."""
    mesh, at = Mesh(), np.zeros(3)
    size, lean = size*rng.uniform(.92, 1.08), np.zeros(2)
    for k in range(many):
        one, r = Mesh(), size*rng.uniform(.93, 1.05)
        market.bowl(one, np.zeros(3), rng, r, tall*rng.uniform(.9, 1.1))
        v, _ = one.arrays()
        if over:
            v[:, 2] = v[:, 2].max()-v[:, 2]
            v[:, 5] *= -1.
        lean += rng.normal(0., .035, 2)*(k > 0)
        v[:, 2] += v[:, 0]*lean[0]+v[:, 1]*lean[1]
        one = wares.righted(one)
        mesh.join(one.placed(at, (1., 0.)))
        at = at+[rng.normal(0., .004), rng.normal(0., .004), size*rng.uniform(.17, .26)*tall/.62]
    return mesh


def ladles(rng):
    """Spoons and ladles of birch in a bunch, bowls down."""
    mesh = Mesh()
    for k in range(9):
        a = rng.uniform(0., 6.28)
        long, tone = rng.uniform(.24, .36), made.wood('ash', rng)
        end = np.array([.055*np.cos(a), -.06+.035*np.sin(a), -long])
        leg(mesh, [0.+.01*np.cos(a), -.06+.008*np.sin(a), -.02], end, .0052, tone, rng, swell=.05, tip=1.1, around=7)
        r = rng.uniform(.020, .031)
        kit.turned(mesh, end-UP*r*1.1, [(0., 0.), (.62*r, .12*r), (.95*r, .55*r), (.92*r, 1.2*r), (.55*r, 1.8*r), (0., 1.95*r)], tone*.95, 'timber', 10, .6, soft=True)
    kit.rods(mesh, [[0., -.06, -.035]], [[0., -.03, .0]], .0022, [.33, .27, .17], 'cord', 5)
    ring(mesh, [0., -.06, -.045], .015, .003, [.33, .27, .17], made.X, made.Y, 'cord', .9)
    return mesh


def shavings(mesh, at, rng, wide, many):
    """Long curls of green wood under a lathe."""
    for _ in range(many):
        a, far = rng.uniform(0., 6.28), wide*np.sqrt(rng.random())
        o = np.asarray(at, float)+[far*np.cos(a), far*np.sin(a), max(0., .05*(1.-far/wide)*rng.random())]
        t = np.linspace(0., rng.uniform(7., 15.), 13)
        r, way = rng.uniform(.008, .018), rng.uniform(0., 6.28)
        run = t/t[-1]*rng.uniform(.05, .13)
        p = np.stack([run, r*np.cos(t), r+r*np.sin(t)], 1)
        c, s = np.cos(way), np.sin(way)
        p = o+np.stack([p[:, 0]*c-p[:, 1]*s, p[:, 0]*s+p[:, 1]*c, p[:, 2]], 1)
        w = rng.uniform(.004, .008)
        q = np.stack([p-[w*c, w*s, 0.], p+[w*c, w*s, 0.]], 1)
        n = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)[:, :]))
        mesh.add(q, n, np.stack([np.tile(t[:, None]*r, (1, 2)), np.tile([0., 2.*w], (13, 1))], -1),
                 np.broadcast_to(FELL*rng.uniform(.8, 1.25), q.shape), 'timber', made.grid(13, 2), .8)


def lathe(rng):
    """A pole lathe: a bed of two beams, the bowl between its points half
    turned, the cord round the block down to the treadle and up to the pole."""
    mesh = Mesh()
    tone = made.wood('grey', rng)
    high, half = .86, .62
    for y in (-.075, .075):
        board(mesh, [-half, y, high-.05], [half, y, high-.05], .085, .10, tone, rng, worn=.4)
    for s in (-1., 1.):
        for y in (-1., 1.):
            leg(mesh, [s*(half-.02), y*.26, 0.], [s*(half-.12), y*.07, high-.06], .031, tone*.9, rng)
        kit.boxes(mesh, [[s*.21, 0., high+.10]], [.040, .058, .16], tone, rng, bevel=.005, kind='timber', lay=2)
        kit.rods(mesh, [[s*.17, 0., high+.185]], [[s*.125, 0., high+.185]], .009, IRON, 'iron', 8, .4, tip=.2)
    axis = high+.185
    # the block it is driven by, and the bowl on its other end
    line = np.array([(0., -.115), (.036, -.112), (.034, -.02), (.05, .0), (.088, .012), (.108, .05), (.112, .088), (.104, .092), (.06, .092), (.045, .06), (0., .055)])
    one = Mesh()
    kit.turned(one, [0., 0., 0.], line[:, [0, 1]], FELL, 'timber', 24, .7, soft=True)
    v, _ = one.arrays()
    v[:, [0, 2]], v[:, [3, 5]] = v[:, [2, 0]], v[:, [5, 3]]
    lying(mesh, wares.righted(one), [0., 0., axis])
    kit.rods(mesh, [[-.24, -.15, high+.13]], [[.24, -.15, high+.13]], .014, tone, 'timber', 8)
    for s in (-1., 1.):
        kit.rods(mesh, [[s*.21, -.05, high+.13]], [[s*.21, -.16, high+.13]], .011, tone, 'timber', 7)
    leg(mesh, [.13, -.52, high+.08], [.07, -.14, high+.152], .013, made.WOODS['ash'], rng, swell=.1, tip=.8)
    tube(mesh, [[.07, -.14, high+.152], [.062, -.09, high+.162], [.075, -.075, high+.168]], [.005, .004, .002], STEEL, 'iron', 6, .35)
    # cord, treadle and pole
    a = np.linspace(0., 4*np.pi, 25)
    wind = np.stack([-.065+.0011*a, .038*np.cos(a), axis+.038*np.sin(a)], 1)
    cord_ = np.concatenate([[[-.07, .04, .07]], wind, [[-.05, .04, 2.12]]])
    tube(mesh, cord_, .0035, [.36, .29, .18], 'cord', 5)
    board(mesh, [-.07, .46, .015], [-.07, -.34, .085], .085, .022, tone, rng, worn=.5)
    leg(mesh, [-.05, .95, 2.20], [-.05, .03, 2.12], .021, made.WOODS['ash'], rng, swell=.0, tip=.6)
    shavings(mesh, [0., -.18, .002], rng, .42, 60)
    return mesh


def roughouts(rng):
    """Blocks and half-turned bowls of green wood waiting on each other."""
    mesh = Mesh()
    for x, y, z, r in ((-.13, 0., 0., .12), (.12, .03, 0., .115), (-.01, .01, .095, .11), (.0, -.20, 0., .10)):
        line = [(0., 0.), (.62*r, .0), (.70*r, .10*r), (.98*r, .52*r), (r, .80*r), (.95*r, .84*r), (0., .84*r)]
        kit.turned(mesh, [x, y, z], line, FELL*rng.uniform(.8, 1.1), 'timber', 14, .85, rng.uniform(0., 6.), wobble=.05)
    return mesh


# cutler

def blade(mesh, at, long, rng, haft=2):
    """A knife that hangs point down behind a strap at its bolster. haft is how
    many of the two plates of its handle are on."""
    at = np.asarray(at, float)
    wide = .010+.055*long
    q = np.array([[-.45, 0.], [-.5, -.72], [.05, -1.], [.5, -.80], [.5, 0.]])*[wide, long]
    p = at+np.stack([q[:, 0], np.zeros(5), q[:, 1]], 1)
    kit.flat(mesh, p, STEEL, 'plain', .22)
    kit.flat(mesh, p[::-1]+[0., .0022, 0.], STEEL, 'plain', .22)
    tone = np.array([[.10, .06, .035], [.42, .37, .27], [.20, .13, .07], [.055, .045, .040]])[int(rng.integers(4))]
    end = .36*long+.04
    for s in (-1., 1.)[:haft]:
        kit.boxes(mesh, [at+[0., s*.0045, .5*end+.003]], [.42*wide, .0038, .5*end], tone, rng, bevel=.0022, kind='plain', rough=.4)
    kit.boxes(mesh, [at+[0., 0., .003]], [.50*wide, .0085, .004], LATTEN*.8, rng, bevel=.001, kind='latten', rough=.35)


def knives(rng):
    """Knives behind a strap on a board, from the smallest to the longest."""
    mesh = Mesh()
    board(mesh, [-.36, -.010, 0.], [.36, -.010, 0.], .12, .020, made.wood('old oak', rng), rng, up=[0., -1., 0.])
    kit.beams(mesh, [[-.345, -.036, 0.]], [[.345, -.036, 0.]], .030, .0025, HIDES[2], rng, up=[0., -1., 0.], cuts=2, edge=.0006, wander=.001, kind='hide')
    for x, long in zip(np.linspace(-.31, .31, 9), np.linspace(.09, .24, 9)+rng.normal(0., .008, 9)):
        blade(mesh, [x, -.0285, .012], long, rng)
    return mesh


def sheaths(rng):
    """Sheaths of leather in a bunch on a thong."""
    mesh = Mesh()
    for k in range(5):
        long, tone = rng.uniform(.15, .26), HIDES[int(rng.integers(len(HIDES)))]*.9
        x, y, z = .030*(k-2.), -.035-.012*(k % 2), -.12-.03*rng.random()
        s = np.linspace(0., 1., 5)
        tube(mesh, np.stack([x+.01*(k-2.)*s, y+0*s, z-long*s], 1), .017*(1.-.7*s**1.6), tone, 'hide', 9, .5, squash=.35, rng=rng)
        kit.rods(mesh, [[x, y, z]], [[0., -.03, 0.]], .0017, HIDES[2], 'cord', 4)
    return mesh


def cutlery(rng):
    """Knives in a row on a dark cloth, and one in its sheath."""
    mesh = Mesh()
    s, t = np.meshgrid(np.linspace(-1., 1., 15), np.linspace(-1., 1., 11), indexing='ij')
    q = np.stack([.23*s, .155*t, .003+.002*np.sin(7.*s+4.*t+rng.uniform(0., 6.))], -1)
    wares.cloth(mesh, q, wares.aged(s.shape, [[.11, .035, .028], [.045, .055, .075], [.06, .07, .04]][int(rng.integers(3))], rng), 'wool', .003)
    for i, x in enumerate(np.linspace(-.17, .17, 6)):
        if rng.random() < .14:
            continue
        lying(mesh, wares.knife(rng, rng.uniform(.16, .27)), [x, rng.normal(.0, .008), .0055], .5*np.pi+rng.normal(0., .05))
    return mesh


def whetstone(rng):
    """The wheel of sandstone in its trough, with a crank."""
    mesh = Mesh()
    tone, r, z = made.wood('grey', rng), rng.uniform(.21, .25), .66
    for y in (-.075, .075):
        board(mesh, [-.38, y, z-.03], [.38, y, z-.03], .05, .075, tone, rng, up=[0., np.sign(y), 0.], worn=.3)
    for s in (-1., 1.):
        for y in (-1., 1.):
            leg(mesh, [s*.36, y*.19, 0.], [s*.30, y*.075, z-.04], .021, tone*.9, rng)
        kit.boxes(mesh, [[s*.36, 0., z-.03]], [.022, .072, .034], tone, rng, bevel=.004, kind='timber', lay=1)
    one = Mesh()
    kit.turned(one, [0., 0., -.034], [(0., 0.), (r-.006, 0.), (r, .006), (r-.004, .034), (r, .062), (r-.006, .068), (0., .068)], [.33, .285, .215], 'limestone', 32, .8)
    mesh.join(upright(one).placed([0., 0., z+.012], (1., 0.)))
    kit.rods(mesh, [[0., -.15, z+.012]], [[0., .11, z+.012]], .010, IRON, 'iron', 8, .4)
    kit.rods(mesh, [[0., -.15, z+.012]], [[.10, -.15, z-.09]], .008, IRON, 'iron', 7, .4)
    leg(mesh, [.10, -.15, z-.09], [.10, -.25, z-.09], .012, made.WOODS['ash'], rng, swell=.3)
    board(mesh, [-.27, 0., z-.25], [.27, 0., z-.25], .13, .02, tone*.7, rng, worn=0.)
    stain(mesh, [0., -.05, .001], .25, [.085, .068, .048], rng, .5)
    return mesh


def hafting(rng):
    """A blade with one plate of its handle on, the other beside it, rivets, a
    hammer and the tip of a horn."""
    mesh = Mesh()
    one = Mesh()
    blade(one, [0., 0., 0.], .20, rng, 1)
    v, _ = one.arrays()
    v[:, [1, 2]], v[:, [4, 5]] = v[:, [2, 1]], v[:, [5, 4]]
    lying(mesh, wares.righted(one), [-.08, .05, .012], .9)
    kit.boxes(mesh, [[-.16, -.06, .005]], [.052, .009, .0038], [.42, .37, .27], rng, axes=np.stack([kit.heading([.9, .4])]), bevel=.002, kind='plain', rough=.4)
    hammer(mesh, [.14, -.08, .001], rng.uniform(-.4, .4), rng, .21, .026)
    s = np.linspace(0., 1., 9)
    tube(mesh, np.stack([.05+.20*s, .12+.05*np.sin(2.4*s), .026-.015*s], 1), .026*(1.-s)**.8+.002, [.16, .12, .085], 'plain', 10, .35, rng=rng)
    p = np.stack([rng.normal(-.02, .03, 14), rng.normal(-.05, .02, 14), np.full(14, .002)], 1)
    way = rng.uniform(0., 6.3, 14)
    kit.rods(mesh, p, p+.012*np.stack([np.cos(way), np.sin(way), 0*way], 1), .0015, LATTEN, 'latten', 5, .35)
    kit.boxes(mesh, [[.02, -.13, .012]], [.075, .022, .012], [.24, .22, .185], rng, bevel=.004, kind='chalk', rough=.7)
    return mesh


# for every shop

def bench(rng, long=1.4, deep=.50, high=.86):
    """A thick work bench of two planks on staked legs, cut and stained."""
    mesh = Mesh()
    tone = made.wood(('scrubbed', 'elm', 'grey')[int(rng.integers(3))], rng)
    for s in (-1., 1.):
        board(mesh, [-.5*long, s*.25*deep, high-.027], [.5*long+rng.normal(0., .01), s*.25*deep, high-.027], .5*deep-.004, .054,
              tone*rng.uniform(.92, 1.08), rng, worn=.6, soiled=.5)
        for x in (-1., 1.):
            leg(mesh, [x*(.5*long-.09), s*(.5*deep-.02), 0.], [x*(.5*long-.17), s*(.5*deep-.10), high-.05], .030, tone*.9, rng)
        board(mesh, [s*(.5*long-.125), -.5*deep+.08, .30], [s*(.5*long-.125), .5*deep-.08, .30], .05, .026, tone*.85, rng, up=[s, 0., 0.], worn=.1)
    return mesh


def reel(rng):
    """Tallies on a nail, and a chalked count beside them."""
    mesh = Mesh()
    lying(mesh, wares.tallies(rng, int(rng.integers(4, 8))), [0., -.02, 0.])
    return mesh


def offcuts(rng, tones, wide=.75, many=70, size=(.008, .035), kind='hide'):
    """What falls under a bench and is swept out on Saturday."""
    mesh = Mesh()
    a, far = rng.uniform(0., 6.28, many), wide*np.sqrt(rng.random(many))
    for x, y, s in zip(far*np.cos(a), .6*far*np.sin(a), rng.uniform(*size, many)):
        q = np.sort(rng.uniform(0., 2*np.pi, 5))
        p = np.stack([x+s*np.cos(q)*rng.uniform(.4, 1.), y+s*np.sin(q), .002+rng.uniform(0., .3*s, 5)], 1)
        kit.flat(mesh, p, np.asarray(tones[int(rng.integers(len(tones)))])*rng.uniform(.75, 1.2), kind)
    return mesh
