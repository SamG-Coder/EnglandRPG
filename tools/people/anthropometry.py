"""What living faces measure, and the same on ours.

python tools/people/anthropometry.py [--men] FOLDER [FOLDER ...]

`WOMEN` and `MEN` hold the mean and the spread (one standard deviation) of every
length and angle with its source. Nothing in them is an estimate. `landmarks` finds
the same places on a fitted head, and the tool prints ours beside theirs and by how
many spreads each is off. Beyond 2 is a fault, between 1 and 2 only on purpose.

Lengths are millimetres. Heights go along the axis of the head, as the papers hold a
head upright. The names of the landmarks are those that anatomists use.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import chins
import heads
import numpy as np
from chins import cut, outline
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import gaussian_filter1d

NORMS = "3D Facial Norms, 535 Caucasian men and women, in doi 10.1055/s-0040-1712071, tables 4 and 5"
BRAZIL = "84 Caucasian women of 20 to 65, PMC11552454, table 2, both groups together"
SPAIN = "50 women and 50 men of about 22, PMC6714104, table 2"
SURVEY = "survey of 3997 workers with calipers, White, all ages, Anthrotech report to NIOSH of 2004 (https://nap.nationalacademies.org/resource/11815/Anthrotech_report.pdf)"
SURVEYED = "the same survey, all together, doi 10.1080/15459620500324727, table VI"
CONTEST = "66 women, PMC5076491, table 3"


@dataclass(frozen=True)
class Known:
    mean: float
    sd: float
    source: str


#: What is measured, by the landmarks between which it lies.
WHAT = {
    "nose": "nose to lips (sn-sto)",
    "lip": "lips to hollow (sto-sl)",
    "chin": "lips to under the chin (sto-me)",
    "third": "nose to under the chin (sn-me)",
    "bridge": "root to base of the nose (n-sn)",
    "face": "root of the nose to under the chin (n-me)",
    "share": "lower third of the face (sn-me of n-me)",
    "mouth": "breadth of the mouth (ch-ch)",
    "wings": "breadth of the nose (al-al)",
    "tip": "how far the nose stands out (prn-sn)",
    "root": "angle at the root of the nose (g-n-prn)",
    "base": "angle under the nose (prn-sn-ls)",
    "whole": "angle of the profile with the nose (n-prn-pg)",
    "cheeks": "breadth at the cheekbones (zy-zy)",
    "jaw": "breadth at the corners of the jaw (go-go)",
    "jaw-share": "jaw of cheekbones (go-go of zy-zy)",
    "fold": "angle in the hollow (li-sl-pg)",
    "profile": "angle of the profile (n-sn-pg)",
    "upper": "upper lip behind the line nose-chin",
    "lower": "lower lip behind the line nose-chin",
    "pad": "pad to under the chin (pg-me)",
    "pupils": "between the pupils",
}
WOMEN = {
    "nose": Known(20.36, 2.50, NORMS), "lip": Known(17.62, 2.23, NORMS), "third": Known(66.43, 4.85, NORMS),
    "bridge": Known(48.56, 3.68, SURVEY), "mouth": Known(47.91, 3.37, NORMS), "wings": Known(32.52, 2.27, NORMS),
    "cheeks": Known(133.75, 6.17, SURVEY), "jaw": Known(108.46, 8.23, SURVEY), "fold": Known(128.79, 13.42, NORMS),
    "profile": Known(164.74, 4.29, NORMS), "upper": Known(4.59, 2.49, NORMS), "lower": Known(2.30, 2.27, NORMS),
    "pad": Known(12.08, 2.98, SPAIN), "pupils": Known(61.17, 3.14, SURVEY),
    "face": Known(112.98, 5.78, SURVEY), "tip": Known(19.8, 2.7, SURVEYED), "root": Known(143.58, 6.42, NORMS),
    "base": Known(102.78, 14.01, NORMS), "whole": Known(132.12, 4.14, NORMS),
}
MEN = {
    "nose": Known(22.48, 2.53, NORMS), "lip": Known(19.13, 2.78, NORMS), "third": Known(72.98, 5.25, NORMS),
    "bridge": Known(52.31, 4.05, SURVEY), "mouth": Known(50.71, 3.76, NORMS), "wings": Known(36.08, 2.45, NORMS),
    "cheeks": Known(142.92, 6.70, SURVEY), "jaw": Known(119.89, 10.01, SURVEY), "fold": Known(129.21, 11.59, NORMS),
    "profile": Known(165.74, 4.94, NORMS), "upper": Known(6.03, 1.87, NORMS), "lower": Known(3.95, 2.01, NORMS),
    "pad": Known(12.91, 3.22, SPAIN), "pupils": Known(64.00, 3.40, SURVEY),
    "face": Known(122.57, 6.92, SURVEY), "tip": Known(21.1, 2.7, SURVEYED), "root": Known(140.99, 9.03, NORMS),
    "base": Known(108.15, 13.18, NORMS), "whole": Known(132.81, 4.73, NORMS),
}
# The root of the nose is the deepest place there, as in SURVEY. The breadths over the
# cheekbones and the jaw are the greatest of the skin there, so they are held against
# calipers. On pictures in space the corner of the jaw is a point on its lower edge,
# and the breadth comes out lower (NORMS has 96.9 for women).
# The papers give no spread for these, so they follow from the means above. The
# spread is that of the length that differs, as if the other were the same for all.
for table in (WOMEN, MEN):
    third, nose = table["third"], table["nose"]
    table["chin"] = Known(third.mean - nose.mean, float(np.sqrt(max(third.sd**2 - nose.sd**2, 0))), "follows from sn-me and sn-sto")
    table["share"] = Known(third.mean / (third.mean + table["bridge"].mean), 0.02, "follows from sn-me and n-sn, spread from PMC5076491 (0.32, 0.02 of the whole face)")
    table["jaw-share"] = Known(table["jaw"].mean / table["cheeks"].mean, 0.05, "follows from go-go and zy-zy, spread from PMC6714104 for go-go")
#: Between the tubercles of the chin on the bone, women and men, PMC7345472.
BONE = 23.18, 28.18
NOT_FOUND = {
    "breadth of the soft chin": "only that of the bone is known: 23.2 (5.7) in 216 women and 28.2 (5.6) in 203 men between the mental tubercles, PMC7345472",
    "angle between chin and neck": "papers differ by posture and landmarks from 84 to 119 degrees in women",
}


WING = 390.0, 72.0  # row and column of the map


def landmarks(body):
    """The places of a head, right and left alike, as x, y, z."""
    p, t = body.p, body.skin
    rows, columns = body.at()
    q = p[body.mapped]
    at = LinearNDInterpolator(np.column_stack((rows, columns)), q)
    line = cut(p, t, 0, 0.4)
    # Above the chin nothing far back belongs to the outline, only the throat below.
    z, y = outline(line[line[:, 1] < np.where(line[:, 2] > 1490, -75, -20)], 1400.0, 1680.0)
    y = gaussian_filter1d(y, 1.2)

    def foremost(low, high):
        k = np.flatnonzero((z > low) & (z < high))
        i = k[np.argmin(y[k])]
        return np.array((0.0, y[i], z[i]))

    def deepest(a, b):
        """Farthest behind the straight line between two places."""
        k = np.flatnonzero((z > min(a[2], b[2]) + 0.5) & (z < max(a[2], b[2]) - 0.5))
        lo, hi = sorted((a, b), key=lambda m: m[2])
        off = y[k] - np.interp(z[k], (lo[2], hi[2]), (lo[1], hi[1]))
        i = k[np.argmax(off)]
        return np.array((0.0, y[i], z[i]))

    m = chins.marks(body)
    out = {"g": foremost(1618, 1650), "prn": foremost(m.base, m.base + 28)}
    # The root of the nose lies at the height of the lids, also on a snub nose.
    out["n"] = deepest(out["g"], np.array((0.0, np.interp(1590.0, z, y), 1590.0)))
    # Between the brows, not the bulge of the forehead above them.
    out["g"] = foremost(out["n"][2] + 10, out["n"][2] + 20)
    out["sto"] = np.array((0.0, np.interp(m.mouth, z, y), m.mouth))
    out["ls"] = foremost(m.mouth + 2, m.mouth + 13)
    out["li"] = foremost(m.mouth - 13, m.mouth - 2)
    out["pg"] = foremost(m.lowest + 4, m.lowest + 0.58 * (m.mouth - m.lowest))
    out["sl"] = deepest(out["li"], out["pg"])
    out["sn"] = deepest(out["prn"], out["ls"])
    out["me"] = np.array((0.0, np.interp(m.lowest, z, y), m.lowest))
    out["ch"] = np.array((side_of(at, 312.0, 119.0), at((312.0, 119.0))[1], at((312.0, 119.0))[2]))
    # The outside of the wings of the nose lies at one place of the map on every head.
    out["al"] = np.array((side_of(at, *WING), at(WING)[1], at(WING)[2]))

    def broad(low, high, front, back):
        k = (p[:, 2] > low) & (p[:, 2] < high) & (p[:, 1] > front) & (p[:, 1] < back)
        k &= skin_of(body)
        # Under a hood some have no skin there.
        return abs(p[k, 0]).max() if k.any() else np.nan

    height = out["n"][2] - out["sn"][2]
    out["zy"] = np.array((broad(out["sn"][2] + 0.35 * height, out["sn"][2] + 0.75 * height, -75, -28), -40.0, out["sn"][2] + 0.55 * height))
    out["go"] = np.array((broad(m.mouth - 12, m.mouth + 2, -48, -16), -25.0, m.mouth - 5))
    ball = body.p[body.turning()]
    out["pupil"] = np.array((abs(ball[:, 0]).min() / 2 + abs(ball[:, 0]).max() / 2, -95.0, 1600.0))
    return out


def side_of(at, row, column):
    return (abs(at((row, column))[0]) + abs(at((row, -column))[0])) / 2


def skin_of(body):
    if not hasattr(body, "_skin"):
        body._skin = np.zeros(len(body.p), bool)
        body._skin[np.unique(body.skin)] = True
    return body._skin


def angle(a, b, c):
    u, v = a - b, c - b
    return float(np.degrees(np.arccos(u @ v / np.linalg.norm(u) / np.linalg.norm(v))))


def measured(m):
    """The numbers of WHAT from the landmarks."""

    def up(a, b):
        return float(m[a][2] - m[b][2])

    def behind(a):
        """How far a lip lies behind the line from the tip of the nose to the chin."""
        u, v = m["pg"][1:] - m["prn"][1:], m[a][1:] - m["prn"][1:]
        return float((u[0] * v[1] - u[1] * v[0]) / np.linalg.norm(u))

    out = {
        "nose": up("sn", "sto"), "lip": up("sto", "sl"), "chin": up("sto", "me"), "third": up("sn", "me"), "bridge": up("n", "sn"), "face": up("n", "me"),
        "share": up("sn", "me") / up("n", "me"), "mouth": 2 * m["ch"][0], "wings": 2 * m["al"][0], "cheeks": 2 * m["zy"][0],
        "jaw": 2 * m["go"][0], "jaw-share": m["go"][0] / m["zy"][0], "fold": angle(m["li"], m["sl"], m["pg"]),
        "profile": angle(m["n"], m["sn"], m["pg"]), "tip": float(np.linalg.norm(m["prn"] - m["sn"])),
        "root": angle(m["g"], m["n"], m["prn"]), "base": angle(m["prn"], m["sn"], m["ls"]), "whole": angle(m["n"], m["prn"], m["pg"]), "upper": behind("ls"), "lower": behind("li"), "pad": up("pg", "me"),
        "pupils": 2 * m["pupil"][0],
    }
    return out


def off(value, known):
    return (value - known.mean) / known.sd


def main(*args):
    men = "--men" in args
    folders, table = [a for a in args if a != "--men"], MEN if men else WOMEN
    every = {Path(f).name: measured(landmarks(heads.woman(f)[1][0])) for f in folders}
    print(f"{'':44s}{'theirs':>14s}  " + " ".join(f"{name[:11]:>11s}" for name in every))
    wrong = 0
    for key, what in WHAT.items():
        if key not in table:
            continue
        k, digits = table[key], 2 if "share" in key else 1
        cells = []
        for m in every.values():
            far = off(m[key], k)
            if not np.isfinite(far):
                cells.append(f"{'covered':>11s}")
                continue
            wrong += abs(far) > 2
            cells.append(f"{m[key]:6.{digits}f}{far:+4.1f}" + ("!" if abs(far) > 2 else " "))
        print(f"{what:44s}{k.mean:8.{digits}f}  +-{k.sd:4.{digits}f}  " + " ".join(cells))
    print(f"{wrong} of {len(every) * len(table)} are farther off than two spreads")


if __name__ == "__main__":
    main(*sys.argv[1:])
