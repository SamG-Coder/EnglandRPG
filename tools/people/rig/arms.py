"""The arms of a finished man farther out, the way the engine takes them there.

All that belongs to a man shares one rest pose. A harness needs more room
between arm and ribs than a shirt, so it is fitted with his arms opened and
then brought back to that pose. The engine opens them again while he wears it.
Metres on the Village axes, front towards -Y and his left on +X.
"""

import numpy as np

# The fitter pitches the hanging arm by this much after it has set its angle.
PITCH = np.radians(1.8)


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def share(p, h):
    """How much of each place moves with the arm: the weights of the skin in
    src/people/binding.rs, where the arm, its hand and fingers count as one."""
    x, y, z = abs(p[:, 0]), p[:, 1], p[:, 2]
    hand, elbow, shoulder = z - 0.478 * h, z - 0.674 * h, z - 0.956 * h
    limit = 0.194 - 0.020 * ramp(0.86, 1.09, hand) + 0.007 * ramp(1.106, 1.165, elbow)
    border = 0.024 * ramp(0.044, 0.147, abs(y - 0.015)) * (1.0 - ramp(1.204, 1.360, shoulder))
    cap = ramp(0.139 + border, 0.224 + border, x) * (1.0 - ramp(1.38, 1.479, shoulder))
    attach = ramp(1.091, 1.147, elbow)
    arm = ramp(limit - 0.002, limit + 0.002, x) * (1.0 - attach) + attach * cap
    arm = np.where((hand < 0.610) | (shoulder > 1.479), 0.0, arm)
    whole = (arm > 0.0) & (shoulder <= 1.279) & ((hand < 0.828) | (elbow < 0.924))
    return np.where(whole, 1.0, arm)


class Arms:
    """Both arms of a man of this stature, opened by an angle in radians."""

    def __init__(self, h, angle):
        self.h, self.angle = h, angle
        self.axis = np.array([0.0, np.cos(PITCH), np.sin(PITCH)])

    def turn(self, p, part):
        """How places with this share of the arm go out: angle and pivot."""
        side = np.where(p[:, 0] > 0.0, 1.0, -1.0)
        half = 0.5 * self.angle
        angle = 2.0 * np.arctan2(part * np.sin(half), 1.0 - part + part * np.cos(half))
        pivot = np.column_stack((0.204 * side, np.full(len(p), 0.019), np.full(len(p), 1.409 + 0.956 * self.h)))
        return Turn(self.axis, -side * angle, pivot)

    def open(self, p):
        """Where the engine has these places of the rest pose with opened arms."""
        turn = self.turn(p, share(p, self.h))
        return turn.point(p), turn

    def close(self, p, own=True):
        """The places of the rest pose that opened arms carry to `p`. What is
        not his `own` skin stays where it is."""
        low, high = np.zeros(len(p)), np.ones(len(p)) * own
        for _ in range(30):
            part = 0.5 * (low + high)
            more = share(self.turn(p, part).undo().point(p), self.h) * own > part
            low, high = np.where(more, part, low), np.where(more, high, part)
        turn = self.turn(p, np.where(high == 1.0, high, low)).undo()
        return turn.point(p), turn


class Turn:
    """One rotation for each place, about one axis through its own pivot."""

    def __init__(self, axis, angle, pivot):
        self.axis, self.angle, self.pivot = axis, angle, pivot

    def undo(self):
        return Turn(self.axis, -self.angle, self.pivot)

    def way(self, v):
        c, s = np.cos(self.angle)[:, None], np.sin(self.angle)[:, None]
        return v * c + np.cross(self.axis, v) * s + (v @ self.axis)[:, None] * self.axis * (1.0 - c)

    def point(self, p):
        return self.pivot + self.way(p - self.pivot)
