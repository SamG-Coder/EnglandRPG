"""The skin, and how ink and paint look on it.

Two skins are sewn together, as in the Gough Map. The side of the hair shows its
follicles, thin places are darker, folds have gathered dirt, and paint has come
off where the sheet was folded."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates

from pen import P, S, drift, smooth

BASE = np.array([.910, .880, .806])
# What each ink takes from the light, in red, green and blue
INK = {'brown': (1.02, 1.42, 1.95), 'red': (.22, 1.75, 2.35), 'blue': (1.75, 1.10, .42), 'lead': (.42, .42, .40)}
# The colour of a thick coat of each paint, and how well it covers
PAINT = {'green': ((.430, .535, .310), 1.15), 'red': ((.770, .200, .110), 2.6), 'blue': ((.235, .355, .580), 2.0),
         'white': ((.955, .940, .900), 1.5), 'ochre': ((.800, .640, .360), .85), 'umber': ((.560, .450, .330), .75),
         'grey': ((.600, .600, .580), .85), 'pink': ((.800, .560, .500), 1.1), 'lime': ((.660, .690, .420), .85)}


def noise(shape, scale, seed, octaves=1):
    """Soft hills about nothing, one in about `scale` pixels."""
    out, high, much = np.zeros(shape, 'f4'), 0., 1.
    for k in range(octaves):
        cell = max(scale/2**k, 1.)
        rng = np.random.default_rng([seed, k])
        small = rng.normal(size=(int(shape[0]/cell)+5, int(shape[1]/cell)+5)).astype('f4')
        big = Image.fromarray(small).resize((int(small.shape[1]*cell), int(small.shape[0]*cell)), Image.BICUBIC)
        i, j = rng.integers(0, max(1, int(cell)), 2)
        out += much*np.asarray(big)[i:i+shape[0], j:j+shape[1]]
        high += much**2
        much *= .55
    return out/np.sqrt(high)


def step(v, lo, hi):
    t = np.clip((v-lo)/(hi-lo), 0., 1.)
    return t*t*(3-2*t)


def follicles(shape, seed, lean):
    """The marks of the hair: small rows of dots that turn with the grain."""
    rng = np.random.default_rng(seed)
    out = np.zeros(shape, 'f4')
    row, gap = 5.6, 4.1
    y, x = np.mgrid[-shape[1]*.6:shape[0]+shape[1]*.6:row, -shape[0]*.6:shape[1]+shape[0]*.6:gap]
    x = x+(np.arange(len(x)) % 3)[:, None]*gap/3+rng.normal(size=x.shape)*.9
    y = y+rng.normal(size=y.shape)*.9
    c, s = np.cos(lean), np.sin(lean)
    u, v = x*c-y*s, x*s+y*c
    bend = noise((shape[0]//20+2, shape[1]//20+2), 18., seed+1)
    i = np.clip(v/20, 0, bend.shape[0]-1).astype(int)
    j = np.clip(u/20, 0, bend.shape[1]-1).astype(int)
    u, v = u+9.*bend[i, j], v+7.*bend[::-1, ::-1][i, j]
    ok = (u > 1) & (u < shape[1]-2) & (v > 1) & (v < shape[0]-2) & (rng.random(u.shape) < .8)
    np.add.at(out, (v[ok].astype(int), u[ok].astype(int)), (.5+.5*rng.random(int(ok.sum()))).astype('f4'))
    return gaussian_filter(out, .62)*2.4


def marks(shape, lines, soft=.6):
    """Thin lines as a map: each is (points, width, how much)."""
    img = Image.new('L', (shape[1]*2, shape[0]*2))
    draw = ImageDraw.Draw(img)
    for p, wide, much in lines:
        much = np.broadcast_to(much, len(p))
        for a, b, m in zip(p[:-1], p[1:], much):
            draw.line([*(a*2), *(b*2)], fill=int(255*m), width=max(1, int(round(wide*2))))
    return gaussian_filter(np.asarray(img.reduce(2), 'f4')/255., soft)


def vellum(size, seed, seam=None, folds=(), edge=None):
    """The bare skin, and how much whatever lies on it has worn. `seam` is where
    two skins are sewn together, `folds` where the sheet was folded: ('x', 1000), and
    `edge` how far each pixel lies from the edge."""
    wide, high = size
    shape = high, wide
    rng = np.random.default_rng(seed+9)
    y, x = np.mgrid[:high, :wide].astype('f4')
    # thick and thin places, clouds, and the grain that one feels with the finger
    tone = 1.+.030*noise(shape, 520., seed, 3)+.017*noise(shape, 90., seed+1, 3)
    tone += .012*noise(shape, 7., seed+2, 2)+.011*noise(shape, 1.6, seed+3)
    warm = .5+.35*noise(shape, 640., seed+4, 2)
    hair = step(noise(shape, 330., seed+5, 2), -.25, 1.3)
    dots = follicles(shape, seed+6, .35)
    wear, dirt = np.zeros(shape, 'f4'), np.zeros(shape, 'f4')
    if seam is not None:
        line = seam+np.interp(np.arange(high), np.linspace(0, high, 12), 3.*rng.normal(size=12)).astype('f4')[:, None]
        far = x-line
        right = far > 0
        dots = np.where(right, follicles(shape, seed+7, -.55), dots)
        hair = np.where(right, step(noise(shape, 380., seed+8, 2), .3, 1.6), hair)
        tone += np.where(right, .022, -.006)
        warm += np.where(right, -.32, .06)
        # the edge of the upper skin, and that of the lower one seen through it
        dirt += .30*np.exp(-(far/2.6)**2)*~right+.10*np.exp(-((far-27.)/2.6)**2)
        tone += .05*np.exp(-((far-1.6)/1.3)**2)
        wear += .5*np.exp(-(far/3.)**2)
        thread, at = [], 12.
        while at < high-24:
            c = float(line[int(at), 0])
            a = np.array([c-7.+rng.normal(), at])
            b = np.array([c+12.+1.4*rng.normal(), at+8.+1.5*rng.normal()])
            thread.append((smooth([a, .5*(a+b)+rng.normal(size=2)*.8, b], 2.), 1.6, .8+.2*rng.random()))
            at += 23.+3.*rng.normal()
        thread = marks(shape, thread)
        tone += .10*thread
        warm += .5*thread
        dirt += .55*np.clip(np.roll(thread, (1, 1), (0, 1))-thread, 0., 1.)
    tone -= .085*dots*(.18+.82*hair)+.020*hair
    # small cracks of a skin that was rolled and folded
    cracks = []
    for k in range(6):
        n = 200
        turn = rng.random()*2*np.pi+np.cumsum(drift(rng, n, 9.))*.045
        p = rng.random(2)*size+np.cumsum(np.stack([np.cos(turn), np.sin(turn)], 1)*(1.+2.*rng.random()), axis=0)
        cracks.append((p, .8, .55*np.sin(np.linspace(0., np.pi, n))))
    dirt += .55*marks(shape, cracks, .8)
    for axis, at in folds:
        along, off = (y, x) if axis == 'x' else (x, y)
        far = off-at-np.interp(along, np.linspace(0, max(size), 9), 4.*rng.normal(size=9)).astype('f4')
        rough = noise(shape, 26., seed+20+int(at), 3)
        near = np.exp(-(far/(16.+9.*np.abs(rough)))**2)
        dirt += .30*np.exp(-(far/1.3)**2)*(.55+.45*step(rough, -.8, .8))+.16*near*step(rough, -.5, 1.4)
        dirt += .11*np.exp(-(far/75.)**2)*step(noise(shape, 70., seed+31+int(at), 3), -.3, 1.5)
        wear += .75*np.exp(-(far/2.4)**2)*step(rough, -1.1, .6)+.35*near*step(rough, .1, 1.5)
        tone += .013*np.tanh(far/5.)*np.exp(-(far/42.)**2)
    # hands have held the edges
    if edge is None:
        edge = np.minimum(np.minimum(x, wide-1-x), np.minimum(y, high-1-y))
    dirt += .085*np.exp(-edge/26.)*np.clip(.5+.6*noise(shape, 60., seed+40, 3), 0., 2.)
    # one sees the thickness of the skin where it was cut
    tone += .055*np.exp(-((edge-1.2)/1.1)**2)-.05*np.exp(-((edge-4.2)/1.8)**2)
    # a few old stains, two of them with a rim where water dried
    for k in range(6):
        c, r = rng.random(2)*size, 26.+80.*rng.random()
        q = np.hypot(x-c[0], (y-c[1])*1.15)/r+.20*noise(shape, 60., seed+50+k, 3)
        if k < 2:
            dirt += .055*step(1.-q, 0., .5)+.10*np.exp(-((q-1.)/.045)**2)
        else:
            dirt += (.05+.07*rng.random())*step(1.-q, -.1, .9)
    disc = (np.mgrid[-4:5, -4:5]**2).sum(0)
    for a, b, c in rng.random((70, 3)):
        i, j = int(b*(high-14))+6, int(a*(wide-14))+6
        dirt[i-4:i+5, j-4:j+5] += (.2+.5*c)*np.exp(-disc/(.6+4.*c**4))
    # dirt sits in the marks of the hair, not evenly
    dirt = np.clip(dirt*(.78+.75*dots+.16*noise(shape, 3., seed+41, 2)), 0., 1.)[..., None]
    skin = BASE*tone[..., None]*(1.-np.clip(warm, -.3, 1.6)[..., None]*np.array([.004, .020, .062]))
    skin = skin*np.exp(-dirt*np.array([.62, .80, 1.10]))
    return np.clip(skin, 0., 1.).astype('f4'), np.clip(wear, 0., 1.).astype('f4')


def outline(size, pad, seed):
    """Where the skin was cut: how much of each pixel it covers, and how far from the
    edge a pixel lies. `pad` is the room round the drawing, left, top, right and
    bottom. On the left the skin runs out towards the neck of the beast."""
    rng = np.random.default_rng(seed+500)
    wide, high = size

    def side(room, long):
        """How far a side lies inside of the picture: never straight, with nicks."""
        at = np.arange(long)
        out = .48*room+.20*room*drift(rng, long, long/3.2)+1.3*drift(rng, long, 130.)+.45*drift(rng, long, 9.)
        for _ in range(3):
            out += (2.+4.*rng.random())*np.exp(-((at-long*rng.random())/(4.+9.*rng.random()))**2)
        return np.clip(out, 3., room*.92).astype('f4')
    y, x = np.mgrid[:high, :wide].astype('f4')
    u = (np.arange(high)/high-.50)/.27
    neck = 7.+pad[0]*.74*(1.-np.exp(-np.abs(u)**3.2))+.04*pad[0]*drift(rng, high, 420.)+1.3*drift(rng, high, 110.)+.45*drift(rng, high, 9.)
    left = x-np.clip(neck, 3., pad[0]*.92).astype('f4')[:, None]
    right = wide-1-x-side(pad[2], high)[:, None]
    top, low = y-side(pad[1], wide)[None], high-1-y-side(pad[3], wide)[None]
    far = np.minimum(np.minimum(left, right), np.minimum(top, low))
    # the corners are round, one of them is worn away
    rough = 1.+.05*noise((high, wide), 40., seed+501, 3)
    for a, b, r in ((left, top, 40.), (right, top, 26.), (right, low, 84.), (left, low, 30.)):
        r = r*rough
        far = np.where((a < r) & (b < r), np.minimum(far, r-np.hypot(np.minimum(a-r, 0.), np.minimum(b-r, 0.))), far)
    return np.clip(far+.5, 0., 1.), far


def coat(layer, wear, seed, room):
    """How thick a paint lies: uneven, in the strokes of the brush, thicker at its
    edge where it dried last, and gone in small flakes."""
    m = np.pad(np.asarray(layer.reduce(P), 'f4')/255., room)
    if not m.any():
        return None
    shape = m.shape
    m = gaussian_filter(m, .55)
    pool = np.clip(m-gaussian_filter(m, 2.6), 0., 1.)
    brush = gaussian_filter(np.random.default_rng(seed).normal(size=shape).astype('f4'), (1.1, 7.))*4.2
    body = 1.+.25*noise(shape, 34., seed+1, 3)+.17*brush+.08*noise(shape, 2.2, seed+2)
    m = m*np.clip(body, .25, 1.7)+1.05*pool
    flake = step(noise(shape, 5., seed+3, 2)+.55*noise(shape, 120., seed+4, 2), 1.9, 2.5)
    return m*(1.-.75*flake)*(1.-.8*wear)


PAD = 108, 36, 40, 38                # the skin round the drawing: left, top, right, bottom


def finish(sheet, seed, seam=None, folds=(), pad=PAD):
    """The sheet as it looks: skin, then paint, then ink, and nothing where the skin
    ends. `seam` and `folds` are measured on the drawing."""
    wide, high = sheet.size[0]+pad[0]+pad[2], sheet.size[1]+pad[1]+pad[3]
    shape = high, wide
    room = (pad[1], pad[3]), (pad[0], pad[2])
    kept, edge = outline((wide, high), pad, seed)
    out, wear = vellum((wide, high), seed, seam and seam+pad[0], [(k, v+pad[k == 'y']) for k, v in folds], edge)
    for k, (name, (colour, hides)) in enumerate(PAINT.items()):
        m = coat(sheet.paint[name], wear, seed+100+10*k, room)
        if m is None:
            continue
        thick = m[..., None]
        # a thin coat only tints the skin, a thick one hides it
        cover = 1.-np.exp(-hides*thick)
        tint = np.clip(np.array(colour)*(1.-.10*(thick-.8)), 0., 1.)
        out = out*(1.-cover)+cover*(tint*(.35+.65*out/BASE) if hides < 2. else tint*(.80+.20*out/BASE))
    # the skin is not smooth, so no edge of a stroke is
    y, x = np.mgrid[:high, :wide].astype('f4')
    x += .28*noise(shape, 2.2, seed+301)+.25*noise(shape, 9., seed+302)
    y += .28*noise(shape, 2.2, seed+303)+.25*noise(shape, 9., seed+304)
    tooth = noise(shape, 1.7, seed+305)*.6+noise(shape, 4.5, seed+306)*.6
    old = np.clip(1.+.16*noise(shape, 260., seed+307, 2), .6, 1.3)
    for name, takes in INK.items():
        m = np.pad(np.asarray(sheet.ink[name].reduce(S), 'f4')/255., room)
        if not m.any():
            continue
        m = map_coordinates(m, [y, x], order=1, mode='nearest')
        # it creeps a little into the skin and is darkest at the rim of the stroke
        soft = gaussian_filter(m, .75)
        rim = np.clip(m-gaussian_filter(m, 1.5), 0., 1.)
        m = .80*m+.20*soft+.55*rim
        m *= 1.-.42*step(tooth, .35, 1.7)*(1.-.6*step(m, .55, 1.))
        flake = step(noise(shape, 3.2, seed+310)+.5*noise(shape, 150., seed+311, 2), 2.0, 2.6)
        m *= old*(1.-.62*wear)*(1.-.7*flake)
        out = out*np.exp(-m[..., None]*np.array(takes))
    # what is cut away keeps the colour of skin, so that no dark line shows at the edge
    out = np.where(kept[..., None] > 0., out, BASE)
    return np.concatenate([np.clip(out, 0., 1.), kept[..., None]], 2)


def save(picture, path, colours=200):
    """As a PNG with red, green, blue and cover. It uses few colours, chosen from the
    picture itself, so that it stays small."""
    import struct
    import zlib
    a = (picture*255+.5).astype('u1')
    # a few letters in blue would lose their colour among so much skin, so what is
    # not brown has some places of its own
    rgb = a[..., :3].astype(int)
    odd = a[..., :3][(rgb.max(2)-rgb.min(2) > 50) & (rgb[..., 1] < rgb[..., [0, 2]].max(2)-6) & ((rgb[..., 2] > rgb[..., 0]) | (rgb[..., 0] > 1.7*rgb[..., 1]))]
    own = 36 if len(odd) > 400 else 0
    main = Image.fromarray(a[..., :3]).quantize(colours-own, method=Image.Quantize.MEDIANCUT, kmeans=1)
    table = main.getpalette()[:3*(colours-own)]
    if own:
        blue = odd[odd[:, 2] > odd[:, 0]]
        for part, n in ((blue, 14), (odd, 22)) if len(blue) else ((odd, 36), ):
            table += Image.fromarray(part[None]).quantize(n, method=Image.Quantize.MEDIANCUT, kmeans=1).getpalette()[:3*n]
    guide = Image.new('P', (1, 1))
    guide.putpalette(table+table[-3:]*(256-len(table)//3))
    few = Image.fromarray(a[..., :3]).quantize(palette=guide, dither=Image.Dither.NONE).convert('RGB')
    a = np.concatenate([np.asarray(few), a[..., 3:]], 2)
    high, wide = a.shape[:2]
    rows = np.concatenate([np.zeros((high, 1), 'u1'), a.reshape(high, -1)], 1).tobytes()
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        for name, data in ((b'IHDR', struct.pack('>IIBBBBB', wide, high, 8, 6, 0, 0, 0)), (b'IDAT', zlib.compress(rows, 9)), (b'IEND', b'')):
            f.write(struct.pack('>I', len(data))+name+data+struct.pack('>I', zlib.crc32(name+data)))
    return Image.fromarray(a)
