"""The final fold and pigment of the short, planted September grass.

The grazing and pasture libraries first fit the original sheaths into the
terrain. Only then open out the leaves. This keeps the planting density and
the reserved yard and tread margins independent of the visible folds.
"""
import numpy as np

from holding_field_patches import _clearance
from holding_local_plants import Patch
from holding_margins import BLADE, STRAW, _unit


def _leaf(shape, dry):
    """A shallow turn at the base, a broader blade and a few dry crests."""
    n, rows = shape.shape[:2]
    t = np.array([0., .15, .394, .614, .841, 1.] if rows == 6 else [0., .17, .462, .767, 1.])
    centre = .5*(shape[:, :, 0]+shape[:, :, 2])
    rng = np.random.default_rng(13680928+n)
    turn, reach, spread, age = rng.uniform(0., 1., (4, n))
    tall = np.clip((centre[:, :, 2].max(axis=1)-.047)/.073, 0., 1.)
    breadth = np.linalg.norm(shape[:, 1:-1, 0]-shape[:, 1:-1, 2], axis=2).max(axis=1)

    # A minority of taller shoots carry a narrow neck and a pale, folded
    # terminal spike. The cut across a torn leaf is often oblique. Measure
    # width at the belly to avoid mistaking this diagonal for a broad leaf.
    crest = (centre[:, -1, 2] > .068) & (age < .071+.102*tall+.17*dry)
    scale = np.minimum(.00796/breadth, 1.43+.31*spread-.37*tall)
    widths = 1.+(scale[:, None]-1.)*np.minimum(1., t*4.7)
    widths[:, -1] *= .61+.49*turn
    widths[crest, 1:-2] = .61
    widths[crest, -2] = 1.17+.45*spread[crest]
    widths[crest, -1] = .59

    along = _unit((centre[:, -1]-centre[:, 0])[:, :2])
    side = np.column_stack((-along[:, 1], along[:, 0]))
    phase = ((.009+.013*reach)*(.57+.43*tall))[:, None]
    bend = phase*t**1.71
    sway = (2.*turn-1.)[:, None]*phase*(1.08*np.sin(4.21*t)*t+.76*t*t)
    crease = (2.*spread-1.)[:, None]*.009*np.sin(2.*np.pi*t)*t
    delta = along[:, None]*bend[..., None]+side[:, None]*(sway+crease)[..., None]
    lift = (.012*tall*(.74-age))[:, None]*t**1.4-(.008*spread*tall)[:, None]*t**5
    lift[crest] = (.017+.032*reach[crest, None])*np.sin(t*1.91)

    # Narrow the lower sheath, retaining the root row exactly. The upper
    # blade keeps its full width even on old stems growing out at an angle.
    u = np.clip((centre[:, :, 2]+lift)/.053, 0., 1.)
    widths *= .902+.098*u*u*(3.-2.*u)
    opened = centre[:, :, None]+(shape-centre[:, :, None])*widths[:, :, None, None]
    opened[:, :, :, :2] += .755*delta[:, :, None]
    opened[:, :, :, 2] += lift[:, :, None]
    opened[:, 0] = shape[:, 0]
    return opened, (t, crest, spread, age, centre[:, 0, :2])


def _paint(base, dry, variation):
    """Colours in linear light before the shared blade tile is applied."""
    t, crest, spread, age, roots = variation
    # Keep the spent stems warm when moving them off the coarse roofing
    # straw map. Retain their old mean reflectance on the finer leaf tile.
    rgb = base.copy()
    rgb[dry] *= .816/.94
    rgb *= (1.+.109*(1.-t)**2)[None, :, None, None]*np.array([1.047, 1.001, .993])
    gold = np.array([.433, .346, .178])
    w = ((.16+.32*age)*dry+.164*spread)[:, None]*t**3
    rgb += (gold-rgb)*w[:, :, None, None]
    flash = np.array([.83, 1.03, .894])[None, :, None]
    rgb[crest, -3] += .33*(gold-rgb[crest, -3])
    rgb[crest, -2] = gold*flash
    rgb[crest, -1] = np.array([.492, .408, .222])*flash
    # Neighbouring plants share some variation, with a smaller independent
    # shift per leaf. The folded rib and both edges age together.
    x, y = roots.T
    local = .51*np.sin(37.7*x+23.4*y)+.49*np.cos(28.3*y-18.8*x)
    rng = np.random.default_rng(13680721+len(x))
    rgb *= (1.+.205*local+.159*rng.uniform(-1., 1., len(x)))[:, None, None, None]
    rgb[dry] *= np.array([1.028, 1.007, .982])
    return np.clip(rgb, .003, .524)


def _faces(shape):
    """Area of each triangle in space and on the unfolded metre chart."""
    n, rows = shape.shape[:2]
    ring = np.arange(rows-1)[:, None, None]*3
    f = ring+np.array([[0, 1, 4], [0, 4, 3], [1, 2, 5], [1, 5, 4]])
    xyz = shape.reshape(n, -1, 3)[:, f.reshape(-1, 3)]
    normal = np.cross(xyz[:, :, 1]-xyz[:, :, 0], xyz[:, :, 2]-xyz[:, :, 0])
    width = np.linalg.norm(np.diff(shape, axis=2), axis=-1)
    along = np.linalg.norm(np.diff(shape.mean(axis=2), axis=1), axis=-1)
    chart = np.stack((width[:, :-1], width[:, 1:]), axis=-1)*along[:, :, None, None]
    return normal, chart.reshape(n, -1)


def _choose(original, opened, radius, ground, poses):
    """Retain the old fold where a new tip would twist, project or sink."""
    normal, area = _faces(original)
    new, chart = _faces(opened)
    a, b = np.linalg.norm(normal, axis=-1), np.linalg.norm(new, axis=-1)
    keep = ((a*.155 < area) & (area < 6.5*a) & (b*.159 < chart) & (chart < 6.47*b)
            & (b > 1.e-8) & (np.sum(normal*new, axis=-1) > .5*a*b)).all(axis=1)
    keep &= np.linalg.norm(opened[..., :2], axis=-1).max(axis=(1, 2)) <= radius
    flat = opened.astype('f').reshape(len(opened), -1, 3)
    crowns = flat[np.arange(len(flat)), flat[:, :, 2].argmax(axis=1)]
    for i in range(0, len(poses), 128):
        keep &= _clearance(ground, poses[i:i+128], crowns).min(axis=0) >= .009
    return keep


def fitted(ground, stock, placements):
    """Finish a planted short-grass template. Direct, world-space edges stay fixed."""
    rows = np.asarray(placements)
    n = sum(len(p) for p in stock.feet)
    if n == 0 or not len(rows):
        raise ValueError('expected a fitted short-grass template')
    shape = np.concatenate(stock.group.points).reshape(n, -1, 3, 3).astype(float)
    materials = np.concatenate(stock.group.charts)[:, 2].reshape(n, -1)
    if (shape.shape[1] not in (5, 6) or not np.isin(materials, (BLADE, STRAW)).all()
            or not np.all(materials == materials[:, :1])):
        raise ValueError('expected independent folded grass leaves')
    dry = materials[:, 0] == STRAW
    colour = np.concatenate(stock.group.colours).reshape(n, -1, 3, 5)[..., :3].astype(float)
    opened, variation = _leaf(shape, dry)
    use = _choose(shape, opened, stock.radius, ground, rows)
    opened[~use] = shape[~use]
    result = Patch(stock.label, 0)
    result.group.name = stock.group.name
    result.radius = stock.radius
    result.add(opened, _paint(colour, dry, variation), BLADE, .013, .797)
    return result
