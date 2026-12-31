"""What twenty archers have with them in a village that is not theirs: straw along a
wall and blankets on it, packs, bows in their bags, a fire between stones, and the
cloth on four poles under which a clerk pays them. All lengths are in metres."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/q) for q in ('highlands', 'city', 'way')]
import drape  # noqa: E402
import furniture as made  # noqa: E402
import kit  # noqa: E402
import tackle  # noqa: E402
import underwood  # noqa: E402
import wares  # noqa: E402
from adobe import GREY  # noqa: E402
from kit import UP, Mesh, unit  # noqa: E402
from quick import noise  # noqa: E402
from weather import smooth  # noqa: E402

CORD = np.array([.36, .30, .19])
CANVAS = np.array([.58, .51, .385])
IRON = np.array([.060, .053, .048])


def soft(x, y, size, seed):
    return noise(np.stack([x, y, 0.*x], -1).reshape(-1, 3)+seed, size).reshape(np.shape(x))


def bed(rng, dye, state='slept', long=1.86, wide=.80):
    """Straw that somebody threw down by the wall, with his blanket on it. The head is
    towards negative x and the wall at positive y."""
    mesh, seed = Mesh(), rng.uniform(0., 90., 3)

    def level(x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        u, v = 2.*x/long, 2.*y/wide
        out = (abs(u)**3.2+abs(v)**2.6)**.35*(1.+.34*(soft(x, y, .42, seed)-.5))
        z = .185*np.sqrt(np.clip(1.-out**1.9, 0., 1.))*(1.+.46*(soft(x, y, .27, seed+9.)-.5))-.07*smooth((out-.90)/.25)
        return z-.030*np.exp(-(u/.62)**2-(v/.46)**2)*(z > .06)+.020*(soft(x, y, .05, seed)-.5)*(z > .02)
    n, m = 62, 36
    u, v = np.linspace(-1.12, 1.12, n), np.linspace(-1.2, 1.2, m)
    x, y = np.meshgrid(.5*long*u, .5*wide*v, indexing='ij')
    q = np.stack([x, y, level(x, y)-.004], -1)
    tone = np.array([.62, .485, .225])*np.exp(1.0*(soft(x, y, .07, seed)-.5))[..., None]
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    mesh.add(q, normal, np.stack([x, y], -1)*1.4, tone, 'straw', made.grid(n, m), .85)
    k = 1700
    a, r = rng.uniform(0., 2.*np.pi, k), rng.uniform(.30, 1.42, k)
    p = np.stack([.5*long*r*np.cos(a), .5*wide*r*np.sin(a)], 1)
    wares.rushes(mesh, p, rng, lambda x, y: np.maximum(level(x, y), 0.), long=(.10, .36))

    def cover(x, y, lift, tone, thick, wave, way):
        fold = wave*wares.folds(x, y, rng, .17, way, bare=.3)+.4*wave*wares.folds(x, y, rng, .08, way+.5, 3., .3)
        q = np.stack([x, y, np.maximum(level(x, y), 0.)+lift+fold], -1)
        wares.cloth(mesh, q, wares.aged(x.shape, tone, rng, q, .24), 'wool', thick, back=3)
    if state == 'slept':
        s, t = np.meshgrid(np.linspace(0., 1., 80), np.linspace(0., 1., 50), indexing='ij')
        x = .5*long*(-.30+1.28*s+.10*np.sin(4.*t+seed[2]))
        y = .5*wide*(-.30+.42*smooth((.35-s)/.35)-.45*smooth((s-.55)/.4)+t*(1.18-.34*smooth((.35-s)/.35)+.40*smooth((s-.55)/.4))+.06*np.sin(7.*s+seed[1]))
        w = np.stack([x, 1.7*y, 0.*x], -1).reshape(-1, 3)+seed
        heap = (.10*noise(w, .16)+.06*abs(noise(w, .07)-.5)).reshape(x.shape)*np.sin(np.pi*np.clip(t*1.02, 0., 1.))**.6*np.sin(np.pi*np.clip(.03+.95*s, 0., 1.))**.4
        q = np.stack([x, y, np.maximum(level(x, y), 0.)+.014+heap], -1)
        wares.cloth(mesh, q, wares.aged(x.shape, dye, rng, q, .24), 'wool', .006, back=3)
    elif state == 'spread':
        # it lies over the straw as he will crawl under it
        s, t = np.meshgrid(np.linspace(-.72, .97, 92), np.linspace(-1.18, 1.10, 54), indexing='ij')
        cover(.5*long*(s+.02*np.sin(3.*t+seed[0])), .5*wide*(t+.05*np.sin(4.*s+seed[1])), .012, dye, .006, .030, 1.25)
    # what he has lays under his head
    if state != 'bare':
        wares.pillow(mesh, [-.42*long, .02, .185], [.105, .16, .055], kit.paint([.20, .150, .095], rng, 1, .22, .05)[0], rng, kind='linen')
    return mesh


def rolled(rng, dye):
    """A blanket rolled up and tied for the road, along x."""
    mesh = Mesh()
    t = np.linspace(-1., 1., 25)
    seed = rng.uniform(0., 90., 3)
    r = .078*(1.+.10*(noise(np.stack([t, 0*t, 0*t], 1)+seed, .3)-.5))*np.interp(abs(t), [0., .40, .46, .52, .96, 1.], [1., .98, .86, .98, 1.04, .94])
    made.tube(mesh, np.stack([.34*t, .014*np.sin(2.*t), 0*t+.066], 1), r, dye, 'wool', 22, .95, squash=.86)
    for q in (-.46, .46):
        ring = np.linspace(0., 2*np.pi, 17)
        made.tube(mesh, np.stack([0*ring+.34*q, .072*np.cos(ring)+.014*np.sin(2.*q), .066+.062*np.sin(ring)], 1), .0045, CORD, 'cord', 6, caps=False)
    for end in (-1., 1.):
        a = np.linspace(0., 8.*np.pi, 70)
        made.tube(mesh, np.stack([0*a+end*.342, .070*a/a[-1]*np.cos(a), .066+.060*a/a[-1]*np.sin(a)], 1), .0016, np.asarray(dye)*.35, 'plain', 4, caps=False)
    return mesh


def bow_bag(rng, many=1, long=1.92):
    """Bows in a bag of waxed linen, tied below the upper end, upright from the origin."""
    mesh = Mesh()
    n, m = 34, 17
    s, a = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 2.*np.pi, m), indexing='ij')
    fat = .021 if many == 1 else .036
    r = fat*np.interp(s, [0., .015, .05, .5, .90, .925, .94, .96, 1.], [.35, .75, .95, 1.10, .85, .42, .42, .70, .95])
    k = rng.uniform(0., 6.28, 4)
    r = r*(1.+.16*np.sin(3*a+9.*s+k[0])*np.sin(7.*s+k[1])+.10*np.sin(5*a-21.*s+k[2]))
    bend = .020*np.sin(np.pi*s)+.006*np.sin(8.*s+k[3])
    q = np.stack([r*np.cos(a)+bend, .82*r*np.sin(a), long*s], -1)
    normal = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
    normal[:, 0] = normal[:, -1] = unit(normal[:, 0]+normal[:, -1])
    tone = kit.paint([.37, .315, .215], rng, 1, .12, .03)[0]*np.exp(.5*(noise(q.reshape(-1, 3)+k[0], .12)-.5)).reshape(n, m, 1)
    mesh.add(q, normal, np.stack([a*fat, long*s], -1), tone, 'linen', made.grid(n, m, True), .92)
    b = np.linspace(0., 4.4*np.pi, 34)
    made.tube(mesh, np.stack([fat*.47*np.cos(b)+bend[31, 0], fat*.40*np.sin(b), long*.928+.012*b/b[-1]], 1), .0024, CORD, 'cord', 6, caps=False)
    return mesh


def shade(rng, wide=3.3, deep=2.9, front=2.18, back=2.46):
    """A sailcloth on four poles, held by cords and pegs. Its back edge, at positive
    y, is the higher one, and it hangs through in the middle."""
    mesh = Mesh()
    pole = kit.paint(GREY*1.35, rng, 4, .10, .02)
    corners = np.array([(-1., -1., front), (1., -1., front), (1., 1., back), (-1., 1., back)])*[.5*wide, .5*deep, 1.]
    for k, (x, y, z) in enumerate(corners):
        made.leg(mesh, [x+rng.normal(0., .03), y+rng.normal(0., .03), -.05], [x, y, z+.16], .034, pole[k], rng, swell=.05, tip=.72, around=11)
        out = np.array([np.sign(x)*.72, np.sign(y)*.86, 0.])
        peg = np.array([x, y, 0.])+out*rng.uniform(.95, 1.15)
        t = np.linspace(0., 1., 12)[:, None]
        line = np.array([x, y, z+.02])*(1.-t)+(peg+UP*.13)*t-UP*.05*np.sin(np.pi*t)
        made.tube(mesh, line, .0052, CORD, 'cord', 6, caps=False)
        made.leg(mesh, peg-out*.04-UP*.06, peg+out*.05+UP*.17, .014, pole[k]*.9, rng, tip=1.1, around=8)
    n, m = 74, 66
    u, v = np.meshgrid(np.linspace(-1., 1., n), np.linspace(-1., 1., m), indexing='ij')
    seed = rng.uniform(0., 90., 3)
    # Between the corners the edge draws in, and the middle hangs.
    x = .5*wide*u*(1.-.055*(1.-v*v))
    y = .5*deep*v*(1.-.060*(1.-u*u))
    sag = .23*(1.-u*u)*(1.-v*v)+.055*(1.-u*u)*abs(v)**3+.055*(1.-v*v)*abs(u)**3
    # Folds run from each corner towards the middle, where it is pulled.
    pull = sum(np.exp(-(np.hypot(u-a, v-b)/.62)**2)*np.sin(9.*np.arctan2(v-b, u-a)+k) for k, (a, b) in enumerate(((-1., -1.), (1., -1.), (1., 1.), (-1., 1.))))
    z = front+(back-front)*(.5+.5*v)-sag+.016*pull+.020*(soft(x, y, .55, seed)-.5)
    q = np.stack([x, y, z], -1)
    # sewn from four lengths, and the seams are darker
    s = (x/wide+.5)*4.
    seam = np.exp(-((s-np.round(s))/.018)**2)*(np.round(s) > 0)*(np.round(s) < 4)
    tone = wares.aged(u.shape, CANVAS, rng, q, .22)*(1.-.22*seam)[..., None]*np.exp(.10*(dice4(np.floor(s))-.5))[..., None]
    wares.cloth(mesh, q, tone, 'linen', .003, back=1)
    return mesh


def dice4(k):
    return (np.sin(12.9898*k+4.1)*43758.5453) % 1.


def hearth(rng):
    """A ring of stones that were lying about, ashes in it, half burnt wood, and an
    iron pot on three stones. The fire itself comes from the game."""
    mesh = Mesh()
    n = 11
    for k in range(n):
        a = 2.*np.pi*k/n+rng.normal(0., .10)
        r = .40+rng.normal(0., .025)
        size = rng.uniform(.06, .105)
        turn = kit.heading((np.cos(a+rng.normal(0., .3)), np.sin(a)))
        shade = kit.paint([.33, .285, .225], rng, 1, .14, .03)[0]
        kit.boxes(mesh, [[r*np.cos(a), r*np.sin(a), .35*size]], [size*.75, size*rng.uniform(.8, 1.1), size*.72], shade, rng, turn[None], .03, 'limestone', .95, small=True)
    # ashes, pale in the middle and black at the rim
    g, h = 22, 33
    rr, aa = np.meshgrid(np.linspace(.001, .56, g), np.linspace(0., 2.*np.pi, h), indexing='ij')
    x, y = rr*np.cos(aa), rr*np.sin(aa)
    seed = rng.uniform(0., 90., 3)
    lump = soft(x, y, .09, seed)
    lump[:, -1] = lump[:, 0]
    z = .055*np.exp(-(rr/.26)**2)*(.6+.8*lump)+.004
    q = np.stack([x, y, z], -1)
    black = smooth((rr-.16+.16*(lump-.5))/.12)*(1.-.75*smooth((rr-.36)/.18))
    tone = np.array([.33, .31, .28])*(1.-black)[..., None]+np.array([.030, .026, .023])*black[..., None]
    fade = smooth((rr-.42)/.12)[..., None]
    tone = tone*(1.-fade)+np.array([.28, .20, .125])*fade
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    mesh.add(q, normal, np.stack([x, y], -1), tone, 'earth', made.grid(g, h), .98)
    for k in range(9):
        a = rng.uniform(0., 2.*np.pi)
        inner, outer = rng.uniform(.02, .10), rng.uniform(.26, .52)
        r = rng.uniform(.013, .028)
        p0, p1 = np.array([inner*np.cos(a), inner*np.sin(a), .055+.02*(k % 3)]), np.array([outer*np.cos(a), outer*np.sin(a), .030+.012*(k % 2)])
        t = np.linspace(0., 1., 9)[:, None]
        path = p0+(p1-p0)*t+rng.normal(0., .005, (9, 3))
        burnt = smooth((.50-t+rng.normal(0., .1))/.25)
        made.tube(mesh, path, r*np.interp(t[:, 0], [0., .2, 1.], [.55, .85, 1.]), np.array([.024, .020, .018])*burnt+np.array([.15, .115, .08])*(1.-burnt), 'bark', 9, .95)
    return mesh


def pot(rng):
    """A round pot of iron with a lid beside it, black from many fires."""
    mesh = Mesh()
    line = [(0., .0), (.070, .004), (.115, .030), (.142, .080), (.146, .120), (.130, .165), (.108, .188), (.112, .200), (.124, .207), (.120, .210), (.106, .200), (.100, .188), (.120, .160), (.132, .115), (.10, .035), (0., .02)]
    kit.turned(mesh, (0., 0., .0), line, IRON*.8, 'iron', 34, .72, soft=True, wobble=.012)
    kit.turned(mesh, (0., 0., .128), [(.128, 0.), (0., .0)][::-1], [.16, .115, .060], 'plain', 26, .30)
    for s in (-1., 1.):
        a = np.linspace(0., np.pi, 9)
        made.tube(mesh, np.stack([s*(.112+.030*np.sin(a)), 0*a, .180+.022*np.cos(a)], 1), .006, IRON, 'iron', 7, .6)
    return mesh


def faggot(rng):
    """Vine cuttings and broken branches, thrown down beside the fire."""
    mesh = Mesh()
    for _ in range(26):
        long = rng.uniform(.35, .95)
        a, at = rng.normal(0., .28), rng.normal(0., .10, 2)
        t = np.linspace(-.5, .5, 7)
        bend = rng.normal(0., .05, 2)
        z = rng.uniform(.012, .15)
        p = np.stack([at[0]+long*t*np.cos(a), at[1]+long*t*np.sin(a)+bend[0]*np.sin(6.*t), z+.03*abs(np.sin(3.*t+bend[1]))+0.*t], 1)
        made.tube(mesh, p, rng.uniform(.005, .015)*np.linspace(1., .7, 7), kit.paint([.17, .125, .085], rng, 1, .2, .04)[0], 'bark', 7, .92)
    return mesh


def jar(rng, size):
    """A water jar of unglazed clay with two handles, as every house has some."""
    mesh = Mesh()
    line = np.array([(0., .0), (.42, .0), (.52, .10), (.80, .62), (.98, 1.15), (1., 1.45), (.90, 1.85), (.62, 2.20), (.38, 2.38), (.33, 2.55), (.37, 2.72), (.40, 2.78), (.34, 2.78), (.27, 2.60), (.24, 2.40), (0., 2.30)])
    tone = kit.paint([.43, .275, .165], rng, 1, .16, .05)[0]
    kit.turned(mesh, (0., 0., -.01), line*size, tone, 'clay', 34, .90, soft=True, wobble=.012, tone=lambda k: tone*(1.+.05*np.sin(2.7*k))*(.80 if k < 3 else 1.))
    for side in (-1., 1.):
        a = np.linspace(0., 1., 9)
        x = side*(.36+.40*np.sin(np.pi*a)**.8+.44*a**1.5)*size
        made.tube(mesh, np.stack([x, 0.*a, (2.56-.92*a)*size], 1), .068*size, tone*.95, 'clay', 9, .9)
    return mesh


LINE = .0035


def shirt(net, rng, at, high, over, cell=.0135):
    """A shirt as it was cut, a body and two sleeves, front and back sewn at their edges,
    thrown over the line so that so much of its lower end hangs behind. Gives back the
    row that lies on the line, and from which point each other one hangs."""
    half, long, arm = .5*rng.uniform(.62, .68), rng.uniform(.95, 1.04), rng.uniform(.48, .54)
    lean = rng.uniform(-.05, .05)
    nb, na, m, ms = int(half/cell), int(arm/cell), int(long/cell), int(.205/cell)
    i, j = np.meshgrid(np.arange(-nb-na, nb+na+1), np.arange(m+1), indexing='ij')
    out = np.maximum(abs(i)-nb, 0)/na
    body = abs(i) <= nb
    y = np.where(body, j/m*long, j/ms*(.205-.080*out))
    # Gores in the sides make it wider below.
    x = np.where(body, i/nb*(half+.045*smooth((y-.45)/.5)), np.sign(i)*(half+arm*out))
    on = body | (j <= ms)
    seam = ((j == 0) & (abs(x) > .105)) | (~body & (j == ms)) | ((abs(i) == nb) & (j >= ms))
    ends, laid = [], None
    first = net.count
    for layer, dip in enumerate((.085, .02)):
        flat_y = y+dip*np.sqrt(np.clip(1.-(x/.105)**2, 0., 1.))*np.clip(1.-j/14., 0., 1.)*body
        down = (long-over)-flat_y+lean*x
        r = LINE+.004+.007*layer
        turn = np.clip(down/r, -.5*np.pi, .5*np.pi)
        px = at+x*.95+.011*np.sin(31.*x+at)
        q = np.stack([px, -r*np.sin(turn), high(px)+r*np.cos(turn)-np.maximum(abs(down)-.5*np.pi*r, 0.)], -1)
        ids = net.sheet(on, np.stack([x, flat_y, 0.*x], -1), q, 1.5e-3, 1.-2.*layer, None if laid is None else np.where(seam & on, laid, -1))
        laid = ids if laid is None else laid
        ends.append((ids, down))
    held, tied = [], np.zeros(net.count-first, int)
    for ids, down in ends:
        row = np.argmin(np.where(body, abs(down), 9.), 1)
        for k in np.where(body[:, 0])[0]:
            top = ids[k, row[k]]
            held.append(top)
            tied[ids[k][ids[k] >= 0]-first] = top
        for k in np.where(~body[:, 0])[0]:
            tied[ids[k][ids[k] >= 0]-first] = ids[na if k < na else na+2*nb, ms]
    front = np.zeros(net.count-first)
    for ids, down in ends:
        front[ids[on]-first] = down[on]
    line = np.zeros(net.count-first)
    for ids, _ in ends:
        line[ids[seam & on]-first] = 1.
        line[ids[on & (j >= m-1)]-first] = .8
        line[ids[on & (abs(i) >= nb+na-1)]-first] = .8
        line[ids[on & (abs(i) == nb)]-first] = 1.
    return held, tied, front, line


def spread(net, rng, at, high, wide, long, over, cell=.0145):
    """A sheet thrown over the line, a little aslant."""
    n, m = int(wide/cell), int(long/cell)
    x, y = np.meshgrid(np.linspace(-.5*wide, .5*wide, n), np.linspace(0., long, m), indexing='ij')
    first = net.count
    down = (long-over)-y+.045*x
    r = LINE+.003
    turn = np.clip(down/r, -.5*np.pi, .5*np.pi)
    px = at+x*.94+.014*np.sin(17.*x+1.)+.006*np.sin(41.*x)
    q = np.stack([px, -r*np.sin(turn), high(px)+r*np.cos(turn)-np.maximum(abs(down)-.5*np.pi*r, 0.)], -1)
    ids = net.sheet(np.ones((n, m), bool), np.stack([x, y, 0.*x], -1), q, 1.5e-3)
    top = ids[np.arange(n), np.argmin(abs(down), 1)]
    rim = np.minimum(np.minimum(x+.5*wide, .5*wide-x), np.minimum(y, long-y)) < 1.5*cell
    return list(top), np.repeat(top, m), down.ravel(), .8*rim.ravel()


def washing(rng, long=3.6):
    """Linen that somebody has washed at the well, on a line between two poles: two
    shirts, one over its lower end and one over its middle, and a sheet between them. The
    line runs along x at the height of a raised hand."""
    mesh = Mesh()
    pole = kit.paint(GREY*1.2, rng, 2, .10, .02)
    high = lambda x: 1.80-.13*(1.-(2.*x/long)**2)
    for k, side in enumerate((-1., 1.)):
        made.leg(mesh, [side*(.5*long+.10), .02, -.05], [side*.5*long, 0., 1.88], .030, pole[k], rng, swell=.04, tip=.75, around=10)
    x = np.linspace(-.5*long, .5*long, 30)
    made.tube(mesh, np.stack([x, 0.*x, high(x)], 1), LINE, CORD, 'cord', 6, caps=False)
    for k, hung in enumerate((lambda net: shirt(net, rng, -1.19, high, .13), lambda net: spread(net, rng, -.02, high, 1.12, 1.86, .84), lambda net: shirt(net, rng, 1.17, high, .43))):
        net = drape.Net()
        held, tied, down, seam = hung(net)
        net.close(.030, k)

        def keep(p, last, down=down):
            # The line is round, and what hangs before it does not get behind it.
            z = p[:, 2]-high(p[:, 0])
            d = np.maximum(np.hypot(p[:, 1], z), 1e-9)
            put = np.maximum(LINE+.002-d, 0.)/d
            p[:, 1] += p[:, 1]*put
            p[:, 2] += z*put
            p[:, 1] = np.where(down > .03, np.minimum(p[:, 1], -.003), np.where(down < -.03, np.maximum(p[:, 1], .003), p[:, 1]))
            p[:, 2] = np.maximum(p[:, 2], .06)
            return p
        net.hang(held, keep, 5., .0045, tied=tied)
        q = net.p
        tone = kit.paint([.56, .515, .415], rng, 1, .07, .02)[0]
        shade = wares.aged((len(q), 1), tone, rng, q[:, None], .10)[:, 0]
        net.lay(mesh, shade*(1.-.13*seam)[:, None], 'linen', .0012, through=.22)
    return mesh


def cloak(rng, dye, long=1.10, folds=3.7):
    """A cloak on its peg. The wall is at y .03 and the peg at the origin. It hangs from
    the middle of its collar, and the rest of the cloth falls from there."""
    mesh = Mesh()
    r0, span = .30, np.radians(rng.uniform(60., 68.))
    n, m = 101, 80
    a, r = np.meshgrid(np.linspace(-.5, .5, n), np.linspace(r0, r0+long, m), indexing='ij')
    flat = np.stack([r*np.sin(a*span), r*np.cos(a*span), 0.*a], -1)
    t = (r-r0)/long
    wide = .10+.60*t**.8
    w = rng.uniform(0., 6.28, 3)
    phase = 2.*np.pi*folds*(a+.035*np.sin(9.*a+w[1]))+w[0]
    # As deep as it takes to bring so much cloth into so little width.
    size = np.sqrt(np.maximum((r*span)**2-wide**2, 0.))/(4.*folds)
    at = np.stack([wide*a, .012-size*(1.+np.cos(phase)), .012-.97*long*t-.20*abs(a)*(1.-t)], -1)
    net = drape.Net()
    ids = net.sheet(np.ones((n, m), bool), flat, at, 6e-5)
    held = list(ids[abs(a[:, 0]) < .09, 0])
    net.close(.006, float(w[2]))
    for q in held:
        net.at[q] = [.6*net.at[q, 0], np.clip(net.at[q, 1], -.045, -.005), .014-.10*abs(net.at[q, 0])]

    def keep(p, last):
        on = p[:, 1] > .026
        p[:, 1] = np.minimum(p[:, 1], .026)
        # Wool stays where it touches the mud wall.
        p[on, 0] += .6*(last[on, 0]-p[on, 0])
        p[:, 1] += np.clip(-.070-p[:, 1], 0., .10)*.004
        return p
    net.hang(held, keep, 5., .015, tied=np.full(net.count, ids[n//2, 0]))
    q = net.p
    tone = kit.paint(dye, rng, 1, .10, .03)[0]
    shade = wares.aged((len(q), 1), tone, rng, q[:, None], .16)[:, 0]
    mud = np.clip(1.-(1.-t.ravel())/.14, 0., 1.)*noise(q*3.+w, .2)
    shade = shade+(np.array([.16, .115, .07])-shade)*(.5*mud)[:, None]
    hem = (r-r0 < .03) | (abs(a) > .485)
    net.lay(mesh, shade*(1.-.12*hem.ravel())[:, None], 'wool', .0045)
    return mesh


def crutch(rng, high=1.24):
    """A forked stick with rags wound round the fork, for one who cannot walk."""
    mesh = Mesh()
    wood_ = kit.paint([.20, .155, .105], rng, 1, .12, .03)[0]
    made.leg(mesh, [0., 0., 0.], [.012, 0., high-.10], .014, wood_, rng, swell=.06, tip=1.05, around=10)
    for side in (-1., 1.):
        made.tube(mesh, [[.012, 0., high-.13], [side*.045, 0., high-.05], [side*.098, 0., high]], [.013, .011, .010], wood_, 'bark', 8, .85)
    t = np.linspace(-1., 1., 13)
    made.tube(mesh, np.stack([.098*t, 0.*t, high-.022*(1.-t*t)], 1), .021*(1.+.10*np.sin(9.*t)), [.36, .30, .20], 'linen', 12, .95)
    return mesh


def strewn(rng, wide=1.6, deep=1.2):
    """Straw that has been carried about under the soles, single stalks and bits."""
    mesh = Mesh()
    p = np.stack([rng.normal(0., .30*wide, 210), rng.normal(0., .30*deep, 210)], 1)
    wares.rushes(mesh, p, rng, lambda x, y: 0.*x, long=(.05, .26))
    q = np.stack([rng.normal(0., .32*wide, 420), rng.normal(0., .32*deep, 420), np.full(420, .002)], 1)
    wares.chaff(mesh, q, rng.uniform(.003, .010, 420), np.array([.40, .315, .16])*np.exp(rng.normal(0., .25, (420, 1))), rng)
    return mesh


def leant(mesh, foot, head):
    return made.leaning(mesh, foot, head)


__all__ = ['bed', 'rolled', 'bow_bag', 'shade', 'hearth', 'pot', 'faggot', 'jar', 'washing', 'crutch', 'strewn', 'leant', 'tackle', 'underwood']
