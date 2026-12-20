"""Check packed straw relief, grain direction and wrap at two physical scales."""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from check_roof_filter import LINEAR, LUMA, reference
import holding_build_maps as house
import holding_craft_maps as craft


def check(condition, message):
    if not condition:
        raise ValueError(message)


def gradients(y, metres):
    """Measure both changes per metre and any jump across a repeat."""
    result = []
    for axis, span in zip((1, 0), metres):
        delta = y-np.roll(y, 1, axis)
        boundary = np.take(delta, 0, axis)
        check(boundary.std() < 1.65*delta.std(), 'Visible jump at straw chart edge')
        result.append(delta.std()*y.shape[axis]/span)
    return result[0]/result[1]


def inspect(module, kind, dimensions):
    check(module.SPEC[kind][:4] == dimensions, kind+' scale changed')
    width, height, u, v = dimensions
    packed, means, rough = module.tile(kind)
    check(packed.shape == (3, height, width, 4) and packed.dtype == np.uint8,
          kind+' changed the packed footprint')
    check(np.all(packed[..., 3] == 255) and np.all(packed[2, :, :, 0] == 255)
          and np.all(packed[2, :, :, 2] == 0), kind+' needs opaque dielectric planes')
    slopes = packed[1, :, :, :3].astype(float)/127.5-1.
    check(abs(np.linalg.norm(slopes, axis=2)-1.).max() < .007 and slopes[..., 2].min() > .75,
          kind+' invalid tangent normals')
    check(.29 < np.hypot(slopes[..., 0], slopes[..., 1]).mean() < .51,
          kind+' lost fine relief or excessive slope')
    check(.81 < rough < .92 and packed[2, :, :, 1].std() > 8.,
          kind+' outside dry roughness range')
    check(np.mean(packed[0, :, :, :3] == 255) < .01, kind+' clipped pigment')
    # At a coarser mip a bunch should retain its laying direction. The
    # transverse cut should still read as broken ends in both directions.
    levels = reference(packed)
    for level in (0, 3):
        rgb = LINEAR[levels[level][0, :, :, :3]]
        check(np.max(abs(rgb.mean((0, 1))-means)) < .002, kind+' mip changed mean albedo')
        y = rgb @ LUMA
        contrast = y.std()/y.mean()
        ratio = gradients(y, (u, v))
        if kind == 'straw':
            check(3. < ratio < 7. and .27 < contrast < .5, 'Weak or aliased laid grain')
        else:
            check(.74 < ratio < 1.32 and .12 < contrast < .34, 'Cut-face grain or contrast')
        print(f'{kind} level {level}, cross/along {ratio:.2f}, relative contrast {contrast:.3f}')


if __name__ == '__main__':
    inspect(house, 'straw', (768, 1024, 1.226, 1.785))
    inspect(craft, 'stubble', (768, 768, .292, .292))
