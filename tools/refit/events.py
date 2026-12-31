"""Explain equal-distance V01 primary hits using independent ray and triangle tests."""

import json
from types import SimpleNamespace

import numpy as np

from check_motion import Film, matched, require
from check_refit import METHODS, N, SIZE, check_pair, digest, display, still

POINTS = [(184, 121), (89, 211), (134, 244), (142, 253)]
WALK = [(29, 195, 85), (117, 77, 164)]


def dot(x, y):
    return np.einsum("...i,...i->...", x, y)


def alpha(vertices, weights, maps):
    """Double precision evaluation of the TGE1 clamped leaf alpha plane."""
    _, _, offset, mode = vertices[0, 12:16]
    if offset < 0 or mode == 0:
        return 1.
    off = int(offset)
    w, h = map(int, maps[off:off+2])
    uv = weights @ vertices[:, 12:14]
    s, t = np.clip(uv, 0., 1.) * (w, h) - .5
    x, y = int(np.floor(s)), int(np.floor(t))
    a, b = s-x, t-y
    result = 0.
    for dx, wx in enumerate((1-a, a)):
        for dy, wy in enumerate((1-b, b)):
            index = off+2+min(max(y+dy, 0), h-1)*w+min(max(x+dx, 0), w-1)
            result += wx*wy*(int(maps[index]) >> 24)/255.
    return result


def independent_hits(ray, points, indices, maps):
    """All triangles, both faces, no spatial index. Ray and vertices are actual GPU float32 values."""
    o, d = np.asarray(ray[:2, :3], dtype='d')
    triangles = points[indices, :3].astype('d')
    a = triangles[:, 0]
    e1, e2 = triangles[:, 1]-a, triangles[:, 2]-a
    p, q = np.cross(d, e2), np.cross(o-a, e1)
    with np.errstate(divide='ignore', invalid='ignore'):
        det = dot(p, e1)
        u, v, t = dot(o-a, p)/det, dot(q, d)/det, dot(q, e2)/det
    b = np.column_stack((1-u-v, u, v))
    candidates = np.flatnonzero((t > .000025) & (t < ray[0, 3]) & (b.min(1) >= 0.))
    valid = []
    for i in candidates[np.argsort(t[candidates])]:
        opacity = alpha(points[indices[i]], b[i], maps)
        if opacity >= .43:
            valid.append(dict(id=int(i), t=float(t[i]), alpha=float(opacity)))
    return valid


def matched_file(paths):
    require(digest(paths[0]) == digest(paths[1]), "geometry differs between methods")
    return paths[0]


def event(samples, files, indices, maps, shift):
    points = np.fromfile(matched_file(files), '<f4').reshape(-1, 16)
    require(len(points) == 202725, "wrong V01 vertex count")
    rays = samples[:, 1]  # entry zero holds total RGB and call count
    require(np.array_equal(*rays[:, :2]) and rays[0, 1, 3] == 0, "different primary ray")
    ids = rays[:, 2, 3].astype(int)
    require(ids[0] != ids[1] and all(0 <= i < 234359 for i in ids), "unexpected triangle")
    t = rays[0, 3, 0]
    require((rays[:, 3, :3] == t).all(), "nearest two distances were not tied")
    require(np.array_equal(rays[0, 7:9, 3], rays[1, 7:9, 3][::-1]), "candidate order preserved")
    for z, tri in zip(rays, ids):
        require(sorted(z[7:9, 3]) == sorted(ids), "unconfirmed or changed nearest pair")
        require(np.array_equal(z[4:7, 3], indices[tri])
                and np.array_equal(z[4:7, :3], points[indices[tri], :3]), "vertex mismatch")
    # Bark, leaves and sweep have identity transforms. Move the two light triangles
    # by the same shift as the current instance before doing the exhaustive test.
    points[-4:, :3] += shift
    full = independent_hits(rays[0], points, indices, maps)
    require(sorted(q['id'] for q in full[:2]) == sorted(ids), "CPU nearest pair differs")
    require(len(full) == rays[0, 3, 3] == rays[1, 3, 3], "different count of accepted candidates")
    positions = points[indices[ids], :3]
    same = (positions[0, :, None, :] == positions[1, None, :, :]).all(2)
    return dict(ids=ids.tolist(), gpu_t=float(t), cpu_first=full[:2],
                gap_micrometres=(full[1]["t"]-full[0]["t"])*1.e6,
                accepted=len(full), equal_corners=int(same.sum()), common_indices=int(
                    np.intersect1d(*indices[ids]).size), ray_calls=samples[:, 0, 0, 3].astype(int).tolist(),
                rgb=samples[:, 0, 0, :3].tolist(), vertices_sha256=digest(files[0]))


def logs(path, shape):
    return np.stack([np.fromfile(f, '<f4').reshape(*shape, 25, 10, 4) for f in path])


def test_choice(pair, stable):
    """Check the diagnostic chose the same continuation as the ordinary lower-ID hit."""
    best = int(np.argmin(pair[:, 1, 2, 3]))
    require(np.array_equal(pair[:, 1, :4], stable[:, 1, :4]), "different primary before intervention")
    for log in stable:
        require(np.array_equal(log[0, 0], pair[best, 0, 0]), "lower-ID continuation changed")


def movie_film(path):
    r = json.loads((path/"report.json").read_text(encoding="utf8"))
    return SimpleNamespace(report=r, frames=r["frames"], w=r["width"], h=r["height"])


def diagnose(base, audit, walk, tie, canonical):
    report = dict(still=[], moving=[])
    still(audit)
    for method in METHODS:
        require(digest(base/(method+".pfm")) == digest(audit/(method+".pfm")), "audit changed radiance")
    require(still(tie)['differences'] == 0, "still mismatch with stable decision")
    def pair(ext):
        return [audit/(method+ext) for method in METHODS]

    indices = np.fromfile(matched_file(pair(".index")), '<u4').reshape(-1, 3)
    maps = np.fromfile(matched_file(pair(".maps")), '<u4')
    require(len(indices) == 234461, "wrong topology")
    observed = logs(pair(".audit"), (4, 128))
    stable = logs([tie/(method+".audit") for method in METHODS], (4, 128))
    require(np.array_equal(stable[0, :, :, 0], stable[1, :, :, 0]), "unexplained stable paths")
    unequal = (observed[0, :, :, 0, 0] != observed[1, :, :, 0, 0]).any(2)
    require((unequal.sum(1) == 1).all(), "expected one differing sample per still pixel")
    for j, s in np.argwhere(unequal):
        rays = observed[:, j, s]
        test_choice(rays, stable[:, j, s])
        item = event(rays, pair(".pos"), indices, maps, 0.)
        item.update(sample=int(s), xy=POINTS[j])
        report["still"].append(item)
    films = [Film(base/"sweep"/method, "Analysis") for method in METHODS]
    for folder in (walk, canonical):
        movies = [movie_film(folder/method) for method in METHODS]
        check_pair(*movies, "Movie")
        for a, b in zip(films, movies):
            matched(a, b)
    for film, method in zip(films, METHODS):
        movie = np.memmap(walk/method/"preview.rgba", mode='r', dtype='u1', shape=(N, SIZE, SIZE, 4))
        require(all(np.array_equal(movie[i], display(film, i)) for i in range(N)), "audit changed film")
    path = matched_file([canonical/method/"preview.rgba" for method in METHODS])
    require(path.stat().st_size == N*SIZE*SIZE*4, "incomplete stable movie")
    report["canonical_movie_sha256"] = digest(path)
    report["movie_sha256"] = [digest(walk/method/"preview.rgba") for method in METHODS]
    require(report["movie_sha256"][0] == report["canonical_movie_sha256"], "other movie pixels changed")
    report["canonical_still_sha256"] = digest(tie/"refit.pfm")
    for i, x, y in WALK:
        rays = logs([walk/method/f"{i}.audit" for method in METHODS], ())
        stable = logs([canonical/method/f"{i}.audit" for method in METHODS], ())
        test_choice(rays, stable)
        for film, sample in zip(films, rays):
            require(np.array_equal(film.load(i)[0, y, x, :3], sample[0, 0, :3]), "changed primary")
        shift = np.subtract(films[0].frames[i]["light"][0][:3], films[0].frames[0]["light"][0][:3])
        item = event(rays, [walk/method/f"{i}.pos" for method in METHODS], indices, maps, shift)
        item.update(frame=i, xy=(x, y))
        report["moving"].append(item)
    return report
