"""Levels, walkable ground and what covers it."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.interpolate import RBFInterpolator, RegularGridInterpolator

import kit
import plan
import town
from weather import noise, smooth

# colours of the earth: dry and trodden, damp, and of what grows on it
DRY, DAMP = np.array([.196, .150, .102]), np.array([.098, .073, .049])
# The turf of Wharram Percy is .105, .105, .029 in the mean, and this is the same.
GRASS, SPENT = np.array([.086, .102, .025]), np.array([.146, .124, .042])

LOWER, UPPER = np.array([-300., -412.]), np.array([104., 120.])
STEP = .125                      # metres to a cell of the walkable map
BANK = np.array([[-15., 0.], [-12.5, .1], [-4., 4.1], [-.5, 4.3], [-.1, 3.5], [1.1, 3.45], [3.2, 3.15], [10.5, -2.9],
                 [14.5, -3.1], [20.5, -.2], [23., 0.]])


def beside(lines, x, y, reach=3.):
    """Metres to the nearest of some lines, and metres along it."""
    p = np.stack([np.ravel(x), np.ravel(y)], 1).astype(float)
    best, run = np.full(len(p), 1e3), np.zeros(len(p))
    order = np.argsort(p[:, 0], kind='stable')
    row = p[order, 0]
    start = 0.
    for line in lines:
        line = np.asarray(line, float)
        for a, b in zip(line[:-1], line[1:]):
            lo, hi = np.searchsorted(row, [min(a[0], b[0])-reach, max(a[0], b[0])+reach])
            ids = order[lo:hi]
            d = b-a
            long = np.hypot(*d)
            t = np.clip((p[ids]-a)@d/(long*long), 0., 1.)
            far = np.hypot(*(p[ids]-a-t[:, None]*d).T)
            new = far < best[ids]
            best[ids[new]], run[ids[new]] = far[new], start+t[new]*long
            start += long
        start += 31.7
    return best.reshape(np.shape(x)), run.reshape(np.shape(x))


def runnels(whole):
    """The wider end of Goodramgate drains on both hands until it narrows
    below the bend. Elsewhere the width belongs to the street plan."""
    main, *rest = plan.streets()
    broad = main[main[:, 1] >= -76.]
    off = plan.across(broad)*np.interp(broad[:, 1], [broad[-1, 1], -61., -50., -20.], [0., 2., 2.18, 3.])[:, None]
    lines = [broad+off, broad-off, main[len(broad)-1:], *rest]
    if whole:
        for _, kind, width, line in town.STREETS:
            if kind in ('main', 'street', 'lane'):
                lines.extend(town.sides(line, width-3.6) if width >= 8. else [np.array(line, float)])
    return lines


def lanes(whole):
    lines = plan.streets()
    return [lines[i] for i in (2, 9, 10, 11)]+([line for _, kind, _, line in town.STREETS if kind == 'lane'] if whole else [])


def kept(x, y):
    """The passages of the bars are swept."""
    p = np.column_stack([x, y])
    clear = np.zeros(len(p), bool)
    for at, way in [((0., 0.), plan.OUT), *town.BARS.values()]:
        d = kit.unit(way)
        clear |= (abs((p-at)@d-4.) < 15.) & (abs((p-at)@[-d[1], d[0]]) < 4.5)
    return clear


def drawn(polygons, value=1, image=None, lower=LOWER, upper=UPPER, step=STEP):
    """Fill polygons on a map of so many metres to a cell."""
    shape = tuple(int(q) for q in (upper-lower)/step)
    image = image or Image.new('L', shape)
    d = ImageDraw.Draw(image)
    for q in polygons:
        d.polygon([((x-lower[0])/step-.5, (y-lower[1])/step-.5) for x, y in q], fill=value)
    return image


def rectangle(at, along, half):
    """Corners of a turned rectangle."""
    a = np.asarray(along, float)[:2]
    a = a/np.hypot(*a)
    b = np.array([-a[1], a[0]])
    c = np.asarray(at, float)[:2]
    return [tuple(c+a*s*half[0]+b*t*half[1]) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def opened(boxes, spots, half=.25):
    """The same solid boxes with a free square round each of these spots. The
    houses are solid, but whoever sells in one needs room for his feet."""
    boxes = np.asarray(boxes, float)
    for spot in np.asarray(spots, float).reshape(-1, 2):
        lo, hi = spot-half, spot+half
        cut = ((boxes[:, :2] < hi) & (boxes[:, 2:] > lo)).all(1)
        parts = []
        for x0, y0, x1, y1 in boxes[cut]:
            a, b = max(x0, lo[0]), min(x1, hi[0])
            parts += [(x0, y0, a, y1), (b, y0, x1, y1), (a, y0, b, min(y1, lo[1])), (a, max(y0, hi[1]), b, y1)]
        parts = np.array(parts, float).reshape(-1, 4)
        # Three decimals are written, so no sliver may round to nothing.
        parts = parts[(parts[:, 2:]-parts[:, :2] > .002).all(1)]
        boxes = np.concatenate([boxes[~cut], parts])
    return boxes


class Ground:
    # the walkable map: its corners and the metres to a cell
    lower, upper, step = LOWER, UPPER, STEP
    # how far the rim of a sheet of 1.6 m dips, and the hem that hangs down from
    # one, in parts of its step
    RIM = HEM = 0.

    def __init__(self, rng):
        self.rng = rng
        self.lie()
        self.tread(plan.free())

    def lie(self):
        """The levels of the land."""
        level = np.array(plan.LEVELS, float)
        base = RBFInterpolator(level[:, :2]/100., level[:, 2], smoothing=.002, kernel='thin_plate_spline')
        self.gx, self.gy = np.arange(-460., 221., 8.), np.arange(-540., 261., 8.)
        x, y = np.meshgrid(self.gx, self.gy, indexing='ij')
        z = base(np.stack([x.ravel(), y.ravel()], 1)/100.).reshape(x.shape)
        self.base = RegularGridInterpolator((self.gx, self.gy), np.clip(z, -3., 3.), bounds_error=False,
                                            fill_value=None, method='linear')

    def drawn(self, polygons, value=1, image=None):
        return drawn(polygons, value, image, self.lower, self.upper, self.step)

    def tread(self, free):
        """The ground on which one walks."""
        STEP = self.step
        self.open = np.asarray(self.drawn(free)).T > 0
        yard = np.asarray(self.drawn([plan.TRINITY_YARD])).T > 0
        self.yard = yard
        away = ndimage.distance_transform_edt(self.open)*STEP
        fall = -.036*np.minimum(away, 2.9)
        fall[yard] = 0.
        lift = ndimage.gaussian_filter(yard.astype('f4'), 1.3/STEP)
        self.dip = ndimage.gaussian_filter(fall, .35/STEP)+.42*smooth(lift*1.15)
        self.near = ndimage.distance_transform_edt(~self.open)*STEP
        self.street = self.open & ~yard
        self.rim = away
        self.wear(away)

    def middles(self):
        return plan.streets()

    def tracks(self):
        return plan.tracks()

    def wear(self, away):
        """What feet, wheels and water have made of the streets. away is the
        distance to the nearest wall inside the open ground."""
        LOWER, STEP = self.lower, self.step
        i, j = np.where(self.street)
        x, y = LOWER[0]+(i+.5)*STEP, LOWER[1]+(j+.5)*STEP
        p, a = np.stack([x, y, 0.*x], 1), away[i, j]
        _, side = self.wall_side(x, y)
        road = smooth((side-20.)/5.)
        u = (np.stack([x, y], 1)-plan.FIELD)@np.array([plan.FIELD_U, plan.FIELD_V]).T
        square = smooth((np.minimum(u[:, 0]+24., 28.-u[:, 0]))/2.5)*smooth((np.minimum(u[:, 1]+7., 34.-u[:, 1]))/2.5)
        whole = hasattr(self, 'whole')
        self.runnels = runnels(whole)
        gap, _ = beside(self.runnels, x, y, 5.)
        lane = beside(lanes(whole), x, y, 4.)[0] < 3.4
        slow, mid, fine = noise(p, 4.6, 21), noise(p, 1.25, 22), noise(p, .38, 23)
        far, _ = beside(self.tracks(), x+.46*(noise(p, 7., 24)-.5), y+.46*(noise(p, 7., 25)-.5))
        # Feet pass between the wheels and the doors.
        rut = np.exp(-((far-.73)/max(.16, .83*STEP))**2)*(.45+.55*mid)*smooth((a-.35)/.5)
        walk = np.exp(-((a-1.08-.42*slow)/.39)**2)
        churned = np.exp(-(far/1.25)**2)
        clear = kept(x, y)
        holes = smooth((.52*mid+.28*fine+.20*slow-.64)/.15)
        mud = .095+.48*(slow-.5)+.37*(mid-.5)+.27*(fine-.5)+.48*holes
        mud += .53*np.exp(-a/.4)+.08*churned+.69*rut-.06*walk
        mud += .24*np.exp(-((x+121.)**2+(y+270.)**2)/7.**2)-.21*clear
        bands = np.maximum(smooth((1.6-abs(u[:, 1]-13.))/.8), smooth((1.3-abs(u[:, 0]-23.8))/.8))
        mud += square*(.20-.38*bands)+road*1.6+self.soiled(x, y)
        # Some stretches of the lesser ways have never been pitched.
        mud += lane*(.12+.87*smooth((noise(p, 9., 27)-.42)/.2))
        fall = smooth((a-.52)/.75)*(1.-road)*(1.-square)
        gutter = (1.-smooth((gap-.085)/(.15+.24*STEP)))*fall
        wet = np.exp(-(gap/.46)**2)*fall
        mud = np.clip(mud+.46*wet, 0., 1.)
        self.mud = np.zeros(self.open.shape, 'f4')
        self.mud[i, j] = mud
        self.damp = np.zeros_like(self.mud)
        self.damp[i, j] = np.clip(.12+.94*wet+1.11*rut+.53*np.exp(-a/.36)+.37*holes+.37*(slow-.5), 0., 1.)
        # A centimetre to a count. The sheets and the stones need to know
        # where to make room for the dressed sides of the gutter.
        self.gap = np.full(self.open.shape, 255, 'u1')
        self.gap[i, j] = np.minimum(255., 100.*gap+255.*(1.-fall))
        level = -.057*rut*(.77+.44*mud+.32*road)-.018*walk-.022*holes
        level += .024*(mid-.5)*mud+.014*(fine-.5)
        level += (.012+.039*smooth(mid*1.6-.4))*np.exp(-(a/(.10+.16*slow))**2)*(1.-road)
        # Crown the road between two channels. At the lip the two sides
        # meet the same grade regardless of wheel marks or a side turning.
        old = self.dip[i, j]
        grade = -.105+.018*np.minimum(gap, 3.8)
        bed = old+(grade-old)*fall*smooth((5.-gap)/2.)
        self.dip[i, j] = bed+level*(1.-fall*smooth((.61-gap)/.32))-.086*gutter
        self.crown = np.zeros_like(self.mud)
        self.crown[i, j] = (.014-.026*smooth((mud-.16)/.66)-.005*rut)*(1.-wet)

    def look(self, name, x, y):
        """One of the maps, read between its cells."""
        grid = getattr(self, name)
        i, j = (np.asarray(x)-self.lower[0])/self.step-.5, (np.asarray(y)-self.lower[1])/self.step-.5
        return ndimage.map_coordinates(grid, [np.ravel(i), np.ravel(j)], order=1, mode='nearest').reshape(np.shape(x))

    def at(self, name, x, y):
        """One of the maps at the cell where a point lies."""
        return getattr(self, name)[self.cell(x, y)]

    def soiled(self, x, y):
        """How much more earth lies on some streets than on others."""
        return 0.

    def cell(self, x, y):
        i = np.clip(((np.asarray(x)-self.lower[0])/self.step).astype(int), 0, self.open.shape[0]-1)
        j = np.clip(((np.asarray(y)-self.lower[1])/self.step).astype(int), 0, self.open.shape[1]-1)
        return i, j

    def away(self, x, y):
        """Metres to the nearest walkable cell."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        near = self.near[self.cell(x, y)]
        (a, b), (c, d) = self.lower, self.upper
        out = np.maximum(np.maximum(a-x, x-c), np.maximum(b-y, y-d))
        return near+np.maximum(out, 0.)

    def wall_side(self, x, y):
        """Metres along the city wall from the bar and out of the city."""
        p = np.stack([np.asarray(x, float), np.asarray(y, float)], -1)
        best = np.full(p.shape[:-1], 1e9)
        side = np.zeros_like(best)
        run = np.zeros_like(best)
        line = plan.WALL_NW+plan.WALL_SE
        far = [tuple(np.array(line[0])+(np.array(line[0])-np.array(line[1]))*4.)]+line+[
            tuple(np.array(line[-1])+(np.array(line[-1])-np.array(line[-2]))*4.)]
        s = 0.
        offset = None
        for a, b in zip(far[:-1], far[1:]):
            a, b = np.array(a), np.array(b)
            long = np.linalg.norm(b-a)
            d = (b-a)/long
            n = np.array([-d[1], d[0]])
            t = np.clip((p-a)@d, 0., long)
            gap = np.linalg.norm(p-a-t[..., None]*d, axis=-1)
            new = gap < best
            best = np.where(new, gap, best)
            side = np.where(new, np.sign((p-a)@n)*gap, side)
            run = np.where(new, s+t, run)
            if np.allclose(a, plan.WALL_NW[-1]):
                offset = s+.5*long
            s += long
        return run-offset, side

    def fields(self, x, y):
        """The land without its streets and banks, and with the low ridge behind
        which the road comes from the wood."""
        z = self.base(np.stack([x, y], 1))
        d = np.hypot(np.maximum(abs(x)-300., 0.), np.maximum(abs(y+100.)-350., 0.))
        z = z*np.exp(-(d/600.)**2)
        (east, north), way, high, wide, long = plan.RIDGE
        along = np.hypot(*way)
        u = ((x-east)*way[1]-(y-north)*way[0])/along
        v = ((x-east)*way[0]+(y-north)*way[1])/along
        return z+high*np.exp(-(u/wide)**2-(v/long)**2)

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        shape = x.shape
        x, y = x.ravel(), y.ravel()
        z = self.fields(x, y)
        inside = (x > LOWER[0]) & (x < UPPER[0]-STEP) & (y > LOWER[1]) & (y < UPPER[1]-STEP)
        u = (x[inside]-LOWER[0])/STEP-.5
        v = (y[inside]-LOWER[1])/STEP-.5
        z[inside] += ndimage.map_coordinates(self.dip, [u, v], order=1, mode='nearest')
        run, side = self.wall_side(x, y)
        bank = np.interp(side, BANK[:, 0], BANK[:, 1])
        p = np.stack([x, y], 1)
        across, out = abs(p@plan.ALONG), p@plan.OUT
        within = np.where(across > 5.2+.55*np.maximum(-out-4.5, 0.), np.clip((across-5.2)/5.5, .2, 1.), 0.)
        beyond = np.where(out < 17.6, np.clip((across-3.5)/.4, 0., 1.), smooth((across-3.6)/2.2))
        z += bank*np.where(side < 0., within, beyond)
        return z.reshape(shape)

    def slope(self, x, y, e=.45):
        return ((self.height(np.asarray(x)+e, y)-self.height(np.asarray(x)-e, y))/(2*e),
                (self.height(x, np.asarray(y)+e)-self.height(x, np.asarray(y)-e))/(2*e))

    def bare(self, x, y):
        """Where grass is worn away, from none to all."""
        p = np.stack([np.ravel(x), np.ravel(y), 0.*np.ravel(x)], 1)
        far, _ = beside([[plan.bar(*q) for q in line] for line in plan.PATHS], x, y)
        bumps = (noise(p, .5, 31)*.6+noise(p, .14, 32)*.4).reshape(np.shape(x))
        patch = noise(p, 3.4, 33).reshape(np.shape(x))
        path = smooth((.62-far+.5*(bumps-.5))/.36)
        return np.clip(np.maximum(.95*path, smooth((patch*.55+bumps*.6-.735)/.17)*.75), 0., 1.)

    def colour(self, x, y):
        """The tone of the ground and how much grass grows there."""
        near = self.away(x, y)
        _, side = self.wall_side(x, y)
        p = np.stack([x, y, 0.*x], 1)
        slow, mid = noise(p, 5.2, 41), noise(p, .8, 42)
        damp = np.where(near < .2, self.look('damp', x, y), .3)
        soil = DRY+(DAMP-DRY)*np.clip(damp+.5*(slow-.5)+.35*(mid-.5), 0., 1.)[:, None]
        spent = np.clip(.38+.9*(slow-.5)+.8*(mid-.5), 0., 1.)[:, None]
        grass = GRASS+(SPENT-GRASS)*spent
        yard, street, rim = self.under(x, y)
        # Earth rammed between stones, darker still where water collects.
        stain = np.clip(.18+.61*damp+.16*(mid-.5), 0., .86)*street*(side < 19.)
        soil += stain[:, None]*(np.array([.037, .020, .010])-soil)
        green = (side > -13.) & (near > .02)
        cover = np.where(green | yard, 1., np.where(near > 6., self.wild(x, y), 0.))
        # The edge of what is trodden is nowhere sharp.
        edge = smooth((near-.05-1.0*mid*slow*2.)/.75)
        cover = np.where(yard, .95-.5*smooth((mid-.62)/.15), cover*edge)
        cover = cover*(1.-self.bare(x, y)*(abs(side) < 45.))
        verge = street & (side > 19.)
        if verge.any():
            cover[verge] = .9*smooth((.9*mid[verge]+.5-rim[verge])/.5)
        cover = self.grown(p, cover, near)
        far = (side > 40.) & (near > 5.) | self.outer(x, y)
        grass = np.where(far[:, None], self.crops(x, y), grass)
        return soil*(1.-cover[:, None])+grass*cover[:, None], np.where(far, np.maximum(cover, .8), cover)

    def wild(self, x, y):
        """Gardens and grass in the yards that are only seen from above."""
        return np.sin(x/6.1+np.sin(y/9.)*1.7)+np.sin(y/7.3+np.sin(x/11.)*1.4) > .1

    def crops(self, x, y):
        """The colour of the fields outside."""
        band = np.floor((x*.83-y*.56)/70.)+np.floor((x*.5+y*.86)/160.)*3.
        tone = np.stack([np.sin(band*1.7), np.sin(band*2.9), np.sin(band*4.1)], -1)*.18+1.
        return np.array([.135, .118, .055])*tone

    def grown(self, p, cover, near):
        """How much grass grows there after all."""
        return cover

    def walled(self, x, y):
        """Where a wall holds the paving over lower ground."""
        return np.zeros(np.shape(x), bool)

    def under(self, x, y):
        """Whether a churchyard or a street lies there, and how far the edge of
        the street is."""
        i, j = self.cell(x, y)
        inside = (x > self.lower[0]) & (x < self.upper[0]) & (y > self.lower[1]) & (y < self.upper[1])
        return self.yard[i, j] & inside, self.street[i, j] & inside, self.look('rim', x, y)

    def outer(self, x, y):
        """Where only the coarsest sheet lies."""
        return (x < -460.) | (x > 220.) | (y < -540.) | (y > 260.)

    def levels(self):
        """The sheets of the earth: from where to where, how fine, what part of
        that, and how far each lies under the one before."""
        return [(LOWER[0], UPPER[0], LOWER[1], UPPER[1], .125, lambda x, y: self.away(x, y) < .95, 0.),
                (LOWER[0], UPPER[0], LOWER[1], UPPER[1], .25, lambda x, y: (self.away(x, y) >= .62) &
                 (self.away(x, y) < 2.6), .012),
                (-110., 112., -126., 122., .5, lambda x, y: (self.away(x, y) >= 2.05) &
                 ((abs(self.wall_side(x, y)[1]) < 27.) | (self.away(x, y) < 9.) &
                  (self.wall_side(x, y)[1] > 0.)), .03),
                (-460., 220., -540., 260., 4., lambda x, y: (self.away(x, y) >= -1.) &
                 ((abs(self.wall_side(x, y)[1]) > 22.) | (x < -106.) | (x > 108.)), .06),
                (-1404., 1156., -1484., 1204., 16., lambda x, y: (x < -460.) | (x > 212.) | (y < -540.) |
                 (y > 260.), .2)]

    def mesh(self, less=None):
        """The earth itself, fine where a man walks and coarse beyond. less says
        where another sheet of it lies."""
        mesh = kit.Mesh()
        rng = self.rng
        for x0, x1, y0, y1, step, keep, drop in self.levels():
            nx, ny = int(round((x1-x0)/step))+1, int(round((y1-y0)/step))+1
            xs, ys = x0+np.arange(nx)*step, y0+np.arange(ny)*step
            cx, cy = np.meshgrid(xs[:-1]+.5*step, ys[:-1]+.5*step, indexing='ij')
            on = keep(cx, cy)
            if less is not None:
                on = on & ~less(cx, cy)
            i, j = np.where(on)
            corner = np.concatenate([i*ny+j, (i+1)*ny+j, (i+1)*ny+j+1, i*ny+j+1])
            ids, back = np.unique(corner, return_inverse=True)
            x, y = xs[ids//ny], ys[ids % ny]
            z = self.height(x, y)
            # Neither sheet may come through the banks of a runnel, which
            # are a piece of their own as far as .84 m, see mire.py.
            if step <= .5:
                gap = self.look('gap', x, y)*.01
                cut = smooth((.54+.30*step-gap)/(.10+.12*step))
                z -= cut*(.07+.10*step)
            e = max(.125, .5*step)
            dx, dy = self.slope(x, y, e)
            if step < .5:
                z = z+rng.normal(0., .0022, len(z))
                dx, dy = dx+rng.normal(0., .02, len(z)), dy+rng.normal(0., .02, len(z))
            near = self.away(x, y)
            # The rim of each sheet dips under, so that no gap opens to the next.
            rim = np.bincount(back, minlength=len(ids)) < 4
            fall = drop(x, y) if callable(drop) else drop
            z = z-fall*(1. if step < 4. else 1.+(near < 6.)*4.)-rim*{.125: .03, .25: .05, .5: .11, 1.6: self.RIM}.get(step, 0.)
            n = kit.unit(np.stack([-dx, -dy, np.ones_like(dx)], 1))
            tone, cover = self.colour(x, y)
            tone = tone*np.exp(rng.normal(0., .04, (len(x), 1)))
            a, b, c, d = back.reshape(4, -1)
            f = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
            mesh.add(np.stack([x, y, z], 1), n, np.stack([x, y], 1), tone, 'ground', f, .8+.2*cover, cover)
            if self.HEM and .125 < step < 16.:
                # A hem hangs down from its edge, for where the next sheet lies deeper.
                side = np.concatenate([np.stack(q, 1) for q in ((a, b), (b, c), (c, d), (d, a))])
                key = side[:, 0]*len(ids)+side[:, 1]
                lone = side[~np.isin(key, side[:, 1]*len(ids)+side[:, 0])]
                k, t = np.unique(lone, return_inverse=True)
                t, m = t.reshape(-1, 2), len(k)
                p = np.stack([x[k], y[k], z[k]], 1)
                some = lambda v: np.concatenate([v[k], v[k]])
                mesh.add(np.concatenate([p, p-[0., 0., self.HEM*step]]), some(n), np.concatenate([p[:, :2], p[:, :2]+.7*self.HEM*step]),
                         some(tone), 'ground', np.concatenate([np.stack([t[:, 0], t[:, 0]+m, t[:, 1]+m], 1),
                                                               np.stack([t[:, 0], t[:, 1]+m, t[:, 1]], 1)]), some(.8+.2*cover), some(cover))
        self.horizon(mesh)
        return mesh

    def horizon(self, mesh):
        """The country beyond."""
        angle = np.linspace(0., 2*np.pi, 97)
        ring = np.array([330., 420., 560., 800., 1200., 1900., 3000., 5200.])
        a, r = np.meshgrid(angle, ring, indexing='ij')
        x, y = -120.+r*np.cos(a), -140.+r*np.sin(a)
        z = np.where(r > 1000., -2.4, -12.)+0.*x+9.*smooth((r-1500.)/3000.)
        n = np.broadcast_to([0., 0., 1.], x.shape+(3,))
        i, j = np.meshgrid(np.arange(96), np.arange(len(ring)-1), indexing='ij')
        q = (i*len(ring)+j).ravel()
        m = len(ring)
        f = np.concatenate([np.stack([q, q+1, q+m+1], 1), np.stack([q, q+m+1, q+m], 1)])
        mesh.add(np.stack([x, y, z], -1), n, np.stack([x, y], -1),
                 np.broadcast_to([.105, .100, .050], x.shape+(3,)), 'ground', f, 1., 1.)

    def barriers(self, taken, rooms=(), limit=16384, less=None):
        """Everything that is not open ground or the floor of a room, as upright
        boxes. less is where another map says it."""
        LOWER, STEP = self.lower, self.step
        image = Image.fromarray(np.where(self.open, 1, 0).astype('u1').T)
        image = self.drawn(rooms, 1, image)
        image = self.drawn(taken, 0, image)
        shut = np.asarray(image).T == 0
        self.clear = ~shut
        if less is not None:
            shut = shut & ~less
        shape = shut.shape
        done = []
        live = {}
        for j in range(shape[1]):
            row = shut[:, j]
            edge = np.flatnonzero(np.diff(np.concatenate([[0], row.view('i1'), [0]])))
            runs = set(zip(edge[::2], edge[1::2]))
            for key in list(live):
                if key not in runs:
                    done.append((*key, live.pop(key), j))
            for key in runs:
                live.setdefault(key, j)
        done += [(*key, start, shape[1]) for key, start in live.items()]
        r = np.array(done, float)
        print('barriers', len(r))
        assert len(r) <= limit
        out = np.stack([r[:, 0]*STEP+LOWER[0], r[:, 2]*STEP+LOWER[1], r[:, 1]*STEP+LOWER[0],
                        r[:, 3]*STEP+LOWER[1]], 1)
        return out
