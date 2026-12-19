"""Worked and exposed cut wood on the two gates of H01."""
import numpy as np

from aperture_craft import TAU, basis, colour, cos, mix, noise, ramp, sin, timber
from holding_yard_forms import UP, PALE, OAK, RIND
import holding_yard_hewing as hewing
from holding_yard_surface import BARK, TIMBER


class Blank:
    """Retain the stock face so its cut plane can continue to the core."""
    def grid(self, xyz, rgb, gloss, rough, **kwargs):
        self.xyz = xyz
        shape = xyz.shape[:2]
        self.rgb = np.broadcast_to(rgb, xyz.shape).copy()
        self.gloss = np.broadcast_to(gloss, shape).copy()
        self.rough = np.broadcast_to(rough, shape).copy()


def dressed(g, p, q, width, height, key, *, tongue=False, **kwargs):
    """Keep the exposed end independent of the side grain and support the arris."""
    stock = Blank()
    frame = basis(q-p, kwargs['udir'])
    length, pole, udir, vdir = frame
    stile = pole[2] > .99
    rail = abs(pole[2]) < .07
    if not tongue:
        count = 63 if stile else (74 if rail else 51)
        kwargs['cuts'] = (count, *kwargs['cuts'][1:])
    timber(stock, p, q, width, height, key, **kwargs)
    marks = []
    if not tongue:
        hewing.relief(stock, frame, p, width, height, key)
        if stile:
            marks = hewing.checking(stock, frame, p, width, key)
        hewing.shoulder(g, stock, frame, p)
    xyz = stock.xyz
    station = (xyz-p) @ pole
    dx = (xyz-p) @ udir
    dy = (xyz-p) @ vdir
    face = np.maximum(abs(dx)/width, abs(dy)/height)
    broad = noise(dx*43.+dy*23., station*4.3, key+5)
    sinew = noise(dx*127.-dy*73., station*7.143, key+61)
    peel = ramp(sinew+.61*broad, .397, .913)*ramp(face, .378, .482)
    wear = ramp(abs(station-.5*length), length*.279, length*.498)
    stock.rgb *= (1.+.176*broad+.116*sinew-.063*wear)[..., None]
    stock.rgb = mix(stock.rgb, PALE*.516, peel*.48)
    stock.rough -= .105*peel
    # A little split and weather at the free end of the leading stile.
    ends = []
    for i, end in ((0, -1.), (-1, 1.)):
        rim = xyz[i]
        centre = rim.mean(0)
        r = np.array([.973, .921, .841, .698, .481, .263, .102])[:, None]
        if tongue:
            r = np.array([.921, .543])[:, None]
        elif rail:
            r = np.array([.93, .641])[:, None]
        offset = r[..., None]*(rim-centre)
        x = offset @ udir
        y = offset @ vdir
        rake = .038*cos(key)*x+.021*sin(key*.81)*y
        trace = noise(x*201., y*41., key+13)
        shake = y-(.327+.351*cos(key))*x-.00138*trace
        split = ramp(abs(shake), .0032, .00084)*ramp(x, -.012, .007)
        # The internal rows carry the tool marks. Keep the outermost
        # row close to the rim so the edge casts a fine wrapping shadow.
        z = ramp(r, 1., .742)*(rake+.00061*trace-.0028*split)
        if rail and not tongue:
            z = .0007*ramp(r, 1., .762)
        endgrain = centre+offset+end*z[..., None]*pole
        if rail and not tongue:
            depth = hewing.trim(g.stiles[i], endgrain, -end*pole)
            endgrain -= end*depth[..., None]*pole
        turn = np.hypot(x-.008, y+.009)+.0009*trace
        ring = (.5+.5*cos(TAU*turn/.00536))**3
        streak = .93-.221*ring+.088*trace-.562*split
        tint = colour(PALE*(.616 if tongue else .483), streak)
        if marks and end > 0:
            tint *= .72
            hewing.shake_end(r, marks, endgrain, tint, pole, key)
        ends.append((endgrain, tint, .014+.016*ring, .717+.052*trace))
    def full(i, body):
        return np.concatenate((ends[0][i][::-1], body, ends[1][i]))
    surface = full(0, xyz)
    g.grid(surface, full(1, stock.rgb), full(2, stock.gloss),
           full(3, stock.rough), around=True, caps=True,
           end_rows=(len(r), len(r)), material=TIMBER, uv=hewing.fibre(surface, key))


def through(g, p, level, heavy, key):
    """Tenons enter the rail shoulders, crossing the holes for the driven pegs."""
    for j, (a, b) in enumerate(((.0384, .179), (1.623, 1.746))):
        dressed(g, p(a, level, -.002), p(b, level, -.002),
                .069 if heavy else .051, .034 if heavy else .028, key+17*j,
                tongue=True, udir=UP, cuts=(6, 4, 3), bevel=.003,
                tint=OAK*.649, wander=.00047, outside=True, weather=.51)


def pin(g, p, q, radius, key, horn=False):
    """Split hardwood peg or a retaining horn with a slightly swollen lip."""
    length, axis, x, y = basis(q-p)
    a = TAU*np.arange(32 if horn else 20)/(32 if horn else 20)
    s = np.array([.24, .582, .838, .947])
    u = np.array([.0, .007, .019, .032, .046, .061, .085, .135, .187, .229,
                  .317, .396, .56, .844, .951, .989, 1.]) if horn else np.array([
                      .0, .012, .062, .174, .576, .848, .948, .987, 1.])
    t = np.pad(u, (len(s), len(s)), mode='edge')[:, None]
    scale = np.r_[s, np.ones(len(u)), s[::-1]][:, None]
    taper = 1.037-.108*t-.135*abs(2.*t-1.)**20
    if horn:
        taper += .237*ramp(t, .178, .112)*ramp(t, .0, .044)-.132*ramp(abs(t-.25), .109, .028)
    grain = noise(2.37*sin(a)+t, 4.21*cos(a)+t*.71, key)
    cut = ramp(abs(sin(.5*(a+.161*grain-key))), .241, .026)
    cut *= ramp(scale, .149, .673)*ramp(abs(t-.5), .328, .485)
    r = radius*taper*scale*(1.+.057*grain+.053*cos(5.*a+key)-.124*cut)
    z = length*t+radius*scale*(.067*grain+.141*cut*(1.-2.*t))
    xyz = p+axis*z[..., None]+x*(r*cos(a))[..., None]+y*(r*sin(a))[..., None]
    tint = colour(PALE*(.468 if horn else .632), .917+.268*grain-.563*cut)
    gloss, rough = .023, .628+.093*grain
    # A thin weathered skin on the pegs. The bearing surfaces under
    # the tie carry a narrower track left by repeated use.
    if horn:
        cord = ramp(abs(t-.258), .149, .086)
        rub = np.maximum(.773*cord, ramp(t, .231, .13)*ramp(xyz[..., 2]-p[2], -.01, .004))
        tint = mix(tint, [.073, .036, .016], .716*rub)
        gloss, rough = .023+.031*rub, rough-.114*rub
    elif radius < .014:
        tint *= (.786+.112*grain)[..., None]
    g.grid(xyz, tint, gloss, rough, around=True, caps=True,
           end_rows=(len(s), len(s)), material=TIMBER)


def rind(g, xyz, t, outline, key):
    """Small strips left on the bark side of a squared post, torn at the ends."""
    # Take a section of the actual hewn cheek. Return through the wood,
    # keeping the inner face buried along the irregular cheek of the post.
    for i, (y, a, b, half) in enumerate(((.078, .546, .792, .029),
                                        (.074, .218, .493, .034),
                                        (-.063, .317, .449, .019))):
        y *= 1. if key < 450 else -1.
        rows = np.flatnonzero((t >= a) & (t <= b))
        u, v = outline.T
        col = np.flatnonzero((u > .097) & (abs(y-v) < half))
        col = col[np.argsort(v[col])]
        if len(col) < 3 or len(rows) < 5:
            continue
        face = xyz[rows[:, None], col]
        along = np.linspace(.0, 1., len(rows))[:, None]
        across = np.linspace(-1., 1., len(col))[None]
        edge = (.5+.5*sin(across*3.86+key))*.048
        edge += .11*np.maximum(.0, cos(across*4.7-key-.86*i))
        tear = ramp(along, .0, .155+edge)*ramp(along, 1., .931-edge)
        raised = noise(across*3.65+.31*sin(6.*along+key), along*2.57, key+i+481)
        h = (.0056+.0034*raised+.0019*cos(across*6.97+key))*tear
        h -= .0037*(1.-tear)+.004*ramp(abs(across)+.19*raised, .684, 1.03)
        # Both ends return below the surviving surface. Keep the final
        # section parallel-sided so the hidden cap stays inside the rind.
        face[[0, -1], :, 0] = face[[0, -1], :, 0].min(axis=1)[:, None]
        h[[0, -1]] = -.004
        surface = face.copy()
        surface[..., 0] += h
        back = face[:, ::-1].copy()
        back[..., 0] -= .013
        body = np.concatenate([surface, back], axis=1)
        rind = colour(RIND*.761, 1.+.371*raised-.268*tear)
        shade = np.concatenate([rind, rind[:, ::-1]*.73], axis=1)
        g.grid(body, shade, .011, .882, around=True, caps=True,
               material=BARK, cap_material=BARK)
