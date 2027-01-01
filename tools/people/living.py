"""What makes the skin of one person: blotches, blood, freckles, moles and veins.

`Skin` says how much of each somebody has, `drawn` gives everybody a skin of
their own from a seed, their age and their work, and `laid` turns it into pigment
for each place of a head. All of it is a function of the place on the head in
millimetres, at the breadths that skin.py uses for the men. A face without this
is one even colour with rouge on it, and looks like that of a doll.

The pigments are those of grain.py: melanin, blood and a neutral shade, as
densities that are added to the tone of the skin.
"""

from dataclasses import dataclass, replace

import numpy as np
from grain import ASKEW, bell, noise, smooth, spots, strewn
from skin import masks


@dataclass(frozen=True)
class Skin:
    #: How uneven it is, from patches of a few centimetres down to a millimetre.
    uneven: float = 1.0
    #: Blood in cheeks, nose, chin and ears.
    red: float = 1.0
    #: Freckles, larger brown marks of the sun, and moles.
    freckles: float = 0.15
    marks: float = 0.0
    moles: float = 0.3
    #: Fine red threads beside the nose, and red spots that heal.
    threads: float = 0.3
    spots: float = 0.2
    #: The shade below the eyes, and brown of sun and wind on brow, nose and cheeks.
    tired: float = 0.5
    weather: float = 0.2


def drawn(seed, age, outside=0.3, **own):
    """The skin of somebody of this age who is outside for this share of the day.
    `own` holds what is known of them."""
    r = np.random.default_rng(seed)
    years = np.clip((age - 20) / 50, 0, 1)
    fresh = np.clip((34 - age) / 14, 0, 1)
    it = Skin(
        uneven=r.uniform(0.45, 0.62) + 0.20 * years + 0.15 * outside,
        red=r.uniform(0.8, 1.4) + 0.35 * outside,
        freckles=float(r.choice((0.0, 0.08, 0.25, 0.8), p=(0.35, 0.3, 0.22, 0.13))) * r.uniform(0.8, 1.2),
        marks=years * r.uniform(0.3, 1.0) * (0.5 + outside),
        moles=r.uniform(0.1, 0.9),
        threads=np.clip(0.1 + 0.6 * years + 0.5 * outside + r.uniform(-0.1, 0.3), 0, 1.2),
        spots=0.15 + 0.6 * fresh * r.uniform(0.2, 1.0),
        tired=r.uniform(0.35, 0.8) + 0.3 * years,
        weather=outside * r.uniform(0.7, 1.2),
    )
    return replace(it, **own)


def laid(p, row, column, blood, skin, seed):
    """Melanin, blood and shade beyond the tone for places p in millimetres at
    these rows and columns of the head (0 is the middle of the face). `blood` is
    that of the tone."""
    p, c = p.astype("f4"), column + 512.0
    k = {name: np.asarray(value, "f4") for name, value in masks(row, c).items()}
    side = np.abs(column)
    r = np.random.default_rng(seed + 5)
    bent, q = strewn(p, seed + 26), p @ ASKEW.T
    # Calm and lively places lie beside each other over a few centimetres.
    lively = 0.30 + 1.2 * smooth(-1.7, 1.7, noise(bent, 24, seed + 25))
    flush = 0.045 * noise(bent, 13, seed + 21) + 0.055 * lively * noise(bent, 4.6, seed + 22)
    flush += 0.070 * lively * noise(q, 1.9, seed + 23) + 0.055 * noise(q, 0.85, seed + 24)
    brown = 0.018 * noise(bent, 17, seed + 31) + 0.022 * lively * noise(bent, 5.2, seed + 32)
    brown += 0.026 * lively * noise(q, 2.1, seed + 33) + 0.024 * noise(q, 0.95, seed + 34)
    # Blood shows where skin is thin and stands out. The two cheeks are never
    # alike, and no flush has a round edge.
    one = np.where(column > 0, *r.uniform(0.75, 1.25, 2))
    broken = np.clip(0.85 + 0.45 * noise(bent, 15, seed + 27) + 0.25 * noise(bent, 6, seed + 28), 0.05, 1.9)
    chin = bell(side, 74) * bell(row - 232, 36)
    rosy = (0.80 * one * k["cheek"] + r.uniform(0.7, 1.2) * k["nose"] + 0.45 * chin + 0.8 * k["ear"] + 0.18 * k["brow"]) * broken
    lift = skin.uneven * flush * (1 + 0.9 * k["cheek"] + 0.9 * k["nose"] + 0.4 * k["brow"])
    h = blood * np.where(lift < 0, 0.18 * np.tanh(lift / 0.18), lift) + 0.115 * skin.red * rosy
    m = 0.9 * skin.uneven * brown * (1 + 0.6 * k["cheek"] + 0.6 * k["nose"] + 0.6 * k["brow"])
    # Beside the mouth and the wings of the nose it is paler, under the eyes darker.
    around = bell(side, 130) * bell(row - 309, 62) * (1 - bell(side, 100) * bell(row - 309, 34))
    h -= 0.055 * around
    m += 0.015 * around
    under = bell(side - 122, 62) * bell(row - 447, 22) + 0.8 * bell(side - 78, 24) * bell(row - 486, 40)
    above = bell(side - 140, 72) * bell(row - 540, 22)
    g = skin.tired * (0.085 * under + 0.03 * above)
    h += skin.tired * (0.075 * under + 0.05 * above)
    out = np.clip(k["brow"] + k["nose"] + 0.8 * k["cheek"], 0, 1)
    m += skin.weather * (0.07 * out + 0.02)
    h += skin.weather * 0.05 * out
    front = smooth(420, 330, side) * (1 - 0.7 * k["lid"]) * (1 - bell(side, 118) * bell(row - 309, 36))
    share = skin.freckles * (0.25 + 0.9 * k["cheek"] + 0.9 * k["nose"] + 0.5 * k["brow"]) * front
    m += 0.30 * spots(p, 3.1, seed + 51, 0.6 * share, (0.28, 0.75))
    m += 0.26 * spots(p, 5.5, seed + 52, 0.45 * share, (0.45, 1.2))
    m += 0.50 * spots(p, 26.0, seed + 53, 0.55 * skin.moles * front, (0.5, 1.2), edge=0.25)
    m += 0.16 * spots(p, 11.0, seed + 55, 0.45 * skin.marks * smooth(60, 200, side) * front, (1.0, 3.2), edge=0.5)
    h += 0.24 * spots(p, 17.0, seed + 56, 0.40 * skin.spots * front, (0.7, 2.2), edge=0.8)
    web = np.abs(noise(q, 3.4, seed + 61) + 0.55 * noise(q, 1.5, seed + 62))
    thread = np.exp(-np.square(web / 0.055)) * smooth(0.0, 1.0, noise(q, 7.5, seed + 63))
    h += 0.26 * skin.threads * thread * np.clip(0.9 * k["cheek"] + k["nose"], 0, 1)
    return m, h, g
