"""Binding the last upright of the lane hurdle and hanging a gate bight."""
import numpy as np

from aperture_craft import TAU, colour, cos, quads, ramp, sin
from holding_yard_forms import UP, X, Y, PALE, stem
from holding_yard_surface import CORD, chart

STANDOFF = .181
KEEPER = .633


def strand(g, path, radius, dye, key, hint, sides=18, *, closed=False):
    """A single rope. Carry three raised lays through every bend."""
    d = (np.roll(path, -1, 0)-np.roll(path, 1, 0) if closed
         else np.gradient(path, axis=0))
    d /= np.linalg.norm(d, axis=1)[:, None]
    v = np.cross(d, hint)
    v /= np.linalg.norm(v, axis=1)[:, None]
    u = np.cross(v, d)
    distance = np.r_[0., np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))][:, None]
    t = np.arange(sides)*TAU/sides
    pitch = .029
    if closed:
        length = distance[-1, 0]+np.linalg.norm(path[-1]-path[0])
        pitch = length/round(length/pitch)
    phase = 3.*t-distance*TAU/pitch+key*.787
    lay = (.5+.5*cos(phase))**.653
    fuzz = .082*cos(5.*t-distance*117.2)+.139*sin(t-distance*26.7+key)
    r = radius*(.851+.211*lay+.127*fuzz)
    xyz = path[:, None]+(r*cos(t))[..., None]*u[:, None]+(r*sin(t))[..., None]*v[:, None]
    uv, start = None, g.first
    if closed:
        # Turn the length chart back at the toe, keeping metric scale
        # through the returning splice without a long closing triangle.
        uv = chart(xyz, True).reshape(len(path), sides, 2)
        run = distance[:, 0].copy()
        toe = np.argmin(abs(run-.5*length))
        run[toe+1:] = (length-run[toe+1:])*run[toe]/(length-run[toe])
        uv[..., 1] = run[:, None]+uv[0, 0, 1]
    g.grid(xyz, colour(dye, .731+.365*lay+fuzz), .013, .813-.07*lay,
           around=True, caps=not closed, material=CORD, uv=uv)
    if closed:
        seam = quads(2, sides, around=True)
        g.faces.append(np.where(seam < sides, g.first-sides+seam, start+seam-sides))


def binding(g, centre, turns, key):
    """Short binding around an end stave, or the paired repair stakes."""
    repair = turns == 3
    radius = .005 if repair else .0047
    broad, narrow = (.065, .061) if repair else (.0345, .0334)
    pitch = .01167 if repair else .0145
    end = .5*turns
    t = np.linspace(-end, end, 1+turns*24)
    angle = TAU*t+key*.7
    rise = pitch*(t+.11*sin(2.*angle+key))
    # Bend the ends out of the standing turn before they drop. Both
    # lengths and the body of the binding share one continuous strand.
    s = np.linspace(.0, 1., 7)[1:]
    shoulder = .531*sin(.5*np.pi*s)
    angle = np.r_[angle[0]-shoulder[::-1], angle, angle[-1]+shoulder]
    reach = .0151*ramp(s, .0, .39)
    reach = np.r_[reach[::-1], np.zeros_like(t), reach]
    rise = np.r_[rise[0]-.052*s[::-1]**1.53, rise, rise[-1]-.068*s**2.47]
    path = centre+np.column_stack(((broad+reach)*cos(angle),
                                   (narrow+reach)*sin(angle), rise))
    strand(g, path, radius, PALE*(.41 if repair else .56), key, UP, 10)


def outline(points):
    """The tensioned rope bridges hollows but follows the high points."""
    ordered = points[np.lexsort((points[:, 1], points[:, 0]))]
    hull = []
    for half in (ordered, ordered[::-1]):
        run = []
        for p in half:
            while len(run) >= 2:
                x, y = run[-1]-run[-2]
                u, v = p-run[-1]
                if x*v-y*u > .0:
                    break
                run.pop()
            run.append(p)
        hull.extend(run[:-1])
    body = np.array(hull)
    # Densify first. Repeated averaging of a sparse contour cuts corners.
    def station(poly, pitch):
        p = np.vstack((poly, poly[0]))
        d = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        s = np.linspace(.0, d[-1], round(d[-1]/pitch), endpoint=False)
        return np.stack([np.interp(s, d, v) for v in p.T], axis=1)
    curve = station(body, .00531)
    for _ in range(5):
        curve = .5*curve+.25*(np.roll(curve, 1, 0)+np.roll(curve, -1, 0))
    tangent = np.roll(curve, -1, 0)-np.roll(curve, 1, 0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    return curve+.0056*tangent[:, ::-1]*[1., -1.]


def lashing(g, xyz, base, peg, sign, key):
    """Three tight turns and a crossing turn above the sloped stop peg."""
    panel = np.argmin(abs(xyz[..., 2].mean(1)-peg[2]-.04))
    theta = np.arange(33)*TAU/33.
    stake = base[:2]+np.column_stack((.043*cos(theta), sign*STANDOFF+.042*sin(theta)))
    curve = outline(np.vstack([xyz[panel, :, :2], stake]))
    n = len(curve)
    j = np.argmin(np.linalg.norm(curve-peg[:2], axis=1))
    ids = np.arange(3*n+1)
    path = np.column_stack((curve[(ids+j) % n], peg[2]+.04515+.01562*(ids/n-1.5)))
    path[:, 2] += .00271*cos(TAU*ids/n+.28*key)
    dye = PALE*.439
    strand(g, path, .00678, dye, key, UP)
    # Frapping turn catches the ends over the peg. One short end hangs
    # against the early wood and the other is tucked under the standing part.
    p = .5*(path[0]+path[-1])
    a = np.linspace(-.5, .5, 89)
    end = (p+X*(.01482*cos(4.*np.pi*a))[:, None]+
           UP*(.0324*sin(4.*np.pi*a))[:, None]+Y*(.031*a)[:, None])
    strand(g, end, .00563, dye*1.07, key+2, Y)
    for sign, at in ((-1, end[0]), (1, end[-1])):
        fall = .063 if sign > 0 else .117
        a = np.linspace(.0, 1., 20)[:, None]
        tail = at+.021*sin(a*np.pi)*X-a*UP*fall+.033*sign*Y*a
        strand(g, tail, .0052, dye, key+3, X, 14)
        for i in range(3):
            # Separate the three fibre ends inside the standing cord.
            angle = TAU*i/3.
            q = tail[-1]+.0026*(cos(angle)*X+sin(angle)*Y)+.0013*UP
            r = .00214
            tip = q-.019*UP+.009*(i-1)*Y+.0033*X
            stem(g, [q, .48*q+.52*tip+.002*X, tip], [r, r*.73, r*.51],
                 dye*1.26, sides=8, key=key+i, hint=X, material=CORD)


def bight(g, horn, along, out, key):
    """A tie retained at one horn, with a narrow folded bight hanging free."""
    a = np.linspace(.0, TAU*2.64, 114)
    turns = (horn-out*(.0535+.0295*a/a[-1])[:, None]+
             .01948*(cos(a)[:, None]*along+sin(a)[:, None]*UP))
    strand(g, turns, .00491, PALE*.487, key, out)
    a = np.linspace(.0, np.pi, 28)
    t = np.linspace(.0, 1., 67)[1:-1]
    h, r = .313, .031
    drift = .024+.007*ramp(t, .0, 1.)+.0028*sin(TAU*t)*ramp(t, .0, .16)
    x = np.r_[.024*cos(a), -drift, -r*cos(a), drift[::-1]]
    z = np.r_[.024*sin(a), -h*t, -h-r*sin(a), -h*t[::-1]]
    depth = -.071-.019*cos(z*11.)-.173*x-.0057*sin(16.7*z)
    line = horn+along*x[:, None]+UP*z[:, None]+out*depth[:, None]
    strand(g, line, .00525, PALE*.514, key+12, out, closed=True)
