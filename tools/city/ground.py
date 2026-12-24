"""Levels, walkable ground and what covers it."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.interpolate import RBFInterpolator, RegularGridInterpolator

import kit
import plan
from street import MUD

LOWER, UPPER = np.array([-300., -412.]), np.array([72., 92.])
STEP = .125                      # metres to a cell of the walkable map
BANK = np.array([[-15., 0.], [-12.5, .1], [-4., 4.1], [-.5, 4.3], [-.1, 3.5], [1.1, 3.45], [3.2, 3.15], [10.5, -2.9],
                 [14.5, -3.1], [20.5, -.2], [23., 0.]])


def smooth(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


def drawn(polygons, value=1, image=None):
    """Fill polygons on the walkable map, four times as fine as its cells."""
    shape = tuple(int(q) for q in (UPPER-LOWER)/STEP)
    image = image or Image.new('L', shape)
    d = ImageDraw.Draw(image)
    for q in polygons:
        d.polygon([((x-LOWER[0])/STEP-.5, (y-LOWER[1])/STEP-.5) for x, y in q], fill=value)
    return image


def rectangle(at, along, half):
    """Corners of a turned rectangle."""
    a = np.asarray(along, float)[:2]
    a = a/np.hypot(*a)
    b = np.array([-a[1], a[0]])
    c = np.asarray(at, float)[:2]
    return [tuple(c+a*s*half[0]+b*t*half[1]) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


class Ground:
    def __init__(self, rng):
        self.rng = rng
        level = np.array(plan.LEVELS, float)
        base = RBFInterpolator(level[:, :2]/100., level[:, 2], smoothing=.002, kernel='thin_plate_spline')
        self.gx, self.gy = np.arange(-460., 221., 8.), np.arange(-540., 261., 8.)
        x, y = np.meshgrid(self.gx, self.gy, indexing='ij')
        z = base(np.stack([x.ravel(), y.ravel()], 1)/100.).reshape(x.shape)
        self.base = RegularGridInterpolator((self.gx, self.gy), np.clip(z, -3., 3.), bounds_error=False,
                                            fill_value=None, method='linear')
        self.open = np.asarray(drawn(plan.free())).T > 0
        yard = np.asarray(drawn([plan.TRINITY_YARD])).T > 0
        self.yard = yard
        away = ndimage.distance_transform_edt(self.open)*STEP
        fall = -.036*np.minimum(away, 2.9)
        fall[yard] = 0.
        lift = ndimage.gaussian_filter(yard.astype('f4'), 1.3/STEP)
        self.dip = ndimage.gaussian_filter(fall, .35/STEP)+.42*smooth(lift*1.15)
        self.near = ndimage.distance_transform_edt(~self.open)*STEP

    def cell(self, x, y):
        i = np.clip(((np.asarray(x)-LOWER[0])/STEP).astype(int), 0, self.open.shape[0]-1)
        j = np.clip(((np.asarray(y)-LOWER[1])/STEP).astype(int), 0, self.open.shape[1]-1)
        return i, j

    def away(self, x, y):
        """Metres to the nearest walkable cell."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        near = self.near[self.cell(x, y)]
        out = np.maximum(np.maximum(LOWER[0]-x, x-UPPER[0]), np.maximum(LOWER[1]-y, y-UPPER[1]))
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

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        shape = x.shape
        x, y = x.ravel(), y.ravel()
        z = self.base(np.stack([x, y], 1))
        d = np.hypot(np.maximum(abs(x)-300., 0.), np.maximum(abs(y+100.)-350., 0.))
        z = z*np.exp(-(d/600.)**2)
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

    def colour(self, x, y):
        """Trodden mud in the streets, thin grass on banks and yards."""
        near = self.away(x, y)
        _, side = self.wall_side(x, y)
        mud = MUD*1.05*(1.+.16*np.sin(x*.61+1.3*np.sin(y*.43))*np.sin(y*.52+np.sin(x*.37)))[..., None]
        yard = np.array([.105, .085, .055])
        grass = np.array([.098, .108, .046])
        out = np.broadcast_to(yard, x.shape+(3,)).copy()
        green = (side > -13.) & (near > .3)
        # Gardens and grass in the yards that are only seen from above.
        green |= (near > 6.) & (np.sin(x/6.1+np.sin(y/9.)*1.7)+np.sin(y/7.3+np.sin(x/11.)*1.4) > .1)
        i, j = self.cell(x, y)
        green |= self.yard[i, j] & (x > LOWER[0]) & (x < UPPER[0]) & (y > LOWER[1]) & (y < UPPER[1])
        out[green] = grass
        away = (x < -460.) | (x > 220.) | (y < -540.) | (y > 260.)
        far = (side > 40.) & (near > 5.) | away
        band = np.floor((x*.83-y*.56)/70.)+np.floor((x*.5+y*.86)/160.)*3.
        tone = np.stack([np.sin(band*1.7), np.sin(band*2.9), np.sin(band*4.1)], -1)*.18+1.
        fields = np.array([.135, .118, .055])*tone
        out[far] = fields[far]
        # The edge of what is trodden is nowhere sharp.
        worn = smooth((1.1-near)/.9)[..., None]
        return out*(1.-worn)+mud*worn

    def bury(self, x, y):
        """How deep the mud lies over the foot of the cobbles, in metres."""
        a = np.sin(x*.83+1.9*np.sin(y*.41+.7))+np.sin(y*.97+1.6*np.sin(x*.53))+.7*np.sin(x*.29-y*.37)
        return .017*smooth(.5+.42*a)

    def mesh(self):
        """The earth itself, fine where a man walks and coarse beyond."""
        mesh = kit.Mesh()
        rng = self.rng
        levels = [(LOWER[0], UPPER[0], LOWER[1], UPPER[1], .25, lambda x, y: self.away(x, y) < 2.6, 0.),
                  (-110., 112., -126., 122., .5, lambda x, y: (self.away(x, y) >= 2.05) &
                   (abs(self.wall_side(x, y)[1]) < 27.), .03),
                  (-460., 220., -540., 260., 4., lambda x, y: (self.away(x, y) >= -1.) &
                   ((abs(self.wall_side(x, y)[1]) > 22.) | (x < -106.) | (x > 108.)), .06),
                  (-1404., 1156., -1484., 1204., 16., lambda x, y: (x < -460.) | (x > 212.) | (y < -540.) |
                   (y > 260.), .2)]
        for x0, x1, y0, y1, step, keep, drop in levels:
            nx, ny = int(round((x1-x0)/step))+1, int(round((y1-y0)/step))+1
            xs, ys = x0+np.arange(nx)*step, y0+np.arange(ny)*step
            cx, cy = np.meshgrid(xs[:-1]+.5*step, ys[:-1]+.5*step, indexing='ij')
            on = keep(cx, cy)
            i, j = np.where(on)
            corner = np.concatenate([i*ny+j, (i+1)*ny+j, (i+1)*ny+j+1, i*ny+j+1])
            ids, back = np.unique(corner, return_inverse=True)
            x, y = xs[ids//ny], ys[ids % ny]
            z = self.height(x, y)
            e = max(.2, .5*step)
            dx, dy = self.slope(x, y, e)
            if step < .5:
                z = z+rng.normal(0., .0045, len(z))-.006
                dx, dy = dx+rng.normal(0., .035, len(z)), dy+rng.normal(0., .035, len(z))
            near = self.away(x, y)
            z = z-drop*(1. if step < 4. else 1.+(near < 6.)*4.)
            n = kit.unit(np.stack([-dx, -dy, np.ones_like(dx)], 1))
            tone = self.colour(x, y)*np.exp(rng.normal(0., .06, (len(x), 1)))
            a, b, c, d = back.reshape(4, -1)
            f = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
            mesh.add(np.stack([x, y, z], 1), n, np.stack([x, y], 1), tone, 'earth', f, .95)
        # the country beyond, to the horizon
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
                 np.broadcast_to([.105, .100, .050], x.shape+(3,)), 'earth', f, .95)
        return mesh

    def barriers(self, taken, limit=16384):
        """Everything that is not open ground as upright boxes."""
        image = Image.fromarray(np.where(self.open, 1, 0).astype('u1').T)
        image = drawn(taken, 0, image)
        shut = np.asarray(image).T == 0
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
        self.clear = ~shut
        return out
