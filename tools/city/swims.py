"""Where he can go into the rivers of York, and how far he can swim there: down a
slip beside each staith and one above the bridge, where horses were watered and
washing was done (R, C for the place). Everybody else stays out of what is deep.

Between them the banks are walls or too steep to climb, so whoever swims comes
out where there is a slip. The game asks for shores and levels (pond/basin.rs),
and for the boxes that keep the others on the bank, as on the way (shores.py)."""
import numpy as np

import plan
import town
import wood
from shores import DEEP, outline

HALF, FLOOR = 2.6, 1.9          # half the width of a slip, and how deep it goes
CELL = 1.                       # metres of a square of open water
STEP = .25
# So long is a piece of a river with a chart of its own, and so much of it is
# also on the next one, which has to be more than a chart looks round.
LONG, OVER = 84., 14.
RIVERS = {'Ouse': (town.OUSE, town.OUSE_HALF), 'Foss': (town.FOSS, town.FOSS_HALF)}


def along(line):
    line = np.asarray(line, float)
    return np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])


def run(river, x, y, far=130.):
    """Metres from the middle of a river, and how far along it."""
    line, best, s = np.asarray(RIVERS[river][0], float), None, 0.
    x, y = np.asarray(x, float), np.asarray(y, float)
    gap, at = np.full(x.shape, far), np.zeros(x.shape)
    for a, b in zip(line[:-1], line[1:]):
        long = np.linalg.norm(b-a)
        d = (b-a)/long
        near = (abs(x-.5*(a[0]+b[0])) < .5*abs(b[0]-a[0])+gap.max()) & (abs(y-.5*(a[1]+b[1])) < .5*abs(b[1]-a[1])+gap.max())
        t = np.clip((x[near]-a[0])*d[0]+(y[near]-a[1])*d[1], 0., long)
        q = np.hypot(x[near]-a[0]-t*d[0], y[near]-a[1]-t*d[1])
        new = q < gap[near]
        ids = np.flatnonzero(near.ravel())[new]
        gap.ravel()[ids], at.ravel()[ids] = q[new], s+t[new]
        s += long
    return gap, at


def half(river, at):
    return np.interp(at, along(RIVERS[river][0]), RIVERS[river][1])


def _bank(river, head, way):
    """How far it is from the head of a slip to the water."""
    s = np.arange(0., 60., .1)
    p = np.asarray(head)+s[:, None]*np.asarray(way)
    gap, at = run(river, *p.T)
    return float(s[np.argmax(gap < half(river, at))])


def _staith(river, name, end):
    """Beside the end of a staith, slanting down along the bank."""
    a, b = (np.array(q, float) for q in town.QUAYS[name])
    a, b = (a, b) if end else (b, a)
    d = (b-a)/np.linalg.norm(b-a)
    out = np.array([d[1], -d[0]])*(1. if end else -1.)
    way = out+2.2*d
    way /= np.linalg.norm(way)
    head = b-out*5.6+d*.4
    return river, head, way, _bank(river, head, way)


def _lane(river, at):
    """From a point in a lane straight to the river."""
    at = np.array(at, float)
    p = plan.resample(np.asarray(RIVERS[river][0], float), 1.)
    way = p[np.argmin(np.linalg.norm(p-at, axis=1))]-at
    way /= np.linalg.norm(way)
    head = at+2.4*way
    return river, head, way, _bank(river, head, way)


SLIPS = {'Slip by the King Staith': _staith('Ouse', 'King Staith', True), 'Slip by the Foss': _staith('Foss', 'Staith by the Foss', False),
         'Slip above the bridge': _lane('Ouse', (-560., -385.3))}
# From where to where along its river he can swim.
_at = lambda river, p: float(run(river, *np.array([p], float).T)[1][0])
_ouse, _foss = _at('Ouse', (-347., -591.)), _at('Foss', (37., -558.5))
REACHES = {'Slip by the King Staith': ('Ouse', _ouse+13., _ouse+330.), 'Slip by the Foss': ('Foss', _foss+8., town.DAM-8.),
           'Slip above the bridge': ('Ouse', _ouse-360., _ouse-13.)}


def _end(name, end):
    """Where the wall of a staith goes round its end, with the slip on the right."""
    a, b = (np.array(q, float) for q in town.QUAYS[name])
    out = np.array([(b-a)[1], -(b-a)[0]])/np.linalg.norm(b-a)
    p = b if end else a
    line = p+.75*out, p-2.9*out
    return line if end else line[::-1]


ENDS = {'End of the King Staith': _end('King Staith', True), 'End of the staith by the Foss': _end('Staith by the Foss', False)}


def places(more=0.):
    """The ground of the slips as polygons that are open to the feet, or so much
    more on every side."""
    out = {}
    for name, (_, head, way, bank) in SLIPS.items():
        side = np.array([-way[1], way[0]])*(HALF+more)
        a, b = head-(1.2+more)*way, head+(bank+1.+more)*way
        out[name] = [tuple(q) for q in (a+side, b+side, b-side, a-side)]
    return out


def level(river, at):
    if river == 'Ouse':
        return np.full(np.shape(at), town.OUSE_WATER)
    return np.where(np.asarray(at) < town.DAM, town.POOL_WATER, town.FOSS_WATER)


def by(x, y):
    """Metres to the ground that the slips have changed, less than none within."""
    gaps = []
    for river, head, way, bank in SLIPS.values():
        s, off = (np.asarray(x)-head[0])*way[0]+(np.asarray(y)-head[1])*way[1], (np.asarray(y)-head[1])*way[0]-(np.asarray(x)-head[0])*way[1]
        gaps.append(np.maximum(abs(off)-9., np.maximum(-s, s-bank-14.)))
    return np.min(gaps, 0)


def cut(land, x, y, z):
    """The ground with the slips dug into its banks, and built up on the side
    where a slip runs beside the water. land gives the height at the head of
    each."""
    for name, (river, head, way, bank) in SLIPS.items():
        side = np.array([-way[1], way[0]])
        near = np.flatnonzero((abs(x-head[0]) < bank+24.) & (abs(y-head[1]) < bank+24.))
        if not len(near):
            continue
        z = z.copy()
        q = np.stack([x[near], y[near]], 1)-head
        s, off = q@way, abs(q@side)
        top, low = land(name, head), float(level(river, _at(river, head)))-.04
        fall = (top-low)/bank
        # In the water it goes on over the bed, which falls away more steeply.
        out = np.maximum(s-bank, 0.)
        floor = np.where(s < bank, top-fall*s, low-.18*np.minimum(out, 6.)-.45*np.maximum(out-6., 0.))
        aside = 1.15*np.maximum(off-HALF-.4, 0.)
        on = (s > 0.) & (s < bank+24.) & (off < 9.)
        z[near[on]] = np.maximum(np.minimum(z[near], np.maximum(floor, low-FLOOR)+aside), floor-aside)[on]
    return z


def wet(land, river, x, y, begin, end):
    """Where there is water in a reach."""
    gap, at = run(river, x, y)
    on = np.flatnonzero((gap < half(river, at)+4.) & (at > begin) & (at < end))
    out = np.zeros(x.shape, bool)
    out[on] = land.height(x[on], y[on]) < level(river, at[on])
    return out


def squares(land, boats):
    """The middles of the squares of open water, and which of them are deep.
    boats are boxes of what floats there, as middle, way and halves."""
    rows = []
    for river, begin, end in REACHES.values():
        line = plan.resample(np.asarray(RIVERS[river][0], float), 2.)
        s = run(river, *line.T)[1]
        line = line[(s > begin-2.) & (s < end+2.)]
        lo, hi = np.floor(line.min(0)-62.), np.ceil(line.max(0)+62.)
        x, y = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0])+.5, np.arange(lo[1], hi[1])+.5, indexing='ij'))
        gap, at = run(river, x, y)
        on = (gap < half(river, at)+2.) & (at > begin) & (at < end)
        x, y, at = x[on], y[on], at[on]
        # All of the square has to be water.
        under = np.max([land.height(x+a, y+b) for a in (-.45, 0., .45) for b in (-.45, 0., .45)], 0)
        free = under < level(river, at)-.02
        for mid, way, long, wide in boats:
            q = np.stack([x, y], 1)-mid
            free &= (abs(q@way) > long+.7) | (abs(q@np.array([-way[1], way[0]])) > wide+.7)
        rows.append(np.stack([x, y, level(river, at)-under], 1)[free])
    return np.concatenate(rows)


def deep(rows):
    """The boxes over open water in which others would drown."""
    q = rows[rows[:, 2] > DEEP]
    i, j = np.floor(q[:, :2]/CELL).astype(int).T
    return np.array(wood.merged(i, j, CELL), float).reshape(-1, 4)


def basins(land):
    """The shores of the reaches in pieces, and how high the water stands."""
    out = []
    for river, begin, end in REACHES.values():
        fine = plan.resample(np.asarray(RIVERS[river][0], float), 2.)
        s = run(river, *fine.T)[1]
        for a in np.arange(begin, end-OVER, LONG-OVER):
            b = min(a+LONG, end)
            line = fine[(s > a) & (s < b)]
            lo, hi = np.floor(line.min(0)-64.), np.ceil(line.max(0)+64.)
            x, y = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0], STEP), np.arange(lo[1], hi[1], STEP), indexing='ij'))
            mask = wet(land, river, x, y, a, b).reshape(int(round((hi[0]-lo[0])/STEP)), -1)
            ring = outline(mask, lo, STEP, line[len(line)//2])
            q = line[::max(1, len(line)//3)]
            stands = np.column_stack([q, level(river, run(river, *q.T)[1])])
            out.append(dict(outline=np.round(ring, 3).tolist(), levels=np.round(stands, 3).tolist()))
    return out
