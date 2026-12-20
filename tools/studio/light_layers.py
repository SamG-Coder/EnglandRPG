"""Inspect --record layers from the actual DLSS presentation path.

Example: python tools/studio/light_layers.py TAKE 75 --previous 74 --out probe.png
Black in a temporal comparison can mean no correspondence. Inspect the
visibility mask before attributing a bright change to lighting.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

LUMA = np.array([.2126, .7152, .0722], np.float32)


def luma(rgb):
    return rgb[..., :3] @ LUMA


class Layers:
    """Memory-map the path tracer, display and exact SR input images."""
    def __init__(self, folder, frame):
        report = json.loads((folder/'report.json').read_bytes())
        if not 0 <= frame < len(report['frames']):
            raise ValueError(f'Frame {frame} outside the captured route')
        step = report['frames'][frame]
        info = step.get('layers', {})
        self.version = info.get('version')
        if report['mode'] != 'Layers' or self.version not in (1, 2):
            raise ValueError(f'Frame {frame} has no supported layer set')
        self.folder = folder.resolve()
        self.frame = frame
        self.width, self.height = w, h = report['render_size']
        self.eye, self.forward, self.right, self.up = np.asarray(info['camera'], 'f')[:, :3]
        self.jitter = np.array(info['jitter'], 'f')
        self.scale = info['exposure_scale']
        self.valid = info['history_valid']
        self.parts = report['parts']
        extent = report['height'], report['width'], 4
        path = folder/f'{frame:05}.layers'
        offset = 6*16*w*h
        tail = offset+int(np.prod(extent))
        if path.stat().st_size != tail+(16*w*h if self.version == 2 else 0):
            raise ValueError(f'Unexpected layer size at {path}')
        planes = np.memmap(path, '<f4', 'r', shape=(6, h, w, 4))
        self.guide, hits, self.base, self.raw, self.gloss, self.filtered = planes
        self.hits = hits.view('<u4')
        self.tags = self.hits[..., 2]
        self.depth = self.guide[..., 3]
        self.age = self.filtered[..., 3]
        self.display = np.memmap(path, 'u1', 'r', offset=offset, shape=extent)

        if self.version == 2:
            self.hdr = np.memmap(path, '<f2', 'r', offset=tail, shape=(h, w, 4))
            self.sr_depth = np.memmap(path, '<f4', 'r', offset=tail+8*w*h, shape=(h, w))
            self.sr_motion = np.memmap(path, '<f2', 'r', offset=tail+12*w*h, shape=(h, w, 2))

    def camera_depth(self):
        """Undo the renderer's reversed infinite-far projection, zero for sky."""
        z = np.zeros_like(self.sr_depth)
        return np.divide(.015, self.sr_depth, out=z, where=self.sr_depth > 0.)

    def check_inputs(self):
        """Reproject the ray hits independently of the SR input shader."""
        if self.version != 2:
            raise ValueError('A capture with SR inputs is required')
        for field in (self.guide, self.raw, self.filtered, self.hdr, self.sr_depth, self.sr_motion):
            if not np.isfinite(field).all():
                raise ValueError(f'Non-finite lighting or guide at frame {self.frame}')

        y, x = np.ogrid[:self.height, :self.width]
        u = 2.*(x+self.jitter[0])/self.width-1.
        v = 2.*(y+self.jitter[1])/self.height-1.
        # The basis is orthogonal. Slant distance divided by the length
        # of the unnormalised camera ray gives the view-space Z distance.
        length = np.sqrt(1.+u*u*(self.right@self.right)+v*v*(self.up@self.up))
        surface = self.tags != 0
        expected = np.where(surface, np.maximum(.015, self.depth/length), 0.)
        z = self.camera_depth()
        if (np.any(surface != (self.depth > 0.)) or np.any(self.depth < 0.)
                or np.any(self.sr_depth[~surface] != 0.) or np.any(self.sr_depth < 0.)
                or not np.allclose(z, expected, rtol=5.e-6, atol=0.)):
            raise ValueError(f'SR depth disagrees with geometry at frame {self.frame}')

        # The renderer can use virtual hit motion on a pure, polished
        # mirror. Sky also uses a separate projection at infinity.
        material = self.hits[..., 3:].view('<f2')
        mirror = (material[..., 0] <= .22) & (material[..., 1] >= .999)
        motion = np.clip(self.motion(), -16000., 16000.)
        difference = abs(motion-self.sr_motion)
        # Allow one half precision spacing, including truncation.
        bad = ~np.isfinite(motion) | (difference > abs(motion)/1024.+2.e-6)
        if np.any(bad.any(axis=-1) & surface & ~mirror):
            raise ValueError(f'SR motion disagrees with geometry at frame {self.frame}')
        return np.max(abs(z-expected)/np.maximum(.015, expected))

    def motion(self, jittered=False):
        # Surface motion points from this render grid into the preceding one.
        p = self.hits[..., :1].view('<f2').astype('f')
        return p if jittered else p+(self.jitter[2:]-self.jitter[:2])

    def components(self):
        # The primary diffuse key is scalar luma. Gloss is an RGB residual.
        # A dielectric's deterministic connections are resolved separately.
        key = self.raw[..., 3]
        gloss = luma(self.gloss)
        bounce = np.maximum(0., luma(self.raw)-key-gloss)
        opaque = (self.tags != 0) & ((self.tags & 0x30000) == 0)
        return tuple(np.where(opaque, a, 0.) for a in (key, bounce, gloss))

    def previous(self, last):
        """Nearest reprojected signal, rejecting ID, normal and depth steps."""
        if (self.folder != last.folder or self.frame != last.frame+1
                or not self.valid or self.depth.shape != last.depth.shape):
            raise ValueError('Expected consecutive frames from the same shot')
        y, x = np.indices(self.depth.shape, dtype='i4')
        delta = np.rint(self.motion(True)).astype('i4')
        x += delta[..., 0]
        y += delta[..., 1]
        valid = (x >= 0) & (x < self.width) & (y >= 0) & (y < self.height) & (self.tags != 0)
        at = y.clip(0, self.height-1), x.clip(0, self.width-1)
        q = last.guide[at]
        expected = self.hits[..., 1].view('<f4')
        valid &= last.tags[at] == self.tags
        valid &= np.abs(q[..., 3]-expected) <= np.maximum(.001, .009*expected)
        valid &= np.sum(self.guide[..., :3]*q[..., :3], axis=-1) > .95
        return at, valid


# Display-linear irradiance spans several orders of magnitude. A fixed
# log scale keeps the same colour meaningful across frames and versions.
def heat(value):
    stops = np.array([[7, 9, 18], [50, 30, 115], [21, 126, 190], [61, 206, 166],
                      [253, 212, 64], [242, 74, 28], [255, 245, 235]], 'f')
    position = np.nan_to_num(np.clip(value, 0., 1.))*(len(stops)-1)
    i = np.minimum(position.astype(int), len(stops)-2)
    return (stops[i]+(stops[i+1]-stops[i])*(position-i)[..., None]).astype('u1')


def stops(value):
    return heat((np.log2(np.maximum(value, 2.**-12))+12.)/12.)


def planes(a, last):
    yield 'Display  /  DLSS Quality', a.display[..., :3]
    yield 'Ray depth  /  0.25 to 64 m, log', heat(np.log2(np.maximum(.25, a.depth)*4.)/8.)
    yield 'Surface normals  /  world XYZ', ((a.guide[..., :3]+1.)*127.5).clip(0, 255).astype('u1')
    for name, plane in zip(('Direct', 'Indirect', 'Glossy'), a.components()):
        yield name+'  /  one sample', stops(plane*a.scale)
    yield 'Denoised  /  before air and flame', stops(luma(a.filtered)*a.scale)
    yield 'History  /  0 to 96 frames', heat(a.age/96.)
    speed = np.linalg.norm(a.motion(), axis=2)
    yield 'Surface motion  /  0 to 255 px, log', heat(np.where(a.tags != 0, np.log2(1.+speed)/8., 0.))
    if a.version == 2:
        yield 'DLSS input  /  exposed HDR', stops(luma(a.hdr)*a.scale)
        z = a.camera_depth()
        yield 'DLSS depth  /  0.25 to 64 m, log', heat(np.log2(np.maximum(.25, z)*4.)/8.)
        sr_speed = np.linalg.norm(a.sr_motion.astype('f'), axis=2)
        yield 'DLSS motion  /  0 to 255 px, log', heat(np.log2(1.+sr_speed)/8.)
    if last is not None:
        at, valid = a.previous(last)
        delta = (luma(a.filtered)-luma(last.filtered)[at])*a.scale
        yield 'Matched surfaces  /  green is valid', np.where(valid[..., None],
                np.array([48, 192, 166], 'u1'), np.array([25, 28, 35], 'u1'))
        yield 'Gain  /  motion compensated', stops(np.where(valid, delta, 0.))
        yield 'Loss  /  motion compensated', stops(np.where(valid, -delta, 0.))


def font(size):
    for name in ('segoeui.ttf', 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def plot(a, last, out, width):
    h = round(width*a.height/a.width)
    rows = 3+int(last is not None)+int(a.version == 2)
    page = Image.new('RGB', (3*(width+12)+12, (h+34)*rows+106), '#10151d')
    draw = ImageDraw.Draw(page)
    label = font(min(15, width//18))
    title = f'Lighting inspection     /     Frame {a.frame}'
    if last is not None:
        title += f'    vs    {last.frame}'
    draw.text((12, 7), title, '#f6f7fc', font(20))
    for k, (name, values) in enumerate(planes(a, last)):
        x, y = 12+k%3*(width+12), 40+k//3*(h+34)
        draw.text((x, y), name, '#c8d4e6', label)
        image = Image.fromarray(np.ascontiguousarray(values))
        page.paste(image.resize((width, h), Image.Resampling.BOX), (x, y+24))
    y = page.height-56
    count = page.width-24
    bar = heat(np.linspace(0., 1., count)[None, :])
    page.paste(Image.fromarray(bar).resize((count, 9)), (12, y))
    draw.text((12, y+14), 'Exposed luminance and change     2⁻¹² or less', '#c8d4e6', label)
    draw.text((page.width//2, y+14), '2⁻⁶', '#c8d4e6', label, anchor='mt')
    draw.text((page.width-12, y+14), '1 or above', '#c8d4e6', label, anchor='rt')
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('frame', type=int)
    parser.add_argument('--previous', type=int)
    parser.add_argument('--width', type=int, default=480)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--check', action='store_true', help='Check GPU depth and motion against ray hits')
    args = parser.parse_args()
    if args.width < 270:
        parser.error('--width should be at least 270 pixels per panel')
    if not (args.out or args.check):
        parser.error('supply --out or --check')
    recent = None if args.previous is None else Layers(args.folder, args.previous)
    current = Layers(args.folder, args.frame)
    if args.check:
        if recent is not None and not args.out:
            current.previous(recent)
        for layer in (recent, current):
            if layer is not None:
                error = layer.check_inputs()
                print(f'Frame {layer.frame}   max relative depth error {error:.3g}   motion OK')
    if args.out:
        plot(current, recent, args.out, args.width)
