"""Choose supported footfalls on the traced triangles. The runtime solves the gait."""

import math
import random

import numpy as np

from footing import heights, terrain


def rotation(pitch, bank):
    x, y = math.cos(pitch), math.cos(bank)
    u, v = math.sin(pitch), math.sin(bank)
    return np.array([[y, v * u, x * v], [0.0, x, -u], [-v, y * u, y * x]])


def heading(turn):
    c, s = math.cos(turn), math.sin(turn)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def bearing(delta):
    """Radians each foot turns out, right then left, and how far the left one
    rests ahead of the right in metres. Nobody stands with his feet square
    and parallel, and no two men stand alike.
    """
    own = random.Random(round(delta * 1e6))
    turn = [sign * own.uniform(0.075, 0.155) for sign in (-1, 1)]
    return turn, own.choice((-1, 1)) * own.uniform(0.024, 0.044)


def floor(triangles, p):
    lo, hi = p.min(0), p.max(0)
    near = ((triangles[:, :, :2].min(1) <= hi) & (triangles[:, :, :2].max(1) >= lo)).all(1)
    z = heights(triangles[near], p)
    if not np.isfinite(z).all():
        raise ValueError("Incomplete terrain beneath a planned step")
    return z


def support(ground, origin, rot, sole, pivot, forward, turn=0.0):
    """Fit the two sides of the heel and ball of the foot, then lift to
    the highest contact. Rotate about this foot instead of the figure origin.
    The turn of the toes is not part of the result.
    """
    rel = sole - pivot
    groups = 2 * (sole[:, 1] < -0.064) + (rel[:, 0] > 0.0)
    if np.unique(groups).size != 4:
        raise ValueError("Incomplete support polygon")
    rel = rel @ heading(turn).T
    sole = pivot + rel
    pitch = bank = 0.0
    move = np.array([0.0, -forward, 0.0])
    for _ in range(6):
        matrix = rotation(pitch, bank)
        step = pivot + move - matrix @ pivot
        p = sole @ matrix.T + step
        gap = floor(ground, origin[:2] + p[:, :2] @ rot) - origin[2] - p[:, 2]
        ids = [np.argmax(np.where(groups == i, gap, -np.inf)) for i in range(4)]
        if np.ptp(gap[ids]) < 0.0005:
            break
        rows = np.column_stack((rel[ids, 1], -rel[ids, 0], np.ones(4)))
        dp, db, _ = np.linalg.lstsq(rows, gap[ids], rcond=None)[0]
        pitch = np.clip(pitch + 0.82 * dp, -0.22, 0.22)
        bank = np.clip(bank + 0.82 * db, -0.18, 0.18)
    step[2] += gap.max() - 0.0008
    return step, matrix, float(np.ptp(gap[ids]))


def roll_support(ground, origin, rot, sole, shift, matrix, sign, land, sole_z=-0.011, push=0.37):
    """A real heel curves around its contact. Precompute vertical clearance
    while rocking through that arc. The toe pad stays down during push off.
    """
    raw = -sole[:, 1:2]
    weight = np.clip((raw - 0.116) / 0.038, 0.0, 1.0)
    weight = weight**2 * (3 - 2 * weight)

    def roll(heel):
        local = np.array([0.087 * sign, 0.055 if heel else -0.135, sole_z])
        limit = -land if heel else push
        corrections = []
        for t in (0.25, 0.50, 0.75, 1.0):
            p = (sole - local) @ rotation(t * limit, 0.0).T + local
            if not heel:
                p += weight * (sole - p)
            p = p @ matrix.T + shift
            gap = floor(ground, origin[:2] + p[:, :2] @ rot) - origin[2] - p[:, 2]
            corrections.append(round(float(gap.max() - 0.0008), 7))
        return corrections

    return dict(heel=roll(True), push=roll(False))


def schedule(
    scene, origin, yaw, skin, delta, steps=6, stride=0.52, interval=0.54, *, sole_z=-0.011
):
    origin = np.array(origin)
    rot = np.array([[math.cos(yaw), math.sin(yaw)], [-math.sin(yaw), math.cos(yaw)]])
    ground = terrain(scene, origin[:2], steps * stride + 0.48)
    turn, stagger = bearing(delta)
    stance, order, start_roll = [], [], []
    # He rests on the first two and walks over the others.
    for j in range(-1, steps + 2):
        leg = (j - 1) % 2
        sign = 2 * leg - 1
        foot = skin[(skin[:, 0] * sign > 0.015) & (skin[:, 2] < 0.024)]
        if len(foot) < 30:
            raise ValueError("Missing planted foot")
        walking = 0 < j < steps
        target = j * stride if walking else max(0, min(j, steps)) * stride + 0.5 * stagger * sign
        # A narrower base during locomotion. Settle back into the original
        # width when the trailing foot catches up at the end of the walk.
        narrow = -0.025 * sign if walking else 0.0
        pivot = np.array([0.087 * sign, 0.010, 0.0])
        start = origin.copy()
        start[:2] += np.array([narrow, 0.0]) @ rot
        options = []
        for adjust in (0.0, -0.03, 0.03) if j > 0 else (0.0,):
            shift, orient, spread = support(
                ground, start, rot, foot, pivot, target + adjust, turn[leg]
            )
            shift[0] += narrow
            score = spread + 0.13 * abs(adjust)
            options.append((score, shift, orient))
        _, shift, orient = min(options, key=lambda a: a[0])
        spin = heading(turn[leg])
        rolls = roll_support(
            ground,
            origin,
            rot,
            foot,
            shift + orient @ (pivot - spin @ pivot),
            orient @ spin,
            sign,
            0.093 if j == steps + 1 else 0.18,
            sole_z,
            0.15 if j == -1 else 0.37,
        )
        placed = dict(
            leg=leg,
            time=0.0,
            translation=shift.tolist(),
            basis=orient.T.tolist(),
            turn=turn[leg],
        )
        if j > 0:
            placed.update(rolls, time=round(1.05 + (j - 1) * interval, 5))
            order.append(placed)
        else:
            stance.append(placed)
            start_roll.append(rolls["push"])
    return dict(
        stature=delta, stance=stance, steps=order, sole_z=sole_z, initial_push=start_roll
    )
