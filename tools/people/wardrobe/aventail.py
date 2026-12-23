"""The mail that hangs from a bascinet over neck and shoulders.

Each link of the sheet is a node here. Two links that go through each other
can part only as far as the rings let them, so the sheet opens and closes like
real mail. Some rows let in a few more links than the row above has, and so the
sheet widens over the shoulders. Its upper row is sewn to the leather band and
passes under the lower lip. Two small pieces at the cheeks belong to the helmet
and close the sides of the face. See docs/history/armour.md. All in
millimetres.
"""

import struct

import numpy as np
from mesh import unit, write_item
from scipy.spatial import ConvexHull, cKDTree

from . import bascinet, cord, cut, links, motion
from .fit import studio
from .hang import length, sparse
from .panels import quads, ramp

NAME = "aventail"
ROUND = 116  # links in the uppermost row
ROWS = 23
WIDER = (4, 7, 10, 13, 16)  # rows that have eight links more than the last
#: Mail on mail, and mail on a beard or a bare neck.
MAIL, FLESH = 7.6, 9.0
LINING = 10.0  # from the outside of the plate through the stuffed canvas
MASS = 8.4  # kg per square metre
STEP = 2  # links between two nodes of the moving sheet


class Face:
    """The lower half of a face, as far as the mail has to follow it."""

    def __init__(self, skin):
        top = skin[:, 2].max()
        self.skin = skin[(skin[:, 1] < -5.0) & (skin[:, 2] < top - 120.0) & (skin[:, 2] > top - 262.0)]
        z = np.arange(top - 246.0, top - 150.0, 2.0)
        y = np.array([self.front(0.0, k) for k in z])
        # The chin is the lowest place that stands out. The lip lies above it.
        chin = next(k for k in range(4, len(z) - 4) if y[k] == y[k - 4 : k + 5].min())
        lip = chin + int(np.argmax(y[chin : chin + 14]))
        self.chin, self.lip = z[chin], z[lip]

    def front(self, x, z):
        """How far forward the skin comes at a place on both sides."""
        near = np.hypot(np.abs(self.skin[:, 0]) - abs(x), self.skin[:, 2] - z) < 4.0
        return self.skin[near, 1].min() if near.any() else 40.0


def corner(rim, held):
    """Steps of the edge at which the band turns from the cheek to the neck."""
    low = rim.point[:, 2] < rim.skull.head.rim + 13.0 * rim.skull.head.size
    k = np.arange(len(low))
    inside = np.flatnonzero(low & (k > held[0]) & (k < held[1]))
    return int(inside[0]), int(inside[-1])


def upper(face, rim, held):
    """The line of the uppermost row, from the chin round his left side."""
    first, last = corner(rim, held)
    k = np.arange(first, last + 1)
    band, _ = rim.inside(k, np.full(len(k), bascinet.BAND[0] - 1.0), np.full(len(k), 2.4))
    start = band[0]
    x = np.linspace(0.0, start[0], 40)
    z = face.lip + (start[2] - face.lip) * ramp(x, 14.0, start[0])
    y = np.array([face.front(a, b) for a, b in zip(x, z, strict=True)]) - FLESH - 1.0
    # It hangs taut between the chin and the band.
    p = np.column_stack((np.r_[x, -x, 0.0], np.r_[y, y, 60.0]))
    p = np.vstack((p, start[:2], start[:2] * [-1.0, 1.0]))
    hull = p[ConvexHull(p).vertices]
    hull = hull[np.argsort(hull[:, 0])]
    hull = hull[hull[:, 1] < start[1] + 1.0]
    chin = np.column_stack((x, np.interp(x, *hull.T), z))
    left = chin[:-1]
    right = left[::-1] * [-1.0, 1.0, 1.0]
    line = np.vstack((left, band, right[:-1], left[:1]))
    run = np.r_[0.0, np.cumsum(length(np.diff(line, axis=0)))]
    keep = np.r_[True, np.diff(run) > 1e-6]
    return line[keep], run[keep]


class Ground:
    """What the sheet lies on: the mail of the shoulders, the collar of the
    coat, neck, chin and beard."""

    def __init__(self, skin, normals, mail, collar, h):
        near = (skin[:, 2] > 1400.0 + h) & (skin[:, 2] < 1560.0 + h) & (np.abs(skin[:, 0]) < 130.0)
        p, n = skin[near], normals[near]
        some = sparse(p, n, 4.0)
        parts = [(p[some] + (FLESH - MAIL) * n[some], n[some])]
        p, n = collar
        some = sparse(p, n, 4.0)
        parts.append((p[some] - (MAIL - links.HALF - 1.0) * n[some], n[some]))
        for name in cut.NAMES:
            q, m = (f[name][::3, ::3].reshape(-1, 3) for f in (mail.point, mail.normal))
            high = q[:, 2] > 1230.0 + h
            parts.append((q[high], m[high]))
        self.point, self.normal = (np.concatenate(k) for k in zip(*parts, strict=True))
        self.tree = cKDTree(self.point)

    def under(self, x):
        """A smooth place and direction beneath each link."""
        away, k = self.tree.query(x, k=9, workers=4)
        n = self.normal[k]
        alike = np.maximum((n * n[:, :1]).sum(-1), 0.0)
        w = (1.0 - (away / (away[:, -1:] + 1e-3)) ** 2) ** 2 * alike**2 + 1e-6
        w /= w.sum(1, keepdims=True)
        out = unit((n * w[..., None]).sum(1))
        return (self.point[k] * w[..., None]).sum(1), out, away[:, 0]


class Net:
    """Which link goes through which. A place round the sheet is counted in
    links of the uppermost row."""

    def __init__(self):
        place = np.arange(ROUND, dtype=float)
        self.place, self.row, left, right = [place], [np.zeros(ROUND, int)], [], []
        first = [0, ROUND]
        for j in range(1, ROWS):
            above, n = self.place[-1], len(self.place[-1])
            # A link hangs between two neighbours. One that is let in hangs
            # from a single link.
            a = np.arange(n)
            b = (a + 1) % n
            p = above + 0.5 * np.mod(above[b] - above, ROUND)
            if j in WIDER:
                k = ((np.arange(8) + (0.25 if j % 2 else 0.75)) * n / 8.0).astype(int)
                a, b, p = np.r_[a, k], np.r_[b, k], np.r_[p, above[k]]
            order = np.argsort(np.mod(p, ROUND))
            left.append(first[-2] + a[order])
            right.append(first[-2] + b[order])
            self.place.append(np.mod(p, ROUND)[order])
            self.row.append(np.full(len(p), j))
            first.append(first[-1] + len(p))
        self.first = np.array(first)
        self.row = np.concatenate(self.row)
        self.left, self.right = np.concatenate(left), np.concatenate(right)
        k = np.arange(first[-1])
        self.next = np.where(np.isin(k + 1, first), self.first[self.row], k + 1)

    def pairs(self):
        """Links that go through each other, in groups that share none."""
        child = np.arange(ROUND, self.first[-1])
        single = self.left == self.right
        odd = self.row[child] % 2 == 1
        for own in (odd, ~odd):
            yield child[own & ~single], self.left[own & ~single]
            yield child[own & ~single], self.right[own & ~single]
            if (own & single).any():
                yield child[own & single], self.left[own & single]

    def below(self):
        """Links that hang under another one, two rows down."""
        child = np.arange(self.first[2], self.first[-1])
        return child, self.right[self.left[child - ROUND] - ROUND]


def settle(net, top, ground, rounds=1500):
    """Let the sheet fall from a flat brim until it hangs and lies."""
    middle = top[:, :2].mean(0)
    ring = np.vstack((top, top[:1]))
    place = np.concatenate(net.place)
    base = np.stack([np.interp(place, np.arange(ROUND + 1), k) for k in ring.T], -1)
    out = np.column_stack((unit(base[:, :2] - middle), np.zeros(len(base))))
    x = base + net.row[:, None] * (5.8 * out - [0.0, 0.0, 1.2])
    v = np.zeros_like(x)
    dt = 1.0 / 240.0
    first = x[:ROUND].copy()
    joined, (low, high) = list(net.pairs()), net.below()
    beside = ((net.next, 5.8), (net.next[net.next], 10.6))
    share = 0.25 / np.maximum(np.bincount(high, minlength=len(x)), 1)[high]
    where = way = known = None
    for turn in range(rounds):
        old = x.copy()
        v *= 0.985 if turn < rounds // 2 else 0.95
        # Without weight at the end, so that no link stays pulled too far.
        v[:, 2] -= 9810.0 * min(1.0, (rounds - turn) / 80.0) * dt
        x += v * dt
        if turn % 4 == 0:
            where, way, away = ground.under(x)
            known = away < 70.0
        for _ in range(7):
            for a, b in joined:
                d = x[b] - x[a]
                size = length(d)
                less = np.minimum(0.5 * (size - links.SHUT), 0.0)
                off = np.where(size > links.OPEN, size - links.OPEN, less)
                d *= (0.5 * off / (size + 1e-9))[:, None]
                x[a] += d
                x[b] -= d
            for other, least in beside:
                d = x[other] - x
                size = length(d)
                d *= (0.25 * np.minimum(size - least, 0.0) / (size + 1e-9))[:, None]
                x += d
                x[other] -= d
            d = x[high] - x[low]
            size = length(d)
            d *= (np.minimum(size - 9.6, 0.0) / (size + 1e-9))[:, None]
            x[low] += 0.25 * d
            np.subtract.at(x, high, share[:, None] * d)
            depth = MAIL - ((x - where) * way).sum(1)
            depth = np.where(known & (depth > 0.0) & (depth < 60.0), depth, 0.0)
            x += depth[:, None] * way
            slip = x - old
            slip -= (slip * way).sum(1, keepdims=True) * way
            grip = np.minimum(1.0, 0.45 * depth / (length(slip) + 1e-9))
            x -= grip[:, None] * slip
            x[:ROUND] = first
        v = (x - old) / dt
        v *= np.minimum(1.0, 1500.0 / (length(v) + 1e-9))[:, None]
    return x


class Sheet:
    """The settled links. Row 0 is the upper one, places go round to his left."""

    def __init__(self, net, x):
        self.net, self.x = net, x
        before = np.empty_like(net.next)
        before[net.next] = np.arange(len(x))
        self.along = 0.5 * (x[net.next] - x[before])
        self.up = np.empty_like(x)
        for j in range(ROWS):
            own = slice(*net.first[j : j + 2])
            a, b = max(j - 1, 0), min(j + 1, ROWS - 1)
            self.up[own] = self.at(a, net.place[j]) - self.at(b, net.place[j])
        self.normal = unit(np.cross(self.along, self.up))

    def at(self, row, place, field=None):
        """A value at places along one row."""
        field = self.x if field is None else field
        first, own = self.net.first[row], self.net.place[row]
        n = len(own)
        i = np.searchsorted(own, np.mod(place, ROUND), "right") - 1
        k = (i + 1) % n
        wide = np.mod(own[k] - own[i], ROUND)
        t = (np.mod(np.asarray(place) - own[i], ROUND) / wide)[..., None]
        return field[first + i % n] * (1 - t) + field[first + k] * t


class Weave:
    """The coarse sheet that moves, two pieces joined before and behind."""

    def __init__(self, sheet):
        self.rows, self.cols = (ROWS - 1) // STEP + 1, ROUND // STEP // 2 + 1
        lines = np.arange(ROWS - 1, -1, -STEP)
        self.lines = lines
        grid = np.arange(2 * self.rows * self.cols).reshape(2, self.rows, self.cols)
        self.grid = grid
        column = np.arange(self.cols) * STEP
        self.column = np.stack((column, column + ROUND // 2))
        point, normal, taut = [], [], []
        for half in self.column:
            for k, j in enumerate(lines):
                p = sheet.at(j, half)
                point.append(p)
                normal.append(unit(sheet.at(j, half, sheet.normal)))
                t = np.zeros((self.cols, 2))
                wide = STEP * len(sheet.net.place[j]) / ROUND
                t[:-1, 0] = np.maximum(wide * 10.6, length(np.diff(p, axis=0)))
                if k + 1 < len(lines):
                    t[:, 1] = np.maximum(STEP * 7.2, length(sheet.at(lines[k + 1], half) - p))
                taut.append(t)
        self.point, self.normal, self.taut = (np.concatenate(k) for k in (point, normal, taut))
        # The upper row and the seams before and behind.
        self.group = np.stack([np.r_[grid[0, :, -1], grid[1, :, -1]], np.r_[grid[1, :, 0], grid[0, :, 0]]], 1)
        for a, b in self.group:
            self.normal[a] = self.normal[b] = unit(self.normal[a] + self.normal[b])

    def seams(self):
        g = np.repeat(np.arange(len(self.group)), 2)
        return np.column_stack((self.group.ravel(), g))

    def around(self):
        """Neighbours to the left, right, below and above, across the seams."""
        near = np.empty((self.grid.size, 4), np.int64)
        for k, g in enumerate(self.grid):
            other = self.grid[1 - k]
            left = np.column_stack((other[:, -2], g[:, :-1]))
            right = np.column_stack((g[:, 1:], other[:, 1]))
            below = np.vstack((g[:1], g[:-1]))
            above = np.vstack((g[1:], g[-1:]))
            near[g.ravel()] = np.stack((left, right, below, above), -1).reshape(-1, 4)
        return near

    def attach(self, row, place):
        """Corners and place of links given by their row and place round it."""
        r = (self.lines[0] - np.asarray(row, float)) / STEP
        half = (place >= ROUND / 2).astype(int)
        c = (place - half * ROUND / 2) / STEP
        i = np.clip(np.floor(r + 1e-9).astype(int), 0, self.rows - 2)
        j = np.clip(np.floor(c + 1e-9).astype(int), 0, self.cols - 2)
        g = self.grid
        corners = [g[half, i, j], g[half, i, j + 1], g[half, i + 1, j], g[half, i + 1, j + 1]]
        uv = [np.rint(np.clip(t, 0.0, 1.0) * 65535) for t in (c - j, r - i)]
        return np.column_stack([*corners, *uv]).astype("<u2")


def carried(weave, skin, h):
    """The part of the body that each node follows, given by a place on it.

    The upper row turns with the head. The hem lies on the shoulders and
    follows them. Between them the neck shares the turn."""
    share = np.tile(np.repeat(np.linspace(0.0, 1.0, weave.rows), weave.cols), 2)
    low = skin[(skin[:, 2] > 1230.0 + h) & (skin[:, 2] < 1470.0 + h)]
    place = low[cKDTree(low).query(weave.point)[1]]
    head = np.column_stack((np.zeros(len(share)), np.full(len(share), 10.0), np.full(len(share), 1558.0 + h)))
    t = ramp(share, 0.16, 0.92)[:, None]
    place = place * (1 - t) + head * t
    place[share > 0.99, 2] = 1600.0 + h
    return place


def save(path, weave, sheet, ground, place, maps):
    """The moving sheet in the layout of WVE3, with what it can touch."""
    x = weave.point
    share = np.tile(np.repeat(np.linspace(0.0, 1.0, weave.rows), weave.cols), 2)
    near = ground.tree.query(sheet.x[::3], k=30)[1].ravel()
    some = np.unique(near)
    some = some[motion.scatter(ground.point[some], 11.0, np.random.default_rng(1280))]
    body = motion.Body.__new__(motion.Body)
    body.points, body.normals = ground.point[some], ground.normal[some]
    body.kind = np.zeros(len(some), int)
    body.limb = np.full(len(some), motion.SHOULDER)
    body.near = body._neighbours()
    k = cKDTree(body.points).query(x)[1]
    clear = np.clip(((x - body.points[k]) * body.normals[k]).sum(1), 0.0, MAIL)
    travel = np.interp(share, [0.0, 0.5, 0.85, 1.0], [20.0, 13.0, 4.0, 0.0])
    nodes = np.column_stack((x * 0.001, travel * 0.001, weave.normal, clear * 0.001))
    cells = np.concatenate([quads(g) for g in weave.grid])
    seams = weave.seams()
    with path.open("xb") as f:
        f.write(struct.pack("<4sIII", b"WVE3", len(nodes), len(cells), len(maps)))
        nodes.astype("<f4").tofile(f)
        cells.astype("<u2").tofile(f)
        maps.tofile(f)
        f.write(struct.pack("<4I", 2, len(seams), 0, len(body.points)))
        f.write(struct.pack("<4f", MASS, 60.0, 3.0, 0.0))
        np.array([weave.grid.shape[1:]] * 2, "<u2").tofile(f)
        seams.astype("<u2").tofile(f)
        threads = np.zeros(len(nodes), motion.THREAD)
        threads["place"][:, :3] = place * 0.001
        threads["taut"] = weave.taut * 0.001
        threads["near"] = k
        threads["next"] = weave.around()
        threads.tofile(f)
        places = np.zeros(len(body.points), motion.PLACE)
        places["point"] = body.points * 0.001
        places["normal"] = body.normals
        places["limb"] = body.limb
        places["near"] = body.near
        places.tofile(f)


def village(a):
    return a[..., [0, 2, 1]] * [1.0, -1.0, 1.0]


def weld(place, along, up, odd, seed, *, wet=0.0, rubbed=0.0):
    """Links at the given places, as vertices and faces."""
    pitch = length(along)
    made = links.rings(studio(place), studio(along), studio(up), pitch, odd, seed)
    points, normals, faces = made
    n = len(place)
    wet, rubbed = (np.broadcast_to(np.asarray(k, float), n) for k in (wet, rubbed))
    return links.iron(village(points), village(normals), seed + 1, wet=wet, rubbed=rubbed), faces


def cheeks(face, rim, held, line, run):
    """Rows of links that close the sides of the face, rigid with the helmet."""
    first, _ = corner(rim, held)
    pitch = run[-1] / ROUND
    # Distance along the upper row from the chin to the band.
    start = rim.inside(np.array([first]), np.array([bascinet.BAND[0] - 1.0]), np.array([2.4]))[0][0]
    seam = run[np.argmin(length(line - start))]
    top = rim.point[held[0], 2] - 6.0
    k = np.arange(held[0], first + 1)
    height = rim.point[k, 2]
    out = []
    rows = int((top - start[2]) / links.ROW)
    for j in range(1, rows + 1):
        z = start[2] + j * links.ROW
        step = k[np.argmin(np.abs(height - z))]
        back, _ = rim.inside(np.array([step]), np.array([bascinet.BAND[0] - 1.0]), np.array([2.4]))
        edge, _ = rim.inside(np.array([step]), np.array([-1.0]), np.array([links.HALF]))
        t = np.clip((z - face.lip) / (top - face.lip), 0.0, 1.0)
        wide = edge[0, 0] - 1.0 - 44.0 * rim.skull.head.size * (1.0 - t) ** 1.7
        ahead = min(face.front(wide, z) - FLESH, edge[0, 1] + 16.0)
        path = np.array([back[0], edge[0], [wide, ahead, z]])
        path[:, 2] = z
        part = np.linspace(0, 1, 12)[:, None]
        fine = np.vstack([a + (b - a) * part for a, b in zip(path, path[1:])])
        for _ in range(8):
            fine[1:-1] = (fine[:-2] + 2 * fine[1:-1] + fine[2:]) / 4
        at = np.r_[0.0, np.cumsum(length(np.diff(fine, axis=0)))]
        # Columns go on from those of the row across the chin.
        c = np.arange(-2, 40) + 0.5 * (j % 2)
        s = seam - c * pitch
        s = s[(s > 1.0) & (s < at[-1])]
        if not len(s):
            continue
        p = np.stack([np.interp(s, at, q) for q in fine.T], -1)
        way = np.stack([np.interp(s, at, q) for q in np.gradient(fine, at, axis=0).T], -1)
        out.append((p, -pitch * unit(way), np.full(len(s), j % 2)))
    p, along, odd = (np.concatenate(q) for q in zip(*out, strict=True))
    up = np.broadcast_to([0.0, 0.0, links.ROW], p.shape)
    mirror = np.array([-1.0, 1.0, 1.0])
    both = np.concatenate((p, p * mirror)), np.concatenate((along, along * -mirror)), np.concatenate((up, up))
    return (*both, np.r_[odd, odd] > 0)


def thongs(rim, held):
    """Leather lacing that holds the uppermost links to the band."""
    first, last = held
    tint = np.array([0.150, 0.075, 0.038])
    step = np.arange(first + 5, last - 4, 13)
    p, n = rim.inside(step, np.full(len(step), bascinet.BAND[0] + 4.0), np.full(len(step), 2.6))
    q, _ = rim.inside(step, np.full(len(step), bascinet.BAND[0] - 2.5), np.full(len(step), 3.2))
    lean = np.roll(p, -1, 0) - p
    for k in range(len(step) - 1):
        path = [p[k] - 1.0 * n[k], p[k] + 1.2 * n[k], q[k] + 2.0 * n[k], q[k] + 0.35 * lean[k] + 0.6 * n[k]]
        path += [q[k] + 0.4 * lean[k] - 1.6 * n[k]]
        yield bascinet.soft(cord.line(studio(np.array(path)), 0.95, tint, False), 0.036, 0.66)


def under(tree, way, q, slack):
    """How far places stand out over the nearest part of a surface, and whether
    they lie straight above or below it and not beside its edge."""
    away, k = tree.query(q, workers=4)
    high = ((q - tree.data[k]) * way[k]).sum(1)
    aside = np.sqrt(np.maximum(away**2 - high**2, 0.0))
    return high, (aside < slack + 0.5 * np.abs(high)) & (away < 60.0), k


def hidden(folder, body, name, skull, sheet, cheek):
    """Hair that would pass through iron or lining is not shown, nor hair that
    nobody can see under the plate. Eyebrows, moustache and the beard beside
    the mail stay, and so does what lies flat behind the links."""
    from .coverage import strands

    v = np.memmap(folder / (body["asset"] + ".bin"), "<f4", "r", shape=(body["vertices"], 16))
    mail = np.vstack((sheet.x, cheek[0]))
    net = cKDTree(mail), np.vstack((sheet.normal, unit(np.cross(cheek[1], cheek[2]))))
    inside = skull.metal().ravel()
    own = inside > 0.0
    plate = cKDTree(skull.point.reshape(-1, 3)[own]), skull.normal.reshape(-1, 3)[own]
    spans = []
    for first, end, centre, _ in strands(folder, body):
        near = np.flatnonzero(centre[:, 2] > mail[:, 2].min() - 40.0)
        gone = np.zeros(len(first), bool)
        steps = np.linspace(0.0, 1.0, 8)
        at = first[near, None] + 3 * np.rint(steps * ((end - first)[near, None] // 3 - 1)).astype(np.int64)
        q = v[at.ravel(), :3].astype(float) * 1000.0
        high, over, k = under(*plate, q, 3.0)
        through = over & (high > -LINING)
        deep = over & (inside[own][k] > 35.0)
        high, over, _ = under(*net, q, 7.0)
        through |= over & (np.abs(high) < links.HALF + 0.6)
        through, deep, behind, before = (
            k.reshape(at.shape) for k in (through, deep, over & (high < 0.0), over & (high > 0.0))
        )
        gone[near] = through.any(1) | deep.all(1) | (behind.any(1) & before.any(1))
        begins = gone & ~np.r_[False, gone[:-1]]
        ends = gone & ~np.r_[gone[1:], False]
        if gone.any():
            spans.append(np.column_stack((first[begins], end[ends])))
    with (folder / (name + ".cover")).open("xb") as f:
        np.vstack(spans).astype("<u4").tofile(f)


def hang(skin, normals, mail, collar, h, rim, held):
    """The settled sheet, what it lies on and the links at the cheeks."""
    face = Face(skin)
    line, run = upper(face, rim, held)
    at = np.arange(ROUND) * run[-1] / ROUND
    top = np.stack([np.interp(at, run, k) for k in line.T], -1)
    ground = Ground(skin, normals, mail, collar, h)
    net = Net()
    return Sheet(net, settle(net, top, ground)), ground, cheeks(face, rim, held, line, run), line


def make(folder, bare, mail, collar, h):
    """The helmet with the mail that hangs from it, as two items."""
    skin, normals = bare
    high = skin[:, 2] > 1330.0 + h
    skin, normals = skin[high], normals[high]
    skull, rim, held, places, holes = bascinet.sit(skin)
    sheet, ground, cheek, line = hang(skin, normals, mail, collar, h, rim, held)
    row = sheet.net.row
    wet = 0.35 * ramp(row, ROWS - 5.0, ROWS - 1.0) + 0.6 * np.exp(-((row / 2.5) ** 2))
    v, t = weld(sheet.x, sheet.along, sheet.up, row % 2 > 0, 1280, wet=wet, rubbed=0.25)
    weave = Weave(sheet)
    maps = np.repeat(weave.attach(row, np.concatenate(sheet.net.place)), len(v) // len(row), 0)
    item = write_item(folder, "aventail", NAME, [("cloth", v, t)])
    save(folder / (NAME + ".cloth"), weave, sheet, ground, carried(weave, skin, h), maps)
    v, t = weld(*cheek, 1281, wet=0.25, rubbed=0.2)

    def helmet():
        yield from bascinet.metal(skull, rim, places, holes)
        yield ("metal", "head"), v, t
        yield from bascinet.rest(skull, rim, held, places, holes)
        for draw in thongs(rim, held):
            yield ("other", "head"), *draw

    helm = write_item(folder, "helmet", bascinet.NAME, helmet())
    return dict(item, fabric="mail"), helm, (skull, sheet, cheek)
