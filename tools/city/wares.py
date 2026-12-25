"""What lies, stands and hangs about in a room: cloth, clothes, vessels, lights,
food, tools of the hearth and games. The furniture itself is in furniture.py."""
import numpy as np

import kit
import market
import street
from furniture import IRON, X, Y, board, grid, leg, stain, tube, wood
from kit import OAK, UP, Mesh, unit
from weather import noise, smooth

# dyes that people could pay for: russet, madder, weld, woad, walnut, undyed
DYES = [[.17, .115, .070], [.235, .062, .038], [.31, .225, .070], [.070, .100, .155], [.105, .078, .055], [.33, .285, .21],
        [.085, .105, .055], [.175, .165, .145]]
BRONZE = np.array([.225, .135, .052])
PEWTER = np.array([.235, .230, .215])
TALLOW, WAX = np.array([.62, .53, .37]), np.array([.60, .42, .16])


# cloth

def cloth(mesh, q, tone, kind='wool', thick=.003, rough=.95, scale=1., back=1):
    """Both sides of a sheet of points and its hem. The far side may do with
    fewer points, or with none."""
    q = np.asarray(q, float)
    n, m = q.shape[:2]
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    run = np.stack([np.linalg.norm(np.diff(q, axis=0, prepend=q[:1]), axis=2).cumsum(0),
                    np.linalg.norm(np.diff(q, axis=1, prepend=q[:, :1]), axis=2).cumsum(1)], -1)*scale
    tone = np.broadcast_to(np.asarray(tone, float), q.shape)
    mesh.add(q+normal*.5*thick, normal, run, tone, kind, grid(n, m), rough)
    if not back:
        return
    i, j = (np.unique(np.append(np.arange(0, k, back), k-1)) for k in (n, m))
    some = np.ix_(i, j)
    mesh.add((q-normal*.5*thick)[some], -normal[some], run[some], tone[some]*.93, kind, grid(len(i), len(j), True), rough)
    rim = np.concatenate([np.stack([np.arange(n), 0*np.arange(n)], 1), np.stack([np.full(m-1, n-1), np.arange(1, m)], 1),
                          np.stack([np.arange(n-2, -1, -1), np.full(n-1, m-1)], 1), np.stack([0*np.arange(m-1), np.arange(m-2, -1, -1)], 1)])
    i, j = rim.T
    p, up = q[i, j], normal[i, j]
    middle = q.reshape(-1, 3).mean(0)
    along = unit(np.gradient(p, axis=0)+1e-9)
    out = unit(np.cross(along, up))
    out = out*np.where(((p-middle)*out).sum(1, keepdims=True) < 0., -1., 1.)
    k = len(p)
    mesh.add(np.concatenate([p+up*.5*thick, p-up*.5*thick]), np.concatenate([out, out]),
             np.concatenate([run[i, j], run[i, j]+[0., thick]]), np.concatenate([tone[i, j], tone[i, j]])*.9, kind,
             np.concatenate([np.stack([np.arange(k-1), np.arange(1, k), np.arange(1, k)+k], 1),
                             np.stack([np.arange(k-1), np.arange(1, k)+k, np.arange(k-1)+k], 1)]), rough)


def aged(shape, tone, rng, q=None, amount=.18):
    """A dye that sun, smoke and washing have made uneven."""
    n, m = shape
    s, t = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 1., m), indexing='ij')
    p = np.stack([s, t, 0*s], -1) if q is None else q
    a = noise(p.reshape(-1, 3)+rng.uniform(0., 90., 3), .35 if q is not None else .3).reshape(shape)
    b = noise(p.reshape(-1, 3)+rng.uniform(0., 90., 3), .09).reshape(shape)
    return np.asarray(tone)*np.exp(amount*2.*(a-.5)+.5*amount*(b-.5))[..., None]


def tick(mesh, level, xs, ys, low, tone, rng):
    """A sack of straw as large as the bed, with rounded sides."""
    n, m = 46, 26
    u, v = np.sin(np.linspace(-.5*np.pi, .5*np.pi, n)), np.sin(np.linspace(-.5*np.pi, .5*np.pi, m))
    x = np.mean(xs)+.5*(xs[1]-xs[0])*u
    y = np.mean(ys)+.5*(ys[1]-ys[0])*v
    x, y = np.meshgrid(x, y, indexing='ij')
    top = level(x, y)-.008
    edge = np.minimum(1.-abs(u)[:, None], 1.-abs(v)[None])
    round_ = np.sqrt(np.clip(edge/.05, 0., 1.))
    z = low+.05+(top-low-.05)*round_
    q = np.stack([x, y, z], -1)
    cloth(mesh, q, aged((n, m), tone, rng, q), 'linen', .002, back=0)
    skirt = np.stack([q, q*[1., 1., 0.]+UP*low])
    for line in (skirt[:, :, 0], skirt[:, :, -1], skirt[:, 0], skirt[:, -1]):
        cloth(mesh, line, np.asarray(tone)*.85, 'linen', .002)


def folds(x, y, rng, apart, way=.5*np.pi, long=4.5, bare=.45):
    """How a cloth lies that has been pulled and slept under, from none to one.
    Its folds run beside each other along a bent direction, part and end. They
    never cross, as ridges drawn one by one would. bare is the smooth share."""
    p = np.stack([x, y, 0*x], -1).reshape(-1, 3)+rng.uniform(0., 90., 3)
    soft = lambda size: noise(p+rng.uniform(0., 90., 3), size).reshape(x.shape)
    a, b = x+2.2*apart*(soft(4.*apart)-.5), y+2.2*apart*(soft(4.*apart)-.5)
    c, s = np.cos(way), np.sin(way)
    q = np.stack([(a*c+b*s)/long, b*c-a*s, 0*a], -1).reshape(-1, 3)+rng.uniform(0., 90., 3)
    # so far from the line where the noise is half, for ridges of one width
    d = .1*apart
    here, on, off = (noise(q+step, apart) for step in ([0., 0., 0.], [d/long, 0., 0.], [0., d, 0.]))
    far = d*(here-.5)/np.maximum(np.hypot(on-here, off-here), .02)
    where = soft(3.*apart)
    return np.exp(-(far/(.23*apart))**2).reshape(x.shape)*smooth((where-np.quantile(where, bare))/.10)


def bedclothes(mesh, level, xs, ys, linen, dye, rng, state='made'):
    """A sheet over the tick, a blanket over that and the sheet turned back
    over its upper end. slept is how a bed looks that somebody has got out of."""
    y0, y1 = ys
    wide = y1-y0
    same = rng.uniform(0., 6.28, 3)
    pulled = np.random.default_rng(int(same[0]*1e6))
    fine = np.meshgrid(np.linspace(xs[0], xs[1], 180), np.linspace(-.35, wide+.35, 180), indexing='ij')
    # long folds across, where it was drawn up, and small ones between them
    kept = .014*folds(*fine, pulled, .17, 1.25, bare=.20)+.006*folds(*fine, pulled, .09, 1.75, 3.5, .25)

    def crease(s, run):
        i = np.clip((s-xs[0])/(xs[1]-xs[0])*179., 0., 178.99)
        j = np.clip((run+.35)/(wide+.70)*179., 0., 178.99)
        a, b = i.astype(int), j.astype(int)
        u, v = i-a, j-b
        return (kept[a, b]*(1.-u)+kept[a+1, b]*u)*(1.-v)+(kept[a, b+1]*(1.-u)+kept[a+1, b+1]*u)*v

    def over(x0, x1, front, back, n, m, lift, tone, kind, wave, seed):
        """Cloth that hangs over the front by so much, and over the far side.
        Nobody sees it from below, so that side has few points."""
        s = np.linspace(x0, x1, n)
        run = np.linspace(-front, wide+back, m)
        s, run = np.meshgrid(s, run, indexing='ij')
        y = np.clip(run, 0., wide)
        hang = np.maximum(-run, 0.)+np.maximum(run-wide, 0.)
        sign = np.where(run < 0., -1., 1.)
        fold = smooth(hang/.16)
        # it falls in folds of unequal width that open towards the hem
        pleat = np.sin(s*19.+seed[0]+1.5*np.sin(s*4.3+seed[1]))+.45*np.sin(s*37.+seed[2])
        # every layer hangs in the folds of the one below it, further out
        out = np.where(hang > 0., .014+2.2*lift+.012*fold+.024*fold*np.maximum(pleat, -.75), 0.)
        p = np.stack([s, run, 0*s], -1).reshape(-1, 3)+seed*7.
        slack = .9*wave*(noise(p*[1., .6, 1.], .21)-.4).reshape(s.shape)+(wave/.024)*crease(s, run)*(1.-.6*fold)
        z = level(s, np.clip(y0+y, y0+.004, y1-.004))+lift+np.maximum(slack, -.5*lift)
        z = z-hang*(1.+.10*np.sin(s*3.1+seed[2]))-.014*fold*np.sin(s*7.+seed[1])
        # the round of the edge
        near = np.minimum(y, wide-y)
        z = z-np.where(hang > 0., .012, .012*np.exp(-near/.035))
        q = np.stack([s, y0+y+sign*out, z], -1)
        shade = aged(s.shape, tone, rng, q)*(1.-.16*fold*(.5-.5*pleat/1.5))[..., None]
        cloth(mesh, q, shade, kind, .005 if kind == 'wool' else .002, back=4)

    x0, x1 = xs[0]+.035, xs[1]-.035
    if state == 'made':
        # below the blanket the sheet does not show
        over(x0, -.36, .10, .10, 40, 68, .004, linen, 'linen', .010, same)
        over(-.44, x1-.01, .27, .20, 100, 92, .016, dye, 'wool', .024, same)
        # it takes the creases of the wool below, or that would come through
        over(-.57, -.33, .21, .16, 18, 92, .029, linen*1.03, 'linen', .024, same)
        return
    over(x0, x1, .10, .10, 92, 60, .004, linen, 'linen', .018, same)
    # thrown back over the foot and the far side, where nobody lies
    s, t = np.meshgrid(np.linspace(0., 1., 72), np.linspace(0., 1., 52), indexing='ij')
    w = rng.uniform(0., 6.28, 3)
    x = -.42+1.34*s+.05*np.sin(5.*t+w[1])
    inner = y1-.27-.30*smooth((s-.80)/.2)+.035*np.sin(8.*s+w[0])
    y = inner+(y1+.024-inner)*np.clip(t/.62, 0., 1.)
    p = np.stack([x, y*1.7, 0*x], -1).reshape(-1, 3)+w*9.
    heap = .10*noise(p, .16).reshape(x.shape)+.05*np.abs(noise(p, .07).reshape(x.shape)-.5)
    heap = heap*np.sin(np.pi*np.clip(t/.66, 0., 1.))**.7*np.sin(np.pi*np.clip(.04+.94*s, 0., 1.))**.4
    hang = .30*np.clip((t-.62)/.38, 0., 1.)
    z = level(np.clip(x, x0, x1), np.clip(y, y0, y1-.01))+.012+heap-hang
    q = np.stack([x, y+hang*.10*np.sin(17.*s+w[2]), z], -1)
    cloth(mesh, q, aged(x.shape, dye, rng, q), 'wool', .004, back=3)


def pillow(mesh, at, half, tone, rng, dent=True, top=None, kind='linen'):
    """A sack of chaff or feathers. top is where the head comes to lie."""
    n, m = 34, 46
    u, v = np.sin(np.linspace(-.5*np.pi, .5*np.pi, n)), np.sin(np.linspace(-.5*np.pi, .5*np.pi, m))
    u, v = np.meshgrid(u, v, indexing='ij')
    full = (np.clip(1.-abs(u)**2.6, 0., 1.)*np.clip(1.-abs(v)**3.4, 0., 1.))**.52
    p = np.stack([u*half[0], v*half[1], 0*u], -1)
    ease = noise(p.reshape(-1, 3)*[1., 2., 1.]+rng.uniform(0., 90., 3), .10).reshape(u.shape)-.5
    hollow = .020*np.exp(-(v/.38)**2-(u/.6)**2) if dent else 0.
    high = half[2]*full*(1.+.30*ease)-hollow
    # the seams draw it in, and it keeps the folds of the last night
    high = high+full*(.007*folds(p[..., 0], p[..., 1], rng, .085, 1.2, 3.)+.003*folds(p[..., 0], p[..., 1], rng, .04, .5, 2.5))
    if top is not None:
        middle = high[n//2, m//2]
        high = high+(top-at[2]-middle)*full**.5
    round_ = 1.-.10*(1.-full)*abs(v)
    q = np.asarray(at, float)+np.stack([p[..., 0]*round_, p[..., 1], high], -1)
    low = np.asarray(at, float)+np.stack([p[..., 0]*round_, p[..., 1], -half[2]*.55*full], -1)
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    under = -unit(np.cross(np.gradient(low, axis=0), np.gradient(low, axis=1)))
    uv = np.stack([p[..., 0], p[..., 1]], -1)
    shade = aged(u.shape, tone, rng, q, .10)
    mesh.add(q, normal, uv, shade, kind, grid(n, m), .95)
    mesh.add(low, under, uv, shade*.9, kind, grid(n, m, True), .95)


def cushion(rng, wide=.40, tone=None):
    """A seat cushion of wool stuffed with hair."""
    mesh = Mesh()
    dye = kit.paint(tone if tone is not None else DYES[int(rng.integers(4))], rng, 1, .12, .03)[0]
    pillow(mesh, [0., 0., .022], [.5*wide*rng.uniform(.8, .95), .5*wide, .045], dye, rng, kind='wool')
    return mesh


def banker(rng, long, deep, front=.12, tone=None, kind='wool', stripes=True):
    """A runner over a bench, its top at zero and the bench below."""
    mesh = Mesh()
    n, m = int(long/.035), 18
    s, run = np.meshgrid(np.linspace(-.5*long, .5*long, n), np.linspace(-front, deep, m), indexing='ij')
    w = rng.uniform(0., 6., 3)
    hang = np.maximum(-run, 0.)
    fold = hang/front
    y = -.5*deep+np.maximum(run, 0.)-.006-fold*(.006+.010*np.sin(17.*s+w[0])+.005*np.sin(39.*s+w[1]))
    z = .004-hang+.0022*np.sin(11.*s+7.*run+w[2])
    base = kit.paint(tone if tone is not None else DYES[int(rng.integers(5))], rng, 1, .1, .03)[0]
    q = np.stack([s, y, z], -1)
    shade = aged(s.shape, base, rng, q)
    if stripes:
        band = (np.abs(((s+w[0]) % .42)-.21) < .035)
        shade = np.where(band[..., None], shade*[1.5, 1.35, .9], shade)
    cloth(mesh, q, shade, kind)
    return mesh


def tablecloth(rng, long, wide, drop=(.24, .20), tone=(.60, .56, .47)):
    """Linen over a table whose top is at zero. drop is how far it hangs in
    front and behind, less where somebody has pulled at it."""
    mesh = Mesh()
    n, m = int(long/.028), 44
    s, run = np.meshgrid(np.linspace(-.5*long, .5*long, n), np.linspace(0., 1., m), indexing='ij')
    w = rng.uniform(0., 6., 5)
    front = drop[0]*(1.+.22*np.sin(1.7*s+w[0]))
    back = drop[1]*(1.+.22*np.sin(1.3*s+w[1]))
    run = -front+run*(wide+front+back)
    hang = np.maximum(-run, 0.)+np.maximum(run-wide, 0.)
    sign = np.where(run < 0., -1., 1.)
    fold = smooth(hang/.14)
    pleat = np.sin(19.*s+w[2]+.8*np.sin(4.*s+w[3]))+.45*np.sin(37.*s+w[4])
    y = -.5*wide+np.clip(run, 0., wide)+sign*(hang > 0.)*(.007+fold*(.010+.014*pleat))
    crease = .0016*np.exp(-((np.abs(s) % .55-.27)/.006)**2)+.0012*np.exp(-((run-.5*wide)/.006)**2)
    z = .0035+crease+.002*np.maximum(np.sin(9.*s+5.*run+w[2]), 0.)-hang
    q = np.stack([s, y, z], -1)
    shade = aged(s.shape, tone, rng, q, .07)
    p = np.stack([s, run, 0*s], -1).reshape(-1, 3)+w[:3]*9.
    blot = smooth((noise(p, .11)-.70)/.12).reshape(s.shape)*(hang <= 0.)
    shade = shade*(1.-.45*blot[..., None]*[.35, .7, 1.])
    cloth(mesh, q, shade, 'linen', .0014)
    return mesh


def towel(rng, wide=.36, drop=(.55, .38), off=.014, dye=None):
    """Linen over a rod along x at zero, hanging to both sides. With a dye it is
    a blanket."""
    mesh = Mesh()
    n, m = 16, 40
    s, t = np.meshgrid(np.linspace(-.5*wide, .5*wide, n), np.linspace(-drop[0], drop[1], m), indexing='ij')
    w = rng.uniform(0., 6., 3)
    side = np.tanh(t/.012)
    far = np.clip(abs(t)/.3, 0., 1.)
    y = side*(off+.005)+far*.012*np.sin(21.*s+w[0]+side)+far*side*.006
    z = off+.002-np.maximum(abs(t)-.012, 0.)-.010*far*np.sin(5.*s+w[1])
    x = s*(1.-.10*far)
    q = np.stack([x, y, z], -1)
    shade = aged(s.shape, [.60, .565, .48] if dye is None else dye, rng, q, .08)
    if dye is None:
        end = np.minimum(t+drop[0], drop[1]-t)
        blue = (abs(end-.07) < .012) | (abs(end-.105) < .006)
        shade = np.where(blue[..., None], np.array([.085, .115, .18]), shade)
    cloth(mesh, q, shade, 'linen' if dye is None else 'wool', .0016 if dye is None else .004)
    return mesh


def cloth_rod(mesh, wide, x, rng):
    """What a hanging hangs from: a pole on two hooks, and a cord at each x."""
    leg(mesh, [-.5*wide-.09, -.045, .045], [.5*wide+.09, -.045, .045], .012, wood('ash', rng), rng, swell=.03, tip=1.)
    for s in (-.5*wide-.02, .5*wide+.02):
        kit.rods(mesh, [[s, 0., .034]], [[s, -.062, .040]], .006, IRON, 'iron', 6, .6)
    for q in x:
        a = np.linspace(0., 2*np.pi, 9)
        ring = np.stack([0*a+q, -.045+.016*np.cos(a), .038+.024*np.sin(a)], 1)
        kit.rods(mesh, ring[:-1], ring[1:], .0028, [.34, .28, .17], 'cord', 5)


def wall_cloth(rng, wide, high, ground=(.235, .062, .038), motif='roses', loops=9, step=.0095,
               rod=True, worn=1., back=6):
    """Linen painted in size colours, hung on cords from a rod before the wall
    at y zero. Its upper edge is at zero."""
    mesh = Mesh()
    x = np.linspace(-.5*wide+.03, .5*wide-.03, loops)
    if rod:
        cloth_rod(mesh, wide, x, rng)
    n, m = int(wide/step), int(high/step)
    s, t = np.meshgrid(np.linspace(-.5*wide, .5*wide, n), np.linspace(0., high, m), indexing='ij')
    w = rng.uniform(0., 6., 5)
    phase = (s+.5*wide)/wide*(loops-1)
    sag = .014*np.abs(np.sin(np.pi*phase))*np.exp(-t/.12)
    deep = .010+.016*np.sin(2.*np.pi*phase*.5+w[0]+.5*np.sin(1.3*t+w[1]))*(.4+.6*t/high)+.006*np.sin(15.*s+2.*t+w[2])
    q = np.stack([s*(1.-.02*t/high), -.045-deep, .012-sag-t-.012*np.sin(3.*s+w[3])*t/high], -1)
    tone = painted(s+.5*wide, high-t, wide, high, ground, motif, max(.009, step))
    # the paint has rubbed off where shoulders lean, and smoke has settled
    p = np.stack([s, t, 0*s], -1).reshape(-1, 3)+w[:3]*9.
    bare = .45*smooth((noise(p, .075)*.35+noise(p, .017)*.65-.62)/.12).reshape(s.shape)
    rub = smooth((t/high-.60)/.3)*smooth((noise(p, .16).reshape(s.shape)-.40)/.25)*smooth((noise(p, .012).reshape(s.shape)-.35)/.3)
    bare = worn*np.clip(bare+.50*rub+.10*(noise(p, .3).reshape(s.shape)-.3), 0., .8)
    weave = np.array([.40, .345, .245])
    tone = tone+(weave-tone)*bare[..., None]
    tone = tone*(1.-.25*smooth(1.-t/.5))[..., None]*np.exp(.16*(noise(p, .5)-.5)).reshape(s.shape)[..., None]
    cloth(mesh, q[:, ::-1], tone[:, ::-1], 'linen', .0014, back=back)
    return mesh


def painted(x, z, wide, high, ground, motif, soft=.009):
    """The colours of a painted cloth at points of it, from its lower left.
    Every edge is as soft as the points lie apart, or it would show steps."""
    ground = np.asarray(ground, float)
    pale, dark, gold = np.array([.50, .45, .34]), np.array([.035, .030, .026]), np.array([.40, .27, .07])
    leaf = np.array([.075, .10, .045])
    tone = np.broadcast_to(ground, x.shape+(3,)).copy()

    def lay(inside, rgb):
        """Paint where inside, in metres from the edge, is above zero."""
        nonlocal tone
        tone = tone+(np.asarray(rgb)-tone)*np.clip(.5+inside/soft, 0., 1.)[..., None]
    edge = np.minimum(np.minimum(x, wide-x), np.minimum(z, high-z))
    if motif == 'lozenges':
        u, v = np.abs((x+.055) % .11-.055), np.abs(z-.5*high)
        lay((.034-u-.8*v)/1.3, [.23, .040, .026])
        lay((.012-u-.8*v)/1.3, pale)
        lay(.010-edge, [.23, .040, .026])
        return tone
    if motif == 'roses':
        size = .27
        row = np.floor(z/size)
        u = (x+.5*size*(row % 2)) % size-.5*size
        v = z % size-.5*size
        r, a = np.hypot(u, v), np.arctan2(v, u)
        lines = np.minimum(np.abs((x+z+.5*size) % size-.5*size), np.abs((x-z+.5*size) % size-.5*size))/2.**.5
        lay(np.minimum(.0035-lines, r-.075), gold*.8)
        lay(np.minimum(.016-.45*np.abs(v)-np.abs(np.abs(u)-.095), .04-np.abs(v)), leaf)
        lay(.062*(.80+.20*np.abs(np.cos(2.5*a)))-r, pale)
        lay(np.minimum(.0028-r*np.abs(np.sin(2.5*a))/2.5, np.minimum(r-.02, .050-r)), dark)
        lay(.016-r, gold)
    elif motif == 'birds':
        size = .34
        row = np.floor(z/size)
        flip = np.where((row+np.floor((x+.5*size*(row % 2))/size)) % 2 < 1., 1., -1.)
        u = ((x+.5*size*(row % 2)) % size-.5*size)*flip
        v = z % size-.5*size
        lay(.0035-np.abs(np.hypot(u, v)-.150), gold)
        lay(np.minimum(.020-np.abs(v+.022+.25*(u+.055)), np.minimum(-.055-u, u+.15)), pale)
        lay(.036*(1.-np.hypot(u/.075, (v-.12*u)/.036)), pale)
        lay(.021-np.hypot(u-.075, v-.042), pale)
        lay(np.minimum(.007-np.abs(v-.042), np.minimum(u-.09, .118-u)), dark)
        lay(np.minimum(.003-np.abs(np.abs(u-.005)-.014), np.minimum(-.03-v, v+.075)), dark)
        lay(.018*(1.-np.hypot(u/.05, (v-.008)/.018)), gold)
    else:
        size = .21
        row = np.floor(z/.16)
        u, v = x % size-.5*size, z % .16-.08
        light = (row % 2) < 1.
        lay(np.where(light, .08-np.abs(v), -.08+np.abs(v)), pale*.9)
        star = .030+.022*np.abs(np.cos(3.*np.arctan2(v, u)))**6-np.hypot(u, v)
        lay(star, np.where(light[..., None], ground, gold))
    lay(.085-edge, pale*.95)
    along = np.where(np.minimum(x, wide-x) < np.minimum(z, high-z), z, x)
    vine = .043+.018*np.sin(along*2.*np.pi/.17)
    border = .080-edge
    lay(np.minimum(border, .0065-np.abs(edge-vine)), ground*.8)
    lay(np.minimum(border, .010-np.hypot((along+.0425) % .085-.0425, edge-.086+vine)), ground)
    lay(.004-np.abs(edge-.085), dark)
    lay(.010-edge, dark)
    return tone


def cloak(rng, long=1.12, wide=.46, dye=None, hood=True):
    """A cloak on a peg, whose tip is at the origin. The wall is behind it at
    positive y."""
    mesh = Mesh()
    tone = kit.paint(dye if dye is not None else DYES[int(rng.integers(len(DYES)))], rng, 1, .12, .03)[0]

    def fall(long, half, k, lift, tone, thick):
        """Cloth that is gathered at the top. Its many small folds run into a
        few broad ones on their way down, and no two are of one width."""
        n, m = int(k*15), 30
        a, t = np.meshgrid(np.linspace(-1., 1., n), np.linspace(0., 1., m), indexing='ij')
        w = rng.uniform(0., 6.28, 8)
        b = a+.13*np.sin(2.3*a+w[0])+.07*np.sin(5.1*a+w[1])+.05*t*np.sin(4.*a+w[2])
        small, broad = np.pi*k*b, .55*np.pi*k*b+w[3]
        merged = smooth((t+.28*np.sin(3.*a+w[4])-.18)/.55)
        deep = .75+.35*np.sin(2.9*a+w[5])
        wave = (1.-merged)*.60*np.cos(small)+merged*(deep*np.cos(broad+.5*np.sin(broad))+.22*np.cos(small))
        out = .026+(half-.026)*(.52*np.clip(t/.34, 0., 1.)**.8+.48*t)
        out = out*np.where(a < 0., 1.+.16*np.sin(w[2]), 1.-.16*np.sin(w[2]))
        size = (.008+.030*np.clip(t/.55, 0., 1.)**.8)*min(1., half/.2)
        x = out*(a+.05*np.sin(2.*a+w[6])*t)+.30*size*merged*np.sin(2.*broad)
        round_ = np.sqrt(np.clip(1.-.8*a*a, 0., 1.))
        y = -lift-(.016+.040*np.clip(t/.25, 0., 1.))*round_-size*wave*(.45+.55*round_)
        y = np.minimum(y, .034)
        z = .012-long*t*(1.+.035*np.sin(2.2*a+w[7])-.05*(1.-round_))-.010*wave*t
        q = np.stack([x, y, z], -1)
        shade = aged(a.shape, tone, rng, q, .16)*(1.-.10*(1.-np.clip(wave+.5, 0., 1.))*np.clip(t*3., 0., 1.))[..., None]
        mud = smooth(1.2-(1.-t)/.16)
        shade = shade+(np.array([.16, .115, .07])-shade)*(.45*mud*noise(q.reshape(-1, 3)*3.+w[:3], .2).reshape(a.shape))[..., None]
        cloth(mesh, q[::-1], shade[::-1], 'wool', thick, back=2)
    fall(long, .5*wide, int(rng.integers(5, 8)), 0., tone, .005)
    if hood:
        fall(rng.uniform(.26, .40), rng.uniform(.13, .17), 4, .030, tone*rng.uniform(.8, 1.2), .005)
    return mesh


def bundle(rng, size=(.40, .26, .20), tone=(.30, .25, .17)):
    """A pack done up in canvas with a cord round it."""
    mesh = Mesh()
    a, b, c = (.5*q for q in size)
    pillow(mesh, [0., 0., c], [a, b, c], kit.paint(tone, rng, 1, .12, .03)[0], rng, dent=False)
    pillow(mesh, [0., 0., c*.8], [a*.98, b*.98, c*.7], kit.paint(tone, rng, 1, .1, .03)[0], rng, dent=False)
    s = np.linspace(0., 2*np.pi, 21)
    for x in (-.45*a, .45*a):
        ring = np.stack([0*s+x, (b*.98+.004)*np.cos(s), c+(c*1.02)*np.sin(s)], 1)
        ring[:, 2] = np.maximum(ring[:, 2], .004)
        tube(mesh, ring, .0055, [.34, .28, .17], 'cord', 6, caps=False)
    return mesh


def saddlebags(rng, tone=(.105, .060, .034)):
    """Two leather bags on a broad strap, thrown over a rail along x at zero."""
    mesh = Mesh()
    hide = kit.paint(tone, rng, 1, .14, .04)[0]
    t = np.linspace(-1., 1., 25)
    y = .055*np.tanh(t*6.)+.05*t
    z = .014-.30*np.maximum(abs(t)-.06, 0.)
    s = np.linspace(-.17, .17, 6)
    q = np.stack([np.broadcast_to(s[:, None], (6, 25)), np.broadcast_to(y, (6, 25)), np.broadcast_to(z, (6, 25))], -1)
    cloth(mesh, q, hide*1.1, 'hide', .006, .6)
    for side in (-1., 1.):
        bag = Mesh()
        pillow(bag, [0., 0., .06], [.17, .185, .075], hide, rng, dent=False, kind='hide')
        flap = np.meshgrid(np.linspace(-.165, .165, 9), np.linspace(-.19, .02, 9), indexing='ij')
        lid = np.stack([flap[0], flap[1], .118-.35*(flap[1]+.09)**2-1.2*flap[0]**2+.008], -1)
        cloth(bag, lid, hide*.8, 'hide', .005, .6)
        for x in (-.08, .08):
            kit.beams(bag, [[x, -.17, .128]], [[x, .07, .124]], .02, .004, hide*.6, rng, cuts=3, edge=.001, kind='hide', rough=.6)
            kit.boxes(bag, [[x, .03, .131]], [.016, .013, .003], IRON, rng, bevel=.001, kind='iron', rough=.5)
        # it hangs with its upper edge at the strap
        v, f = bag.arrays()
        v = v.copy()
        c = v[:, :3].copy()
        n = v[:, 3:6].copy()
        v[:, 1], v[:, 2] = side*(.055+c[:, 2]), -.42-c[:, 1]
        v[:, 4], v[:, 5] = side*n[:, 2], -n[:, 1]
        mesh.parts.append(v), mesh.faces.append((f if side > 0. else f[:, ::-1])+np.uint32(mesh.count))
        mesh.count += len(v)
    return mesh


def scrip(rng, tone=(.16, .10, .055)):
    """A traveller's bag on its strap, hung from a peg at the origin."""
    mesh = Mesh()
    hide = kit.paint(tone, rng, 1, .15, .04)[0]
    for s in (-1., 1.):
        p = np.array([[0., 0., .006], [s*.05, 0., -.10], [s*.10, 0., -.42]])
        kit.beams(mesh, p[:-1], p[1:], .024, .004, hide*.8, rng, up=-Y, cuts=2, edge=.001, kind='hide', rough=.6)
    bag = Mesh()
    pillow(bag, [0., 0., .03], [.115, .125, .04], hide, rng, dent=False, kind='hide')
    flap = np.meshgrid(np.linspace(-.118, .118, 9), np.linspace(-.128, .02, 7), indexing='ij')
    cloth(bag, np.stack([flap[0], flap[1], .078-.9*flap[0]**2-1.4*(flap[1]+.05)**2], -1), hide*.85, 'hide', .004, .6)
    v, f = bag.arrays()
    v = v.copy()
    c, n = v[:, :3].copy(), v[:, 3:6].copy()
    v[:, 1], v[:, 2] = -c[:, 2]+.02, -.52-c[:, 1]
    v[:, 4], v[:, 5] = -n[:, 2], -n[:, 1]
    mesh.parts.append(v), mesh.faces.append(f+np.uint32(mesh.count))
    mesh.count += len(v)
    return mesh


def hat(rng, tone=(.12, .095, .07), straw=False):
    """A broad hat of felt or straw, lying on its brim."""
    mesh = Mesh()
    r = rng.uniform(.165, .19)
    line = [(r, .012), (r*.99, .016), (r*.80, .010), (.108, .012), (.103, .03), (.098, .075), (.080, .108), (.045, .122), (0., .125)]
    kit.turned(mesh, [0., 0., 0.], line, kit.paint([.38, .30, .15] if straw else tone, rng, 1, .1, .03)[0], 'straw' if straw else 'wool',
               30, .9, soft=True, wobble=.03)
    kit.turned(mesh, [0., 0., .024], [(.107, 0.), (.108, .012)], np.array([.10, .035, .025]), 'wool', 30, .9)
    return mesh


def boots(rng, tone=(.075, .046, .028), high=.25):
    """A pair as somebody has pulled them off."""
    mesh = Mesh()
    hide = kit.paint(tone, rng, 1, .14, .04)[0]
    for s in (-1., 1.):
        one = Mesh()
        foot = np.array([[0., .058, .034], [0., .050, .034], [0., .02, .036], [0., -.05, .036], [0., -.11, .034], [0., -.155, .028], [0., -.180, .023], [0., -.192, .020]])
        tube(one, foot, [.010, .025, .036, .040, .046, .039, .024, .008], hide, 'plain', 14, .52, squash=[.9, .9, 1., .95, .72, .60, .62, .6], rng=rng)
        # a turned shoe has one thin sole, sewn on from within
        sole = foot[1:]*[1., 1.02, 0.]+[0., 0., .006]
        tube(one, sole, [.018, .034, .036, .047, .042, .027, .006], hide*.55, 'plain', 12, .7, squash=[.32, .17, .16, .13, .14, .22, .9])
        slump = rng.uniform(-.05, .05, 2)
        t = np.linspace(0., 1., 8)
        shaft = np.stack([slump[0]*t**2, .018+.012*t+slump[1]*t**2, .045+(high-.045)*t], 1)
        tube(one, shaft, .043+.014*t+.004*np.sin(9.*t+rng.uniform(0., 6.)), hide*1.05, 'plain', 14, .52, caps=False, rng=rng)
        tube(one, shaft[2:], (.043+.014*t[2:])*.88, hide*.25, 'plain', 14, .9, caps=False)
        kit.turned(one, [shaft[-1, 0], shaft[-1, 1], shaft[-1, 2]-.05], [(.05, 0.), (0., 0.)], [.01, .007, .005], 'plain', 12)
        # smooth leather, darker where it creased and scuffed pale at the toes
        v, _ = one.arrays()
        q = v[:, :3]+rng.uniform(0., 9., 3)
        v[:, 6:9] *= np.exp(.55*(noise(q*[1., 1., 2.], .045, 71)-.5)+.35*(noise(q*[.4, 1., 3.], .016, 72)-.5)+.22*np.clip((-.13-v[:, 1])/.05, 0., 1.))[:, None]
        turn = rng.normal(0., .22)
        mesh.join(one.placed([s*.088+rng.normal(0., .015), rng.normal(0., .03), 0.], [np.cos(turn), np.sin(turn)]))
    return mesh


# vessels

def laver(rng):
    """A pot of bronze with two spouts that hangs by its bail from the hook at
    the origin. Tipping it lets water run over the hands."""
    mesh = Mesh()
    tone = kit.paint(BRONZE, rng, 1, .1, .03)[0]
    z = -.46
    line = [(0., 0.), (.05, .004), (.092, .035), (.110, .078), (.104, .115), (.078, .145), (.066, .165), (.068, .195), (.082, .222),
            (.086, .228), (.078, .230), (.062, .196)]
    kit.turned(mesh, [0., 0., z], line, tone, 'latten', 28, .42, soft=True)
    for h in (.104, .172):
        r = np.interp(h, [q[1] for q in line[:10]], [q[0] for q in line[:10]])
        kit.turned(mesh, [0., 0., z+h-.004], [(r, 0.), (r+.004, .004), (r, .008)], tone*1.15, 'latten', 28, .38)
    for s in (-1., 1.):
        p = np.array([[s*.095, 0., .085], [s*.135, 0., .098], [s*.160, 0., .130], [s*.168, 0., .165], [s*.182, 0., .186], [s*.196, 0., .180]])
        tube(mesh, p+[0., 0., z], [.019, .015, .012, .011, .012, .013], tone, 'latten', 10, .42)
        kit.boxes(mesh, [[s*.080, 0., z+.236]], [.007, .010, .018], tone, rng, bevel=.003, kind='latten', rough=.42)
    a = np.linspace(0., np.pi, 13)
    tube(mesh, np.stack([.082*np.cos(a), 0*a, z+.245+.135*np.sin(a)], 1), .0062, IRON, 'iron', 7, .55)
    # links up to the hook
    y = z+.38
    k = 0
    while y < -.012:
        b = np.linspace(0., 2*np.pi, 11)
        ring = np.stack([.010*np.cos(b)*(k % 2 == 0), .010*np.cos(b)*(k % 2 == 1), y+.012+.018*np.sin(b)], 1)
        tube(mesh, ring, .0028, IRON, 'iron', 6, .55, caps=False)
        y += .029
        k += 1
    return mesh


def basin(rng, wide=.19, tone=None, water=True):
    """A shallow bowl of beaten latten or pewter for washing hands."""
    mesh = Mesh()
    tone = kit.paint(BRONZE*1.2 if tone is None else tone, rng, 1, .08, .03)[0]
    line = [(0., 0.), (.62, .0), (.70, .03), (.86, .22), (.94, .30), (1.12, .33), (1.14, .345), (1.11, .355), (.93, .335), (.82, .22),
            (.64, .06), (0., .05)]
    kit.turned(mesh, [0., 0., 0.], np.array(line)*[wide, wide], tone, 'latten', 32, .40, soft=True)
    if water:
        kit.turned(mesh, [0., 0., .16*wide], [(.765*wide, 0.), (0., 0.)], [.055, .052, .042], 'plain', 24, .04)
    return mesh


def cup(rng, high=.085, r=.036, tone=None, kind='timber'):
    """A small drinking vessel of turned ash or of clay."""
    high, r = high*rng.uniform(.92, 1.08), r*rng.uniform(.93, 1.07)
    mesh = Mesh()
    clay = kind == 'clay'
    tone = tone if tone is not None else ([.33, .165, .09] if clay else [.33, .24, .14])
    line = np.array([(0., 0.), (.62, 0.), (.70, .04), (.92, .35), (1., .72), (.97, 1.), (.90, 1.), (.90, .70), (.60, .12), (0., .10)])
    kit.turned(mesh, [0., 0., 0.], line*[r, high], kit.paint(tone, rng, 1, .14, .03)[0], 'clay' if clay else 'timber', 18,
               .75 if clay else .6, soft=True, wobble=.012)
    if rng.random() < .6:
        kit.turned(mesh, [0., 0., .62*high], [(.93*r, 0.), (0., 0.)], [.085, .045, .014], 'plain', 16, .08)
    return mesh


def dish(rng, r=.12, tone=None, kind='plain'):
    """A flat dish or saucer of pewter or wood."""
    mesh = Mesh()
    line = np.array([(0., .0), (.60, 0.), (.68, .02), (.80, .12), (1., .16), (1.01, .175), (.99, .185), (.78, .155), (.62, .05), (0., .045)])
    tone = kit.paint(PEWTER if tone is None else tone, rng, 1, .08, .02)[0]
    kit.turned(mesh, [0., 0., 0.], line*[r, r], tone, kind, 26, .34 if kind == 'plain' else .6, soft=True)
    return mesh


def trencher(rng, bread=True, r=.085):
    """A slab of stale bread or a square of wood that serves as a plate."""
    mesh = Mesh()
    if bread:
        a = np.linspace(0., 2*np.pi, 25)
        far = r*(1.+.05*np.sin(2.*a+rng.uniform(0., 6.))+.02*rng.normal(0., 1., 25))
        far[-1] = far[0]
        crust, crumb = np.array([.21, .115, .05]), np.array([.42, .31, .17])
        way = np.stack([np.cos(a), np.sin(a), 0*a], 1)
        p = np.stack([far[:, None]*way, 1.02*far[:, None]*way+UP*.021])
        mesh.add(p, np.broadcast_to(way, p.shape), p[..., :2], np.broadcast_to(crust, p.shape), 'dough', grid(2, 25, True), .9)
        rings = np.linspace(0., 1.02, 7)
        q = np.stack([rings[:, None]*far*np.cos(a), rings[:, None]*far*np.sin(a), .021+.003*np.sin(rings[:, None]*7.+3.*a)*rings[:, None]], -1)
        wet = noise(q.reshape(-1, 3)+rng.uniform(0., 90., 3), .05).reshape(q.shape[:2])
        shade = crumb*(1.-.55*smooth((wet-.45)/.2))[..., None]
        shade[-1] = crust
        mesh.add(q, np.broadcast_to(UP, q.shape), q[..., :2], shade, 'dough', grid(7, 25), .8)
    else:
        w = r*1.05
        kit.boxes(mesh, [[0., 0., .007]], [w, w, .007], wood('ash', rng), rng, bevel=.003, kind='timber', rough=.6)
        kit.turned(mesh, [0., 0., .0143], [(w*.78, 0.), (0., 0.)], wood('ash', rng)*.75, 'timber', 24, .5)
    return mesh


def knife(rng, long=.21):
    """A plain knife with a handle of wood or horn, lying on its side."""
    mesh = Mesh()
    half = .5*long
    blade = np.array([[0., -.008, .004], [half*.75, -.009, .004], [half*1.12, .002, .004], [half*.8, .009, .004], [0., .009, .004]])
    kit.flat(mesh, blade, [.30, .30, .295], 'plain', .22)
    kit.flat(mesh, blade[::-1]-UP*.002, [.30, .30, .295], 'plain', .22)
    tube(mesh, [[0., 0., .007], [-.03, 0., .008], [-.07, 0., .008], [-.094, 0., .007], [-.098, 0., .007]], [.0075, .0088, .0085, .0095, .005],
         [[.10, .06, .035], [.33, .28, .19]][int(rng.integers(2))], 'plain', 9, .45)
    return mesh


def spoon(rng, long=.17):
    mesh = Mesh()
    tone = wood('ash', rng)
    t = np.linspace(0., 1., 7)
    tube(mesh, np.stack([t*long, 0*t, .006+.010*np.sin(t*np.pi*.5)], 1), .0036-.0008*t, tone, 'timber', 7, .55)
    kit.turned(mesh, [-.022, 0., .0], [(0., .001), (.016, .004), (.023, .013), (.021, .013), (.013, .006), (0., .004)], tone, 'timber', 16, .55, soft=True)
    return mesh


def wedge(rng, r=.10, high=.06, sweep=.9):
    """A piece of cheese."""
    mesh = Mesh()
    a = np.linspace(0., sweep, 9)
    ring = np.stack([r*np.cos(a), r*np.sin(a), 0*a], 1)
    rind, inside = np.array([.40, .29, .12]), np.array([.60, .49, .26])
    p = np.stack([ring, ring+UP*high])
    mesh.add(p, np.broadcast_to(np.stack([np.cos(a), np.sin(a), 0*a], 1), p.shape), p[..., 1:], np.broadcast_to(rind, p.shape), 'dough',
             grid(2, 9, True), .75)
    top = np.concatenate([[[0., 0., high]], ring+UP*high])
    kit.flat(mesh, top, rind*1.1, 'dough', .75)
    kit.flat(mesh, [[0., 0., 0.], ring[0], ring[0]+UP*high, [0., 0., high]], inside, 'plain', .5)
    kit.flat(mesh, [[0., 0., high], ring[-1]+UP*high, ring[-1], [0., 0., 0.]], inside, 'plain', .5)
    return mesh


def bones(rng, many=5):
    """What is left of the meat."""
    mesh = Mesh()
    for _ in range(many):
        a = rng.uniform(0., 6.28)
        at = np.array([*rng.normal(0., .035, 2), .008+rng.uniform(0., .012)])
        way = np.array([np.cos(a), np.sin(a), rng.normal(0., .08)])*rng.uniform(.025, .05)
        t = np.linspace(-1., 1., 7)
        bent = np.cross(way, UP)*.25
        tube(mesh, at+t[:, None]*way+(1.-t**2)[:, None]*bent, np.array([.0068, .0060, .0040, .0036, .0040, .0062, .0070]),
             kit.paint([.52, .43, .30], rng, 1, .1, .03)[0], 'plain', 8, .5)
    return mesh


def crumbs(mesh, at, rng, wide=.12, many=26, tone=(.36, .25, .13)):
    p = np.asarray(at, float)+np.concatenate([rng.normal(0., .5*wide, (many, 2)), np.zeros((many, 1))+.0012], 1)
    street.lumps(mesh, p, rng.uniform(.0012, .0045, many), kit.paint(tone, rng, many, .25, .05), rng, .7, 'plain')


def tallies(rng, many=7):
    """Split hazel sticks with notches for what somebody owes, on a cord
    from the origin."""
    mesh = Mesh()
    for k in range(many):
        a = rng.normal(0., .17)
        way = np.array([np.sin(a), 0., -np.cos(a)])
        o = np.array([.002*k-.006, -.008-.004*k, -.05])
        long = rng.uniform(.13, .21)
        kit.rods(mesh, [[0., -.004, 0.]], [o], .0012, [.34, .28, .17], 'cord', 4)
        tone = kit.paint([.38, .29, .17], rng, 1, .14, .03)[0]
        kit.beams(mesh, [o], [o+way*long], .013, .008, tone, rng, up=-Y, cuts=2, edge=.002)
        for h in np.sort(rng.uniform(.03, long-.02, int(rng.integers(3, 9)))):
            c = o+way*h-Y*.0043
            side = np.cross(way, Y)
            kit.flat(mesh, [c-side*.0062-way*.0011, c+side*.0062-way*.0011, c+side*.0062+way*.0011, c-side*.0062+way*.0011][::-1], tone*.2, 'plain', 1.)
    return mesh


# lights

def candle(mesh, at, rng, high=.12, r=.0105, tone=TALLOW, burnt=True):
    """Tallow or wax with its wick, and what has run down."""
    at = np.asarray(at, float)
    tone = kit.paint(tone, rng, 1, .06, .02)[0]
    line = [(r*1.02, 0.), (r, .3*high), (r*.97, .8*high), (r*.90, high-.003), (r*.70, high-.0005), (r*.3, high-.003), (0., high-.003)]
    kit.turned(mesh, at, line, tone, 'plain', 14, .36, soft=True, wobble=.02)
    kit.rods(mesh, [at+UP*(high-.004)], [at+UP*(high+.009)+X*.002], .0011, [.02, .018, .016], 'cord', 5)
    if burnt:
        for _ in range(int(rng.integers(2, 5))):
            a = rng.uniform(0., 6.28)
            way = np.array([np.cos(a), np.sin(a), 0.])
            long = rng.uniform(.2, .8)*high
            t = np.linspace(0., 1., 5)
            tube(mesh, at+way*(r*1.0)+UP*(high-.004-long*t)[:, None], np.array([.0016, .0024, .0026, .0032, .0040]), tone*1.05, 'plain', 6, .3)


def pricket(rng, high=.30, lit=True, wax=False, light=None):
    """An iron candlestick on three feet: a pan and a spike."""
    mesh = Mesh()
    iron = np.array(IRON)*rng.uniform(.8, 1.1)
    a = np.arange(3)*2*np.pi/3+rng.uniform(0., 2.)
    for q in a:
        w = np.array([np.cos(q), np.sin(q), 0.])
        tube(mesh, [w*.078+UP*.004, w*.066+UP*.012, w*.034+UP*.052, w*.006+UP*.075], .0048, iron, 'iron', 7, .6)
    tube(mesh, [[0., 0., .07], [0., 0., .5*high], [0., 0., high]], [.0062, .0052, .0056], iron, 'iron', 8, .6)
    kit.turned(mesh, [0., 0., .5*high], [(.005, 0.), (.011, .006), (.005, .012)], iron, 'iron', 10, .6)
    kit.turned(mesh, [0., 0., high], [(0., 0.), (.030, .002), (.036, .010), (.033, .010), (.027, .005), (0., .004)], iron, 'iron', 18, .6)
    if lit:
        candle(mesh, [0., 0., high+.004], rng, light or rng.uniform(.05, .13), tone=WAX if wax else TALLOW)
    else:
        kit.rods(mesh, [[0., 0., high]], [[0., 0., high+.04]], .0030, iron, 'iron', 6, .6, tip=.2)
    return mesh


def sconce(rng):
    """A spike driven into a post, with a candle on it. The post is behind it
    at positive y."""
    mesh = Mesh()
    tube(mesh, [[0., .02, -.03], [0., -.05, -.032], [0., -.10, -.02], [0., -.105, .0]], .0055, IRON, 'iron', 7, .6)
    kit.turned(mesh, [0., -.105, 0.], [(0., 0.), (.026, .001), (.030, .007), (0., .004)], IRON, 'iron', 14, .6)
    candle(mesh, [0., -.105, .003], rng, rng.uniform(.045, .10))
    return mesh


def branch(rng, reach=.30, drop=.70):
    """Two bars of iron crossed, with a spike at each end, on a chain from the
    origin."""
    mesh = Mesh()
    z = -drop
    for k in range(int((drop-.16)/.052)):
        b = np.linspace(0., 2*np.pi, 11)
        ring = np.stack([.013*np.cos(b)*(k % 2 == 0), .013*np.cos(b)*(k % 2), -.026-.052*k+.031*np.sin(b)], 1)
        tube(mesh, ring, .0034, IRON, 'iron', 6, .6, caps=False)
    tube(mesh, [[0., 0., z+.16], [0., 0., z+.08], [0., 0., z-.02]], .007, IRON, 'iron', 8, .6)
    turn = rng.uniform(0., .8)
    for q in np.arange(4)*.5*np.pi+turn:
        w = np.array([np.cos(q), np.sin(q), 0.])
        kit.beams(mesh, [[0., 0., z]], [w*reach+UP*z], .016, .010, IRON, rng, cuts=2, edge=.002, kind='iron', rough=.6)
        kit.turned(mesh, w*reach+UP*(z+.006), [(0., 0.), (.028, .001), (.033, .009), (0., .004)], IRON, 'iron', 14, .6)
        if rng.random() < .8:
            candle(mesh, w*reach+UP*(z+.010), rng, rng.uniform(.03, .11))
    return mesh


def lantern_hook(mesh, at, up):
    """An iron from the timber above down to the grip of a lantern."""
    at = np.asarray(at, float)
    tube(mesh, [at+UP*up, at+UP*.03, at+UP*.004+X*.004, at-UP*.008+X*.012, at+UP*.004+X*.022, at+UP*.018+X*.022], .0042, IRON, 'iron', 7, .6)


# at the hearth

def tongs(rng, long=.62):
    """Fire tongs lying flat."""
    mesh = Mesh()
    for s in (-1., 1.):
        p = np.array([[0., s*.004, .007], [.08, s*.020, .007], [.6*long, s*.016, .007], [.9*long, s*.028, .007], [long, s*.010, .007]])
        tube(mesh, p, [.0065, .0055, .0050, .0055, .0070], np.array(IRON)*.9, 'iron', 7, .6)
    return mesh


def trivet(rng, high=.17, r=.13):
    """A ring on three legs that a pan stands on over the embers."""
    mesh = Mesh()
    a = np.linspace(0., 2*np.pi, 25)
    tube(mesh, np.stack([r*np.cos(a), r*np.sin(a), 0*a+high], 1), .0062, np.array(IRON)*.7, 'iron', 7, .75, caps=False)
    for q in np.arange(3)*2*np.pi/3+.4:
        w = np.array([np.cos(q), np.sin(q), 0.])
        tube(mesh, [w*r+UP*high, w*(r+.012)+UP*.5*high, w*(r+.03)+UP*.004], .0055, np.array(IRON)*.7, 'iron', 7, .75)
    return mesh


def bellows(rng):
    """Two boards and a hide, with a nozzle of iron. It lies on its side."""
    mesh = Mesh()
    a = np.linspace(0., 2*np.pi, 25)[:-1]
    x = .115*np.cos(a)*(1.+.25*np.cos(a))
    y = .085*np.sin(a)*(1.+.12*np.cos(a))
    tone = wood('elm', rng)
    for z, out in ((.012, -1.), (.072, 1.)):
        p = np.stack([x, y, 0*x+z+out*.008], 1)
        kit.flat(mesh, p if out > 0. else p[::-1], tone, 'timber', .6)
        q = np.stack([np.append(x, x[0]), np.append(y, y[0]), np.zeros(25)], 1)
        ring = np.stack([q+UP*(z-.008), q+UP*(z+.008)])
        side = np.broadcast_to(unit(np.append(np.stack([np.cos(a), np.sin(a), 0*a], 1), [[1., 0., 0.]], 0)), ring.shape)
        mesh.add(ring, side, ring[..., :2], np.broadcast_to(tone*.8, ring.shape), 'timber', grid(2, 25, True), .7)
    b = np.linspace(0., 2*np.pi, 49)
    t = np.linspace(0., 1., 7)
    far = 1.-.10*np.abs(np.sin(t*2.*np.pi))[:, None]
    r = np.stack([.112*np.cos(b)*(1.+.25*np.cos(b))*far, .083*np.sin(b)*(1.+.12*np.cos(b))*far, np.repeat((.018+.048*t)[:, None], 49, 1)], -1)
    mesh.add(r, unit(np.stack([np.cos(b), np.sin(b), 0*b], 1))[None].repeat(7, 0), r[..., :2]*2., np.broadcast_to([.13, .08, .045], r.shape), 'hide',
             grid(7, 49, True), .7)
    tube(mesh, [[.14, 0., .042], [.20, 0., .038], [.31, 0., .030]], [.022, .013, .008], IRON, 'iron', 10, .6)
    for z in (.012, .072):
        tube(mesh, [[-.085, 0., z], [-.15, 0., z], [-.21, 0., z]], [.013, .012, .016], tone, 'timber', 8, .5, squash=.7)
    return mesh


def curfew(rng, r=.24):
    """A hood of clay that covers the embers at night, leaning on its edge."""
    mesh = Mesh()
    line = np.array([(1., 0.), (1.03, .02), (1., .10), (.88, .42), (.62, .72), (.30, .86), (0., .90)])*r
    kit.turned(mesh, [0., 0., 0.], line, kit.paint([.24, .125, .075], rng, 1, .1, .03)[0], 'clay', 26, .85, soft=True, wobble=.02)
    kit.turned(mesh, [0., 0., 0.], line[::-1]*[.95, .95], [.035, .028, .024], 'clay', 26, .95, soft=True)
    a = np.linspace(0., np.pi, 9)
    tube(mesh, np.stack([.085*np.cos(a), 0*a, .84*r+.055*np.sin(a)], 1), .015, [.22, .115, .07], 'clay', 9, .85)
    return mesh


def skillet(rng, r=.10):
    """A bronze pan on three short feet with a long handle."""
    mesh = Mesh()
    line = np.array([(0., .30), (.55, .32), (.90, .52), (1., .82), (1.04, 1.), (.98, 1.01), (.92, .82), (.80, .58), (0., .42)])*r
    kit.turned(mesh, [0., 0., 0.], line, BRONZE*.45, 'latten', 24, .6, soft=True)
    for q in np.arange(3)*2*np.pi/3:
        w = np.array([np.cos(q), np.sin(q), 0.])*r
        tube(mesh, [w*.62+UP*.40*r, w*.80], [.008, .010], BRONZE*.4, 'latten', 7, .6)
    tube(mesh, [[.98*r, 0., .85*r], [1.9*r, 0., 1.05*r], [3.2*r, 0., 1.15*r]], [.007, .006, .009], BRONZE*.5, 'latten', 7, .55)
    kit.turned(mesh, [0., 0., .66*r], [(.86*r, 0.), (0., 0.)], [.16, .095, .04], 'plain', 20, .12)
    return mesh


# what hangs in the smoke

def onions(rng, many=22):
    """A rope of onions from the origin down."""
    mesh = Mesh()
    p = np.array([[0., 0., 0.], [.004, 0., -.12], [-.004, 0., -.35], [0., 0., -.16-.028*many]])
    tube(mesh, p, .010, [.36, .28, .14], 'straw', 7)
    skins = [[.36, .20, .08], [.42, .28, .13], [.33, .13, .08]]
    for k in range(many):
        a = k*2.4+rng.normal(0., .2)
        r = rng.uniform(.026, .036)
        at = np.array([np.cos(a)*(.012+r), np.sin(a)*(.012+r), -.13-.028*k-r])
        kit.turned(mesh, at, np.array(market.BULB)*r, kit.paint(skins[int(rng.integers(3))], rng, 1, .14, .04)[0], 'fruit', 9, .4, soft=True)
    return mesh


def herbs(rng, tone=(.105, .115, .055), long=.40):
    """A bunch of dry herbs, head down."""
    mesh = Mesh()
    k = 70
    a, r = rng.uniform(0., 6.28, k), np.sqrt(rng.random(k))
    tie = np.stack([.012*r*np.cos(a), .012*r*np.sin(a), np.full(k, -.05)], 1)
    end = np.stack([.095*r*np.cos(a), .095*r*np.sin(a), -long*rng.uniform(.75, 1., k)], 1)
    top = tie+np.stack([.022*r*np.cos(a), .022*r*np.sin(a), rng.uniform(.03, .06, k)], 1)
    colour = kit.paint(np.array(tone)*1.2, rng, k, .2, .06)
    kit.rods(mesh, top, tie, .0014, colour, 'plain', 4)
    kit.rods(mesh, tie, end, .0013, colour, 'plain', 4)
    m = 420
    i = rng.integers(0, k, m)
    t = rng.uniform(.30, 1., (m, 1))
    p = tie[i]+(end[i]-tie[i])*t
    way = unit(rng.normal(0., 1., (m, 3))-UP*.8)
    side = unit(np.cross(way, rng.normal(0., 1., (m, 3))))
    s = rng.uniform(.010, .022, (m, 1))
    leaf = np.stack([p, p+way*s*.6+side*s*.35, p+way*s*1.4, p+way*s*.6-side*s*.35], 1)
    shade = kit.paint(tone, rng, m, .25, .08)
    kit.flat(mesh, leaf, shade, 'plain', .85)
    kit.flat(mesh, leaf[:, ::-1], shade*.85, 'plain', .85)
    kit.rods(mesh, [[0., 0., 0.]], [[0., 0., -.05]], .0022, [.34, .28, .17], 'cord', 5)
    kit.turned(mesh, [0., 0., -.058], [(.015, 0.), (.017, .006), (.015, .014)], [.34, .28, .17], 'cord', 10)
    return mesh


def flitch(rng, long=.74, wide=.33):
    """A side of bacon, brown with smoke, from its cord at the origin."""
    mesh = Mesh()
    n, m = 44, 29
    t, s = np.meshgrid(np.linspace(0., 1., n), np.linspace(-1., 1., m), indexing='ij')
    w = rng.uniform(0., 90., 3)
    # the back is straight, the belly was cut in a long curve
    left = -.5*wide*np.interp(t, [0., .03, .10, .5, .9, .97, 1.], [.16, .50, .72, .80, .86, .72, .55])
    right = .5*wide*np.interp(t, [0., .03, .10, .30, .6, .9, .97, 1.], [.16, .62, .92, 1.05, .98, 1.12, .95, .70])
    ragged = .010*(noise(np.stack([0*t, 0*t, t], -1).reshape(-1, 3)*3.+w, .12).reshape(t.shape)-.5)
    x = .5*(left+right)+.5*(right-left+4.*ragged)*s
    z = -.10-long*t-.035*s*np.sin(np.pi*t)
    edge = np.clip(1.-np.abs(s)**5, 0., 1.)*np.clip(1.-np.abs(2.*t-1.)**14, 0., 1.)
    thick = (.016+.008*s+.006*np.sin(5.*t+w[0]))*np.sqrt(edge)
    bend = .024*np.sin(2.4*t+rng.uniform(0., 6.))+.020*s*s-.010*s
    rib = .0035*np.sin(t*62.+3.*s)*np.exp(-((s+.25)/.45)**2)*(np.abs(t-.42) < .26)
    for face in (-1., 1.):
        q = np.stack([x, bend+face*(thick+(rib if face < 0. else 0.)), z], -1)
        normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))*face
        normal = normal if (normal[n//2, m//2, 1]*face) > 0. else -normal
        g = noise(q.reshape(-1, 3)*[1., 1., 2.5]+w, .16).reshape(s.shape)
        h = noise(q.reshape(-1, 3)+w[::-1], .05).reshape(s.shape)
        if face > 0.:
            tone = np.array([.135, .066, .026])*np.exp(.8*(g-.5)+.4*(h-.5))[..., None]
        else:
            # smoke has made the fat amber and the lean nearly black
            lean = smooth((g+.16*np.sin(9.*s+5.*t)-.46)/.10)[..., None]
            tone = np.array([.085, .030, .018])*lean+np.array([.225, .125, .050])*(1.-lean)
            tone = tone*np.exp(.7*(h-.5)-.5*np.abs(s)**3)[..., None]
        mesh.add(q, normal, np.stack([x, z], -1), tone, 'plain', grid(n, m, face < 0.), .38)
    tube(mesh, [[0., 0., .0], [.004, 0., -.05], [0., 0., -.12]], .0038, [.34, .28, .17], 'cord', 6)
    return mesh


def stockfish(rng, many=5):
    """Dried cod, tied by their tails."""
    mesh = Mesh()
    for k in range(many):
        long = rng.uniform(.42, .56)
        t = np.linspace(0., 1., 11)
        lean = rng.normal(0., .09)
        x0 = (k-.5*(many-1))*.055
        p = np.stack([x0+lean*t*long, .012*np.sin(3.*t+k)+.006*(k % 2), -.03-long*t], 1)
        wide = np.interp(t, [0., .06, .18, .5, .78, .9, 1.], [.030, .010, .016, .042, .050, .040, .012])
        tube(mesh, p, wide, kit.paint([.36, .285, .175], rng, 1, .12, .04)[0], 'hide', 10, .7, squash=np.interp(t, [0., .1, .6, 1.], [.18, .6, .34, .5]), rng=rng)
    tube(mesh, [[-.12, 0., 0.], [0., 0., -.02], [.12, 0., 0.]], .0035, [.34, .28, .17], 'cord', 5)
    return mesh


# games

def tables(rng, wide=.42):
    """The board for tables, which the French call trictrac, open between two
    players, with some of its men where they have been left."""
    mesh = Mesh()
    deep, rim = wide*.92, .016
    pale, dark, red = wood('ash', rng), wood('smoked', rng), np.array([.17, .045, .028])
    kit.boxes(mesh, [[0., 0., .006]], [.5*wide, .5*deep, .006], wood('elm', rng)*.8, rng, bevel=.002, kind='timber', rough=.5)
    for c, h in (([0., .5*deep-.5*rim, .018], [.5*wide, .5*rim, .012]), ([0., -.5*deep+.5*rim, .018], [.5*wide, .5*rim, .012]),
                 ([.5*wide-.5*rim, 0., .018], [.5*rim, .5*deep, .012]), ([-.5*wide+.5*rim, 0., .018], [.5*rim, .5*deep, .012]),
                 ([0., 0., .018], [.5*rim, .5*deep, .012])):
        kit.boxes(mesh, [c], h, dark*1.3, rng, bevel=.002, kind='timber', rough=.45)
    step = (.5*wide-1.5*rim)/6.
    place = []
    for half in (-1., 1.):
        for i in range(6):
            x = half*(.75*rim+step*(i+.5))
            for s in (-1., 1.):
                foot, tip = s*(.5*deep-rim), s*.045
                q = np.array([[x-.46*step, foot, .0126], [x+.46*step, foot, .0126], [x, tip, .0126]])
                kit.flat(mesh, q if s < 0. else q[::-1], pale if (i+(half > 0)+(s > 0)) % 2 else red, 'timber', .5)
                place.append((x, s, foot))
    men = rng.permutation(len(place))[:9]
    for k, m in enumerate(men):
        x, s, foot = place[m]
        tone = np.array([.44, .38, .27]) if k % 2 else np.array([.045, .030, .024])
        for j in range(int(rng.integers(1, 5))):
            at = [x+rng.normal(0., .001), foot-s*(.5*step+j*step*.98), .0128]
            kit.turned(mesh, at, [(.45*step, 0.), (.47*step, .002), (.47*step, .006), (.43*step, .008), (.30*step, .0075), (.28*step, .006), (0., .006)],
                       kit.paint(tone, rng, 1, .1, .02)[0], 'plain', 16, .4, soft=True)
    for at in ((.06, .01), (.085, -.012)):
        kit.boxes(mesh, [[*at, .0185]], [.0055, .0055, .0055], [.55, .49, .37], rng, kit.heading([np.cos(at[0]*50.), np.sin(at[0]*50.)]), .0012, 'plain', .4)
    return mesh


def merels(mesh, at, size, rng, turn=0.):
    """Nine men's morris, cut into a board with a knife, and its pebbles."""
    at = np.asarray(at, float)
    c, s = np.cos(turn), np.sin(turn)
    put = lambda q: at+np.array([[c*x-s*y, s*x+c*y, .0008] for x, y in q])
    line = lambda a, b: kit.beams(mesh, put([a]), put([b]), .0022, .0006, [.030, .022, .016], rng, cuts=1, edge=.0002, wander=.0004, kind='plain')
    for r in (1., .66, .33):
        q = np.array([[-r, -r], [r, -r], [r, r], [-r, r], [-r, -r]])*size
        for a, b in zip(q[:-1], q[1:]):
            line(a, b)
    for a in ((1., 0.), (-1., 0.), (0., 1.), (0., -1.)):
        line(np.array(a)*size*.33, np.array(a)*size)
    spots = [(r*i, r*j) for r in (1., .66, .33) for i in (-1, 0, 1) for j in (-1, 0, 1) if (i, j) != (0, 0)]
    some = rng.permutation(len(spots))[:9]
    p = put(np.array(spots)[some]*size)+UP*.003
    tone = np.where((np.arange(9) % 2)[:, None] > 0, [.40, .37, .31], [.10, .085, .07])
    street.lumps(mesh, p, np.full(9, .0085), tone, rng, .55, 'plain', .6)


def mug_marks(mesh, at, rng, many=4, wide=.5):
    """Rings that wet vessels have left on a board."""
    for _ in range(many):
        c = np.asarray(at, float)+np.array([rng.uniform(-.5, .5)*wide*2.2, rng.uniform(-.5, .5)*wide*.7, .0007])
        a = np.linspace(rng.uniform(0., 3.), rng.uniform(5., 6.8), 20)
        r = rng.uniform(.028, .045)
        inner = np.stack([(r-.0022)*np.cos(a), (r-.0022)*np.sin(a), 0*a], 1)+c
        outer = np.stack([(r+.0022)*np.cos(a), (r+.0022)*np.sin(a), 0*a], 1)+c
        q = np.stack([inner, outer])
        mesh.add(q, np.broadcast_to(UP, q.shape), q[..., :2], np.broadcast_to([.10, .07, .045], q.shape), 'plain', grid(2, 20, True), .5)


# the floor

def rushes(mesh, p, rng, lift, long=(.16, .42), fresh=0., wide=.0042):
    """Cut rushes and straw lying as they were strewn and trodden, one at each
    point. lift gives the height of the floor."""
    k = len(p)
    if not k:
        return
    yaw = rng.uniform(0., 2*np.pi, k)
    half = .5*rng.uniform(*long, k)
    bend = rng.normal(0., .35, k)
    t = np.array([-1., -.33, .33, 1.])
    a = yaw[:, None]+bend[:, None]*t
    x = p[:, :1]+half[:, None]*t*np.cos(a)
    y = p[:, 1:2]+half[:, None]*t*np.sin(a)
    z = lift(x.ravel(), y.ravel()).reshape(x.shape)+rng.uniform(.0015, .010, (k, 1))+np.abs(rng.normal(0., .006, (k, 4)))
    side = np.stack([-np.sin(a), np.cos(a), 0*a], -1)*(.5*wide*rng.uniform(.6, 1.3, (k, 1, 1)))
    c = np.stack([x, y, z], -1)
    # two sides like a roof, so that it catches the light as something round
    q = np.stack([c-side, c+UP*(.35*wide), c+side], 2)
    n = np.stack([unit(-side)*.75+UP*.65, np.broadcast_to(UP, c.shape), unit(side)*.75+UP*.65], 2)
    straw, green, dirt = np.array([.34, .265, .125]), np.array([.20, .215, .085]), np.array([.135, .100, .062])
    pick = rng.random((k, 1))
    tone = np.where(pick < fresh, green, np.where(pick < fresh+.45*(1.-fresh), dirt, straw))*np.exp(rng.normal(0., .2, (k, 1)))
    i = np.arange(3)
    f = []
    for j in i:
        for s in range(2):
            o = j*3+s
            f += [[o, o+3, o+4], [o, o+4, o+1]]
    f = np.array(f)[:, ::-1]
    uv = np.stack([np.zeros(q.shape[:-1]), np.zeros(q.shape[:-1])], -1)
    mesh.add(q, unit(n), uv, np.broadcast_to(tone[:, None, None], q.shape), 'plain', f[None]+np.arange(k)[:, None, None]*12, .72)


def chaff(mesh, p, size, tone, rng):
    """Husks and bits of straw, small enough that a flake does for each."""
    k = len(p)
    a, lean = rng.uniform(0., 2*np.pi, k), rng.uniform(-.45, .45, (k, 1))
    way = np.stack([np.cos(a), np.sin(a), 0*a], 1)
    long = way*rng.uniform(1., 2.6, (k, 1))*np.asarray(size)[:, None]
    side = (np.stack([-way[:, 1], way[:, 0], 0*a], 1)+UP*lean)*(np.asarray(size)[:, None]*.62)
    q = np.asarray(p)[:, None]+UP*.0006+np.stack([-long-.3*side, .15*long-side, long+.25*side, -.2*long+side], 1)
    q[..., 2] = np.maximum(q[..., 2], np.asarray(p)[:, None, 2]+.0003)
    n = unit(np.cross(q[:, 2]-q[:, 0], q[:, 3]-q[:, 1]))
    mesh.add(q, np.broadcast_to(n[:, None], q.shape), np.zeros((k, 4, 2)), np.broadcast_to(tone[:, None], q.shape), 'plain',
             np.array([[0, 1, 2], [0, 2, 3]])[None]+np.arange(k)[:, None, None]*4, .85)


def righted(mesh):
    """Turns every face whose corners look the other way."""
    v, f = mesh.arrays()
    p, n = v[:, :3], v[:, 3:6]
    out = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
    wrong = np.einsum('ij,ij->i', out, n[f].sum(1)) < 0.
    f[wrong] = f[wrong][:, ::-1]
    return mesh
