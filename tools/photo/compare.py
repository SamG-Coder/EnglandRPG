"""The engine's picture against a photograph, square by square.

    python -X utf8 tools/photo/compare.py PICTURE PHOTO OUT [--depth DEPTH] [--photo-depth FAR.npy]

Take PICTURE from the camera of the photograph, and DEPTH from there too, with
--nr-view depth. Both are cut into 100 by 100 squares. Every square is judged by
its light, its colour and how busy it is, and by how far away it is if FAR.npy
has the metres to everything in the photograph, in any size of the same shape.
Those can only be an estimate. OUT-grid.jpg has the grid over both, OUT-depth.jpg
how far things are, OUT-heat.jpg where the two differ, and OUT.json the patches
that differ most, the worst one first."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

N, CELL = 100, 12
WIDE, HIGH = N*CELL, N*CELL*3//4      # main() takes the shape of the photograph
LUMA = np.array([.2126, .7152, .0722])


def load(path, how=Image.LANCZOS):
    """As light as it is seen, from nought to one, in the size of the sheets."""
    return np.asarray(Image.open(path).convert('RGB').resize((WIDE, HIGH), how), float)/255.


def cells(a, how):
    """One number for every square."""
    y = np.linspace(0, a.shape[0], N+1).astype(int)
    x = np.linspace(0, a.shape[1], N+1).astype(int)
    return np.array([[how(a[y[i]:y[i+1], x[j]:x[j+1]]) for j in range(N)] for i in range(N)])


def lab(rgb):
    c = np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)
    m = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
    t = c@m.T/np.array([.9505, 1., 1.089])
    f = np.where(t > .008856, np.cbrt(t), 7.787*t+16./116.)
    return np.stack([116.*f[..., 1]-16., 500.*(f[..., 0]-f[..., 1]), 200.*(f[..., 1]-f[..., 2])], -1)


def ramp(t):
    """From dark blue over green and yellow to red."""
    stops = np.array([(.05, .06, .22), (.10, .33, .62), (.12, .62, .55), (.60, .80, .25), (.99, .80, .16), (.95, .38, .12), (.70, .03, .10)])
    t = np.clip(t, 0., 1.)*(len(stops)-1)
    i = np.minimum(t.astype(int), len(stops)-2)
    return stops[i]+(stops[i+1]-stops[i])*(t-i)[..., None]


def sheet(name, left, right, words):
    font = ImageFont.truetype('arial.ttf', 22)
    im = Image.new('RGB', (2*WIDE+12, HIGH+40), (18, 18, 20))
    for k, (a, w) in enumerate(zip((left, right), words)):
        im.paste(Image.fromarray((np.clip(a, 0., 1.)*255.).astype(np.uint8)), (k*(WIDE+12), 40))
        ImageDraw.Draw(im).text((k*(WIDE+12)+8, 7), w, (235, 235, 230), font)
    im.save(name, quality=92)


def grid(a, much=.35):
    a = a.copy()
    y, x = (np.linspace(0, n, N+1).astype(int)[:-1] for n in a.shape[:2])
    for k in range(N):
        w = much if k % 10 else .9
        c = np.array([1., 1., 1.]) if k % 10 else np.array([1., .85, .1])
        a[y[k]] = a[y[k]]*(1.-w)+c*w
        a[:, x[k]] = a[:, x[k]]*(1.-w)+c*w
    return a


def options():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('picture')
    p.add_argument('photo')
    p.add_argument('out')
    p.add_argument('--depth', help='the picture with --nr-view depth')
    p.add_argument('--photo-depth', help='metres to everything in the photograph, as .npy')
    o = p.parse_args()
    if o.photo_depth and not o.depth:
        p.error('--photo-depth needs --depth to compare with')
    return o


def main():
    global HIGH
    o = options()
    (w, h), (pw, ph) = (Image.open(name).size for name in (o.picture, o.photo))
    if abs(w*ph/(h*pw)-1.) > .01:
        sys.exit(f'{w} x {h} and {pw} x {ph} have not the same shape')
    HIGH = max(round(WIDE*ph/pw), N)
    ours, theirs = load(o.picture), load(o.photo)
    out = o.out
    a, b = lab(ours), lab(theirs)
    mean = lambda q: cells(q, lambda c: c.reshape(-1, c.shape[-1]).mean(0))  # noqa: E731
    A, B = mean(a), mean(b)
    light = abs(A[..., 0]-B[..., 0])/40.
    hue = np.hypot(*np.moveaxis(A[..., 1:]-B[..., 1:], -1, 0))/30.
    busy = lambda q: cells(np.hypot(ndimage.sobel(q, 0), ndimage.sobel(q, 1)), np.mean)  # noqa: E731
    p, q = busy(a[..., 0]), busy(b[..., 0])
    work = abs(np.log2((p+6.)/(q+6.)))/2.
    heat = .40*light+.25*hue+.20*work
    deep = lambda q: cells(np.log2(np.maximum(q, .25)), np.median)  # noqa: E731
    D = E = None
    if o.depth:
        # see diagnostic() in shaders/nr_view.glsl
        code = load(o.depth, Image.NEAREST)[..., 0]
        mine = np.where(code > .99, 1.e5, 2.**(code*14.-2.))
        D = deep(mine)
    if o.photo_depth:
        far = np.load(o.photo_depth).astype(np.float32)
        yours = np.asarray(Image.fromarray(far).resize((WIDE, HIGH), Image.NEAREST))
        E = deep(yours)
        heat += .25*np.minimum(abs(D-E)/5., 1.)
    heat = np.clip(heat, 0., 1.)
    big = lambda q: np.asarray(Image.fromarray(q.astype(np.float32)).resize((WIDE, HIGH), Image.NEAREST))  # noqa: E731
    words = ('engine', 'photograph')
    sheet(out+'-grid.jpg', grid(ours), grid(theirs), words)
    tone = lambda q: ramp(1.-np.clip(np.log2(q)/12., 0., 1.))  # noqa: E731
    if D is not None:
        other = grid(theirs, .15) if E is None else grid(tone(yours), .15)
        sheet(out+'-depth.jpg', grid(tone(mine), .15), other, ('engine, exact: red 1 m, blue 4 km and the sky', 'photograph' if E is None else 'photograph, estimated'))
    glow = ramp(big(np.clip(heat/.6, 0., 1.)))
    grey = (theirs@LUMA)[..., None]*np.ones(3)
    sheet(out+'-heat.jpg', grid(.35*(ours@LUMA)[..., None]+.65*glow, .12), grid(.55*grey+.45*glow, .12), ('where they differ, over the engine: red most', 'the same over the photograph'))
    # The worst patches, and what is there in either.
    at, many = ndimage.label(ndimage.gaussian_filter(heat, .8) > max(np.quantile(heat, .88), .22))
    rows = []
    for k in range(1, many+1):
        on = at == k
        if on.sum() < 6:
            continue
        i, j = np.nonzero(on)
        row = dict(squares=int(on.sum()), score=round(float(heat[on].sum()), 2), columns=[int(j.min()), int(j.max())], rows=[int(i.min()), int(i.max())],
                   middle_in_photo=[int((j.mean()+.5)*pw/N), int((i.mean()+.5)*ph/N)], lighter=round(float((A-B)[on][:, 0].mean()), 1), redder=round(float((A-B)[on][:, 1].mean()), 1),
                   yellower=round(float((A-B)[on][:, 2].mean()), 1), busier=round(float(np.log2((p+6.)/(q+6.))[on].mean()), 2))
        for name, metres in (('engine_m', D), ('photo_m', E)):
            if metres is not None:
                row[name] = round(float(2.**np.median(metres[on])), 1)
        rows.append(row)
    rows.sort(key=lambda r: -r['score'])
    total = dict(heat=round(float(heat.mean()), 4), light=round(float(light.mean()*40.), 2), hue=round(float(hue.mean()*30.), 2), busy=round(float(work.mean()*2.), 3))
    if E is not None:
        total['depth_right'] = round(float((abs(D-E) < 1.).mean()), 3)
    Path(out+'.json').write_text(json.dumps(dict(total=total, patches=rows), indent=1), encoding='utf8')
    print(total)
    for r in rows[:14]:
        print(r)


if __name__ == '__main__':
    main()
