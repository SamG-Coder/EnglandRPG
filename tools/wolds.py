"""Reduce four Environment Agency DTM tiles for the hills beyond the atlas.

Place the SE8060, SE8560, SE8065 and SE8565 downloads in one directory.
The longer original filename SE86se.zip is also accepted for atlas users.
Run python tools/wolds.py --from-tiles DIRECTORY and python tools/wolds.py.
Add --detail to either command for the nested survey instead of the 20 m grid.
The export and the game require no network access.
"""
import argparse
import base64
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile
import zlib

import numpy as np

TARGET = Path(__file__).resolve().parents[1]/'fixtures/holding/wolds.json'
TILES = (
    ('SE8060', 'sw', 480000, 465000, '6ff06ad1de3bef749cc374bc834684b0fb0bbc7604b7e53c7b8d3bb111d969fe'),
    ('SE8560', 'se', 485000, 465000, '7e3f6898ac40d2820ca669f5380a781bf55988e449916ce69936ff022fa5acd9'),
    ('SE8065', 'nw', 480000, 470000, 'f224c18e94020a4799c0d492377862eb86469ada3cda9cee1487e1b1c5438dbd'),
    ('SE8565', 'ne', 485000, 470000, 'd9a0208e940c51e5e489021d450944e9e8ca4d96307abe4259ba35199e47f758'),
)
BASE = 'https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/'
GRID = dict(centre=[485876.5, 464434.5], pitch=20, half=4000, samples=401,
            projection='EPSG:27700', datum='ODN', rows='south to north', box=17,
            sources={BASE+k: digest for k, _, _, _, digest in TILES},
            credit='Environment Agency 2022. Contains public sector information '
                   'licensed under the Open Government Licence v3.0.')
DETAIL = TARGET.with_name('wolds-detail.json')
# (metres per sample, last full-weight coordinate, outer coordinate).
# Squares centred on the same pixel. The entire atlas fits in the first.
TIERS = ((1, 544, 576), (2, 1000, 1064), (4, 2000, 2128), (8, 4000, 4000))
DATUM_CM = 15310
DETAIL_HASH = 'dd70aa17617472526097c51ba78bc464b4cfb1676ebc3adbbeb5f021196c4a4a'


def _tile(directory, key, quadrant, west, north, digest):
    from PIL import Image
    path = directory/(key+'.zip')
    if key == 'SE8560' and not path.exists():
        path = directory/'SE86se.zip'
    with zipfile.ZipFile(path) as archive:
        raw = archive.read('SE86'+quadrant+'_DTM_1m.tif')
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Different terrain source revision at '+key)
    with Image.open(io.BytesIO(raw)) as image:
        tags = image.tag_v2
        keys = {k: v for k, _, _, v in zip(*[iter(tags[34735][4:])]*4)}
        if (image.size != (5000, 5000) or image.mode != 'F' or keys[3072] != 27700
                or keys[1025] != 1 or tags[33550][:2] != (1., 1.)
                or tags[33922][:5] != (0., 0., 0., west, north)):
            raise ValueError('Unexpected tile orientation at '+key)
        tile = np.asarray(image)
        if not np.all((tile > 0.) & (tile < 350.)):
            raise ValueError('Missing or implausible ground at '+key)
        return tile


def build(directory):
    # Centre on the same pixel as the indoor and walkable survey. Use an
    # odd support so each measurement straddles the grid point evenly.
    axis = np.arange(-GRID['half'], GRID['half']+1, GRID['pitch'])
    gx = int(GRID['centre'][0])+axis
    gy = int(GRID['centre'][1])+axis
    r = GRID['box']//2
    data = np.zeros((len(axis), len(axis)), dtype='f8')
    count = np.zeros_like(data, dtype=np.int32)
    for source in TILES:
        _, _, west, north, _ = source
        tile = _tile(directory, *source)
        # A support may cross either or both tile boundaries.
        for iy in range(-r, r+1):
            y = north-1-gy-iy
            valid_y = np.flatnonzero((0 <= y) & (y < 5000))
            for ix in range(-r, r+1):
                x = gx+ix-west
                valid_x = np.flatnonzero((0 <= x) & (x < 5000))
                at = np.ix_(valid_y, valid_x)
                data[at] += tile[np.ix_(y[valid_y], x[valid_x])]
                count[at] += 1
        del tile
    if np.any(count != GRID['box']**2):
        raise ValueError('Missing or overlapping survey cells')
    cm = np.rint(100.*data/count).astype('<u2')
    differences = np.diff(cm, axis=1, prepend=np.zeros_like(cm[:, :1])).astype('<u2')
    return dict(GRID, grid_sha256=sha256(cm).hexdigest(),
                delta_cm=base64.b64encode(zlib.compress(differences, 9)).decode('ascii'))


def load(path=TARGET):
    data = json.loads(path.read_text('ascii'))
    if any(data.get(k) != v for k, v in GRID.items()):
        raise ValueError('Incompatible Wolds grid')
    diff = zlib.decompress(base64.b64decode(data['delta_cm'], validate=True))
    cm = np.frombuffer(diff, '<u2').reshape((GRID['samples'],)*2).cumsum(axis=1, dtype='<u2')
    if sha256(cm).hexdigest() != data['grid_sha256']:
        raise ValueError('Wolds grid checksum failed')
    return cm*.01


def mosaic(directory):
    """Join raw pixel centres before filtering, with support beyond every edge."""
    # Also include the eight cells needed for checking the legacy box filter.
    radius = GRID['half'] + GRID['box']//2
    size = 2*radius+1
    ground = np.full((size, size), np.nan, dtype='f4')
    x, y = (int(c)-radius for c in GRID['centre'])
    for source in TILES:
        _, _, west, north, _ = source
        tile = _tile(directory, *source)
        south = north-len(tile)
        i, j = max(west, x), max(south, y)
        k, l = min(west+len(tile), x+size), min(north, y+size)
        patch = ground[j-y:l-y, i-x:k-x]
        if np.isfinite(patch).any():
            raise ValueError('Overlapping terrain tiles')
        patch[:] = tile[north-l:north-j, i-west:k-west][::-1]
        del tile
    if not np.isfinite(ground).all():
        raise ValueError('Incomplete terrain mosaic')
    return ground


def _filtered(source, pitch, half):
    """Sample a separable tent of radius pitch. All sums precede rounding."""
    centre = len(source)//2
    start, stop = centre-half, centre+half+1
    count = 2*half//pitch+1
    sums = np.zeros((count, count), dtype='f8')
    # Bound the temporary array even for the 8 km layer.
    for first in range(0, count, 64):
        last = min(count, first+64)
        y = start+first*pitch-(pitch-1)
        rows = source[y:start+last*pitch]
        across = np.zeros((len(rows), count), dtype='f8')
        for dx in range(1-pitch, pitch):
            across += np.multiply(rows[:, start+dx:stop+dx:pitch], pitch-abs(dx), dtype='f8')
        for dy in range(1-pitch, pitch):
            here = pitch-1+dy
            sums[first:last] += across[here:here+(last-first)*pitch:pitch]*(pitch-abs(dy))
    return np.rint(sums*(100./pitch**4)).astype('<u2')


def _header():
    info = {k: GRID[k] for k in ('centre', 'projection', 'datum', 'rows', 'sources')}
    info.update(version=1, origin_height_cm=DATUM_CM,
                credit='© Environment Agency copyright and/or database right 2022. '
                       'All rights reserved. Contains public sector information licensed '
                       'under the Open Government Licence v3.0.',
                licence='https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/',
                filter='Separable tent with radius equal to sample pitch, rounded to centimetres',
                encoding='zlib stream of mixed first differences modulo 65536, little endian uint16',
                levels=[dict(pitch=p, full=full, half=half, samples=2*half//p+1)
                        for p, full, half in TIERS])
    return info


def build_detail(ground):
    """Store differences across both axes, with each level independently based."""
    raw = bytearray()
    check = sha256()
    for pitch, _, half in TIERS:
        cm = _filtered(ground, pitch, half)
        check.update(cm)
        cm[:, 1:] -= cm[:, :-1]
        cm[1:] -= cm[:-1]
        raw.extend(cm.tobytes())
    return dict(_header(), grid_sha256=check.hexdigest()), zlib.compress(raw, 9)


def load_detail(path=DETAIL):
    """Verify and unpack the absolute height of every pixel in centimetres."""
    header = json.loads(path.read_text('utf-8'))
    if header != dict(_header(), grid_sha256=DETAIL_HASH):
        raise ValueError('Incompatible detail survey')
    lengths = [level['samples'] for level in header['levels']]
    size = 2*sum(n*n for n in lengths)
    stream = zlib.decompressobj()
    with path.with_suffix('.bin').open('rb') as f:
        payload = f.read(size*2)
    raw = stream.decompress(payload, size+1)
    if len(raw) != size or not stream.eof or stream.unused_data:
        raise ValueError('Incorrect detail survey size')
    grids = []
    check = sha256()
    offset = 0
    for n in lengths:
        cm = np.frombuffer(raw, '<u2', n*n, offset).reshape(n, n)
        cm = cm.cumsum(axis=0, dtype='<u2').cumsum(axis=1, dtype='<u2')
        check.update(cm)
        grids.append(cm)
        offset += cm.nbytes
    if check.hexdigest() != DETAIL_HASH:
        raise ValueError('Detail survey checksum failed')
    return grids


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--from-tiles', type=Path)
    p.add_argument('--detail', action='store_true')
    args = p.parse_args()
    if args.detail:
        if args.from_tiles:
            record, blob = build_detail(mosaic(args.from_tiles))
            if record['grid_sha256'] != DETAIL_HASH:
                raise ValueError('Unreviewed survey revision '+record['grid_sha256'])
            DETAIL.with_suffix('.bin').write_bytes(blob)
            DETAIL.write_text(json.dumps(record, indent=2, ensure_ascii=False)+'\n',
                              encoding='utf-8', newline='\n')
        for (pitch, _, _), cm in zip(TIERS, load_detail()):
            print(pitch, 'm', cm.shape, 'ODN range', cm.min()*.01, cm.max()*.01)
        print('Grid', DETAIL_HASH)
        raise SystemExit
    if args.from_tiles:
        record = build(args.from_tiles)
        TARGET.write_text(json.dumps(record, separators=(',', ':'))+'\n', encoding='ascii', newline='\n')
    z = load()
    print(z.shape, 'elevation range', z.min(), z.max(), 'centre', z[200, 200])
    print('Grid', sha256(np.rint(z*100.).astype('<u2')).hexdigest())
