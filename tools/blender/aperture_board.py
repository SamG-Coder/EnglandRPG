"""Hand-scale light receivers for one optical test. See the review for provenance."""
from math import ceil, pi

import bl_shape as shape
import numpy as np
from mathutils.bvhtree import BVHTree

from aperture_craft import Group, noise, ramp, cos, sin, mix, colour, growth, tube, quads, TAU


def surface(obj):
    """Read the support after shaping. Preserve exact contact across board seams."""
    obj.data.calc_loop_triangles()
    v = np.empty((len(obj.data.vertices), 3), np.float32)
    t = np.empty((len(obj.data.loop_triangles), 3), np.int32)
    obj.data.vertices.foreach_get('co', v.ravel())
    obj.data.loop_triangles.foreach_get('vertices', t.ravel())
    return BVHTree.FromPolygons(v.tolist(), t.tolist(), all_triangles=True)


def seat(tree, p, gap=.00008):
    z = p[..., 2]
    d = []
    for x, y, h in p[z < z.min()+.088]:
        pt = tree.ray_cast((x, y, 1.5), (0., 0., -1.))[0]
        if pt:
            d.append(pt.z-h)
    if not d:
        raise ValueError("Lost support under an object")
    return max(d)+gap


def rest(g, tree):
    delta = seat(tree, np.concatenate(g.points))
    for p in g.points:
        p[:, 2] += delta
    return delta


def half_section(nodes, samples):
    """Section in millimetres, with local split counts based on arc length."""
    p = np.array(nodes, dtype=float)
    d = np.hypot(*np.diff(p[:, :2], axis=0).T)
    t = np.r_[0, np.cumsum(d)]
    v = np.gradient(p, t, axis=0)
    rings = []
    for i, ds in enumerate(d):
        h = np.linspace(0, 1, max(2, ceil(ds/samples)), endpoint=False)[:, None]
        a = 1-h
        rings.append(a*a*(1+2*h)*p[i] + h*h*(1+2*a)*p[i+1] +
                     ds*a*h*(a*v[i]-h*v[i+1]))
    return np.vstack([*rings, p[-1:]])


def glaze(g, xyz, pos, inner=0., angle=-.181):
    """Yorkshire red body with incomplete copper-green glaze."""
    x, y, z = xyz.transpose(2, 0, 1)
    a = np.arctan2(y, x)
    large = noise(x*.036+.28*sin(.031*z), z*.026+.02*y, 92)
    flux = noise((x+y*.49)*.215, z*.164+.5*a, 34)
    fleck = noise((y-x)*1.28, z*1.54-y*.54, 18)
    glass = ramp(z+16.*large+4.1*flux+16*cos(3*a)+4*cos(15*a)+12*cos(7*a),
                 97, 110)*(1-inner*ramp(z, 347, 321))
    pigment = ramp(.57*large+.34*flux+.47*fleck+.16*sin(.58*z), -.92, .91)
    clay = colour([.456, .134, .043], .88+.12*large+.19*flux+.14*fleck)
    gloss = mix([.029, .054, .022], [.198, .223, .047], pigment)
    gloss *= 1.-.53*ramp(fleck, .48, .83)[..., None]
    rough = .684+.04*fleck - glass*(.455+.03*large-.068*flux)
    spec = .013+glass*(.069+.014*flux)
    coords = np.stack([x*cos(angle)-y*sin(angle), y*cos(angle)+x*sin(angle), z], axis=-1)
    g.grid(pos+coords*.001, clay*(1-glass[..., None])+gloss*glass[..., None],
           spec, rough, around=True, caps=True)


def jug(top, table):
    """An independent profile experiment from Wharram X fig.40 no.31."""
    p = [
        (1, 2.8), (54, 2.2), (63, .07), (66, .15), (68, 1.93), (72, 28),
        (74, 60), (80, 96), (84, 129), (82, 153), (75, 184),
        (64, 209), (51, 231), (46, 253), (45, 280), (47, 307),
        (50.5, 317), (56, 321), (56.3, 327), (63.5, 333.4), (64, 337),
        (63, 347), (61.8, 350.5), (59, 351), (56.8, 349.4), (56, 341),
        (54.4, 335.7), (49, 329.1), (43, 317), (39, 302), (38, 280), (39, 254),
        (43, 232), (58, 205), (68, 181), (75, 152), (77, 129), (73, 96), (66, 60),
        (64, 29), (61, 15), (58, 10), (35, 9.5), (1, 10.5)
    ]
    r, z = half_section(p, 3.4).T[:, :, None]
    a = np.arange(112)[None, :]*TAU/112
    outer = np.arange(len(r))[:, None] <= np.argmax(z)
    lift = ramp(r, 6, 50)
    rim = ramp(z, 310, 354)
    r = r+lift*(.77*sin(a*2+z*.025)+.51*sin(4*a-z*.033)+.21*cos(.52*z+a))
    h = z+lift*ramp(z, 2, 48)*(.412*cos(3*a+z*.023)+rim*.544*sin(a*5))
    h -= h.min()
    xyz = np.stack((r*cos(a), r*sin(a), h), axis=-1)
    pos = np.array([-.726, -.545, top])
    g = Group("Comparator | red body and partial copper glaze")
    glaze(g, xyz, pos, ~outer)
    # Elliptical rod, narrow crown above a folded and pressed upper attachment.
    track = half_section([(52, 322, 17, 10), (62, 319, 14.8, 11), (82, 310, 12.6, 11),
                          (99, 297, 12.4, 11), (109, 267, 12.7, 11.4),
                          (108, 245, 12.3, 11.3), (99, 219, 12.4, 10.5),
                          (91, 201, 12.5, 10.1), (85, 190, 14.3, 9.4),
                          (80.5, 178, 17.1, 7.2), (79.8, 165, 16.5, 4.5),
                          (78.6, 156, 13.9, 2.7)], 2.64)
    x, z, a, b = track.T[:, :, None]
    dx, dz = np.gradient(x, axis=0), np.gradient(z, axis=0)
    tangent = np.hypot(dx, dz)
    theta = np.arange(28)[None, :]*TAU/28
    r = (b+.35*sin(5*theta+.012*z))*sin(theta)
    handle = np.stack([x-r*dz/tangent, a*cos(theta), z+r*dx/tangent], axis=-1)
    glaze(g, handle, pos)
    rest(g, table)
    g.object()


def bowl(top, table):
    p = [(1, 4.3), (55, 3.9), (63, 3.2), (66, .5), (68, 0), (77, .1), (81, 1.6),
         (85, 5.2), (91, 8), (104, 16), (112, 24), (123, 36), (128, 44), (129, 47),
         (129, 49), (131, 51), (136, 64), (137.5, 71), (137, 75), (134, 78),
         (130, 77), (127, 72), (123, 62), (118, 54), (109, 43), (98, 33), (82, 24),
         (64, 19), (40, 15.5), (1, 13.8)]
    radius, z = half_section(p, 4.).T[:, :, None]*.001
    a = np.arange(110)[None, :]*TAU/110
    x, y = .994*radius*cos(a), 1.017*radius*sin(a)
    z = z+.0012*ramp(z, .002, .082)*cos(3*a)
    rgb, gloss, rough = growth(y+.016, z-.064, x, 28, [.38, .209, .082], .132, None)
    rgb *= (1+.13*sin(311*z+sin(5*a))*ramp(z, .0040, .062))[..., None]
    centre = np.array([-.298, -.642, top])
    g = Group("Bowl | turned wood and eccentric drying")
    g.grid(centre+np.stack([x, y, z], axis=-1), rgb, gloss+.014, rough-.13, around=True, caps=True)
    centre[2] += rest(g, table)
    return centre, surface(g.object())


def crop(centre, bowl_surface):
    """Small orchard fruit. Change the pose, shape, sunward blush and stem per fruit."""
    g = Group("Crop | September fruit")
    base = []
    for i, (x, y, z, size) in enumerate([
        (-.051, -.047, .055, .035), (.030, -.068, .054, .033),
        (.074, .007, .056, .037), (.026, .073, .055, .036),
        (-.067, .047, .060, .036), (-.001, .004, .043, .029),
        (-.039, .008, .115, .032), (.035, .012, .096, .035)
    ]):
        p = centre + np.array([x, y, z])
        a = np.arange(34)[None, :]*TAU/34
        u = np.linspace(-pi/2+.035, pi/2-.035, 25)[:, None]
        h = sin(u)
        r = cos(u)*(1+.021*sin(5*a+1.74*i)+.076*h)*size
        height = size*(.91*h-.20*h**15+.021*sin(5*a+1.74*i)*h**5)
        # Narrow streaks in the more strongly coloured side and a darker calyx.
        stripe = noise(18*cos(a), 21*sin(a)+2*u, 90+i)
        patch = noise(4*cos(a), 5*sin(u), 65+i)
        blush = ramp(.41*cos(a+3.1*i)+.23*stripe+.27*patch+sin(2.52*i)*.34+h*.23, -.12, .42)
        skin = mix([.40, .242+.151*cos(3.77*i), .038], [.336, .062, .017], blush)
        skin = colour(skin, (1+.104*stripe+.126*patch)*(.99-.72*h**24))
        vert = np.stack([r*cos(a), r*sin(a), height], axis=-1)
        pitch = .26*cos(i*3.9)
        axis = np.array([[1, 0, 0], [0, cos(pitch), sin(pitch)], [0, -sin(pitch), cos(pitch)]])
        xyz = p+vert@axis
        if i < 6:
            support = bowl_surface
        else:
            m, n, _ = xyz.shape
            base_tri = quads(m, n, True)
            faces = np.concatenate([base_tri+k*m*n for k in range(len(base))])
            support = BVHTree.FromPolygons(np.vstack(base).tolist(), faces.tolist())
        dh = seat(support, xyz, .00025)
        xyz[..., 2] += dh
        p[2] += dh
        base.append(xyz.reshape(-1, 3))
        g.grid(xyz, skin, .031+.008*stripe, .462+.04*patch, around=True, caps=True)
        tube(g, p+[0, 0, size*.66]@axis, p+[.009*sin(i*2), .003, size*.87+.004]@axis,
             .00165, [.116, .057, .019], sides=6, end=.0013, key=i, bend=(.002, 0., 0.))
    g.object()


def linen(top):
    """One creased working cloth turning over the front arris of the board."""
    g = Group("Linen | folded over working edge")
    w, d = np.meshgrid(np.linspace(.158, -.158, 44), np.linspace(0., .709, 94))
    fall = ramp(d, .327, .594)
    # A smooth quarter-turn about the true edge. Geometry stays above the board
    # until it has passed the outermost arris.
    t = np.clip(d-.385, 0., .031416)
    angle = t/.020
    length = d-.416416
    gather = .024*sin(w*51+.87+2*d)+.009*sin(w*94+2.1*d)+.003*cos(123*w)
    x = .151+w+.030*sin(d*6)+.006*sin(16*d+3*w)
    y = -.577-np.minimum(d, .385)-.020*sin(angle)-.092*np.maximum(0., length)
    y += fall*(gather+.006*cos(d*19+w*12))
    z = top+.004-.020*(1-cos(angle))-np.maximum(0., length)
    z += (1-fall)*(.0023+.0022*sin(41*w+9*d)+.002*cos(w*61-d*13))
    z += fall*(.47*gather-.003*cos(d*36)+.015*sin(w*18))
    iris = ramp(abs(w), .131, .138)*ramp(abs(w), .146, .139)
    rgb = mix([.523, .456, .347], [.248, .219, .164], iris)
    rgb = colour(rgb, 1.+.053*noise(w*84, d*7, 816)+.038*noise(w*12, d*114, 641))
    g.grid(np.stack([x, y, z], axis=-1), rgb, .012, .82)
    obj = g.object()
    folds = shape.command('shape', 'folds', {'name': obj.name, 'waves': [
        {'start': [.145, -1., .735], 'end': [.163, -1.010, .48],
         'width': .208, 'wavelength': .085, 'height': .012,
         'across': [1., 0., 0.], 'bow': .041, 'seed': 1368},
        {'start': [.05, -.891, .818], 'end': [.243, -.634, .818],
         'width': .147, 'wavelength': .14, 'height': .003,
         'across': [.80, -.60, 0.], 'bow': -.04, 'seed': 83}]})
    print("LINEN", folds["affected"], folds["max_move"], folds["peak_slope"])
    mod = obj.modifiers.new("Folded selvage thickness", 'SOLIDIFY')
    mod.thickness = .00165
    mod.offset = 0.


def knife(top, table):
    """Hand-scale metal control. Wharram X shows the partial outline, not this pose or finish."""
    g = Group("Personal knife | rubbed edge and dark whittle haft")
    origin = np.array([-.641, -.837, top+.009])
    a = -.21
    def world(s, u, v):
        s, u, v = np.broadcast_arrays(s, u, v)
        return origin+np.stack([s*cos(a)-u*sin(a), s*sin(a)+u*cos(a), v], axis=-1)

    s = np.linspace(-.112, 0., 36)[:, None]
    w = (.0090+.0012*sin(43*s))*(1.-.966*(-s/.112)**4)
    spine = np.array([-.99, -.98, -.90, -.74, .73, .98, .99, .92, -.74, -.90])
    arris = np.array([-.07, -.10, -.22, -.32, -1., -.97, .51, 1., .32, .23])
    p = world(s, w*spine+.00056*cos(41*s), arris*(.0014+s*.007))
    ground = noise(s*67, spine*3, 73)
    polished = (spine < -.80)*1.
    g.grid(p, colour([.167, .157, .143], 1.+.18*ground),
           .22+.039*ground+.159*polished, .423+.048*ground-.182*polished,
           around=True, caps=True)
    s = np.linspace(-.001, .103, 30)[:, None]
    theta = np.arange(11)[None, :]*TAU/11
    r = .0099*(1-.28*(s/.103)**11-.12*cos(65*s))
    rgb, gloss, rough = growth(r*cos(theta), r*sin(theta), s, 77, [.142, .066, .023], .05, 0)
    g.grid(world(s, 1.16*r*cos(theta), .79*r*sin(theta)), rgb, gloss+.041,
           rough-.176, around=True, caps=True)
    # Find a resting inclination with two contacts spanning the grip centre.
    def along(p):
        delta = p-origin
        return delta[:, 0]*cos(a)+delta[:, 1]*sin(a)

    sampled = np.concatenate(g.points)
    line = along(sampled)
    offsets = [table.ray_cast((x, y, 1.5), (0., 0., -1.))[0] for x, y, _ in sampled]
    h = np.array([v.z if v else -1. for v in offsets])-sampled[:, 2]
    left = line < .022
    lower, upper = -.25, .25
    for _ in range(24):
        slope = .5*(lower+upper)
        needs = h-slope*line
        if needs[left].max() > needs[~left].max():
            upper = slope
        else:
            lower = slope
    if min(needs[left].max(), needs[~left].max()) < needs.max()-.00001:
        raise ValueError("No balanced contact on worktop")
    for points in g.points:
        points[:, 2] += slope*along(points)+needs.max()+.00008
    g.object()


def worktop(top, board):
    table = surface(board)
    jug(top, table)
    crop(*bowl(top, table))
    knife(top, table)
    linen(top)
