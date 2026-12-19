"""A small late-summer load with a removable woven carrier and retaining cords."""
import numpy as np

from aperture_craft import TAU, cos, sin
from holding_cart_body import stock
from holding_cart_frame import CartGroup
import holding_yard_surface as surface
from holding_yard_forms import OAK, PALE, RIND, UP, X, Y, rod, stem, wrap
from holding_yard_work import bundle


def basket(site):
    g = CartGroup(site, "removable basket with a bent handle", surface.WICKER)
    p = np.array([.786, .301, .291])
    # The splayed uprights turn up from a floor of crossed split rods.
    count = 16
    for k in range(count//2):
        a = TAU*k/count
        d = X*cos(a)+Y*sin(a)
        low = UP*(.003*(-1)**k)
        path = [p-d*(.158+.013*t)+UP*(.246*t)+low for t in [1., .66, .28]]
        path.extend([p-.138*d+low, p-.085*d+low, p+low, p+.085*d+low, p+.138*d+low])
        path.extend([p+d*(.158+.013*t)+UP*(.246*t)+low for t in [.28, .66, 1.]])
        stem(g, path, .0084, PALE*.421, 10, key=812+k, hint=np.cross(UP, d))
    # A shallow spiral closes the base around the central crossing.
    a = np.linspace(0., TAU*8., 205)
    r = np.linspace(.019, .144, len(a))
    path = p+r[:, None]*(X*cos(a)[:, None]+Y*sin(a)[:, None])-.005*UP
    stem(g, path, .0089, RIND*1.36, sides=8, key=89, hint=UP)
    a = np.linspace(0., TAU, count*4+1)
    for j in range(14):
        z = .0173*(j+.524)+.0013*sin(a*5.+j)
        radius = .154+.071*z+.013*cos(a*count*.5)*(-1)**j
        path = p+radius[:, None]*(X*cos(a)[:, None]+Y*sin(a)[:, None])+UP*z[:, None]
        path[-1] += .001*UP
        stem(g, path, .0077, OAK*(.734+.18*cos(j)), sides=8, key=375+j, hint=UP)
    wrap(g, p+.242*UP, UP, .171, .171, 2., .009, .021, OAK*.772, 216)
    for dx in (-.008, .008):
        t = np.linspace(-.098, np.pi+.098, 25)
        curve = p+X*dx+Y*.168*cos(t)[:, None]+UP*(.242+.21*sin(t))[:, None]
        stem(g, curve, .0092, PALE*.582, sides=10, key=631, hint=X)
    for sign in (-1, 1):
        wrap(g, p+.168*sign*Y+.239*UP, UP, .022, .021, 2., .004, .013,
             PALE*.442, 91+sign)
    return g.object()


def load(site):
    straw = CartGroup(site, "bound grain in the straw", surface.STRAW)
    ties = CartGroup(site, "keeper rail and load ropes")
    rng = np.random.default_rng(136863)
    for sign in (-1, 1):
        for j in (-1, 0, 1):
            if sign == 1 and j == 1:
                continue
            root = np.array([1.006*sign, j*.347, .437])
            top = np.array([.082*sign, j*.32, .459+rng.uniform(-.026, .031)])
            bundle(straw, root, top, 890+17*sign+j, rng, stalks=26, exposed=True)
    for j, x in enumerate((-.881, -.503, -.119, .261)):
        sign = (-1)**j
        root = np.array([x, sign*.431, .704])
        top = np.array([x-.031, -sign*.409, .665])
        bundle(straw, root, top, 249+j, rng, stalks=26, exposed=True)
    stock(ties, np.array([1.067, -.571, .368]), np.array([1.067, .571, .368]),
          .078, .042, 687, OAK*.817)
    for x in (-.893, .264):
        points = [[x, -.588, .414], [x, -.646, .396], [x, -.644, .738],
                  [x, -.594, .798], [x+.021, -.448, .849],
                  [x+.019, -.345, .862], [x+.002, -.042, .806],
                  [x-.021, .323, .838], [x-.019, .444, .834],
                  [x, .586, .794], [x, .641, .75], [x, .648, .416],
                  [x, .614, .344], [x, .571, .352], [x, .586, .433]]
        stem(ties, points, .0096, PALE*.542, sides=11, key=612, hint=X, material=surface.CORD)
        wrap(ties, np.array([x, .622, .361]), X, .043, .048, 2.5, .0058,
             .025, PALE*.537, 74, True)
    return [straw.object(), ties.object(), basket(site)]
