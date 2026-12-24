"""Fit the first garment with relaxed arms, retaining the supplier bind pose.

HumanGenProc uses up +Y, forward +Z. Compute in mm, reflecting to a common
arm frame. Keep interpolation off the thigh even at the narrow inner gap.
"""

from dataclasses import dataclass

import numpy as np
from mesh import unit

from .digits import ease, relax
from .plant import Plant


def rotate(p, axis, angle):
    direction = unit(np.array(axis, dtype=float))
    cosine = np.cos(angle)[:, None]
    sine = np.sin(angle)[:, None]
    return (
        p * cosine
        + np.cross(direction, p) * sine
        + (p @ direction)[:, None] * direction * (1 - cosine)
    )


def aside(x, z, inset):
    """Where a place on a slighter person lies on the men, in millimetres
    from the middle. As Walk::aside in src/people/binding.rs."""
    shoulder, elbow = inset
    return x + np.interp(z, [854.0, 1111.0, 1409.0], [0.0, elbow, shoulder]) * np.minimum(x / 120.0, 1.0)


@dataclass(frozen=True)
class Stance:
    delta: float
    pronation: float = 72.0
    elbow: float = 6.0
    splay: float = 0.98
    curl: float = 0.64
    support: Plant | None = None
    # How much nearer to the middle shoulder and elbow lie than on the men.
    inset: tuple = (0.0, 0.0)

    def _arms(self, positions):
        p = positions.copy()
        sign = np.sign(p[:, 0])
        p[:, 0] *= sign
        x, y, z = p.T
        shift = self.delta / 230.0
        wrist_y = 854.0 + 110 * shift
        elbow_y = 1111.0 + 155 * shift
        shoulder_y = 1409.0 + 220 * shift
        hand = y - 110 * shift
        # The elbow and waist are close together. Follow the changing gap
        # and blend only over the joined deltoid above the underarm.
        limit = np.interp(hand, [800, 940, 996, 1090, 1148], [191.7, 187.0, 176.0, 169.0, 173.0])
        x = aside(x, y - 220 * shift, self.inset)
        margin = 1.1 + 14 * ease(y, elbow_y - 22.0, elbow_y + 80.0)
        arm = ease(x - limit, -margin, margin)
        shoulder = ease(y, elbow_y + 30.0, elbow_y + 103.0)
        arm = arm * (1 - shoulder) + ease(x, 125.0, 214.0) * shoulder
        arm *= ease(y, shoulder_y + 62.0, shoulder_y - 36.0)
        wrist = np.array([246.0, wrist_y, 14.0])
        elbow = np.array([220.0 - self.inset[1], elbow_y, -16.0])
        shoulder = np.array([204.0 - self.inset[0], shoulder_y, -19.0])
        turn = ease(y, elbow_y - 7.0, wrist_y - 21.0) * arm
        flex = ease(y, elbow_y + 47.0, elbow_y - 53.0) * arm
        # At rest, pronate gradually from the elbow to the wrist. Rotating
        # about the forearm line avoids a translation of the wrist centre.
        twist = np.radians(self.pronation) * turn
        axis = wrist + ease(y, wrist_y, elbow_y)[:, None] * (elbow - wrist)
        bent = relax(p, 110 * shift, self.curl, arm)
        q = axis + rotate(bent - axis, [0, -1, 0], twist)
        q = elbow + rotate(q - elbow, [-1, 0, 0], np.radians(self.elbow) * flex)
        q = shoulder + rotate(q - shoulder, [0, 0, 1], np.radians(self.splay) * arm)
        # Let the elbow sit behind the wrist and the upper arm hang from
        # the shoulder. Use the same rotation throughout the rigid hand.
        q = shoulder + rotate(q - shoulder, [1, 0, 0], np.radians(1.8) * arm)
        q[:, 0] *= sign
        return q

    def apply(self, page):
        """Transform the skin and its guides, including the normal differential."""
        v = page
        x = np.abs(v[:, 0])
        mask = (
            (x > 0.122 - 0.001 * max(self.inset))
            & (v[:, 1] > 0.60 + self.delta * 0.00048)
            & (v[:, 1] < 1.51 + self.delta * 0.001)
        )
        feet = (v[:, 1] < 0.114) & (v[:, 2] > 0.099)
        if not mask.any() and not (self.support and feet.any()):
            return v
        v = v.copy()
        if mask.any():
            self._pose(v, mask, self._arms)
        if self.support is not None and feet.any():
            self._pose(v, feet, self.support.bend)
        return v

    @staticmethod
    def _pose(v, mask, transform):
        p = v[mask, :3].astype(float) * 1000
        v[mask, :3] = transform(p) * 0.001
        a, b, c = [transform(p + step) - transform(p - step) for step in np.eye(3) * 0.25]
        n = v[mask, 4:7]
        hair = v[mask, 3] == 7
        jac = np.stack([a, b, c], axis=1)
        jac[~hair] = np.cross(jac[~hair][:, [1, 2, 0]], jac[~hair][:, [2, 0, 1]])
        v[mask, 4:7] = unit(np.einsum("ik,ikj->ij", n, jac))
