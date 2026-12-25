"""Make a woman out of an exported man.

A man of the generator is warped as a whole, bones first in the sense that the
joints, the length of the limbs and the breadth of shoulders, ribs and pelvis
are set and everything else goes along. Then muscle becomes thinner, fat comes
where it lies in women, and the face is built anew over the same landmarks.
One smooth change of space does all of it, so skin, eyes and whatever lies
below keep their order. The numbers of each woman stand in one table.
docs/engineering/people/women.md says where they come from.

Millimetres on the Village axes: X to the left of the wearer, Y to the back,
Z up. Levels are those of the generator's man of middle height.
"""

import argparse
import struct
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from exterior import HAIR, HEIGHT, SIDE, SKIN, read
from grain import BLOOD, MELANIN
import cover
import plaits
from scipy.interpolate import PchipInterpolator, RBFInterpolator
from scipy.spatial import cKDTree

EYES = 3 << 21
# Share of a change of stature at each level of the trunk with the legs, and
# of the arm, as src/people/skeleton.rs moves the joints.
TRUNK = ((0, 69, 482, 876, 1362, 1409, 1443, 1500, 1800), (0, 0, 0.414, 0.696, 0.92, 0.956, 0.956, 1.0, 1.0))
ARM = ((600, 854, 1111, 1409, 1800), (0.478, 0.478, 0.674, 0.956, 0.956))
# The arm of the men, from the shoulder over the elbow to the wrist.
AXIS = ((854, 1111, 1409), (246, 220, 204), (-14, 16, 19))


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def bell(d, wide):
    return np.exp(-0.5 * (d / wide) ** 2)


@dataclass(frozen=True)
class Woman:
    """All lengths in millimetres."""

    seed: int
    stature: float  # against the man of 1733 mm, as in resident.json
    # Half the breadth of trunk or legs, then how far she reaches to the
    # front and to the back, from the ankles to the neck.
    trunk: tuple
    # How far shoulder and elbow lie nearer to the middle than those of a man.
    inset: tuple
    # Girth of shoulder, upper arm, elbow, forearm, wrist and hand as a share.
    arm: tuple
    # Middle of each breast: aside, up, height of the form, then its reach to
    # the side, upwards and downwards.
    bust: tuple
    # Breadth of skull and face, depth and height of the head as shares.
    head: tuple
    eyes: float
    # How far the upper lid hangs lower than his, in millimetres.
    lid: float
    # How far the shoulders fall beside the neck, then the share of breadth
    # and depth that the neck loses.
    neck: tuple
    # Places of the face on her left side and the way that each of them goes.
    # Without a depth it is the foremost skin there.
    face: tuple
    # Half the breadth of the face at levels from the temple down to the chin,
    # 10, 30, 60, 80 and 95 mm in front of the ear: bone with what lies on it.
    outline: tuple
    # Change of melanin, blood and shade in the skin.
    skin: tuple
    # Linear colour of the hair.
    hair: tuple
    # How much of a man's weather is missing from her skin.
    clear: float
    # Years that show in folds and marks, and how much of the man's own lines
    # is smoothed away.
    age: int = 26
    calm: float = 1.0
    # How far brow, nose, mouth and chin come from the depth they have on the
    # man to the softer one of Ellen, before `face` makes them her own.
    soft: float = 0.0
    # How much is left of freckles, moles and red blotches.
    marks: float = 0.5
    # One of the two fair skins of complexion.py.
    tone: str = "pale"
    # Linear colour of the iris in its map, or that of the man.
    iris: tuple = ()


ELLEN = Woman(
    seed=700_026,
    stature=-90.0,
    trunk=(
        # level, half breadth, front, back
        (100, 118, None, None),
        (340, 149, -39, 92),
        (480, 134, -68, 68),
        (620, 164, -92, 90),
        (720, 172, -100, 110),
        (800, 176, -104, 124),
        (870, 176, -106, 126),
        (930, 166, -108, 116),
        (980, 150, -108, 98),
        (1040, 131, -106, 84),
        (1090, 121, -102, 80),
        (1140, 122, -103, 86),
        (1200, 128, -108, 98),
        (1250, 133, -109, 107),
        (1300, None, -106, 112),
        (1360, None, -94, 114),
        (1409, None, -76, 108),
        (1445, None, -60, 88),
    ),
    inset=(36.0, 30.0),
    arm=(0.80, 0.78, 0.86, 0.83, 0.88, 0.93),
    bust=(80.0, 1246.0, 43.0, 66.0, 100.0, 56.0),
    head=(0.915, 0.945, 0.945, 0.965),
    eyes=0.93,
    lid=0.1,
    neck=(27.0, 0.20, 0.13),
    face=(
        # Forehead upright and round, the ridge of the brow gone.
        ((0, 0, 1708), (0, -8, 0)),
        ((0, 0, 1690), (0, -11, 0)),
        ((0, 0, 1664), (0, -7, 0)),
        ((0, 0, 1645), (0, -2.0, 0)),
        ((0, 0, 1630), (0, 1.2, 0)),
        ((30, 0, 1662), (0, -6, 0)),
        ((30, 0, 1688), (0, -9, 0)),
        ((52, 0, 1680), (0, -5, 0)),
        ((50, 0, 1655), (0, -3, 0)),
        # Brows in a low arch that falls a little to the outside.
        ((14, 0, 1623), (0, 0.6, -3.6)),
        ((30, 0, 1625), (0, 0.4, -3.9)),
        ((45, 0, 1624), (-1, 0.8, -2.6)),
        ((59, 0, 1615), (-1, 0.5, -0.2)),
        # Room between lid and brow. The eyes themselves stay.
        ((33, 0, 1613), (0, 3.6, -0.5)),
        ((47, 0, 1611), (0, 2.0, 0.5)),
        ((33, 0, 1586), (0, -0.6, 0)),
        ((33, 0, 1581), (0, -2.6, 0)),
        ((46, 0, 1585), (0, -1.8, 0)),
        ((33, 0, 1574), (0, -1.2, 0)),
        ((13, 0, 1601), (0, 0, 0)),
        ((14, 0, 1612), (0, -1.4, -0.8)),
        ((56, 0, 1601), (0, -2.0, 0.5)),
        # A narrow nose with a clear bridge.
        ((0, 0, 1608), (0, 0.5, 0)),
        ((0, 0, 1588), (0, 2.4, 0)),
        ((10, 0, 1585), (-2, 1.8, 0)),
        ((0, 0, 1567), (0, 4.6, 2.2)),
        ((17, 0, 1561), (-1.8, 1, 0.8)),
        ((7, 0, 1567), (-0.4, 3.2, 1.6)),
        ((0, 0, 1556), (0, 0.8, 1.0)),
        ((26, 0, 1558), (-1.5, -1, 0)),
        # Fuller lips, the corners at ease.
        ((0, 0, 1543), (0, 0.6, 0.8)),
        ((12, 0, 1541), (-0.8, 0.4, 0.8)),
        ((0, 0, 1532), (0, 0.6, 0)),
        ((0, 0, 1521), (0, -0.4, -0.4)),
        ((12, 0, 1521), (-0.8, -0.4, -0.4)),
        ((28, 0, 1532), (-3.4, -0.4, 2.5)),
        ((36, 0, 1533), (-3.0, 0.6, 1.5)),
        # No swelling over the corners, where a man has his moustache.
        ((20, 0, 1547), (0, 1.8, 0)),
        ((27, 0, 1545), (0, 1.4, 0)),
        ((24, 0, 1539), (0, 1.0, 0)),
        ((21, 0, 1527), (0, -1.4, 0)),
        # A small round chin.
        ((0, 0, 1511), (0, 0.6, 0)),
        ((0, 0, 1502), (0, -6.5, 1.0)),
        ((0, -105, 1491), (0, -5, 0)),
        # Ears closer to the head, and what does not change.
        ((90, 0, 1605), (-7, 0, 0)),
        ((84, 5, 1572), (-5, 0, 0)),
        ((78, 0, 1650), (0, 0, 0)),
        ((76, 0, 1670), (0, 0, 0)),
        ((62, 0, 1690), (0, 0, 0)),
        ((80, 40, 1630), (0, 0, 0)),
        ((0, 95, 1625), (0, 0, 0)),
        ((0, 65, 1560), (0, 0, 0)),
        ((50, 45, 1560), (0, 0, 0)),
        ((0, 0, 1722), (0, -3, 1)),
        ((55, 0, 1700), (0, 0, 0)),
        ((55, 10, 1500), (0, 0, 0)),
    ),
    # Widest at the cheekbones. From there an even line runs in to the corner of
    # the jaw and on to a small round chin, as in jaw.py.
    outline=(
        (1690, (None, 50.0, 35.0, None, None)),
        (1670, (None, 62.0, 55.0, 43.5, None)),
        (1650, (None, 66.5, 61.5, 55.0, 47.5)),
        (1630, (71.0, 68.0, 63.5, 57.0, 49.5)),
        (1610, (None, 68.0, 64.5, 58.0, 50.0)),
        (1590, (None, 68.0, 65.0, 59.0, 50.0)),
        (1580, (None, 67.0, 64.0, 58.5, 49.5)),
        (1570, (None, 65.5, 62.0, 56.5, 47.0)),
        (1560, (None, 63.5, 59.5, 53.5, 44.0)),
        (1550, (None, 61.0, 57.5, 51.5, 42.5)),
        (1540, (61.5, 58.5, 54.5, 48.5, 39.5)),
        (1530, (59.5, 56.0, 51.5, 45.0, 37.0)),
        (1520, (56.0, 52.5, 47.5, 41.5, 34.5)),
        (1510, (50.5, 46.5, 42.0, 35.5, 28.5)),
        (1500, (None, None, 35.0, 30.0, 23.0)),
    ),
    skin=(0.04, -0.04, -0.02),
    hair=(0.270, 0.134, 0.050),
    clear=1.0,
)


# How deep the face of Ellen lies at these places on the man of middle height,
# in millimetres. Her source is a youth with little of a man's brow.
DEPTH = {
    (0, 1708): -64.2, (0, 1690): -97.2, (0, 1664): -113.9, (0, 1645): -119.6, (0, 1630): -117.5,
    (30, 1662): -113.1, (30, 1688): -88.9, (52, 1680): -72.9, (50, 1655): -101.2,
    (14, 1623): -114.5, (30, 1625): -112.2, (45, 1624): -104.0, (59, 1615): -92.7,
    (33, 1613): -104.9, (47, 1611): -102.3, (33, 1586): -106.4, (33, 1581): -108.2,
    (46, 1585): -102.3, (33, 1574): -108.5, (13, 1601): -106.9, (14, 1612): -112.0,
    (56, 1601): -93.9, (0, 1608): -111.4, (0, 1588): -120.5, (10, 1585): -118.1,
    (0, 1567): -130.4, (17, 1561): -114.9, (7, 1567): -130.2, (0, 1556): -131.5,
    (26, 1558): -110.3, (0, 1543): -124.5, (12, 1541): -120.9, (0, 1532): -118.9,
    (0, 1521): -121.2, (12, 1521): -117.9, (28, 1532): -107.2, (36, 1533): -107.1,
    (24, 1539): -113.1, (21, 1527): -113.5, (0, 1511): -112.6, (0, 1502): -120.5, (20, 1547): -115.9, (27, 1545): -112.1,
}
# Round the eye. The faces are compared from here, for an eye lies up to 5 mm
# further forward on one man than on another.
SOCKET = ((33, 1586), (33, 1581), (46, 1585), (33, 1574))


def stouter(trunk, more):
    """Another trunk: millimetres to the side, to the front and to the back."""
    add = lambda k, z: float(np.interp(z, [row[0] for row in more], [row[k] for row in more]))
    return tuple(
        (z, None if half is None else half + add(1, z), None if front is None else front - add(2, z), None if back is None else back + add(3, z))
        for z, half, front, back in trunk
    )


def other(face, change):
    """The same places, some of them moved further than on Ellen."""
    lost = set(change) - {place for place, _ in face}
    if lost:
        raise ValueError(f"No such places in the face: {lost}")
    return tuple((place, tuple(np.add(way, change.get(place, (0, 0, 0))).tolist())) for place, way in face)


def fuller(outline, more):
    """Cheeks and jaw broader or narrower, by the level."""
    levels, wide = zip(*sorted(more), strict=True)
    return tuple(
        (z, tuple(None if half is None else half + float(np.interp(z, levels, wide)) for half in breadths))
        for z, breadths in outline
    )


# Four women of York. They come from other men than Ellen, and each has a skull
# of her own: a heart, a round, a square and a long face. What is not evidence
# about people of these ages is an estimate. Weight lies in front and behind
# more than at the side, where the arms hang. Only the matron, who stands in the
# market, has a skin that sun and wind have reddened.
MAID = replace(
    ELLEN,
    seed=700_122,
    stature=-112.0,
    trunk=stouter(ELLEN.trunk, ((620, 0, 0, 0), (870, 2, 0, 0), (1090, -2, 0, 0), (1250, -1, 0, 0))),
    head=(0.915, 0.945, 0.940, 0.950),
    eyes=0.99,
    lid=-0.2,
    face=other(
        ELLEN.face,
        {
            # Brows that rise a little, and nothing drawn together.
            (14, 0, 1623): (0, 0.8, 1.4),
            (30, 0, 1625): (0, 0.4, 2.2),
            (45, 0, 1624): (0, 0, 2.2),
            (59, 0, 1615): (0, 0, 0.8),
            # A short nose that turns up.
            (0, 0, 1588): (0, 1.6, 0),
            (0, 0, 1567): (0, 0.8, 2.6),
            (7, 0, 1567): (0, 0.6, 2.2),
            (0, 0, 1556): (0, 0.6, 2.0),
            (17, 0, 1561): (-1.0, 0.6, 1.4),
            (26, 0, 1558): (-0.8, 0, 0.8),
            # A small mouth at rest that does not stand out.
            (28, 0, 1532): (-1.2, 0, 1.2),
            (36, 0, 1533): (-0.6, 0, 1.2),
            (0, 0, 1543): (0, 1.0, -0.6),
            (12, 0, 1541): (-0.3, 0.8, -0.5),
            (0, 0, 1521): (0, 1.0, 0.8),
            (12, 0, 1521): (-0.3, 0.8, 0.7),
            (0, 0, 1502): (0, 0.4, 0.5),
        },
    ),
    outline=fuller(ELLEN.outline, ((1500, -1.5), (1520, -2.0), (1545, -1.5), (1575, 0.3), (1595, 1.0), (1650, 1.0))),
    skin=(0.0, -0.05, -0.03),
    hair=(0.215, 0.105, 0.046),
    age=21,
    soft=1.0,
    marks=0.15,
    iris=(0.038, 0.064, 0.070),
)
WIFE = replace(
    ELLEN,
    seed=700_134,
    stature=-78.0,
    trunk=stouter(ELLEN.trunk, ((480, 3, 2, 2), (800, 5, 6, 10), (930, 4, 14, 10), (980, 6, 17, 9), (1040, 11, 16, 7), (1140, 10, 8, 4), (1300, 0, 5, 3), (1445, 0, 1, 1))),
    arm=(0.85, 0.86, 0.90, 0.87, 0.91, 0.95),
    bust=(83.0, 1238.0, 49.0, 70.0, 100.0, 58.0),
    head=(0.920, 0.955, 0.945, 0.945),
    eyes=0.95,
    neck=(25.0, 0.16, 0.10),
    face=other(
        ELLEN.face,
        {
            (14, 0, 1623): (0, 0.4, 1.4),
            (30, 0, 1625): (0, 0.2, 1.6),
            (45, 0, 1624): (0, 0, 1.0),
            # A straight nose with a round tip.
            (0, 0, 1588): (0, -1.2, 0),
            (0, 0, 1567): (0, 0.2, 2.6),
            (7, 0, 1567): (0, 0.2, 2.4),
            (0, 0, 1556): (0, 0.2, 1.6),
            (17, 0, 1561): (0.8, -0.2, 1.6),
            # A wide mouth, its corners up.
            (28, 0, 1532): (1.8, 0, 1.6),
            (36, 0, 1533): (1.4, 0, 1.4),
            (0, 0, 1543): (0, 0.4, -0.4),
            (0, 0, 1502): (0, 3.4, 0),
        },
    ),
    outline=fuller(ELLEN.outline, ((1500, 2.5), (1520, 3.5), (1550, 3.8), (1575, 2.8), (1595, 1.8), (1650, 0.0))),
    skin=(0.08, 0.0, 0.0),
    hair=(0.098, 0.054, 0.032),
    age=36,
    soft=0.85,
    marks=0.3,
)
MATRON = replace(
    ELLEN,
    seed=700_148,
    stature=-98.0,
    trunk=stouter(ELLEN.trunk, ((340, 5, 4, 4), (620, 9, 8, 8), (800, 6, 18, 22), (870, 6, 26, 22), (930, 10, 36, 20), (980, 14, 40, 20), (1040, 24, 40, 20), (1140, 25, 24, 16), (1250, 14, 10, 10), (1360, 0, 7, 8), (1445, 0, 3, 5))),
    # Her arms hang further out than those of a slender woman.
    inset=(31.0, 12.0),
    arm=(0.93, 0.98, 0.96, 0.92, 0.95, 0.97),
    bust=(88.0, 1222.0, 55.0, 76.0, 104.0, 62.0),
    head=(0.930, 0.970, 0.955, 0.965),
    lid=0.6,
    neck=(20.0, 0.08, 0.02),
    face=other(
        ELLEN.face,
        {
            (14, 0, 1623): (0, 0.4, 0.4),
            (30, 0, 1625): (0, 0, 1.0),
            # A broad nose and a wide, calm mouth.
            (0, 0, 1588): (0, 0.6, 0),
            (0, 0, 1567): (0, -1.6, -0.6),
            (17, 0, 1561): (2.2, -1.8, 0),
            (26, 0, 1558): (1.6, -0.6, 0),
            (0, 0, 1543): (0, 0.8, -0.8),
            (0, 0, 1521): (0, 0.6, 0.6),
            (28, 0, 1532): (2.0, 0, 0.8),
            (36, 0, 1533): (1.6, 0, 0.8),
            # Fat below the chin.
            (0, 0, 1502): (0, 3.0, 0),
            (0, -105, 1491): (0, 1.0, -1.0),
        },
    ),
    outline=fuller(ELLEN.outline, ((1500, 5.0), (1520, 6.0), (1545, 5.0), (1575, 3.5), (1595, 3.2), (1650, 1.5))),
    skin=(0.10, 0.02, 0.02),
    hair=(0.150, 0.100, 0.070),
    clear=0.95,
    age=50,
    calm=0.9,
    soft=0.6,
    marks=0.4,
    tone="weathered",
    iris=(0.066, 0.058, 0.036),
)
WIDOW = replace(
    ELLEN,
    seed=700_163,
    stature=-126.0,
    trunk=stouter(ELLEN.trunk, ((620, -2, 0, -2), (800, 1, 2, -6), (930, 2, 14, -4), (980, 3, 20, 0), (1040, 11, 24, 2), (1140, 9, 10, 4), (1250, 2, 0, 6), (1360, 0, -3, 8), (1445, 0, 0, 6))),
    inset=(37.0, 29.0),
    arm=(0.78, 0.76, 0.88, 0.82, 0.90, 0.94),
    bust=(82.0, 1216.0, 32.0, 66.0, 100.0, 54.0),
    head=(0.910, 0.930, 0.945, 0.990),
    lid=1.1,
    neck=(26.0, 0.18, 0.12),
    face=other(
        ELLEN.face,
        {
            (14, 0, 1623): (0, 0, 0.2),
            (30, 0, 1625): (0, 0, 1.0),
            # The nose grows longer and the lips thinner.
            (0, 0, 1588): (0, -2.4, 0),
            (0, 0, 1567): (0, -2.6, -2.8),
            (7, 0, 1567): (0, -2.2, -2.2),
            (0, 0, 1556): (0, -0.6, -1.6),
            (0, 0, 1543): (0, 2.0, -1.4),
            (0, 0, 1521): (0, 1.8, 1.4),
            (12, 0, 1541): (0, 1.4, -1.0),
            (12, 0, 1521): (0, 1.4, 1.0),
            (28, 0, 1532): (0.6, 0.6, 0.4),
            (0, 0, 1502): (0, 1.6, 0),
        },
    ),
    outline=fuller(ELLEN.outline, ((1500, 0.5), (1520, 0.0), (1545, -2.0), (1565, -3.0), (1585, -1.5), (1605, -0.5), (1650, -2.0))),
    skin=(0.12, 0.03, 0.03),
    hair=(0.420, 0.390, 0.330),
    clear=0.85,
    age=64,
    calm=0.75,
    soft=0.45,
    marks=0.45,
)
# Four more, on the same men in another order, so that no two share a skull, a
# body and a height.
LASS = replace(
    ELLEN,
    seed=700_224,
    stature=-32.0,
    trunk=stouter(ELLEN.trunk, ((620, -1, 0, -1), (870, 0, 0, -2), (1040, -3, -2, -2), (1140, -3, -1, -2), (1250, -1, 0, 0))),
    arm=(0.79, 0.77, 0.85, 0.82, 0.87, 0.93),
    bust=(79.0, 1248.0, 40.0, 66.0, 100.0, 55.0),
    head=(0.910, 0.935, 0.945, 0.985),
    eyes=0.97,
    face=other(
        ELLEN.face,
        {
            (14, 0, 1623): (0, 0.6, 1.0),
            (30, 0, 1625): (0, 0.3, 1.4),
            (45, 0, 1624): (0, 0, 1.0),
            (59, 0, 1615): (0, 0, 0.4),
            # A slender straight nose and a wide mouth.
            (0, 0, 1588): (0, 0.4, 0),
            (0, 0, 1567): (0, 0.6, 1.0),
            (7, 0, 1567): (-0.4, 0.4, 0.8),
            (0, 0, 1556): (0, 0.4, 0.8),
            (17, 0, 1561): (-0.6, 0.4, 0.6),
            (28, 0, 1532): (0.8, 0, 1.2),
            (36, 0, 1533): (0.6, 0, 1.2),
            (0, 0, 1521): (0, -0.4, -0.3),
            # Her source has a chin that stands out.
            (0, 0, 1511): (0, 1.5, 0),
            (0, 0, 1502): (0, 4.0, 0),
            (0, -105, 1491): (0, 9.0, 0),
        },
    ),
    outline=fuller(ELLEN.outline, ((1500, 1.5), (1520, 1.0), (1545, -1.0), (1575, -1.5), (1595, -1.5), (1650, -1.0))),
    skin=(-0.02, -0.04, -0.02),
    hair=(0.270, 0.098, 0.036),
    age=24,
    soft=1.0,
    marks=0.45,
    iris=(0.036, 0.056, 0.032),
)
GOODWIFE = replace(
    ELLEN,
    seed=700_233,
    stature=-182.0,
    trunk=stouter(ELLEN.trunk, ((340, 4, 3, 3), (620, 6, 5, 5), (870, 4, 8, 12), (980, 6, 14, 12), (1040, 12, 14, 9), (1140, 11, 8, 6), (1300, 1, 5, 3), (1445, 0, 1, 1))),
    arm=(0.88, 0.90, 0.92, 0.89, 0.92, 0.95),
    bust=(84.0, 1234.0, 52.0, 72.0, 101.0, 59.0),
    head=(0.925, 0.965, 0.945, 0.940),
    eyes=0.97,
    neck=(23.0, 0.14, 0.08),
    face=other(
        ELLEN.face,
        {
            (14, 0, 1623): (0, 0.6, 1.6),
            (30, 0, 1625): (0, 0.3, 2.0),
            (45, 0, 1624): (0, 0, 1.6),
            (59, 0, 1615): (0, 0, 0.4),
            # A short round nose and a small chin.
            (0, 0, 1588): (0, 1.2, 0),
            (0, 0, 1567): (0, 1.4, 2.0),
            (7, 0, 1567): (0.3, 1.2, 1.8),
            (0, 0, 1556): (0, 1.0, 1.6),
            (17, 0, 1561): (1.2, 0.4, 1.0),
            (26, 0, 1558): (0.8, 0, 0.6),
            (28, 0, 1532): (0, 0, 1.2),
            (36, 0, 1533): (0, 0, 1.0),
            (0, 0, 1502): (0, 1.4, 0.4),
            (0, 0, 1722): (0, 0, 6.0),
            (55, 0, 1700): (-4.0, 0, 0),
        },
    ),
    outline=fuller(ELLEN.outline, ((1500, 1.0), (1520, 2.0), (1550, 3.0), (1575, 3.0), (1595, 2.5), (1650, 1.0))),
    skin=(0.05, 0.0, 0.0),
    hair=(0.062, 0.034, 0.022),
    age=33,
    soft=0.95,
    marks=0.2,
    iris=(0.044, 0.025, 0.013),
)
ALEWIFE = replace(
    ELLEN,
    seed=700_246,
    stature=-52.0,
    trunk=stouter(ELLEN.trunk, ((620, 6, 6, 6), (870, 5, 16, 16), (980, 10, 26, 15), (1040, 17, 27, 14), (1140, 17, 17, 11), (1250, 9, 8, 7), (1360, 0, 5, 6), (1445, 0, 2, 3))),
    inset=(31.0, 12.0),
    arm=(0.93, 0.96, 0.97, 0.93, 0.95, 0.97),
    bust=(87.0, 1226.0, 52.0, 74.0, 103.0, 61.0),
    head=(0.930, 0.955, 0.960, 0.985),
    eyes=0.94,
    lid=0.5,
    neck=(21.0, 0.10, 0.04),
    face=other(
        ELLEN.face,
        {
            (30, 0, 1625): (0, 0, 0.6),
            # A strong nose with a high bridge, thin lips and a wide mouth.
            (0, 0, 1588): (0, -2.0, 0),
            (0, 0, 1567): (0, -1.4, -0.8),
            (7, 0, 1567): (0, -1.2, -0.6),
            (17, 0, 1561): (1.0, -1.0, 0),
            (26, 0, 1558): (0.8, -0.4, 0),
            (28, 0, 1532): (2.2, 0, 0.6),
            (36, 0, 1533): (1.8, 0, 0.6),
            (0, 0, 1543): (0, 1.0, -0.6),
            (0, 0, 1521): (0, 0.8, 0.8),
            (0, 0, 1502): (0, 2.0, 0),
        },
    ),
    outline=fuller(ELLEN.outline, ((1500, 3.0), (1520, 4.0), (1545, 3.0), (1575, 1.5), (1595, 1.5), (1650, 0.5))),
    skin=(0.09, 0.02, 0.02),
    hair=(0.128, 0.074, 0.044),
    clear=0.95,
    age=46,
    calm=0.92,
    soft=0.55,
    marks=0.4,
    tone="weathered",
    iris=(0.045, 0.057, 0.066),
)
CRONE = replace(
    ELLEN,
    seed=700_271,
    stature=-192.0,
    trunk=stouter(ELLEN.trunk, ((620, -4, -2, -4), (800, -2, 0, -10), (930, -1, 10, -8), (980, 0, 15, -4), (1040, 7, 18, 0), (1140, 6, 6, 4), (1250, 1, -2, 8), (1360, 0, -5, 10), (1445, 0, 0, 7))),
    inset=(37.0, 29.0),
    arm=(0.74, 0.71, 0.86, 0.78, 0.88, 0.93),
    bust=(81.0, 1212.0, 27.0, 64.0, 98.0, 52.0),
    head=(0.905, 0.925, 0.945, 0.955),
    eyes=0.92,
    lid=1.5,
    neck=(24.0, 0.20, 0.14),
    face=other(
        ELLEN.face,
        {
            # Without her teeth the mouth sinks in, and nose and chin come
            # nearer to each other.
            (0, 0, 1588): (0, -1.6, 0),
            (0, 0, 1567): (0, -2.2, -3.4),
            (7, 0, 1567): (0, -2.0, -2.8),
            (0, 0, 1556): (0, 0, -2.0),
            (0, 0, 1543): (0, 3.4, -2.0),
            (12, 0, 1541): (0, 2.6, -1.2),
            (0, 0, 1532): (0, 3.0, 0),
            (0, 0, 1521): (0, 3.0, 1.6),
            (12, 0, 1521): (0, 2.4, 1.2),
            (0, 0, 1502): (0, 2.0, 1.0),
            (0, -105, 1491): (0, 1.5, 3.0),
        },
    ),
    outline=fuller(ELLEN.outline, ((1500, 1.5), (1520, 0.0), (1545, -3.5), (1565, -5.0), (1585, -2.5), (1605, -0.5), (1650, -2.5))),
    skin=(0.10, 0.04, 0.03),
    hair=(0.500, 0.470, 0.410),
    clear=0.8,
    age=71,
    calm=0.6,
    soft=0.4,
    marks=0.5,
)
WOMEN = {
    "ellen": ELLEN, "maid": MAID, "wife": WIFE, "matron": MATRON, "widow": WIDOW,
    "lass": LASS, "goodwife": GOODWIFE, "alewife": ALEWIFE, "crone": CRONE,
}


def known(seed):
    """The woman of an export, or none if it holds a man."""
    return next((it for it in WOMEN.values() if it.seed == seed), None)


class Shape:
    """The change of space from one exported man to one woman."""

    def __init__(self, woman, skin, stature):
        self.woman, self.h = woman, stature
        self.up = {name: self._levels(table) for name, table in (("trunk", TRUNK), ("arm", ARM))}
        self._measure(skin)
        self.features = self._features(skin)

    def _levels(self, table):
        z, share = (np.array(k, float) for k in table)
        return z + self.h * share, z + self.woman.stature * share, z

    def level(self, z, limb):
        """The same place on the man of middle height."""
        was, _, middle = self.up[limb]
        return np.interp(z, was, middle)

    def raised(self, z, limb):
        was, now, _ = self.up[limb]
        low, high = z < was[0], z > was[-1]
        return np.where(low, z - was[0] + now[0], np.where(high, z - was[-1] + now[-1], np.interp(z, was, now)))

    def _measure(self, skin):
        """How far the man himself reaches at each level."""
        z = self.level(skin[:, 2], "trunk")
        x, y = np.abs(skin[:, 0]), skin[:, 1]
        own = x < np.interp(z, [800, 940, 996, 1090, 1148, 1210, 1240], [191, 186, 176, 169, 170, 152, 150])
        own |= (z < 740) & (x < 200)
        man = []
        for level, half, _, _ in self.woman.trunk:
            here = own & (np.abs(z - level) < 9)
            if level > 1430:
                here &= x < 90
            wide = np.percentile(x[here], 99.5) if half is not None else None
            man.append((wide, *np.percentile(y[here], (0.5, 99.5))))
        level = np.array([row[0] for row in self.woman.trunk], float)
        rows = [(z, w, m) for (z, *w), m in zip(self.woman.trunk, man, strict=True)]
        side = [(z, w[0], m[0]) for z, w, m in rows if w[0] is not None]
        self.middle = PchipInterpolator((600, 660, 760, 820), (87, 87, 0, 0), extrapolate=True)
        z, now, was = (np.array(k, float) for k in zip(*side, strict=True))
        c = np.interp(z, (640, 780), (87, 0))
        out = [np.r_[z, 1409, 1480], np.r_[(now - c) / (was - c), 1 - self.woman.inset[0] / 204, 0.83]]
        self.side = PchipInterpolator(*out)
        deep = [(z, w[1:], m[1:]) for z, w, m in rows if w[1] is not None]
        z = np.array([k[0] for k in deep], float)
        now, was = (np.array([k[i] for k in deep], float) for i in (1, 2))
        ratio = (now[:, 1] - now[:, 0]) / (was[:, 1] - was[:, 0])
        shift = now[:, 0] - ratio * was[:, 0]
        # The feet keep their ankle, the head its place over the spine.
        z = np.r_[0, 110, z, 1490]
        ratio, shift = np.r_[0.965, 0.95, ratio, 0.87], np.r_[0.0, 0.0, shift, 4.0]
        self.deep, self.shift = PchipInterpolator(z, ratio), PchipInterpolator(z, shift)
        self.level_range = level[0], 1480.0

    def _features(self, skin):
        """A smooth field through all places of the face at once."""
        p = skin[skin[:, 2] > 1440 + self.h] - [0, 0, self.h]
        front = p[p[:, 1] < -45]
        own, way = [], []

        def foremost(x, z):
            near = np.hypot(front[:, 0] - x, front[:, 2] - z) < 2.5
            return front[near, 1].min() if near.any() else 0.0

        ellen = {(x, z): d[1] for (x, y, z), d in ELLEN.face if not y}
        eye = np.mean([foremost(*k) + ellen[k] - DEPTH[k] for k in SOCKET])
        # Men have longer chins than Ellen's source, and she wants hers.
        chin = front[(np.abs(front[:, 0]) < 3) & (front[:, 1] < -78) & (front[:, 2] < 1515)]
        chin = chin[chin[:, 2].argmin()]
        for (x, y, z), d in self.woman.face:
            if (x, y, z) == CHIN:
                # Its pad is broad and rises as a whole.
                d = (*d[:2], d[2] + max(self.woman.soft, 0.8) * (z - 1.0 - chin[2]))
                for side, up in ((-22, 5.0), (-12, 1.4), (0, 0.0), (12, 1.4), (22, 5.0)):
                    own.append(chin * [0, 1, 1] + [side, 0.3 * up, up])
                    way.append(d)
                continue
            if not y:
                y = foremost(x, z)
                if (x, z) in DEPTH:
                    far = DEPTH[x, z] + eye - y - ellen[x, z]
                    d = (d[0], d[1] + self.woman.soft * far, d[2])
            own.append((x, y, z))
            way.append(d)
            if x:
                own.append((-x, y, z))
                way.append((-d[0], *d[1:]))
        for place, d in self._outline(p):
            own += [place, place * [-1, 1, 1]]
            way += [(d, 0, 0), (-d, 0, 0)]
        return RBFInterpolator(np.array(own, float), np.array(way, float), kernel="thin_plate_spline", smoothing=2.0)

    def _outline(self, p):
        """Where the sides of his face are, and how far they have to go."""
        skull, face, deep, high = self.woman.head
        side = np.abs(p[:, 0])
        for level, breadths in self.woman.outline:
            z = MIDDLE[2] + (level - MIDDLE[2]) / high
            share = face + (skull - face) * ease(z, 1570, 1640)
            for front, half in zip((10, 30, 60, 80, 95), breadths, strict=True):
                if half is None:
                    continue
                y = MIDDLE[1] - (front + MIDDLE[1]) / deep
                here = (np.abs(p[:, 1:] - [y, z]) < 3.5).all(1)
                if not here.any():
                    continue
                # What lies far inside belongs to the mouth or the nose.
                here[here] = side[here] > side[here].max() - 14.0
                if here.sum() > 5:
                    plane = np.column_stack((np.ones(here.sum()), p[here, 1:] - [y, z]))
                    was = np.linalg.lstsq(plane, side[here], rcond=None)[0][0]
                    yield np.array((was, y, z)), half / share - was

    def limb(self, p):
        """How far each place belongs to an arm, as rig/stance.py says."""
        x, z = np.abs(p[:, 0]), self.level(p[:, 2], "arm")
        limit = np.interp(z, [800, 940, 996, 1090, 1148], [191.7, 187.0, 176.0, 169.0, 173.0])
        margin = 1.1 + 14 * ease(z, 1089.0, 1191.0)
        arm = ease(x - limit, -margin, margin)
        top = ease(z, 1141.0, 1214.0)
        arm = arm * (1 - top) + ease(x, 125.0, 214.0) * top
        return arm * ease(z, 1471.0, 1373.0) * (z > 640)

    def inset(self, z):
        """How far the middle of the arm goes in at each level."""
        shoulder, elbow = self.woman.inset
        return np.interp(z, [854, 1111, 1409], [0.0, elbow, shoulder])

    def _trunk(self, p):
        w = self.woman
        z = np.clip(self.level(p[:, 2], "trunk"), 0, 1480)
        c = np.interp(z, (640, 780), (87.0, 0.0))
        s = self.side(np.maximum(z, self.level_range[0]))
        x = np.abs(p[:, 0])
        q = np.empty_like(p)
        q[:, 0] = np.sign(p[:, 0]) * np.maximum(c + (x - c) * s, x * 0.6)
        q[:, 1] = p[:, 1] * self.deep(z) + self.shift(z)
        q[:, 2] = self.raised(p[:, 2], "trunk")
        # The breasts rest on the ribs and grow only to the front.
        aside, high, full, wide, above, below = w.bust
        u = (np.abs(q[:, 0]) - aside) / wide
        v = (z - high) / np.where(z > high, above, below)
        r = np.minimum(np.hypot(u, v), 1.0)
        form = np.cos(0.5 * np.pi * r) ** 1.25
        q[:, 1] -= full * form * ease(q[:, 1], -20.0, -88.0)
        return q

    def _arm(self, p):
        w = self.woman
        z = self.level(p[:, 2], "arm")
        x, y = (np.interp(z, AXIS[0], k) for k in AXIS[1:])
        s = PchipInterpolator((790, 854, 1000, 1111, 1230, 1380), w.arm[::-1])(np.clip(z, 790, 1380))
        q = np.empty_like(p)
        hand = 1 - ease(z, 800, 850)
        side = np.abs(p[:, 0])
        q[:, 0] = x - self.inset(z) + (side - x) * s
        q[:, 1] = y + (p[:, 1] - y) * s
        up = self.raised(p[:, 2], "arm")
        q[:, 2] = up + hand * (s - 1) * (z - 735)
        # A hand grows smaller round the middle of its own palm.
        q[:, 0] += hand * ((244 + (side - 244) * w.arm[-1]) - q[:, 0])
        q[:, 1] += hand * ((-10 + (p[:, 1] + 10) * w.arm[-1]) - q[:, 1])
        q[:, 0] *= np.sign(p[:, 0])
        return q

    def _head(self, p):
        """Skull and face. The lips stay where they are, for the jaw."""
        w = self.woman
        skull, face, deep, high = w.head
        c = MIDDLE + [0.0, 0.0, self.h]
        z = p[:, 2] - self.h
        q = p.copy()
        q += self.features(p - [0, 0, self.h])
        d = q - c
        t = ease(z, 1570, 1640)
        q[:, 0] = d[:, 0] * (face + (skull - face) * t)
        q[:, 1] = c[1] + d[:, 1] * deep
        q[:, 2] = c[2] + d[:, 2] * high
        # An eye is as large as that of a man. It only moves with its socket.
        for s in (-1, 1):
            e = np.array([s * EYE[0], EYE[1], EYE[2] + self.h])
            to = c + (e - c) * [face, deep, high]
            off = p - e
            r = np.sqrt((off * off * [1 / 23.0**2, 1 / 26.0**2, 1 / 11.5**2]).sum(1))
            k = ease(r, 1.45, 0.86)[:, None]
            q += k * (to + off * w.eyes - q)
        q[:, 2] += w.stature - self.h
        return q

    def lowered(self, q):
        """The upper lid with its lashes, down over the eye."""
        w = self.woman
        c = MIDDLE
        e = c + (np.array(EYE) - c) * [w.head[1], w.head[2], w.head[3]] + [0, 0, w.stature]
        x, z = (np.abs(q[:, 0]) - e[0]) / 17.0, (q[:, 2] - e[2]) / w.eyes
        share = np.clip(1 - x * x, 0, 1) * ease(z, 0.5, 4.5) * ease(z, 17.0, 7.0) * ease(q[:, 1], -70.0, -80.0)
        out = q.copy()
        out[:, 2] -= w.lid * share
        out[:, 1] -= 0.45 * w.lid * share * ease(z, 14.0, 6.0)
        return out

    def _neck(self, q, z):
        """Shoulders that fall away from a slender neck. On a man the muscle
        between the two fills the corner."""
        fall, wide, deep = self.woman.neck
        side = np.abs(q[:, 0])
        # Only the shoulders fall. The sides of the head stay where they are.
        drop = fall * ease(side, 42.0, 76.0) * ease(z, 1362.0, 1452.0) * ease(z, 1512.0, 1452.0)
        here = ease(z, 1418.0, 1466.0) * ease(z, 1552.0, 1508.0)
        # The chin and the jaw up to the ear belong to the face.
        here = here * (1 - ease(z, 1466.0, 1488.0) * ease(q[:, 1], -44.0, -70.0))
        here = here * (1 - ease(z, 1494.0, 1510.0) * ease(q[:, 1], 6.0, -18.0))
        out = q.copy()
        out[:, 0] -= np.sign(q[:, 0]) * wide * here * np.minimum(side, 62.0)
        out[:, 1] -= deep * here * np.clip(q[:, 1] - 10.0, -65.0, 65.0)
        out[:, 2] -= drop
        return out

    def __call__(self, p):
        p = np.asarray(p, float)
        head = ease(p[:, 2] - self.h, 1478.0, 1512.0)
        # The jaw hangs lower than the neck begins.
        front = ease(p[:, 1], -66.0, -94.0)
        head = np.maximum(head, front * ease(p[:, 2] - self.h, 1452.0, 1482.0))
        arm = self.limb(p)
        q = self._trunk(p)
        some = arm > 0
        q[some] += arm[some, None] * (self._arm(p[some]) - q[some])
        some = head > 0
        q[some] += head[some, None] * (self._head(p[some]) - q[some])
        return self._neck(q, self.level(p[:, 2], "trunk"))

    def turn(self, p, n, along=False):
        """Directions at the same places, of a surface or `along` a hair."""
        step = 0.2
        a, b, c = (self(p + k) - self(p - k) for k in np.eye(3) * step)
        jac = np.stack((a, b, c), 1) / (2 * step)
        if not along:
            jac = np.cross(jac[:, [1, 2, 0]], jac[:, [2, 0, 1]])
        out = np.einsum("ik,ikj->ij", n, jac)
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


# The lowest place of the chin.
CHIN = (0, -105, 1491)
# What the breadth, depth and height of the head are counted from.
MIDDLE = np.array([0.0, -20.0, 1532.0])
# Middle of an eye on the man of middle height.
EYE = (33.0, -92.0, 1601.0)


def village(v):
    return v[:, (0, 2, 1)] * [1, -1, 1]


def studio(v):
    return v[:, (0, 2, 1)] * [1, 1, -1]


def body(path):
    """Skin and the fitted lining of an export, in millimetres."""
    parts = []
    stature = struct.unpack("<4sIIf", path.open("rb").read(16))[3] * 1000
    for layer, v, t in read(path):
        if layer in (SKIN, 0):
            parts.append(village(v[np.unique(t)][:, :3].astype(float)) * 1000)
    return np.concatenate(parts), stature


def strands(hairs):
    """Hairs in the pairs and triangles of an export."""
    rows, first, more = [], 0, []
    for p, r, colour, rough in hairs:
        n, m = p.shape[:2]
        # A hair that ends early stays on its last point.
        way = np.gradient(p, axis=1)
        way /= np.maximum(np.linalg.norm(way, axis=2, keepdims=True), 1e-9)
        for k in range(1, m):
            still = np.linalg.norm(p[:, k] - p[:, k - 1], axis=1) < 1e-3
            way[still, k] = way[still, k - 1]
        v = np.zeros((n, m, 12), "<f4")
        v[..., :3] = studio(p.reshape(-1, 3)).reshape(p.shape) * 0.001
        v[..., 3] = 7
        v[..., 4:7] = studio(way.reshape(-1, 3)).reshape(p.shape)
        v[..., 7] = r * 0.001
        v[..., 8:11] = colour
        v[..., 11] = rough
        moves = np.linalg.norm(np.diff(p, axis=1), axis=2) > 1e-3
        rows.append(v.reshape(-1, 12))
        at = first + np.arange(n * m).reshape(n, m)[:, :-1]
        more.append(at[moves])
        first += n * m
    v = np.concatenate(rows).repeat(2, axis=0)
    v[::2, 7] *= -1
    k = np.concatenate(more).astype("<u4") * 2
    t = (k[:, None] + np.array([0, 1, 2, 2, 1, 3], "<u4")).reshape(-1, 3)
    return v, t


def softer(q, t, was, now):
    """Fat below the skin fills the hollows between tendons and muscles of
    neck and shoulders."""
    z = q[:, 2] - now
    here = ease(z, 1300.0, 1360.0) * (1 - ease(z, 1452.0, 1485.0))
    here = here * (np.abs(q[:, 0]) < 215)
    i = np.flatnonzero(here > 0)
    if not len(i):
        return q
    p = q[i]
    near = cKDTree(p).query(p, k=48)[1]
    s = p
    for _ in range(3):
        s = s[near].mean(1)
    out = q.copy()
    out[i] += 0.55 * here[i, None] * (s - p)
    return out


def complexion(colour, change):
    """Less melanin and a clearer skin, in the densities of skin.py."""
    mix = np.column_stack((MELANIN, BLOOD, np.ones(3)))
    density = -np.log(np.clip(colour, 0.004, 1)) @ np.linalg.inv(mix).T
    return np.exp(-(density + change) @ mix.T)


def rested(q, now, calm=1.0):
    """No lines on the forehead, no bags below the eyes and no pits at the
    corners of the mouth. Returns the points and how far each was smoothed."""
    x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2] - now
    front = ease(y, -30.0, -62.0)
    here = np.maximum.reduce(
        (
            ease(z, 1609.0, 1619.0) * ease(z, 1702.0, 1680.0),
            ease(x, 15.0, 9.0) * ease(z, 1592.0, 1602.0) * ease(z, 1640.0, 1620.0),
            ease(z, 1590.0, 1585.0) * ease(z, 1541.0, 1552.0) * ease(x, 19.0, 26.0),
            # Beside the corner, not in it, where the skin turns into the mouth.
            ease(np.hypot(x - 32.0, z - 1534.0), 13.0, 7.0) * ease(x, 23.0, 26.5),
            0.7 * ease(np.hypot(x - 29.0, z - 1520.0), 16.0, 6.0),
        )
    )
    here = calm * here
    q = evened(q, here * front, 26, 5)
    # The corner below the ear, where a man's jaw and neck fold.
    jaw = ease(z, 1484.0, 1494.0) * ease(z, 1552.0, 1538.0) * ease(y, 16.0, 2.0)
    jaw *= ease(y, -76.0, -50.0) * ease(x, 26.0, 36.0) * ease(x, 68.0, 62.0)
    jaw = calm * jaw
    return evened(q, jaw, 60, 7), np.maximum(here * front, jaw)


def evened(q, here, reach, rounds):
    """Points drawn to the mean of those around them, as far as here says."""
    i = np.flatnonzero(here > 0)
    if not len(i):
        return q
    p = q[i]
    # A few of the points are enough for a change this broad.
    few = np.unique(np.round(p / 1.5), axis=0, return_index=True)[1]
    s = p[few]
    near = cKDTree(s).query(s, k=min(reach, len(s)))[1]
    for _ in range(rounds):
        s = s[near].mean(1)
    away, k = cKDTree(p[few]).query(p, k=min(9, len(few)))
    w = 1 / (away * away + 0.6)
    w /= w.sum(1, keepdims=True)
    out = q.copy()
    out[i] += here[i, None] * ((s - p[few])[k] * w[..., None]).sum(1)
    return out


def short_tail(q, t):
    """The brows without their last hairs, which hang down beside the eye."""
    hair = np.r_[0, np.cumsum(t[2::2, 0] != t[:-2:2, 2])]
    outer = np.abs(q[t[::2, 0], 0])
    low = np.full(hair.max() + 1, np.inf)
    np.minimum.at(low, hair, outer)
    return t[np.repeat(low[hair] < 47.5, 2)]


def slender(q, t, now, most=640, seed=7):
    """The brows of a woman, without the hairs of a man's above and below."""
    hair = np.r_[0, np.cumsum(t[2::2, 0] != t[:-2:2, 2])]
    count = hair.max() + 1
    first = np.full(count, len(q))
    np.minimum.at(first, hair, t[::2].min(1))
    x, z = np.abs(q[first, 0]), q[first, 2] - now
    order = np.argsort(x)
    middle = np.empty(count)
    for k, i in enumerate(order):
        middle[i] = np.median(z[order[max(k - 20, 0) : k + 21]])
    keep = np.abs(z - middle) < np.interp(x, (12, 26, 50), (3.0, 3.0, 2.4))
    keep &= np.random.default_rng(seed).random(count) < most / max(keep.sum(), 1)
    return t[np.repeat(keep[hair], 2)]


def thicker(v, q, way, t, skin, seed=5):
    """Brows that are thickest beside the nose. Their hairs come a second time
    a little higher or lower, on the skin that lies there."""
    hair = np.r_[0, np.cumsum(t[2::2, 0] != t[:-2:2, 2])]
    count = hair.max() + 1
    first = np.full(count, len(q))
    np.minimum.at(first, hair, t[::2].min(1))
    rng = np.random.default_rng(seed)
    again = np.flatnonzero(rng.random(count) < 0.6 * ease(np.abs(q[first, 0]), 40.0, 26.0) * ease(np.abs(q[first, 0]), 9.0, 16.0))
    shift = np.stack((rng.normal(0, 1.0, count), np.zeros(count), rng.uniform(-1.4, 1.8, count)), 1)
    plane = cKDTree(skin[:, (0, 2)])
    level = lambda p: skin[plane.query(p[:, (0, 2)], k=4)[1], 1].mean(1)
    shift[:, 1] = level(q[first] + shift) - level(q[first])
    take = np.isin(hair, again)
    more = t[np.repeat(take, 2)]
    used, at = np.unique(more, return_inverse=True)
    own = np.zeros(len(q), int)
    own[t] = np.repeat(hair, 2)[:, None]
    return (
        np.concatenate((v, v[used])),
        np.concatenate((q, q[used] + shift[own[used]])),
        np.concatenate((way, way[used])),
        np.concatenate((t, (at.reshape(more.shape) + len(q)).astype(t.dtype))),
    )


def facing(q, t):
    """Directions of the points of a surface that lie on each other."""
    face = np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]])
    same = np.unique(np.round(q, 3), axis=0, return_inverse=True)[1].ravel()
    n = np.stack([np.bincount(same[t].ravel(), np.repeat(k, 3), same.max() + 1) for k in face.T], 1)
    return (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12))[same]


def make(source, woman, target):
    """Write the export of a woman from that of a man."""
    skin, stature = body(source)
    shape = Shape(woman, skin, stature)
    pages, roots = [], []
    near = (np.abs(skin[:, 2] - stature - 1622) < 26) & (skin[:, 1] < -45)
    brows = shape.lowered(shape(skin[near]))
    with source.open("rb") as raw:
        raw.seek(-8 - SIDE * HEIGHT * 8, 2)
        atlas = raw.read()
    for layer, v, t in read(source):
        p = village(v[:, :3].astype(float)) * 1000
        way = village(v[:, 4:7].astype(float))
        if layer == HAIR:
            low, high = p[:, 2].min() - stature, p[:, 2].max() - stature
            if high > 1660:
                start = np.unique(t[::2, 0] // 2)
                linked = np.zeros(len(v) // 2 + 2, bool)
                linked[start + 1] = True
                roots.append(p[2 * start[~linked[start]]])
                continue
            # Of the rest she keeps brows and lashes.
            if low < 1585 or high > 1640:
                continue
        q, way = shape(p), shape.turn(p, way, along=layer == HAIR)
        if layer in (HAIR, SKIN):
            q = shape.lowered(q)
        if layer == 0:
            # The middle of each cap lies inside the body.
            lining = q[:-5], way[:-5]
            continue
        v = v.copy()
        if layer == HAIR and low > 1604:
            # Her brows have the colour of the hair in its shade.
            v[:, 8:11] = np.array(woman.hair) * 0.72
            t = slender(q, short_tail(q, t), woman.stature)
            v, q, way, t = thicker(v, q, way, t, brows)
        elif layer == HAIR:
            v[:, 8:11] = np.array(woman.hair) * 0.38
            v[:, 7] *= 1.15
        if layer == SKIN:
            q = softer(q, t, shape.h, woman.stature)
            q, rest = rested(q, woman.stature, woman.calm)
            some = rest > 0
            now = facing(q, t)[some]
            now *= np.sign((now * way[some]).sum(1, keepdims=True))
            way[some] += np.minimum(1.5 * rest[some, None], 1) * (now - way[some])
            way[some] /= np.linalg.norm(way[some], axis=1, keepdims=True)
            v[:, 8:11] = complexion(np.maximum(v[:, 8:11], 0.004), woman.skin)
            used = np.unique(t)
            hers = q[used], way[used], shape.limb(p[used])
        v[:, :3] = studio(q) * 0.001
        v[:, 4:7] = studio(way)
        pages.append([layer, v, t])
    points, normals = (np.concatenate(k) for k in zip(hers[:2], lining, strict=True))
    arm = np.r_[hers[2], np.zeros(len(lining[0]))]
    cloth, out, faces, hidden = cover.make(points, normals, arm, woman.stature)
    for entry in pages:
        if entry[0] == SKIN:
            gone = np.zeros(len(entry[1]), bool)
            gone[used] = hidden[: len(used)]
            entry[2] = entry[2][~gone[entry[2]].all(1)]
            # What is not drawn is not stored either.
            entry[1][np.setdiff1d(np.arange(len(gone)), entry[2]), :12] = 0
            left = np.unique(entry[2])
            seen = np.r_[village(entry[1][left, :3]) * 1000, cloth], np.r_[village(entry[1][left, 4:7]), out]
    fine = plaits.grow(shape(np.concatenate(roots)), *seen, np.array(woman.hair), brow=1622.0 + woman.stature)
    pages.append([HAIR, *strands(fine)])
    pages.insert(0, [0, cover.page(cloth, out), faces])
    with target.open("xb") as file:
        file.write(struct.pack("<4sIIf", b"HGE2", woman.seed, len(pages), woman.stature / 1000))
        for layer, v, t in pages:
            charted = v.shape[1] == 14
            file.write(struct.pack("<4I", layer, len(v), t.size, 2 * charted))
            v[:, :12].astype("<f4").tofile(file)
            t.astype("<u4").tofile(file)
            if charted:
                v[:, 12:].astype("<f4").tofile(file)
        file.write(atlas)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path, help="HGE2 export of a man")
    p.add_argument("who", choices=WOMEN)
    p.add_argument("target", type=Path)
    args = p.parse_args()
    make(args.source, WOMEN[args.who], args.target)
    print(args.target, args.target.stat().st_size)


if __name__ == "__main__":
    main()
