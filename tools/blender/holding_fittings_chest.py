"""A boarded chest against the north return, with fitted wrought straps."""
import numpy as np

from aperture_craft import colour, cos, noise, ramp, section, sin
from holding_neighbours_forms import Group, plank, stock
from holding_yard_forms import IRON, OAK, PALE, RUST, UP, X, Y, rod, stem
import holding_yard_surface as surface
from holding_fittings_forms import OLD, Place, strip, stud


def boarding(site):
    g = Group(site, "Old oak boards, projecting ends and joint pegs")
    # Floor and lid in broad oak stock, with the floor housed into upright ends.
    plank(g, np.array([0., 0., .119]), 1.442, .495, .051, 26, OLD*.819)
    plank(g, np.array([0., 0., .602]), 1.584, .586, .057, 182, OAK*.674)
    for sign in (-1, 1):
        y = .245*sign
        stock(g, [-.742, y, .331], [.742, y, .331], .481, .058, 266+sign,
              OAK*(.585+.061*sign))
        u = .726*sign
        # End grain bears against the flags. The sides retain a stepped
        # chamfer at their feet and lift the floor of the chest clear.
        levels = np.array([-.011, .004, .021, .084, .109, .247, .476, .566, .574])
        cross = section(.059, .435, .0045, 4, 13, 4)
        x, v = cross.T
        taper = .0041*ramp(levels[:, None], .082, -.014)
        px = u+x-taper*np.sign(x)
        py = v-taper*np.sign(v)
        z = levels[:, None]+.0008*cos(29.*v+67.*x+sign)
        shape = np.stack((px, py, z), axis=-1)
        grain = noise(x*69.+levels[:, None], v*21.+levels[:, None]*3., 895+sign)
        tint = colour(OLD, (.71+.252*grain+.14*sin(92*v+sign))*
                      (.591+.455*ramp(levels[:, None], .0, .179)))
        g.grid(shape, tint, .016, .792, caps=True, around=True)
        for face in (-1, 1):
            for z in (.145, .229, .324, .421, .519):
                rod(g, [u, face*.164, z], [u, face*.276, z], .0087, PALE*.287,
                    end=.0077, steps=4, sides=16, key=163+face)
    return g.object()


def bindings(site):
    g = Group(site, "Strapped lid with looped hinges and handle rings", surface.METAL)
    for j, x in enumerate((-.661, -.447, .447, .661)):
        c = X*x
        key = 492+j
        # Front-to-back lid bands curl over a pin to separate fixed straps.
        path = np.array([[0., .295, .599], [0., .294, .614], [0., .293, .626],
                         [0., .289, .631], [0., .276, .633], [0., .14, .633],
                         [0., 0., .633], [0., -.13, .633], [0., -.268, .633],
                         [0., -.287, .631], [0., -.293, .624], [0., -.294, .59],
                         [0., -.293, .579]])
        width = .047 if j in (0, 3) else .034
        strip(g, c+path, X, width, .0053, RUST*.984, key)
        for i, y in enumerate((-.24, -.107, .014, .178, .258)):
            stud(g, c+[0., y, .6351], UP, .00655, key+i)
        stud(g, c+[0., .296, .611], Y, .0063, key)
        for side in (-1, 1):
            height = np.array([.103, .118, .142, .207, .324, .38, .469, .53, .557])
            path = c+height[:, None]*UP+side*.2754*Y
            w = width*(.934+.045*sin(29.*height+key))
            w[:3] *= [.687, 1.088, 1.]
            strip(g, path, X, w, .0056, RUST*(.844+.101*sin(j)), key)
            for i, z in enumerate((.135, .217, .366, .469, .541)):
                stud(g, c+side*.278*Y+z*UP, side*Y, .0079, key+i+35)
        pin = c-.292*Y+.571*UP
        rod(g, pin-.035*X, pin+.035*X, .00546, IRON*.938,
            sides=18, steps=4, rough=.533, gloss=.129)
        theta = np.linspace(-.296, 5.78, 21)
        for k in (-1, 1):
            path = pin+.012*k*X+.0089*(cos(theta)[:, None]*Y+sin(theta)[:, None]*UP)
            joint = c+.011*k*X-.275*Y+.529*UP
            strip(g, np.vstack((joint, path)), X, .017, .0058, IRON, key+11)
    # Single bail rings on both ends, retained in the small iron staple.
    for sign in (-1, 1):
        p = .774*sign*X+.407*UP
        stem(g, [p-.055*X*sign-.026*Y, p-.026*Y, p+.007*X*sign,
                 p+.026*Y, p-.055*X*sign+.026*Y],
             .0066, RUST, hint=UP, sides=16, key=298, gloss=.097, rough=.602)
        a = np.linspace(0., 6.2831853, 43)
        line = p+Y*(.061*sin(a))[:, None]+UP*(.064*cos(a)-.058)[:, None]
        line += X*(sign*(.004-.007*cos(a)))[:, None]
        stem(g, line, .0065, IRON*1.46, hint=X, sides=16, key=186, rough=.573,
             gloss=.124)
    return g.object()


def keeper(site):
    g = Group(site, "Drop hasp, keeper plate and warded key opening", surface.METAL)
    # A through-cut keyhole between two shaped halves of the lock plate.
    levels = np.r_[.324, .335, .348, .376, .379, .399, .403,
                   .404+.016*np.sin(np.linspace(-.71, 1.571, 13))+.013,
                   .462, .49, .537, .557]
    outer = np.interp(levels, [.324, .348, .376, .488, .537, .557],
                      [.013, .07, .078, .08, .076, .064])
    gap = np.where((levels >= .379) & (levels <= .403), .0052, .00016)
    gap = np.where((levels > .403) & (levels <= .433),
                   np.sqrt(np.maximum(0., .016**2-(levels-.417)**2)), gap)
    gap = np.maximum(gap, .00016)
    strip(g, [[0., .2729, .372], [0., .2729, .407], [0., .2729, .439]],
          X, .045, .00254, IRON*.218, 343, gloss=.016, rough=.84)
    for sign in (-1, 1):
        centre = Y*.2776+sign*X*(.5*(outer+gap))[:, None]+levels[:, None]*UP
        strip(g, centre, X, outer-gap, .0081, IRON*1.15, 332+sign, rough=.602, fixed=True)
        for i, z in enumerate((.361, .486, .533)):
            stud(g, [.052*sign, .281, z], Y, .0081, 88+i)
    flap = np.array([[0., .186, .633], [0., .223, .633], [0., .268, .633],
                     [0., .289, .631], [0., .295, .619], [0., .296, .587],
                     [0., .295, .571]])
    strip(g, flap, X, [.026, .054, .044, .051, .053, .046, .035], .006, RUST, 891)
    for y in (.224, .266):
        stud(g, [0., y, .6354], UP, .0089, 414)
    rod(g, [-.047, .296, .571], [.047, .296, .571], .0091, RUST, sides=20,
        rough=.602, gloss=.089, key=980)
    h = np.array([.448, .456, .466, .479, .502, .523, .537, .561, .573])
    centre = h[:, None]*UP+Y*(.286+.007*ramp(h, .523, .573))[:, None]
    strip(g, centre, X, [.019, .051, .056, .043, .033, .033, .041, .044, .04],
          .009, RUST*1.215, key=131, rough=.568)
    rod(g, [0., .253, .464], [0., .302, .464], .0107, IRON, sides=24, key=881,
        rough=.542, gloss=.144)
    return g.object()


def chest(boxes):
    site = Place("Parish chest", [-2.270, 6.800, .032], (-X, -Y, UP))
    boarding(site)
    bindings(site)
    keeper(site)
    site.cover(boxes, 1.583, .602, 6)
