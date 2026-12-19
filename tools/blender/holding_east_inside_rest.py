"""A low four-post bed frame, straw tick and folded-back cover at the SW end."""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, sin
from holding_craft_maps import FADED_WOOL, LINEN
from holding_east_inside_frame import Part
from holding_neighbours_forms import ELM, FLAX, stock
from holding_yard_forms import OAK, PALE, UP, X, Y, rod, stem


def bed(frame, walls):
    g = Part(frame, "Low rails, pierced bedposts and split laths")
    for side in (-1, 1):
        x, y = .966*side, .417*side
        stock(g, [x, -.425, .163], [x, .425, .163], .078, .052, 311+side, ELM*.674)
        stock(g, [-.976, y, .149], [.976, y, .149], .098, .06, 421+side,
              ELM*(.736+.075*side))
        if side == -1:
            stock(g, [x, -.437, .369], [x, .437, .369], .067, .046, 554, OAK*.689)
        for j in (-1, 1):
            v = .417*j
            stock(g, [x, v, -.029], [x, v, .337-.11*side+.005*j],
                  .085, .081, 11*side+7*j, OAK*.706, X)
            rod(g, [x, v-.042, .127], [x, v+.042, .127],
                .0087, PALE*.517, sides=18, steps=6, key=231+side+j)
            rod(g, [x-.045, v, .174], [x+.045, v, .174],
                .0084, PALE*.472, sides=18, steps=5, key=112+j)
            if side == -1:
                rod(g, [x-.043, v, .368], [x+.043, v, .368],
                    .0079, PALE*.524, sides=18, steps=5, key=240+j)
    for i, x in enumerate(np.linspace(-.864, .864, 14)):
        stock(g, [x-.0024*cos(i), -.443, .208], [x+.002*sin(i), .444, .208],
              .022, .104+.008*sin(i*5.697), 331+i, ELM*(.716+.128*cos(i)))
    g.object()
    frame.box(walls, .0, .0, 2.023, 1.089)


def rounded(t, exponent):
    """Soft corners without a singular derivative at a quadrant boundary."""
    return t*(t*t+.0027)**(.5*exponent-.5)


def tick_surface(x, angle):
    """Shared support surface. Angle zero lies on the room-facing seam."""
    side = rounded(cos(angle), .698)
    lift = rounded(sin(angle), .661)
    end = ramp(abs(x), .759, .919)
    width = .442-.073*end+.005*sin(15.*x)+.0034*cos(28.*x)
    y = side*width
    z = .2889+(.0707-.041*end)*lift+.00116*end
    pull = .012*end*sin(39.*y+7.*x)
    ripple = .0032*cos(16.*x+4.*cos(8.1*y)-9.*y)+.0019*sin(45.*x+32.*y)
    uneven = .0081*noise(x*4.3, y*6.2, 613)
    z += ramp(lift, -.72, .791)*(ripple+uneven+pull)
    return np.stack(np.broadcast_arrays(x, y, z), axis=-1)


def casing(frame):
    g = Part(frame, "Stuffed ticking with a closed side seam", LINEN)
    x = np.r_[-.922, -.92, -.916, np.linspace(-.911, .911, 127),
              .916, .92, .922][:, None]
    a = TAU*np.arange(88)/88
    p = tick_surface(x, a)
    y = p[..., 1]
    shade = .771+.18*noise(x*7., y*9., 392)+.102*sin(a)+.082*cos(y*25.)
    g.grid(p, colour([.319, .227, .139], shade), .009, .918,
           around=True, caps=True, cap_material=LINEN)
    # Only the short exposed length at the head is regularly stitched.
    u = np.linspace(-.921, .92, 168)
    for angle in (.0, np.pi):
        stem(g, tick_surface(u, angle), .00241, [.211, .127, .072],
             sides=10, key=75, hint=Y)
    for k in range(31):
        t = np.linspace(0., 1., 7)
        x = -.911+.01157*k+(.0053+.00082*cos(k))*t
        path = tick_surface(x, .038+.008*sin(2.*k+t))
        path[:, 1] += .00112*sin(np.pi*t)-.00035
        stem(g, path, .00043, [.276, .192, .105], key=k, material=FLAX)
    return g.object()


def bolster(frame):
    """A tied bolster laid across the ticking. Match its underside to the bed."""
    g = Part(frame, "End-tied linen bolster", LINEN)
    v = np.linspace(-1., 1., 101)[:, None]
    a = TAU*np.arange(64)/64
    end = ramp(abs(v), .728, .929)
    scale = 1.-.817*end+.096*ramp(abs(v), .941, 1.)
    gather = end*(.04*cos(8.*a+5.*v)+.027*sin(12.*a+19.*v))
    y = v*.362+.0*a
    x = -.694-.014*v+(.129*scale+.005*cos(11.*v)+.029*gather)*rounded(cos(a), .822)
    # Surface angle giving the same transverse coordinate on the ticking.
    theta = np.arccos(np.sign(v)*abs(v*.362/.445)**(1./.698))
    base = tick_surface(x, theta)[..., 2]
    base = base+(.342-base)*end
    lift = rounded(-sin(a), .768)
    z = base+.059+(.0591*scale+.068*gather)*lift+.019*end
    z += (1.-end)*ramp(lift, -.79, .68)*(.0043*sin(14.*v+2.*a)-.009*cos(7.*v))
    p = np.stack((x, y, z), axis=-1)
    shade = .882+.093*noise(v*5., x*13., 722)-.126*end+.051*cos(7.*a+v)
    g.grid(p, colour([.419, .307, .183], shade), .014, .884, around=True,
           caps=True, cap_material=LINEN)
    for i, sign in enumerate((-1, 1)):
        j = 3 if sign < 0 else -4
        line = p[j]
        for s in (-1, 1):
            path = np.concatenate([line, line[:1]])+.00132*s*Y
            stem(g, path, .00156, [.212, .126, .059], sides=10,
                 key=s+i, hint=Y, material=FLAX)
    return g.object()


def cover(frame):
    """An uninterrupted wool cover. Continue the same grid over a turned fold."""
    g = Part(frame, "Faded wool cover with the top edge turned back", FADED_WOOL)
    t = np.r_[np.linspace(-1., -.74, 13)[:-1], np.linspace(-.74, .74, 81),
              np.linspace(.74, 1., 13)[1:]][:, None]
    s = np.r_[np.linspace(-.208, -.03, 23)[:-1], np.linspace(-.03, .0, 14)[:-1],
              np.linspace(.0, 1.333, 155)]
    # Continuing in material space from the returned edge to the foot of
    # the bed avoids stretching the woven pattern around the fold.
    turn = np.clip(1.+s/.03, .0, 1.)*np.pi
    flap = np.clip(-s-.03, .0, None)
    run = np.maximum(s, .0)+flap-.00955*sin(turn)
    rise = .00955*(1.+cos(turn))-.01456*ramp(flap, .0, .091)
    edge = ramp(abs(t), .70, 1.)
    x = -.471+run+.025*t+.0141*cos(7.*t)+.0062*sin(6.17*run+5.21*t)
    x += .057*sin(4.5*t-.34)*ramp(run, .613, .021)
    x += .023*sin(3.4*t+1.6)*ramp(flap, .026, .159)
    angle = np.clip(t/.74, -1., 1.)*np.pi*.5
    xyz = tick_surface(x, np.pi*.5-angle)
    # The outside needs room to clear the rail and the edge of the laths.
    fall = np.clip((abs(t)-.74)/.26, .0, 1.)
    pull = .019*sin(17.*x+t*4.3)+.009*sin(47.*x+8.*t)+.012*noise(x*7., 3.*t, 407)
    pleats = .0062*sin(17.3*x-7.8*t)+.0042*cos(42.7*x+5.6*t)
    lift = (.0237*np.exp(-((x+.097+.214*t+.043*sin(5.34*t))/.055)**2)+
            .0116*np.exp(-((x-.247-.091*t)/.04)**2))
    lift += .0041*(1.+sin(7.*t+13.8*x))*ramp(abs(t), .167, .722)
    offset = .00131+rise+lift+.0058*ramp(x, .759, .845)
    x0, y, z = xyz.transpose(2, 0, 1)
    foot = .073*ramp(abs(x), .759, .919)
    y = y+sin(angle)*(offset+(.019+foot)*ramp(abs(t), .61, .736)+(.029+pull)*edge)
    z = z+cos(angle)*offset+pleats*edge
    z -= fall*(.162+.041*sin(5.42*x)+.016*t+.007*sin(26.*x)+.035*noise(x*5., t, 718))
    p = np.stack((x0, y, z), axis=-1)
    ds = np.gradient(p, s, axis=1)
    dt = np.gradient(p, t[:, 0], axis=0)
    normal = np.cross(ds, dt)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    hem = ramp(abs(t), .979, 1.)+ramp(s, -.199, -.208)+ramp(s, 1.324, 1.333)
    depth = (.00143+.00044*hem)[..., None]
    front = p+normal*depth
    back = p-normal*depth
    wave = noise(x*7., y*4.+2.*z, 261)
    shade = .918+.104*wave-.128*hem-.084*edge
    tint = np.array([.211, .087, .046])
    # The same fold returns through two layers and two narrow bound hems.
    g.grid(front, colour(tint, shade), .011, .87)
    g.grid(back[::-1], colour(tint*.904, shade[::-1]), .011, .889)
    for j in (0, -1):
        for axis in (0, 1):
            face, underside = (q if axis == 0 else q.transpose(1, 0, 2)
                               for q in (front, back))
            band = np.stack((face[j], underside[j]))
            g.grid(band if bool(j) != bool(axis) else band[::-1],
                   tint*.807, .01, .898)
    # The partly exposed thread holding the turned edge follows the whole
    # width, including the corners as they drop over the sides.
    hemline = back[:, 1]
    stem(g, hemline, .00136, tint*.753, sides=10, key=31,
         hint=X, material=FADED_WOOL)
    for i in range(0, len(hemline)-1):
        t = np.linspace(.0, 1., 6)[:, None]
        outer = back[i, 0]+.58*t*(back[i+1, 0]-back[i, 0])
        start = hemline[i]+.58*t*(hemline[i+1]-hemline[i])
        path = start+.68*(outer-start)-(.00096*sin(np.pi*t)-.00046)*normal[i, 0]
        stem(g, path, .00037, [.224, .143, .082], sides=8,
             key=485+i, hint=X, material=FLAX)
    return g.object()
