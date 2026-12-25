"""The two sunk lanes that belong to two places each. Both places get the same
strip of land from here, corner for corner, so that he can go over from one to
the other where nothing else can be seen."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import floor  # noqa: E402, F401
import kit  # noqa: E402
import way  # noqa: E402
import wood  # noqa: E402

TALL = ('oak', 'ash', 'elm', 'birch', 'ash-young', 'elm-young', 'alder', 'willow', 'rowan')
LEVELS = [(.125, 0., 3.5, 0.), (.25, 3.2, 10., .010), (.5, 9.4, 26., .025)]


class Lane:
    # half the width of the strip, and within which the older ground goes
    HALF, INNER = 26., 23.

    def __init__(self, land, name, stretch, lock, shift):
        self.land, self.name, self.stretch, self.lock, self.shift = land, name, stretch, lock, np.array(shift)

    def holds(self, x, y, half=INNER, less=1.5):
        """Whether the strip covers a point well."""
        far, s = way.ROAD.near(x, y)
        a, b = self.stretch
        return (abs(far) < half) & (s > a+less) & (s < b-less)

    def outline(self, half, less):
        """A closed line round it, in the way's own metres."""
        s = np.linspace(self.stretch[0]+less, self.stretch[1]-less, 60)
        p, d = way.ROAD.at(s)
        side = np.stack([-d[:, 1], d[:, 0]], 1)*half
        return np.concatenate([p+side, (p-side)[::-1]])

    def mesh(self):
        p = way.ROAD.points
        lo, hi = p.min(0)//64*64.-64., p.max(0)//64*64.+128.
        a, b = self.stretch

        def keep(x, y):
            s = way.ROAD.near(x, y)[1]
            return (s >= a) & (s <= b)
        return self.land.sheets(LEVELS, (lo[0], hi[0], lo[1], hi[1]), keep, np.random.default_rng([1368, ord(self.name)]))

    def plants(self, half=HALF):
        """Those rows of wood.grow that stand on it."""
        g = wood.grow(self.land, (self.stretch[0]+.5, self.stretch[1]-.5))
        on = abs(way.ROAD.near(g[1], g[2])[0]) < half
        return [v[on] for v in g]

    def behind(self):
        """The trees of the way beyond the strip, whose crowns look over its
        hedges."""
        a, b = self.stretch
        g = wood.grow(self.land, (b-.5, b+110.) if a <= 0. else (a-150., a+.5))
        on = np.isin(g[0], TALL) & (abs(way.ROAD.near(g[1], g[2])[0]) < 75.)
        return [v[on] for v in g]

    def sward(self):
        a, b = self.stretch
        return wood.sward(self.land, (a+.5, b-.5), 24.)

    def fallen(self):
        a, b = self.stretch
        return wood.fallen(self.land, (a+.5, b-.5))


def lanes(land):
    A, B = way.A, way.B
    return (Lane(land, 'A', (0., A[2]+46.), (A[1], A[2]), way.VILLAGE),
            Lane(land, 'B', (B[1]-46., way.station((85., 97.)+way.YORK[:2])), (B[1], B[2]+16.), way.YORK))


def annex(lane, tones, folder, grid):
    """Write a strip for the prepared village: as one of the places that
    src/scene/annex.rs adds to it. grid is where the village's field of heights
    begins, and its pitch."""
    from build import VILLAGE, Village, dressed  # the builder of York
    mean, dull, metres = tones
    shift = lane.shift
    v, f = lane.mesh().arrays()
    names = ['ground', 'sward']
    assert set(np.unique(v[:, 12])) == {kit.KIND['ground']}, 'the village knows nothing of this earth'
    v = dressed(v, {kit.KIND['ground']: 0}, mean, dull, metres)
    v[:, :3] -= shift.astype('f4')
    table = json.loads(VILLAGE.with_suffix('.surfaces.json').read_text())['maps']
    patches = {name: rows-np.array([*shift, 0., 0., 0., 0.]) for name, rows in lane.sward().items()}
    known = Village().rows
    assert all(name in known for name in patches)
    plants = lane.plants()
    kinds, x, y, scale, turn, lift = (np.concatenate(both) for both in zip(plants, lane.behind()))
    assert all((VILLAGE.parent/'trees'/f'{k}.treegen').exists() for k in set(kinds)), 'a tree that the village does not know'
    z = lane.land.height(x, y)+lift
    rows = [dict(species=str(k), root=np.round(np.array([a, b, c])-shift, 3).tolist(), angle=round(float(t), 3),
                 scale=round(float(s), 3)) for k, a, b, c, t, s in zip(kinds, x, y, z, turn, scale)]
    boxes = wood.stops(lane.land, plants, lane.stretch, [lane.stretch[1]-2.])-np.array([*shift[:2], *shift[:2]])
    # Beside the lane his ground ends where it always did.
    west, foot, (_, tall) = grid[0][0], grid[0][1], grid[2]
    boxes = np.concatenate([boxes, [[west-.5, foot, west, 115.5], [west-.5, 128.5, west, foot+grid[1]*tall]]])
    sunk, bare = lane.outline(lane.INNER, 1.5)-shift[:2], lane.outline(lane.HALF-.5, .5)-shift[:2]
    lower, pitch = np.array(grid[0]), grid[1]
    lo = np.floor((bare.min(0)-lower)/pitch)*pitch+lower
    # so far the field of the village can grow
    lo[0] = max(lo[0], lower[0]-pitch*(4096-grid[2][0]))
    nx, ny = np.ceil((bare.max(0)-lo)/pitch).astype(int)+1
    gy, gx = np.meshgrid(lo[1]+np.arange(ny)*pitch, lo[0]+np.arange(nx)*pitch, indexing='ij')
    high = lane.land.height(gx+shift[0], gy+shift[1])-shift[2]
    away, s = way.ROAD.near(gx+shift[0], gy+shift[1])
    # beside the strip the village keeps its own ground
    high[(abs(away) > lane.INNER) | (s < 1.) & (abs(away) > 6.)] = -400.
    name = f'lane-{lane.name.lower()}'
    head = dict(version=1, vertices=len(v), triangles=len(f), maps=[[n, table[n]['sha256']] for n in names],
                parts=[dict(name=f'Ground | lane {lane.name}', triangles=len(f), role='surface')],
                ground=dict(lower=lo.tolist(), shape=[int(nx), int(ny)],
                            height_mm=np.rint(1000.*high).astype(int).ravel().tolist()),
                barriers=np.round(boxes, 3).tolist(), interiors=[], bare=[np.round(bare, 3).tolist()],
                sunk=[np.round(sunk, 3).tolist()], plants=rows,
                patches={k: np.round(r, 4).tolist() for k, r in sorted(patches.items())})
    (Path(folder)/f'{name}.json').write_text(json.dumps(head))
    with (Path(folder)/f'{name}.bin').open('wb') as out:
        out.write(v.astype('<f4').tobytes())
        out.write(f.astype('<u4').tobytes())
    print(name, len(v), 'corners', len(f), 'triangles', len(rows), 'plants', sum(map(len, patches.values())), 'patches',
          len(boxes), 'barriers')
