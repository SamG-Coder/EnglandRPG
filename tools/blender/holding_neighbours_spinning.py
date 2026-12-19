"""Northern textile work. Flax on the distaff and a separately folded fleece."""
import numpy as np

from aperture_craft import TAU, basis, colour, cos, mix, noise, ramp, sin
import holding_yard_surface as surface
from holding_craft_maps import LINEN
from holding_yard_forms import OAK, PALE, RIND, UP, X, Y, rod, stem, wrap
from holding_neighbours_forms import ELM, FLEECE, FLAX, RUBBED, Group, Site, bench, plank, stock, turn

LINSEED = np.array([.482, .365, .205])
THREAD = np.array([.459, .344, .213])
CREAM = np.array([.388, .321, .231])
BAR = np.array([0., -.211, 1.342])


def seat(site, boxes):
    g = Group(site, "Low cleft seat with three pegs")
    p = np.array([.188, 1.086, .412])
    plank(g, p, .472, .276, .053, 482, ELM*.78)
    for j, (u, v) in enumerate(((-.155, .074), (.138, .073), (.024, -.086))):
        base = p+[u*1.29, v*1.83, -.421]
        head = p+[u, v, -.009]
        rod(g, base, head, .0248, RUBBED, end=.0316, sides=24, key=673+j,
            steps=13, bow=.0061*Y)
        rod(g, head-.067*UP, head+.036*UP, .0154, OAK*.72, end=.0139,
            sides=21, key=731+j, steps=6)
    site.box(boxes, -.069, .899, .442, 1.257)
    return g.object()


def rack(site):
    g = Group(site, "Pegged back rail and short end braces")
    for sign in (-1, 1):
        top = BAR+sign*.611*X
        foot = top+UP*(site.top-BAR[2]-.105)
        stock(g, foot, top+.047*UP, .053, .062, 938+sign, OAK*.83, X)
        rod(g, top-.05*Y, top+.047*Y, .0094, PALE*.47, sides=17, key=33)
        stock(g, foot+.099*UP+.165*Y, foot+.331*UP, .046, .047,
              884+sign, ELM*.613, X)
        rod(g, foot+.323*UP-.036*X, foot+.323*UP+.036*X, .0064,
            ELM, sides=17, key=88+sign)
    rod(g, BAR-.73*X, BAR+.783*X, .0213, ELM*.681, sides=26, steps=31,
        end=.0208, key=367)
    return g.object()


def skein(g, at, length, key):
    """Continuous loops over the rail, tucked under a retaining band."""
    rng = np.random.default_rng(36417+key)
    start = BAR+X*at
    # Two half circles and two falls of thread. The upper one bears on wood.
    u = np.linspace(0., np.pi, 18, endpoint=False)
    t = np.linspace(0., 1., 25, endpoint=False)
    for j in range(13):
        dx = (j-6)*.0051
        radius = .02383+rng.uniform(-.0009, .0021)
        down = length+rng.uniform(-.013, .013)
        end = .045+.0051*sin(j)
        y = np.r_[radius*cos(u),
                  -radius+(radius-.012)*sin(t*np.pi)-t*(end-radius),
                  -end*cos(u),
                  end-(end-.013)*sin(t*np.pi)-t*(end-radius)]
        z = np.r_[radius*sin(u), -down*t, -down-end*sin(u), -down*(1.-t)]
        progress = np.clip(-z/length, 0., 1.)
        turn = dx*cos(progress*4.938)+.0093*sin(8.*progress+j*1.4)*sin(progress*np.pi)
        drift = .023*sin(progress*4.71+key)*progress
        path = start+X*(turn+drift)[:, None]+Y*y[:, None]+UP*z[:, None]
        path = np.vstack((path, path[0]))
        stem(g, path, rng.uniform(.00283, .00389), THREAD*rng.uniform(.791, 1.203),
             sides=9, key=j+key, rough=.78, hint=X)
    u = .55
    centre = start-length*u*UP+X*.023*sin(u*4.71+key)*u
    wrap(g, centre, UP, .0347, .025, 2.36, .0025, .012, THREAD*.617, key, True)


def hanging(site):
    g = Group(site, "Three hanging flax skeins", FLAX)
    for k, (at, length) in enumerate(((-.413, .354), (-.236, .402), (-.094, .326))):
        skein(g, at, length, 364+k)
    # One folded hank lies behind the spindle, tied and partly twisted.
    p = np.array([.222, -.113, site.top+.024])
    angle = np.linspace(0., TAU, 99)
    for j in range(14):
        a = j*TAU/14
        x = .182*np.sign(cos(angle))*abs(cos(angle))**.73
        y = .034*sin(angle)
        z = .0126*sin(angle*2.+.31)
        twist = a+1.7*np.pi*x/.182
        line = p+x[:, None]*X+(y+.009*cos(twist))[:, None]*Y+(z+.009*sin(twist))[:, None]*UP
        stem(g, line, .0036, THREAD*(.976+.144*cos(j*1.335)), sides=8, key=984+j, hint=UP)
    for x in (-.047, .101):
        wrap(g, p+X*x, X, .047, .023, 2.26, .00223, .014, RUBBED, 716)
    return g.object()


def fleece(site):
    """A rolled fleece on the low board. The spiral on each end turns inwards."""
    g = Group(site, "Folded fleece with turned-under edges", FLEECE)
    p = np.array([-.364, .073, site.top+.099])
    n, m = 76, 65
    a = TAU*np.arange(n)/n
    u = np.linspace(-1., 1., m)[:, None]
    rough = noise(cos(a)*8.+u*3., sin(a)*6.+u*14., 535)
    lock = noise(cos(a)*15.+u*11., sin(a)*16.+u*13., 552)
    r = (1.-.127*u**8)*(.959+.053*sin(5.*a+u)+.049*rough+.043*lock)
    x = u*(.231+.014*cos(a*3.+u)+.008*lock)
    y = .168*r*np.sign(cos(a))*abs(cos(a))**.788
    z = .117*r*np.sign(sin(a))*abs(sin(a))**.752
    z = np.maximum(z, -.09945+.00024*rough)
    xyz = p+np.stack((x, y, z), axis=2)
    stained = ramp(z, .08, -.099)*(.257+.123*rough)+.285*ramp(u, .591, .954)
    tint = mix(CREAM, [.158, .118, .076], stained)
    gain = .88+.21*rough+.169*lock+.082*cos(13*a+u*8.)
    g.grid(xyz, colour(tint, gain), .011, .873+.027*lock, around=True, caps=True,
           cap_material=FLEECE)
    for sign in (-1, 1):
        v = np.linspace(0., TAU*2.615, 179)
        r = np.linspace(.815, .093, len(v))
        line = p+sign*X*(.224+.0022*sin(v*5.))[:, None]
        line += Y*(.148*r*cos(v))[:, None]+UP*(.102*r*sin(v))[:, None]
        stem(g, line, .0178, CREAM*.727, sides=14, rough=.879, key=829+sign, hint=X)
    # Lift selected small locks off the visible surface and tuck back under.
    rng = np.random.default_rng(64213)
    for k in range(192):
        i = int(rng.integers(1, m-6))
        j = int(rng.integers(-6, n//2+11))%n
        d = Y*cos(a[j])+UP*sin(a[j])
        root = xyz[i, j]
        if root[2] < site.top+.039:
            continue
        count = int(rng.integers(2, 6))
        end = xyz[i+count, (j+rng.integers(-2, 3))%n]
        u = np.linspace(0., 1., 12)[:, None]
        phase = rng.random()*TAU
        height = rng.uniform(.0036, .0107)
        wave = sin(1.26*TAU*u+phase)
        path = root+u*(end-root)
        path += ((height+.0018*wave)*d+.0043*wave*np.cross(X, d))*sin(u*np.pi)
        scale = rng.uniform(.00081, .00226)
        stem(g, path, scale*(.41+.59*sin(u[:, 0]*np.pi)),
             CREAM*rng.uniform(.68, 1.083), key=862+k, rough=.901, hint=d)
    return g.object()


def spindle(site):
    g = Group(site, "Tapered spindle, bored whorl and wound thread", FLAX)
    start = np.array([.098, .066, site.top+.01741])
    axis = X*cos(.344)+Y*sin(.344)
    side = np.cross(UP, axis)
    # A 10.4 mm bore seats on the first swelling of the tapered spindle.
    shaft = [(.0018, 0.), (.0024, .003), (.0037, .015), (.0049, .043),
             (.00523, .058), (.00545, .076), (.00581, .094), (.00591, .106),
             (.00543, .135), (.00493, .18), (.0042, .229), (.0036, .26),
             (.0031, .286), (.0028, .292), (.0019, .294), (.0026, .296),
             (.0025, .299), (.0013, .302)]
    turn(g, start, axis, shaft, ELM*.722, surface.TIMBER, 481, hint=UP,
         gloss=.026, rough=.569, sides=38)
    whorl = [(.0052, .051), (.0104, .051), (.0116, .0515), (.0123, .0522),
             (.0132, .0522), (.0144, .0533), (.0163, .055), (.0174, .058),
             (.0177, .06), (.0173, .0626), (.0167, .064), (.0151, .066),
             (.013, .0672), (.0094, .068), (.0052, .068)]
    turn(g, start, axis, whorl, [.186, .134, .082], surface.STONE, 652,
         hint=UP, gloss=.029, rough=.606, bore=True)
    profile = [(.0052, .077), (.0085, .078), (.013, .085), (.0166, .101),
               (.0177, .115), (.0176, .133), (.0164, .152), (.0137, .18),
               (.0107, .209), (.0072, .225), (.004, .236)]
    turn(g, start, axis, profile, THREAD*.824, FLAX, 456, hint=UP, sides=56)
    t = np.linspace(.079, .233, 1267)
    r = np.interp(t, np.array(profile)[:, 1], np.array(profile)[:, 0])
    a = (t-.078)*TAU/.00212
    wound = start+t[:, None]*axis+r[:, None]*(UP*cos(a)[:, None]+side*sin(a)[:, None])
    stem(g, wound, .000967, THREAD, sides=8, rough=.714, key=751, hint=axis)
    taper = np.linspace(.234, .296, 113)
    a = np.linspace(0., TAU*4., len(taper))
    r = np.linspace(.0052, .0029, len(taper))
    tail = start+taper[:, None]*axis+r[:, None]*(UP*cos(a)[:, None]+side*sin(a)[:, None])
    stem(g, np.vstack((wound[-1], tail)), .000766, THREAD*.924,
         sides=8, rough=.772, key=395, hint=axis)
    # A loose tail has been wound off the tip, where the spun thread was hitched.
    path = start+.295*axis+np.array([[0., 0., .0021], [.019, .001, -.0045],
                                    [.043, -.007, -.0159], [.052, -.035, -.0167],
                                    [.044, -.055, -.0168], [.051, -.084, -.0166],
                                    [.079, -.094, -.0167], [.093, -.084, -.0168]])
    a = np.linspace(0., 1., 8, endpoint=False)[:, None]
    points = np.vstack((path[0], path, path[-1]))
    sections = []
    for i in range(1, len(path)):
        p0, p1, p2, p3 = points[i-1:i+3]
        sections.append(.5*(2*p1+(-p0+p2)*a+(2*p0-5*p1+4*p2-p3)*a**2+
                              (-p0+3*p1-3*p2+p3)*a**3))
    stem(g, np.vstack([*sections, path[-1]]), .00082, THREAD, key=311, sides=8, hint=UP)
    return g.object()


def distaff(site, boxes):
    g = Group(site, "Forked distaff, binding fillets and flax", FLAX)
    foot = np.array([.848, .297, -.006])
    end = np.array([.666, -.328, 1.761])
    length, axis, u, v = basis(end-foot, X)
    rod(g, foot, end-axis*.016, .0141, ELM*.812, sides=26, end=.0107,
        steps=27, material=surface.TIMBER, key=388)
    for sign in (-1, 1):
        path = [end-axis*.467, end-axis*.354+sign*.031*u,
                end-axis*.189+sign*.066*u, end-.019*axis+sign*.043*u]
        stem(g, path, [.009, .0073, .0061, .0049], RIND*1.15, key=875+sign,
             hint=v, sides=16, material=surface.BARK)
    # Dressed fibres follow rather than cross the fork. The band gathers
    # them in below the head and the dressed length narrows towards its tip.
    t = np.linspace(.0, 1., 64)[:, None]
    theta = np.arange(82)*TAU/82.
    direction = u*cos(theta)[:, None]+v*sin(theta)[:, None]
    profile = np.array([[.0, .044], [.067, .063], [.156, .047], [.197, .04],
                        [.309, .078], [.46, .093], [.634, .089], [.753, .079],
                        [.856, .053], [.948, .031], [1., .011]])
    width = np.interp(t, *profile.T)
    shift = noise(10.*cos(theta)+t*2., 12.*sin(theta)+t*1.4, 715)
    rib = .09*cos(theta*8.+2.74*t)+.061*sin(theta*13.-t*4.)+.091*shift
    puff = width*(1.+rib)
    station = .457*t-.417+.014*sin(theta*5.+t)*(.19+.47*cos(6.*t))
    xyz = end+axis*station[:, :, None]+direction*puff[:, :, None]
    tint = colour(LINSEED, .914+rib+.162*shift+.131*sin(23*theta+t))
    g.grid(xyz, tint, .018, .79, around=True, caps=True)
    rng = np.random.default_rng(726)
    for j in range(82):
        i = rng.integers(0, len(theta))
        strand = xyz[::3, i].copy()
        strand[0] -= rng.uniform(.006, .107)*axis
        strand[-1] += rng.uniform(-.009, .048)*axis
        bend = np.linspace(0., 1., len(strand))[:, None]
        axial = np.cross(axis, direction[i])
        strand += sin(bend*np.pi)*(.0022*direction[i]+.0035*sin(14.*bend+j)*axial)
        stem(g, strand, rng.uniform(.00046, .00126), LINSEED*rng.uniform(.719, 1.107),
             key=j, sides=8, hint=np.cross(axis, direction[i]))
    wrap(g, end-axis*.331, axis, .046, .044, 3.74, .0036, .031, RUBBED, 61, True)
    # A broad strip crosses the dressed head in two rising turns.
    a = np.linspace(0., 2.23*TAU, 128)[:, None]
    t = np.linspace(.204, .843, len(a))[:, None]+np.linspace(-.013, .013, 5)[None]
    r = np.interp(t, *profile.T)
    r *= (1.01+.091*cos(a*8.+2.74*t)+.063*sin(a*13.-t*4.)+
          .091*noise(10.*cos(a)+t*2., 12.*sin(a)+t*1.4, 715))
    station = .457*t-.417+.014*sin(a*5.+t)*(.19+.47*cos(6.*t))
    line = end+axis*station[:, :, None]+(u*cos(a)[:, :, None]+v*sin(a)[:, :, None])*r[:, :, None]
    g.grid(line[:, ::-1], [.168, .082, .048], .016, .786, material=LINEN)
    site.box(boxes, .657, -.402, .884, .316)
    return g.object()


def northern(ground, boxes):
    site = Site(ground, -4.88, 34.93, -X, "North spinning", .692)
    bench(site, boxes, 1.472, .634, .048, 887)
    seat(site, boxes)
    rack(site)
    fleece(site)
    hanging(site)
    spindle(site)
    distaff(site, boxes)
