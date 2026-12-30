"""Earth on the bare rock: where a ledge is wide and level enough to hold it."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import kit  # noqa: E402
from quick import noise  # noqa: E402
from weather import smooth  # noqa: E402


def settle(rock, mesh, height):
    """Tell the land how high the rock stands, and where earth lies on it: on the
    ledges that are wide and level enough, and not on its faces. height is that
    of the land with all that has been dug into it."""
    v, step = mesh.arrays()[0], rock.FINE
    shape = np.round((rock.UPPER-rock.LOWER)/step).astype(int)
    cell = np.floor((v[:, :2]-rock.LOWER)/step).astype(int)
    high = np.full(shape, -99., 'f4')
    np.maximum.at(high, tuple(cell.T), v[:, 2])
    x, y = np.meshgrid(*(lo+(np.arange(k)+.5)*step for lo, k in zip(rock.LOWER, shape)), indexing='ij')
    base = rock.at('z', x, y)
    # Rock that lies deep under the smooth land is no rock for it, or the land would sink onto it.
    on = high > np.maximum(base-.55-.55*rock.at('steep', x, y), -90.)
    near = ndimage.distance_transform_edt(~on, return_indices=True)[1]
    whole = high[tuple(near)]
    # a stone that sticks out of a ledge is not the ledge
    level = ndimage.gaussian_filter(ndimage.percentile_filter(whole, 40, 3), 1.)
    gx, gy = np.gradient(level, step)
    lies = ndimage.gaussian_filter((np.hypot(gx, gy) < .66).astype('f4'), 1.2)
    p = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)
    lies = smooth((lies.ravel()+.7*(noise(p, .8, 995)-.5)-.62)/.16).reshape(shape)
    # Between the ribs the land goes down behind them. Where the rock itself lies deep it does not.
    # On a slope the upper side of a rib lies deeper under the smooth land.
    here = ndimage.maximum_filter(whole, 3)
    buried = smooth((base-here-.75-.75*rock.at('steep', x, y))/.3)
    low = base+(np.minimum(base, ndimage.minimum_filter(whole, 3)-.34)-base)*(1.-buried)
    rock.high = np.where(on, high, -99.).astype('f4')
    rock.soil = (low+(level+.035-low)*lies).astype('f4')
    rock.lies = lies.astype('f4')
    rock.held = ndimage.gaussian_filter(ndimage.binary_erosion(on, iterations=3).astype('f4'), 1.7)
    # What lies under the earth is left out.
    v, f = mesh.arrays()
    x, y = v[:, 0].astype(float), v[:, 1].astype(float)
    ground = base+rock.held*(rock.soil-base)
    ground = ndimage.map_coordinates(ndimage.minimum_filter(ground, 3), [(q-lo)/step-.5 for q, lo in zip((x, y), rock.LOWER)], order=1, mode='nearest')
    # A path may be cut deeper into the slope than all this knows.
    doubt = np.where((v[:, 2] <= ground-.24) & (v[:, 2] > ground-1.6))[0]
    ground[doubt] = np.minimum(ground[doubt], height(x[doubt], y[doubt]))
    f = f[(v[f, 2] > ground[f]-.24).any(1)]
    use, f = np.unique(f, return_inverse=True)
    out = kit.Mesh()
    out.parts, out.faces, out.count = [v[use]], [f.reshape(-1, 3).astype('u4')], len(use)
    print('rock over the earth', out.count, 'corners', flush=True)
    return out
