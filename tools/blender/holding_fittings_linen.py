"""Two simple linen cloths above the dressed stones of the east-end alternatives."""
import numpy as np

from aperture_craft import colour, cos, noise, ramp, sin
from holding_craft_maps import LINEN
from holding_neighbours_forms import Group
from holding_fittings_forms import Place
from holding_yard_forms import UP, Y

WHITE = np.array([.616, .548, .415])


def cloth(centre, label, span, length, key):
    """A fair linen over the full width, following the rounded stone arrises."""
    g = Group(Place("Altar linen", centre), label, LINEN)
    x = np.linspace(-.386, .386, 85)[None]
    half = span*.5
    r = .019
    top = .00106
    angle = np.linspace(.0, np.pi*.5, 9)[1:]
    q = np.r_[np.linspace(.009, length-.013, 32), length-.01, length-.007,
              length-.004, length-.002, length]
    # Cross the top and curl over the rounded ends. The dimension of each
    # drop is independent of the altar width.
    outward = np.r_[half-r+(r+top)*sin(angle), half+top+q*.053]
    height = np.r_[-r+(r+top)*cos(angle), -r-q]
    middle = np.linspace(-half+r, half-r, 89)
    y = np.r_[-outward[::-1], middle, outward][:, None]
    z = np.r_[height[::-1], np.full(len(middle), top), height][:, None]
    arc = np.r_[0., np.cumsum(np.hypot(np.diff(y[:, 0]), np.diff(z[:, 0])))]
    tail = np.clip((-z-r)/length, 0., 1.)
    start = ramp(abs(y), half-.154, half-.017)
    margin = ramp(abs(x), .365, .386)
    crease = np.exp(-((x+.159-.009*sin(y*2.+key))/.018)**2)
    fold = (sin(21.*x+key)+.478*cos(44.*x-.943*y)+.314*cos(67.*x+y))
    small = noise(x*22., y*9.+5*z, key)
    ripple = .00033*small+.00042*crease+.00089*margin
    px = x+.0036*sin(y*4.+key)+tail*(.0034*fold-.015*x)
    py = y+np.sign(y)*(.00195*start+.012*fold*tail**1.45+.004*small*tail)
    pz = z+ripple+start*(.00167+.0015*cos(21.*x))+tail*(.0087*fold+.015*sin(4.*x+key))
    xyz = np.stack((px, py, pz), axis=2)
    # Tightly turned sewn ends and faint fold marks, without a figurative border.
    hem = ramp(tail, 1.-.014/length, 1.-.009/length)
    doubled = np.maximum(hem, margin)
    ridge = np.exp(-((tail-(1.-.008/length))*length/.0019)**2)
    xyz[:, :, 1] += np.sign(y)*(.00126*ridge+.00036*hem)
    shade = 1.+.025*small-.076*doubled+.017*fold-.034*crease
    uv = np.empty((*xyz.shape[:2], 2))
    uv[:, :, 0] = x
    uv[:, :, 1] = arc[:, None]
    g.grid(xyz, colour(WHITE, shade), .014, .824+.034*small, uv=uv)
    for j, direction in ((0, -1.), (-1, 1.)):
        # A narrow return under each edge gives the hem visible thickness.
        edge = xyz[j]
        turn = np.stack((edge, edge-.00082*UP-direction*.0008*Y,
                         edge-.00027*UP-direction*.00121*Y,
                         edge+.0078*UP-direction*.00111*Y))
        g.grid(turn if j else turn[::-1], WHITE*.819, .013, .851)
    return g.object()


def linens(variant):
    cloth([11.904 if variant == 'apse' else 13.887, .0, 1.0945],
          "High altar, turned ends and old folding creases", 2.277, .516, 716)
    if variant == 'apse':
        cloth([2.157, 5.937, 1.0475], "North aisle, plain shorter linen",
              1.718, .358, 419)
    else:
        cloth([8.718, 5.936, 1.0625], "North chapel, plain shorter linen",
              1.733, .358, 419)
