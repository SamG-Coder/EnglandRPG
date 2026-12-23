"""A horseshoe on its way from the bar, for the smith's tongs.

    blender.exe tools/blender/iron.py fixtures/life/iron.bin

Every part of the model is the same iron at another stage, and the program
shows one of them at a time. The first is the bar and the last the finished
shoe. Between them the far end is bent round first and the bend runs back to
the tongs, while the iron gets broader and thinner. The last but one has the
nail holes of its far branch, and the last has all of them and the calkins.

The tongs hold it at the origin. +Z leads away from the hand and the broad
sides face +X and -X, so that the shoe lies in the plane of Y and Z, its second
branch on -Y. The calkins stand out towards +X. The iron begins 0.03 m behind
the origin at every stage.

The line of the iron comes from one function of the stage. The stages lie so
that the point that moves most moves equally far each time.

R: shoes of the 14th century from London have broad branches that narrow
towards the heels, rectangular nail holes with a wider mouth, and calkins that
are turned down. One with seven holes is 140 mm long and 127 mm wide (London
Museum, 87.49/12, and others there, which I know from descriptions only, after
J. Clark, The Medieval Horse and its Equipment, 1995). C: everything between
the bar and the shoe.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
import smithy
from hewn import ease
from smithy import on_black

STAGES = 9
BAR = (0.340, 0.026, 0.011)  # long, broad and thick
BEHIND = 0.030  # of it lies behind the place where it is held
SHOE = (0.140, 0.127)  # the finished shoe, long and wide over all
WEB, HEEL, THIN = 0.0340, 0.0225, 0.0098  # its breadth at the toe and at the heels, and its thickness
CALKIN = 0.0125  # how far they stand out
# How strongly the middle of the iron is bent, d metres from the toe:
# BEND[0] * exp(-(d / BEND[2]) ** BEND[3]) + BEND[1]. With these numbers the
# shoe is as long and as wide as SHOE and its heels come together a little.
BEND = (22.83, 2.06, 0.0685, 3.177)
LINE = 0.2740  # the length of that line
RUN = 0.05  # the length over which the iron goes from straight to bent
HOLES = (-0.096, -0.070, -0.044, 0.040, 0.063, 0.086, 0.109)  # metres from the toe, the far branch behind it
HOLE = (0.0084, 0.0052)  # along the iron and across it, on the side of the ground
ROW = 0.0039  # at most between two rows of corners


def curve(t, a):
    """Where the middle of the iron runs at a stage t from 0 to 1. a goes from
    0 at the near end to 1 at the far one. Gives y, z and the angle of the way."""
    n = np.linspace(0, 1, 2001)
    long = BAR[0] + (LINE - BAR[0]) * ease(0.0, 1.6, t) / ease(0.0, 1.6, 1.0)
    front = long + RUN - t * (long + 2 * RUN)
    bent = ease(0, 1, (n * long - front) / RUN + 0.5)
    k = bent * (BEND[0] * np.exp(-(np.abs((n - 0.5) * long) / BEND[2]) ** BEND[3]) + BEND[1])
    step = long / 2000

    def total(v):
        return np.append(0, np.cumsum(0.5 * step * (v[1:] + v[:-1])))

    angle = total(k)
    y, z = -total(np.sin(angle)), total(np.cos(angle)) - BEHIND
    return tuple(np.interp(a, n, v) for v in (y, z, angle)), long


def stages():
    """Values of t from the bar to the shoe between which the point that moves
    most always moves as far, and how far that is."""
    a, fine = np.linspace(0, 1, 101), np.linspace(0, 1, 1601)
    line = np.array([np.column_stack(curve(t, a)[0][:2]) for t in fine])

    def walk(far):
        at = [0]
        for _ in range(STAGES - 1):
            moved = np.linalg.norm(line[at[-1] :] - line[at[-1]], axis=2).max(axis=1)
            at.append(at[-1] + int(np.argmax(moved >= far)) if moved.max() >= far else len(fine) - 1)
        return at

    low, high = 0.0, 0.4
    for _ in range(40):
        far = 0.5 * (low + high)
        low, high = (low, far) if walk(far)[-2] == len(fine) - 1 or walk(far)[-1] == len(fine) - 1 else (far, high)
    return fine[walk(high)], high


def piece(stage, t):
    """The iron at one stage, bent out of a straight lattice."""
    last, holes = stage == STAGES - 1, []
    long = curve(t, 0.0)[1]
    if stage >= STAGES - 2:
        holes = [d for d in HOLES if last or d > 0]
    cut = [0.5 * long + v for d in holes for v in (d - 0.5 * HOLE[0], d + 0.5 * HOLE[0])]
    fixed = [0, 0.0014, *cut, long - 0.0014, long]
    rows = [np.linspace(p, q, int(np.ceil((q - p) / ROW)) + 1)[:-1] for p, q in zip(fixed, fixed[1:])]
    s = np.concatenate([*rows, [long]])
    # Across it, from its inner to its outer edge. The holes lie in the outer half.
    across = np.array([-1, -0.86, -0.5, -0.15, 0.14, 0.45, 0.74, 0.90, 1])
    deep = np.array([-1.0, -0.55, 0.0, 0.55, 1.0])
    gone = [((-9, 0.14, 0.5 * long + d - 0.5 * HOLE[0]), (9, 0.45, 0.5 * long + d + 0.5 * HOLE[0])) for d in holes]
    stock = hewn.Stock(deep, across, s, gone)
    p, first = stock.points, stock.lattice.copy()
    a, d = first[:, 2] / long, first[:, 2] - 0.5 * long
    (y, z, angle), _ = curve(t, a)
    done = ease(0, 1, 1.5 * t - 0.5 * (1 - a))
    web = BAR[1] + (WEB - (WEB - HEEL) * ease(0.040, 0.135, np.abs(d)) - BAR[1]) * done
    thick = BAR[2] + (THIN - BAR[2]) * done
    out = 0.5 * web * first[:, 1]
    x = 0.5 * thick * first[:, 0] * (1 - 0.09 * np.abs(first[:, 1]) ** 3)
    slide, hole = np.zeros(len(p)), np.zeros(len(p), dtype=bool)
    for at in holes:
        near = (np.abs(d - at) < 0.5 * HOLE[0] + 1e-6) & (first[:, 1] > 0.13) & (first[:, 1] < 0.46)
        hole |= near
        # The punch leaves a wider mouth on the side where the head of the nail goes in.
        tight = 1 - 0.42 * ease(0.9, -0.9, first[:, 0])
        middle = 0.5 * web * 0.295
        out = np.where(near, middle + np.sign(first[:, 1] - 0.295) * 0.5 * HOLE[1] * tight, out)
        slide = np.where(near, (at - d) * (1 - tight), slide)
    if last:
        # The heels are turned down and stand out.
        end = np.minimum(first[:, 2], long - first[:, 2])
        x = x + (first[:, 0] > 0) * first[:, 0] * CALKIN * ease(0.0150, 0.0095, end)
    p[:, 0] = x
    p[:, 1] = y + out * np.cos(angle) - slide * np.sin(angle)
    p[:, 2] = z + out * np.sin(angle) + slide * np.cos(angle)
    # Marks of the hammer, which stay with the iron.
    same = np.column_stack([0.02 * first[:, 0], 0.013 * first[:, 1], BAR[0] * a])
    stock.wear(2, np.where(hole, 0.1, 1.0))
    p += (0.00045 * smithy.rough_lumps(same, 0.014, 81) * ~hole)[:, None] * stock.normals()
    stock.grown = same
    rows = {"+x": 0.018, "-x": 0.052, "+y": 0.080, "-y": 0.096, "+z": 0.112, "-z": 0.112}

    def place(q, way):
        side = q[:, 0] * 0.3 if way[1] == "y" else q[:, 1]
        return on_black(q[:, 2] if way[1] != "z" else 0.36 + q[:, 0], side + rows[way])

    return stock.shell(f"Stage {stage}", place)


def main():
    even, far = stages()
    parts = [piece(k, t) for k, t in enumerate(even)]
    charts = [smithy.black_chart(401)] + [None] * (STAGES - 1)
    objects.write(Path(sys.argv[-1]), [("metal", a, [hewn.packed(*b)]) for a, b in zip(charts, parts, strict=True)])
    print(f"From one stage to the next the far end moves up to {1000 * far:.0f} mm")
    for k, (t, it) in enumerate(zip(even, parts, strict=True)):
        (y, z, _), _ = curve(t, np.array([0.5, 1.0]))
        print(f"stage {k}: middle at y {y[0]:.3f}, z {z[0]:.3f}, far end at y {y[1]:.3f}, z {z[1]:.3f}, "
              f"{1e6 * smithy.heart([it])[0]:.0f} cm3")  # fmt: skip
    (_, _, angle), _ = curve(1.0, np.array([1.0]))
    c, s = np.cos(0.5 * (np.pi - angle[0])), np.sin(0.5 * (np.pi - angle[0]))
    p = parts[-1][0][:, 1:3] @ np.array([[c, -s], [s, c]])
    print(f"The shoe is {np.ptp(p[:, 1]):.3f} m long and {np.ptp(p[:, 0]):.3f} m wide")
    print(f"Its calkins reach x = {parts[-1][0][:, 0].max():.4f}")


if __name__ == "__main__":
    main()
