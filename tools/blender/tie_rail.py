"""The rail outside Monk Bar to which somebody who comes to York ties his horse.

    blender.exe tools/blender/tie_rail.py fixtures/life/tie-rail.bin

A pole goes through two posts of oak. The origin lies on the ground in the
middle, the pole goes along X, and the posts go on for 0.45 m below the ground.

C: that there was one at this place, how it is made and all its measures. It
is as high as the rail of the village's own stable. The wood has the charts of
the chopping block, which the game keeps only once.
"""
from pathlib import Path
import sys

import numpy as np

import block
import farm_wood as wood
import objects
from farm_wood import TAU
from hewn import ease, mix

DEEP, HIGH, AXIS = 0.45, 1.17, 0.99  # the foot and the top of a post, and the middle of the pole
APART, POST = 0.76, 0.076  # each post from the middle, and its radius
ENDS, POLE = 0.98, 0.043  # half of the pole, and its radius


def grain(turn, run):
    """The chart for round wood. It goes half way round and back, and up the
    trunk and back, so that no seam is seen."""
    long, half = 0.96, np.pi * POST / block.SIDE[1]
    up = np.abs((np.asarray(run) / (long * block.SIDE[0]) + 1) % 2 - 1)
    across = 1 - np.abs(2 * np.asarray(turn) - 1)
    return np.stack(np.broadcast_arrays(0.02 + long * up, 0.04 + half * across), axis=-1)


def cut(shells, seed):
    """The ends were cut with an axe, and have the chart of the block's top."""
    for lid, _ in shells[1:]:
        flat = lid[:, :3] - lid[-1, :3]
        a, b = (0, 1) if np.ptp(flat[:, 2]) < np.ptp(flat[:, 0]) else (1, 2)
        lid[:, 12:14] = 0.5 + 0.1 * np.array([np.sin(seed), np.cos(seed)]) + flat[:, [a, b]] / block.TOP
    return shells


def post(x, seed):
    z = np.concatenate([[-DEEP, -0.2], np.linspace(-0.05, 0.12, 8), np.linspace(0.18, HIGH - 0.02, 26),
                        [HIGH - 0.012, HIGH - 0.005, HIGH]])  # fmt: skip
    path = np.stack([x + 0.006 * np.sin(2.3 * z + seed), 0.005 * np.cos(1.9 * z + 2 * seed), z], axis=1)
    radius = POST * (1 - 0.07 * ease(0.0, HIGH, z) + 0.012 * np.sin(11 * z + seed) * np.sin(4 * z))

    def tint(at, turn):
        up = at - DEEP
        tone = np.ones((*up.shape, 3)) * (0.92 + 0.05 * np.sin(3 * turn + seed) + 0.04 * np.sin(9 * up))[..., None]
        # Splashes of the road at the foot, green on the side away from the sun.
        tone = mix(tone, [0.74, 0.62, 0.47], 0.75 * ease(0.30, 0.02, up + 0.05 * np.sin(5 * turn + seed)))
        tone = mix(tone, [0.72, 0.82, 0.58], 0.4 * ease(0.2, 0.9, np.cos(turn - 1.2)) * ease(0.75, 0.15, up))
        # It is dark where the pole goes in, and below the ground.
        hole = np.hypot((up - AXIS) / 0.070, np.abs(np.cos(turn)) - 1)
        return tone * (1 - 0.42 * ease(1.0, 0.62, hole) - 0.4 * ease(0.01, -0.03, up))[..., None]

    return cut(
        wood.pole(path, radius, 24, seed=seed, flats=0.016, tint=tint, edge=0.007, skin_of=grain,
                  lumps=((DEEP + 0.42 + 0.1 * x, 2.4 + seed, 0.05),)),
        seed
    )  # fmt: skip


def pole():
    x = np.concatenate([[-ENDS, 0.005 - ENDS, 0.012 - ENDS], np.linspace(0.03 - ENDS, ENDS - 0.03, 40),
                        [ENDS - 0.012, ENDS - 0.005, ENDS]])  # fmt: skip
    # It sags a little, and it is thicker at one end.
    path = np.stack([x, 0.007 * np.sin(2.1 * x), AXIS - 0.012 * (1 - (x / ENDS) ** 2)], axis=1)
    radius = POLE * (1 - 0.05 * x / ENDS + 0.012 * np.sin(5 * x + 1))

    def held(at):
        # Ropes have rubbed it bright on both sides of the middle.
        return wood.palms(at - ENDS, (-0.2, 0.17), (0.2, 0.17))

    def tint(at, turn):
        tone = np.ones((*at.shape, 3)) * (0.96 + 0.05 * np.sin(2 * turn + 4 * at))[..., None]
        tone = mix(tone, [1.32, 1.06, 0.78], 0.85 * held(at))
        shade = ease(0.05, 0.0, np.abs(np.abs(at - ENDS) - APART) - POST)
        return tone * (1 - 0.35 * shade)[..., None]

    return cut(
        wood.pole(path, radius, 20, up=(0, 0, 1), seed=733, flats=0.02, tint=tint, edge=0.006, skin_of=grain,
                  rough=lambda at, _: 1 - 0.4 * held(at), lumps=((0.55, 1.1, 0.08), (1.32, 3.6, 0.07))),
        2.0
    )  # fmt: skip


def main():
    parts = [post(-APART, 731), pole(), post(APART, 732)]
    sides = [shells[0] for shells in parts]
    ends = [lid for shells in parts for lid in shells[1:]]
    print(f"{wood.count(sides + ends)} triangles")
    objects.write(
        Path(sys.argv[-1]),
        [("wood", block.side_chart(), wood.packed(sides)), ("wood", block.top_chart(), wood.packed(ends))]
    )


if __name__ == "__main__":
    main()
