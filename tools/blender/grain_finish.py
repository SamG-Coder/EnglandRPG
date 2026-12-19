"""Daub and plain-weave cloth. Signals represent material, never illumination."""

import numpy as np

from grain_surface import bell, cos, encode, marks_field, noise, sin, smooth


def domain(w, h, width, height):
    u = (np.arange(w, dtype=np.float32)+.5)*(width/w)
    v = (np.arange(h, dtype=np.float32)+.5)*(height/h)
    return u[None, :], v[:, None]


def daub(w, h):
    # The four aperture panels share a common 4.4 x 2.4 m reference frame.
    # The side partitions use the same muted finish at reduced detail.
    u, z = domain(w, h, 4.4, 2.4)
    x, z = u-2.2, z-.08
    body = noise(6.74*x, 6.41*z, 632)
    dry = noise(14.2*x+.32*body, 18.6*z, 312)
    chip = noise(74*x+2.26*dry, 87*z+.63*body, 271)
    sand = noise(211*x, 253*z, 163)
    tooth = noise(420*x, 388*z, 426)
    hue = noise(24*x+1.3*body, 22*z+1.17*dry, 310)
    chalk = smooth(.64*sand+.47*tooth+.37*chip, .41, .86)
    holes = smooth(.68*tooth-.53*sand-.22*dry, .523, 1.02)
    # Low relief from lapping a handful of finish over keyed daub. Small
    # gaps in the top layer expose a warmer, coarser aggregate below.
    rubbed = z+.047*sin(8.1*x+.72*body)+.012*dry+.0028*chip
    wipe = noise(5.6*x, 47*rubbed, 978)
    # Localized damage and a skim beside the sill. Preserve quiet passages
    # between repairs instead of distributing loss uniformly over the wall.
    old = (bell((x+.883)/.173)*bell((z-1.087)/.209)+
           bell((x-.406)/.091)*bell((z-1.298)/.273)+
           bell((x-1.122)/.216)*bell((z-.697)/.18))
    patch = .37*body+.23*hue+.37*dry+.21*chip+.175*sand+old
    loss = smooth(patch, .714, .871)
    rim = bell((patch-.782)/.091)
    repair = np.hypot((x+.968)/.317, (z-1.078)/.186)+.31*body+.113*dry+.06*chip
    lift = smooth(repair, 1.06, .883)
    feather = bell((repair-.962)/.079)*(.52+.48*wipe)
    # A few disturbed fibres stay legible only where the facing is thin.
    a, b, amount = marks_field(17*x, 51*z+17*x, 1968, .81)
    straw = smooth(a*a+b*b, 1.17, .21)*smooth(amount, -.54, .49)*(.23+.77*loss)
    # Short shrinkage cracks start beside the studs and old repair.
    fissure = 0.
    for x0, z0, reach, slope in [(-.745, 1.112, .284, -.38), (.339, 1.859, .217, .51),
                                  (-.846, 1.021, .132, -.75), (1.498, 1.334, .16, -.43)]:
        along = (z0-z)/reach
        dx = x-x0-slope*(z0-z)+.014*body+.023*dry+.005*chip+.0027*sand
        fissure += bell(dx/.00304)*smooth(along, -.1, .054)*smooth(along, 1., .61)
    gain = (1.000+.047*dry+.032*hue+.071*chip+.081*sand+.064*tooth+
            .15*chalk-.264*holes-.253*loss+.087*rim+.102*straw+.037*wipe-.45*fissure+
            .081*lift+.09*feather)
    height = (.45*dry+.197*hue+.151*chip+.113*sand+.073*tooth-.266*holes+
              .106*chalk-.636*loss+.192*rim+.217*straw+.217*wipe-.822*fissure+
              .414*lift+.31*feather)
    rough = .829-.036*wipe+.027*tooth+.112*loss+.044*holes-.062*lift
    return encode(gain, height, rough, -.71*loss-.089*hue, 4.4/w, 2.4/h)


def linen(w, h):
    """Resolve slubs, hems and irregular picks. Sub-texel threads are averaged."""
    u, v = domain(w, h, .316, .709)
    irregular = noise(27*u, 16*v, 128)
    tension = noise(9*u, 7.6*v, 298)
    edge = np.minimum(u, .316-u)
    turn = np.minimum(v, .709-v)
    warp = u+.0016*irregular+.0024*tension+.00056*sin(57*v+8*u)
    pick = v+.0023*tension+.00091*sin(77*u+19*v)
    # Broad unevenness in undyed flax, with isolated pale slubs aligned to
    # the warp. Individual crossings are below reliable sampling at this scale.
    flax = noise(431*warp, 28*pick, 728)
    slub = smooth(flax+.22*irregular, .33, .82)
    weft = noise(24*warp, 510*pick, 348)
    tuft = noise(486*warp, 503*pick, 411)
    join = smooth(noise(88*warp, 146*pick, 225), .4, .82)
    # Back-turned ends with a fine puckered line of running stitch.
    hem = smooth(turn, .011, .008)
    seam = turn-.0088+.00049*irregular
    thread = bell(seam/.00107)*smooth(cos(1063*u+.66*irregular+4*tension), -.37, .53)
    selvage = smooth(edge, .011, .008)
    line = bell((edge-.014+.00036*irregular)/.00107)
    stain = smooth(.51*irregular+.58*tension+.37*join, .28, .78)
    gain = (.984+.089*flax+.091*slub+.061*weft+.078*tuft-.099*join+
            .042*irregular-.068*hem-.096*selvage-.251*line-.12*stain+.152*thread)
    height = (.019*flax+.023*slub+.014*weft+.016*tuft-.019*join+.042*irregular+
              .284*hem+.186*thread-.068*bell(seam/.0026)+.093*selvage+.032*line)
    rough = .813+.035*flax+.032*tuft+.055*join-.028*thread
    return encode(gain, height, rough, -.27*stain, .316/w, .709/h)
