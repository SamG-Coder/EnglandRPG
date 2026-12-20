"""Rebuild the small, tileable surface fields from the listed CC0 sources.

This is an authoring tool. The BlenderCLI exporter reads the checked-in
fields with NumPy alone. Run from the root with Python, Pillow and NumPy:
    python tools/materials/bake.py out/material-cache --download
"""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
BASE = 'https://dl.polyhaven.org/file/ph-assets/Textures/jpg/'
HEADERS = {'User-Agent': 'EnglandRPG/1.0 (https://github.com/SamG-Coder/EnglandRPG)'}


def source(cache, spec, download):
    relative, digest = spec
    if not re.fullmatch(r'[12]k/[a-zA-Z_0-9-]+/[a-zA-Z_0-9-]+\.jpg', relative):
        raise ValueError(f'Unexpected texture path {relative}')
    path = cache / Path(relative).name
    if not path.exists() and download:
        with urlopen(Request(BASE+relative, headers=HEADERS), timeout=90) as response:
            payload = response.read(32*1024**2)
        if sha256(payload).hexdigest() != digest:
            raise ValueError(f'Download did not match source register for {path.name}')
        path.write_bytes(payload)
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != digest:
        raise ValueError(f'Source did not match register for {path.name}')
    return Image.open(BytesIO(payload))


def resample(plane, n):
    # Filtering across a wrap must see the neighbouring repeat. Source
    # pixels are integrated before any signed residual gets quantised.
    margin = plane.shape[0]//32
    bordered = Image.fromarray(np.pad(plane, margin, mode='wrap'))
    size = n+n//16
    filtered = bordered.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(filtered, 'f')[n//32:-n//32, n//32:-n//32]


def fields(maps, n):
    """Single-valued relief reconstructed from a normal field on a torus.

    Project the measured tangent slopes onto integrable height gradients
    by solving the periodic least-squares problem in Fourier space. This
    lets the exporter transform a sample into a different chart, including
    a warp or rotation, before differentiating it in physical units.
    """
    rgb = np.asarray(maps['Diffuse'].convert('RGB'), 'f') / 255.
    linear = np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)
    luminance = linear @ np.asarray([.2126, .7152, .0722], 'f')
    base = resample(np.log(.015+luminance), n)
    normal = np.asarray(maps['nor_gl'].convert('RGB'), 'f')/127.5-1.
    norm = np.maximum(.3, normal[:, :, 2])
    # In the source the OpenGL green axis points up. Chart rows run down.
    dx = resample(-normal[:, :, 0]/norm, n)
    dy = resample(normal[:, :, 1]/norm, n)
    rough = resample(np.asarray(maps['Rough'].convert('L'), 'f'), n)
    kx = np.fft.rfftfreq(n)[None, :] * (2j*np.pi)
    ky = np.fft.fftfreq(n)[:, None] * (2j*np.pi)
    laplacian = (kx*kx+ky*ky).real
    # Leave slow changes to geometry, grain, pigments and weathering.
    keep = 1.-np.exp(.5*(n/71.)**2*laplacian)
    laplacian[0, 0] = 1.
    gradient = (kx*np.fft.rfft2(dx)+ky*np.fft.rfft2(dy))/laplacian
    vectors = [np.fft.rfft2(base), gradient, np.fft.rfft2(rough)]
    result = []
    for signal in vectors:
        layer = np.fft.irfft2(keep*signal)
        sigma = max(layer.std(), 1.e-7)
        # Unit RMS. Preserve occasional deep pits without spending a full
        # byte of entropy per channel on imperceptible variations.
        result.append(np.clip(np.rint(6.*layer/sigma), -31, 31).astype('i1'))
    return np.stack(result)


def bake(cache, folder, download):
    cache.mkdir(exist_ok=True, parents=True)
    folder.mkdir(exist_ok=True, parents=True)
    table = json.loads((HERE/'sources.json').read_text(encoding='utf8'))
    for name, entry in table.items():
        maps = {key: source(cache, item, download) for key, item in entry['keys'].items()}
        data = fields(maps, entry['side'])
        path = folder/(entry['tile']+'.npz')
        np.savez_compressed(path, field=data)
        print(name, path.name, path.stat().st_size, sha256(path.read_bytes()).hexdigest()[:12], flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('cache', type=Path)
    cli.add_argument('--out', type=Path, default=HERE.parents[1]/'assets'/'surfaces')
    cli.add_argument('--download', action='store_true', help='Fetch missing CC0 files from Poly Haven')
    options = cli.parse_args()
    bake(options.cache, options.out, options.download)
