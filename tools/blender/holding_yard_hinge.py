"""Wrought fittings for the open H01 gate, lengths in metres.

The strap follows the rail's slope. Its closed eye bears on a shoulder
over the bend in a fixed pin. Separate nails pass right through the wood.
"""
import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, quads, ramp, section, sin
from holding_yard_surface import METAL
from holding_yard_forms import UP, X, Y, IRON, RUST

EYE = .0136
PIN = .01085
HALF = .0235


def finish(g, xyz, key, wear, caps=True):
    """Hammer facets under oxide, with polish confined to rubbing surfaces."""
    x, y, z = xyz.transpose(2, 0, 1)
    pits = noise(164.1*x+47.7*y, 119.13*z+123.8*y, key)
    scale = noise(82.4*y-39.21*z, 74.66*x+61.71*z, key+2)
    brown = ramp(.68*scale+.73*pits, -.221, .53)*(1.-wear)
    base = mix(IRON*.958, RUST*1.77, brown)
    tint = colour(base, 1.031+.217*pits+.168*scale+.276*wear)
    g.grid(xyz, tint, .064+.041*pits+.149*wear,
           .687+.091*scale-.301*wear, around=True, caps=caps, material=METAL)


def collar(g, centre, r, aperture, height, key, washer=False):
    """Rounded edges turning inward to a true, open bore."""
    n = 48 if washer else 60
    theta = np.arange(n)*TAU/n
    h = height*.5
    wall = np.array([[.079, -1.], [.749, -1.], [.894, -.986], [.986, -.921],
                     [1., -.854], [1., -.617], [1., .037], [1., .67],
                     [.978, .92], [.896, .976], [.806, 1.], [.194, 1.],
                     [.057, .971], [.0, .879], [.0, .663], [.0, -.794], [.0, -.947]])
    s, t = wall.T[:, :, None]
    ripple = .00041*sin(3.*theta+key)+.00018*cos(7.*theta+1.81*t)
    lip = aperture+s*(r-aperture+ripple)
    z = h*t+.00047*s*(1.-abs(t))*sin(6.*theta+key)
    xyz = centre+np.stack((lip*cos(theta), lip*sin(theta), z), axis=2)
    start = g.first
    finish(g, xyz, key, np.maximum(1.-s, abs(t)**12)*.926, caps=False)
    seam = quads(2, n, True)
    seam[seam < n] += (len(wall)-1)*n
    seam[seam < 2*n] -= n
    g.faces.append(start+seam)


def pintle(g, centre, sign, key):
    """Square-rooted hook with a continuous bend and a dressed round bearing."""
    direction = X+.268*sign*Y
    direction /= np.linalg.norm(direction)
    side = np.cross(direction, UP)
    turn = np.linspace(0., np.pi*.5, 15)
    t = np.pad(turn, (5, 10), mode='edge')[:, None]
    cross = np.r_[.177, .104, .069, .043, .029, .022*(1.-sin(turn)), np.zeros(10)]
    z = np.r_[np.full(5, -.049), -.027-.022*cos(turn),
              -.024, -.021, -.018, -.007, .014, .023, .039, .046, .049, .0505]
    axis = centre+cross[:, None]*direction+z[:, None]*UP
    tangent = -cos(t)*direction+sin(t)*UP
    right = np.cross(tangent, side)
    a = np.arange(36)*TAU/36
    r = np.r_[.009, .013, .0137, .0137, .0139,
              np.linspace(.0138, .0121, len(turn)), .01143, np.full(6, PIN),
              .0107, .0098, .0081][:, None]
    root = ramp(cross[:, None], .001, .033)
    r = r*(1.+root*(.074*cos(4.*a)+.034*cos(7.*a+t)))
    shape = cos(a)[:, None]*side+sin(a)[None, :, None]*right[:, None]
    xyz = axis[:, None]+r[..., None]*shape
    wear = (.173+.747*ramp(z, -.031, -.018)*ramp(z, .036, .021))[:, None]
    finish(g, xyz, key, wear)
    collar(g, centre-(HALF+.004)*UP, .0196, .01132, .008, key+4, True)


def clench(g, p, along, rear, out, key):
    """A square nail driven from the strap, turned and buried on the far side."""
    # An upset, irregular head with a partly flattened high point.
    theta = np.arange(21)*TAU/21
    t = np.array([.0015, .00196, .00357, .0061, .0091, .0103])[:, None]
    r = np.array([.00251, .00418, .00613, .00783, .00816, .00621])[:, None]
    r = r*(1.+.084*cos(4.*theta+key)+.132*cos(3.*theta-key)+.049*sin(7.*theta))
    lifted = t+.00068*ramp(t, .008, .002)*cos(theta+.311*key)
    side = np.cross(out, UP)
    xyz = (p+out*lifted[..., None]+(r*cos(theta))[..., None]*UP+
           side*(r*sin(theta))[..., None])
    finish(g, xyz, key, ramp(t, .009, .002)*.721)
    # The shank tapers as it leaves the wood. Keep the rebated tip short.
    turn = np.linspace(0., np.pi*.5, 8)
    r = .0054
    u = np.r_[.006, .012, .041, rear-.016, rear-.0032+r*sin(turn),
              rear+.002, rear+.0012, rear-.0024]
    w = np.r_[np.zeros(4), r*(1.-cos(turn)), .011, .016, .0194]
    path = p+out*u[:, None]+along*w[:, None]
    direction = np.gradient(path, axis=0)
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    normal = np.cross(direction, UP)
    uv = section(.00577, .00604, .00091, 1, 1)
    factor = np.linspace(1., .72, len(path))
    factor[-2:] = [.517, .313]
    xyz = path[:, None]+factor[:, None, None]*(uv[:, :1]*UP+normal[:, None]*uv[:, 1:])
    finish(g, xyz, key+32, .112)


def hinge(fixed, g, centre, sign, along, out, key, low):
    """Closed strap eye and tapering pointed tongue on a sloping rail."""
    pintle(fixed, centre, sign, key)
    collar(g, centre, .0248, EYE, HALF*2., key+9)
    arc = np.r_[.011, .014, .019, .022, .029, .041, .049, np.linspace(.055, .39, 32),
                .395, .404, .409, .417, .421, .424, .433, .437, .439, .443]
    profile = section(.008, .047, .00162, 3, 8, segments=3)
    w, z = profile.T
    side = out*np.sign(np.dot(np.cross(out, UP), along))
    # Four uneven hammer blows spread the metal for a nail at the tip.
    taper = np.interp(arc, [.011, .043, .11, .245, .357, .381, .404, .414, .424, .443],
                      [.927, 1.007, .939, .752, .571, .553, .793, .684, .348, .095])
    t = arc[:, None]
    forge = noise(t*118., z*77., key)
    width = w*(1.-.168*t)+.00069*forge
    # The blow texture narrows with the point so a raised edge cannot
    # overtake the neighbouring fibres of the last hammered section.
    edge = taper[:, None]
    h = z*edge-.017*t+.00067*forge*np.minimum(1., edge/.36)+.0011*sin(27.5*t+key)
    # The first few millimetres of the return cover the eye, clearing the
    # pin and its running clearance. The broad face bears into the timber.
    d = .01284+.0051*ramp(t, .046, .014)+.00058*sin(42.*t+key)
    xyz = centre+along*t[..., None]+out*d[..., None]+side*width[..., None]+UP*h[..., None]
    finish(g, xyz, key+21, .248*ramp(abs(z), .008, .026))
    for i, distance in enumerate((.068, .169, .283, .405)):
        level = -.017*distance+.00275*sin(key+5.37*i)
        p = centre+distance*along+level*UP
        back = .1065 if i == 0 else .101
        # One nail pins the foot of the diagonal to the lowest rail.
        if low and i == 1:
            back = .1565
        clench(g, p, along, back, out, key+3*i)
