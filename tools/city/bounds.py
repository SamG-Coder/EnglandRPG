"""What closes the open ground of the city where no house, wall or fence does.

Streets run between houses, but a green, a quay or the road before a bar has sides on
which nothing was built. One was stopped there by the end of the map. When everything
stands, this looks along the border of all that one can reach, as tools/edges.py does
in a finished scene, and sets a fence of cleft oak wherever nothing is to be seen, or a
dead hedge outside the walls."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

import land
import plan

sys.path.append(str(Path(__file__).parent.parent))
import edges  # noqa: E402

PITCH = .25                      # of the map on which one looks for it
STAND = .42                      # so far beyond where he is stopped a fence stands
LEAST = 1.2                      # metres of border that are worth a fence


class Built(edges.Place):
    """The city before it is written."""

    def __init__(self, city, boxes, wet):
        g = city.ground
        nx, ny = (np.round((g.upper-g.lower)/PITCH)+1).astype(int)
        self.lower, self.pitch, self.eye = np.array(g.lower, float), PITCH, np.array(plan.START, float)
        xs, ys = g.lower[0]+np.arange(nx)*PITCH, g.lower[1]+np.arange(ny)*PITCH
        self.z = np.empty((ny, nx))
        for j in range(0, ny, 200):
            y, x = np.meshgrid(ys[j:j+200], xs, indexing='ij')
            self.z[j:j+200] = city.land_height(x, y)
        self.boxes, self.wet = [np.asarray(boxes, float)], [np.asarray(wet, float).reshape(-1, 4)]
        self.plants, self.scenes = city.trees()+city.lane_trees(), []
        self.city = city

    def seen(self):
        out, self.tall = np.zeros(self.z.shape, bool), np.zeros(self.z.shape, bool)
        for name, (v, f) in self.city.parts:
            if not name.startswith(('Ground |', 'Horizon', 'Far ')):
                self.stands(out, edges.sampled(v[:, :3].astype(float), f, PITCH))
        for name, mesh in self.city.stock.items():
            v, f = mesh.arrays()
            rows = np.array(self.city.patches[name], float).reshape(-1, 7)
            if edges.stops(name) and len(v) and len(rows) and np.ptp(v[:, 2]) > edges.LOW:
                self.copies(out, v[:, :3].astype(float), f, rows)
        # A trunk is reason enough to stop.
        self.stems(out)
        return out, out & self.tall


def pieces(place, bare, on, long=2.):
    """Pieces of fence along the bare parts of the border: the middle of each, the way it
    goes, and its length."""
    inner = ndimage.distance_transform_edt(on)
    outer = ndimage.distance_transform_edt(~on)
    field = ndimage.gaussian_filter(np.where(on, -inner, outer), 1.6)
    dy, dx = np.gradient(field)
    left = {tuple(q) for q in np.argwhere(bare)}
    ids, _ = ndimage.label(bare, np.ones((3, 3)))
    size = np.bincount(ids.ravel())*place.pitch
    out = []
    reach = int(np.ceil(long/place.pitch))
    for cell in sorted(left):
        if cell not in left or size[ids[cell]] < LEAST:
            continue
        j, i = cell
        n = np.array([dx[cell], dy[cell]])
        n /= max(np.hypot(*n), 1e-9)
        d = np.array([-n[1], n[0]])
        # as far along the border as it runs straight
        run = [0.]
        for a in range(j-reach, j+reach+1):
            for b in range(i-reach, i+reach+1):
                if (a, b) in left:
                    u, w = np.array([b-i, a-j])@d*place.pitch, np.array([b-i, a-j])@n*place.pitch
                    if abs(w) < .38 and abs(u) < long-.05:
                        run.append(u)
        lo, hi = min(run), max(run)
        if hi-lo > long:
            hi = lo+long
        for a in range(j-reach, j+reach+1):
            for b in range(i-reach, i+reach+1):
                if (a, b) in left:
                    u, w = np.array([b-i, a-j])@d*place.pitch, np.array([b-i, a-j])@n*place.pitch
                    if abs(w) < .55 and lo-.13 <= u <= hi+.13:
                        left.discard((a, b))
        left.discard(cell)
        at = place.lower+place.pitch*(np.array([i, j])+.5)+n*STAND+d*.5*(lo+hi)
        out.append((at, d, max(hi-lo+.30, .5)))
    return out


def joined(rows, reach=.95):
    """The same pieces with their ends brought together where two of them nearly meet, so that
    no gap is left at a corner."""
    if len(rows) < 2:
        return rows
    ends = np.array([[at-.5*long*d, at+.5*long*d] for at, d, long in rows])
    flat = ends.reshape(-1, 2)
    gap = np.hypot(*(flat[:, None]-flat[None]).transpose(2, 0, 1))
    i, j = np.nonzero(np.triu(gap < reach, 1))
    done = np.zeros(len(flat), bool)
    for k in np.argsort(gap[i, j], kind='stable'):
        a, b = i[k], j[k]
        if a//2 != b//2 and not (done[a] or done[b]):
            flat[a] = flat[b] = .5*(flat[a]+flat[b])
            done[a] = done[b] = True
    out = []
    for (a, b), row in zip(flat.reshape(-1, 2, 2), rows):
        long = np.hypot(*(b-a))
        out.append((.5*(a+b), (b-a)/long, long+.05) if long > .3 else row)
    return out


def close(city, boxes, wet, paling, hedge):
    """Fence the city's bare borders. paling and hedge set one piece of so many metres."""
    place = Built(city, boxes, wet)
    on, bare, all_ = edges.stretches(place, LEAST)
    print('borders with nothing on them', round(float(bare.sum()*PITCH)), 'm in', len(all_), 'stretches', [(np.round(at).astype(int).tolist(), round(float(long))) for at, long in all_[:12]])
    count = 0
    for at, d, long in joined(pieces(place, bare, on)):
        _, side = city.ground.wall_side(*at[:, None])
        # The lane to the village has hedges of its own.
        if getattr(city, 'lane', None) is not None and city.lane.holds(*(at+city.lane.shift[:2])[:, None], 30., 1.)[0]:
            continue
        (hedge if side[0] > 24. else paling)(at, d, long)
        count += 1
    print('pieces of fence there', count)
    return count


assert land
