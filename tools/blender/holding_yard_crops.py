"""September candidates for H01. Physical charts on individual leaves, in metres."""
import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
import holding_yard_surface as surface
from holding_yard_forms import UP, X, Y, rod, stem

OCHRE = np.array([.221, .151, .038])


def length_along(path):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=-1))]


def blade(g, xyz, light, rough, family):
    """U is signed distance from the rib. V follows the rib out of the stalk."""
    mid = xyz.shape[1]//2
    uv = np.zeros((*xyz.shape[:2], 2))
    widths = np.linalg.norm(np.diff(xyz, axis=1), axis=2)
    uv[:, 1:, 0] = np.cumsum(widths, axis=1)
    uv[:, :, 0] -= uv[:, mid:mid+1, 0].copy()
    uv[:, :, 1] = length_along(xyz[:, mid])[:, None]
    # dV crosses dU towards the sky. Group.grid expects the reverse order.
    g.grid(xyz[:, ::-1], light[:, ::-1], .036, rough[:, ::-1],
           material=family, uv=uv[:, ::-1])


def leaf(g, base, size, angle, age, key, rng, sun):
    """One loose cole leaf from a narrow petiole to a scalloped, irregular lip."""
    n, half = (40, 8) if age > .59 else (30, 6) if age > .25 else (21, 5)
    # More samples where the outer margin turns back to the rib.
    t = (1.-(1.-np.linspace(0., 1., n))**1.22)[:, None]
    q = np.r_[0., .044, .152, np.linspace(.329, 1., half-2)]
    s = np.r_[-q[:0:-1], q][None]
    abs_s = abs(s)
    forward, side = X*cos(angle)+Y*sin(angle), Y*cos(angle)-X*sin(angle)
    length = (.113+.266*age)*size*rng.uniform(.898, 1.093)
    breadth = (.025+.089*age)*size*rng.uniform(.85, 1.109)
    slope = rng.uniform(1.26, 1.46)-age*.565
    droop = rng.uniform(.047, .186)+1.68*age**1.72
    # Old leaves ease down. Young blades rise beside and fold into the heart.
    theta = slope-droop*ramp(t, .029, 1.)+.348*(1.-age)**3*t**2
    dl = np.diff(t, axis=0)*length
    centre = base+np.cumsum(np.vstack([np.zeros(3),
        dl*(cos(theta[:-1])*forward+sin(theta[:-1])*UP)]), axis=0)
    centre += length*.084*sin(3.1*t+angle)*t*side
    normal = cos(theta)*UP-sin(theta)*forward
    bend = rng.uniform(-.34, .34)*t+.164*t*sin(7.*t+angle)
    across = side*cos(bend)+normal*sin(bend)
    normal = normal*cos(bend)-side*sin(bend)

    # An asymmetrical spoon-shaped blade. Muscle at the foot, fine tip.
    phase = angle*8.914+key
    outline = .047*(1.-t)+.99*np.sin(np.pi*t**1.73)**.589+.011*t
    scallop = .081*sin(28.*t+phase+1.7*s)+.034*sin(t*61.+2.2*s+key)
    scallop *= ramp(t, .11, .306)*ramp(t, 1., .826)
    bite = np.zeros_like(s+t)
    if age > .51 and key%4 in (0, 1):
        # Local bites enter from a single margin, never through the midrib.
        for j in range(1+int(key%5 == 0)):
            edge = 1 if (key+j)%2 else -1
            bite += (.263+.089*j)*np.exp(-((t-rng.uniform(.34, .89))/.031)**2)*ramp(s*edge, .0, .33)
    width = breadth*outline*(1.+scallop*s*s+.054*s-bite)
    w = width*s
    rib = np.exp(-(.74*w/(.0035*size+.0001))**2)*(.97-.82*t)
    turn = .31+.26*(1.-age)**2+.063*sin(t*7.+angle)
    v = length_along(centre)[:, None]
    branch = (v-.50*abs(w))*(TAU/.045)
    branches = (.5+.5*cos(branch))**6*ramp(abs_s, .04, .33)*ramp(abs_s, 1., .69)
    wrinkled = noise(t*14.+key, s*4., key+9)
    lip = .11*sin(36.*t+1.54*s+phase)+.038*sin(67.*t+4.*s+angle)
    folds = (turn*s*s+.157*s**3*sin(9.*t+key)+lip*s**4+
             .052*wrinkled*s*s+.018*branches)
    relief = breadth*outline*folds+.00291*size*rib
    xyz = (centre[:, None]+across[:, None]*w[:, :, None]+normal[:, None]*relief[:, :, None])
    # Pale thick foot of the midrib, carried below the face as it narrows.
    if age > .34:
        foot = np.flatnonzero(t[:, 0] <= .335)[::2]
        petiole = centre[foot]-.0016*size*normal[foot]
        stem(g, petiole, size*(.0048-.0082*t[foot, 0]), [.145, .218, .084],
             rough=.57, sides=8, key=key, hint=side)
    # Dusty bloom on older outer leaves, dried edges and scattered spots.
    tint = mix([.082, .153, .042], [.047, .113, .068], .88*age)
    tint *= rng.uniform(.794, 1.18)*sun
    bloom = noise(v*17.+key, w*17., key)
    mottling = noise(64.*v, 74.*w, key+1)
    dry = np.clip((age-.78)*1.53, 0., 1.)
    if age > .83 and key%5 == 1:
        dry = .69
    brown = (dry*(.757+.427*bloom)+.72*bite+
             .44*ramp(mottling, .52, .95)*age**2+.17*ramp(abs_s, .78, 1.)*age)
    rgb = mix(tint, OCHRE, np.clip(brown, .0, .94))
    rib_tint = np.clip(.809*rib+.372*ramp(t, .25, .0)+.204*branches, 0., 1.)
    rgb = mix(rgb, [.223, .284, .122], rib_tint)
    shade = 1.+.179*bloom+.102*mottling+.094*wrinkled
    blade(g, xyz, colour(rgb, shade), .526+.086*bloom+.12*brown, surface.LEAF)


def cole(g, p, size, key, cut=False):
    rng = np.random.default_rng(2704+key)
    lean = rng.uniform(-.031, .023)*X+rng.uniform(-.031, .023)*Y
    height = size*rng.uniform(.132, .193)
    at = np.linspace(0., 1., 10)
    path = p+at[:, None]*(height*UP+lean)
    radius = (.017-.004*at+.0012*sin(22.*at))*size
    tint = mix([.116, .129, .036], [.132, .182, .058], at)
    tint[-1] = [.273, .296, .116] if cut else [.154, .218, .087]
    stem(g, path, radius, tint[:, None], sides=17, key=key, rough=.706)
    for j in range(4 if cut else 2):
        angle = key+j*2.401
        d = X*cos(angle)+Y*sin(angle)
        start = path[3+j]-.004*UP
        end = start+size*(.042*UP+.036*d)*rng.uniform(.63, 1.239)
        stem(g, [start, .66*start+.34*end+.003*d, end-.005*UP, end],
             size*np.array([.009, .009, .006, .0057]),
             np.array([[.138, .156, .045], [.155, .167, .062],
                       [.187, .195, .081], [.263, .251, .126]])[:, None],
             rough=.68, sides=10, key=key+j)
    if cut and key%3:
        return
    number = 3 if cut else rng.integers(10, 14)
    sun = rng.uniform(.874, 1.155)
    for j in range(number):
        age = (number-1-j)/(number-1)
        angle = key*3.39+j*2.39996+rng.uniform(-.102, .102)
        birth = .91-.427*age
        base = p+(height*UP+lean)*birth
        leaf(g, base, size*(.337 if cut else 1.), angle, age, key*19+j, rng, sun)


def allium(g, base, key, size, maturity):
    """Bulb neck loosening, with outer skins and an uneven fall of the leaves."""
    rng = np.random.default_rng(875+key)
    azimuth = TAU*rng.random()
    falling = X*cos(azimuth)+Y*sin(azimuth)
    radius = size*rng.uniform(.024, .041)
    c = base+UP*size*(.002+.009*maturity)
    # A buried lower taper through a swollen shoulder into the narrow neck.
    h = np.array([-.023, -.011, -.003, .006, .013, .018, .023, .027, .035, .046])
    profile = np.array([.71, .965, 1., .986, .871, .745, .563, .417, .302, .248])
    theta = np.arange(18)*TAU/18
    ripple = sin(9.*theta+key+16.*h[:, None])
    curl = sin(5.*theta+.9*key+11.*h[:, None])
    centre = c+size*(UP*h[:, None]+falling*.009*ramp(h, .011, .046)[:, None])
    directions = X*cos(theta)[:, None]+Y*sin(theta)[:, None]
    width = radius*profile[:, None]*(1.+.032*curl+.021*ripple)
    bulb = centre[:, None]+width[:, :, None]*directions
    top = ramp(h[:, None], -.007, .034)
    skin = mix([.361, .247, .122], [.215, .118, .037], .268+.625*maturity)
    coat = mix(skin, [.187, .208, .093], top**2*(1.-.86*maturity))
    gain = (.77+.29*top+.123*ripple+.096*curl+.118*sin(3*theta+key))
    g.grid(bulb, colour(coat, gain), .037, .678-.088*top+.047*ripple, around=True, caps=True)
    # One papery shoulder-scale beginning to detach from a dry bulb.
    if maturity > .57:
        u = np.linspace(0., 1., 10)[:, None]
        w = np.linspace(-1., 1., 5)[None]
        a = azimuth+.52*w*(1.-.57*u)+1.52+.31*sin(6.*u)
        span = (.896+.152*sin(u*9.)+.404*u**2)*radius
        lift = size*(.006+.031*u-.012*u**2+.006*sin(u*7.+w)*u)
        skirt = c+span[:, :, None]*(cos(a)[:, :, None]*X+sin(a)[:, :, None]*Y)
        skirt += lift[:, :, None]*UP
        g.grid(skirt, colour([.294, .161, .039], .95+.211*sin(a*11.)), .024, .806)
    count = int(rng.integers(4, 7))
    for j in range(count):
        # The leaves share the lean at the neck, spreading individually beyond it.
        old = 1.-j/count
        angle = key*3.314+j*2.399+rng.uniform(-.243, .19)
        forward = X*cos(angle)+Y*sin(angle)
        side = Y*cos(angle)-X*sin(angle)
        t = np.linspace(0., 1., 16)
        length = size*rng.uniform(.153, .328)*(1.-.173*maturity+.16*old)
        drag = ramp(maturity+.313*old, .57, 1.28)
        pitch = (1.396-.437*old-(1.559*old+.36)*t**1.74-
                 drag*1.606*ramp(t, .151, .353))
        turn = forward[None]*(1.-.742*drag)+falling*(.74*drag)
        line = c+UP*size*.027+falling*.006+forward*size*.005
        step = cos(pitch)[:, None]*turn+UP*sin(pitch)[:, None]
        path = line+np.cumsum(step, axis=0)*length/len(t)
        path -= (step[0]*length/len(t))[None]
        path += side*(.011*sin(t*4.12+angle)*t)[:, None]
        # A drying tip falls onto the soil and loses its round section.
        path[:, 2] = np.maximum(path[:, 2], c[2]+.006*size+.004*sin(11.*t+angle))
        dry = np.clip(.877*drag+.89*old*ramp(t, .419, .904)+.158*maturity, 0., 1.)
        leaf = mix([.061, .131, .088], [.31, .202, .073], dry)
        diameter = size*(.0067+.0016*old)*(1.-.919*t**3)
        stem(g, path, diameter, leaf[:, None], sides=10, oval=1.-.61*drag,
             rough=.566+.142*drag, key=key+j, hint=side)


def peapod(g, root, direction, colour0, k):
    """Hanging pea pod with an old tip, paired seams and slight seed swellings."""
    t = np.linspace(0., 1., 23)
    v = np.linspace(0., TAU, 12, endpoint=False)
    perp = np.cross(UP, direction)
    p = root+direction*(.022*sin(3.47*t)+.009*t)[:, None]-.093*UP*t[:, None]
    width = .009*(.119+sin(t*np.pi)**.46)
    bulge = .67+.21*cos(t*TAU*6.+k)
    shell = cos(v)[None, :, None]*direction+sin(v)[None, :, None]*perp*bulge[:, None, None]
    xyz = p[:, None]+width[:, None, None]*shell
    seam = np.exp(-22.*sin(v)**2)
    g.grid(xyz, colour(colour0, .91+.22*seam+.078*bulge[:, None]), .029, .59,
           around=True, caps=True)


def pea(g, base, tip, bow, sign, key, height):
    """Clinging tendrils, paired leaflets and occasional pods on a tired shoot."""
    rng = np.random.default_rng(key*98)
    t = np.linspace(.035, height, 49)
    stake = base+(tip-base)*t[:, None]+bow*sin(t[:, None]*np.pi)
    path = stake+sign*(.048+.018*sin(18.*t[:, None]+key))*X
    path += Y*(.041*cos(11.*t[:, None]+key)+.017*sin(39*t[:, None]))
    dryness = rng.uniform(.213, .827)
    faded = np.clip(dryness+.563-t, .103, 1.)
    colour0 = mix([.073, .138, .041], [.223, .141, .049], faded)
    stem(g, path, .0039-.0024*t, colour0[:, None], sides=8, key=key)
    for node in (3, 5, 8, 11, 13, 15, 18, 21, 23):
        j = node*2
        if node < 12 and rng.random() < dryness:
            continue
        p = path[j]
        a = j*2.399+key
        forward, side = X*cos(a)+Y*sin(a), Y*cos(a)-X*sin(a)
        d = .073*forward+rng.uniform(-.025, .083)*UP
        rod(g, p, p+d, .00256, colour0[j], end=.00129, key=key+j,
            steps=5, bow=.005*UP)
        if node in (5, 13, 21):
            # Twining organ reaches the stake separately from the main stem.
            loop = np.linspace(.0, TAU*1.51, 24)
            curl = stake[j]+.014*(X*cos(loop)[:, None]+Y*sin(loop)[:, None])
            curl += UP*(.015+.00159*loop)[:, None]
            stem(g, np.vstack((p, p+.029*UP, curl)), .00121,
                 colour0[j]*1.25, sides=8, key=key)
        else:
            loop = np.linspace(0., TAU*1.3, 17)
            curl = (p+d+.009*(sin(loop)[:, None]*forward+(1.-cos(loop))[:, None]*side)+
                    (.0037*loop)[:, None]*UP)
            stem(g, curl, .00093, colour0[j]*1.121, sides=8, key=key, hint=UP)
        if node == 15 and key%3:
            pod = mix([.182, .208, .053], [.261, .182, .063], dryness)
            peapod(g, p+d*.75+.005*sin(.75*np.pi)*UP, forward, pod, key)
        for n in range(1+int(j%3 == 0)):
            for wing in (-1., 1.):
                u0 = .25+.5*n
                root = p+d*u0+.005*sin(u0*np.pi)*UP
                angle = a+wing*rng.uniform(.613, 1.322)
                radial, across = X*cos(angle)+Y*sin(angle), Y*cos(angle)-X*sin(angle)
                u = np.linspace(.0, 1., 13)[:, None]
                w = np.array([-1., -.589, -.241, -.076, 0., .076, .241, .589, 1.])[None]
                width = rng.uniform(.012, .024)*(.046+sin(u*np.pi)**.62)
                x = u*rng.uniform(.037, .062)
                droop = rng.uniform(.016, .039)
                z = .014*sin(u*np.pi)-droop*u**2+width*(.257*w*w-.213*wing*w)
                xyz = root+x[:, :, None]*radial+(width*w)[:, :, None]*across+z[:, :, None]*UP
                veins = np.exp(-abs(w)*8.)*(.413-.30*u)
                tint = mix(colour0[j], [.257, .223, .106], veins)
                flecks = .181*noise(u*4.+key, w*4., key+j)
                blade(g, xyz, colour(tint, .88+.15*cos(w*4.)+flecks),
                      .638+.146*flecks, surface.PEA)
