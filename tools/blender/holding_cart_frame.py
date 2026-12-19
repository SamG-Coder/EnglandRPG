"""Parked cart frame. X along the shafts, Y axle, Z vertical in its own plane."""
import numpy as np

from aperture_craft import TAU, colour, mix, noise, quads, ramp, section, timber, sin, cos
import holding_yard_surface as surface
from holding_yard_forms import IRON, OAK, PALE, RIND, RUST, X, Y, UP, rod, stem, wrap

CENTRE = np.array([-8.65, -13.64])
TRACK = 1.5
RADIUS = .666
WIDTH = .078
SHAFT_END = 3.27


class Park:
    """Fit both tread patches to the triangulated slope, including crossfall."""

    def __init__(self, ground):
        self.ground = ground
        tilt = 0.
        angles = np.linspace(-.48, .48, 145)
        for _ in range(9):
            y = (np.array([-1., 1.])[:, None, None]*TRACK*.5+
                 np.linspace(-WIDTH*.44, WIDTH*.44, 5)[:, None])
            x = CENTRE[0]+RADIUS*sin(angles)
            h = -RADIUS*cos(angles)
            lateral = CENTRE[1]+y*cos(tilt)-h*sin(tilt)
            required = ground.height(x, lateral)-y*sin(tilt)-h*cos(tilt)
            bottom = required.max(axis=(1, 2))
            tilt += (bottom[1]-bottom[0])/TRACK
        self.lean = tilt
        self.centre = np.r_[CENTRE, bottom.mean()-.0013]
        self.rotation = np.array([X, Y*cos(tilt)+UP*sin(tilt), UP*cos(tilt)-Y*sin(tilt)])

    def world(self, local):
        return self.centre+np.asarray(local) @ self.rotation

    def foot(self, x, y, depth=.024):
        p = np.array([x, y, -.74])
        for _ in range(4):
            x1, y1, z1 = self.world(p)
            p[2] += self.ground.height(x1, y1)-z1-depth
        return p


class CartGroup(surface.YardGroup):
    def __init__(self, site, name, material=surface.TIMBER):
        super().__init__("South cart | "+name, material)
        self.site = site

    def object(self):
        self.points = [self.site.world(chunk) for chunk in self.points]
        return super().object()


def lathe(g, sign, sections, tint, sides=44, close=False, metal=False, end=False):
    """Turn a bored hub, face ring, collar or bearing about the axle."""
    s, r = np.array(sections).T
    angles = TAU*np.arange(sides)/sides
    circle = X*cos(angles)[:, None]-sign*UP*sin(angles)[:, None]
    xyz = sign*s[:, None, None]*Y+r[:, None, None]*circle
    stripe = .134*sin(7.*angles+10*s[:, None])+.078*cos(15*angles-12*s[:, None])
    # Grease and blown dirt collect around the bearing and at the shoulders.
    streak = noise(7.*cos(angles)+41.*s[:, None], 7.*sin(angles)+31.*r[:, None], 181+sign)
    grease = ramp(r[:, None], .136, .056)*(.714+.181*streak+.186*sin(angles))
    wear = (1.-.429*grease)*(.833+.22*streak+stripe)
    if metal:
        # Oxide on stationary bands. The high narrow edge takes the polish.
        rust = np.clip(.571+.481*streak-.336*stripe, .0, 1.)
        shine = .056+.062*(1.-rust)
        rough = .599+.181*rust-.056*grease
        stain = mix(tint, RUST*.817, rust)
    else:
        strain = np.exp(-((s[:, None]-.792)/.045)**2)
        wear *= 1.-.265*strain-.21*ramp(s[:, None], .835, .944)
        shine, rough = .018+.024*grease, .754-.107*grease+.067*streak
        stain = mix(tint, RIND, grease*.749)
    uv = xyz[:, :, (0, 2)] if end else None
    start = g.first
    g.grid(xyz, colour(stain, wear), shine, rough, around=True,
           material=surface.METAL if metal else surface.END if end else surface.TIMBER,
           uv=uv)
    if close:
        join = quads(2, sides, True)
        join[join < sides] += (len(s)-1)*sides
        join[join < 2*sides] -= sides
        g.faces.append(join+start)


def wheel_arc(g, sign, theta, extent, radius, radial, width, key, metal=False):
    """One curved felloe or nailed strake. The latter spans a wooden joint."""
    count = 21
    a = np.linspace(theta, theta+extent, count)
    ca, sa = cos(a), sin(a)
    ray = X*ca[:, None]+UP*sa[:, None]
    frame = section(radial, width, .00144 if metal else .0062, 2, 2)
    v, u = frame.T
    height = radius+v
    # Dishing is a small controlled difference between nave and rim stations.
    wear = .00039*sin(8*a[:, None]+key+12*u)+.00023*cos(29*a[:, None]-34*v)
    shift = .00051*sin(12*a[:, None]-key+21*u)
    # Chips along the outer wooden arris and shallow knocks at iron joints.
    at = np.linspace(0., 1., count)[:, None]
    scar = np.exp(-((at-(.173+.661*(.5+.5*sin(key*3.04))))/.045)**2)
    scar += .496*ramp(abs(at-.5), .422, .5)
    edge = ramp(abs(u), width*.25, width*.49)
    high = ramp(v, radial*.101, radial*.5)
    axial = sign*TRACK*.5+u+shift-np.sign(u)*scar*edge*high*(.0019 if metal else .0051)
    radii = height+wear-(.00021 if metal else .0022)*scar*edge*high
    xyz = ray[:, None]*radii[:, :, None]+axial[:, :, None]*Y
    rain = cos(29.*v+key+13.*a[:, None])
    grain = sin((v+.76*u)*216.+.76*rain+key*1.9)
    tint = (RUST*1.15 if metal else OAK*(.85+.16*cos(key)))
    dust = noise(a[:, None]*27.+v*31., 38.*u+8.*v, key+972)
    dried = ramp(.53*dust+.46*grain+.14*rain, -.121, .493)
    gain = (.782+.144*rain+.132*grain+.219*dust)*(1.-.235*scar)
    if metal:
        # Polished tread between the nail heads. Dull earth remains on its sides.
        tread = high*(1.-.538*edge)*(1.-.65*dried)
        stain = mix(tint, [.096, .065, .041], .638*dried)
        spec = .053+.102*tread
        rough = .715-.162*tread+.062*dust
        gain += .131*tread
    else:
        stain = mix(tint, [.098, .057, .034], np.clip(.60*dried+.29*high, 0., 1.))
        gain += .20*scar*high*edge
        spec, rough = .016, .808+.057*dust
    g.grid(xyz, colour(stain, gain), spec, rough, around=True, caps=True)


def spoke(g, sign, angle, key):
    """Belly biased to the nave. A narrower tenon enters the felloe."""
    ray = X*cos(angle)+UP*sin(angle)
    tangent = UP*cos(angle)-X*sin(angle)
    t = np.array([.099, .132, .147, .156, .211, .31, .431, .506, .552, .557, .579])
    hand = sin(t*18.+key)
    y = sign*(.788-(t-.14)*.087+.00083*hand)
    path = t[:, None]*ray+y[:, None]*Y+.0017*hand[:, None]*tangent
    r = [.022, .024, .031, .033, .031, .027, .025, .024, .025, .017, .016]
    # Dirt is driven into the spoke shoulders and the sockets in the nave.
    stain = ramp(t, .235, .136)+.761*ramp(t, .464, .568)
    shade = (.663+.145*cos(key*.71))*(1.-.44*stain+.085*hand)
    stem(g, path, r, colour(OAK, shade)[:, None], sides=18, key=key,
         oval=.811, hint=tangent, rough=.719)


def wheel(site, sign):
    label = "north" if sign == 1 else "south"
    wood = CartGroup(site, label+" nave, spokes and six felloes")
    iron = CartGroup(site, label+" iron strakes and hoop bands", surface.METAL)
    phase = .237 if sign == 1 else -.112
    for i in range(6):
        a = phase+i*TAU/6.
        wheel_arc(wood, sign, a+.0011, TAU/6-.0022, .608, .098, .082, i+7*sign)
        wheel_arc(iron, sign, a+TAU/12+.0018, TAU/6-.0036, .661, .010, WIDTH,
                  39+i+sign, True)
        for j in range(2):
            spoke(wood, sign, a+(j+.5)*TAU/12, 80+3*i+j+22*sign)
        for j, u in enumerate((.084, .34, .63, .917)):
            # Heads in the tread are set just below the running surface.
            at = a+TAU/12+u*TAU/6
            direction = X*cos(at)+UP*sin(at)
            p = sign*(.75+.014*(-1)**j)*Y
            rod(iron, p+.65*direction, p+.6664*direction, .006,
                IRON*.8, end=.009, key=81+i+j, sides=12, steps=3, rough=.592, gloss=.119)
        # A small transverse peg where the next spoke enters the rim.
        at = a+TAU/24
        p = .582*(X*cos(at)+UP*sin(at))
        rod(wood, p+sign*.704*Y, p+sign*.797*Y, .009, PALE*.58,
            key=37+i, sides=12, steps=4, rough=.64)
    outer = [(.596, .086), (.604, .098), (.647, .106), (.679, .112),
             (.706, .135), (.735, .14), (.78, .147), (.812, .148),
             (.849, .137), (.878, .118), (.898, .099), (.944, .094),
             (.955, .089), (.962, .085)]
    lathe(wood, sign, outer, OAK*.77)
    lathe(wood, sign, [(.962, .085), (.962, .072), (.962, .057), (.96, .0486)],
          PALE*.485, end=True)
    lathe(wood, sign, [(.96, .0486), (.938, .0478), (.623, .0478), (.596, .0486)],
          RIND*.65)
    lathe(wood, sign, [(.596, .0486), (.596, .072), (.596, .086)], PALE*.414, end=True)
    for s, r in ((.633, .106), (.927, .097)):
        hoop = [(s-.018, r), (s-.016, r+.006), (s+.016, r+.006), (s+.018, r),
                (s+.014, r-.008), (s-.016, r-.008)]
        lathe(iron, sign, hoop, IRON*1.274, close=True, metal=True)
    return [wood.object(), iron.object()]


def journal(g, sign):
    """The bearing is trued, the projecting end knocked, checked and darkened."""
    y = np.array([.493, .561, .591, .618, .838, .957, .976, .995, 1.013,
                  1.025, 1.031, 1.034, 1.034, 1.034, 1.034, 1.034])[:, None]
    r = np.array([.05, .05, .048, .0478, .0475, .047, .0468, .0464, .0455,
                  .0449, .0436, .0414, .0361, .0274, .0174, .0094])[:, None]
    theta = TAU*np.arange(48)/48.
    circle = X*cos(theta)[:, None]-sign*UP*sin(theta)[:, None]
    line = sin(5.*theta+sign)+.416*sin(9.*theta-.442)
    face = ramp(y, 1.004, 1.034)
    nick = np.maximum(0., sin(theta*2.+.849*sign))**20*ramp(r, .019, .045)
    split = np.maximum(0., cos(theta-.42*sign))**193*ramp(r, .011, .03)
    radius = r*(1.+.02*line*face-.079*nick*face)
    distance = y+.00128*line*face*r/.047-.002*face*split
    xyz = Y*(sign*distance)[:, :, None]+circle*radius[:, :, None]
    gain = (.685+.144*line-.245*nick-.406*split)*(.699+.269*face)
    gain += .077*face*cos(721.*r+line)
    g.grid(xyz, colour(OAK, gain), .021, .694+.052*face,
           around=True, caps=True, end_rows=(0, 4))


def axle(site):
    beam = CartGroup(site, "oak axle and turned ends")
    pins = CartGroup(site, "linchpins and wear plates", surface.METAL)
    timber(beam, [0., -.573, 0.], [0., .573, 0.], .136, .148, 389,
           udir=X, bevel=.013, cuts=(18, 4, 5), tint=OAK*.621, weather=.562)
    for sign in (-1, 1):
        journal(beam, sign)
        lathe(pins, sign, [(.564, .061), (.569, .092), (.59, .093), (.598, .088),
                           (.598, .049), (.57, .049)], RUST, close=True, metal=True)
        lathe(pins, sign, [(.961, .069), (.964, .075), (.979, .074), (.983, .065),
                           (.983, .047), (.961, .047)], IRON, close=True, metal=True)
        p = sign*.991*Y
        rod(pins, p-.083*UP, p+.092*UP, .009, IRON*1.305, sides=14, steps=5,
            end=.0114, key=372+sign, rough=.651, gloss=.093)
        stem(pins, [p-.062*UP, p-.091*UP, p-.098*UP+.032*X],
             [.01, .009, .0057], RUST, sides=12, key=116, rough=.669, gloss=.079)
        loop = np.linspace(0., TAU, 25)
        path = (p+.106*UP+.024*(cos(loop)[:, None]*UP+sin(loop)[:, None]*X)+
                np.linspace(0., .005, len(loop))[:, None]*Y)
        stem(pins, path, .005, RUST, sides=10, key=251, hint=Y, rough=.643, gloss=.107)
    return [beam.object(), pins.object()]
