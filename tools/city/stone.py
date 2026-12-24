"""Coursed stone walls, with arches, windows and battlements let into them."""
import numpy as np

import kit
from kit import UP, unit

LIME = np.array([.50, .455, .365])        # Tadcaster magnesian limestone, weathered
GRIT = np.array([.30, .25, .19])
MORTAR = np.array([.42, .385, .32])
GLASS = np.array([.018, .026, .026])
LEAD = np.array([.17, .18, .19])


class Opening:
    """A hole in a wall. rise is the radius of its arch over the half width:
    one for a round head, two for an equilateral point, none for a flat top."""

    def __init__(self, at, sill, half, spring, rise=1., ring=.24, reveal=.4, kind=None, lights=0,
                 proud=.02, jambs=True, head=True):
        self.at, self.sill, self.half, self.spring, self.rise = at, sill, half, spring, rise
        self.ring, self.reveal, self.kind, self.lights = ring, reveal, kind, lights
        self.proud, self.jambs, self.head = proud, jambs, head

    @property
    def top(self):
        if self.rise is None:
            return self.spring
        r = self.rise*self.half
        return self.spring+np.sqrt(max(r*r-(r-self.half)**2, 0.))

    def width(self, z, grow=0.):
        """Half the clear width at a height, or none."""
        h = self.half+grow
        z = np.asarray(z, float)
        out = np.where((z > self.sill-grow) & (z <= self.spring), h, 0.)
        if self.rise is not None:
            r = self.rise*self.half
            over = z-self.spring
            arc = np.sqrt(np.maximum((r+grow)**2-over**2, 0.))-(r-self.half)
            out = np.where(z > self.spring, np.maximum(arc, 0.), out)
        return out

    def arc(self, count, grow=0.):
        """Points from the left springing over the crown to the right one."""
        r = self.rise*self.half
        reach = np.arccos(np.clip((r-self.half)/(r+grow), -1., 1.))
        a = np.linspace(0., reach, count//2+1)
        x = (r-self.half)-(r+grow)*np.cos(a)
        z = (r+grow)*np.sin(a)
        left = np.stack([x, z], 1)
        right = np.stack([-x, z], 1)[::-1][1:]
        return np.concatenate([left, right])+[self.at, self.spring]


def wall(mesh, origin, along, out, length, high, rng, openings=(), course=(.24, .34),
         block=(.32, .72), tone=LIME, top=None, spread=.07, start=0., mortar=MORTAR, bevel=.012,
         kind='ashlar', foul=.16, orders=1):
    """One face of a wall. origin is its lower left corner seen from outside.

    top gives the height at a distance along the wall, for gables. Each course
    stops at the openings, whose own stones cover the steps."""
    origin, along, out = np.asarray(origin, float), unit(along), unit(out)
    z = start
    block_rows, bed_rows = [], []
    while z < high-.02:
        rise = min(rng.uniform(*course), high-z)
        if high-z-rise < .12:
            rise = high-z
        mid = z+.5*rise
        spans = [(0., length)]
        if top is not None:
            s = np.linspace(0., length, 241)
            inside = np.where(np.asarray(top(s)) > mid)[0]
            spans = [(s[inside[0]], s[inside[-1]])] if len(inside) else []
        for o in openings:
            if o.sill >= z+rise or o.top <= z:
                continue
            # Wide enough that no corner shows below the outer ring.
            at = np.clip([z, mid, z+rise], o.sill+1e-3, max(o.top-1e-3, o.sill+1e-3))
            w = float(np.max(o.width(at, 0. if o.ring < .05 else o.ring*(1.-.5/orders))))
            if w <= 0.:
                continue
            cut = []
            for a, b in spans:
                if o.at-w > a+.02:
                    cut.append((a, min(b, o.at-w)))
                if o.at+w < b-.02:
                    cut.append((max(a, o.at+w), b))
                if o.at+w <= a or o.at-w >= b:
                    cut.append((a, b))
            spans = sorted(set(q for q in cut if q[1]-q[0] > .02))
        for a, b in spans:
            bed_rows.append((a, b, z, z+rise))
            x = a
            while x < b-1e-3:
                w = rng.uniform(*block)
                if b-x-w < .16:
                    w = b-x
                block_rows.append((x, x+w, z, z+rise))
                x += w
        z += rise
    if not block_rows:
        return
    r = np.array(block_rows)
    k = len(r)
    joint = rng.uniform(.0025, .006, (k, 4))
    x0, x1 = r[:, 0]+joint[:, 0], r[:, 1]-joint[:, 1]
    z0, z1 = r[:, 2]+joint[:, 2], r[:, 3]-joint[:, 3]
    face = rng.normal(0., .0032, (k, 4))
    face += rng.normal(.0, .0025, (k, 1))
    b = np.minimum(bevel, .3*np.minimum(x1-x0, z1-z0))
    outer = np.stack([np.stack([x0, z0], 1), np.stack([x1, z0], 1), np.stack([x1, z1], 1),
                      np.stack([x0, z1], 1)], 1)
    inner = np.stack([np.stack([x0+b, z0+b], 1), np.stack([x1-b, z0+b], 1),
                      np.stack([x1-b, z1-b], 1), np.stack([x0+b, z1-b], 1)], 1)
    side = np.array([[-1., -1.], [1., -1.], [1., 1.], [-1., 1.]])/np.sqrt(2.)

    def world(q, d):
        return origin+q[..., :1]*along+q[..., 1:]*UP+d[..., None]*out

    p = np.concatenate([world(inner, face), world(outer, np.full((k, 4), -.012))], 1)
    ni = np.broadcast_to(out, (k, 4, 3))
    no = np.broadcast_to(unit(out+.9*(side[:, :1]*along+side[:, 1:]*UP)), (k, 4, 3))
    n = np.concatenate([ni, no], 1)
    shift = rng.uniform(0., 6., (k, 1, 2))
    uv = np.concatenate([inner, outer], 1)+shift
    rgb = kit.paint(tone, rng, k, spread, .012)
    # Damp and dirt from below, and streaks and patches from the weather.
    foot = np.maximum(r[:, 2], 0.) if start < 0. else r[:, 2]-start
    middle = origin+r[:, :2].mean(1)[:, None]*along
    q = middle[:, 0]*.83+middle[:, 1]*.71
    patch = np.sin(q*.9+1.7*np.sin(r[:, 2]*.6+q*.23))+np.sin(q*2.3+.8*r[:, 2])*.6
    rgb = rgb*(1.-foul*np.exp(-foot/.55)-.045*np.clip(patch, -.3, 1.6))[:, None]*[1., .995, .975]
    f = [[0, 1, 2], [0, 2, 3]]
    for i in range(4):
        j = (i+1) % 4
        f += [[4+i, 4+j, j], [4+i, j, i]]
    f = np.array(f)
    if np.dot(np.cross(along, UP), out) < 0.:
        f = f[:, ::-1]
    mesh.add(p, n, uv, np.broadcast_to(rgb[:, None], p.shape), kind,
             f[None]+np.arange(k)[:, None, None]*8, .88)
    fill(mesh, origin, along, out, length, high, start, openings, orders, top, tone)
    r = np.array(bed_rows)
    k = len(r)
    q = np.stack([r[:, [0, 2]], r[:, [1, 2]], r[:, [1, 3]], r[:, [0, 3]]], 1)
    p = world(q, np.full((k, 4), -.009))
    f = np.array([[0, 1, 2], [0, 2, 3]])
    if np.dot(np.cross(along, UP), out) < 0.:
        f = f[:, ::-1]
    mesh.add(p, np.broadcast_to(out, p.shape), q, np.broadcast_to(mortar, p.shape),
             'lime_mortar', f[None]+np.arange(k)[:, None, None]*4, .95)


def fill(mesh, origin, along, out, length, high, start, openings, orders, top, tone):
    """Stone behind the steps that the courses leave at arches and slopes."""
    strips = []

    def strip(s, low, up):
        low, up = np.broadcast_arrays(low, up)
        for i in np.where((up[:-1] > low[:-1]+.004) | (up[1:] > low[1:]+.004))[0]:
            strips.append([[s[i], low[i]], [s[i+1], low[i+1]], [s[i+1], max(up[i+1], low[i+1])],
                           [s[i], max(up[i], low[i])]])

    limit = (lambda s: np.minimum(top(s), high)) if top is not None else (lambda s: np.full(len(s), high))
    if top is not None:
        s = np.linspace(0., length, max(9, int(length/.12)))
        level = limit(s)
        strip(s, np.maximum(level-.5, start), level)
    for o in openings:
        if o.ring < .05:
            continue
        grow = o.ring*(1.-.5/orders)
        half = o.half+grow
        s = np.linspace(max(o.at-half-.06, 0.), min(o.at+half+.06, length), 29)
        x = abs(s-o.at)
        if o.rise is None:
            low = np.full(len(s), o.spring+grow)
        else:
            r = o.rise*o.half
            over = (r+grow)**2-(np.minimum(x, half)+r-o.half)**2
            low = o.spring+np.sqrt(np.maximum(over, 0.))
        strip(s, low, np.minimum(o.top+grow+.4, limit(s)))
        for side in (-1., 1.):
            edge = o.at+side*half
            s = np.sort([edge, edge-side*.08])
            if s[0] > 0. and s[1] < length:
                strip(s, np.full(2, max(o.sill-.02, start)), np.minimum(o.spring+.02, limit(s)))
    if not strips:
        return
    q = np.array(strips)
    k = len(q)
    p = origin+q[..., :1]*along+q[..., 1:]*UP-.011*out
    f = np.array([[0, 1, 2], [0, 2, 3]])
    if np.dot(np.cross(along, UP), out) < 0.:
        f = f[:, ::-1]
    mesh.add(p, np.broadcast_to(out, p.shape), q, np.broadcast_to(np.asarray(tone)*.93, p.shape),
             'ashlar', f[None]+np.arange(k)[:, None, None]*4, .9)


def frame(mesh, origin, along, out, o, rng, tone=LIME, step=.27, orders=1, foot=.36):
    """The dressed stones round an opening, deep enough to be its reveal."""
    origin, along, out = np.asarray(origin, float), unit(along), unit(out)
    centres, halves, axes = [], [], []
    if o.sill > .3:
        centres.append(origin+along*o.at+UP*(o.sill-.5*foot)+out*(.02-.5*o.reveal))
        halves.append((o.half+o.ring, .5*o.reveal+.02, .5*foot))
        axes.append(np.stack([along, out, UP], 1))
    for order in range(orders):
        ring = o.ring/orders
        near = o.proud-order*.0 if order == 0 else o.proud-.11*order
        near = o.proud-.13*(orders-1-order)
        grow = ring*order
        depth = near+o.reveal
        mid = near-.5*depth
        if o.jambs:
            z = o.sill
            while z < o.spring-.01:
                h = min(rng.uniform(.24, .36), o.spring-z)
                if o.spring-z-h < .12:
                    h = o.spring-z
                for s in (-1., 1.):
                    centres.append(origin+along*(o.at+s*(o.half+grow+.5*ring))+UP*(z+.5*h)+out*mid)
                    halves.append((.5*ring-.002, .5*depth, .5*h-.003))
                    axes.append(np.stack([along, out, UP], 1))
                z += h
        if o.rise is None:
            total = 2*(o.half+grow+ring)
            if order == orders-1 and o.head:
                centres.append(origin+along*o.at+UP*(o.spring+.5*ring)+out*mid)
                halves.append((.5*total, .5*depth, .5*ring))
                axes.append(np.stack([along, out, UP], 1))
            continue
        r = o.rise*o.half
        reach = np.arccos(np.clip((r-o.half)/(r+grow), -1., 1.))
        count = max(3, int(np.ceil((r+grow)*reach/step)))
        width = (r+grow+ring)*reach/count
        if o.rise > 1.02:
            # A small stone shuts the point of the arch.
            low, up = (np.sqrt((r+g)**2-(r-o.half)**2) for g in (grow, grow+ring))
            centres.append(origin+along*o.at+UP*(o.spring+.5*(low+up)-.008)+out*(mid-.008))
            halves.append((.24*ring, .5*depth-.008, .5*(up-low)-.008))
            axes.append(np.stack([along, out, UP], 1))
        for i in range(count):
            a = (i+.5)*reach/count
            for s in (-1., 1.):
                away = np.array([-s*0.-np.cos(a), np.sin(a)])
                c = np.array([(r-o.half)+(r+grow+.5*ring)*away[0], (r+grow+.5*ring)*away[1]])
                if s > 0.:
                    c[0], away = -c[0], np.array([-away[0], away[1]])
                radial = along*away[0]+UP*away[1]
                centres.append(origin+along*(o.at+c[0])+UP*(o.spring+c[1])+out*mid)
                halves.append((.5*ring-.002, .5*depth, .5*width-.002))
                axes.append(np.stack([radial, out, np.cross(radial, out)], 1))
    k = len(centres)
    kit.boxes(mesh, centres, np.array(halves), kit.paint(tone, rng, k, .06, .012), rng,
              np.array(axes), .012)


def tracery(mesh, origin, along, out, o, rng, tone=LIME, quarry=.14, glass=GLASS, bar=.055):
    """Mullions that branch into arcs of the arch, and leaded quarries between."""
    origin, along, out = np.asarray(origin, float), unit(along), unit(out)
    deep = -.6*o.reveal
    top = o.top

    def at(x, z, d):
        return origin+along*(o.at+np.asarray(x))[..., None]+UP*np.asarray(z)[..., None]+out*d

    n = max(1, o.lights)
    if o.lights:
        x = (np.arange(1, n)/n*2-1)*o.half
        if len(x):
            kit.beams(mesh, at(x, np.full(len(x), o.sill), deep),
                      at(x, np.full(len(x), o.spring), deep), bar*1.5, bar*2.4, tone, rng, up=out,
                      cuts=2, edge=.018, wander=0., kind='ashlar', caps=False)
        if o.rise is not None:
            r = o.rise*o.half
            for s in (-1., 1.):
                for start in np.append(x, []):
                    a = np.linspace(0., np.pi/2, 26)
                    px = start+s*(r-r*np.cos(a))
                    pz = o.spring+r*np.sin(a)
                    keep = abs(px) < o.width(pz)-.01
                    if keep.sum() > 1:
                        q = at(px[keep], pz[keep], deep)
                        kit.beams(mesh, q[:-1], q[1:], bar*1.3, bar*2.2, tone, rng, up=out, cuts=1,
                                  edge=.016, wander=0., kind='ashlar', caps=False)
            w = o.half/n
            for i in range(n):
                c = (2*i+1-n)*w
                for s in (-1., 1.):
                    a = np.linspace(0., np.arccos(.25), 9)
                    px = c+s*(-w+1.333*w*(1-np.cos(a)))
                    pz = o.spring+1.333*w*np.sin(a)
                    q = at(px, pz, deep)
                    kit.beams(mesh, q[:-1], q[1:], bar*.9, bar*1.8, tone, rng, up=out, cuts=1,
                              edge=.014, wander=0., kind='ashlar', caps=False)
    nx, nz = max(1, int(2*o.half/quarry)), max(1, int((top-o.sill)/(quarry*1.35)))
    gx, gz = 2*o.half/nx, (top-o.sill)/nz
    i, j = np.meshgrid(np.arange(nx), np.arange(nz), indexing='ij')
    cx, cz = -o.half+(i.ravel()+.5)*gx, o.sill+(j.ravel()+.5)*gz
    keep = abs(cx)-.5*gx < o.width(cz)
    cx, cz = cx[keep], cz[keep]
    k = len(cx)
    e = .004
    corner = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])*.5
    px = cx[:, None]+corner[None, :, 0]*(gx-2*e)
    pz = cz[:, None]+corner[None, :, 1]*(gz-2*e)
    p = at(px, pz, deep-.01)
    lean = rng.normal(0., .022, (k, 2))
    normal = unit(out+lean[:, :1]*along+lean[:, 1:]*UP)
    f = np.array([[0, 1, 2], [0, 2, 3]])
    if np.dot(np.cross(along, UP), out) < 0.:
        f = f[:, ::-1]
    faces = f[None]+np.arange(k)[:, None, None]*4
    tint = kit.paint(glass, rng, k, .35, .12)
    mesh.add(p, np.broadcast_to(normal[:, None], p.shape), np.stack([px, pz], -1),
             np.broadcast_to(tint[:, None], p.shape), 'plain', faces, .12)
    back = np.array([[-o.half, o.sill], [o.half, o.sill], [o.half, top], [-o.half, top]])
    p = at(back[:, 0], back[:, 1], deep-.025)
    mesh.add(p, np.broadcast_to(out, p.shape), back, np.broadcast_to([.03, .032, .034], p.shape),
             'plain', f, .6)


def pierced(mesh, origin, along, out, length, high, rng, openings, orders=1, **more):
    """A wall with its openings framed and glazed."""
    wall(mesh, origin, along, out, length, high, rng, openings, orders=orders, **more)
    tone = more.get('tone', LIME)
    foot = more.get('course', (.24, .34))[1]+.02
    for o in openings:
        if o.ring >= .05:
            frame(mesh, origin, along, out, o, rng, tone*1.04, orders=orders, foot=foot)
        if o.kind == 'glass':
            tracery(mesh, origin, along, out, o, rng, tone)
        elif o.kind == 'door':
            leaves(mesh, origin, along, out, o, rng)
        elif o.kind == 'dark':
            a, up = unit(along), UP
            q = [origin+a*(o.at-o.half)+up*o.sill, origin+a*(o.at+o.half)+up*o.sill,
                 origin+a*(o.at+o.half)+up*o.top, origin+a*(o.at-o.half)+up*o.top]
            kit.flat(mesh, np.array(q)-np.asarray(out)*o.reveal, [.02, .019, .017], 'plain', .95)


def leaves(mesh, origin, along, out, o, rng, tone=(.150, .118, .084)):
    """Two leaves of oak planks with their hinges, shut."""
    a, out = unit(along), unit(out)
    deep = -.55*o.reveal
    n = 2*max(2, int(round(o.half/.2)))
    s = -o.half+(np.arange(n)+.5)*2*o.half/n
    foot = np.asarray(origin, float)+a*(o.at+s)[:, None]+out*deep
    if o.rise is None:
        high = np.full(n, o.spring)
    else:
        r = o.rise*o.half
        high = o.spring+np.sqrt(np.maximum(r*r-(abs(s)-o.half/n+r-o.half)**2, 0.))
    kit.beams(mesh, foot+UP*o.sill, foot+UP*high[:, None], 2*o.half/n-.004, .04,
              kit.paint(np.array(tone), rng, n, .12, .012), rng, up=out, cuts=3, kind='timber')
    for side in (-1., 1.):
        for z in (o.sill+.35, .5*(o.sill+o.spring)+.15, o.spring-.05):
            c = np.asarray(origin, float)+a*(o.at+side*.52*o.half)+out*(deep+.026)+UP*z
            kit.boxes(mesh, [c], [.44*o.half, .005, .024], [.075, .068, .06], rng,
                      np.stack([a, out, UP], 1), .002, 'iron', .6)


def coping(mesh, a, b, wide, high, rng, tone=LIME, step=.7):
    """A line of stones along the head of a wall."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    length = np.linalg.norm(b-a)
    if length < .05:
        return
    d = (b-a)/length
    side = unit(np.cross(UP, d))
    up = np.cross(d, side)
    count = max(1, int(round(length/step)))
    cut = np.sort(np.concatenate([[0., length], (np.arange(1, count)+rng.uniform(-.2, .2, count-1))
                                  * length/count]))
    mid = .5*(cut[1:]+cut[:-1])
    half = np.stack([.5*np.diff(cut)-.003, np.full(count, .5*wide), np.full(count, .5*high)], 1)
    kit.boxes(mesh, a+mid[:, None]*d+up*.5*high, half, kit.paint(tone, rng, count, .06, .012), rng,
              np.stack([d, side, up], 1), .02)


def battlement(mesh, a, b, rng, out, base, tone=LIME, thick=.34, breast=.95, merlon=.75, wide=1.25,
               gap=.72):
    """A parapet from a to b with merlons and embrasures. base is its foot."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    length = np.linalg.norm(b-a)
    if length < .2:
        return
    d = np.append((b-a)/length, 0.)
    out = unit(np.append(np.asarray(out, float)[:2], 0.))
    a3, b3 = np.append(a, base), np.append(b, base)
    wall(mesh, a3, d, out, length, breast, rng, tone=tone)
    wall(mesh, b3-out*thick, -d, -out, length, breast, rng, tone=tone)
    count = max(1, int(round((length+gap)/(wide+gap))))
    pitch = (length+gap)/count
    size = pitch-gap
    level = base+breast
    for i in range(count):
        s = i*pitch
        lo, hi = np.append(a, level)+d*s, np.append(a, level)+d*(s+size)
        wall(mesh, lo, d, out, size, merlon, rng, tone=tone)
        wall(mesh, hi-out*thick, -d, -out, size, merlon, rng, tone=tone)
        for q, n in ((lo-out*thick, -d), (hi, d)):
            wall(mesh, q, np.cross(UP, n), n, thick, merlon, rng, tone=tone, block=(.3, .5))
        mid = -out*.5*thick
        coping(mesh, lo+mid+UP*merlon-d*.03, hi+mid+UP*merlon+d*.03, thick+.1, .12, rng, tone)
        if i+1 < count:
            coping(mesh, hi+mid, hi+mid+d*gap, thick+.06, .09, rng, tone)
