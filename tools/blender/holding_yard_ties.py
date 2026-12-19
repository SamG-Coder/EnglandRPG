"""Binding the last upright of the lane hurdle and hanging a gate bight."""
import numpy as np

from aperture_craft import TAU, colour, cos, sin
from holding_yard_forms import UP, X, Y, PALE, stem
from holding_yard_surface import CORD

STANDOFF = .181
KEEPER = .633


def strand(g, path, radius, dye, key, hint, sides=18):
    """A single rope. Carry three raised lays through every bend."""
    d = np.gradient(path, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    v = np.cross(d, hint)
    v /= np.linalg.norm(v, axis=1)[:, None]
    u = np.cross(v, d)
    distance = np.r_[0., np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))][:, None]
    t = np.arange(sides)*TAU/sides
    phase = 3.*t-distance*TAU/.029+key*.787
    lay = (.5+.5*cos(phase))**.653
    fuzz = .082*cos(5.*t-distance*117.2)+.139*sin(t-distance*26.7+key)
    r = radius*(.851+.211*lay+.127*fuzz)
    xyz = path[:, None]+(r*cos(t))[..., None]*u[:, None]+(r*sin(t))[..., None]*v[:, None]
    g.grid(xyz, colour(dye, .731+.365*lay+fuzz), .013, .813-.07*lay,
           around=True, caps=True, material=CORD)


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
    """Two tight turns and a crossing turn above the sloped stop peg."""
    panel = np.argmin(abs(xyz[..., 2].mean(1)-peg[2]-.04))
    theta = np.arange(33)*TAU/33.
    stake = base[:2]+np.column_stack((.043*cos(theta), sign*STANDOFF+.042*sin(theta)))
    curve = outline(np.vstack([xyz[panel, :, :2], stake]))
    n = len(curve)
    j = np.argmin(np.linalg.norm(curve-peg[:2], axis=1))
    ids = np.arange(3*n+1)
    path = np.column_stack((curve[(ids+j) % n], peg[2]+.024+.0141*ids/n))
    path[:, 2] += .00271*cos(TAU*ids/n+.28*key)
    dye = PALE*.439
    strand(g, path, .00692, dye, key, UP)
    # Frapping turn catches the ends over the peg. One short end hangs
    # against the early wood and the other is tucked under the standing part.
    p = .5*(path[0]+path[-1])
    a = np.linspace(-.5, .5, 89)
    end = (p+X*(.0126*cos(4.*np.pi*a))[:, None]+
           UP*(.0304*sin(4.*np.pi*a))[:, None]+Y*(.031*a)[:, None])
    strand(g, end, .00563, dye*1.07, key+2, Y)
    for sign, at in ((-1, end[0]), (1, end[-1])):
        fall = .063 if sign > 0 else .117
        a = np.linspace(.0, 1., 20)[:, None]
        tail = at+.021*sin(a*np.pi)*X-a*UP*fall+.033*sign*Y*a
        strand(g, tail, .0052, dye, key+3, X, 14)
        for i in range(3):
            q = tail[-1]
            r = .00234
            tip = q-.019*UP+.009*(i-1)*Y+.0033*X
            stem(g, [q, .48*q+.52*tip+.002*X, tip], [r, r*.73, r*.51],
                 dye*1.26, sides=8, key=key+i, hint=X, material=CORD)


def bight(g, horn, along, out, key):
    """A tie retained at one horn, with a narrow folded bight hanging free."""
    a = np.linspace(.0, TAU*2.64, 114)
    turns = (horn-out*(.057+.026*a/a[-1])[:, None]+
             .01948*(cos(a)[:, None]*along+sin(a)[:, None]*UP))
    strand(g, turns, .00491, PALE*.487, key, out)
    a = np.linspace(.0, np.pi, 28)
    t = np.linspace(.0, 1., 67)[1:-1]
    h, r = .313, .031
    drift = .024+.007*t+.0028*sin(TAU*t)
    x = np.r_[.024*cos(a), -drift, -r*cos(a), drift[::-1], .024]
    z = np.r_[.024*sin(a), -h*t, -h-r*sin(a), -h*t[::-1], .0]
    depth = -.071-.019*cos(z*11.)-.173*x-.0057*sin(16.7*z)
    line = horn+along*x[:, None]+UP*z[:, None]+out*depth[:, None]
    strand(g, line, .00525, PALE*.514, key+12, out)
