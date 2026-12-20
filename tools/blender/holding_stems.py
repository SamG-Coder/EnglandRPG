"""A few broken boundaries and wet-margin trees. These placements are C.

Keep the open centre of the green, possible future tofts, wheel tracks,
churchyard gates and the open arable free of a continuous tree canopy.
Metres east, north, radians of heading, uniform scale.
"""
import numpy as np

from holding_routes import ROAD, NORTH_PATH, SOUTH_PATH, BANK_PATH, _distance, _shore_distance

# Willow pollen does not fix a species or the number of plants. Leave a
# long open reach. Test patchy growth on the damp toes behind the rushes.
POOL = (
    ('salix', -57.43, -289.10, -.71, .81),
    ('sallow', -55.92, -289.32, 1.97, .87),
    ('willow', -33.45, -296.26, .56, 1.02),
    ('sallow', -32.82, -299.35, .22, .76),
    ('salix', -41.72, -316.76, 2.56, 1.17),
    ('salix', -65.29, -321.92, -2.17, .66),
    ('sallow', -66.78, -321.15, -1.55, .94),
    ('willow', -80.16, -352.27, -1.64, .85),
)

# A discontinuous fringe leaves views of the church open from the lane.
BOUNDARIES = (
    ('elder-old', -47.31, -201.88, .62, .99),
    ('sloe', -45.83, -202.14, 2.38, .85),
    ('hazel', -37.01, -204.35, 2.01, .84),
    ('elm', -26.49, -205.67, 1.74, .96),
    ('elm-young', -20.53, -226.52, -1.52, 1.18),
    ('thicket', -23.19, -236.19, .78, .76),
    ('thorn-open', -27.72, -248.11, -2.76, 1.13),
    ('sloe', -29.11, -249.88, -.92, .93),
    ('elder', -69.95, -213.32, -2.01, .88),
    ('thicket', -70.96, -215.37, 1.04, .86),
    ('thorn', -70.67, -231.52, -1.72, .78),
    ('oak', -83.14, -239.28, -.81, .84),
    ('thorn-open', -68.82, -180.69, 2.22, .83),
    # The low side branches of the sloe intersect this bank at all turns.
    # Retain the existing trunk footprint and the grazing around it.
    ('thicket', -67.79, -178.86, 0., .064*.78/.106),
    ('hazel', -57.32, -174.79, -2.04, .83),
    ('elm-young', -31.84, -118.32, .29, .87),
    ('elder-old', -28.3, -115.61, 2.84, .75),
    ('thicket', -26.1, -113.32, .57, .89),
    ('thorn', 2.97, -79.81, -1.12, 1.03),
    ('sloe', 3.67, -81.22, 2.66, .9),
    ('hazel', 11.14, -61.31, 2.21, .98),
    ('elm-young', 18.21, -62.12, -.2, 1.12),
    ('elder', 18.12, -50.69, .15, .74),
    ('thorn-open', -4.95, -34.12, -1.19, .98),
    ('thicket', -5.85, -33.05, -2.6, .93),
    ('sloe', -8.54, -32.12, .16, .93),
    ('elder-old', -30.92, 33.06, -1.86, .82),
    ('thorn', -31.43, 31.38, -.03, .89),
    ('elm', -40.41, 33.89, 2.51, .96),
    ('hazel', -29.19, 47.99, 1.53, 1.02),
    ('thorn-open', -1.09, 51.74, 1.09, .73),
    ('elder', -2.37, 52.88, .48, .9),
    ('elm-young', 12.74, 74.49, -1.7, 1.1),
    ('sloe', 14.45, 75.97, 1.73, 1.15),
    ('thorn-open', 30.02, 39.11, .6, .93),
    ('sloe', 31.62, 40.43, 2.27, .83),
    ('hazel', 42.78, -44.41, .79, .89),
    ('elm-young', 40.82, -45.81, 1.34, 1.08),
    ('thorn', 74.72, -12.18, -2.49, .89),
    ('thicket', 75.41, -13.99, 1.71, .84),
)


# Short broken groups over the northward rise and round the outside
# of the working ground. The 1436 woodland figure in W1 p.318 is late
# and gives no tree positions. Use small thorn and hazel stands, leaving
# both the common grazing and the open field shoulders visible between.
RIM = (
    ('thicket', -104.4, 127.8, .9, 1.17),
    ('sloe', -103.1, 128.3, -.13, .85),
    ('hazel', -106.6, 127.2, -1.48, .94),
    ('thorn-open', -105.3, 138.66, -2.83, .91),
    ('elm-young', -101.8, 142.8, .82, .96),
    ('elder', -99.34, 151.47, 1.62, .68),
    ('thorn', -82.81, 167.30, 1.16, .91),
    ('sloe', -81.67, 166.87, -.19, 1.08),
    ('hazel', -80.04, 167.96, -2.67, 1.24),
    ('thicket', -77.18, 166.82, -2.33, .81),
    ('elm-young', -55.3, 167.44, 1.53, .95),
    ('thorn-open', -53.26, 168.63, -.42, 1.25),
    ('sloe', -52.48, 167.09, .7, .78),
    ('elder-old', -47.36, 170.84, -.11, .82),
    ('thicket', -42.17, 171.22, 2.91, 1.05),
    ('hazel', -40.49, 169.62, .44, 1.12),
    ('elm', -22.1, 125.30, -1.84, .82),
    ('elder', -20.83, 121.01, 2.48, .77),
    ('thorn', -23.46, 120.4, .49, 1.06),
    ('sloe', -22.4, 119.9, -1.22, .97),
    ('hazel', -24.9, 115.02, 1.86, 1.23),
    ('thicket', -23.72, 112.42, .2, .66),
    ('sloe', -30.98, 24.27, .2, 1.26),
    ('thicket', -33.71, 23.88, -1.11, .92),
    ('hazel', -34.97, 24.59, .79, .89),
    ('elm-young', -47.51, 20.64, .95, .93),
    ('thorn', -47.73, 23.26, 1.74, 1.02),
    ('sloe', -45.65, 24.75, 1.83, .91),
    ('elder-old', -52.22, 9.18, -.31, .88),
    ('thorn-open', -53.71, 6.71, -.89, .92),
    ('thicket', 59.71, -26.4, 2.44, 1.03),
    ('hazel', 59.53, -24.67, -1.41, 1.23),
    ('thorn-open', 63.94, -20.6, .70, .74),
)


def additional(ground, barriers):
    rows = BOUNDARIES + POOL + (RIM if hasattr(ground, 'manor') else ())
    x,y = np.array([(x,y) for _,x,y,_,_ in rows]).T
    clear = _shore_distance(x,y) > .7
    for line in (ROAD, NORTH_PATH, SOUTH_PATH, BANK_PATH):
        clear &= _distance(x,y,line)>2.35
    if hasattr(ground,'arable'):
        clear &= ground.arable(x,y)<.02
    if hasattr(ground,'green'):
        clear &= ~ground.green.reserve(x,y)
    if hasattr(ground,'manor'):
        clear &= ~ground.manor.reserve(x,y)
    for a,b,c,d in barriers:
        clear &= (x<a-.63)|(x>c+.63)|(y<b-.63)|(y>d+.63)
    print('Additional planted stems', int(np.sum(clear)), 'of', len(rows), flush=True)
    return [row for row,ok in zip(rows,clear) if ok]
