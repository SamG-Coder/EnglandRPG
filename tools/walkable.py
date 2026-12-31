"""The heights on which one walks in a finished scene, as src/site.rs reads them."""
from pathlib import Path

import numpy as np


def millimetres(scene, site):
    """Rows from the south, each from the west.

    scene is the path of the .json and site what stands in it under that name.
    A small place keeps its heights in there. A large one has a file of its own,
    with two bytes for each, or four if some of it lies too high for that.
    """
    nx, ny = site['shape']
    own = site.get('height_mm')
    if own:
        return np.asarray(own, np.int32).reshape(ny, nx)
    file = Path(scene).with_suffix('.heights')
    kinds = {2*nx*ny: '<i2', 4*nx*ny: '<i4'}
    size = file.stat().st_size
    if size not in kinds:
        raise ValueError(f'{file} has {size} bytes for {nx} by {ny} heights')
    return np.memmap(file, kinds[size], 'r', shape=(ny, nx))
