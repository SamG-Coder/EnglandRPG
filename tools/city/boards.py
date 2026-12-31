"""boards.py SCENE: where one thing that is really for sale lies on the board of each seller of York.

SCENE is the folder of the finished city. The boards are looked at from above.
Where something has already been sold between the goods there is room for one of
his wares, and the middle of the board is preferred. The list goes to
assets/life/york-boards.json, for the game to lay them there. Run it after the
city has been built and crowd.py has said who sells what."""
import collections
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT/'tools'))
import walkable  # noqa: E402
LIFE = ROOT/'assets/life'
# How far a board is looked at to both sides of him who sells, and before him.
WIDE, NEAR, FAR = 1.35, .10, 1.75
# Above the ground where he stands, in metres.
LOW, HIGH = .55, 1.20
CELL = .01
# So much lower or higher than the board a cloth on it may be.
FLAT = .010
# Free all round what lies there.
ROOM = .012
# He who buys has to reach it, from so far outside the board.
REACH = .85


def models():
    """The size of everything that has a shape."""
    out = {}
    for it in json.loads((LIFE/'objects.json').read_text(encoding='utf8')):
        raw = (ROOT/it['file']).read_bytes()
        assert raw[:4] == b'OB01', it['file']
        raw = zlib.decompress(raw[4:])
        many, k, points = struct.unpack_from('<I', raw)[0], 4, []
        for _ in range(many):
            w, h = struct.unpack_from('<II', raw, k+16)
            k += 24+12*w*h
            n, f = struct.unpack_from('<II', raw, k)
            v = np.frombuffer(raw, '<f4', 16*n, k+8).reshape(-1, 16)
            points.append(v[:, :3])
            k += 8+64*n+12*f
        p = np.concatenate(points)
        out[it['name']] = np.ptp(p, axis=0)
    return out


def covers(size, stands):
    """Half the short and half the long side of what it covers, as the game lays
    it: on its broadest side, unless it stands."""
    return .5*np.sort(size[:2] if stands else np.delete(size, size.argmin()))


def kinds():
    out = {}
    for f in sorted((LIFE/'things').glob('*.json')):
        d = json.loads(f.read_text(encoding='utf8'))
        for k in d if isinstance(d, list) else d['kinds']:
            out[k['id']] = k
    return out


class Scene:
    """The faces of the city, those of its copies included."""

    def __init__(self, folder):
        head = json.loads((folder/'york.json').read_text(encoding='utf8'))
        data = np.memmap(folder/'york.bin', 'u1', 'r')
        n, f = head['vertices'], head['triangles']
        self.v = np.frombuffer(data, '<f4', 16*n).reshape(-1, 16)
        self.t = np.frombuffer(data, '<u4', 3*f, 64*n).reshape(-1, 3)
        self.copies, start, self.parts, base = head['site']['patches'], 0, {}, []
        for part in head['parts']:
            end = start+part['triangles']
            if part['name'] in self.copies:
                self.parts[part['name']] = start, end
            else:
                base.append((start, end))
            start = end
        self.base = base
        rows = [(name, *row) for name, rows in self.copies.items() for row in rows]
        self.names, self.rows = np.array([r[0] for r in rows]), np.array([r[1:] for r in rows], float)
        self.own, self.wide = {}, {}

    def shape(self, name):
        if name not in self.own:
            a, b = self.parts[name]
            self.own[name] = self.v[:, :3][self.t[a:b]].astype(float)
            self.wide[name] = float(np.hypot(*np.moveaxis(self.own[name][..., :2], -1, 0)).max())
        return self.own[name]

    def near(self, spots, far):
        """The faces that do not come in copies, for each of these places."""
        out = [[] for _ in spots]
        for a, b in self.base:
            for i in range(a, b, 2_000_000):
                t = self.t[i:min(i+2_000_000, b)]
                p = self.v[t[:, 0], :2]
                keep = np.flatnonzero((p >= spots.min(0)-far).all(1) & (p <= spots.max(0)+far).all(1))
                cell = np.floor(p[keep]/far).astype(np.int64)
                key = cell[:, 0]*100003+cell[:, 1]
                order = np.argsort(key, kind='stable')
                key, keep = key[order], keep[order]
                for k, at in enumerate(spots):
                    c = np.floor(at/far).astype(np.int64)
                    for q in ((x, y) for x in (-1, 0, 1) for y in (-1, 0, 1)):
                        lo, hi = np.searchsorted(key, [(c[0]+q[0])*100003+c[1]+q[1]+s for s in (0, 1)])
                        if hi > lo:
                            out[k].append(self.v[:, :3][t[keep[lo:hi]]].astype(float))
        return out

    def there(self, at, far):
        """The faces of the copies that lie near to a place."""
        out = []
        for k in np.flatnonzero(np.hypot(*(self.rows[:, :2]-at).T) < far+4.):
            x, y, z, yaw, scale, dx, dy = self.rows[k]
            p = self.shape(str(self.names[k]))
            if np.hypot(x-at[0], y-at[1]) > far+scale*self.wide[str(self.names[k])]:
                continue
            c, s = np.cos(yaw)*scale, np.sin(yaw)*scale
            q = np.stack([c*p[..., 0]-s*p[..., 1], s*p[..., 0]+c*p[..., 1]], -1)
            out.append(np.concatenate([q+[x, y], (z+scale*p[..., 2]+dx*q[..., 0]+dy*q[..., 1])[..., None]], -1))
        return out


def seen(faces, at, d, ground):
    """The heights of what lies below eye level, from above: rows go away from
    him who sells, columns to his left."""
    p = np.concatenate(faces)
    side = np.array([-d[1], d[0]])
    q = np.stack([(p[..., :2]-at)@d, (p[..., :2]-at)@side, p[..., 2]-ground], -1)
    lo, hi = q.min(1), q.max(1)
    q = q[(hi[:, 0] > NEAR) & (lo[:, 0] < FAR) & (hi[:, 1] > -WIDE) & (lo[:, 1] < WIDE) & (hi[:, 2] > LOW) & (lo[:, 2] < HIGH)]
    n, m = round((FAR-NEAR)/CELL), round(2.*WIDE/CELL)
    high = np.full((n, m), -9.)
    size = np.ceil(np.ptp(q[..., :2], axis=1).max(1)/(.6*CELL)).astype(int)
    for k in np.unique(size):
        s = np.arange(k+1)/max(k, 1)
        a, b = (w.ravel() for w in np.meshgrid(s, s, indexing='ij'))
        a, b = a[a+b <= 1.+1e-9], b[a+b <= 1.+1e-9]
        mine = q[size == k]
        for i in range(0, len(mine), max(1, 4_000_000//len(a))):
            part = mine[i:i+max(1, 4_000_000//len(a))]
            r = part[:, None, 0]*(1.-a-b)[None, :, None]+part[:, None, 1]*a[None, :, None]+part[:, None, 2]*b[None, :, None]
            r = r.reshape(-1, 3)
            i0, j0 = np.floor((r[:, 0]-NEAR)/CELL).astype(int), np.floor((r[:, 1]+WIDE)/CELL).astype(int)
            on = (i0 >= 0) & (i0 < n) & (j0 >= 0) & (j0 < m) & (r[:, 2] < HIGH)
            np.maximum.at(high, (i0[on], j0[on]), r[on, 2])
    return high


def board(high):
    """The plane of the board, and where nothing lies on it."""
    x = NEAR+(np.arange(high.shape[0])+.5)*CELL
    best = None
    for slope in (0., .03, -.03):
        flat = high+slope*x[:, None]
        z = flat[(high > LOW) & (high < HIGH)]
        if len(z) < 400:
            return None
        count, edge = np.histogram(z, np.arange(LOW-.1, HIGH+.1, .004))
        two = count[:-1]+count[1:]
        k = int(two.argmax())
        if best is None or two[k] > 1.05*best[0]:
            best = two[k], edge[k+1], slope
    level = best[1]-best[2]*x[:, None]
    return level, abs(high-level) < FLAT


def spot(high, half):
    """The middle of the free place nearest to where it is seen and reached
    best, how high it is, and whether it lies across."""
    found = board(high)
    if found is None:
        return None
    level, free = found
    wide = np.flatnonzero((high > level-.02).any(1) & (abs(high-level) < .25).any(1))
    on = ndimage.binary_closing((abs(high-level) < .25) & (high > LOW), iterations=2)
    names, _ = ndimage.label(on)
    if not free.any() or not len(wide):
        return None
    main = np.bincount(names[free & (names > 0)]).argmax() if (free & (names > 0)).any() else 0
    if not main:
        return None
    free = ndimage.binary_opening(free & (names == main), iterations=1)
    rows, cols = np.nonzero(names == main)
    out, best = rows.max(), None
    for across in (False, True):
        u, v = half[::-1] if across else half
        # v along the board, u away from him
        a, b = (int(np.ceil((q+ROOM)/CELL)) for q in (u, v))
        room = ndimage.binary_erosion(free, np.ones((2*a+1, 2*b+1), bool))
        for i, j in zip(*np.nonzero(room)):
            if (out-i)*CELL > REACH:
                continue
            cost = 1.2*(out-i)*CELL+abs(j-cols.mean())*CELL+(.12 if across else 0.)
            if best is None or cost < best[0]:
                best = cost, NEAR+(i+.5)*CELL, (j+.5)*CELL-WIDE, float(np.broadcast_to(level, high.shape)[i, j]), across
    return best


def main(folder):
    scene, sizes, known = Scene(Path(folder)), models(), kinds()
    places = {p['id']: p for p in json.loads((LIFE/'york-places.json').read_text(encoding='utf8'))['places']}
    rounds = json.loads((LIFE/'york-rounds.json').read_text(encoding='utf8'))
    legs = {d['id']: d['legs'] for d in rounds['days']}
    work = {r['who']: legs[r['work']] for r in rounds['rounds']}
    stock = json.loads((LIFE/'york-stock.json').read_text(encoding='utf8'))['houses']
    where = {}
    for house in stock:
        to = next((leg['to'] for leg in work[house['who']] if isinstance(leg['to'], str) and
                   any(q in ('sells', 'stall') for q in leg['to'].split('-'))), None)
        if to is not None:
            where[house['who']] = to
    spots = np.array([places[to]['at'] for to in where.values()], float)
    base = scene.near(spots, 2.4)
    head = json.loads((Path(folder)/'york.json').read_text(encoding='utf8'))['site']
    heights = walkable.millimetres(Path(folder)/'york.json', head)
    boards, none, taken = [], [], set()
    for (who, to), at, faces in zip(where.items(), spots, base):
        d = np.array(places[to]['faces'], float)
        d /= np.hypot(*d)
        i, j = np.rint((at-head['lower'])/head['pitch']).astype(int)
        ground = heights[j, i]/1000.
        high = seen(faces+scene.there(at, 2.4), at, d, ground)
        wares = next(h for h in stock if h['who'] == who)['has']
        best = None
        for ware in wares:
            kind = known[ware['kind']]
            model = next((m for m in (kind['id'], kind.get('lies')) if m in sizes and m != 'bundle' and 'bundle' not in m), None)
            if model is None or ware['count'] < 2:
                continue
            it = spot(high, covers(sizes['torch-new' if model == 'torch' else model], kind['sort'] == 'drink'))
            if it is not None and (best is None or kind['price'][1] > known[best[1]]['price'][1]):
                best = it, kind['id'], model
        if best is None or to in taken:
            none.append((who, to))
            continue
        taken.add(to)
        (_, out, left, z, across), kind, _ = best
        p = at+d*out+np.array([-d[1], d[0]])*left
        turn = np.degrees(np.arctan2(d[1], d[0]))+(90. if across else 0.)
        boards.append(dict(kind=kind, whose=who, at=[round(float(q), 3) for q in (*p, ground+z)], degrees=round(float(turn % 360.)),
                           basis='C, where something has been sold on his board'))
    text = json.dumps(dict(about='One thing on the board of each seller of York that is really for sale. Made by tools/city/boards.py '
                                 'from the finished city, so change it there.', boards=boards), indent=1, ensure_ascii=False)
    (LIFE/'york-boards.json').write_text(text+'\n', encoding='utf8', newline='\n')
    print(len(boards), 'boards,', len(none), 'without room or without a ware that has a shape')
    print(dict(collections.Counter(b['kind'] for b in boards)))


if __name__ == '__main__':
    main(sys.argv[1])
