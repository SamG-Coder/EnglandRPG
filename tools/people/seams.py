"""Finds and mends the places where the skin of a light body ends in sight.

python tools/people/seams.py FOLDER ...                 lists the faults
python tools/people/seams.py arms FULL_MAN ARMS.npz     takes the arms of a full man
python tools/people/seams.py mend ARMS.npz FOLDER ...   mends them, with these arms

light.py keeps the skin that shows while a man stands. As soon as he lifts a hand one sees
what lay behind the skirt of his coat, and into his cuffs. Two faults come of that: holes
of a few triangles in a hand, and skin that ends just inside a sleeve or a collar.

A small hole is closed with the corners at its rim. For large ones and for the wrists the
skin of a full man, who has all of his arms, is laid there by the map that all bodies share.
It begins a little below the skin that is there, and keeps within the sleeve. Folders need
new fight data afterwards. Metres.
"""

import json
import sys
from pathlib import Path

import numpy as np
from makehuman import Near
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from skull import ramp
from story import Wearer, inserted

HOLE = 16  # edges round a hole that is no opening, away from the hands
SMALL = 12  # edges round one that its own rim can close
UNDER = 0.040  # so far the skin has to go on below cloth
WISH = 0.060  # and if it does not go so far, it is made longer
REACH = 0.100  # and so far it goes when it is mended
SLEEVES = "cote", "aketon", "shirt"


def pairs(who, *slots):
    """The near things and the far things."""
    all_ = who.pieces(*slots)
    return [[p for p in all_ if bool(p.item.get("far")) == far] for far in (False, True)]


def skin(body):
    """The triangles of his skin, and for each corner the place that it shares with others."""
    t = body.t[: body.item["sections"][0]["triangles"]]
    # His hair comes behind the skin in the file, and is a hundred times as much.
    known = getattr(body, "known", None)
    if known is None or known[0] != len(t) or known[1] != len(body.v):
        _, weld = np.unique(np.round(body.v[: int(t.max()) + 1, :3], 5), axis=0, return_inverse=True)
        body.known = len(t), len(body.v), weld.ravel()
    return t, body.known[2]


def rims(body):
    """The rims of the skin: for each the corners in order, against the run of the faces."""
    t, weld = skin(body)
    a, b = t[:, [0, 1, 2]].ravel(), t[:, [1, 2, 0]].ravel()
    there = set(zip(weld[a].tolist(), weld[b].tolist(), strict=True))
    after = {}
    for i, j in zip(a.tolist(), b.tolist(), strict=True):
        x, y = int(weld[i]), int(weld[j])
        if x != y and (y, x) not in there:
            after.setdefault(y, []).append((x, j))
    out = []
    while after:
        first = next(iter(after))
        way, seen = [], {}
        at = first
        while at in after:
            seen[at] = len(way)
            to, corner = after[at].pop()
            if not after[at]:
                del after[at]
            way.append((at, corner))
            at = to
            if at in seen:
                out.append([c for _, c in way[seen[at] :]])
                for gone, _ in way[seen[at] :]:
                    seen.pop(gone, None)
                way = way[: len(way) - len(out[-1])]
    return out


def closed(p):
    """The smallest faces that close this ring of points."""
    n = len(p)
    cost, best = np.zeros((n, n)), np.zeros((n, n), int)
    for wide in range(2, n):
        for i in range(n - wide):
            j = i + wide
            some = [cost[i, k] + cost[k, j] + np.linalg.norm(np.cross(p[k] - p[i], p[j] - p[i])) for k in range(i + 1, j)]
            best[i, j] = i + 1 + int(np.argmin(some))
            cost[i, j] = min(some)
    out, left = [], [(0, n - 1)]
    while left:
        i, j = left.pop()
        if j - i > 1:
            k = best[i, j]
            out.append((i, k, j))
            left += [(i, k), (k, j)]
    return np.array(out)


def is_limb(p, stature):
    """Hands, arms and legs, where the skin has no openings of its own, and the throat."""
    x, z = abs(p[..., 0]), p[..., 2] - stature
    return ((x > 0.17) & (z < 1.35)) | (z < 0.5) | ((z > 1.2) & (z < 1.48))


def in_hand(p, stature, side=0):
    x = p[:, 0] * side if side else abs(p[:, 0])
    return bool(((x > 0.17) & (p[:, 2] - stature < 1.35) & (p[:, 2] - stature > 0.5)).all())


def ends(body, stature, side, low=None):
    """The rim where an arm goes into its sleeve: the highest one that goes all round. Skin
    that shows farther up through a slit is another matter."""
    own = [r for r in rims(body) if len(r) >= 10 and in_hand(body.v[r, :3], stature, side)]
    if low is not None:
        near = [r for r in own if body.v[r, 2].max() < low + 0.16 and np.ptp(body.v[r, :2], 0).min() > 0.025]
        own = near or own
    return max(own, key=lambda r: body.v[r, 2].max(), default=None)


def covered(body, ring, close=0.0017):
    """Whether other skin goes on where this rim ends."""
    t, weld = skin(body)
    on = np.zeros(weld.max() + 1, bool)
    on[weld[ring]] = True
    p = body.v[ring, :3].astype(float)
    p = (p + np.roll(p, 1, 0)) / 2
    middle = body.v[t, :3].mean(1)
    some = ~on[weld[t]].any(1) & (abs(middle - p.mean(0)).max(1) < abs(p - p.mean(0)).max() + 0.02)
    if some.sum() < 8:
        return False
    _, _, away = Near(body.v[:, :3].astype(float), t[some])(p, None, 8)
    # Mended rims have skin 0.3 to 1.6 mm away, open ones 1.9 mm and more.
    return bool((away < close).mean() > 0.8)


def holes(body, stature, lows=(None, None)):
    """All other rims of a hand, and small ones elsewhere."""
    top = [set(r) for r in (ends(body, stature, side, low) for side, low in zip((1, -1), lows, strict=True)) if r is not None]
    out = []
    for r in rims(body):
        p = body.v[r, :3]
        if len(r) < 3 or set(r) in top:
            continue
        side = 0 if p[:, 0].mean() > 0 else 1
        if in_hand(p, stature):
            if lows[side] is not None and p[:, 2].min() > lows[side] + UNDER:
                continue  # up in the sleeve
        elif len(r) > HOLE or not is_limb(p.mean(0), stature):
            continue
        if not covered(body, r):
            out.append(r)
    return out


def filled(body, stature, lows):
    """Close the small ones, each with corners of its own: the game wants all corners of a
    face on the map or none, and at a seam of the map they have to lie on one side of it."""
    found = [r for r in holes(body, stature, lows) if len(r) <= SMALL or not in_hand(body.v[r, :3], stature)]
    # A wide one would get a flat lid, or a wall through the neck.
    found = [r for r in found if np.ptp(body.v[r, :3], 0).max() < 0.025]
    corners, faces, count = [], [], 0
    for ring in found:
        new = body.v[ring].copy()
        known = new[:, 14] == -3
        if known.any():
            at = new[known, 12:14]
            at = at[np.linalg.norm(at - np.median(at, 0), axis=1).argmin()]
            ok = known & (np.linalg.norm(new[:, 12:14] - at, axis=1) < 0.03)
            near = np.flatnonzero(ok)[np.linalg.norm(new[:, None, :3] - new[None, ok, :3], axis=2).argmin(1)]
            # Colours off the map are whole ones, and on it they only change it.
            for column in (slice(7, 11), slice(12, 15)):
                new[:, column] = new[near, column]
        faces.append(closed(new[:, :3].astype(float)) + count)
        corners.append(new)
        count += len(new)
    if found:
        inserted(body, np.concatenate(corners), np.concatenate(faces))
    return len(found)


SLIT = 0.0045  # so wide a crack between two pieces of skin is closed


def slits(body, stature):
    """On the neck: rims that run beside each other with a crack between them. For each edge
    of such a rim the corner across."""
    t, weld = skin(body)
    a, b = t[:, [0, 1, 2]].ravel(), t[:, [1, 2, 0]].ravel()
    x, y = weld[a].astype(np.int64), weld[b].astype(np.int64)
    many = int(weld.max()) + 1
    v = body.v
    z = v[a, 2] - stature
    open_ = (x != y) & ~np.isin(y * many + x, x * many + y) & (z > 1.36) & (z < 1.56)
    # Not the lining of the mouth, and nothing that lies on the inside.
    open_ &= np.hypot(v[a, 0], v[a, 1] - np.median(v[np.unique(t)][abs(v[np.unique(t), 2] - stature - 1.48) < 0.01, 1])) > 0.03
    a, b = a[open_], b[open_]
    if len(a) < 4:
        return np.zeros((0, 3), int)
    p = v[:, :3].astype(float)
    ends_ = np.unique(np.concatenate((a, b)))
    d, k = cKDTree(p[ends_]).query((p[a] + p[b]) / 2, 12, distance_upper_bound=SLIT)
    out = []
    for i in range(len(a)):
        best = None
        for far, j in zip(d[i], k[i], strict=True):
            if not np.isfinite(far):
                break
            c = ends_[j]
            if weld[c] in (weld[a[i]], weld[b[i]]):
                continue
            n = np.cross(p[a[i]] - p[b[i]], p[c] - p[b[i]])
            # It has to face as the skin does, and lie across the crack and not along the rim.
            if n @ v[a[i], 4:7] > 0.5 * np.linalg.norm(n) and np.linalg.norm(n) > 1e-9:
                best = c
                break
        if best is not None:
            out.append((b[i], a[i], best))
    return np.array(out, int).reshape(-1, 3)


def zipped(body, stature):
    """Close them, twice: what is left between two faces is a crack again."""
    count = 0
    for _ in range(2):
        t = slits(body, stature)
        if not len(t):
            break
        c = body.v[t].copy()
        for column in (slice(7, 11), slice(12, 15)):
            c[..., column] = c[:, :1, column]
        inserted(body, c.reshape(-1, 16), np.arange(3 * len(t)).reshape(-1, 3))
        count += len(t)
    return count


def arm(body, stature, side):
    """The faces of the skin of one arm."""
    t, _ = skin(body)
    p = body.v[t, :3]
    return t[((p[..., 0] * side > 0.17) & (p[..., 2] - stature < 1.36) & (p[..., 2] - stature > 0.45)).all(1)]


def cuff(sleeves, side):
    """The end of the sleeve that goes farthest down, or nothing."""
    ends = [p.v[(p.v[:, 15] > 0.5) & (p.v[:, 0] * side > 0.17), 2] for p in sleeves]
    ends = [e.min() for e in ends if len(e)]
    return min(ends) if ends else None


class Sheet:
    """Faces on the map of the skin."""

    def __init__(self, v, t):
        # Faces at the seams of the map have corners far apart on it, or without a place.
        self.uv = v[:, 12:14].astype(float)
        wide = np.ptp(np.where((v[t, 14] == -3)[..., None], self.uv[t], np.inf), 1)
        self.t = t = t[np.nan_to_num(wide, nan=np.inf).max(1) < 0.02]
        self.tree = cKDTree(self.uv[t].mean(1))

    def at(self, uv, count=16):
        """For each place the face it lies in, or -1, and its shares of the three corners."""
        _, near = self.tree.query(uv, count)
        a, b, c = (self.uv[self.t[near][..., k]] for k in range(3))
        q = uv[:, None]
        cross = lambda m, n: m[..., 0] * n[..., 1] - m[..., 1] * n[..., 0]  # noqa: E731
        whole = cross(b - a, c - a)
        whole = np.where(abs(whole) < 1e-14, np.nan, whole)
        w = np.stack((cross(b - q, c - q), cross(c - q, a - q), cross(a - q, b - q)), -1) / whole[..., None]
        inside = np.nan_to_num(w.min(-1), nan=-9.0)
        k = inside.argmax(1)
        rows = np.arange(len(uv))
        ok = inside[rows, k] > -0.02
        return np.where(ok, near[rows, k], -1), np.nan_to_num(w[rows, k])


def fitted(a, b):
    """The turn, size and way that bring the points a upon b."""
    ma, mb = a.mean(0), b.mean(0)
    u, s, vt = np.linalg.svd((b - mb).T @ (a - ma))
    d = np.array((1, 1, np.sign(np.linalg.det(u @ vt))))
    turn = u @ np.diag(d) @ vt
    size = (s * d).sum() / ((a - ma) ** 2).sum()
    return turn, size, mb - size * turn @ ma


class Arms:
    """The skin of both arms of a full man."""

    def __init__(self, path):
        with np.load(path) as f:
            self.v, self.t, self.stature = f["v"], f["t"].astype(int), float(f["stature"])
            self.neck, self.neck_t = f["neck"], f["neck_t"].astype(int)
        self.item = {"sections": [{"triangles": len(self.t)}]}


def taken(folder, out):
    folder = Path(folder)
    man = json.loads((folder / "resident.json").read_text())
    s = man["motion"]["stature"]
    item = next(i for i in man["items"] if i["slot"] == "body")
    path = folder / (item["asset"] + ".bin")
    v = np.memmap(path, "<f4", "r", shape=(item["vertices"], 16))
    t = np.memmap(path, "<u4", "r", offset=64 * item["vertices"], shape=(item["triangles"], 3))
    t = np.array(t[: item["sections"][0]["triangles"]]).astype(int)
    ids = np.unique(t)
    v = np.array(v[ids])
    t = np.searchsorted(ids, t)
    q, whole = v, t
    own = (abs(v[:, 0]) > 0.205) & (v[:, 2] - s < 1.15) & (v[:, 2] - s > 0.45)
    t = t[own[t].all(1)]
    # Hand and forearm are two pieces that touch. Pieces farther in are his hips.
    _, weld = np.unique(np.round(v[:, :3], 5), axis=0, return_inverse=True)
    w = weld.ravel()[t]
    links = coo_matrix((np.ones(2 * len(w)), (w[:, [0, 1]].ravel(), w[:, [1, 2]].ravel())), (w.max() + 1,) * 2)
    _, piece = connected_components(links, directed=False)
    count = np.bincount(piece[w[:, 0]])
    out_ = np.bincount(piece[w[:, 0]], abs(v[t, 0]).mean(1)) / np.maximum(count, 1)
    t = t[((out_ > 0.24) & (count > 300))[piece[w[:, 0]]]]
    ids, t = np.unique(t, return_inverse=True)
    v, t = onto_map(v[ids], t.reshape(-1, 3))
    nv, nt = np.array(q), whole
    own = (abs(nv[:, 0]) < 0.21) & (nv[:, 2] - s > 1.20) & (nv[:, 2] - s < 1.56)
    nt = nt[own[nt].all(1)]
    # Not the lining of his mouth and throat.
    middle = np.median(nv[own & (abs(nv[:, 0]) < 0.08) & (abs(nv[:, 2] - s - 1.48) < 0.01), 1])
    out_ = nv[nt, :2].mean(1) - (0, middle)
    far = np.linalg.norm(out_, axis=1)
    nt = nt[(far > 0.030) & ((nv[nt, 4:6].mean(1) * out_).sum(1) > -0.1 * far)]
    ids, nt = np.unique(nt, return_inverse=True)
    nv, nt = coarser(*onto_map(nv[ids], nt.reshape(-1, 3)))
    np.savez_compressed(out, v=v, t=t.astype("<u4"), stature=s, neck=nv, neck_t=nt.astype("<u4"))


def coarser(v, t, cell=0.0045):
    """Fewer corners, for skin that lies below cloth: one for each small cube, on each side
    of a seam of the map."""
    key = np.column_stack((np.floor(v[:, :3] / cell), np.floor(v[:, 12:14] / 0.05))).astype(int)
    _, first, which = np.unique(key, axis=0, return_index=True, return_inverse=True)
    which = which.ravel()
    out = np.stack([np.bincount(which, v[:, k]) for k in range(16)], 1) / np.bincount(which)[:, None]
    out[:, 4:7] /= np.maximum(np.linalg.norm(out[:, 4:7], axis=1, keepdims=True), 1e-9)
    # What lies twice at a seam stays together.
    _, twin = np.unique(np.floor(v[first, :3] / cell).astype(int), axis=0, return_inverse=True)
    twin = twin.ravel()
    many = np.bincount(twin)[:, None]
    out[:, :3] = (np.stack([np.bincount(twin, out[:, k]) for k in range(3)], 1) / many)[twin]
    t = which[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    ids, t = np.unique(t, return_inverse=True)
    return out[ids].astype("f4"), t.reshape(-1, 3)


def onto_map(v, t):
    """Where the map has a seam the full men have corners without a place on it. Each face
    there gets corners of its own, all on the side of one that has a place."""
    known = v[:, 14] == -3
    seam = np.flatnonzero(~known[t].all(1))
    tree, places = cKDTree(v[known, :3]), v[known, 12:14]
    c = v[t[seam]].copy()
    middle = c[..., :3].mean(1)
    near = places[tree.query(middle)[1]]
    ok = known[t[seam]] & (np.linalg.norm(c[..., 12:14] - near[:, None], axis=-1) < 0.03)
    c[..., 12:14] = np.where(ok[..., None], c[..., 12:14], near[:, None])
    c[..., 14] = -3
    t = t.copy()
    t[seam] = len(v) + np.arange(3 * len(seam)).reshape(-1, 3)
    ids, t = np.unique(t, return_inverse=True)
    return np.concatenate((v, c.reshape(-1, 16)))[ids], t.reshape(-1, 3)


def longer(body, arms, sleeves, stature, side, low):
    """Skin for what is missing of a hand, and an arm that goes on under the sleeve."""
    mine = arm(body, stature, side)
    ring = ends(body, stature, side, low)
    if low is None or ring is None or len(mine) < 50:
        return 0
    high = max(body.v[ring, 2].max(), low + REACH)
    short = body.v[ring, 2].min() - low < WISH
    wide = [r for r in holes(body, stature, (low, low)) if in_hand(body.v[r, :3], stature, side)]
    if not short and not wide:
        return 0
    v = body.v
    ring = v[ring, :3]
    his = arm(arms, arms.stature, side)
    ids = np.unique(mine)
    ids = ids[(v[ids, 14] == -3) & (v[ids, 2] < ring[:, 2].max() + 0.001)]
    whole = Sheet(arms.v, his)
    f, w = whole.at(v[ids, 12:14].astype(float))
    ids, f, w = ids[f >= 0], f[f >= 0], w[f >= 0]
    there = (w[..., None] * arms.v[whole.t[f], :3]).sum(1)
    here = v[ids, :3].astype(float)
    # Skin that was made for pushed-up sleeves (story.py) has no true place on the map.
    off = np.linalg.norm(here - np.median(here[abs(there[:, 2] - arms.stature - 0.80) < 0.03], 0), axis=1)
    ids, there, here = ids[off < 0.16], there[off < 0.16], here[off < 0.16]
    # The wrist says how the arm lies.
    ok = abs(there[:, 2] - arms.stature - 0.835) < 0.035
    if ok.sum() < 30:
        return 0
    turn, size, way = fitted(there[ok], here[ok])
    for _ in range(3):
        off = np.linalg.norm(size * there @ turn.T + way - here, axis=1)
        near = ok & (off < max(1.8 * np.median(off[ok]), 0.002))
        turn, size, way = fitted(there[near], here[near])
    # What differs in the hand is taken from the skin round about, and fades out above it.
    used = np.unique(his)
    p = np.full((len(arms.v), 3), np.nan)
    p[used] = size * arms.v[used, :3].astype(float) @ turn.T + way
    base = size * there @ turn.T + way
    d, k = cKDTree(there).query(arms.v[used, :3].astype(float), 10)
    share = 1 / (d**2 + 0.001**2)
    share /= share.sum(1, keepdims=True)
    p[used] += (share[..., None] * (here - base)[k]).sum(1) * np.exp(-((d[:, :1] / 0.035) ** 2))
    # Which of his faces are missing here.
    lies = np.zeros(len(arms.v), bool)
    lies[used] = Sheet(v, mine).at(arms.v[used, 12:14].astype(float))[0] >= 0
    _, _, away = Near(v[:, :3].astype(float), mine)(p[used], None, 6)
    # What lies there in space counts. The map helps where it is close.
    lies[used] = (away < 0.0007) | (lies[used] & (away < 0.0015))
    z = p[his, 2]
    where = z.min(1) < high
    if not short:
        # The arm is there, whoever made it: the hand alone.
        where &= arms.v[his, 2].max(1) - arms.stature < 0.86
    missing = ~lies[his].any(1)
    # A face can span an opening with all of its corners on the rim.
    c = p[his]
    inner = np.stack((c.mean(1), *((c[:, k] + c[:, (k + 1) % 3]) / 2 for k in range(3))), 1)
    missing |= Near(v[:, :3].astype(float), mine)(inner.reshape(-1, 3), None, 6)[2].reshape(-1, 4).max(1) > (0.0025 if body.item.get("far") else 0.0012)
    missing &= where
    if not missing.any():
        return 0
    _, weld = np.unique(np.round(arms.v[:, :3], 5), axis=0, return_inverse=True)
    weld = weld.ravel()
    for _ in range(3):
        touched = np.zeros(weld.max() + 1, bool)
        touched[weld[his[missing]]] = True
        missing |= touched[weld[his]].any(1) & where
    some, t = np.unique(his[missing], return_inverse=True)
    t = t.reshape(-1, 3)
    q, n = p[some], arms.v[some, 4:7].astype(float) @ turn.T
    q -= 0.0003 * n
    q = below(q, v, mine, 0.0002)
    q = within(q, sleeves, side, low, ring[:, 2].max())
    new = arms.v[some].copy()
    new[:, :3], new[:, 4:7] = q, n
    d, k = cKDTree(here).query(q, 30)
    share = np.exp(-(((d - d[:, :1]) / 0.012) ** 2))
    share /= share.sum(1, keepdims=True)
    for column in (slice(3, 4), slice(7, 11)):
        new[:, column] = (share[..., None] * v[ids][k][..., column]).sum(1)
    new[:, 14], new[:, 15] = -3, 0
    inserted(body, new, t)
    return len(t)


def bare_ankle(who, body, side):
    """The rim of a bare foot and the hose it goes into, or nothing for one in a shoe."""
    far, s = bool(body.item.get("far")), who.stature
    own = [p.v[p.v[:, 0] * side > 0, :3] for p in who.pieces("hose", "boots") if bool(p.item.get("far")) == far and p.item["slot"] == "hose"]
    shoes = [p for p in who.pieces("boots") if bool(p.item.get("far")) == far and (p.v[:, 0] * side > 0).any()]
    if shoes or not own or not len(own[0]):
        return None
    rim = [body.v[r, :3] for r in rims(body) if len(r) > SMALL]
    rim = [p for p in rim if p[:, 0].mean() * side > 0 and p[:, 2].max() - s < 0.4]
    return (max(rim, key=lambda p: p[:, 2].max()), own[0]) if rim else None


def ankle(who, body, side, levels=9, sides=40):
    """The shin goes on up into the hose: a tube on what is there of the leg."""
    found = bare_ankle(who, body, side)
    if not found or found[0][:, 2].min() - found[1][:, 2].min() >= UNDER:
        return 0
    rim, hose = (p.astype(float) for p in found)
    low = rim[:, 2].min()
    t, _ = skin(body)
    ids = np.unique(t)
    ids = ids[(body.v[ids, 0] * side > 0) & (abs(body.v[ids, 2] - low) < 0.05) & (body.v[ids, 14] == -3)]
    leg = body.v[ids, :3].astype(float)
    middle = (lambda p: (p[:, :2].min(0) + p[:, :2].max(0)) / 2)(leg[abs(leg[:, 2] - low + 0.004) < 0.005])
    turn = np.linspace(0, 2 * np.pi, sides, endpoint=False)

    def wide(p, z, room):
        """How far these points are out in each direction at this height."""
        p = p[abs(p[:, 2] - z) < 0.007, :2] - middle
        if len(p) < 6:
            return np.full(sides, np.nan)
        off = abs(np.angle(np.exp(1j * (np.arctan2(p[:, 1], p[:, 0])[:, None] - turn))))
        r = np.where(off < 0.22, np.linalg.norm(p, axis=1)[:, None], np.nan)
        return np.nanmin(r, 0, initial=np.inf, where=np.isfinite(r)) - room

    up = low + np.linspace(-0.008, UNDER + 0.035, levels)
    last = wide(leg, low - 0.004, 0.0004)
    last = np.where(np.isfinite(last), last, np.nanmedian(last[np.isfinite(last)]))
    p = []
    for z in up:
        own, cloth = wide(leg, z, 0.0004), wide(hose, z, 0.0030)
        now = np.where(np.isfinite(own) & (z < low + 0.004), own, last)
        now = np.where(np.isfinite(cloth) & (z > low - 0.004), np.minimum(now, cloth), now)
        last = now
        p.append(np.column_stack((middle + now[:, None] * np.column_stack((np.cos(turn), np.sin(turn))), np.full(sides, z))))
    p = np.concatenate(p)
    near = ids[cKDTree(leg).query(np.where(p[:, 2:] > low, np.column_stack((p[:, :2], np.full(len(p), low - 0.002))), p))[1]]
    new = body.v[near].copy()
    new[:, :3] = p
    new[:, 4:7] = np.column_stack((np.tile(np.column_stack((np.cos(turn), np.sin(turn))), (levels, 1)), np.zeros(len(p))))
    i, j = np.meshgrid(np.arange(levels - 1), np.arange(sides), indexing="ij")
    a, b = (i * sides + j).ravel(), (i * sides + (j + 1) % sides).ravel()
    faces = np.concatenate((np.column_stack((a, b, b + sides)), np.column_stack((a, b + sides, a + sides))))
    # At a seam of the map a face keeps to one side.
    c = new[faces].copy()
    wide_ = np.ptp(c[..., 12:14], 1).max(1) > 0.03
    c[wide_, :, 12:14] = c[wide_, :1, 12:14]
    inserted(body, c.reshape(-1, 16), np.arange(3 * len(faces)).reshape(-1, 3))
    return len(faces)


COLLARS = "shirt", "cote", "aketon", "hood"
AROUND = 24  # directions round a neck


def turns(p, middle):
    """In which direction from the neck, as a number up to AROUND, and how far."""
    q = p[:, :2] - middle
    return ((np.arctan2(q[:, 0], -q[:, 1]) / (2 * np.pi)) % 1) * AROUND, np.linalg.norm(q, axis=1)


def collar(body, cloth, stature):
    """For each direction round the neck how high the cloth reaches that lies close to it,
    how low his skin goes, and the middle of the neck."""
    t, _ = skin(body)
    v = body.v[np.unique(t)]
    v = v[(np.hypot(v[:, 0], v[:, 1] - np.median(v[abs(v[:, 2] - stature - 1.48) < 0.01, 1])) > 0.020), :3]
    z = v[:, 2] - stature
    v = v[(z > 1.25) & (z < 1.60) & (abs(v[:, 0]) < 0.14)]
    middle = np.array((0.0, np.median(v[abs(v[:, 2] - stature - 1.50) < 0.015, 1])))
    c = np.concatenate([p.v[:, :3] for p in cloth])
    c = c[(c[:, 2] - stature > 1.33) & (c[:, 2] - stature < 1.62)]
    a, r = turns(v, middle)
    ca, cr = turns(c, middle)
    top, low = np.full(AROUND, np.nan), np.full(AROUND, np.nan)
    for k in range(AROUND):
        own, near = (abs((x - k + AROUND / 2) % AROUND - AROUND / 2) < 0.75 for x in (a, ca))
        if own.any():
            low[k] = v[own, 2].min()
            near &= cr < np.quantile(r[own], 0.9) + 0.05
        if near.any() and own.any():
            top[k] = c[near, 2].max()
    ok = np.isfinite(top)
    if ok.sum() > 3:
        top = np.interp(np.arange(AROUND), np.flatnonzero(ok), top[ok], period=AROUND)
    return top, low, middle


def deeper(body, arms, cloth, stature):
    """The neck goes on below the collar."""
    top, low, middle = collar(body, cloth, stature)
    if not np.isfinite(top).all() or np.nanmin(top - np.nan_to_num(low, nan=9.0)) >= UNDER:
        return 0
    v = body.v
    t, _ = skin(body)
    mine = t[((abs(v[t, 0]) < 0.17) & (v[t, 2] - stature > 1.22) & (v[t, 2] - stature < 1.56)).all(1)]
    his, whole = arms.neck_t, Sheet(arms.neck, arms.neck_t)
    ids = np.unique(mine)
    ids = ids[v[ids, 14] == -3]
    f, w = whole.at(v[ids, 12:14].astype(float))
    ids, f, w = ids[f >= 0], f[f >= 0], w[f >= 0]
    there = (w[..., None] * arms.neck[whole.t[f], :3]).sum(1)
    here = v[ids, :3].astype(float)
    ok = (here[:, 2] - stature < 1.52) & (np.linalg.norm(here - there - np.median(here - there, 0), axis=1) < 0.06)
    if ok.sum() < 60:
        return 0
    turn, size, way = fitted(there[ok], here[ok])
    for _ in range(3):
        off = np.linalg.norm(size * there @ turn.T + way - here, axis=1)
        near = ok & (off < max(2.0 * np.median(off[ok]), 0.004))
        turn, size, way = fitted(there[near], here[near])
    ids, there, here = ids[ok], there[ok], here[ok]
    base = size * there @ turn.T + way
    p = size * arms.neck[:, :3].astype(float) @ turn.T + way
    d, k = cKDTree(there).query(arms.neck[:, :3].astype(float), 10)
    share = 1 / (d**2 + 0.001**2)
    share /= share.sum(1, keepdims=True)
    p += (share[..., None] * (here - base)[k]).sum(1) * np.exp(-((d[:, :1] / 0.05) ** 2))
    old = Near(v[:, :3].astype(float), mine)
    c = p[his]
    inner = np.stack((c.mean(1), *((c[:, k] + c[:, (k + 1) % 3]) / 2 for k in range(3))), 1)
    missing = old(inner.reshape(-1, 3), None, 6)[2].reshape(-1, 4).max(1) > (0.0025 if body.item.get("far") else 0.0012)
    a, _ = turns(p, middle)
    high = np.interp(a, np.arange(AROUND), top, period=AROUND)
    where = (p[his, 2] > high[his] - 0.085).any(1) & (p[his, 2] < high[his] + 0.03).all(1)
    missing &= where
    _, weld = np.unique(np.round(arms.neck[:, :3], 5), axis=0, return_inverse=True)
    weld = weld.ravel()
    for _ in range(2):
        touched = np.zeros(weld.max() + 1, bool)
        touched[weld[his[missing]]] = True
        missing |= touched[weld[his]].any(1) & where
    if not missing.any():
        return 0
    some, t = np.unique(his[missing], return_inverse=True)
    q, n = p[some], arms.neck[some, 4:7].astype(float) @ turn.T
    # Where the old skin goes on over it the new one is not needed, but for a strip at the rim.
    f, w, away = Near(v[:, :3].astype(float), mine)(q, None, 6)
    rim = on_rim(v, mine)
    under = (away < 0.006) & (~rim[mine[f]] & (w > 0.02)).any(1)
    under &= cKDTree(v[rim, :3]).query(q)[0] > 0.007
    t = t.reshape(-1, 3)
    t = t[~under[t].all(1)]
    kept, t = np.unique(t, return_inverse=True)
    if not len(kept):
        return 0
    some, q, n = some[kept], q[kept], n[kept]
    q = below(q - 0.0003 * n, v, mine, 0.0010, 0.006)
    q = inwards(q, v[np.unique(mine), :3].astype(float), cloth, middle, top)
    new = arms.neck[some].copy()
    new[:, :3], new[:, 4:7] = q, n
    d, k = cKDTree(here).query(q, 30)
    share = np.exp(-(((d - d[:, :1]) / 0.012) ** 2))
    share /= share.sum(1, keepdims=True)
    for column in (slice(3, 4), slice(7, 11)):
        new[:, column] = (share[..., None] * v[ids][k][..., column]).sum(1)
    new[:, 14], new[:, 15] = -3, 0
    t = t.reshape(-1, 3)
    inserted(body, new, t)
    return len(t)


def inwards(q, old, cloth, middle, top, slope=0.25, room=0.003):
    """Under a collar the neck goes straight down and a little inwards. The chest of another
    man would come through the clothes. No place is as far out as the cloth in front of it."""
    c = np.concatenate([p.v[:, :3] for p in cloth]).astype(float)
    old = old[turns(old, middle)[1] > 0.030]
    (a, far), (oa, of), (ca, cf) = (turns(k, middle) for k in (q, old, c))
    size = 72
    apart = lambda x, k: abs((x * size / AROUND - k + size / 2) % size - size / 2)  # noqa: E731
    low, wide = np.full(size, np.nan), np.full(size, np.nan)
    for k in range(size):
        own = apart(oa, k) < 1.0
        if own.any():
            low[k] = old[own, 2].min()
            wide[k] = np.median(of[own & (old[:, 2] < low[k] + 0.010)])
    # The rim is jagged: what lies between its teeth counts as below it.
    low = np.array([np.nanmax(low[np.arange(k - 3, k + 4) % size]) for k in range(size)])
    # Single scraps of skin say nothing: a neck is round, and the line starts at the collar.
    wide = np.array([np.nanmedian(wide[np.arange(k - 5, k + 6) % size]) for k in range(size)])
    ok = np.isfinite(low) & np.isfinite(wide)
    wide = np.maximum(wide, 0.85 * np.median(wide[ok]))
    low = np.minimum(low, np.interp(np.arange(size) * AROUND / size, np.arange(AROUND), top, period=AROUND) + 0.015)
    at = a * size / AROUND
    low, wide = (np.interp(at, np.flatnonzero(ok), k[ok], period=size) for k in (low, wide))
    most = np.where(q[:, 2] < low, wide - slope * (low - q[:, 2]), wide + 0.010)
    # The cloth round about, on a surface unrolled from the middle of the neck.
    def flat(turn, z):
        return np.column_stack((turn * 2 * np.pi / AROUND * 0.08, z))

    near = cKDTree(flat(np.concatenate((ca, ca - AROUND, ca + AROUND)), np.tile(c[:, 2], 3)))
    d, k = near.query(flat(a, q[:, 2]), 12, distance_upper_bound=0.009)
    cover = np.where(np.isfinite(d), np.append(np.tile(cf, 3), np.inf)[k], np.inf).min(1) - room
    # A fold of a hood that lies in the neck itself does not press it flat.
    share = np.clip(np.minimum(most, np.maximum(cover, 0.8 * wide)) / np.maximum(far, 1e-6), 0.3, 1)
    q = q.copy()
    q[:, :2] = middle + (q[:, :2] - middle) * share[:, None]
    return q


def on_rim(v, t):
    """Which corners lie at the rim of these faces."""
    ids, which = np.unique(t, return_inverse=True)
    _, weld = np.unique(np.round(v[ids, :3], 5), axis=0, return_inverse=True)
    w = weld.ravel()[which].reshape(-1, 3)
    edges = np.sort(np.concatenate((w[:, [0, 1]], w[:, [1, 2]], w[:, [2, 0]])), 1)
    edges, count = np.unique(edges[edges[:, 0] != edges[:, 1]], axis=0, return_counts=True)
    open_ = np.zeros(weld.max() + 1, bool)
    open_[edges[count == 1]] = True
    out = np.zeros(len(v), bool)
    out[ids] = open_[weld.ravel()]
    return out


def below(q, v, t, room, far=0.004):
    """These points, no nearer than `room` under a surface that they came close to."""
    f, w, away = Near(v[:, :3].astype(float), t)(q, None, 6)
    foot, up = ((w[..., None] * v[t[f], k]).sum(1) for k in (slice(0, 3), slice(4, 7)))
    above = ((q - foot) * up).sum(1)
    # At a rim nothing goes on there under which it could lie.
    inside = (~on_rim(v, t)[t[f]] & (w > 0.02)).any(1)
    by = np.where((away < far) & inside, np.clip(above + room, 0, far + room), 0)[:, None] * up
    return q - by


def within(q, sleeves, side, low, rim, room=0.004):
    """Skin that runs straight up the middle of the sleeves, and inside them. At the rim,
    where it meets the wrist, nothing changes."""
    steps = np.arange(max(low, rim), low + REACH + 0.02, 0.008)
    line, wide, mine, big = [], [], [], []
    for z in steps:
        inner = None
        for s in sleeves:
            own = s.v[(s.v[:, 15] > 0.5) & (s.v[:, 0] * side > 0.15) & (abs(s.v[:, 2] - z) < 0.007), :2].astype(float)
            if len(own) > 12:
                m = (own.min(0) + own.max(0)) / 2
                r = np.quantile(np.linalg.norm(own - m, axis=1), 0.03)
                inner = (m, r) if inner is None or r < inner[1] else inner
        own = q[abs(q[:, 2] - z) < 0.007, :2]
        if inner and len(own) > 12:
            m = (own.min(0) + own.max(0)) / 2
            line.append((z, *inner[0]))
            mine.append((z, *m))
            wide.append(inner[1])
            big.append(np.linalg.norm(own - m, axis=1).max())
    if len(line) < 4:
        return q
    line, mine = np.array(line), np.array(mine)
    straight = [np.stack([np.polyval(np.polyfit(k[:, 0], k[:, j], 1), q[:, 2]) for j in (1, 2)], -1) for k in (line, mine)]
    share = ramp(rim, rim + 0.08, q[:, 2])[:, None]
    times = np.clip((np.quantile(wide, 0.1) - room) / max(big), 0.7, 1)
    q = q.copy()
    q[:, :2] += share * (straight[0] - straight[1] + (times - 1) * (q[:, :2] - straight[1]))
    return q


def faults(folder):
    """What is wrong, in words."""
    who, out = Wearer(folder), []
    s = who.stature
    for (body,), sleeves, form in zip(pairs(who, "body"), pairs(who, *SLEEVES), ("near", "far"), strict=True):
        lows = [cuff(sleeves, side) for side in (1, -1)]
        for r in holes(body, s, lows):
            x, y, z = body.v[r, :3].mean(0) - (0, 0, s)
            out.append(f"{form}: a hole of {len(r)} edges at {x:.3f} {y:.3f} {z:.3f}")
        for side, low, name in zip((1, -1), lows, ("left", "right"), strict=True):
            ring = ends(body, s, side, low)
            if ring is None:
                out.append(f"{form}: no {name} hand")
            elif low is not None and body.v[ring, 2].min() - low < UNDER:
                out.append(f"{form}: the {name} arm ends {1000 * (body.v[ring, 2].min() - low):.0f} mm above the cuff")
        for side, name in ((1, "left"), (-1, "right")):
            found = bare_ankle(who, body, side)
            if found and found[0][:, 2].min() - found[1][:, 2].min() < UNDER:
                out.append(f"{form}: the {name} leg ends {1000 * (found[0][:, 2].min() - found[1][:, 2].min()):.0f} mm above the end of the hose")
        kind = body.v[skin(body)[0], 14]
        if (kind != kind[:, :1]).any():
            out.append(f"{form}: {(kind != kind[:, :1]).any(1).sum()} faces of two materials")
        cloth = [p for p in who.pieces(*COLLARS) if bool(p.item.get("far")) == (form == "far")]
        top, low, _ = collar(body, cloth, s)
        if np.nanmin(top - low) < UNDER:
            out.append(f"{form}: the neck ends {1000 * np.nanmin(top - low):.0f} mm below the collar")
    return out


def mended(folder, arms):
    who = Wearer(folder)
    done = []
    for (body,), sleeves in zip(pairs(who, "body"), pairs(who, *SLEEVES), strict=True):
        lows = [cuff(sleeves, side) for side in (1, -1)]
        shut = filled(body, who.stature, lows) + zipped(body, who.stature)
        more = [longer(body, arms, sleeves, who.stature, side, low) for side, low in zip((1, -1), lows, strict=True)]
        far = bool(body.item.get("far"))
        more.append(deeper(body, arms, [p for p in who.pieces(*COLLARS) if bool(p.item.get("far")) == far], who.stature))
        more.append(sum(ankle(who, body, side) for side in (1, -1)))
        shut += filled(body, who.stature, lows)
        done.append((shut, *more))
        if shut or any(more):
            body.save()
    who.tell()
    return done


def main(*args):
    if args[0] == "arms":
        return taken(*args[1:])
    folders = args
    if args[0] == "mend":
        arms, folders = Arms(args[1]), args[2:]
        for folder in folders:
            print(Path(folder).name, "holes closed, faces of new skin left, right, neck and ankles:", mended(folder, arms))
    for folder in folders:
        found = faults(folder)
        print(Path(folder).name, *(found or ["nothing"]), sep="\n    ")
    return None


if __name__ == "__main__":
    main(*sys.argv[1:])
