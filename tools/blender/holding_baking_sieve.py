"""A small hoop of coarse sifting cloth retained by a lower band."""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, section, sin
from holding_baking_dust import flecks
from holding_craft_maps import LINEN
from holding_neighbours_forms import ELM, Group
from holding_yard_forms import PALE, UP, stem
from holding_yard_surface import CORD, TIMBER


def ring(g, p, radius, thick, depth, base, start, key):
    """Lapped bentwood. A shallow scarf lets the end pass outside the start."""
    q = np.linspace(-.177, TAU+.177, 168)[:, None]
    a = start+q
    u, v = section(thick, depth, .00087, 2, 7, 3).T
    seam = ramp(q, TAU-.46, TAU-.17)
    tip = ramp(abs(q-np.pi), np.pi+.044, np.pi+.181)
    r = radius+u*(1.-.661*tip)+seam*(thick+.00016)+.0018*cos(3.*a+.141)
    y = -v+.5*depth
    z = base+y*(1.+.019*cos(5.*a)+.008*sin(17.*a))
    xyz = p+np.stack((r*cos(a), r*sin(a), z), axis=2)
    grain = noise(q*2., y*103., key)
    heel = noise(q*5.62, y*59., key+41)
    packed = ramp(y+.003*heel, .026, .006)*ramp(heel+.37*grain, -.416, .372)
    tint = colour(ELM, .893+.276*grain+.131*heel-.182*tip-.174*seam)
    tint += packed[..., None]*[.131, .119, .081]
    g.grid(xyz, tint, .022, .68+.025*grain+.113*packed,
           around=True, caps=True, material=TIMBER)
    # Three independent lashings pass through the overlap.
    for j, h in enumerate(np.linspace(.21, .79, 3)):
        angle = np.linspace(0., TAU, 26)
        beta = start+.064*cos(angle)
        r = radius+.5*thick+.0018*cos(3.*beta+.141)+(thick+.00145)*sin(angle)
        b = base+h*depth+.0019*cos(2.*angle+j)
        line = p+np.stack((r*cos(beta), r*sin(beta), b), axis=1)
        stem(g, line, .00113, PALE*.475, sides=10, key=12+j, hint=UP, material=CORD)


def sieve(site):
    g = Group(site, "Lapped hoop, sifting cloth and retained bran")
    p = np.array([-.579, -.011, site.top])
    ring(g, p, .125, .0044, .066, .0016, 1.069, 916)
    ring(g, p, .1292, .0036, .018, .0, 2.632, 236)
    # A coarse cloth stretches over the lower edge and is pinched between
    # the hoops. The mapped weave supplies the openings at yarn scale.
    a = TAU*np.arange(160)/160
    levels = np.r_[.131, .129, .128, .127, .126, .124, .121,
                   .117, .112, .105, .098, .089, .081, .066, .04, .021, .008][:, None]
    h = np.r_[.014, .013, .009, .003, .0021, .0018, .0017,
              .0014, .0013, .00124, .00122, np.full(6, .0012)][:, None]
    r = levels+.0018*cos(3.*a+.141)*ramp(levels, .076, .122)
    z = h+.00059*sin(19.*a)*ramp(levels, .106, .124)
    xyz = p+np.stack((r*cos(a), r*sin(a), z), axis=2)
    bran = noise(68.*r*cos(a), 52.*r*sin(a), 342)
    rub = np.exp(-np.square((r-.071-.011*cos(4.32*a)-.014*bran)/.025))
    zone = rub*(.481+.286*sin(a)+.216*bran)
    tint = colour([.361, .259, .151], .751+.138*bran+.54*zone-
                  .112*cos(a*12.)*ramp(levels, .077, .119))
    # Close the centre with a flat fan. Keep the lower cloth
    # surface above the board even where meal presses it down.
    g.grid(xyz, tint, .01, .844, around=True, material=LINEN, uv=xyz[:, :, :2])
    base = p+.0012*UP
    last = np.arange(g.first-len(a), g.first)
    g.faces.append(np.stack((last, np.roll(last, -1), np.full(len(a), g.first)), axis=1))
    g.points.append(base[None])
    g.colours.append(g.colours[-1][-1:])
    g.charts.append(np.array([[*base[:2], LINEN]]))
    g.first += 1
    flecks(g, base, 169, 421, hoop=True)
    flecks(g, [-.529, .151, site.top], 58, 862)
    return g.object()
