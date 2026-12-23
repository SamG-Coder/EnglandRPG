"""Lays the skin out flat, so that a chart can carry its colour and its grain.

Each piece is seen from one of fourteen sides and stays whole as long as it
looks that way. The largest is laid down first, and each goes where it fits.
"""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

import mesh

SIDES = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if abs(x) + abs(y) + abs(z) in (1, 3)], float)
SIDES /= np.linalg.norm(SIDES, axis=1, keepdims=True)


def neighbours(t):
    """Which triangles share an edge."""
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1)
    f = np.tile(np.arange(len(t)), 3)
    key = e[:, 0].astype(np.int64) * (t.max() + 1) + e[:, 1]
    order = np.argsort(key, kind="stable")
    same = key[order][1:] == key[order][:-1]
    a, b = f[order][1:][same], f[order][:-1][same]
    n = len(t)
    one = np.ones(2 * len(a), np.float32)
    return sp.csr_matrix((one, (np.concatenate([a, b]), np.concatenate([b, a]))), shape=(n, n)), a, b


def pieces(p, t, region):
    """The number of the piece for each triangle, and the side it is seen from."""
    area = mesh.area(p, t)
    face = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-20)
    link, a, b = neighbours(t)
    broad = face * area[:, None]
    for _ in range(12):
        broad = 0.4 * broad + 0.2 * (link @ broad)
    broad /= np.maximum(np.linalg.norm(broad, axis=1, keepdims=True), 1e-20)
    # What a triangle would lose on each side, by itself and in the broad.
    fits = 0.75 * broad @ SIDES.T + 0.25 * face @ SIDES.T - 4 * np.clip(0.15 - face @ SIDES.T, 0, None)
    side = fits.argmax(1)
    for _ in range(40):
        votes = np.zeros_like(fits)
        for s in range(len(SIDES)):
            votes[:, s] = link @ (side == s).astype(np.float32)
        new = (fits + 0.30 * votes).argmax(1)
        if (new == side).mean() > 0.9999:
            break
        side = new
    for _ in range(6):
        whole = (side[a] == side[b]) & (region[a] == region[b])
        n, piece = connected_components(sp.coo_matrix((np.ones(whole.sum()), (a[whole], b[whole])), shape=(len(t),) * 2), False)
        size = np.bincount(piece, area)
        # A crumb joins the neighbour that it leans on most, if it can be seen from there.
        crumb = size[piece] < 0.00025
        border = (piece[a] != piece[b]) & (region[a] == region[b])
        moved = 0
        for u, v in ((a[border], b[border]), (b[border], a[border])):
            take = crumb[u] & (~crumb[v] | (size[piece[v]] > size[piece[u]])) & ((face[u] * SIDES[side[v]]).sum(1) > 0.10)
            side[u[take]] = side[v[take]]
            moved += take.sum()
        if not moved:
            break
    return piece, side


def flatten(p, t, region, closer):
    """Cut the skin into flat pieces, in metres. `closer` is how much finer each triangle is wanted.

    Returns the old number of each corner, the new triangles, and where the corners lie.
    """
    piece, side = pieces(p, t, region)
    key = piece[:, None].astype(np.int64) * len(p) + t
    corner, new = np.unique(key, return_inverse=True)
    old, own = corner % len(p), corner // len(p)
    view, scale = np.zeros(own.max() + 1, int), np.zeros(own.max() + 1)
    view[piece] = side
    np.maximum.at(scale, piece, closer)
    n = SIDES[view[own]]
    u = np.cross(np.where(np.abs(n[:, 2:]) > 0.9, [[0, 1.0, 0]], [[0, 0, 1.0]]), n)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    flat = np.stack([(p[old] * u).sum(1), (p[old] * np.cross(n, u)).sum(1)], 1) * scale[own][:, None]
    return old, new.reshape(-1, 3), flat, own


def pack(flat, t, own, size, room=3):
    """Lay the pieces beside each other in a chart of so many texels, the largest first.

    Returns the place of each corner in texels, rows downwards, and texels to a metre.
    """
    from scipy.fft import irfft2, next_fast_len, rfft2

    cell = 8
    count = own.max() + 1
    low = np.full((count, 2), np.inf)
    np.minimum.at(low, own, flat)
    u, v = flat[t[:, 1]] - flat[t[:, 0]], flat[t[:, 2]] - flat[t[:, 0]]
    area = np.bincount(own[t[:, 0]], np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) / 2, count)
    order = np.argsort(-area)
    of = [t[own[t[:, 0]] == k] for k in range(count)]
    w, h = size[0] // cell, size[1] // cell
    grid = (next_fast_len(2 * h, True), next_fast_len(2 * w, True))
    scale = np.sqrt(size[0] * size[1] * 0.90 / area.sum())
    while True:
        taken = np.zeros((h, w), np.float32)
        place, turned = np.zeros((count, 2)), np.zeros(count, bool)
        for k in order:
            masks = []
            q = (flat[of[k]] - low[k]) * scale + room
            for turn in (False, True):
                c = q[..., ::-1] if turn else q
                far = np.ceil(c.max((0, 1)) + room).astype(int)
                box = (far + cell - 1) // cell
                face, _ = mesh.raster(c, box * cell)
                hit = (face >= 0).reshape(box[1], cell, box[0], cell).any((1, 3))
                masks.append((hit, box))
            best = None
            sky = rfft2(taken, grid)
            for turn, (mask, box) in enumerate(masks):
                if box[0] > w or box[1] > h:
                    continue
                clash = irfft2(sky * np.conj(rfft2(mask.astype(np.float32), grid)), grid)[: h - box[1] + 1, : w - box[0] + 1]
                y, x = np.nonzero(clash < 0.5)
                if len(y):
                    worth = np.maximum(y + box[1], 0) * 4 + x + box[0] * 0.5
                    i = worth.argmin()
                    if best is None or worth[i] < best[0]:
                        best = (worth[i], turn, x[i], y[i], mask, box)
            if best is None:
                break
            _, turn, x, y, mask, box = best
            taken[y : y + box[1], x : x + box[0]] += mask
            place[k], turned[k] = (x * cell + room, y * cell + room), bool(turn)
        else:
            break
        scale *= 0.975
    q = (flat - low[own]) * scale
    q = np.where(turned[own][:, None], q[:, ::-1], q)
    return q + place[own], scale


def write(path, planes):
    """Colour, normal and finish as the engine reads them."""
    h, w = planes[0].shape[:2]
    with open(path, "wb") as out:
        np.array([w, h], "<u4").tofile(out)
        for plane in planes:
            alpha = np.full((h, w, 1), 255, np.uint8)
            np.concatenate([plane, alpha], 2).tofile(out)
