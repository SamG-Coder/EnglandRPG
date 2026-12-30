"""What hangs over the doors of York so that nobody has to ask.

Every open shop has a carved and painted piece of its trade on a pole over the
street, big enough to be known from the other end of a row, and some houses
that sell ale have a bush on a stake. docs/history/york.md says what is known
of either: the bush is E, the pieces are C. A piece hangs so high that a rider
passes below it."""
import numpy as np

import kit
import weeds
import stock
import street
from furniture import X, Y
from kit import OAK, UP

REACH = 1.22                     # of the pole from the wall, less than London allowed
LOW = 2.55                       # nothing hangs lower over the street
THICK = .034
IRON, STEEL = np.array([.055, .055, .060]), np.array([.40, .41, .42])
MADDER, WELD, WOAD = np.array([.36, .055, .035]), np.array([.52, .36, .075]), np.array([.060, .115, .25])
CHALK, SOOT, LATTEN = np.array([.72, .69, .60]), np.array([.045, .038, .032]), np.array([.50, .34, .11])


def ears(q):
    """The triangles of an outline that goes round against the clock."""
    q = np.asarray(q, float)
    cross = lambda a, b, c: (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    left, out = list(range(len(q))), []
    while len(left) > 3:
        for k in range(len(left)):
            i, j, l = left[k-1], left[k], left[(k+1) % len(left)]
            a, b, c = q[i], q[j], q[l]
            if cross(a, b, c) <= 1e-12:
                continue
            others = (q[m] for m in left if m not in (i, j, l))
            if any(cross(a, b, p) >= 0. and cross(b, c, p) >= 0. and cross(c, a, p) >= 0. for p in others):
                continue
            out.append((i, j, l))
            left.pop(k)
            break
        else:
            raise ValueError('the outline crosses itself')
    return np.array(out+[tuple(left)])


def board(mesh, outline, tone, thick=THICK, kind='timber', rough=.62, soft=.007):
    """A piece sawn from a board, with broken edges. Its outline is given from
    the wall outwards and upwards, and it looks both ways along the street."""
    q = np.asarray(outline, float)
    a, b = q, np.roll(q, -1, 0)
    if ((a[:, 0]*b[:, 1]-b[:, 0]*a[:, 1]).sum()) < 0.:
        q = q[::-1]
    tri, k = ears(q), len(q)
    e = kit.unit(np.roll(q, -1, 0)-q)
    side = np.stack([e[:, 1], -e[:, 0]], 1)                       # out of the edge that begins there
    corner = kit.unit(side+np.roll(side, 1, 0))
    inner = q-corner*soft
    at = lambda p, x: np.stack([np.full(len(p), x), -p[:, 0], p[:, 1]], 1)
    lead = lambda d: np.stack([np.zeros(len(d)), -d[:, 0], d[:, 1]], 1)
    tone, uv = np.asarray(tone, float), q*1.
    for s in (1., -1.):
        # seen from +x the outline runs the other way round
        mesh.add(at(inner, s*thick/2), np.tile(X*s, (k, 1)), uv+s*.37, np.tile(tone, (k, 1)), kind,
                 tri[:, ::-1] if s > 0. else tri, rough)
        i = np.arange(k)
        j = (i+1) % k
        p = np.concatenate([at(inner, s*thick/2), at(q, s*(thick/2-soft))])
        n = np.concatenate([kit.unit(X*s*.8+lead(corner)*.6), kit.unit(X*s*.3+lead(corner))])
        f = np.concatenate([np.stack([i, i+k, j+k], 1), np.stack([i, j+k, j], 1)])
        mesh.add(p, n, np.concatenate([uv, uv+.01]), np.tile(tone*1.06, (2*k, 1)), kind, f if s < 0. else f[:, ::-1], rough)
    i = np.arange(k)
    p = np.stack([at(a_, x) for a_, x in ((q, -thick/2+soft), (np.roll(q, -1, 0), -thick/2+soft),
                                          (np.roll(q, -1, 0), thick/2-soft), (q, thick/2-soft))], 1)
    n = np.repeat(lead(side)[:, None], 4, 1)
    run = np.cumsum(np.r_[0., np.linalg.norm(np.roll(q, -1, 0)-q, axis=1)])
    uv = np.stack([np.stack([run[:-1], i*0.], 1), np.stack([run[1:], i*0.], 1), np.stack([run[1:], i*0.+thick], 1),
                   np.stack([run[:-1], i*0.+thick], 1)], 1)
    f = (np.array([[0, 2, 1], [0, 3, 2]])[None]+4*i[:, None, None]).reshape(-1, 3)
    mesh.add(p, n, uv, np.tile(tone*.82, (4*k, 1)), kind, f, rough)


def curve(points, n=5, closed=True):
    """A line bent softly through the points."""
    p = np.asarray(points, float)
    if not closed:
        p = np.concatenate([2*p[:1]-p[1:2], p, 2*p[-1:]-p[-2:-1]])
    a, b, c, d = (np.roll(p, k, 0) for k in (1, 0, -1, -2))
    t = np.linspace(0., 1., n, endpoint=False)[None, :, None]
    q = .5*(2*b[:, None]+(c-a)[:, None]*t+(2*a-5*b+4*c-d)[:, None]*t**2+(3*b-a-3*c+d)[:, None]*t**3)
    return q.reshape(-1, 2) if closed else np.concatenate([q[1:-2].reshape(-1, 2), p[-2:-1]])


def oval(at, r, n=22, start=0.):
    a = start+np.linspace(0., 2*np.pi, n, endpoint=False)
    return np.stack([at[0]+np.cos(a)*np.broadcast_to(r, 2)[0], at[1]+np.sin(a)*np.broadcast_to(r, 2)[1]], 1)


def there(p, x=0.):
    p = np.atleast_2d(np.asarray(p, float))
    return np.stack([np.full(len(p), x), -p[:, 0], p[:, 1]], 1)


def pipe(mesh, points, thick, tone, kind='iron', rough=.55, around=7):
    stock.tube(mesh, there(points), thick, tone, kind, around, rough)


# The pieces. (0, 0) is a hand below the middle of the pole, outwards is +.
# Each gives the places at which it hangs.

def cutler(mesh, tint, rng):
    """A knife as long as an arm."""
    blade = np.concatenate([[(-.12, -.30), (-.12, -.155)], curve([(.10, -.150), (.34, -.165), (.52, -.225), (.60, -.292)], 4, False), [(.30, -.302)]])
    board(mesh, blade, STEEL*tint, .026, 'iron', .38)
    board(mesh, [(-.155, -.315), (-.112, -.315), (-.112, -.142), (-.155, -.142)], LATTEN, .050, 'latten', .4)
    haft = curve([(-.15, -.292), (-.15, -.172), (-.30, -.158), (-.46, -.150), (-.535, -.185), (-.545, -.262), (-.48, -.300), (-.32, -.285)], 4)
    board(mesh, haft, MADDER*tint, .046)
    for x in (-.24, -.35, -.46):
        for s in (1., -1.):
            kit.turned(one := kit.Mesh(), (0., 0., 0.), [(.017, 0.), (.013, .006), (0., .009)], LATTEN, 'latten', 10, .4)
            v, f = one.arrays()
            v = v.copy()
            for c in (0, 3):
                q = v[:, c:c+3].copy()
                v[:, c:c+3] = np.stack([q[:, 2]*s, q[:, 0]*s, q[:, 1]], 1)
            v[:, :3] += [s*.022, -x, -.222]
            one.parts = [v]
            mesh.join(one)
    return [(-.42, -.155), (.24, -.158)]


def tailor(mesh, tint, rng):
    """Shears with a bow of spring steel, the points down."""
    for s in (1., -1.):
        leaf = np.array([(.012, -.80), (.030, -.79), (.105, -.52), (.118, -.40), (.060, -.375), (.004, -.42)])*[s, 1.]
        board(mesh, leaf, STEEL*tint*(1. if s > 0. else .92), .022, 'iron', .36)
        pipe(mesh, curve(np.array([(.085, -.39), (.082, -.27), (.095, -.15), (.066, -.055), (0., -.022)])*[s, 1.], 5, False), .017, IRON*2.2*tint)
    pipe(mesh, [(-.085, -.300), (.085, -.300)], .006, MADDER, 'cord', .9, 6)
    return [(0., -.012)]


def cordwainer(mesh, tint, rng):
    """A boot with a pointed toe."""
    boot = curve([(-.20, -.06), (-.05, -.045), (.075, -.06), (.072, -.24), (.085, -.38), (.20, -.455), (.36, -.505), (.475, -.560),
                  (.36, -.590), (.14, -.585), (-.03, -.595), (-.20, -.598), (-.222, -.53), (-.196, -.40), (-.205, -.22)], 4)
    board(mesh, boot, np.array([.20, .070, .036])*tint, .060)
    sole = curve([(-.225, -.592), (-.05, -.588), (.14, -.578), (.36, -.586), (.480, -.556), (.375, -.614), (.14, -.612), (-.05, -.622), (-.222, -.622)], 4)
    board(mesh, sole, SOOT, .070)
    board(mesh, [(-.205, -.135), (.076, -.135), (.076, -.085), (-.206, -.085)], WELD*tint, .066)
    return [(-.13, -.06), (.02, -.06)]


def baker(mesh, tint, rng):
    """A round loaf with a cross cut into it."""
    c = np.array([0., -.32])
    crust = np.array([.44, .235, .075])*tint
    board(mesh, oval(c, .275, 34), crust*.72, .050)
    board(mesh, oval(c, .235, 30), crust, .078, soft=.020)
    for turn in (.25, .75):
        d = np.array([np.cos(turn*np.pi), np.sin(turn*np.pi)])
        e = np.array([-d[1], d[0]])
        board(mesh, [c-d*.185, c-d*.06+e*.022, c+d*.06+e*.022, c+d*.185, c+d*.06-e*.022, c-d*.06-e*.022], CHALK*[1., .92, .74], .086, soft=.004)
    return [(-.10, -.065), (.10, -.065)]


def butcher(mesh, tint, rng):
    """The head of an ox with its horns."""
    red = np.array([.27, .085, .040])*tint
    half = [(0., -.115), (.085, -.120), (.118, -.170), (.215, -.165), (.250, -.215), (.170, -.255), (.112, -.262), (.100, -.40), (.082, -.53), (.090, -.60), (.050, -.655)]
    head = half+[(0., -.665)]+[(-x, z) for x, z in half[:0:-1]]
    board(mesh, head, red, .060)
    for s in (1., -1.):
        horn = np.array([(.075, -.150), (.175, -.125), (.285, -.085), (.335, .010), (.325, .075), (.375, .000), (.345, -.120), (.215, -.185), (.085, -.195)])*[s, 1.]
        board(mesh, horn, CHALK*[1., .93, .76], .044)
        board(mesh, oval((s*.068, -.300), (.021, .015), 12), SOOT, .068)
        board(mesh, oval((s*.036, -.610), (.014, .020), 10), SOOT, .074)
    board(mesh, [(-.020, -.52), (.020, -.52), (.045, -.30), (.030, -.19), (0., -.16), (-.030, -.19), (-.045, -.30)], CHALK, .066)
    board(mesh, oval((0., -.600), (.072, .046), 18), np.array([.42, .24, .19]), .070)
    return [(-.05, -.12), (.05, -.12)]


def chandler(mesh, tint, rng):
    """Candles as long as an arm, in a row."""
    kit.beams(mesh, there([(-.36, -.10)]), there([(.36, -.10)]), .040, .040, (OAK*1.2)[None], rng, cuts=2)
    for x, long in zip(np.linspace(-.29, .29, 5), (.47, .52, .55, .50, .53)):
        kit.turned(mesh, there([(x, -.17-long)])[0], [(.0, .0), (.026, .004), (.032, .03), (.030, long*.6), (.026, long-.02), (.004, long)],
                   CHALK*[1.05, 1., .84], 'plain', 14, .5, soft=True)
        pipe(mesh, [(x, -.18), (x, -.105)], .005, CHALK*.8, 'cord', .9, 5)
    return [(-.25, -.085), (.25, -.085)]


def potter(mesh, tint, rng):
    """A great green jug."""
    z = -.56
    kit.turned(mesh, there([(-.02, z)])[0], [(0., 0.), (.105, 0.), (.118, .015), (.158, .10), (.172, .19), (.150, .275), (.095, .345), (.076, .395),
                                              (.080, .440), (.094, .455), (.086, .455), (.066, .40), (0., .37)],
               np.array([.095, .165, .055])*tint, 'glaze', 30, .28, soft=True)
    for k in (.13, .20):
        kit.turned(mesh, there([(-.02, z)])[0], [(.1725, k), (.1790, k+.010), (.1725, k+.020)], WELD, 'glaze', 30, .3, soft=True)
    pipe(mesh, curve([(.055, z+.425), (.150, z+.430), (.225, z+.36), (.215, z+.27), (.145, z+.235)], 6, False), .019, np.array([.095, .165, .055])*tint, 'glaze', .3, 9)
    return [(-.105, z+.448), (.065, z+.448)]


def turner(mesh, tint, rng):
    """A ladle and a bowl of pale wood."""
    pale = np.array([.46, .315, .165])*tint
    kit.turned(mesh, there([(-.14, -.43)])[0], [(0., 0.), (.075, 0.), (.085, .012), (.080, .022), (.150, .070), (.200, .150), (.212, .215), (.202, .222), (.185, .150), (.10, .07), (0., .05)],
               pale, 'timber', 30, .55, soft=True)
    spoon = curve([(.215, -.09), (.255, -.09), (.258, -.34), (.262, -.46), (.325, -.535), (.330, -.640), (.235, -.705), (.140, -.640), (.145, -.535), (.208, -.46), (.212, -.34)], 4)
    board(mesh, spoon, pale*1.08, .040)
    board(mesh, oval((.235, -.590), (.062, .078), 20), pale*.55, .043, soft=.002)
    return [(-.32, -.215), (.04, -.215), (.235, -.095)]


def lorimer(mesh, tint, rng):
    """A stirrup, with a spur below it."""
    arch = curve([(-.165, -.440), (-.158, -.30), (-.100, -.165), (0., -.105), (.100, -.165), (.158, -.30), (.165, -.440)], 6, False)
    pipe(mesh, arch, .020, STEEL*.75*tint, 'iron', .4, 9)
    board(mesh, [(-.190, -.470), (.190, -.470), (.180, -.425), (-.180, -.425)], STEEL*.75*tint, .110, 'iron', .42)
    board(mesh, oval((0., -.085), .038, 16), LATTEN, .046, 'latten', .4)
    for x in (-.10, 0., .10):
        board(mesh, oval((x, -.447), .013, 10), LATTEN, .118, 'latten', .4)
    return [(0., -.052)]


def girdler(mesh, tint, rng):
    """A girdle in a loop with its buckle, the end hanging through it."""
    red = MADDER*tint
    loop = curve([(-.02, -.05), (-.20, -.13), (-.245, -.32), (-.12, -.47), (.03, -.485)], 7, False)
    e = kit.unit(np.gradient(loop, axis=0))
    n = np.stack([-e[:, 1], e[:, 0]], 1)*.036
    board(mesh, np.concatenate([loop+n, (loop-n)[::-1]]), red, .020, 'hide', .6, .004)
    other = curve([(-.02, -.05), (.17, -.13), (.225, -.30), (.16, -.44), (.10, -.60), (.115, -.78)], 7, False)
    e = kit.unit(np.gradient(other, axis=0))
    n = np.stack([-e[:, 1], e[:, 0]], 1)*.036
    board(mesh, np.concatenate([other+n, (other-n)[::-1]]), red*.93, .024, 'hide', .6, .004)
    for p in np.concatenate([loop[4:-5:5], other[4:-3:5]]):
        board(mesh, oval(p, .017, 10), LATTEN, .034, 'latten', .35, .003)
    ring = np.concatenate([oval((.105, -.475), (.105, .085), 24), oval((.105, -.475), (.105, .085), 24)[:1]])
    pipe(mesh, ring, .015, LATTEN, 'latten', .35, 8)
    pipe(mesh, [(.01, -.475), (.205, -.468)], .009, LATTEN, 'latten', .35, 7)
    board(mesh, [(.076, -.80), (.154, -.80), (.150, -.725), (.080, -.725)], LATTEN, .034, 'latten', .35)
    return [(-.02, -.045)]


def draper(mesh, tint, rng):
    """Three lengths of dyed cloth over a rod."""
    pipe(mesh, [(-.40, -.09), (.40, -.09)], .016, OAK*1.4, 'bark', .8, 8)
    for k, (x, long, dye) in enumerate(((-.245, .50, MADDER), (.0, .66, WELD), (.245, .56, WOAD))):
        u = np.linspace(-.112, .112, 15)
        w = np.linspace(0., 1., 12)
        gu, gw = np.meshgrid(u, w)
        for s in (1., -1.):
            sway = .014*np.sin(gu*52.+k*2.+s)*gw+.010*np.sin(gu*23.+k)*gw
            p = np.stack([s*(.017+.006*gw)+sway, -(x+gu*(1.-.06*gw)), -.074-(long-.05*(s < 0.))*gw+.012*gu*gw], 2)
            du, dw = np.gradient(p, axis=1), np.gradient(p, axis=0)
            nn = kit.unit(np.cross(dw, du))*s
            nn *= np.where((nn[..., :1]*s) < 0., -1., 1.)
            i = np.arange(11)[:, None]*15+np.arange(14)
            a, b, c, d = i, i+1, i+16, i+15
            f = np.concatenate([np.stack([a, b, c], 2).reshape(-1, 3), np.stack([a, c, d], 2).reshape(-1, 3)])
            q = p.reshape(-1, 3)
            t = np.cross(q[f[0, 1]]-q[f[0, 0]], q[f[0, 2]]-q[f[0, 0]])
            f = f if t[0]*s > 0. else f[:, ::-1]
            uv = np.stack([gu, gw*long], 2).reshape(-1, 2)+k
            for lift, m, g in ((0., nn, f), (-.0016, -nn, f[:, ::-1])):
                mesh.add(q+nn.reshape(-1, 3)*lift, m.reshape(-1, 3), uv, np.tile(dye*tint, (len(q), 1)), 'wool', g, .95)
    return [(-.37, -.074), (.37, -.074)]


PIECES = {f.__name__: f for f in (butcher, baker, cordwainer, draper, tailor, lorimer, girdler, chandler, potter, turner, cutler)}


def sign(rng, trade, k):
    """The pole with its brace, and what hangs from it. The wall is at y = 0,
    the street towards -y, and the middle of the pole's foot at the origin."""
    mesh = kit.Mesh()
    tone = OAK*rng.uniform(.95, 1.3)
    far = REACH*rng.uniform(.95, 1.)
    rise = rng.uniform(.03, .07)
    kit.beams(mesh, [[0., .07, 0.]], [[0., -far, rise]], .070, .078, kit.paint(tone, rng, 1), rng, cuts=4, edge=.010, hewn=.004)
    # A stay from above, for below it would be in the way of what hangs there.
    kit.beams(mesh, [[0., .05, .50]], [[0., -.80, rise+.030]], .052, .056, kit.paint(tone, rng, 1), rng, cuts=3, edge=.009, hewn=.003,
              bow=np.array([[0., .0, -.03]]))
    kit.boxes(mesh, [[0., -.004, .0]], [.062, .010, .085], IRON, rng, None, .004, 'iron', .6)
    middle, low = far-.58, -.115
    piece = kit.Mesh()
    ends = PIECES[trade](piece, rng.uniform(.88, 1.10, 3)*rng.uniform(.92, 1.06), rng)
    v, f = piece.arrays()
    v = v.copy()
    turn = rng.normal(0., .10)                                      # the wind has turned it a little
    c, s = np.cos(turn), np.sin(turn)
    for q in (0, 3):
        x, y = v[:, q].copy(), v[:, q+1].copy()
        v[:, q], v[:, q+1] = c*x-s*y, s*x+c*y
    v[:, 1] -= middle
    v[:, 2] += low
    piece.parts = [v]
    mesh.join(piece)
    for along, z in ends:
        over = middle+along*c
        top = rise*over/far-.036
        hook = np.array([[0., -over, top-.0], [.018, -over, top-.022], [0., -over, top-.044], [-.018, -over, top-.022], [0., -over, top-.0]])
        stock.tube(mesh, hook, .0045, IRON, 'iron', 6, .6)
        a, b = np.array([0., -over, top-.040]), np.array([along*s, -over, low+z+.004])
        if a[2]-b[2] > .01:
            stock.tube(mesh, np.stack([a, .5*(a+b)+[.003, 0., 0.], b]), .006, np.array([.23, .18, .11]), 'cord', 6, .9)
    return mesh


def stake(mesh, a, b, rng):
    """A pole with a bush of leaves at its end: here is ale."""
    kit.rods(mesh, [a], [b], .032, OAK*1.05, 'bark', 9, tip=.8, rng=rng)
    c = b-Y*-.06-UP*.10
    k = 640
    way = kit.unit(rng.normal(0., 1., (k, 3)))
    p = c+way*[.23, .23, .27]*rng.uniform(.30, 1., (k, 1))
    kit.rods(mesh, np.repeat(c[None], 90, 0), p[:90]+way[:90]*.03, .003, OAK*.8, 'bark', 5, rng=rng)
    # Cut a week ago: the leaves hang, and some have begun to turn.
    tone = kit.paint([.052, .080, .028], rng, k, .28, .10)
    dry = rng.random(k) < .16
    tone[dry] = kit.paint([.115, .092, .034], rng, int(dry.sum()), .25, .06)
    along = kit.unit(way+.55*rng.normal(0., 1., (k, 3))-.45*UP)
    weeds.leaf(mesh, p, along, rng.uniform(.045, .082, k), rng.uniform(.030, .054, k), tone, rng.uniform(.25, .8, k), fold=.14, wave=.10, rows=4, rng=rng)


def bush(rng, k):
    mesh = kit.Mesh()
    stake(mesh, np.array([0., .08, 0.]), np.array([0., -1.62, .40]), rng)
    return mesh


APART = 2.3                      # metres between two signs of one side
ALE = 55.                        # and between two houses with a bush


def hang(city, h, p, origin, along, trade, size=1.):
    """Put the sign of a shop on the post beside it that is still free."""
    a = kit.unit(np.asarray(along, float)[:2])
    turn = np.array([[a[0], -a[1]], [a[1], a[0]]])
    z = .22+h.high[0]+.98
    mid = .5*(p['a']+p['b'])
    for x in sorted(h.posts, key=lambda x: abs(x-mid)):
        x = float(np.clip(x, .17, h.wide-.17))
        at = turn@(np.array([x, -h.jetty-.015])+np.array(h.tilt)*(z-.2))*size+np.asarray(origin, float)[:2]
        if abs(x-mid) > 3.2 or any(np.hypot(*(at-q)) < APART for q, _ in city.signs):
            continue
        used = [n for q, n in city.signs if n.startswith(trade) and np.hypot(*(at-q)) < 60.]
        k = min(range(3), key=lambda k: used.count(f'{trade} {k+1}'))
        name = f'{trade} {k+1}'
        city.signs.append((at, name))
        city.prototype('Sign '+name, lambda: sign(city.lone('sign', name), trade, k)).append(
            [*at, float(origin[2])+z*size, float(np.arctan2(a[1], a[0])), 1., 0., 0.])
        return True
    return False


def ale(city, h, origin, along, size=1.):
    """A bush over the door of a house without a shop, now and then."""
    if h.shops or not h.doors or h.storeys < 2:
        return
    a = kit.unit(np.asarray(along, float)[:2])
    turn = np.array([[a[0], -a[1]], [a[1], a[0]]])
    x, z = h.doors[0], 2.50
    at = turn@np.array([x-.62 if x > 1.2 else x+.62, 0.])*size+np.asarray(origin, float)[:2]
    if any(np.hypot(*(at-q)) < ALE for q in city.ales) or any(np.hypot(*(at-q)) < APART for q, _ in city.signs):
        return
    city.ales.append(at)
    k = len(city.ales) % 3+1
    city.prototype(f'Ale-stake {k}', lambda: bush(city.lone('ale', k), k)).append(
        [*at, float(origin[2])+z*size, float(np.arctan2(a[1], a[0])), 1., 0., 0.])
