"""Construction tools local to the shutter study. All positions are in metres.

Grouped closed hewn sections and formed parts use point-domain signals, so the
native converter can preserve colour and lobe parameters without a UV unwrap.
"""
from math import pi

import numpy as np

TAU = 2*pi
TAB = np.random.default_rng(1368).uniform(-1., 1., (256, 256))
sin, cos = np.sin, np.cos


def ramp(x, lo, hi):
    a = np.clip((x-lo)/(hi-lo), 0., 1.)
    return a*a*(3.-2.*a)


def noise(x, y, seed=0):
    """Interpolated field. Scale and non-stationarity follow the material."""
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    a, b = x-i, y-j
    a, b = a*a*(3.-2.*a), b*b*(3.-2.*b)
    i, j = (i+seed*47) % 256, (j+seed*17) % 256
    i1, j1 = (i+1) % 256, (j+1) % 256
    return ((TAB[i, j]*(1-a) + TAB[i1, j]*a)*(1-b) +
            (TAB[i, j1]*(1-a) + TAB[i1, j1]*a)*b)


def mix(a, b, w):
    return np.asarray(a)+(np.asarray(b)-np.asarray(a))*np.asarray(w)[..., None]


def colour(rgb, amount):
    return np.asarray(rgb)*np.asarray(amount)[..., None]


def basis(direction, hint=None):
    axis = np.asarray(direction, dtype=float)
    norm = np.linalg.norm(axis)
    if norm < 1e-7:
        raise ValueError("A section requires two distinct endpoints")
    axis /= norm
    if hint is None:
        hint = (1, 0, 0) if abs(axis[0]) < .8 else (0, 1, 0)
    u = np.asarray(hint, dtype=float)-axis*np.dot(axis, hint)
    u /= np.linalg.norm(u)
    return norm, axis, u, np.cross(axis, u)


def quads(m, n, around=False):
    i = np.arange((m-1)*n).reshape(m-1, n)
    if not around:
        i = i[:, :-1]
    i = i.ravel()
    j = i+1-n*(i % n == n-1)
    # Local column tangent crossed with row tangent gives outward normal.
    return np.stack((i, j, j+n, i+n), axis=-1)


def material():
    """Exactly the renderer's restricted GGX/diffuse mixture."""
    import bpy  # only here and in object(), so that others can use the forms without Blender
    name = "Aperture | linear surface, gloss and roughness"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()

    def node(kind, x, y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.location = x, y
        return n

    attr = node('VertexColor', -500, 200)
    attr.layer_name = "surface"
    rough = node('Attribute', -500, -160)
    rough.attribute_name = "roughness"
    d = node('BsdfDiffuse', -100, 100)
    d.inputs["Roughness"].default_value = 0.
    spec = node('BsdfAnisotropic', -100, -120)
    spec.distribution = 'GGX'
    spec.inputs["Color"].default_value = (1, 1, 1, 1)
    blend = node('MixShader', 220, 110)
    out = node('OutputMaterial', 490, 100)
    link = tree.links.new
    link(attr.outputs['Color'], d.inputs['Color'])
    link(attr.outputs['Alpha'], blend.inputs[0])
    link(rough.outputs["Fac"], spec.inputs["Roughness"])
    link(d.outputs[0], blend.inputs[1])
    link(spec.outputs[0], blend.inputs[2])
    link(blend.outputs[0], out.inputs['Surface'])
    return mat


class Group:
    """Keep related components editable as separate connected islands."""

    def __init__(self, name):
        self.name = name
        self.points, self.faces, self.colours = [], [], []
        self.first = 0

    def grid(self, xyz, rgb, gloss=0., rough=.69, *, around=False, caps=False):
        xyz = np.asarray(xyz)
        m, n, _ = xyz.shape
        surface = np.empty((m, n, 5), dtype=np.float32)
        surface[:, :, :3] = np.clip(rgb, .003, .91)
        surface[:, :, 3] = np.clip(gloss, 0., .95)
        surface[:, :, 4] = np.clip(rough, .105, .96)
        self.points.append(xyz.reshape(-1, 3))
        self.colours.append(surface.reshape(-1, 5))
        self.faces.append(quads(m, n, around)+self.first)
        self.first += m*n
        if caps:
            if not around:
                raise ValueError("Caps require a continuous perimeter")
            for idx, base in [(0, self.first-m*n), (-1, self.first-n)]:
                p = xyz[idx].mean(0, keepdims=True)
                col = surface[idx].mean(0, keepdims=True)
                self.points.append(p)
                self.colours.append(col)
                a = np.arange(n)+base
                b = np.roll(a, -1)
                self.faces.append(np.stack((a if idx else b, b if idx else a,
                                            np.full(n, self.first)), axis=1))
                self.first += 1
        return self

    def object(self):
        from bench import mesh
        xyz = np.concatenate(self.points)
        surface = np.concatenate(self.colours, dtype=np.float32)
        if not np.isfinite(xyz).all() or not np.isfinite(surface).all():
            raise ValueError("Non-finite mesh "+self.name)
        polygons = []
        for chunk in self.faces:
            polygons.extend(chunk.tolist())
        obj = mesh(self.name, xyz.tolist(), polygons)
        data = obj.data
        if data.validate(verbose=False):
            raise ValueError("Mesh needed repairs "+self.name)
        data.polygons.foreach_set('use_smooth', np.ones(len(data.polygons), bool))
        colours = data.color_attributes.new(name='surface', type='FLOAT_COLOR', domain='POINT')
        colours.data.foreach_set('color', surface[:, :4].ravel())
        data.attributes.new("roughness", "FLOAT", "POINT").data.foreach_set(
            "value", surface[:, 4].copy())
        obj['emitter'] = 0
        obj['reflectance'] = [.18, .18, .18]
        data.materials.append(material())
        data.update()
        self.points.clear()
        self.colours.clear()
        self.faces.clear()
        return obj


def section(width, height, bevel, across, along, segments=2):
    """An adzed section with deliberate bevel and support along broad faces."""
    # Four trimmed straight runs connected by quarter circles.
    if segments < 2:
        raise ValueError("Two or more chords per corner required")
    angles = np.linspace(-pi/2, 0., segments+1)[1:-1]
    a, b = width*.5, height*.5
    r = min(bevel, a*.62, b*.62)
    pieces = []
    for i in range(4):
        s, t, count = (a, b, across) if i % 2 == 0 else (b, a, along)
        off = i*pi/2
        span = s-r
        steps = np.unique(np.r_[np.linspace(-span, span, count+1),
                                -span+.38*r, span-.38*r])
        face = np.stack((steps, np.full_like(steps, -t)), axis=1)
        arc = np.stack((s-r+r*cos(angles), -t+r+r*sin(angles)), axis=1)
        transform = np.array([[cos(off), sin(off)], [-sin(off), cos(off)]])
        pieces.append(np.concatenate((face, arc)) @ transform)
    return np.concatenate(pieces)


def growth(u, v, s, key, tint, weather, knot, air=0.):
    """Ring spacing on exposed longitudinal and end sections of a riven piece."""
    # Move the pith away from the centre of the dressed stock.
    pith = .055 + .036*sin(key*.85)
    x = u+.07*cos(key*.376)+.0032*sin(s*7+key*2.4)+.0021*noise(s*3, v*15, key)
    y = v+pith+.0018*cos(s*12+key)+.002*noise(s*4, u*22, key+3)
    r = np.hypot(x, y)
    scar = 0.
    if knot:
        # Grain streams around a former branch. Vary its inclination across depth.
        a, b = (u-.018*cos(key)+.54*v)/.023, (s-knot+.47*u)/.041
        dist = np.sqrt(a*a+b*b)
        r -= .010*a*np.exp(-.62*dist)
        scar = ramp(dist, .83, .32)*(.35+.17*cos(dist*18))+.17*np.exp(-((dist-.85)/.15)**2)
    r += .0013*noise(s*9, (u+.44*v)*23, key+198)
    ring = sin(TAU*(r/(.0068+.0013*sin(key))+1.5*noise(r*12,s*.85,key+56)))
    early = (.5+.5*ring)**5
    streak = noise((u+v*.74+.32*r)*186, s*4.9, key+5)
    curl = noise((u*.69-v+r*.36)*70, s*1.98, key+9)
    rays = noise((u*.7-v*.4)*35, .8*s, key+81)
    pale = weather*(.47+.27*rays+.16*curl)+air
    tint = mix(tint, [.34, .278, .196], pale)
    gain = 1.-.27*early+.18*streak+.19*curl+.15*rays-scar
    pores = np.maximum(0., -.24-streak*.63-.38*curl)
    return colour(tint, gain-.24*pores), .019+.011*early, .56+.087*curl+.13*pores


def timber(g, p, q, width, height, key, *, udir=None, bevel=.006, cuts=(12, 8, 4),
           tint=(.239, .128, .059), weather=.18, wander=.0014, knot=False, stone=False,
           outside=False, crook=None, tabletop=False, segments=2):
    """Hew a single beam from p to q. Local x follows udir, z follows the fibre."""
    p, q = np.asarray(p), np.asarray(q)
    length, _, udir, vdir = basis(q-p, udir)
    count, across, along = cuts
    base = section(width, height, bevel, across, along, segments)
    t = np.r_[0, min(bevel*.31/length, .33/count),
              np.linspace(0, 1, count+1)[1:-1], 1-min(bevel*.31/length, .33/count), 1][:, None]
    station = length*t
    u, v = base[None, :, 0], base[None, :, 1]
    if stone:
        flank = 1-.137*(2*t-1)**6
        y = noise(station*9+u*11, v*16, key)
        f = noise(station*16+v*18, u*20, key+3)
        uu = u*flank+wander*y
        vv = v*flank+wander*f
        rgb = colour(tint, .94+.11*y+.17*f+.12*noise(u*93, v*71+station*79, key))
        gloss, rough = .009, .84
    else:
        # Dressed arrises and shallow scallops. Keep ends nearly square for bearing.
        end = 1-np.power(2*t-1, 10)
        saw = .45*noise(station*18+u*8, v*34, key+20)+.55*noise(station*2, v*17, key+8)
        split = .59*noise(station*3, u*8, key)+.41*noise(station*8, u*77, key+2)
        uu = u + wander*end*(saw+.47*sin(t*8.21+key))
        vv = v + wander*end*(split+.35*cos(t*5.7+key))
        rgb, gloss, rough = growth(uu, vv, station, key, tint, weather,
                                    length*(.37+.22*sin(key)) if knot else None)
        if outside:
            # Open pores, shallow shakes and rain marks in the exposed side of
            # the shutter. Keep the mating faces flat where the ledges bear.
            show = ramp(v, height*.28, height*.5)
            torn = noise(uu*146, station*18., key+482)
            strip = noise(uu*26.6+station*.4, station*3., key+8)
            tool = noise(uu*16, station*28.+uu*6, key+45)
            split = 0.
            for i in (0, 1):
                origin = (key+3*i)*17.
                depth = t if not i else 1-t
                long = ramp(depth, .28+.19*cos(origin), 0.)
                centre = u+.37*width*sin(origin)+.0047*strip+.009*depth
                split += long*np.exp(-(centre/.0048)**2)
            dry = ramp(t-.18*strip-.062*torn, .278, -.072)
            vv += show*(.00041*tool+.00043*torn+.00129*strip-.0029*split)*end
            rgb = mix(rgb, [.184, .121, .066], show*dry*.76)
            rgb = colour(rgb, 1+show*(.22*strip+.12*torn+.17*tool-.68*split-.22*dry))
            rough += show*(.13*dry+.09*torn)
        if tabletop:
            show = ramp(v, height*.32, height*.5)
            worn = ramp(abs(station-.753+.08*uu), .63, .23)
            rub = noise(uu*85, station*37, key+36)
            cuts = 0.
            for i in range(5):
                score = station-.686-.122*cos(key*1.44+i)-uu*.70*sin(i*1.68+key)
                cuts += np.exp(-(score/.007)**2)*ramp(abs(uu+.034*sin(i)), .113, .028)
            cuts = show*np.minimum(cuts, 1.)
            vv -= .00081*cuts
            polish = show*worn*(.5+.32*rub)
            rgb = colour(rgb, 1.+.16*rub*show-.33*cuts-.122*polish)
            rough += .07*cuts-.138*polish
    xyz = p+(q-p)*t[..., None]+udir*uu[..., None]+vdir*vv[..., None]
    if crook is not None:
        xyz += crook(t[..., None])
    g.grid(xyz, rgb, gloss, rough, around=True, caps=True)


def tube(g, p, q, radius, tint, *, end=None, sides=12, rough=.54, gloss=.025,
         key=0, forged=False, bend=None):
    p, q = np.asarray(p), np.asarray(q)
    length, _, udir, vdir = basis(q-p)
    t = np.array([0., .045, .115, .39, .68, .89, .964, 1.])[:, None]
    a = np.arange(sides)[None, :]*TAU/sides
    r = (1-t)*radius+t*(end if end is not None else radius)
    r *= 1.-.119*(2*t-1)**12
    d = noise(sin(a)*2.7+key, t*3.1+cos(a)*1.52, key)
    r = r*(1+.036*d)
    xyz = p+(q-p)*t[..., None]+r[..., None]*(udir*cos(a)[..., None]+vdir*sin(a)[..., None])
    if bend is not None:
        xyz += np.asarray(bend)*sin(pi*t)[..., None]
    if forged:
        gloss, rough = .23+.05*d, .46+.10*d
    g.grid(xyz, colour(tint, .91+.16*d), gloss, rough, around=True, caps=True)


def ring(g, centre, axis, radius, height, inner, rgb, sides=32):
    """Open iron eye with bearing surfaces and cast light through the bore."""
    _, a, u, v = basis(axis)
    t = np.arange(sides)*TAU/sides
    radial = u*cos(t)[:, None]+v*sin(t)[:, None]
    h = height*.5
    p = [(radius*.94, -h), (radius, -.9*h), (radius, .90*h), (radius*.94, h),
         (inner*1.12, h), (inner, .90*h), (inner, -.90*h), (inner*1.12, -h)]
    # Close the loop with shared indices for a true tube through the centre.
    xyz = np.stack([centre+a*z+radial*r for r, z in p])
    start = g.first
    g.grid(xyz, rgb, .29, .38, around=True)
    join = quads(2, sides, True)
    join[join < sides] += (len(p)-1)*sides
    join[join < 2*sides] -= sides
    g.faces.append(join+start)
