"""Reduce four Environment Agency DTM tiles for the hills beyond the atlas.

Place the SE8060, SE8560, SE8065 and SE8565 downloads in one directory.
The longer original filename SE86se.zip is also accepted for atlas users.
Run python tools/wolds.py --from-tiles DIRECTORY and python tools/wolds.py.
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


def build(directory):
    from PIL import Image
    # Centre on the same pixel as the indoor and walkable survey. Use an
    # odd support so each measurement straddles the grid point evenly.
    axis = np.arange(-GRID['half'], GRID['half']+1, GRID['pitch'])
    gx = int(GRID['centre'][0])+axis
    gy = int(GRID['centre'][1])+axis
    r = GRID['box']//2
    data = np.zeros((len(axis), len(axis)), dtype='f8')
    count = np.zeros_like(data, dtype=np.int32)
    for key, quadrant, west, north, digest in TILES:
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
            if not np.all((tile>0.) & (tile<350.)):
                raise ValueError('Missing or implausible ground at '+key)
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


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--from-tiles', type=Path)
    args = p.parse_args()
    if args.from_tiles:
        record = build(args.from_tiles)
        TARGET.write_text(json.dumps(record, separators=(',', ':'))+'\n', encoding='ascii', newline='\n')
    z = load()
    print(z.shape, 'elevation range', z.min(), z.max(), 'centre', z[200, 200])
    print('Grid', sha256(np.rint(z*100.).astype('<u2')).hexdigest())
