"""Physical longitudinal hardwood surfaces for the village.

Chart U crosses the stock, V runs from butt to tip. Distances, relief and
wheel or edge marks are in metres. One periodic section of a bole gives
both radial and near-tangential figure. The cut ends have their own charts.
"""
import numpy as np

from holding_build_maps import smooth

TAU = 2.*np.pi
CARVED = 34
CARVED_SPEC = (1024, 1536, .380, .910, 2731, .928)


def eyes(f, width, length, carved):
    """Fibre deflection, branch wood and a few fine checks at cut knots."""
    out = np.zeros((4, f.h, f.w), 'f')
    # Centre, radius across and along the grain, rake of the limb, age.
    # Work timber includes saplings as well as much older branch sockets.
    if carved:
        sites = ((.271, .118, .0047, .0076, -.31, .42),
                 (.732, .742, .0061, .0102, .23, .57),
                 (.87, .266, .0022, .0037, .42, .48))
    else:
        sites = ((.083, .203, .0098, .0143, -.18, .63),
                 (.126, .281, .0042, .0072, .22, .55),
                 (.254, .582, .0178, .0286, .24, .91),
                 (.446, .776, .0066, .0103, -.47, .49),
                 (.533, .311, .0121, .0166, -.12, .88),
                 (.785, .874, .0132, .0217, -.32, .66),
                 (.974, .503, .0053, .0091, .46, .54),
                 (.681, .957, .0034, .0051, .1, .69))
    for i, (u, v, rx, ry, rake, age) in enumerate(sites):
        a = ((f.u.ravel()-u+.5) % 1.-.5)*(width/rx)
        b = ((f.v.ravel()-v+.5) % 1.-.5)*(length/ry)
        rows, cols = np.flatnonzero(abs(b) < 7.), np.flatnonzero(abs(a) < 5.)
        y = b[rows, None]
        x = a[None, cols]-rake*.27*y-.117*np.sin(1.37*y+i)
        dist = .86*x*x+y*y
        # Extend the grain gently upstream and downstream of the branch.
        shift = -1.21*rx*x*np.exp(-.353*x*x-.116*y*y)
        local = np.sqrt(dist)+.028*np.sin(9.*x+3.*y)+.037*np.sin(5.*y+.42*i)
        eye = smooth((1.13-local)*4.6)
        pith = np.exp(-dist*9.)
        rim = np.exp(-((local-1.066)/.113)**2)
        annulus = .5+.5*np.cos(TAU*(local*(1.36+rx*139.)+.22*y+i))
        # A few limbs split as they dry, with different lengths either side.
        sample = np.linspace(-7., 7., 31)
        gap = np.interp(y, sample, f.rng.uniform(-.095, .095, len(sample))).astype('f')
        gap += .018*np.cos(21.*y+4.*i)+.009*np.sin(58.*y+1.31*i)
        end = smooth((1.61+age+np.sin(2.1*i)-abs(y-.51*np.sin(i)))*1.69)
        split = np.exp(-((x-gap)/(.019+.014*end))**2)*end*age**2
        dark = age*(.317*eye+.466*rim+.279*annulus*eye+.317*pith+.47*split)
        depth = age*(.00021*eye+.00034*rim+.00016*eye*annulus+.00081*split)
        index = np.ix_(rows, cols)
        for target, value in zip(out, (shift, eye, dark, depth)):
            target[index] += value
    return out


def figure(f, width, shift, carved):
    """Cut nested annual shells at a varying distance from the pith."""
    bow = f(4, 5)
    sweep = .0061*bow+.00228*f(7, 9)+.000791*f(32, 17)
    drift = .0081*np.sin(TAU*(f.v+.14))+.00286*np.sin(TAU*(2.*f.v-.38))
    delta = (shift+(.589 if carved else 1.)*(sweep+drift))/width
    # A periodic near-tangential cut opens a broad crown wherever the
    # ring turns back across the grain. The flanks approach radial stock.
    offset = .043+.0067*f(2, 3)+.0093*np.sin(TAU*(f.v-.17))
    angle = np.pi*(f.u+delta-.437)
    span = width*1.273*np.sin(angle)/np.pi
    radius = np.hypot(span, offset)
    radial = smooth((abs(1.273*span*np.cos(angle))/radius-.286)*1.66)
    # The same growth sequence crosses both sides of the crown. Vary each
    # year's width, latewood fraction and hue together along its full trace.
    widths = f.rng.uniform(.00165, .00421, 190)
    years = np.r_[.0, np.cumsum(widths)]
    phase = np.interp(radius, years, np.arange(len(years))).astype('f')
    phase += .104*f(27, 19)+.042*f(89, 73)
    index = np.floor(phase).astype('i')
    phase -= index
    density, colour, boundary = f.rng.uniform(-1., 1., (3, len(years))).astype('f')[:, index]
    early = np.exp(-((phase-.151)/(.12+.042*boundary))**2)
    late = smooth((phase-.241-.079*boundary)*2.73)*smooth((1.-phase)*6.1)
    return delta, radial, early, late, density, colour, bow


def hardwood(f, carved=False):
    """A worn hewn face or finer diffuse-porous stock cut for small work."""
    width, length = f.pitch[0]*f.w, f.pitch[1]*f.h
    shift, knot, dark, sunk = eyes(f, width, length, carved)
    drift, radial, early, late, density, tone, bow = figure(f, width, shift, carved)
    # Keep vessel traces and slender splits running with the curved fibres.
    run = f(171, 11, drift)
    strand = f(583, 29, drift)
    fleck = f(951, 105, drift)
    tooth = f(814, 643, drift)
    cracks = smooth((-run-.36*strand-.875)*6.9)*smooth((-.11-bow)*2.91)
    pore = smooth((-strand-.46*fleck-.536)*4.87)
    # Broad rays cross a radial face. At a tangent they are reduced to
    # isolated, narrow streaks. The smoother carved ware has fewer flecks.
    rise = .0083*f(5, 11)+.00233*f(23, 30)
    rays = smooth((f(46, 284, .31*drift, rise)+.317*f(128, 343)-.697)*5.4)
    rays *= radial
    rays += (1.-radial)*smooth((f(368, 44, drift)-.787)*6.)
    # Shallow overlapping edge cuts with fine scratches across the grain.
    face = f(13, 42, .0, .0076*f(12, 11))
    heel = f(27, 132)
    stop = smooth((face-.52+.223*heel)*4.17)
    skip = smooth((.069-abs(face-.583+.147*heel))*14.)
    scratch = f.cuts(187 if carved else 351, .713, 10.3)
    pressure = smooth((.861+f(6, 9)+.33*bow)*.637)
    strength = .61 if carved else 1.
    groove = (.35+.683*early) if not carved else .49
    pore *= groove*(1.-knot)
    ring = (.147*late-.224*early+.082*density)*(1.-knot)
    grain = .087*run+.129*strand+.088*fleck+.062*tooth
    wear = .067*face+.068*heel-.102*skip-.079*stop
    tint = (1.006+grain+.104*bow+.081*pressure-.82*dark-.34*pore+
            strength*(ring+wear+.251*rays-.421*cracks)+.158*scratch)
    hue = .067*bow+.052*tone-.12*knot+.082*early-.071*rays-.104*pressure
    height = (.00017*bow+.000049*fleck+.000044*tooth-.000069*scratch-
              .00014*pore-strength*sunk+strength*(.00024*face-.000173*stop-
              .000071*skip+.000038*rays+.000124*ring-.00047*cracks+
              .000091*run+.000078*strand))
    rough = .877+.055*heel+.081*pore-.119*pressure-.101*rays+.071*dark
    return height, np.maximum(tint, .112), hue, rough


def section(vertices, triangles, chart, stock):
    """Follow the actual blank through the floor, wall and both exposed ends.

    Retain original vertices for unrelated materials in mixed objects such
    as the bowl and grain group. Components have disjoint source indices.
    """
    faces = triangles.reshape(-1, 3)
    a, b, c = stock[faces].astype(float).transpose(1, 0, 2)
    normal = abs(np.cross(b-a, c-a))
    use = (normal.max(axis=1) > 0.) & (chart[faces[:, 0], 2] == CARVED)
    # Number the four cases in stock space. The new plane is constant per
    # face, even on the lip where the cut curves sharply into the vessel.
    axis = np.zeros(len(faces), dtype=np.int32)
    axis[use] = 1+np.argmax(normal[use], axis=1)
    keys, remap = np.unique((4*faces+axis[:, None]).ravel(), return_inverse=True)
    source, plane = divmod(keys, 4)
    uv = chart[source].copy()
    xyz = stock[source]
    for i, axes in enumerate(((1, 2), (2, 0), (1, 0)), 1):
        use = plane == i
        uv[use, :2] = xyz[use][:, axes]
    # The end of the blank looks into the trunk. Pith outside the floor.
    end = plane == 1
    uv[end, 1] -= .125
    uv[end, 2] = 3
    return vertices[source], remap.astype(np.int32), uv
