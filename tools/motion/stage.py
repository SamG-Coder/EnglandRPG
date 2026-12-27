"""The motion studio: a stage with a green screen, on which every movement of
the game can be looked at by itself (docs/engineering/motion-studio.md).

Usage: python tools/motion/stage.py OUT_FOLDER [VILLAGE.json]

It writes stage.json, stage.bin and stage.maps, a scene like any other one. The
game runs on it as it does everywhere, so whatever is put right here is put
right in the game. People walk from west to east past slopes of 5, 10, 15, 20
and 27 degrees, over two that fall sideways, over broken ground, up and down
steps, and into a pool. From the south one sees all of it before the green.
The ripples of the pool are those of the village's pond.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

PITCH = .0625
LOW, HIGH = np.array([-14., -9.]), np.array([158., 5.])
# Half the breadth of whatever one walks on, and where the green stands.
HALF, SCREEN, TALL = 1.6, 4., 9.
RUN, TOP, GAP = 6., 2.5, 3.
ANGLES = (5., 10., 15., 20., 27.)
WATER, DEEP = -.12, 1.75
POND = 'Pond | water over the southern bed'
GREY, GREEN = (.17, .17, .175), (.035, .34, .075)


# The sun, as every scene under the sky has it: a square far away.
LIGHT = [[1536., -2048., 2048.], [20., 15., 0.], [9., -12., -18.75], [18000., 15250., 12000.]]


def smooth(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


def unit(v):
    return v/np.linalg.norm(v)


def layout():
    """Where each stretch begins and ends along the stage."""
    rows, x = [dict(name='level', at=[-12., 8.])], 8.
    for angle in ANGLES:
        long = 2.*RUN+TOP
        rows.append(dict(name=f'slope-{angle:g}', at=[x, x+long], angle=angle))
        x += long+GAP
    for angle in (10., -20.):
        rows.append(dict(name=f'across-{abs(angle):g}', at=[x, x+7.], angle=angle))
        x += 7.+GAP
    rows.append(dict(name='broken', at=[x, x+8.]))
    x += 8.+GAP
    rows.append(dict(name='steps', at=[x, x+7.], rise=.17, tread=.32, count=6))
    x += 7.+GAP
    rows.append(dict(name='pool', at=[x, x+18.]))
    return rows


def ground(rows, x, y):
    """How high the stage is. Beside a slope it falls to the level floor."""
    z = np.zeros(np.broadcast_shapes(x.shape, y.shape))
    lane = np.abs(y) <= HALF
    for row in rows:
        a, b = row['at']
        here = (x > a) & (x < b) & lane
        kind = row['name'].split('-')[0]
        if kind == 'slope':
            high = np.clip(np.minimum(x-a, b-x), 0., RUN)*np.tan(np.radians(row['angle']))
        elif kind == 'across':
            # It turns over within a metre and a half, so that one walks onto it.
            ease = smooth(np.minimum(x-a, b-x)/1.5)
            grade = np.tan(np.radians(row['angle']))
            high = ease*(y*grade+HALF*abs(grade))
        elif kind == 'broken':
            ease = smooth(np.minimum(x-a, b-x)/.6)
            high = ease*(.05+.035*np.sin(3.1*x+1.7*np.sin(2.3*y))+.022*np.sin(7.3*x-4.1*y))
        elif kind == 'steps':
            up = np.minimum(np.floor((x-a)/row['tread'])+1., np.floor((b-x)/row['tread'])+1.)
            high = np.clip(up, 0., row['count'])*row['rise']
        elif kind == 'pool':
            here = (x > a) & (x < b) & (np.abs(y) <= 3.)
            high = -DEEP*smooth(np.minimum(x-a, b-x)/7.)*smooth((3.-np.abs(y))/.5)
        else:
            continue
        z = np.where(here, high, z)
    return z


def quads(rows, cols):
    i, j = np.meshgrid(np.arange(rows-1), np.arange(cols-1), indexing='ij')
    q = (i*cols+j).ravel()
    return np.concatenate([np.stack([q, q+1, q+cols+1], 1), np.stack([q, q+cols+1, q+cols], 1)])


def corners(points, normals, colour, rough=.8, shine=.038):
    v = np.zeros((len(points), 16), '<f4')
    v[:, :3], v[:, 3], v[:, 4:7], v[:, 7] = points, rough, normals, shine
    v[:, 8:11], v[:, 14] = colour, -1.
    return v


def lined():
    """One metre of the floor: a line round it, and finer ones each quarter."""
    n = 1024
    s = np.minimum(np.arange(n)+.5, n-np.arange(n)-.5)/n
    fine = np.abs((np.arange(n)+.5)/n*4.-np.rint((np.arange(n)+.5)/n*4.))/4.
    strong = 1.-smooth((s-.006)/.002)
    weak = .4*(1.-smooth((fine-.003)/.0015))
    line = np.maximum(strong, weak)
    ink = np.maximum(line[:, None], line[None])
    base = np.ones((n, n, 4), np.uint8)*255
    base[..., :3] = (255*(.42+.58*ink))[..., None]
    normal = np.full((n, n, 4), (128, 128, 255, 255), np.uint8)
    surface = np.full((n, n, 4), (255, 210, 0, 255), np.uint8)
    return np.concatenate([np.array([n, n], '<u4'), *(it.reshape(-1, 4).view('<u4').ravel() for it in (base, normal, surface))])


def ripples(village):
    """One corner of the village's water, and the map of its ripples."""
    head = json.loads(village.read_text(encoding='utf8'))
    first = 0
    for part in head['parts']:
        if part['name'] == POND:
            break
        first += part['triangles']
    with village.with_suffix('.bin').open('rb') as file:
        file.seek(64*head['vertices']+12*first)
        corner, = struct.unpack('<I', file.read(4))
        file.seek(64*corner)
        own = np.frombuffer(file.read(64), '<f4')
    with village.with_suffix('.maps').open('rb') as file:
        file.seek(4*int(own[14]))
        size = np.frombuffer(file.read(8), '<u4')
        words = np.frombuffer(file.read(12*int(size[0])*int(size[1])), '<u4')
    return own, np.concatenate([size, words])


def make(folder, village):
    rows = layout()
    size = np.rint((HIGH-LOW)/PITCH).astype(int)+1
    x, y = (LOW[k]+PITCH*np.arange(size[k]) for k in range(2))
    z = np.rint(1000.*ground(rows, x[None], y[:, None]))/1000.
    parts, bins, faces, count = [], [], [], 0

    def add(name, v, t, role='surface'):
        nonlocal count
        parts.append(dict(name=name, triangles=len(t), role=role))
        bins.append(v)
        faces.append((t+count).astype('<u4'))
        count += len(v)

    # The floor is one sheet, with the light of each face for itself where it
    # turns sharply.
    px, py = np.meshgrid(x, y)
    p = np.stack([px, py, z], -1).reshape(-1, 3)
    t = quads(size[1], size[0])
    a, b, c = (p[t[:, k]] for k in range(3))
    n = np.cross(b-a, c-a)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    # Corners with one normal are kept once.
    key = np.concatenate([np.stack([t[:, k], *np.rint(200.*n).astype(int).T], 1) for k in range(3)])
    rows_, first, same = np.unique(key, axis=0, return_index=True, return_inverse=True)
    v = corners(p[rows_[:, 0]], np.tile(n, (3, 1))[first], GREY, .72)
    v[:, 12:14] = v[:, :2]
    v[:, 14] = 0.
    v[:, 8:11] = np.array(GREY)/.42
    add('Stage | grey floor', v, same.reshape(3, -1).T)

    def sheet(name, at, u, w, colour, rough):
        at, u, w = map(np.array, (at, u, w))
        n = np.cross(u, w)
        q = np.array([at, at+u, at+u+w, at+w])
        add(name, corners(q, np.tile(unit(n), (4, 1)), colour, rough), np.array([[0, 1, 2], [0, 2, 3]]))

    long = HIGH[0]-LOW[0]
    sheet('Stage | green screen', (LOW[0], SCREEN, -.01), (long, 0., 0.), (0., 0., TALL), GREEN, .95)
    sheet('Stage | green end', (HIGH[0]-.1, LOW[1], -.01), (0., SCREEN-LOW[1], 0.), (0., 0., TALL), GREEN, .95)
    sheet('Stage | green start', (LOW[0]+.1, SCREEN, -.01), (0., LOW[1]-SCREEN, 0.), (0., 0., TALL), GREEN, .95)

    maps = [lined()]
    pool = next(row for row in rows if row['name'] == 'pool')
    own, water = ripples(village)
    start = -(-len(maps[0])//16)*16
    maps += [np.zeros(start-len(maps[0]), '<u4'), water]
    a, b = pool['at']
    u, w = np.arange(a-.1, b+.11, .1), np.arange(-3.1, 3.11, .1)
    gx, gy = np.meshgrid(u, w)
    at = np.stack([gx, gy, np.full(gx.shape, WATER)], -1).reshape(-1, 3)
    v = corners(at, np.tile((0., 0., 1.), (len(at), 1)), own[8:11], 0.)
    v[:, 7] = (.30-np.clip(WATER-ground(rows, at[:, 0], at[:, 1]), 0., .3))/.40
    v[:, 12:14], v[:, 14], v[:, 15] = at[:, :2]/2.14, start, own[15]
    add('Stage | water', v, quads(len(w), len(u)))

    mid, u, w, _ = map(np.array, LIGHT)
    v = corners(np.array([mid-u-w, mid+u-w, mid+u+w, mid-u+w]), np.tile(unit(np.cross(u, w)), (4, 1)), 0., 1.)
    v[:, 8:12] = 1.
    add('Emitter', v, np.array([[0, 1, 2], [0, 2, 3]]), 'emitter')

    # The shore is where the bed goes below the water.
    step = .02
    line = np.arange(a, b, step)
    wet = line[ground(rows, line, np.zeros(1)) < WATER]
    side = np.arange(0., 3., step)
    shore = []
    for s in np.linspace(wet[0], wet[-1], 60):
        under = side[ground(rows, np.full(1, s), side) < WATER]
        shore.append((s, under[-1] if len(under) else .01))
    outline = [[float(s), float(-d)] for s, d in shore]+[[float(s), float(d)] for s, d in shore[::-1]]
    deep = []
    xs = np.arange(a, b, .5)
    for k in range(-6, 6):
        sunk = [s for s in xs if WATER-ground(rows, np.array([s+.25]), np.array([.5*k+.25]))[0] > .9]
        if sunk:
            deep.append([float(sunk[0]), .5*k, float(sunk[-1]+.5), .5*k+.5])

    edge = .3
    walls = [[LOW[0], SCREEN-.05, HIGH[0], SCREEN+.4], [LOW[0], LOW[1], LOW[0]+edge, HIGH[1]], [HIGH[0]-edge, LOW[1], HIGH[0], HIGH[1]]]
    site = dict(place='way', stands=[0., 0., 0.], lower=LOW.tolist(), pitch=PITCH, shape=size.tolist(),
                height_mm=np.rint(1000.*z).astype(int).ravel().tolist(), barriers=walls, open=True,
                waters=[dict(outline=outline, levels=[[.5*(a+b), 0., WATER]])], deep=deep)
    v, t = np.concatenate(bins).astype('<f4'), np.concatenate(faces)
    head = dict(version=1, eye=[-9., 0., 1.6], aim=[0., 0., 1.4], fov=60.,
                light=LIGHT, vertices=len(v), triangles=len(t), maps=True, parts=parts, site=site)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/'stage.bin').open('wb') as file:
        v.tofile(file)
        t.tofile(file)
    np.concatenate(maps).astype('<u4').tofile(folder/'stage.maps')
    (folder/'stage.json').write_text(json.dumps(head), encoding='utf8')
    (folder/'layout.json').write_text(json.dumps(dict(half=HALF, water=WATER, rows=rows), indent=1), encoding='utf8')
    print(f'{len(v)} corners, {len(t)} faces', *(f"{r['name']} {r['at'][0]:g}..{r['at'][1]:g}" for r in rows), sep='\n')


if __name__ == '__main__':
    where = Path(sys.argv[1])
    make(where, Path(sys.argv[2] if len(sys.argv) > 2 else 'out/holding/village.json'))
