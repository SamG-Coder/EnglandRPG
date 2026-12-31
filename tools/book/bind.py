"""Draws the book in which he sees what he has, what he owes and what the day brings.

    python tools/book/bind.py [assets/book]

It writes the leaf (leaf.png), all pictures small (small.png) and large (large.bin, one
PNG after the other), the marks of wear, the letters of both hands, and book.json, which
says where each of them lies. Nothing is copied: no picture of an old book, no font and
no photograph is part of it. docs/history/books-and-tallies.md says what it follows."""
import io
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'map')]

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter  # noqa: E402

import goods  # noqa: E402
import hand  # noqa: E402
import leaf  # noqa: E402
import letters  # noqa: E402
import signs  # noqa: E402
import wear  # noqa: E402
from drawing import Drawing  # noqa: E402
from pen import P, S, Sheet  # noqa: E402
from skin import BASE, INK, PAINT, coat, noise, step  # noqa: E402

ONE = 210                            # the byte for skin without anything on it
SMALL = dict(cell=156, size=132, pen=1.25)
LARGE = dict(cell=500, size=424, pen=1.9)
MARK = dict(cell=(26, 72), size=(20, 58), pen=(1.0, 1.7))
FIRST = 132                          # the height of a large first letter
INKS_MOST = 1.6                      # how thick the ink can lie that a byte holds

PICTURES = {**goods.PICTURES, **signs.PICTURES}


def ink_of(layer, shape, seed):
    """How thick the ink lies on a skin that is not smooth."""
    m = np.asarray(layer, 'f4')
    m = np.asarray(Image.fromarray(m).reduce(S), 'f4')/255. if m.shape != shape else m
    tooth = noise(shape, 1.7, seed+5)*.6+noise(shape, 4.5, seed+6)*.6
    soft, rim = gaussian_filter(m, .75), np.clip(m-gaussian_filter(m, 1.5), 0., 1.)
    m = .80*m+.20*soft+.55*rim
    return m*(1.-.32*step(tooth, .35, 1.7)*(1.-.6*step(m, .55, 1.)))


def flat(sheet, seed):
    """What the drawing takes from the light of the skin below it, or gives to it."""
    wide, high = sheet.size
    shape, wear_ = (high, wide), np.zeros((high, wide), 'f4')
    out = np.broadcast_to(BASE, (*shape, 3)).copy()
    for k, (name, (colour, hides)) in enumerate(PAINT.items()):
        m = coat(sheet.paint[name], wear_, seed+100+10*k, ((0, 0), (0, 0)))
        if m is None:
            continue
        thick = m[..., None]
        cover = 1.-np.exp(-hides*thick)
        tint = np.clip(np.array(colour)*(1.-.10*(thick-.8)), 0., 1.)
        out = out*(1.-cover)+cover*(tint*(.35+.65*out/BASE) if hides < 2. else tint*(.80+.20*out/BASE))
    for k, (name, takes) in enumerate(INK.items()):
        if sheet.ink[name].getbbox():
            out = out*np.exp(-ink_of(sheet.ink[name], shape, seed+300+k)[..., None]*np.array(takes))
    return out/BASE


def spots(d, n=6):
    """Places well inside of the thing, far from each other, in shares of its size."""
    inside = d.covers()
    room = distance_transform_edt(inside > .5)/P/d.k
    out = []
    y, x = np.mgrid[:inside.shape[0], :inside.shape[1]]/P
    for _ in range(n):
        if room.max() < .022:
            break
        # not the very middle: use wears out what sticks out
        worth = np.where(room >= min(.062, .8*room.max()), 1.-.35*room/room.max(), 0.)
        rng = np.random.default_rng([len(out), 17])
        worth *= 1.+.12*gaussian_filter(rng.normal(size=room.shape), 9.*P)*9.*P
        i, j = np.unravel_index(np.argmax(worth), worth.shape)
        px, py = x[i, j], y[i, j]
        out.append([round((px-d.x)/d.k, 3), round((d.y-py)/d.k, 3), round(float(min(room[i, j], .2)), 3)])
        room = np.where(np.hypot(x-px, y-py) < .19*d.k, 0., room)
    return out


def picture(job):
    name, how, seed = job
    cell, size = how['cell'], how['size']
    sheet = Sheet(cell, cell, seed)
    d = Drawing(sheet, cell/2, cell/2+size*.5, size, how['pen'])
    PICTURES[name](d)
    d.shade()
    more = dict(spots=spots(d), nicks=[[round(v, 3) for v in (*q, 1 if i in (0, 2, 4) else -1)] for i, q in enumerate(getattr(d, 'nicks', []))]) if how is LARGE or how == LARGE else {}
    return name, flat(sheet, seed), more


def mark(name, k):
    cell, size, pen = (MARK[v][k] for v in ('cell', 'size', 'pen'))
    sheet = Sheet(cell, cell, 70+k)
    d = Drawing(sheet, cell/2, cell/2+size*.5, size, pen)
    d.fine = bool(k)
    wear.MARKS[name](d)
    clear = Image.new('L', (cell*P, cell*P))
    from PIL import ImageDraw
    for q in d.holes+d.body:
        ImageDraw.Draw(clear).polygon([tuple(v) for v in (q*P).tolist()], fill=255)
    see = gaussian_filter(np.asarray(clear.reduce(P), 'f4')/255., .5)
    return np.concatenate([flat(sheet, 70+k), see[..., None]], 2)


def first(sign, seed):
    """A large first letter in blue with thin work of the pen in red, as on the maps."""
    k = FIRST/1.5
    wide, high = int(k*1.55+64), int(FIRST+78)
    sheet = Sheet(wide, high, seed)
    x, y = 46, high-40
    strokes = hand.parts(hand.LARGE[sign][1])
    p = np.concatenate(strokes)
    x -= p[:, 0].min()*k
    for q in strokes:
        sheet.left = .95
        sheet.stroke(np.stack([x+q[:, 0]*k, y-q[:, 1]*k], 1), FIRST*.175, 'blue', wobble=.5, press=(1.05, .97), thin=.34)
    x0, y0, x1, y1 = x+p[:, 0].min()*k-11, y-p[:, 1].max()*k-9, x+p[:, 0].max()*k+10, y-p[:, 1].min()*k+9
    thin = dict(ink='red', wide=1.9, wobble=.5)
    for e in (0., 6.):
        sheet.stroke([(x0-e, y0-4-e), (x0-e-1, .5*(y0+y1)), (x0-e, y1+8+e), (x0-e-12, y1+22), (x0-e-4, y1+29)], **thin)
    sheet.stroke([(x0-6, y0-9), (.5*(x0+x1), y0-5), (x1+4, y0-9), (x1+22, y0-17), (x1+14, y0-22)], **thin)
    for a in np.linspace(y0+10, y1-6, 6):
        sheet.stroke([(x0-7, a), (x0-19, a-6), (x0-21, a+4), (x0-10, a+6)], ink='red', wide=1.6)
    return flat(sheet, seed), [int(round(x0+11)), y, int(round(p[:, 0].max()*k-p[:, 0].min()*k))]


def few(many, colours=250):
    """One table of colours for all of these pictures, with bare skin as the first."""
    small = np.concatenate([a.reshape(-1, 3) for a in many])
    bare = (np.abs(small.astype(int)-ONE).max(1) < 3)
    ink = small[~bare]
    ink = ink[::max(1, len(ink)//2_000_000)]
    ink = ink[:len(ink)//500*500].reshape(-1, 500, 3)
    table = Image.fromarray(ink).quantize(colours, method=Image.Quantize.MEDIANCUT, kmeans=1).getpalette()[:3*colours]
    return [ONE]*3+table


def indexed(a, table):
    """The picture as numbers into the table."""
    guide = Image.new('P', (1, 1))
    guide.putpalette(table+table[-3:]*(256-len(table)//3))
    b = np.asarray(Image.fromarray(a).quantize(palette=guide, dither=Image.Dither.NONE)).copy()
    b[np.abs(a.astype(int)-ONE).max(2) < 3] = 0
    out = Image.fromarray(b, 'P')
    out.putpalette(table)
    return out


def png(img, **how):
    f = io.BytesIO()
    img.save(f, 'PNG', optimize=True, **how)
    return f.getvalue()


def bytes_of(t):
    return np.clip(t*ONE+.5, 0, 255).astype('u1')


def write_letters(which, table):
    """The letters of one hand below each other, from the widest shelf to the last."""
    make = letters.book if which == 'book' else letters.text
    wide, x, y, tall, all_ = 2048, 0, 0, 0, []
    for sign in letters.signs(which):
        for k in range(letters.TIMES if sign.isalpha() else 2):
            it = make(sign, k)
            m = ink_of(it.ink, it.ink.shape, 900+k)
            all_.append((sign, it, np.clip(m/INKS_MOST*255+.5, 0, 255).astype('u1')))
    all_.sort(key=lambda q: -q[2].shape[0])
    places = []
    for sign, it, m in all_:
        h, w = m.shape
        if x+w > wide:
            x, y, tall = 0, y+tall, 0
        places.append((x, y))
        tall = max(tall, h)
        table.setdefault(sign, []).append([x, y, w, h, it.left, it.up, round(it.on, 2)])
        x += w
    out = np.zeros((y+tall, wide), 'u1')
    for (x, y), (_, _, m) in zip(places, all_):
        out[y:y+m.shape[0], x:x+m.shape[1]] = m
    return Image.fromarray(out)


def main(folder='assets/book', *only):
    begun = time.time()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    book = dict(one=ONE, ink=INKS_MOST, letter=dict(high=letters.HIGH, inks={k: list(v) for k, v in INK.items()}))
    names = list(PICTURES)
    with ProcessPoolExecutor(3) as pool:
        small = [(n, bytes_of(a), m) for n, a, m in pool.map(picture, [(n, SMALL, 1000+i) for i, n in enumerate(names)], chunksize=8)]
        large = [(n, bytes_of(a), m) for n, a, m in pool.map(picture, [(n, LARGE, 5000+i) for i, n in enumerate(names)], chunksize=4)]
    table = few([a for _, a, _ in small]+[a[::3, ::3] for _, a, _ in large])
    # all of them small on one sheet
    across, c = 14, SMALL['cell']
    sheet = np.full((-(-len(names)//across)*c, across*c, 3), ONE, 'u1')
    for i, (_, a, _) in enumerate(small):
        sheet[i//across*c:(i//across+1)*c, i % across*c:(i % across+1)*c] = a
    (folder/'small.png').write_bytes(png(indexed(sheet, table)))
    blob, pictures = b'', {}
    for i, (n, a, more) in enumerate(large):
        data = png(indexed(a, table))
        pictures[n] = dict(small=i, large=[len(blob), len(data)], **{k: v for k, v in more.items() if v})
        blob += data
    book['first'] = {}
    for i, sign in enumerate(hand.LARGE):
        a, at = first(sign, 8000+i)
        data = png(indexed(bytes_of(a), table))
        book['first'][sign] = dict(large=[len(blob), len(data)], at=at)
        blob += data
    (folder/'large.bin').write_bytes(blob)
    book['small'] = dict(across=across, cell=c, size=SMALL['size'])
    book['large'] = dict(cell=LARGE['cell'], size=LARGE['size'])
    book['pictures'] = pictures
    book['marks'] = dict(names=list(wear.MARKS), cell=MARK['cell'], size=MARK['size'])
    for k, name in enumerate(('small', 'large')):
        many = [mark(n, k) for n in wear.MARKS]
        a = np.concatenate(many, 1)
        a = np.concatenate([bytes_of(a[..., :3]), np.clip(a[..., 3:]*255+.5, 0, 255).astype('u1')], 2)
        (folder/f'wear-{name}.png').write_bytes(png(Image.fromarray(a)))
    for which in ('book', 'text'):
        book[which] = {}
        (folder/f'{which}.png').write_bytes(png(write_letters(which, book[which])))
    (folder/'book.json').write_text(json.dumps(book, separators=(',', ':'), ensure_ascii=True)+'\n', encoding='utf-8', newline='\n')
    a = leaf.leaf()
    # the shade beside the fold runs over so many colours that it needs some grain
    grain = np.random.default_rng(3).normal(size=a.shape[:2])*np.clip(1.6-np.arange(a.shape[1])/(130.*leaf.FINE), 0., 1.)*.011
    a[..., :3] = np.clip(a[..., :3]+grain[..., None], 0., 1.)
    a = (a*255+.5).astype('u1')
    few_ = Image.fromarray(a[..., :3]).quantize(200, method=Image.Quantize.MEDIANCUT, kmeans=1, dither=Image.Dither.NONE).convert('RGB')
    (folder/'leaf.png').write_bytes(png(Image.fromarray(np.concatenate([np.asarray(few_), a[..., 3:]], 2))))
    for f in sorted(folder.iterdir()):
        print(f.name, f'{f.stat().st_size/1e6:.2f} MB')
    print(f'{time.time()-begun:.0f} s')


if __name__ == '__main__':
    main(*sys.argv[1:])
