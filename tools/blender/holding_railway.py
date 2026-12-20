"""R. Remove the local railway earthworks from the Wharram Percy ground.

Horizontal coordinates are metres east and north of E485876.5 N464434.5.
The original survey remains the reference for every section. W2 and W7
are listed in docs/history/sources.md. The field layer uses this
reconstruction before deriving its grazing and slope maps.
"""
import numpy as np


# Section limits chosen from the modern DTM and checked against W7 fig. 8
# and W2 fig. 8B. South of the bridge the older hollow survives to the west.
# North, the cutting and spoil obscure the valley floor itself.
_CUT = (  # north, west shoulder, east shoulder
    (-40, 229, 268), (-36, 227, 268), (-22, 213, 266), (-10, 212, 264),
    (0, 200, 264), (14, 200, 266), (26, 207, 267), (40, 214, 265),
    (54, 216, 264), (69, 217, 265), (84, 220, 268),
)
_VALLEY = (  # north, west shoulder, inferred low ground, east shoulder
    (64, 176, 214, 268), (74, 176, 215, 268), (82, 181, 217, 275),
    (94, 194, 225, 291), (107, 209, 232, 278), (120, 214, 236, 266),
    (138, 218, 240, 266), (160, 222, 244, 269), (180, 222, 247, 276),
    (202, 224, 249, 281), (222, 228, 251, 285), (244, 230, 255, 288),
    (256, 232, 256, 291),
)


def _sections(y, controls):
    north, *columns = zip(*controls)
    return (np.interp(y, north, column) for column in columns)


def _fade(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


def _south(x, y, z, sample):
    # Only take down positive relief over the pumping-engine apron. Retain
    # the natural spur by comparing along the slope, between its two ends.
    apron = (_fade((x-174.)/12.)*_fade((217.-x)/10.)*
             _fade((y+52.)/11.)*_fade((-17.-y)/8.))
    bottom = sample(x, np.full_like(y, -17.))
    top = sample(x, np.full_like(y, -52.))
    base = bottom+(top-bottom)*((-17.-y)/35.)
    surface = z-apron*np.maximum(0., z-base)

    # A gently concave eastern slope above the surviving hollow, becoming
    # less concave downstream. Carry the intact tunnel crown over the portal.
    west, east = _sections(y, _CUT)
    low, high = sample(west, y), sample(east, y)
    t = (x-west)/(east-west)
    side = low+(high-low)*t*(t+.37*(1.-t)*_fade((y-31.)/24.))
    crown = sample(x, np.full_like(y, -40.))
    side = crown+_fade((y+40.)/15.)*(side-crown)
    mask = _fade((x-west)/7.)*_fade((east-x)/10.)*_fade((y+40.)/3.)
    return surface+mask*(side-surface)


def _north(x, y, z, sample):
    west, axis, east = _sections(y, _VALLEY)
    # A broad fall between low points at either end of the obscured reach.
    # Do not follow the modern rail bed or dig a narrow new stream channel.
    start, end = sample(np.array([216., 256.]), np.array([78., 254.]))
    floor = start+(end-start)*((y-78.)/176.)
    edge = np.where(x < axis, west, east)
    rise = sample(edge, y)-floor
    bank = np.clip(rise, 0., .62)
    t = (x-axis)/(edge-axis)
    # Monotone cubic halves. The steeper western bank joins the existing
    # hillside. The eastern bank levels out towards the surviving swales.
    flank = t*t*np.where(x < axis, 1.5-.5*t, 2.5-1.5*t)
    side = floor+bank*_fade(abs(x-axis)/12.)+(rise-bank)*flank
    mask = _fade((x-west)/9.)*_fade((east-x)/8.)*_fade((256.-y)/45.)
    return z+mask*(side-z)


def correct(x, y, z, sample):
    """Return corrected broadcast heights. sample(x, y) reads raw bilinear
    survey heights in the same vertical datum as z, before all other edits.
    """
    x, y, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float),
                                  np.asarray(z, float))
    out = z.copy()
    inside = (x > 174.) & (x < 291.) & (y > -52.) & (y < 256.)
    if np.any(inside):
        x, y, z = x[inside], y[inside], z[inside]
        blend = _fade((y-66.)/16.)
        south = _south(x, y, z, sample)
        north = _north(x, y, z, sample)
        out[inside] = z+(1.-blend)*(south-z)+blend*(north-z)
    return out
