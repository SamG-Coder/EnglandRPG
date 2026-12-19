"""Food vessels away from the hearth in the E1 hall."""
import numpy as np

from aperture_board import half_section
from aperture_craft import TAU, colour, cos, noise, ramp, section, sin
from holding_craft_maps import CLAY
from holding_east_inside_frame import Part
from holding_neighbours_forms import turn
from holding_yard_forms import UP, X, Y, stem
from holding_yard_surface import CARVED, END, METAL

BODY = np.array([.253, .105, .054])


def body(r, z, a):
    """Wheel ridges and a slight oval from drying, shared with the repair."""
    width = (r*(1.+.012*cos(2.*a-.14)+.009*sin(3.*a+43.*z))+
             .00051*sin(417.*z+2.*a)+.00021*cos(927.*z+3.*a))
    h = z+(.00124*cos(5.*a)+.00168*sin(2.*a-41.*z))*ramp(z, .005, .062)
    return np.stack((width*cos(a), width*sin(a), h), axis=-1)


def repair(g, centre, r, z):
    """Fit five dull, upset metal plugs to a hairline fracture across the lip."""
    # Trace both surfaces using the actual section. Keep the crack slightly
    # narrower approaching its tip. Its path and alloy are conjectural.
    a = 1.455+.132*sin(33.*z)+.03*cos(141.*z)+.017*sin(527.*z)
    path = body(r, z, a)
    profile = (.00016+.000427*ramp(z, .026, .096))*(.92+.21*cos(236.*z))
    exposed = z > .025
    stem(g, path[exposed]+centre, profile[exposed], [.047, .02, .012],
         sides=8, key=73, hint=X, material=CLAY)
    back = np.where((z > .025) & (np.arange(len(r)) > z.argmax()))[0][::-1]
    tint = np.array([.106, .095, .078])
    for i, h in enumerate((.048, .078, .104, .137, .164)):
        outer = np.abs(z[:z.argmax()]-h).argmin()
        radius = r[outer]
        azimuth = a[outer]
        attach = path[outer]
        radial = X*cos(azimuth)+Y*sin(azimuth)
        tangent = path[outer+1]-path[outer-1]
        slope = radial @ tangent/(tangent @ UP)
        axis = (radial-slope*UP)/np.hypot(1., slope)
        # Intersect the measured inside contour along this local surface
        # normal. The second head seats against the concave inner wall.
        depth = .009
        for _ in range(5):
            t = np.interp(z[outer]-depth*axis[2], z[back], r[back])
            depth = (radius-t)/(axis @ radial)
        lip = .0053+.00087*cos(2.17*i)
        shape = np.array([[.0017, -depth-.0017], [.0034, -depth-.00157],
                          [lip*.94, -depth-.000528], [lip*.91, -depth+.00003],
                          [.0036, -depth+.00046], [.0031, -depth+.00126],
                          [.003, -.0015], [.00374, -.00043], [lip, -.00002],
                          [lip*1.08, .000754], [.93*lip, .00132],
                          [.62*lip, .00191], [.0014, .00197]])
        turn(g, centre+attach, axis, shape, tint*(.89+.14*cos(i)), METAL, 34+i,
             gloss=.101, rough=.687, jitter=.072, sides=26)


def jar(site):
    g = Part(site, "Repaired cooking pot with five plugs", CLAY)
    pivot = np.array([-.413, .026, site.h-.00017])
    # Small neck below a broad lid seat. Approx. 0.68 height / diameter.
    # Section coordinates are millimetres, working from the base inwards.
    r, z = half_section([(12, 1.54), (54, .89), (76, .041), (83, .16),
                         (87, 1.26), (92, 5.5), (103, 18), (117, 41),
                         (126.7, 73), (127.9, 87), (126.6, 98), (118.3, 119),
                         (104, 140), (101, 147.1), (104, 151),
                         (112, 155.2), (116, 157), (116, 161.4), (117, 169.2),
                         (116.6, 171.7), (115.6, 172.6), (114.1, 172.44),
                         (110, 167), (105, 164.1), (98.2, 162.5),
                         (96, 161.2), (94.4, 157.1), (93.4, 148.8),
                         (94.6, 139), (106.3, 121), (118.1, 96),
                         (119.6, 81), (116.1, 63), (107, 40), (95, 23),
                         (83, 14.4), (69, 11.3), (49, 10.4), (12, 10.8)], 4.).T*.001
    # Scale the belly to roughly two gallons while retaining a 20 mm seat.
    r = 1.16*r-.146*(r-.096)*ramp(z, .149, .16)
    z = 1.16*z-.16*np.maximum(.0, z-.155)
    a = TAU*np.arange(108)/108
    p = body(r[:, None], z[:, None], a)
    x, y, height = p.transpose(2, 0, 1)
    fleck = noise(53.*x+17.*y, height*73., 672)
    scorch = noise(8.*x-13.*y, height*14., 316)
    outer = np.arange(len(r))[:, None] < z.argmax()
    heat = outer*ramp(height, .146, .013)*ramp(scorch+.32*sin(a), -.46, .65)
    shade = .907+.19*fleck+.154*scorch+.069*sin(height*571.+2.*a)
    clay = colour(BODY, shade)
    soot = colour([.041, .024, .015], .89+.19*fleck)
    tint = clay+(soot-clay)*heat[..., None]
    g.grid(p+pivot, tint, .019, .741+.065*fleck, around=True, caps=True,
           cap_material=CLAY)
    repair(g, pivot, r, z)
    return g.object()


def bowl(site):
    g = Part(site, "Worn turned dish with a low foot")
    profile = half_section([(16, 1.94), (36, 1.76), (46, 1.55), (49, .27),
                            (53, .04), (55, .33), (57, 3.3), (64, 5.1), (84, 13),
                            (99, 24), (117, 43.4), (121, 51), (121.48, 53.5),
                            (121.5, 54.1), (122.1, 54.5), (123.3, 57.2),
                            (123, 59.4), (121.9, 60.3), (118, 60.46), (116, 59.7),
                            (112, 51.3), (99, 34.4), (83, 22), (62, 13),
                            (46, 10.53), (18, 10.3)], 4.5)*.001
    turn(g, [.035, -.022, site.h-.00012], UP, profile, [.195, .104, .049],
         CARVED, 541, gloss=.039, rough=.581, jitter=.0031, sides=96,
         uv=(Y+.331*UP, X))
    return g.object()


def spoon(site):
    """Cut one piece with a hollow basin blending into a raised shank."""
    g = Part(site, "Whittled wooden spoon")
    # Arc length interpolation avoids faceted steps at the shoulder and tip.
    x, width, h, thick = half_section(
        [(-45, .97, 10.4, .73), (-44, 6., 10.15, .93),
         (-41, 11.7, 8.8, 1.02), (-33, 18.2, 5.8, 1.34),
         (-18, 23.84, 2.1, 1.92), (-6, 25., 1.86, 1.98),
         (7, 24.32, 2.9, 1.97), (21, 19.8, 6.4, 1.94),
         (33, 12.3, 9.48, 2.72), (41, 6.13, 12.6, 3.25),
         (54, 5.96, 13.3, 3.58), (101, 5.5, 9.06, 3.84),
         (139, 6.7, 5.2, 3.68), (151, 6.31, 3.7, 3.72),
         (154, 4.61, 3.71, 3.41), (156, 1.4, 3.88, 1.)], 2.1).T[:, :, None]*.001
    v, s = section(2., 2., .628, 15, 3, 5).T
    y = v*width+.00111*cos(43.*x)
    basin = ramp(x, .043, .019)
    dish = .0119*(width/.025)**2*basin*v*v
    z = h+thick*s*(1.-.48*basin*v**4)+dish+.000343*v*sin(61.*x)
    # Shallow diagonal across the board. The bowl and heel both touch.
    p = np.stack((.296+.927*x-.375*y, -.044+.375*x+.927*y, site.h+z), axis=-1)
    blank = np.stack(np.broadcast_arrays(x, y, z), axis=-1)
    wear = .937+.126*noise(47.*x, 66.*y, 146)-.227*basin
    g.grid(p, colour([.292, .161, .067], wear), .049, .601,
           around=True, caps=True, material=CARVED, cap_material=END, blank=blank)
    return g.object()
