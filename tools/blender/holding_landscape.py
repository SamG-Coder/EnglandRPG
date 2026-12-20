"""September surface of the eastern field and the Wharram Percy dale.

A single ground-space map, south to north. Each texel modulates the paired
material in the path tracer. No colours are derived from light or a camera.
See docs/engineering/holding/landscape.md for evidence and reconstruction.
"""
from pathlib import Path

import numpy as np

from holding_fields import _limits, _ridges
from holding_ground import _filter
import holding_railway
from holding_routes import _bell, _blend, _noise, _smooth, _survey, _tint


ORIGIN = (-20., -385.)
EXTENT = (340., 405.)
SIDE = 2048
UNITY = 96


def _line(t, points):
    """Offset along a run with a tangent continuous through each station."""
    s, d = np.asarray(points).T
    p = np.linspace(s[0], s[-1], round(4*(s[-1]-s[0]))+1)
    v = np.interp(p, s, d)
    kernel = np.exp(-.5*(np.arange(-24, 25)/8.)**2)
    centre = np.convolve(np.pad(v, 24, mode='edge'), kernel/kernel.sum(), mode='valid')
    return np.interp(t, p, centre)


def _wear(s, w, z, slope, drift, tuft, broken):
    # An oblique climb from the valley floor. A short alternative line
    # diverges where a convex lump interrupts the upper stretch.
    approach = _line(s, ((-70, 236), (-56, 224), (-45, 217), (-29, 209),
                         (-21, 209), (-9, 204), (5, 194), (19, 190),
                         (28, 188), (41, 176), (56, 164), (75, 158), (89, 149)))
    side = w-approach+.82*drift+.107*tuft+.081*broken
    width = .68+.148*drift+.094*tuft
    flank = side-_bell(s+13., 12.)*(3.7+.72*tuft)
    tread = np.maximum(_bell(side, width), .72*_bell(flank, .67*width))
    tread *= _smooth(-69., -53., s)*_smooth(91., 67., s)
    tread *= .82+.20*broken+.13*tuft

    # Short ledges in the steeper, unploughed turf. Positions follow
    # elevations with local departures. Divide vertical separation by
    # gradient to measure the width of each worn strip in plan.
    step = np.zeros_like(w)
    for left, right, level, rise, size in (
            (-157., -81., -8.8, 2.15, .36), (-119., -49., -14.9, 1.1, .23),
            (-102., 13., -10.7, -2.2, .4), (-79., -23., -8., -.5, .27),
            (-67., 21., -6.1, -2.7, .32), (-9., 47., -15.8, 1.5, .27),
            (11., 84., -13.2, 3.3, .41), (34., 75., -7.6, -2.3, .32)):
        here = (s > left) & (s < right) & (slope > .11) & (w > 145.)
        u = (s[here]-left)/(right-left)
        cross = (z[here]-level-rise*u+.22*drift[here])/slope[here]+.18*tuft[here]
        ends = _smooth(0., .16, np.minimum(u, 1.-u))
        step[here] = np.maximum(step[here], ends*_bell(cross, size))
    step *= _smooth(.11, .28, slope)*_smooth(145., 165., w)
    step *= _smooth(-.61, .64, .37+.73*tuft+.51*broken+.32*drift)
    return np.clip(np.maximum(tread, .76*step), 0., 1.)


def _pasture(x, y, z, slope, hollow, tuft, broken, fleck):
    # Two axes approximately parallel and transverse to the valley.
    s, w = (x+y)*.70710678, (x-y)*.70710678
    drift = _noise(s/7.2, w/5.1, 124)
    shelves = _noise(s/4.7+.18*tuft, z/.56+w*.147+.28*drift, 134)
    fibre = _noise(s/1.52, w/.41+.34*drift, 131)
    tread = _wear(s, w, z, slope, drift, tuft, broken)
    # A green, irregular toe and a narrower core of rank vegetation on
    # the lower ground. Do not cut a channel through the modern rail fill.
    toe = _line(s, ((-175, 155), (-122, 141), (-91, 131), (-67, 127),
                    (-35, 130), (10, 135), (50, 139), (76, 140), (126, 133)))
    damp = _smooth(-16., -21., z)*_smooth(.22, .04, slope)
    low = _bell(w-toe+2.1*drift+.74*tuft, 5.2+1.4*drift)*damp
    run = .34*drift+.43*shelves+.31*tuft+.17*broken-.24*hollow
    exposed = _smooth(.17, .5, slope)
    chalk = exposed*_smooth(.32, .79, run+.22*fibre+.24*broken)
    straw = _smooth(-.06, .75, run+.34*fibre+.21*broken-.24*damp)
    dark = _smooth(.03, .85, .34*hollow-.68*tuft-.42*shelves+.32*fibre+.26*broken)
    gain = _tint((1., 1., .95), (.51, .72, .5), dark)
    gain = _tint(gain, (1.34, 1.19, 1.26), straw)
    gain = _tint(gain, (.55, .84, .73), .43*damp+.52*low)
    gain *= (1.+.126*fibre+.112*broken+.089*fleck+.084*shelves)[:, None]
    gain = _tint(gain, (1.49, 1.34, 1.26), .93*chalk)
    gain = _tint(gain, (1.03, .91, .77), tread)
    return gain, np.maximum(chalk*.69, tread*.92)


def _field(x, y, slope, tuft, broken, fleck):
    west, east, _, way = _limits(x, y)
    phase, along, profile, baulk, _, _, outer = _ridges(x, y, west, east, way)
    edge = np.minimum(east, baulk)
    land = _smooth(.23, .13, slope)*_smooth(-3., 3., edge+.56*tuft)
    across = phase*9.8
    lay = _noise(across/.61+.24*tuft, along/4.3, 162)
    awn = _noise(across/.29, along/1.26, 156)
    windrow = _noise(across/1.7, along/8.2, 154)
    strip = np.floor(phase+.5)
    green = _smooth(.14, .76, .46*windrow+.2*tuft+.26*lay+.2*broken+
                    .12*np.sin(1.51*strip))
    soil = _smooth(-.26, -.94, profile)*_smooth(-.44, .6, .26*tuft-.46*lay+.21*broken)
    gain = _tint((1.09, 1.05, .97), (.57, .79, .53), green)
    gain = _tint(gain, (.81, .73, .68), soil)
    gain *= (1.+.141*lay+.118*awn+.104*windrow+.082*broken+.074*fleck)[:, None]
    gain[outer] = .32+.68*gain[outer]
    turn = _bell(edge-1.8+.62*tuft+.19*broken, 1.23)
    gain = _tint(gain, (1.35, 1.22, 1.36), .65*turn)
    return land, gain, .34*soil+.35*turn


def _surface(grade, x, y):
    z = _survey(grade, x, y)
    a, b = _survey(grade, x-2., y), _survey(grade, x+2., y)
    c, d = _survey(grade, x, y-2.), _survey(grade, x, y+2.)
    slope = .25*np.hypot(a-b, c-d)
    hollow = np.clip(1.86*(a+b+c+d-4.*z), -1., 1.)
    tuft = _noise(.67*x+.29*y, .71*y-.36*x, 125)
    broken = _noise(1.71*x-.68*y+.24*tuft, 1.98*y+.62*x, 127)
    fleck = _noise((x+.31*y)*3.63, (y-.31*x)*3.14, 122)
    gain, wear = _pasture(x, y, z, slope, hollow, tuft, broken, fleck)
    use = (x > 12.) & (y < -144.)
    field, grain, cut = _field(x[use], y[use], slope[use], tuft[use], broken[use], fleck[use])
    gain[use] = _tint(gain[use], grain, field)
    wear[use] = _blend(wear[use], cut, field)
    # The settlement and the established pond and lane have their own
    # surfacing. Leave room for the largest filtered footprint at the rim.
    south = _smooth(-381., -342., y)
    east = _smooth(315., 277., x)
    cover = _smooth(53., 103., .70710678*(x-y))*_smooth(-4., 14., x)
    mask = cover*east*south*_smooth(15., -18., y)
    gain = _tint((1., 1., 1.), gain, mask)
    return np.column_stack((gain*UNITY, 255.*np.clip(wear*mask, 0., 1.)))


def write(path, data, dtm):
    """Use the same interpreted survey as the field before strip relief."""
    yy, xx = np.ogrid[:dtm.shape[0], :dtm.shape[1]]
    base = holding_railway.correct(xx-376., 265.-yy, dtm, lambda x, y: _survey(dtm, x, y))
    grade = _filter(base, 5)
    grid = (np.arange(SIDE)+.5)/SIDE
    east = ORIGIN[0]+grid*EXTENT[0]
    north = ORIGIN[1]+grid*EXTENT[1]
    result = np.empty((SIDE, SIDE, 4), 'u1')
    for i in range(0, SIDE, 48):
        x, y = np.meshgrid(east, north[i:i+48])
        pixels = _surface(grade, x.ravel(), y.ravel())
        if not np.isfinite(pixels).all() or pixels.min() < 0. or pixels.max() > 255.:
            raise ValueError("Landscape modifier outside the RGBA8 range")
        result[i:i+48] = np.rint(pixels).reshape(*x.shape, 4)
    target = Path(path).with_suffix('.land')
    result.tofile(target)
    data['landscape'] = dict(origin=ORIGIN, extent=EXTENT, side=SIDE)
    print("LANDSCAPE", target, SIDE, "worn area",
          round(np.mean(result[:, :, 3])/255.*np.prod(EXTENT), 2), "sq m")
