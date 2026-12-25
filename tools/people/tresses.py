"""Long hair in the light form of a woman, where no cloth covers it.

A light man has few strands of five pieces each. A strand of a plait is ten
times as long as his: with five pieces it would cut through the head and lose
the turns of the plait. light.py asks this file about hair that is LONG, and
hairdo.py gives the scalp under it the colour of the hair, because so few strands
cannot cover it.
"""

import numpy as np

# Hair as long as this, in metres, hangs in plaits, and so far from its root it
# still lies on the head.
LONG, CAP = 0.30, 0.20
# As in light.py: wider by the root of what a strand stands for would leave gaps.
COVER = 0.62
# The strands of a plait are no wider than this many hairs on the head, and lie
# over each other further down.
THIN, ROUND = 3.0, 0.92


def bends(p, slack):
    """The points of a line that are needed so that it goes nowhere further
    than this past the others."""
    keep, open_ = {0, len(p) - 1}, [(0, len(p) - 1)]
    while open_:
        a, b = open_.pop()
        if b - a < 2:
            continue
        way = p[b] - p[a]
        off = p[a + 1 : b] - p[a]
        along = np.clip(off @ way / max(way @ way, 1e-12), 0, 1)
        far = np.linalg.norm(off - along[:, None] * way, axis=1)
        k = int(far.argmax())
        if far[k] > slack:
            keep.add(a + 1 + k)
            open_ += [(a, a + 1 + k), (a + 1 + k, b)]
    return np.array(sorted(keep))


def plaited(v, grown, rng, near):
    """Long hair that no cloth covers. Most strands end where the plait begins
    and lie close over the head, and a few go on to its end. Each has its points
    where it bends, or it would cut through the head and lose the turns."""
    first, begins, ends, who = grown
    cap, tail, slack = (3600, 340, 0.0012) if near else (1100, 90, 0.004)
    take = rng.permutation(who)[: cap + tail]
    tube = np.array([0, 1, 3, 3, 1, 4, 1, 2, 4, 4, 2, 5, 2, 0, 5, 5, 0, 3])
    points, faces, count = [], [], 0
    for i, s in enumerate(take):
        rings = first[begins[s]] + 3 * np.arange(ends[s] - begins[s] + 1)
        whole = i >= cap
        wide = COVER * len(who) / (tail if whole else cap)
        line = v[rings, :3].astype("f8")
        run = np.r_[0, np.linalg.norm(np.diff(line, axis=0), axis=1).cumsum()]
        if not whole:
            rings = rings[run < CAP]
        if len(rings) < 2:
            continue
        pick = bends(line[: len(rings)], slack)
        own = v[(rings[pick][:, None] + np.arange(3)).reshape(-1)].copy()
        middle = own[:, :3].reshape(-1, 3, 3).mean(1).repeat(3, 0)
        # On the head the few that go on are no wider than the others.
        far = run[pick].repeat(3)[:, None]
        size = wide if not whole else np.clip((far - 0.7 * CAP) / (0.3 * CAP), 0, 1) * (wide - THIN) + THIN
        own[:, :3] = middle + np.maximum(size, 1.0) ** ROUND * (own[:, :3] - middle)
        points.append(own)
        faces.append((count + 3 * np.arange(len(pick) - 1)[:, None] + tube).reshape(-1, 3))
        count += len(own)
    return np.concatenate(points), np.concatenate(faces).astype("<u4")


def long(v, grown):
    """Whether this is the hair of a plait."""
    first, begins, ends, who = grown
    some = who[:: max(1, len(who) // 200)]
    run = [np.linalg.norm(np.diff(v[first[begins[s]] + 3 * np.arange(ends[s] - begins[s] + 1), :3], axis=0), axis=1).sum() for s in some]
    return len(some) > 100 and np.median(run) > LONG
