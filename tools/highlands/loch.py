"""The water of the loch, from the shingle to both of its ends."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import farmland  # noqa: E402
import kit  # noqa: E402
import heights  # noqa: E402
import surfaces  # noqa: E402, F401
from quick import noise  # noqa: E402

# How much light a metre of it takes, brown with peat as it is, and how much it
# bends it.
TAKES, BENDS = (1.25, 2.05, 4.2), 1.333


def sheet(land, middle=(0., 0.), level=0., first=None):
    """One sheet on rings round the castle, that bends down with the earth. It
    says how deep it is and how much light it takes, for near the shore one
    looks into it. level is how high it stands, first how far away it begins."""
    turn = np.linspace(0., 2.*np.pi, 1201)
    out = np.concatenate([np.arange(4., 180., 1.6), np.arange(180., 700., 5.), np.geomspace(700., 33000., 150)])
    if first is not None:
        out = np.geomspace(first, 33000., 190)
    a, r = np.meshgrid(turn, out, indexing='ij')
    x, y = (middle[0]+r*np.sin(a)).ravel(), (middle[1]+r*np.cos(a)).ravel()
    ground = land.height(x, y)-level
    far = np.hypot(x, y)
    z = np.where(far > 2500., -heights.drop(far), 0.)
    deep = np.where(far < 1700., z-ground, np.where(ground+heights.drop(far)*(far > 2500.) < .5, 9., -9.))
    m, k = a.shape
    i, j = np.meshgrid(np.arange(m-1), np.arange(k-1), indexing='ij')
    s = (i*k+j).ravel()
    f = np.concatenate([np.stack([s, s+k, s+k+1], 1), np.stack([s, s+k+1, s+1], 1)])
    # Nobody sees what lies in the hill.
    f = f[(deep[f] > np.where(far[f] < 1700., -.6, -1.)).any(1)]
    p = np.stack([x, y, z+level], 1)
    turned = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])[:, 2] < 0.
    f[turned] = f[turned][:, ::-1]
    # Streaks of wind, long as the loch, rough beside smooth.
    s = np.column_stack([(x*.72+y*.69)/5.5, y*.72-x*.69, 0.*x])
    gust = .55*noise(s, 60., 941)+.30*noise(s, 19., 942)+.15*noise(s, 260., 946)
    flat = np.column_stack([x, y, 0.*x])
    group = lambda e: .6*noise(flat+[e, 0., 0.], 9., 943)+.4*noise(flat+[e, 0., 0.], 5., 944)
    near = np.exp(-far/900.)
    sway = np.column_stack([.14*(group(0.)-.5)*near, .20*(group(700.)-.5)*near, np.ones(len(x))])
    sway /= np.linalg.norm(sway, axis=1, keepdims=True)
    use, f = np.unique(f, return_inverse=True)
    mesh = kit.Mesh()
    mesh.add(p[use], sway[use], p[use, :2], np.tile(TAKES, (len(use), 1)), 'ruffle', f.reshape(-1, 3),
             .40*np.clip(.55+1.15*(gust[use]-.5), .22, 1.15), np.clip((.30-deep[use])/.40, 0., 1.))
    farmland.water(mesh, getattr(land, 'burns', ()), TAKES)
    return mesh


def dressed(v, full):
    """What one needs to know of water to look into it, for the corners of it."""
    on = v[:, 12].astype(int) == kit.KIND['ruffle']
    full[on, 8:11], full[on, 7], full[on, 15] = v[on, 6:9], v[on, 13], BENDS
    return full
