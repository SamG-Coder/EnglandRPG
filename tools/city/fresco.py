"""A painted wall as a chart of its own. The chart holds the plaster that is
there already, texel by texel, and the paint in it: thin where the brush ran
dry, uneven as the plaster is, and gone in patches. Laid over the wall it shows
no edge, because where nothing is painted it is the wall.

It draws what a Mural draws, so scenes.py serves both. Later strokes cover
earlier ones. A figure keeps its place clear of the ground around it, so its
colour lies on the plaster and not on the red behind."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import mural
from kit import Mesh
from mural import BLACK, LIFT, curve
from weather import smooth

FINE = 3                         # strokes are drawn so many times finer


def field(rng, shape, size, across=1.):
    """Soft bumps between zero and one, about so many texels wide. across
    stretches them along the rows."""
    n = [max(3, int(np.ceil(shape[0]/size))+3), max(3, int(np.ceil(shape[1]/(size*across)))+3)]
    coarse = rng.random(n)
    at = [np.arange(shape[k])/(size*(across if k else 1.))+rng.random() for k in (0, 1)]
    out = ndimage.map_coordinates(coarse, np.meshgrid(*at, indexing='ij'), order=3, mode='reflect')
    return np.clip(out, 0., 1.)


def srgb(x):
    x = np.clip(x, 0., 1.)
    return np.where(x <= .0031308, 12.92*x, 1.055*x**(1/2.4)-.055)


class Fresco(mural.Mural):
    """A part of a wall from lo to hi, in metres of the wall."""

    def __init__(self, wall, rng, lo, hi, texel=.004, age=.2):
        super().__init__(Mesh(), wall, rng, age)
        self.lo, self.hi, self.texel = np.asarray(lo, float), np.asarray(hi, float), texel
        shape = np.round((self.hi-self.lo)/texel).astype(int)[::-1]
        self.rgb = np.zeros((*shape, 3), 'f4')
        self.body = np.zeros(shape, 'f4')
        # how much the brush gave: broad clouds, its hairs, and the grain
        say = lambda size, across=1.: field(rng, shape, size/texel, across).astype('f4')
        self.load = .52*say(.21)+.30*say(.055)+.18*say(.012)
        self.hairs = .30*say(.010, 7.)+.25*say(.016, 4.)+.45*say(.06, 2.5)
        self.grain = rng.normal(0., 1., shape).astype('f4')
        self.gone = .42*say(.55)+.22*say(.16)+.20*say(.045)+.16*say(.014)

    def _window(self, lo, hi):
        """The texels between two points, with a margin."""
        a = np.maximum(np.floor((np.asarray(lo)-self.lo)/self.texel).astype(int)-4, 0)
        b = np.minimum(np.ceil((np.asarray(hi)-self.lo)/self.texel).astype(int)+4, self.body.shape[::-1])
        return None if (b <= a).any() else (slice(a[1], b[1]), slice(a[0], b[0]))

    def _cover(self, shapes, window):
        """How far closed outlines cover each texel. Where two lie on each
        other there is a hole."""
        rows, columns = window
        size = (columns.stop-columns.start)*FINE, (rows.stop-rows.start)*FINE
        out = np.zeros(size[::-1], bool)
        for s in shapes:
            one = Image.new('1', size, 0)
            q = ((s-self.lo)/self.texel-[columns.start, rows.start])*FINE
            ImageDraw.Draw(one).polygon([(float(x), float(y)) for x, y in q], fill=1)
            out ^= np.asarray(one)
        n, m = size[1]//FINE, size[0]//FINE
        return out.reshape(n, FINE, m, FINE).mean((1, 3), dtype='f4')

    def _lay(self, window, cover, rgb, strength, over=False):
        """Paint of this strength. Unless it goes over what is there, it
        stands in its stead."""
        w = window
        a = cover*np.clip(strength*(.74+.64*self.load[w]), 0., .97)
        base, body = self.rgb[w], self.body[w]
        old = body*(1.-(a if over else cover))
        new = old+a
        self.rgb[w] = (base*old[..., None]+np.asarray(rgb, 'f4')*a[..., None])/np.maximum(new, 1e-5)[..., None]
        self.body[w] = new

    def fill(self, shapes, rgb, thin=.25, cell=None, age=0., soft=False, over=False, shade=.30):
        """An area of one colour. It is fuller by its border, where the brush
        turned and where the painter modelled."""
        shapes = shapes if isinstance(shapes, list) else [shapes]
        shapes = [curve(self._place(s), .03, True) if soft else self._place(s) for s in shapes]
        every = np.concatenate(shapes)
        w = self._window(every.min(0), every.max(0))
        if w is None:
            return
        cover = self._cover(shapes, w)
        far = max(1.5, min(.032*self.scale**.5, .16*np.ptp(every, axis=0).min())/self.texel)
        rim = cover*np.clip(1.-ndimage.gaussian_filter(cover, far, mode='nearest'), 0., 1.)*1.9
        dark = np.asarray(rgb, 'f4')*(1.-shade*rim[..., None])
        self._lay(w, cover, dark, (1.-thin)*(.95+.25*rim), over)

    def wash(self, shapes, rgb, strength=.35, soft=False, far=.02):
        """Thin colour for a ground, laid in broad strokes with a loose
        border. Where a figure stands already it stays away."""
        shapes = shapes if isinstance(shapes, list) else [shapes]
        shapes = [curve(self._place(s), .03, True) if soft else self._place(s) for s in shapes]
        every = np.concatenate(shapes)
        w = self._window(every.min(0)-2*far, every.max(0)+2*far)
        if w is None:
            return
        cover = ndimage.gaussian_filter(self._cover(shapes, w), .5*far/self.texel)
        ragged = smooth((cover+.5*(self.load[w]-.5)-.32)/.36)
        self._lay(w, ragged*(1.-.9*self.body[w]), rgb, strength*(.62+.76*self.hairs[w]), True)

    def line(self, points, rgb=BLACK, wide=.010, thin=.12, age=0., soft=True, closed=False, taper=False, step=.012, over=True):
        """A stroke that swells and thins as the hand presses, and that is
        paler where the brush ran dry."""
        p = self._place(points)
        if soft:
            p = curve(p, step, closed)
        else:
            q = np.concatenate([p, p[:1]]) if closed else p
            p = np.concatenate([np.linspace(a, b, max(3, int(np.linalg.norm(b-a)/step)))[:-1] for a, b in zip(q[:-1], q[1:])]+[q[-1:]])
        if len(p) < 3:
            return
        run = np.append(0., np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum())
        along = np.gradient(p, axis=0)
        along /= np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-9)
        side = np.stack([-along[:, 1], along[:, 0]], 1)
        a, b, c, d = self.rng.uniform(0., 6.28, 4)
        press = 1.+.30*np.sin(run*7.+a)+.16*np.sin(run*23.+b)
        sway = min(.0035, .22*wide)*(np.sin(run*5.1+c)+.6*np.sin(run*14.+d))
        half = .5*wide*np.clip(press, .45, 1.6)
        if taper:
            half = half*np.clip(np.sin(np.pi*np.linspace(.03, .97, len(p)))*1.5, .12, 1.)
        p = p+side*sway[:, None]
        half = np.maximum(half, .30*self.texel)[:, None]
        w = self._window(p.min(0)-wide, p.max(0)+wide)
        if w is None:
            return
        # Piece by piece, as an outline that crosses itself would have holes.
        rows, columns = w
        size = (columns.stop-columns.start)*FINE, (rows.stop-rows.start)*FINE
        one = Image.new('1', size, 0)
        draw = ImageDraw.Draw(one)
        q = lambda v: ((v-self.lo)/self.texel-[columns.start, rows.start])*FINE
        l, r = q(p-side*half), q(p+side*half)
        for k in range(len(p)-1):
            draw.polygon([tuple(l[k]), tuple(l[k+1]), tuple(r[k+1]), tuple(r[k])], fill=1)
        n, m = size[1]//FINE, size[0]//FINE
        cover = np.asarray(one).reshape(n, FINE, m, FINE).mean((1, 3), dtype='f4')
        self._lay(w, cover, rgb, (1.-thin)*(.66+.55*self.hairs[w]), over)

    def spare(self, at, r):
        """What everybody looks at, as a face, has been touched up since."""
        at = self._place(at)
        r = r*self.scale
        w = self._window(at-1.6*r, at+1.6*r)
        if w is not None:
            y, x = np.mgrid[w]
            d = np.hypot(x*self.texel+self.lo[0]-at[0], y*self.texel+self.lo[1]-at[1])/r
            self.gone[w] += .20*smooth(1.6-d)

    def glaze(self, points, rgb, wide, strength=.35, closed=False):
        """A broad soft stroke, for the depth of a fold or the red of a cheek."""
        p = curve(self._place(points), .02, closed)
        w = self._window(p.min(0)-2*wide, p.max(0)+2*wide)
        if w is None:
            return
        rows, columns = w
        one = Image.new('L', (columns.stop-columns.start, rows.stop-rows.start), 0)
        q = (p-self.lo)/self.texel-[columns.start, rows.start]
        ImageDraw.Draw(one).line([tuple(v) for v in q], fill=255, width=max(1, int(round(wide/self.texel))), joint='curve')
        soft = ndimage.gaussian_filter(np.asarray(one, 'f4')/255., .42*wide/self.texel)
        self._lay(w, soft*(self.body[w] > .08), rgb, strength, True)

    def _add(self, p, rgb, thin, line=False):
        """Triangles, for the small flowers of a Mural."""
        w = self._window(p.reshape(-1, 2).min(0), p.reshape(-1, 2).max(0))
        if w is not None:
            rows, columns = w
            one = Image.new('1', ((columns.stop-columns.start)*FINE, (rows.stop-rows.start)*FINE), 0)
            draw = ImageDraw.Draw(one)
            for t in ((p-self.lo)/self.texel-[columns.start, rows.start])*FINE:
                draw.polygon([tuple(v) for v in t], fill=1)
            n, m = rows.stop-rows.start, columns.stop-columns.start
            self._lay(w, np.asarray(one).reshape(n, FINE, m, FINE).mean((1, 3), dtype='f4'), rgb, 1.-thin, True)

    def left(self):
        """How much of the paint has stayed: it went in patches with a sharp
        border, thinned in clouds and wore from the tops of the grain."""
        order = np.sort(self.gone[::7, ::7].ravel())
        edge = order[int(self.age*(len(order)-1))]
        patch = smooth((self.gone-edge)/.018)
        thinned = smooth((self.gone-edge)/.16)
        return patch*(.58+.42*thinned)*np.clip(1.-.10*np.maximum(self.grain-.6, 0.), .5, 1.)

    def finish(self, ground):
        """The chart of the wall. ground is its plaster: colour, slope and
        roughness at places in metres of the wall."""
        rows, columns = self.body.shape
        x, y = np.meshgrid((np.arange(columns)+.5)*self.texel+self.lo[0], (np.arange(rows)+.5)*self.texel+self.lo[1])
        plaster, slope, dull = ground(x, y)
        light = plaster.mean(-1, keepdims=True)
        light = light/ndimage.uniform_filter(light[..., 0], int(.35/self.texel), mode='nearest')[..., None]
        a = (self.body*self.left())[..., None]
        # the pigment takes on the plaster's own unevenness
        pigment = self.rgb*np.clip(light**1.5*(1.+.045*self.grain[..., None])*(.86+.28*self.load[..., None]), .4, 1.6)
        rgb = plaster+(pigment-plaster)*np.clip(a, 0., 1.)
        byte = lambda v: np.clip(np.round(v*255.), 0, 255).astype('u4')
        c, s = byte(srgb(rgb)), byte(slope*.5+.5)
        r = byte(dull)
        colour = c[..., 0] | c[..., 1] << 8 | c[..., 2] << 16 | 255 << 24
        normal = s[..., 0] | s[..., 1] << 8 | s[..., 2] << 16 | 255 << 24
        # nothing hides it, its roughness, no metal, and it lets no light through
        rough = 255 | r << 8 | 0 << 16 | 255 << 24
        return np.concatenate([np.array([columns, rows], 'u4'), colour.ravel(), normal.ravel(), rough.ravel()]).astype('<u4')

    def sheet(self):
        """The faces of the wall in this part, just in front of it."""
        p, n, faces = self.wall.faces_within(self.lo, self.hi)
        at = (self.wall.flat(p)[:, :2]-self.lo)/(self.hi-self.lo)
        mesh = Mesh()
        mesh.add(p+n*LIFT, n, at, np.ones((len(p), 3)), 'plain', faces, .96)
        return mesh
