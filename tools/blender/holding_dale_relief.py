"""Small-scale relief and wear on the interpreted east bank, in local metres."""
import numpy as np

from holding_routes import _bell, _noise, _smooth, _survey


def _line(t, points):
    """Offset along a run with a tangent continuous through each station."""
    s, d = np.asarray(points).T
    p = np.linspace(s[0], s[-1], round(4*(s[-1]-s[0]))+1)
    v = np.interp(p, s, d)
    kernel = np.exp(-.5*(np.arange(-24, 25)/8.)**2)
    centre = np.convolve(np.pad(v, 24, mode='edge'), kernel/kernel.sum(), mode='valid')
    return np.interp(t, p, centre)


def valley_axis(s):
    """Centre of the low meadow, in the same local frame as the field map."""
    return _line(s, ((-175, 155), (-122, 141), (-91, 131), (-67, 127),
                     (-35, 130), (10, 135), (50, 139), (76, 140), (126, 133)))


def wear(s, w, z, slope, drift, tuft, broken, *, earth=False):
    # An oblique climb from the valley floor. A short alternative line
    # diverges where a convex lump interrupts the upper stretch.
    approach = _line(s, ((-70, 236), (-56, 224), (-45, 217), (-29, 209),
                         (-21, 209), (-9, 204), (5, 194), (19, 190),
                         (28, 188), (41, 176), (56, 164), (75, 158), (89, 149)))
    side = w-approach+.82*drift+.107*tuft+.081*broken
    width = 1.22 if earth else .68+.148*drift+.094*tuft
    flank = side-_bell(s+13., 12.)*(3.7+.72*tuft)
    tread = np.maximum(_bell(side, width), .72*_bell(flank, .67*width))
    tread *= _smooth(-69., -53., s)*_smooth(91., 67., s)
    tread *= .88 if earth else .82+.20*broken+.13*tuft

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
        step[here] = np.maximum(step[here], ends*_bell(cross, .9 if earth else size))
    step *= _smooth(.11, .28, slope)*_smooth(145., 165., w)
    if not earth:
        step *= _smooth(-.61, .64, .37+.73*tuft+.51*broken+.32*drift)
    return np.clip(np.maximum(tread, .76*step), 0., 1.)


def sculpt(grade, xx, yy, zz):
    """Add shallow hollows and lips on the bank before placing any roots."""
    along = (xx+yy)*.70710678
    across = (xx-yy)*.70710678
    ids = np.flatnonzero((along > -140.) & (along < 92.) &
                         (across > 141.) & (across < 225.) & (xx > 18.))
    s, w = along[ids], across[ids]
    x, y = xx[ids], yy[ids]
    z = _survey(grade, x, y)
    dx = _survey(grade, x+2., y)-_survey(grade, x-2., y)
    dy = _survey(grade, x, y+2.)-_survey(grade, x, y-2.)
    slope = .25*np.hypot(dx, dy)
    edge = np.minimum.reduce((s+140., 92.-s, w-141., 225.-w, x-18.))
    # Keep the already interpreted valley floor, tilled strips and
    # approach surfaces. Close every edge within the half-metre grid.
    active = _smooth(0., 9., edge)*_smooth(.085, .21, slope)
    drift = _noise(s/7.2, w/5.1, 124)
    run = _noise(s/4.7+.18*drift, z/.92+w*.124+.28*drift, 134)
    lump = _noise(x/1.75, y/1.57, 126)
    tread = wear(s, w, z, slope, drift, lump, 0., earth=True)
    # The larger offsets move together across several grid cells. Ledges
    # are wider in section than the bare, heavily trodden part of a path.
    rough = .116*drift+.054*run+.031*lump
    zz[ids] += active*((1.-.44*tread)*rough-.089*tread)
