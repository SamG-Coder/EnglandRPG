"""Coursed stone walls, with arches, windows and battlements let into them."""
import numpy as np

import kit
from kit import UP, unit
from weather import noise

LIME = np.array([.585, .510, .392])       # Tadcaster magnesian limestone after some decades
GRIT = np.array([.30, .25, .19])
SEEN = 5.5                       # metres up to which one looks at single stones
MORTAR = np.array([.44, .395, .315])
GLASS = np.array([.018, .026, .026])
LEAD = np.array([.17, .18, .19])


class Coarser:
    """While this is open walls have larger facets: for what stands behind
    houses, or in many copies."""
    by = 1.

    def __init__(self, by):
        self.new = by

    def __enter__(self):
        self.old, Coarser.by = Coarser.by, self.new

    def __exit__(self, *_):
        Coarser.by = self.old


class Opening:
    """A hole in a wall. rise is the radius of its arch over the half width:
    one for a round head, two for an equilateral point, none for a flat top."""

    def __init__(self, at, sill, half, spring, rise=1., ring=.24, reveal=.4, kind=None, lights=0,
                 proud=.02, jambs=True, head=True, foot=True):
        self.at, self.sill, self.half, self.spring, self.rise = at, sill, half, spring, rise
        self.ring, self.reveal, self.kind, self.lights = ring, reveal, kind, lights
        self.proud, self.jambs, self.head, self.foot = proud, jambs, head, foot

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


def quarried(tone, rng, k, spread=.09):
    """Tones of k stones. Most are pale, some buff and some grey as they
    come from the bed."""
    kind = rng.choice(3, k, p=[.66, .23, .11])
    lean = np.array([[1., 1., 1.], [1.03, .96, .84], [.87, .885, .905]])[kind]
    return kit.paint(tone, rng, k, spread, .015)*lean


def level_courses(low, high, rng, course=(.17, .36)):
    """Heights of the beds, for faces that meet at a corner."""
    z = [low]
    while z[-1] < high:
        z.append(z[-1]+rng.uniform(*course))
    return np.array(z)


class Flat:
    """Where a point of a wall lies: metres along it, height, and out of it."""

    def __init__(self, origin, along, out):
        self.origin, self.along, self.out = np.asarray(origin, float), unit(along), unit(out)
        self.turned = np.dot(np.cross(self.along, UP), self.out) < 0.

    def axes(self, s):
        return self.along, self.out

    def at(self, s, z, d):
        return self.origin+s[..., None]*self.along+z[..., None]*UP+d[..., None]*self.out


class Round:
    """The same round a turret. Metres along are measured on its face."""
    turned = False

    def __init__(self, centre, radius, bulge=None):
        self.centre, self.radius, self.bulge = np.asarray(centre, float), radius, bulge

    def axes(self, s):
        a = s/self.radius
        r = np.stack([np.cos(a), np.sin(a), 0.*a], -1)
        return np.cross(UP, r), r

    def at(self, s, z, d):
        if self.bulge is not None:
            d = d+self.bulge(z)
        return self.centre+(self.radius+d)[..., None]*self.axes(s)[1]+z[..., None]*UP


def wall(mesh, origin, along, out, length, high, rng, openings=(), course=(.18, .35),
         block=(.24, .66), tone=LIME, top=None, spread=.09, start=0., mortar=MORTAR, bevel=.010,
         kind='limestone', foul=.10, orders=1, cell=.2, quoin=None, shape=None, joint=(.003, .007), wear=1.,
         splashed=None):
    """One face of a wall. origin is its lower left corner seen from outside.

    top gives the height at a distance along the wall, for gables. Each course
    stops at the openings, whose own stones cover the steps. course may name the
    beds themselves. quoin says which of the two ends has the long stone in the
    lowest course. cell is the size of the facets that carry dirt and wear; they
    are half as large below the height called splashed."""
    origin, along, out = np.asarray(origin, float), unit(along), unit(out)
    shape = shape or Flat(origin, along, out)
    beds = np.asarray(course, float) if len(course) > 2 else level_courses(start, high+.4, rng, course)
    z, count = start, int(np.searchsorted(beds, start+1e-6))
    block_rows, bed_rows = [], []
    while z < high-.02:
        rise = min(beds[count] if count < len(beds) else high, high)-z
        count += 1
        if high-z-rise < .1:
            rise = high-z
        if rise < .02:
            continue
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
            x, stop = a, b
            ends = []
            if quoin is not None and b-a > 1.6:
                long = [.27+.29*((count+q) % 2)+rng.uniform(-.04, .04) for q in quoin]
                if a < .01:
                    ends.append((a, a+long[0]))
                    x = a+long[0]
                if b > length-.01:
                    ends.append((b-long[1], b))
                    stop = b-long[1]
            for e in ends:
                block_rows.append((*e, z, z+rise))
            while x < stop-1e-3:
                w = rng.uniform(*block)
                if stop-x-w < .15:
                    w = stop-x
                # Here and there two thin stones make up one course.
                if rise > .24 and w < .45 and rng.random() < .10:
                    cut = z+rise*rng.uniform(.36, .64)
                    block_rows += [(x, x+w, z, cut), (x, x+w, cut, z+rise)]
                else:
                    block_rows.append((x, x+w, z, z+rise))
                x += w
        z += rise
    if not block_rows:
        return
    r = np.array(block_rows)
    k = len(r)
    gap = rng.uniform(*joint, (k, 4))
    x0, x1 = r[:, 0]+gap[:, 0], r[:, 1]-gap[:, 1]
    z0, z1 = r[:, 2]+gap[:, 2], r[:, 3]-gap[:, 3]
    rgb = quarried(tone, rng, k, spread)
    foot = np.maximum(r[:, 2], 0.) if start < 0. else r[:, 2]-start
    rgb = rgb*(1.-foul*np.exp(-foot/.55))[:, None]*[1., .995, .975]
    cell = cell*Coarser.by
    size = np.where(z0 < (-1e3 if splashed is None else splashed), .5*cell, cell)[:, None]
    cells = np.maximum(np.rint(np.stack([x1-x0, z1-z0], 1)/size), 1).astype(int)
    for nx, nz in np.unique(cells, axis=0):
        ids = np.where((cells == [nx, nz]).all(1))[0]
        blocks(mesh, shape, x0[ids], x1[ids], z0[ids], z1[ids], nx, nz, rgb[ids], rng, bevel, kind, wear, not mesh.coarse)
    if isinstance(shape, Flat):
        fill(mesh, origin, along, out, length, high, start, openings, orders, top, tone)
    # The mortar is nearly flush and has gone from some joints.
    rows = []
    for a, b, low, up in bed_rows:
        cut = np.linspace(a, b, max(2, int((b-a)/max(cell*1.6, .22))+2))
        rows.append(np.stack([cut[:-1], cut[1:], np.full(len(cut)-1, low), np.full(len(cut)-1, up)], 1))
    r = np.concatenate(rows)
    k = len(r)
    s, z = r[:, [0, 1, 1, 0]], r[:, [2, 2, 3, 3]]
    deep = np.clip(-.0065-.0035*np.sin(s*7.3+z*3.1)-.004*np.sin(s*2.9-z*5.7), -.0125, -.0045)
    f = np.array([[0, 1, 2], [0, 2, 3]])
    if shape.turned:
        f = f[:, ::-1]
    p = shape.at(s, z, deep)
    n = np.broadcast_to(shape.axes(s)[1], p.shape)
    mesh.add(p, n, np.stack([s, z], -1), np.broadcast_to(kit.paint(mortar, rng, k, .07, .01)[:, None], p.shape),
             'lime_mortar', f[None]+np.arange(k)[:, None, None]*4, .95)


def blocks(mesh, shape, x0, x1, z0, z1, nx, nz, rgb, rng, bevel, kind, wear, rim=True):
    """Dressed stones with worn edges, each a grid of nx by nz facets. Those that
    are only seen from afar have no rim down to the joint."""
    k = len(x0)
    i, j = np.meshgrid(np.arange(nx+1), np.arange(nz+1), indexing='ij')
    b = np.minimum(bevel*rng.uniform(.6, 2.1, k), .3*np.minimum(x1-x0, z1-z0))[:, None, None]
    s = x0[:, None, None]+b+(x1-x0-2.*b[:, 0, 0])[:, None, None]*i/nx
    z = z0[:, None, None]+b+(z1-z0-2.*b[:, 0, 0])[:, None, None]*j/nz
    # what is chipped off the edges, most of it hardly to be seen
    lost = wear*np.minimum(rng.lognormal(-6.4, .8, s.shape)+.016*(rng.random(s.shape) < .035)
                           * rng.uniform(.4, 1.6, s.shape), .028)
    side = np.where(i == 0, 1., np.where(i == nx, -1., 0.)), np.where(j == 0, 1., np.where(j == nz, -1., 0.))
    # Corners go first, and one more than the other.
    lost = lost+wear*(side[0]*side[1] != 0.)*np.minimum(rng.lognormal(-5.1, .7, s.shape), .017)
    s, z = s+lost*side[0], z+lost*side[1]
    lean = rng.normal(0., .0035, (k, 3, 1, 1))
    d = lean[:, 0]+lean[:, 1]*(2.*i/nx-1.)+lean[:, 2]*(2.*j/nz-1.)+rng.normal(0., .0011, s.shape)
    d = np.maximum(d+.004, .0004)-.35*np.minimum(lost, .012)*((side[0] != 0.) | (side[1] != 0.))
    # No two were set equally deep, and the weather has eaten some of them back to the mortar.
    d = d+(wear*np.where(rng.random(k) < .13, 0., rng.uniform(.002, .0095, k)))[:, None, None]
    along, out = shape.axes(s)
    tilt = .16
    n = unit(out-tilt*(side[0][..., None]*along+side[1][..., None]*UP)+rng.normal(0., .012, s.shape+(3,)))
    # the rim, down in the joint
    ring = [(q, 0) for q in range(nx)]+[(nx, q) for q in range(nz)]
    ring += [(q, nz) for q in range(nx, 0, -1)]+[(0, q) for q in range(nz, 0, -1)]
    ring = np.array(ring)
    ri, rj = ring.T
    rs = x0[:, None]+(x1-x0)[:, None]*ri/nx
    rz = z0[:, None]+(z1-z0)[:, None]*rj/nz
    cs, cz = np.where(ri == 0, 1., np.where(ri == nx, -1., 0.)), np.where(rj == 0, 1., np.where(rj == nz, -1., 0.))
    ra, ro = shape.axes(rs)
    rn = unit(ro-.9*(cs[:, None]*ra+cz[:, None]*UP))
    p = np.concatenate([shape.at(s, z, d).reshape(k, -1, 3), shape.at(rs, rz, np.full(rs.shape, -.013))], 1)
    n = np.concatenate([n.reshape(k, -1, 3), np.broadcast_to(rn, rs.shape+(3,))], 1)
    turn = np.where(rng.random(k) < .22, -1., 1.)[:, None]
    shift = rng.uniform(0., 7., (k, 2))
    uv = np.stack([np.concatenate([s.reshape(k, -1), rs], 1)*turn+shift[:, :1],
                   np.concatenate([z.reshape(k, -1), rz], 1)+shift[:, 1:]], -1)
    m = nz+1
    i, j = np.meshgrid(np.arange(nx), np.arange(nz), indexing='ij')
    q = (i*m+j).ravel()
    faces = [np.stack([q, q+m, q+m+1], 1), np.stack([q, q+m+1, q+1], 1)]
    inner, outer = ri*m+rj, (nx+1)*m+np.arange(len(ring))
    faces += [np.stack([outer, np.roll(outer, -1), np.roll(inner, -1)], 1),
              np.stack([outer, np.roll(inner, -1), inner], 1)]
    if not rim:
        faces, own = faces[:2], (nx+1)*m
        p, n, uv = p[:, :own], n[:, :own], uv[:, :own]
    faces = np.concatenate(faces)
    if shape.turned:
        faces = faces[:, ::-1]
    colour = rgb[:, None]*np.exp(rng.normal(0., .03, p.shape[:2]+(1,)))
    colour[:, (nx+1)*m:] *= .86
    mesh.add(p, n, uv, colour, kind, faces[None]+np.arange(k)[:, None, None]*p.shape[1], .9)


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
             'limestone', f[None]+np.arange(k)[:, None, None]*4, .9)


def frame(mesh, origin, along, out, o, rng, tone=LIME, step=.27, orders=1, foot=.36):
    """The dressed stones round an opening, deep enough to be its reveal."""
    origin, along, out = np.asarray(origin, float), unit(along), unit(out)
    centres, halves, axes, taper = [], [], [], {}
    if o.sill > .3 and o.foot:
        centres.append(origin+along*o.at+UP*(o.sill-.5*foot)+out*(.02-.5*o.reveal))
        halves.append((o.half+o.ring, .5*o.reveal+.02, .5*foot))
        axes.append(np.stack([along, out, UP], 1))
    for order in range(orders):
        ring = o.ring/orders
        near = o.proud-order*.0 if order == 0 else o.proud-.11*order
        near = o.proud-.13*(orders-1-order)
        grow = ring*order
        depth = near+o.reveal
        # The inner stones reach in behind the outer ones.
        hidden = .03 if order+1 < orders else 0.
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
                c = np.array([(r-o.half)+(r+grow+.5*(ring+hidden))*away[0], (r+grow+.5*(ring+hidden))*away[1]])
                if s > 0.:
                    c[0], away = -c[0], np.array([-away[0], away[1]])
                radial = along*away[0]+UP*away[1]
                centres.append(origin+along*(o.at+c[0])+UP*(o.spring+c[1])+out*mid)
                middle = r+grow+.5*(ring+hidden)
                taper[len(halves)] = 1./middle
                halves.append((.5*(ring+hidden)-.002, .5*depth, middle*np.tan(.5*reach/count)-.0025))
                axes.append(np.stack([radial, out, np.cross(radial, out)], 1))
    k = len(centres)
    halves, axes = np.array(halves), np.array(axes)
    wedge = np.array([taper.get(i, 0.) for i in range(k)])
    if mesh.coarse:
        # the front of each stone and the side to the opening
        rgb, axes = quarried(tone, rng, k, .08), np.array(axes)
        inner = origin+along*o.at+UP*.5*(o.sill+o.spring)-np.array(centres)
        inner = np.where((inner*axes[:, :, 0]).sum(1) < 0., -1., 1.)
        sill = np.arange(k) < (o.sill > .3 and o.foot)
        shift = rng.uniform(0., 7., (k, 1, 2))
        kit.faces(mesh, centres, halves, rgb, axes, 1, 1., taper=wedge, shift=shift)
        kit.faces(mesh, centres, halves, rgb, axes, np.where(sill, 2, 0), np.where(sill, 1., inner), taper=wedge,
                  shift=shift)
        return
    kit.boxes(mesh, centres, halves, quarried(tone, rng, k, .08), rng, axes, .009, taper=wedge)
    # the mortar between them, a little behind the faces
    kit.boxes(mesh, centres, halves+np.array([-.006, -.006, .003]), MORTAR, np.random.default_rng(k),
              axes, .0005, taper=wedge)


def bars(mesh, origin, along, out, o, rng, tone=LIME, bar=.055, deep=0., fine=(26, 9)):
    """Mullions that branch into arcs of the arch."""
    origin, along, out = np.asarray(origin, float), unit(along), unit(out)

    def at(x, z, d):
        return origin+along*(o.at+np.asarray(x))[..., None]+UP*np.asarray(z)[..., None]+out*d

    n, soft = max(1, o.lights), 1.
    if mesh.coarse:
        fine, soft = (8, 4), 0.
    if o.lights:
        x = (np.arange(1, n)/n*2-1)*o.half
        if len(x):
            kit.beams(mesh, at(x, np.full(len(x), o.sill), deep),
                      at(x, np.full(len(x), o.spring), deep), bar*1.5, bar*2.4, tone, rng, up=out,
                      cuts=2, edge=.018*soft, wander=0., kind='limestone', caps=False)
        if o.rise is not None:
            r = o.rise*o.half
            for s in (-1., 1.):
                for start in np.append(x, []):
                    a = np.linspace(0., np.pi/2, fine[0])
                    px = start+s*(r-r*np.cos(a))
                    pz = o.spring+r*np.sin(a)
                    keep = abs(px) < o.width(pz)-.01
                    if keep.sum() > 1:
                        q = at(px[keep], pz[keep], deep)
                        kit.beams(mesh, q[:-1], q[1:], bar*1.3, bar*2.2, tone, rng, up=out, cuts=1,
                                  edge=.016*soft, wander=0., kind='limestone', caps=False)
            w = o.half/n
            for i in range(n):
                c = (2*i+1-n)*w
                for s in (-1., 1.):
                    a = np.linspace(0., np.arccos(.25), fine[1])
                    px = c+s*(-w+1.333*w*(1-np.cos(a)))
                    pz = o.spring+1.333*w*np.sin(a)
                    q = at(px, pz, deep)
                    kit.beams(mesh, q[:-1], q[1:], bar*.9, bar*1.8, tone, rng, up=out, cuts=1,
                              edge=.014*soft, wander=0., kind='limestone', caps=False)


def tracery(mesh, origin, along, out, o, rng, tone=LIME, quarry=.14, glass=GLASS, bar=.055):
    """The bars of a window, and leaded quarries between them."""
    origin, along, out = np.asarray(origin, float), unit(along), unit(out)
    deep = -.6*o.reveal
    top = o.top

    def at(x, z, d):
        return origin+along*(o.at+np.asarray(x))[..., None]+UP*np.asarray(z)[..., None]+out*d

    bars(mesh, origin, along, out, o, rng, tone, bar, deep)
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


def pierced(mesh, origin, along, out, length, high, rng, openings, orders=1, quarry=.14, **more):
    """A wall with its openings framed and glazed."""
    wall(mesh, origin, along, out, length, high, rng, openings, orders=orders, **more)
    tone = more.get('tone', LIME)
    foot = (max(more['course']) if len(more.get('course', ())) == 2 else .36)+.02
    for o in openings:
        if o.ring >= .05:
            frame(mesh, origin, along, out, o, rng, tone*1.04, orders=orders, foot=foot)
        if o.kind == 'glass':
            tracery(mesh, origin, along, out, o, rng, tone, quarry)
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


def worn(mesh, centre, half, axes, rgb, rng, soft=.022, fine=(5, 4, 3), kind='limestone'):
    """Single stones that lie open to the weather: every arris rounded, and more at one
    corner than at the next, the faces no plane, and here and there a piece gone. axes holds
    the three ways of each stone, the last one up. Its underside is not there."""
    centre = np.atleast_2d(np.asarray(centre, float))
    k = len(centre)
    half = np.broadcast_to(np.asarray(half, float), (k, 3))
    axes = np.broadcast_to(np.asarray(axes, float), (k, 3, 3))
    rgb = np.broadcast_to(np.asarray(rgb, float), (k, 3))
    # Closer together towards the edges, where the stone turns.
    line = [np.concatenate([[-1., -.93], np.linspace(-.74, .74, max(1, n-3)), [.93, 1.]]) if n > 3 else np.linspace(-1., 1., n+1) for n in fine]
    grids, faces, count = [], [], 0
    for axis, sign in ((2, 1.), (0, 1.), (0, -1.), (1, 1.), (1, -1.)):
        u, v = [w for w in range(3) if w != axis]
        a, b = np.meshgrid(line[u], line[v], indexing='ij')
        q = np.empty((a.size, 3))
        q[:, axis], q[:, u], q[:, v] = sign, a.ravel(), b.ravel()
        n, m = a.shape
        i, j = (w.ravel() for w in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
        w = i*m+j
        f = np.concatenate([np.stack([w, w+m, w+m+1], 1), np.stack([w, w+m+1, w+1], 1)])
        if sign*(-1. if axis == 1 else 1.) < 0.:
            f = f[:, ::-1]
        grids.append((q, u, v))
        faces.append(f+count)
        count += len(q)
    box, faces = np.concatenate([q for q, _, _ in grids]), np.concatenate(faces)
    for c, h, ax, tone in zip(centre, half, axes, rgb):
        turn = rng.uniform(0., 60., 3)
        p = box*h
        r = np.minimum(soft*np.exp(1.5*(noise(p+turn, .22, 41)-.5)+.9*(noise(p+turn, .06, 42)-.5)), .8*h.min())[:, None]
        inner = np.clip(p, -(h-r), h-r)
        way = p-inner
        far = np.linalg.norm(way, axis=1, keepdims=True)
        out = np.where(far > 1e-9, way/np.maximum(far, 1e-9), box)
        p = inner+out*np.minimum(far, r)
        lost = .011*(noise(p+turn, .19, 43)-.5)+.005*(noise(p+turn, .055, 44)-.5)-.030*np.clip((noise(p+turn, .12, 45)-.74)/.12, 0., 1.)
        p = p+out*lost[:, None]
        n = unit(out+rng.normal(0., .05, out.shape))
        uv = np.concatenate([p[s:s+len(q)][:, [u, v]] for (q, u, v), s in zip(grids, np.cumsum([0]+[len(g[0]) for g in grids[:-1]]))])
        own = tone*np.exp(.35*(noise(p+turn, .16, 46)-.5))[:, None]
        mesh.add(c+p@ax, n@ax, uv+turn[:2], own, kind, faces, .92)


def coping(mesh, a, b, wide, high, rng, tone=LIME, step=.7, drip=.6):
    """A line of stones along the head of a wall. drip is how much dirt the
    water takes from it down the wall."""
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
    at, own = a+mid[:, None]*d+up*.5*high+up*rng.normal(0., .003, (count, 1)), quarried(tone, rng, count, .12)
    if Coarser.by > 1.2 or min(a[2], b[2]) > SEEN:                       # nobody comes near those
        kit.boxes(mesh, at, half, own, rng, np.stack([d, side, up], 1), .02)
    else:
        half[:, 1] += rng.normal(0., .007, count)
        worn(mesh, at+up*rng.normal(0., .004, (count, 1)), half, np.stack([d, side, up]), own, rng)
    mesh.ledges.append((a, b, .5*wide+.1, drip))


def battlement(mesh, a, b, rng, out, base, tone=LIME, thick=.34, breast=.95, merlon=.75, wide=1.25,
               gap=.72, **more):
    """A parapet from a to b with merlons and embrasures. base is its foot."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    length = np.linalg.norm(b-a)
    if length < .2:
        return
    d = np.append((b-a)/length, 0.)
    out = unit(np.append(np.asarray(out, float)[:2], 0.))
    a3, b3 = np.append(a, base), np.append(b, base)
    wall(mesh, a3, d, out, length, breast, rng, tone=tone, **more)
    wall(mesh, b3-out*thick, -d, -out, length, breast, rng, tone=tone, **more)
    count = max(1, int(round((length+gap)/(wide+gap))))
    pitch = (length+gap)/count
    size = pitch-gap
    level = base+breast
    for i in range(count):
        s = i*pitch
        lo, hi = np.append(a, level)+d*s, np.append(a, level)+d*(s+size)
        wall(mesh, lo, d, out, size, merlon, rng, tone=tone, **more)
        wall(mesh, hi-out*thick, -d, -out, size, merlon, rng, tone=tone, **more)
        for q, n in ((lo-out*thick, -d), (hi, d)):
            wall(mesh, q, np.cross(UP, n), n, thick, merlon, rng, tone=tone, **more)
        mid = -out*.5*thick
        coping(mesh, lo+mid+UP*merlon-d*.03, hi+mid+UP*merlon+d*.03, thick+.1, .12, rng, tone)
        if i+1 < count:
            coping(mesh, hi+mid, hi+mid+d*gap, thick+.06, .09, rng, tone, drip=1.)
