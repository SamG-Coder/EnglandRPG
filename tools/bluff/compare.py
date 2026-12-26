"""The engine's picture against the photograph, square by square.

    python -X utf8 tools/bluff/compare.py PICTURE DEPTH PHOTO OUT

DEPTH is the engine's picture with --nr-view depth. Both pictures are cut into
100 by 100 squares. Every square is judged by its light, its colour, how busy it
is and how far away it is. OUT-grid.jpg has the grid over both, OUT-depth.jpg the
depth of both, OUT-heat.jpg where they differ, and OUT.json the worst patches
with the thing that stands there. How far away things are in the photograph is an
estimate: it follows from its camera, the shape of the ground and the places where
the stems meet it, see view.py."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from scipy.interpolate import NearestNDInterpolator

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1]/'city'), str(Path(__file__).parents[1])]
import spur  # noqa: E402
import view  # noqa: E402

N, CELL = 100, 12
WIDE, HIGH = N*CELL, N*CELL*3//4
LUMA = np.array([.2126, .7152, .0722])


def load(path, how=Image.LANCZOS):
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


def seen_far(rgb):
    """An estimate of how far everything in the photograph is, in metres."""
    px = (np.arange(WIDE)+.5)*2000./WIDE
    py = (np.arange(HIGH)+.5)*1500./HIGH
    far = np.full((HIGH, WIDE), 1.e5)
    X, Y = np.meshgrid(px, py)
    d = view.rays(X.ravel(), Y.ravel()).reshape(HIGH, WIDE, 3)
    long = np.linalg.norm(d, axis=-1)
    # the shore and the ridge behind it, then the river, then the ground
    edge = np.interp(px, *np.array(view.EDGE, float).T[:2])
    crest = np.interp(px, *np.array(view.RIDGE, float).T[:2])
    shore = view.HORIZON+36.
    far[Y > crest[None]] = 1500.
    down = -d[..., 2]/long
    water = (Y > shore) & (down > 1.e-3)
    far[water] = np.minimum((view.EYE+29.)/down[water], 1500.)
    on = Y > edge[None]
    # The ground is smooth, so every tenth point is enough.
    few = (d/long[..., None])[5::10, 5::10].reshape(-1, 3)
    few = few[few[:, 2] < -.02]
    t = np.geomspace(.8, 14., 90)
    at = few[:, None]*t[None, :, None]
    under = at[..., 2]+view.EYE < spur.height(at[..., 0], at[..., 1])
    reach = np.where(under.any(1), t[np.argmax(under, 1)], 14.)
    near = NearestNDInterpolator(few, reach)
    far[on] = near(d[on]/long[on][:, None])
    # dark things before a light background are wood: as deep as the next foot
    y = rgb@LUMA
    wood = (y < .36) & ~on & (y < ndimage.uniform_filter(y, 41)*1.05)
    im = Image.new('F', (WIDE, HIGH), 0.)
    for s in sorted(view.STEMS, key=lambda s: -s.axis()[0][0][1]):
        depth = float(s.axis()[0][0][1])
        q = [(a*WIDE/2000., b*HIGH/1500.) for a, b, _ in s.line]
        w = max(int(np.median(s.line[:, 2])*WIDE/2000.), 2)
        ImageDraw.Draw(im).line(q, fill=depth, width=w)
    stems = np.asarray(im)
    stems = np.where(stems > 0., stems*long/np.maximum(d[..., 1], .2), 0.)
    # The ridge is as dark as wood.
    wood &= (Y < crest[None]-6.) | (Y > shore+6.)
    far = np.where(wood, np.minimum(far, 12.), far)
    return np.where((stems > 0.) & (y < .42), stems, far)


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


def main():
    ours, theirs = load(sys.argv[1]), load(sys.argv[3])
    code = load(sys.argv[2], Image.NEAREST)[..., 0]
    out = sys.argv[4]
    mine = np.where(code > .99, 1.e5, 2.**(code*14.-2.))
    yours = seen_far(theirs)
    a, b = lab(ours), lab(theirs)
    mean = lambda q: cells(q, lambda c: c.reshape(-1, c.shape[-1]).mean(0))  # noqa: E731
    A, B = mean(a), mean(b)
    light = abs(A[..., 0]-B[..., 0])/40.
    hue = np.hypot(*np.moveaxis(A[..., 1:]-B[..., 1:], -1, 0))/30.
    busy = lambda q: cells(np.hypot(ndimage.sobel(q, 0), ndimage.sobel(q, 1)), np.mean)  # noqa: E731
    p, q = busy(a[..., 0]), busy(b[..., 0])
    work = abs(np.log2((p+6.)/(q+6.)))/2.
    deep = lambda q: cells(np.log2(q), np.median)  # noqa: E731
    D, E = deep(mine), deep(yours)
    depth = np.minimum(abs(D-E)/5., 1.)
    heat = np.clip(.40*light+.25*hue+.20*work+.25*depth, 0., 1.)
    big = lambda q: np.asarray(Image.fromarray(q.astype(np.float32)).resize((WIDE, HIGH), Image.NEAREST))  # noqa: E731
    words = ('engine', 'photograph')
    sheet(out+'-grid.jpg', grid(ours), grid(theirs), words)
    tone = lambda q: ramp(1.-np.clip(np.log2(q)/12., 0., 1.))  # noqa: E731
    sheet(out+'-depth.jpg', grid(tone(mine), .15), grid(tone(yours), .15), ('engine, exact depth: red 1 m, blue the far shore and the sky', 'photograph, estimated depth'))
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
        rows.append(dict(squares=int(on.sum()), score=round(float(heat[on].sum()), 2), columns=[int(j.min()), int(j.max())], rows=[int(i.min()), int(i.max())],
                         middle_in_photo=[int((j.mean()+.5)*20), int((i.mean()+.5)*15)], lighter=round(float((A-B)[on][:, 0].mean()), 1), redder=round(float((A-B)[on][:, 1].mean()), 1),
                         yellower=round(float((A-B)[on][:, 2].mean()), 1), busier=round(float(np.log2((p+6.)/(q+6.))[on].mean()), 2), ours_m=round(float(2.**np.median(D[on])), 1), photo_m=round(float(2.**np.median(E[on])), 1)))
    rows.sort(key=lambda r: -r['score'])
    total = dict(heat=round(float(heat.mean()), 4), light=round(float(light.mean()*40.), 2), hue=round(float(hue.mean()*30.), 2), busy=round(float(work.mean()*2.), 3), depth_right=round(float((abs(D-E) < 1.).mean()), 3))
    Path(out+'.json').write_text(json.dumps(dict(total=total, patches=rows), indent=1), encoding='utf8')
    print(total)
    for r in rows[:14]:
        print(r)


main()
