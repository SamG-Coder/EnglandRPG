"""Where the ground along the road is sharp: a heat map of the road laid straight,
and a list of the worst places.

python tools/way/heat.py out/way/way.json out/way/heat.png [--from 0 --to 1476]

Every row of the picture shows ROW metres of the road, seen from above, with the
village at the left and York at the right and WIDE metres on both sides of the
middle. Grey is the shape of the ground. The upper strip of a row colours every
face steeper than STEEP, the lower one every edge where two faces meet at more
than FOLD. What is red in both is a pleat or a slit and not a bank.
"""
from argparse import ArgumentParser
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import way  # noqa: E402
from check_terrain import load_scene  # noqa: E402

ROW, WIDE, CELL = 250., 12., .125
STEEP, WORST = 42., 75.         # degrees of a face
FOLD, SHARP = 35., 90.          # degrees between two faces
# pale to dark red, for eyes that see no green too
SCALE = np.array([[255, 214, 170], [253, 158, 96], [232, 84, 48], [176, 20, 30], [92, 0, 24]], float)


def measure(xyz, tri):
    """The steepness of every face in degrees, its middle, and for every edge
    inside the ground its middle and the angle between its two faces."""
    a, b, c = xyz[tri].astype(float).transpose(1, 0, 2)
    normal = np.cross(b-a, c-a)
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]
    steep = np.degrees(np.arccos(np.clip(normal[:, 2], -1., 1.)))
    lo, hi = tri.ravel().astype(np.int64), tri[:, [1, 2, 0]].ravel().astype(np.int64)
    key = np.minimum(lo, hi)*len(xyz)+np.maximum(lo, hi)
    order = np.argsort(key, kind='stable')
    hit = np.flatnonzero(np.diff(key[order]) == 0)
    ia, ib = order[hit], order[hit+1]
    fold = np.degrees(np.arccos(np.clip((normal[ia//3]*normal[ib//3]).sum(1), -1., 1.)))
    return (a+b+c)/3., steep, normal, (xyz[lo[ia]]+xyz[hi[ia]])/2., fold


def strip(points, values, start, end):
    """The largest value in every cell of a stretch of the road."""
    off, run = way.ROAD.near(points[:, 0], points[:, 1])
    out = np.zeros((int(2.*WIDE/CELL), int(np.ceil((end-start)/CELL))))
    i, j = ((WIDE-off)/CELL).astype(int), ((run-start)/CELL).astype(int)
    on = (abs(off) < WIDE) & (run >= start) & (run < end) & (i >= 0) & (i < out.shape[0]) & (j < out.shape[1])
    np.maximum.at(out, (i[on], j[on]), values[on])
    # The cells of the ground are as large as those of the picture, so some stay empty.
    around = np.pad(out, 1)
    most = np.max([around[1+y:around.shape[0]-1+y, 1+x:around.shape[1]-1+x] for y in (-1, 0, 1) for x in (-1, 0, 1)], 0)
    return np.where(out > 0., out, most)


def heat(grey, values, low, high):
    t = np.clip((values-low)/(high-low), 0., 1.)*(len(SCALE)-1)
    k = np.minimum(t.astype(int), len(SCALE)-2)
    colour = SCALE[k]+(t-k)[..., None]*(SCALE[k+1]-SCALE[k])
    return np.where((values > low)[..., None], colour, grey[..., None])


def places(steep, fold, start, count=40, apart=6.):
    """The worst places, each with how much of it is too steep or folded."""
    hot = (steep > 60.)*1.+(fold > 60.)*1.
    size = int(apart/CELL)
    rows, cols = (int(np.ceil(n/size)) for n in hot.shape)
    full = np.zeros((rows*size, cols*size))
    full[:hot.shape[0], :hot.shape[1]] = hot
    sums = full.reshape(rows, size, cols, size).sum((1, 3))*CELL*CELL
    out = []
    for k in np.argsort(-sums, axis=None)[:count]:
        i, j = np.unravel_index(k, sums.shape)
        if sums[i, j] < .1:
            break
        part = np.s_[i*size:(i+1)*size, j*size:(j+1)*size]
        out.append((start+(j+.5)*apart, WIDE-(i+.5)*apart, sums[i, j], steep[part].max(), fold[part].max()))
    return out


def picture(rows, first, last):
    """All rows below each other, with a scale of metres and of colours."""
    top, gap = 60, 46
    high, wide = rows[0][0].shape[0], max(r[0].shape[1] for r in rows)
    out = Image.new('RGB', (wide+20, top+len(rows)*(2*high+gap)), 'white')
    pen = ImageDraw.Draw(out)
    pen.text((10, 8), f'The road from {first:.0f} m to {last:.0f} m, {WIDE:.0f} m to each side', fill='black', font_size=24)
    for k, (name, low, highest) in enumerate((('steep faces', STEEP, WORST), ('folds', FOLD, SHARP))):
        x = 760+k*560
        pen.text((x, 8), f'{name}  {low:.0f}°', fill='black', font_size=22)
        bar = heat(np.zeros((22, 180)), np.tile(np.linspace(low+.01, highest, 180), (22, 1)), low, highest)
        out.paste(Image.fromarray(bar.astype('u1')), (x+190, 10))
        pen.text((x+378, 8), f'{highest:.0f}° and more', fill='black', font_size=22)
    for n, (a, b, start) in enumerate(rows):
        y = top+n*(2*high+gap)
        out.paste(Image.fromarray(a.astype('u1')), (10, y))
        out.paste(Image.fromarray(b.astype('u1')), (10, y+high+4))
        for m in range(int(np.ceil(start/10.)*10), int(start+a.shape[1]*CELL)+1, 10):
            x = 10+int((m-start)/CELL)
            pen.line((x, y+2*high+4, x, y+2*high+(16 if m % 50 == 0 else 10)), fill='black', width=2)
            if m % 50 == 0:
                pen.text((x+4, y+2*high+8), f'{m} m', fill='black', font_size=22)
    return out


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('scene', type=Path)
    parser.add_argument('picture', type=Path)
    parser.add_argument('--from', dest='first', type=float, default=0.)
    parser.add_argument('--to', dest='last', type=float, default=float(way.LENGTH))
    parser.add_argument('--shift', type=float, nargs=2, default=(0., 0.), help='from the frame of the scene to that of the road')
    args = parser.parse_args()
    xyz, tri, _, _ = load_scene(args.scene, 'Ground')
    xyz = xyz.astype(float)+[*args.shift, 0.]
    off, _ = way.ROAD.near(xyz[:, 0], xyz[:, 1])
    tri = tri[(abs(off) < WIDE+1.)[tri].all(1)]
    middle, steep, normal, edge, fold = measure(xyz, tri)
    light = np.array([-.45, .55, .70])
    grey = 60.+170.*np.clip(normal@light/np.linalg.norm(light), 0., 1.)
    rows, worst = [], []
    for start in np.arange(args.first, args.last, ROW):
        end = min(start+ROW, args.last)
        shade, a, b = (strip(p, v, start, end) for p, v in ((middle, grey), (middle, steep), (edge, fold)))
        # Farther off the cells of the ground are larger than those of the picture.
        shade = shade[tuple(distance_transform_edt(shade <= 0., return_distances=False, return_indices=True))]
        rows.append((heat(shade, a, STEEP, WORST), heat(shade, b, FOLD, SHARP), start))
        worst += places(a, b, start)
    picture(rows, args.first, args.last).save(args.picture)
    worst.sort(key=lambda p: -p[2])
    print(f'{len(worst)} places')
    for run, side, much, most, bent in worst[:40]:
        at, d = way.ROAD.at(np.array([run]))
        x, y = at[0]+side*np.array([-d[0][1], d[0][0]])
        print(f'{run:7.0f} m {side:+5.0f}   {much:6.2f} m2   face {most:4.0f}°  fold {bent:4.0f}°   at {x:8.1f} {y:8.1f}')


if __name__ == '__main__':
    main()
