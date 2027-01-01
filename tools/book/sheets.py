"""Two skins without anything on them but a frame: the leaf for the lines of a menu, and
the wide sheet for whatever one sees while the game loads. They are cut, pricked and
worn like the leaf of the book (leaf.py) and framed like the maps.

    python tools/book/sheets.py [assets/book]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'map')]

import numpy as np  # noqa: E402
from scipy.ndimage import gaussian_filter  # noqa: E402

import skin  # noqa: E402
from pen import Sheet, drift  # noqa: E402

#: The name, how many pixels it has, how many of them are one step of the plan
#: (src/menu/book/store.rs), from the edge of the picture to that of the skin, from there
#: to the frame, and where it was folded.
SHEETS = {
    'menu': dict(size=(1240, 1550), step=2., room=26, frame=34, folds=(('y', 790),), seed=5107),
    'sheet': dict(size=(2240, 1260), step=1.4, room=26, frame=40, folds=(('x', 1120), ('y', 640)), seed=5233),
}


def cut(wide, high, room, seed):
    """How far each pixel lies from the edge of the skin, which a knife has cut by hand."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:high, :wide].astype('f4')

    def side(long):
        at = np.arange(long)
        out = room+6.*drift(rng, long, long/2.4)+1.6*drift(rng, long, 130.)+.5*drift(rng, long, 10.)
        for _ in range(4):
            out += (2.+6.*rng.random())*np.exp(-((at-long*rng.random())/(5.+12.*rng.random()))**2)
        return out.astype('f4')
    left, right = x-side(high)[:, None], wide-1-x-side(high)[:, None]
    top, low = y-side(wide)[None], high-1-y-side(wide)[None]
    far = np.minimum(np.minimum(left, right), np.minimum(top, low))
    rough = 1.+.06*skin.noise((high, wide), 40., seed+1, 3)
    for a, b, r in ((left, top, 34.), (right, top, 22.), (right, low, 58.), (left, low, 28.)):
        r = r*rough
        far = np.where((a < r) & (b < r), np.minimum(far, r-np.hypot(np.minimum(a-r, 0.), np.minimum(b-r, 0.))), far)
    return far


def frame(sheet, wide, high, at, step):
    """Two lines with a pale red band between them, and the pricks outside."""
    a, b, c, d = at, at, wide-at, high-at
    band = 4.2*step
    for p, q in (((a, b), (c, b)), ((a, d), (c, d)), ((a, b), (a, d)), ((c, b), (c, d))):
        across = (0., band) if p[1] == q[1] else (band, 0.)
        sheet.wash([(p[0]-across[0], p[1]-across[1]), (q[0]-across[0], q[1]-across[1]), (q[0]+across[0], q[1]+across[1]), (p[0]+across[0], p[1]+across[1])], 'pink', .36, .7)
        for k in (-1., 1.):
            sheet.stroke([(p[0]+k*across[0], p[1]+k*across[1]), (q[0]+k*across[0], q[1]+k*across[1])], wide=1.35*step, wobble=.6, press=(1., 1.), round_=False)
    for y in np.linspace(b+70*step, d-70*step, 9):
        for x in (a-13*step, c+13*step):
            sheet.dot(x+sheet.rng.normal()*step, y+sheet.rng.normal()*step, 1.7*step, dark=.9)


def draw(size, step, room, frame_, folds, seed):
    wide, high = size
    sheet = Sheet(wide, high, seed)
    frame(sheet, wide, high, room+frame_*step/1.4, step)
    far = cut(wide, high, room, seed)
    page = .6*skin.finish(sheet, seed, folds=folds, pad=(0, 0, 0, 0))[..., :3]+.4*skin.finish(sheet, seed, pad=(0, 0, 0, 0))[..., :3]
    # The edge has gathered the dirt of many hands.
    page = page*(1.-.20*np.exp(-np.maximum(far, 0.)/(9.*step)))[..., None]**np.array([1., 1.08, 1.25])
    cover = np.clip(far+.5, 0., 1.)
    down = int(3*step)
    dark = np.roll(gaussian_filter(cover, 7.*step), (down, down), (0, 1))
    # nothing of the shade is left where the picture ends
    y, x = np.mgrid[:high, :wide].astype('f4')
    rim = np.minimum(np.minimum(x, wide-1-x), np.minimum(y, high-1-y))
    dark *= np.clip(rim/(.8*room), 0., 1.)**1.5
    out = np.zeros((high, wide, 4), 'f4')
    out[..., 3] = .55*dark*(1.-cover)+cover
    out[..., :3] = page*cover[..., None]
    share = np.maximum(out[..., 3:], 1e-4)
    out[..., :3] = np.where(cover[..., None] > .999, page, np.clip(out[..., :3]/share, 0., 1.))
    return np.clip(out, 0., 1.)


def main(folder):
    for name, how in SHEETS.items():
        how = dict(how)
        out = draw(frame_=how.pop('frame'), **how)
        skin.save(out, Path(folder)/f'{name}.png')
        print(name, out.shape[1::-1], (Path(folder)/f'{name}.png').stat().st_size)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else HERE.parents[1]/'assets'/'book')
