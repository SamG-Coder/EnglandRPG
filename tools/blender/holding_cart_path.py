"""Local plan and loaded wheel seats for the existing south yard turn.

X and Y are metres east and north. Station increases towards the lane.
Positive transverse distance lies to the left of the cart. Only needs NumPy.
"""
import numpy as np

CENTRE = np.array([-8.65, -13.64])
TRACK = 1.50
RADIUS = .666
END = np.array([-2.36, -10.30])
_DX, _DY = END-CENTRE
_TURN = (_DX**2+_DY**2)/(4.*_DY)
_ANGLE = 2.*np.arctan2(_DY, _DX)
_MID = (CENTRE+END)*.5
LENGTH = 2.*_TURN*_ANGLE


def project(x, y):
    """Arc length and signed perpendicular distance through two tangent arcs."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    first = (x-_MID[0])*np.cos(_ANGLE)+(y-_MID[1])*np.sin(_ANGLE) <= .0
    # The first centre of curvature lies north of the parked axle. The
    # second lies south of the point where the shafts straighten up.
    along = np.where(first, x-CENTRE[0], END[0]-x)
    across = np.where(first, y-CENTRE[1], END[1]-y)
    arc = _TURN*np.arctan2(along, _TURN-across)
    gap = _TURN-np.hypot(along, _TURN-across)
    station = np.where(first, arc, LENGTH-arc)
    side = np.where(first, gap, -gap)
    station = np.where(x < CENTRE[0], x-CENTRE[0], station)
    station = np.where(x > END[0], LENGTH+x-END[0], station)
    side = np.where(x < CENTRE[0], y-CENTRE[1], side)
    side = np.where(x > END[0], y-END[1], side)
    return station, side


def forward(s):
    """Axle centre and heading, including the short straight at each end."""
    s = np.asarray(s, float)
    phi = np.clip(np.minimum(s, LENGTH-s)/_TURN, .0, _ANGLE)
    first = s <= .5*LENGTH
    dx, dy = _TURN*np.sin(phi), _TURN*(1.-np.cos(phi))
    x = np.where(first, CENTRE[0]+dx, END[0]-dx)
    y = np.where(first, CENTRE[1]+dy, END[1]-dy)
    return x+np.minimum(s, .0)+np.maximum(s-LENGTH, .0), y, phi


def treads(g, station, side):
    """Roll on the two actual contact patches, then resolve the nearer wheel."""
    sample = np.linspace(.0, LENGTH+.97, 361)
    x, y, direction = forward(sample)
    c, s = np.cos(direction)[:,None], np.sin(direction)[:,None]
    half = np.array([-.5, .5])*TRACK
    tilt = np.zeros_like(c)
    for _ in range(7):
        offset = half*np.cos(tilt)+RADIUS*np.sin(tilt)
        floor = g.height(x[:,None]-s*offset, y[:,None]+c*offset)
        required = floor-half*np.sin(tilt)+RADIUS*np.cos(tilt)
        tilt += (required[:,1:]-required[:,:1])/TRACK
    angle = np.interp(station, sample, tilt[:,0])
    centre = side-RADIUS*np.sin(angle)
    return centre, abs(centre)-.5*TRACK*np.cos(angle)
