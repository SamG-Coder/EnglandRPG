"""Measures the lower face of fitted people.

python tools/people/lower.py FOLDER [FOLDER ...]

In millimetres: from the base of the nose to the line between the lips, from there to
under the chin, what one is of the other, how deep the hollow below the lower lip is,
and how far the edge of the jaw has risen at some breadths beside the middle. What
living women have stands in chins.py.
"""

import sys
from pathlib import Path

import chins
import heads

BESIDE = 15, 25, 35, 45


def measured(folder):
    body = heads.woman(folder)[1][0]
    m = chins.marks(body)
    nose, chin = m.base - m.mouth, m.mouth - m.lowest
    return nose, chin, chin / nose, m.deep, [chins.edge(body, x, m.hollow) - chins.edge(body, 0, m.hollow) for x in BESIDE]


def main(*folders):
    print(f"{'':26s} nose-lips  lips-chin   1 to   hollow   the edge has risen at {BESIDE} mm")
    for folder in folders:
        a, b, c, d, e = measured(folder)
        print(f"{'/'.join(Path(folder).parts[-2:]):26s} {a:9.1f} {b:10.1f} {c:6.2f} {d:8.1f}    " + " ".join(f"{k:5.0f}" for k in e))


if __name__ == "__main__":
    main(*sys.argv[1:])
