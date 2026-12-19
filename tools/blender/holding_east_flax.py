"""Optional September flax work in the E1 yard.

Hand tools drawn from the evidence in Morris, Archaeology of York 17/13,
pp. 2327–28. Dry stems and processing at this particular house are a trial.
See docs/engineering/holding/east-yard.md. All dimensions in metres.
"""
import numpy as np

from aperture_craft import TAU, colour, noise, ramp, section, timber
from holding_east_yard import Yard
from holding_yard_forms import OAK, PALE, UP, X, Y, rod, stem, wrap
from holding_yard_surface import STONE, STRAW, TIMBER, YardGroup


ROCK = np.array([2.871, -4.826, -.027])
BOARD = np.array([3.856, -4.659, .568])
STACK = np.array([4.449, -4.342, 0.])
STALK = np.array([.317, .237, .117])
BAST = np.array([.457, .368, .228])


def _block(yard, g):
    """An abraded stone with a small level striking face above the old yard."""
    a = TAU*np.arange(44)/44.
    sx = np.sign(np.cos(a))*np.abs(np.cos(a))**.641
    sy = np.sign(np.sin(a))*np.abs(np.sin(a))**.641
    t = np.array([0., .14, .35, .65, .84, .94, .99, 1., 1., 1., 1.])[:, None]
    cut = .93+.045*np.sin(a*5.45+1.2*t)+.052*np.cos(a*3.-1.)
    radius = np.array([.78, .976, 1., 1., .97, .89, .80, .73, .52, .31, .165])[:, None]
    scale = radius*cut
    x = ROCK[0]+.51*sx*scale
    y = ROCK[1]+.361*sy*scale
    grit = noise(35.*x, 32.*y+t*4., 1451)
    base = yard.height(x, y)-.053
    z = base*(1.-t)+t*ROCK[2]+.008*grit*np.sin(t*np.pi)
    polish = ramp(scale, .76, .381)*t
    tone = .66+.297*t+.113*grit-.23*polish+.073*np.cos(9.*a+t*17.)
    g.grid(np.stack((x, y, z), axis=-1), colour([.309, .249, .178], tone),
           .016+.042*polish, .796-.226*polish+.056*grit, around=True, caps=True,
           cap_material=STONE, end_rows=(0, 3))
    # The rounded striking end faces the worker. Bound its actual outline
    # in narrow world X slices so there is room to stand close to it.
    cloud = np.column_stack(yard.site.xy(x.ravel(), y.ravel()))
    angles = (np.arange(64)+.5)*TAU/64.
    c, s = np.cos(angles), np.sin(angles)
    outside = np.max(cloud @ np.stack((c, s)), axis=0)+.003
    edges = np.linspace(cloud[:, 0].min()-.003, cloud[:, 0].max()+.003, 17)
    for lo, hi in zip(edges, edges[1:]):
        y = (outside-np.minimum(lo*c, hi*c))/s
        yard.boxes.append([float(lo), float(y[s < 0.].max()), float(hi), float(y[s > 0.].min())])


def _pounder(g):
    """Roundwood head and handle cut from one blank. Old bruises across the lower end."""
    along = .089
    u, v = np.cos(along)*X+np.sin(along)*Y, -np.sin(along)*X+np.cos(along)*Y
    centre = ROCK-.182*u+.081*v
    s = np.array([0., 0., .0013, .004, .013, .03, .058, .097, .121,
                  .135, .14, .144, .148, .154, .163, .179, .21, .267, .302,
                  .316, .323, .326, .326])[:, None]
    radius = .001*np.array([8., 19., 24., 27., 28.4, 28.5, 28.6, 28.4,
                              28.7, 28.2, 26., 20.1, 17., 15.3, 14.8, 14.6,
                              14.7, 14.5, 15.1, 16.4, 16.1, 12., 5.])[:, None]
    a = np.arange(28)*TAU/28.+.23
    head = ramp(s, .15, .125)
    facet = .023*np.sin(5.*a+s*9.)+.017*np.sin(2.*a-2.1*s)
    bruise = np.maximum(0., np.cos(11.*a+.4))**2*ramp(s, .036, .002)
    r = radius*(1.+facet-.077*bruise)
    dx, dy = r*np.cos(a), r*np.sin(a)
    spine = centre+u*s[:, :, None]+UP*(.0279-.058*(s-.115))[:, :, None]
    xyz = spine+v*dx[:, :, None]+UP*dy[:, :, None]
    rough = noise(43.*a, s*18.+.07*a, 1482)
    hand = ramp(s, .162, .204)*ramp(s, .32, .285)
    colourant = .88+.126*rough+.092*head-.38*bruise-.18*hand
    g.grid(xyz, colour([.262, .161, .082], colourant), .024+.041*hand+.012*bruise,
           .684-.233*hand+.041*rough, around=True, caps=True, end_rows=(2, 1))


def _swingle(g):
    """Flat oak blade, one rounded shoulder, a rubbed long edge and an integral grip."""
    along = -.179
    u = np.cos(along)*X+np.sin(along)*Y
    v = np.cross(UP, u)
    centre = ROCK-.196*u-.057*v
    a = np.array([0., .002, .006, .016, .032, .054, .074, .101, .13,
                  .155, .188, .222, .244, .249, .25, .255, .262, .272,
                  .29, .317, .347, .37, .382, .386, .388])[:, None]
    growth = np.array([.32, .48, .631, .809, .938, .979, 1., 1., 1., 1., 1.,
                       .98, .961, .942, .86, .579, .384, .324, .312,
                       .303, .318, .367, .368, .29, .217])[:, None]
    cross = section(.093, .0106, .00194, 14, 3, segments=3)
    broad, thin = cross.T
    side = ramp(broad, .019, .046)
    used = ramp(a, .216, .094)*side
    rub = noise(13.*a, broad*44., 1371)
    width = broad*growth*(1.-.074*used+.014*rub)
    width -= .007*side*ramp(a, .218, .247)*ramp(a, .264, .248)
    height = thin*(1.-.28*used+.05*rub)
    xyz = centre+u*a[:, :, None]+v*width[:, :, None]+UP*(height+.00486)[:, :, None]
    mark = .98+.091*rub-.16*used-.18*ramp(a, .273, .32)
    g.grid(xyz, colour([.213, .128, .058], mark), .02+.05*used,
           .667-.221*used+.066*rub, around=True, caps=True)


def _scutching_board(yard, g):
    """Separate upright edge against which the hand tool cleans broken stalks."""
    foot = BOARD.copy()
    foot[2] = yard.height(*foot[:2])+.045
    timber(g, foot-.258*Y, foot+.292*Y, .178, .172, 1417, udir=X,
           cuts=(26, 7, 6), outside=True, weather=.43, tint=OAK*.694, knot=True)
    # The top edge is thin enough to fold fibre over it by hand.
    timber(g, foot+.031*UP, BOARD, .235, .025, 1432, udir=X, bevel=.003,
           cuts=(36, 14, 4), segments=3, tint=OAK*.955, weather=.18, outside=True,
           wander=.00065)
    peg = foot+.055*UP
    rod(g, peg-.109*X, peg+.116*X, .013, PALE*.76, key=1421, end=.012, sides=16)
    for j, side in enumerate((-1., 1.)):
        timber(g, foot+side*.131*Y+.074*UP, foot+side*.013*Y+.187*UP,
               .058, .041, 1419+j, udir=X, bevel=.0024,
               tint=PALE*.407, cuts=(8, 3, 3), weather=.31)
    yard.edge(foot-.243*Y, foot+.244*Y, .117)


def _dressed(g, rng):
    """Separated coarse strands folded over the edge, with a few frayed ends."""
    for j in range(94):
        spread = .080*np.sin(j*2.39996)*(.43+.57*np.sqrt((j+1)/94.))
        width = rng.uniform(.00061, .00129)
        front, back = rng.uniform(.238, .39), rng.uniform(.19, .306)
        y = np.array([-.093, -.079, -.072, -.064, -.055, -.047, -.034,
                      -.023, -.019, -.014, -.011, -.006, 0., .006, .011,
                      .014, .019, .024, .034, .043, .049, .054, .062, .073])
        drop = np.r_[front*np.array([1., .82, .671, .501, .363, .252, .149]),
                     [.02, .011, .003, .001, 0., 0., 0., .001, .003, .011, .02],
                     back*np.array([.155, .268, .434, .602, .8, 1.])]
        phase = rng.uniform(0., TAU)
        air = ramp(drop, .008, .261)
        x = spread*(1.-.23*air)+air*(.015*np.cos(37.*y+phase)+.011*np.sin(27.*drop+phase))
        y = y+air*(.017*np.cos(24.*drop+phase)+.014*np.sin(8.*y+phase))
        line = BOARD+np.column_stack((x, y, .00015-drop))
        radius = width*(1.-.673*ramp(drop, .151, .281))
        stem(g, line, radius, BAST*rng.uniform(.684, 1.172), key=1511+j,
             sides=6, oval=.651, hint=X, material=STRAW)


def _bundles(yard, g, rng):
    """Three sheaves already stripped of seed, leaning together at their top ends."""
    for i in range(3):
        a = .316+TAU*i/3.
        direction = np.cos(a)*X+np.sin(a)*Y
        across = np.cross(UP, direction)
        p = STACK+direction*.143
        p[2] = yard.height(*p[:2])
        lean = -.156*direction+.029*across+.758*UP
        count = 226+17*i
        j = np.arange(count)
        angle = j*2.399963+.117*i
        r = .0261*np.sqrt((j+.5)/count)
        ray = np.column_stack((np.cos(angle), np.sin(angle), np.zeros(count)))
        size = rng.uniform(.00118, .00171, count)
        t = np.array([0., .151, .299, .447, .518, .602, .752, .899, 1.])
        flare = 1.+6.61*(t-.518)**2
        line = p+t[:, None]*lean+ray[:, None]*(r[:, None]*flare)[:, :, None]
        x, y, _ = line[:, 0, :].T
        drop = yard.height(x, y)-p[2]-.0011
        line[:, :, 2] += (drop[:, None]*ramp(t, .335, 0.)+
                          rng.uniform(-.074, .063, count)[:, None]*ramp(t, .611, 1.))
        line += ((rng.uniform(-.018, .019, (count, 1))*ramp(t, .57, 1.))
                 [:, :, None]*across)
        line += .00072*ray[:, None]*np.sin(j[:, None, None]+13.*t[:, None])
        for k, axis in enumerate(line):
            color = STALK*rng.uniform(.714, 1.24)
            stem(g, axis, size[k]*(1.029-.235*t), color, sides=6, key=1800+k+41*i,
                 material=STRAW, hint=X)
        tie = p+.518*lean
        wrap(g, tie, lean, .0264, .0269, 3.66, .00254, .024, BAST*.77, 1515+i, True)
        # A second crossed strand holds the leading end of the binding.
        wrap(g, tie+.004*UP, lean, .0281, .0283, 1.12, .00219, -.017, BAST*.659, 1517+i)
    yard.edge(STACK-.076*X, STACK+.08*X, .174)


def _shives(yard, g, rng):
    """Short woody splinters in two deposits, with the long ends near the work."""
    for n, centre, spread in ((161, ROCK-.33*Y, (.348, .153)),
                               (96, BOARD-.174*Y, (.151, .127))):
        xy = centre[:2]+rng.normal(0., 1., (n, 2))*spread
        angle = rng.uniform(-.7, .52, n)+rng.integers(-2, 3, n)*.39
        length = rng.uniform(.017, .082, n)
        end = xy+length[:, None]*np.column_stack((np.cos(angle), np.sin(angle)))
        # The block occupies a low ellipse. Leave the edge visible and
        # prevent a chip from emerging through a side of the stone.
        above = np.hypot((xy[:, 0]-ROCK[0])/.51, (xy[:, 1]-ROCK[1])/.365)
        on = above < .513
        clear = above > 1.28
        point = np.column_stack((xy, yard.height(*xy.T)))
        tip = np.column_stack((end, yard.height(*end.T)))
        point[on, 2] = ROCK[2]
        tip[on, 2] = ROCK[2]
        for i in np.flatnonzero(on | clear):
            p, q = point[i], tip[i]
            width = rng.uniform(.00124, .00324)
            body = .5*(p+q)+rng.uniform(.0011, .0042)*UP
            stem(g, [p+.00012*UP, body, q+.00021*UP],
                 [.877*width, width, width*rng.uniform(.341, .723)],
                 STALK*rng.uniform(.776, 1.53), key=2008+i,
                 hint=UP, sides=5, oval=.58, material=STRAW)


def make(ground):
    """Build dry processing only. No retting works or machinery are implied."""
    yard = Yard(ground)
    rng = np.random.default_rng(13680928)
    stone = YardGroup("E1 flax | polished striking stone", STONE)
    tools = YardGroup("E1 flax | hand pounder and oak swingle", TIMBER)
    stock = YardGroup("E1 flax | upright scutching board", TIMBER)
    fibre = YardGroup("E1 flax | hank of partly cleaned fibres", STRAW)
    straw = YardGroup("E1 flax | tied dry bundles", STRAW)
    chips = YardGroup("E1 flax | detached woody shives", STRAW)
    _block(yard, stone)
    _pounder(tools)
    _swingle(tools)
    _scutching_board(yard, stock)
    _dressed(fibre, rng)
    _bundles(yard, straw, rng)
    _shives(yard, chips, rng)
    yard.finish(stone, tools, stock, fibre, straw, chips)
    return yard.boxes
