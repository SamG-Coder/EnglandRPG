"""One sleeve opened at the shoulder, with a partly sewn contrasting patch."""
import numpy as np

from aperture_craft import TAU, colour, cos, noise, ramp, sin
from holding_craft_maps import FADED_WOOL
from holding_east_inside_frame import Part
from holding_east_inside_tailor import needle
from holding_neighbours_forms import FLAX
from holding_yard_forms import UP, Y, stem

BLUE = np.array([.091, .123, .143])
PATCH = np.array([.192, .151, .105])
THREAD = np.array([.466, .335, .191])


def sleeve_surface(site, x, r, s=None, inside=False):
    """Evaluate the same local cloth for the sleeve, stitches and overlay."""
    if s is None:
        s = np.sqrt(np.maximum(.0, 1.-r*r))
    t = (x+.475)/.541
    width = .124-.061*t+.0074*sin(5.93*t)
    centre = -.018+.034*sin(3.72*t+.52)+.0043*cos(12.*t)
    crease = .0071*sin(29.*x+5.3*r)+.0029*sin(80.*x+2.5*r-.87)
    drag = .0082*ramp(t, .667, .193)*np.exp(-((r+.271+.146*sin(11.*x))/.24)**2)
    thickness = .0087+.0047*ramp(t, .366, .0)+.312*crease+drag
    cloth = .00157 if inside else .0
    edge = ramp(t, .084, .0)+ramp(t, .94, 1.)
    x = x+edge*(.00278*cos(6.*r+1.)+.00131*sin(5.*s))
    y = centre+r*(width-cloth)+.0034*sin(11.*x+3.7*r)
    # The table flattens the underside almost to the selvedges. Keep the
    # upper fold, lining and narrow bend outside this plane of contact.
    bend = ramp(s, -.476, .0)
    z = site.h-.000049+thickness*(1.+s)*bend-s*cloth
    z += (.00063*r*r+.00038*ramp(t, .978, 1.))*bend
    return np.stack(np.broadcast_arrays(x, y, z), axis=-1)


def sleeve(site):
    g = Part(site, "Opened sleeve in worn mixed blue wool", FADED_WOOL)
    x = np.r_[-.475, -.474, -.472, np.linspace(-.469, .055, 132),
              .059, .061, .064, .066][:, None]
    a = TAU*np.arange(88)/88
    r, s = cos(a), sin(a)
    p = sleeve_surface(site, x, r, s)
    inner = sleeve_surface(site, x, r, s, True)
    wear = noise(x*16., r*5., 522)
    elbow = np.exp(-((x+.199)/.103)**2-(r/.57)**2)*ramp(s, .21, 1.)
    cuff = ramp(x, .046, .063)
    tint = colour(BLUE, .919+.143*wear-.19*cuff+.217*elbow)
    tint += (.14*elbow+.044*wear)[..., None]*(PATCH-BLUE)
    g.grid(p, tint, .009, .904+.028*wear, around=True)
    g.grid(inner[::-1], tint[::-1]*.792, .009, .918, around=True)
    for j, sign in ((0, -1.), (-1, 1.)):
        turn = np.stack((p[j], .5*(p[j]+inner[j])+np.array([.0004*sign, .0, .0]),
                         inner[j]))
        g.grid(turn if j else turn[::-1], BLUE*.783, .008, .917, around=True)
    # The folded seam travels to the open cuff. Tiny unequal running stitches
    # are picked out only on the upper, visible portion of the old seam.
    u = np.linspace(-.473, .065, 123)
    path = sleeve_surface(site, u, .876)
    stem(g, path, .00116, BLUE*.761, sides=10, key=45, hint=Y)
    for i, start in enumerate(np.arange(-.451, .043, .0074)):
        t = np.linspace(.0, 1., 7)
        path = sleeve_surface(site, start+(.0041+.00034*sin(i))*t, .821+.004*t)
        path[:, 2] += .00093*sin(t*np.pi)-.000321
        stem(g, path, .000295, [.172, .171, .132], sides=8, key=i, material=FLAX)
    # A worn turn at the wrist and a second broken line of stitching.
    for k in range(24):
        t = np.linspace(0., 1., 7)
        a = .15+(k+.58*t)*2.79/24.
        band = sleeve_surface(site, .057+.00056*cos(16.*a), cos(a), sin(a))
        band[:, 2] += .00086*sin(np.pi*t)-.00036
        stem(g, band, .000321, [.213, .182, .145], sides=8, key=k, material=FLAX)
    return g.object()


def patch_surface(site, u, v):
    """Turned edges of the offcut and a small ridge where the corner is loose."""
    u, v = np.asarray(u), np.asarray(v)
    corner = (.071*ramp(abs(v), .751, 1.))*(u**7)
    x = -.191+.061*(u-corner)+.0071*v+.00081*cos(11.*v+u*4.)
    r = .472*v+.027*u+.0083*cos(7.*u+3.*v)
    p = sleeve_surface(site, x, r)
    lifted = ramp(u, .776, 1.)*ramp(v, .288, .986)
    border = .00053*ramp(np.maximum(abs(u), abs(v)), .881, .98)
    p[..., 2] += .00142+border+.00231*lifted+.000071*sin(9*u+3*v)
    return p


def patch(site):
    g = Part(site, "Turned patch with a free corner", FADED_WOOL)
    u, v = np.meshgrid(np.linspace(-1., 1., 61), np.linspace(-1., 1., 49))
    p = patch_surface(site, u, v)
    edge = ramp(np.maximum(abs(u), abs(v)), .889, .976)
    shade = .869+.121*noise(3.*u, 4.*v, 712)-.108*edge
    behind = p-(.00148+.00048*edge)[..., None]*UP
    g.grid(p, colour(PATCH, shade), .012, .872)
    g.grid(behind[::-1], PATCH*.694, .009, .881)
    for j in (0, -1):
        for axis in (0, 1):
            upper, under = (q if axis == 0 else q.transpose(1, 0, 2)
                            for q in (p, behind))
            band = np.stack((upper[j], under[j]))
            g.grid(band if bool(j) != bool(axis) else band[::-1], PATCH*.837, .011, .869)
    return g.object()


def sewing(site):
    g = Part(site, "Interrupted overcast seam and threaded iron needle", FLAX)
    for k, (side, along, count) in enumerate(((-1., 0, 19), (-1., 1, 24),
                                             (1., 1, 24), (1., 0, 19))):
        for i in range(count):
            t = np.linspace(.0, 1., 8)
            u = side*(.935+.104*t)
            v = -.929+1.858*(i+.367*t+.15*sin(3.43*i+k))/count
            if (k == 3 and v[0] > .11) or (k == 2 and v[0] > .571):
                continue
            path = patch_surface(site, v, u) if along else patch_surface(site, u, v)
            # Bind both fabrics. Continue down into the underlying sleeve
            # beyond the folded edge, even where a corner is lifting.
            a, b = (v, u) if along else (u, v)
            offset = .00252+.00231*ramp(a, .776, 1.)*ramp(b, .288, .986)
            path[:, 2] -= offset*ramp(t, .519, .967)
            path[:, 2] += .000357*sin(np.pi*t)-.000446*abs(2.*t-1.)**8
            stem(g, path, .000283, THREAD*(.839+.133*cos(i)),
                 sides=8, key=321+i, hint=UP)
    tip = patch_surface(site, .89, .219)-.00387*UP
    eye, normal = needle(g, tip, [-.932, .315, .36])
    # One stitch tight to the cloth. The free end passes up through the eye.
    foot = patch_surface(site, .946, .108)-.00077*UP
    t = np.linspace(.0, 1., 17)[:, None]
    first = foot+(eye-.0018*normal-foot)*t+.0021*sin(np.pi*t)*UP
    exit_point = eye+.0018*normal
    bend = exit_point+.0047*normal+.0021*Y
    edge = patch_surface(site, -.106, .66)+.00019*UP
    arc = edge+np.array([.022, -.002, .002])
    second = ((1.-t)**3*exit_point+3.*t*(1.-t)**2*bend+
              3.*t*t*(1.-t)*arc+t**3*edge)
    q = np.linspace(.0, 1., 39)[1:]
    tail = patch_surface(site, -.106-.678*q, .66-.424*ramp(q, .021, .73)+.071*sin(9.*q))
    tail[:, 2] += .00017
    path = np.vstack((first, eye, second, tail))
    stem(g, path, .000179, THREAD, sides=9, key=611, hint=Y)
    return g.object()


def offcut(site):
    g = Part(site, "Narrow remnant beside the new patch", FADED_WOOL)
    u, v = np.meshgrid(np.linspace(-1., 1., 72), np.linspace(-1., 1., 27))
    x = .261+.133*u+.011*v+.004*cos(4.*v+u)
    y = -.074+.021*u+.061*v+.022*sin(3.*u)+.002*cos(16.*u+v)
    # A swept cut along the near edge and a corner rolled back by the hand.
    y -= .035*ramp(v, -.12, 1.)*ramp(.51-abs(u+.13), .01, .125)
    z = site.h+.00167+.0076*ramp(u, .731, 1.)+.00082*(1.+sin(10.*u+4.*v))
    p = np.stack((x, y, z), axis=2)
    lower = p-.00171*UP
    g.grid(p, colour(PATCH, .981+.116*noise(5.*u, 4.*v, 813)), .011, .87)
    g.grid(lower[::-1], PATCH*.73, .009, .878)
    for j in (0, -1):
        for axis in (0, 1):
            upper, under = (q if axis == 0 else q.transpose(1, 0, 2)
                            for q in (p, lower))
            edge = np.stack((upper[j], under[j]))
            g.grid(edge if bool(j) != bool(axis) else edge[::-1], PATCH*.755, .009, .87)
    return g.object()
