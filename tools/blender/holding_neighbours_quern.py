"""South dwelling. A domestic rotary quern with a small batch in preparation."""
import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_yard_forms import OAK, PALE, RIND, UP, X, Y, rod, stem, wrap
from holding_craft_maps import CLAY, LINEN
import holding_yard_surface as surface
from holding_neighbours_forms import ELM, RUBBED, Group, LAVA, MEAL, Site, bench, stock, turn

STONE = np.array([.067, .059, .051])
HUSK = np.array([.424, .237, .084])
MALT = np.array([.422, .288, .136])
CENTRE = np.array([-.351, .019, 0.])
SOCKET = np.array([.047, .146, 0.])


def stone(g, p, upper):
    """Two separate millstones with complementary faces and an open feed eye."""
    key = 743 if upper else 211
    n = 192
    a = np.arange(n)*TAU/n
    radius = .218 if upper else .222
    end = .0291 if upper else .01085
    # The outer perimeter is slightly chipped. The inside of the eye tapers.
    broken = noise(21.*cos(a), 21.*sin(a), key)
    outline = radius+.00138*cos(5.*a+key)+.00105*sin(9.*a+key)+.00246*broken
    outline -= .0042*(.5+.5*cos(7.*a+key))**29
    rim = np.array([.0, .0021, .005, .012, .021, .034, .045, .059, .063, .067])
    if not upper:
        rim *= 1.225
    rock = noise(a*21., rim[:, None]*94., key)
    radial = outline+.0014*rock
    radial[[0, -1]] -= .0032
    radial[[1, -2]] -= .00087
    level = rim[:, None]+(.0842 if upper else 0.)
    lift = np.sin(np.linspace(0., np.pi, len(rim)))[:, None]
    level = level+.00071*rock*lift

    def place(r, z):
        return p+np.stack((r*cos(a), r*sin(a), np.broadcast_to(z, np.shape(r*cos(a)))), axis=-1)

    wall = place(radial, level)
    wear = ramp(rim[:, None], .052, .068) if upper else ramp(rim[:, None], .079, .061)
    dust = ramp(rock, -.16, .72)*(.125+.098*wear)
    tone = mix(STONE, MALT, dust)
    g.grid(wall, colour(tone, .949+.284*rock+.186*broken), .012, .853+.081*rock, around=True)

    # Ring direction reverses on the underside. The two faces fall gently
    # towards the outer edge, where the meal leaves the narrow working gap.
    outer = radial[0] if upper else radial[-1]
    t = np.linspace(0., 1., 12)[:, None]
    radial_face = outer*(1.-t)+end*t
    z = level[0 if upper else -1]+.011*t
    scoring = (.5+.5*cos(a*21.+3.4*t))**12
    z += (.00066 if upper else -.00066)*scoring*sin(np.pi*t)
    face = place(radial_face, z)
    polished = colour(STONE, 1.23-.51*scoring+.072*cos(a*16.))
    if upper:
        face, polished = face[::-1], polished[::-1]
    g.grid(face, polished, .026, .609, around=True, uv=(face-p)[..., :2])
    if upper:
        # Depress the blind handle socket into the full depth of the runner.
        # Dense stations at the rim of the socket keep its shoulder distinct.
        t = np.linspace(0., 1., 61)[:, None]
        r = radial[-1]*(1.-t)+end*t
        ax, ay = r*cos(a), r*sin(a)
        hole = np.hypot(ax-SOCKET[0], ay-SOCKET[1])
        shoulder = ramp(r, .061, .042)
        opening = ramp(r, .034, end)
        chipped = noise(ax*63., ay*58., key)
        tooling = cos(a*34.+r*5.)*.00043*shoulder
        z = level[-1]+.003*t+.0168*shoulder-.005*opening
        z += (.0018*chipped+tooling+.00074*cos(a*9.))*sin(t*np.pi)
        z -= .038*ramp(hole, .0185, .012)
        dust = .185*ramp(r, .076, .033)*ramp(chipped, -.446, .64)
        tint = mix(STONE, MALT, dust)
        gain = 1.+.219*chipped-.681*ramp(hole, .022, .012)+.067*cos(a*19.+r*31.)
        top = place(r, z)
        g.grid(top, colour(tint, gain), .019, .756+.062*chipped,
               around=True, uv=(top-p)[..., :2])
        inside = np.array([.0, .032, .084, .244, .719, .935, 1.])[:, None]
        eye = place(end-.0052*sin(inside*np.pi),
                    top[-1, :, 2]-p[2]+(face[0, :, 2]-top[-1, :, 2])*inside)
        g.grid(eye, colour(STONE, .746+.139*inside+.247*broken), .022, .732, around=True)
    else:
        t = np.linspace(0., 1., 4)[:, None]
        eye = place(end+0.*t, (face[-1, :, 2]-p[2])*(1.-t))
        g.grid(eye, STONE*.587, .017, .791, around=True)
        bottom = place(end+t*(radial[0]-end), 0.)
        g.grid(bottom, STONE*.771, .014, .834, around=True, uv=(bottom-p)[..., :2])


def mill(site):
    lower = Group(site, "Pitted lava bedstone", LAVA)
    upper = Group(site, "Collared runner and open feed eye", LAVA)
    millwork = Group(site, "Spindle, bridge and worn turning grip")
    p = CENTRE+(site.top-.00039)*UP
    stone(lower, p, False)
    stone(upper, p, True)
    # The bridge spans the eye and seats in two shallow sockets. A projecting
    # pin in the stationary stone locates the rotating assembly.
    rod(millwork, p+.002*UP, p+.131*UP, .01136, RUBBED, end=.0098, sides=36,
        steps=9, key=43, rough=.604)
    stock(millwork, p+.121*UP-.040*X, p+.121*UP+.040*X,
          .015, .0124, 320, RUBBED*.842)
    pivot = p+SOCKET
    shape = [(.009, .114), (.0116, .116), (.0122, .144), (.0135, .151),
             (.015, .153), (.0155, .165), (.0149, .178), (.0127, .196),
             (.0121, .242), (.0133, .274), (.014, .286), (.0145, .291),
             (.0138, .294), (.0115, .296), (.008, .297)]
    turn(millwork, pivot, UP, shape, ELM*.655, surface.TIMBER, 988,
         rough=.562, gloss=.032, jitter=.019, sides=42)
    return lower.object(), upper.object(), millwork.object()


def grain(g, p, size, angle, key):
    """A small hull with a visible crease and a tapered end."""
    a = np.arange(8)*TAU/8.
    t = np.array([-.94, -.731, -.15, .32, .71, .94])[:, None]
    u, v = X*cos(angle)+Y*sin(angle), Y*cos(angle)-X*sin(angle)
    shape = size*(1.-.127*t)*np.sqrt(1.-t**2)
    cross = v*cos(a)[:, None]+UP*(.838*sin(a)-.23*ramp(sin(a), .785, 1.))[:, None]
    xyz = p+.0038*size*t[:, :, None]*u+.00159*shape[:, :, None]*cross
    tint = colour(HUSK, .89+.161*sin(key)+.163*cos(a+key)+.088*t)
    g.grid(xyz, tint, .016, .726, around=True, caps=True, material=MEAL)


def mound(g, p, size, height, key):
    """Small batch inside a bowl, the base and slope sampled for loose kernels."""
    count = 46
    t = np.linspace(0., 1., 13)[:, None]
    angle = TAU*np.arange(count)/count
    r = size*(1.-.929*t)
    z = p[2]+height*(1.-(r/size)**1.7)+.0012*sin(7*angle+key)*t*(1.-t)
    points = np.stack((p[0]+r*cos(angle), p[1]+r*sin(angle), z), axis=2)
    gain = 1.+.118*noise(points[:, :, 0]*137., points[:, :, 1]*113., key+31)
    g.grid(points, colour(MALT, gain), .013, .815, around=True, caps=True,
           material=MEAL, cap_material=MEAL)
    rng = np.random.default_rng(key)
    for j in range(175):
        a = rng.uniform(.0, TAU)
        dist = rng.uniform(.13, .983)**.5
        centre = p+dist*size*(X*cos(a)+Y*sin(a))+(height*(1.-dist**1.7)+.00054)*UP
        grain(g, centre, rng.uniform(.826, 1.162), rng.uniform(.0, TAU), j+key)


def sack(g, p):
    """A loosely drawn linen bag with a flattened base and a twisted tie."""
    a = TAU*np.arange(76)/76.
    t = np.linspace(0., 1., 42)[:, None]
    z = t*.239
    width = np.interp(t, [0., .061, .219, .491, .661, .776, .834, .957, 1.],
                       [.091, .103, .116, .105, .063, .027, .024, .049, .051])
    wrinkle = .12*sin(7.*a+t*7.)+.047*sin(17.*a-t*4.)+.133*cos(4.*a+3.*t)
    gather = ramp(t, .39, .833)
    width = width*(1.+wrinkle*(.451+gather))
    x = width*cos(a)+.029*t*t+.013*sin(4.*t)
    y = width*sin(a)*.727+.011*t
    h = z+.012*sin(6.*a+t)*ramp(t, .74, 1.)
    shell = np.stack((x, y, h), axis=-1)
    inner = shell[-1:-8:-1]*[.921, .921, .996]
    cloth = np.vstack((shell, inner))+p
    shade = 1.+.083*sin(a*19.+.063)+.58*wrinkle
    g.grid(cloth, colour([.371, .265, .158], np.vstack((shade, shade[-1:-8:-1]*.62))),
           .016, .861, around=True, caps=True, material=LINEN)
    centre = p+np.array([.0171, .009, .193])
    wrap(g, centre, UP, .029, .021, 2.75, .00246, .015, OAK*.729, 642, True)


def dress(site):
    g = Group(site, "Open bowl, grain, cloth bag and scoop")
    # The hollow turned bowl has a low foot and a rounded rim.
    p = np.array([.448, .091, site.top-.00031])
    bowl = [(.051, 0.), (.062, 0.), (.065, .001), (.066, .005), (.065, .008),
            (.077, .011), (.096, .019), (.116, .035), (.132, .054), (.143, .077),
            (.148, .092), (.148, .096), (.146, .099), (.142, .1), (.139, .098),
            (.137, .093), (.133, .081), (.121, .06), (.108, .045), (.089, .031),
            (.066, .022), (.036, .019), (.016, .018)]
    turn(g, p, UP, bowl, ELM*.865, surface.CARVED, 738, gloss=.029, rough=.572,
         jitter=.0065, sides=88, uv=(Y+.418*UP, X))
    mound(g, p+.067*UP, .1288, .027, 367)
    sack(g, np.array([.627, -.154, site.top-.0006]))
    # A shallow clay dish left close to the handle, with a darker throwing band.
    cup = [(.043, .0), (.049, .0), (.051, .003), (.052, .008), (.062, .019),
           (.069, .033), (.072, .047), (.072, .052), (.074, .054), (.075, .056),
           (.072, .059), (.068, .059), (.065, .057), (.064, .051), (.062, .036),
           (.057, .025), (.046, .015), (.029, .011), (.012, .011)]
    p = np.array([.109, -.122, site.top-.00036])
    turn(g, p, UP, cup, [.241, .102, .042], CLAY, 76, sides=72, jitter=.016)
    for j in range(15):
        t = j/14.
        grain(g, p+(.005+.009*t)*(X*cos(j*2.399)+Y*sin(j*2.399))+.0117*UP,
              .967, j, 852+j)
    # Short hollow wooden scoop laid on its heel and handle.
    centre = np.array([.086, .158, site.top-.00061])
    u = np.linspace(0., 1., 28)[:, None]
    s = np.linspace(-1., 1., 22)[None]
    width = .0422*np.sqrt(1.-(.973*(u-.496)*2.)**2)
    depth = .019*(.899*s**2+(2.*u-1.)**2*(1.-.89*s*s))
    shell = np.stack((width*s, (.175*u-.087)+s*0., depth), axis=-1)
    top = centre+shell+UP*.0059
    bottom = centre+shell
    grain_uv = shell[..., :2]
    g.grid(top, ELM*.926, .022, .651, uv=grain_uv, material=surface.CARVED)
    g.grid(bottom[:, ::-1], ELM*.684, .017, .713, uv=grain_uv[:, ::-1], material=surface.CARVED)
    for i in range(2):
        line = 0 if i == 0 else -1
        rim = np.array([bottom[line], top[line]])
        g.grid(rim if not i else rim[:, ::-1], ELM*.894, .022, .621, material=surface.END)
        flank = np.array([bottom[:, line], top[:, line]])
        wall = flank if i else flank[:, ::-1]
        g.grid(wall, ELM*.897, .022, .621, uv=(wall-centre)[..., [2, 1]], material=surface.CARVED)
    stem(g, [centre+[.0, -.074, .019], centre+[.0, -.101, .018],
             centre+[.0, -.127, .014], centre+[.0, -.169, .008],
             centre+[.0, -.186, .008]], [.0095, .0083, .0072, .0088, .0067],
         ELM*.748, key=893, sides=18, hint=X, oval=.906, material=surface.CARVED)
    rng = np.random.default_rng(405)
    for i in range(76):
        a = rng.uniform(-.172, 1.869)
        shift = (rng.uniform(.227, .259) if i > 18 else rng.uniform(.253, .278))
        pos = CENTRE+shift*(X*cos(a)+Y*sin(a))+(site.top+.00067)*UP
        if abs(pos[1]) > .009:
            grain(g, pos, rng.uniform(.771, 1.121), rng.uniform(0., TAU), i)
    return g.object()


def southern(ground, boxes):
    site = Site(ground, -7.31, -6.10, Y, "South meal", .718)
    bench(site, boxes, 1.618, .664, .058, 576)
    mill(site)
    dress(site)
