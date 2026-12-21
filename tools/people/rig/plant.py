"""Ground the five digit chains independently of the stance height."""

from dataclasses import dataclass

import numpy as np

from footing import heights, terrain

# From the registered adult foot in mm. The line of the metatarsal heads
# recedes on the lateral side. Keep the midfoot and heel completely rigid.
RAYS = [71.0, 90.0, 105.0, 120.0, 135.0]
HEADS = [149.0, 148.0, 146.0, 135.0, 122.0]
PAD = [180.0, 180.0, 170.0, 160.0, 145.0]


def _weight(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


@dataclass(frozen=True)
class Plant:
    angles: np.ndarray

    def bend(self, p):
        lateral = np.abs(p[:, 0])
        joint = np.interp(lateral, RAYS, HEADS)
        a = np.where(
            p[:, 0] > 0,
            np.interp(lateral, RAYS, self.angles[1]),
            np.interp(lateral, RAYS, self.angles[0]),
        )
        # Blend around the metatarsophalangeal joint, not over the toes.
        a *= _weight((p[:, 2] - joint + 9.0) / 22.0)
        c, s = np.cos(a), np.sin(a)
        y, z = p[:, 1] - 5.0, p[:, 2] - joint
        return np.column_stack((p[:, 0], 5.0 + c * y - s * z, joint + s * y + c * z))

    @classmethod
    def solve(cls, scene, origin, yaw, positions):
        """Fit to real triangle heights. Exclude contacts outside toe pads.

        Apply a limited rotation at each root. An unreachably deep hole
        should leave a toe clear, not break the joint to reach the ground.
        """
        p = positions * 1000.0
        p = p[(p[:, 1] < 15.0) & (p[:, 2] > 138.0)].astype(float)
        outer = np.abs(p[:, 0])
        bands = np.searchsorted([82.0, 98.0, 113.0, 128.0], outer)
        inner = np.abs(outer - np.array(RAYS)[bands]) < 5.8
        toes = np.where(p[:, 0] > 0.0, 5, 0) + bands
        mask = inner & (p[:, 2] > np.array(PAD)[bands])
        p, toes = p[mask], toes[mask]
        if not len(p) or len(np.unique(toes)) != 10:
            raise ValueError("Incomplete toe pads")
        c, s = np.cos(yaw), np.sin(yaw)
        base = np.array(origin[:2])
        ground = terrain(scene, base, 0.34)
        rot = np.array([[c, s], [s, -c]])
        angles = np.zeros((2, 5))
        arm = p[:, 2] - np.interp(np.abs(p[:, 0]), RAYS, HEADS)
        for _ in range(7):
            q = cls(angles).bend(p)
            h = heights(ground, base + 0.001 * q[:, [0, 2]] @ rot)
            gap = q[:, 1] + 1000 * (origin[2] - h) + 0.25
            correction = np.full(10, np.inf)
            np.minimum.at(correction, toes, gap / np.maximum(arm, 12.0))
            angles += 0.87 * correction.reshape(2, 5)
            angles = angles.clip(-0.15, 0.324)
        return cls(angles)
