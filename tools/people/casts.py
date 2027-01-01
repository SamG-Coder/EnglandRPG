"""The heads of the women: shares of the shapes that MakeHuman has for adult
women, and how each of them is finished.

makehuman.py makes heads.npz from the shares, once. heads.py gives a fitted
woman one of these heads. `BETWEEN` holds more women who stand between two of
them. Whoever adds a woman here looks at all of them side by side: nobody may
seem to be the sister of another. There are no shapes of children here, and
nobody is younger than twenty.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Cast:
    #: 0 is 25 and 1 is 90 years, and a weight from -1 to 1.
    old: float = 0.0
    weight: float = 0.0
    #: Shares of single shapes.
    own: dict = field(default_factory=dict)
    #: How old her skin is, and how deep the lines are in it.
    years: float = 0.0
    lines: float = 0.0
    #: Linear colours of the irises and of the hair, or those of her body.
    iris: tuple = ()
    hair: tuple = ()
    #: The brows: how thick, how many millimetres higher, how much of their arch,
    #: how much colour there is below their hairs, their shade beside the hair of
    #: the head, and how many of the hairs are gone.
    wide: float = 1.0
    lift: float = 0.0
    arch: float = 1.0
    ink: float = 1.0
    shade: float = 0.62
    few: float = 0.0
    #: How old she looks, what is known of her skin (living.py), and how red her
    #: lips are beside those of the others.
    age: int = 30
    skin: dict = field(default_factory=dict)
    lips: float = 1.0
    #: Whose cheeks, hollows and corners of the mouth she has: a light man.
    form: str = ""
    #: By how much her jaw is narrower than the shares say.
    small: float = 0.03
    #: What is known of her lower face (`Wanted` in chins.py). The rest comes from her name.
    chin: dict = field(default_factory=dict)
    #: Shares of the traits of traits.py, for those who share a head with others.
    traits: dict = field(default_factory=dict)
    cheeks: float = 1.0
    #: How many millimetres lower the upper lids hang, how much further out each
    #: eye lies, and how many degrees its outer corner is turned up.
    heavy: float = 0.0
    apart: float = 0.0
    tilt: float = 0.0


CASTS = {
    # 21, a long oval face
    "maid": Cast(
        age=21, form="thin", old=0.03, weight=-0.15,
        own={
            "head/head-oval": 0.4, "head/head-scale-horiz-decr": 0.42, "head/head-fat-decr": 0.2,
            "chin/chin-width-decr": 0.35, "chin/chin-bones-decr": 0.55, "chin/chin-height-incr": 0.22,
            "chin/chin-prominent-incr": 0.1, "cheek/cheek-bones-incr": 0.35, "cheek/cheek-trans-up": 0.45,
            "cheek/cheek-inner-incr": 0.35, "eyebrows/eyebrows-trans-up": 0.45,
            "eyebrows/eyebrows-trans-backward": 0.6, "nose/nose-scale-depth-decr": 0.45,
            "nose/nose-scale-horiz-decr": 0.15, "nose/nose-scale-vert-decr": 0.15, "nose/nose-point-width-decr": 0.35,
            "nose/nose-point-up": 0.35, "nose/nose-hump-decr": 0.25, "nose/nose-base-up": 0.15,
            "mouth/mouth-upperlip-height-incr": 0.2, "mouth/mouth-lowerlip-volume-incr": 0.2,
            "mouth/mouth-angles-up": 0.35, "mouth/mouth-cupidsbow-incr": 0.2, "neck/neck-scale-horiz-decr": 0.25,
        },
        iris=(0.15, 0.225, 0.27),
    ),
    # 33, a fuller face, a long straight nose and a wide mouth
    "goodwife": Cast(
        age=33, small=0.07, form="fair", old=0.17, weight=0.42,
        own={
            "head/head-round": 0.25, "head/head-rectangular": 0.12, "head/head-scale-horiz-decr": 0.08,
            "chin/chin-width-decr": 0.22, "chin/chin-bones-decr": 0.55, "chin/chin-height-incr": 0.12,
            "cheek/cheek-bones-incr": 0.45, "cheek/cheek-trans-up": 0.45, "cheek/cheek-volume-incr": 0.3,
            "neck/neck-scale-horiz-decr": 0.2, "nose/nose-greek-incr": 0.45, "nose/nose-point-width-decr": 0.15,
            "nose/nose-scale-depth-decr": 0.28, "nose/nose-scale-horiz-decr": 0.09, "nose/nose-scale-vert-incr": 0.61,
            "nose/nose-trans-forward": 0.05, "mouth/mouth-angles-up": 0.48, "mouth/mouth-cupidsbow-decr": 0.4,
            "mouth/mouth-lowerlip-volume-incr": 0.51, "mouth/mouth-scale-horiz-incr": 0.9,
            "mouth/mouth-trans-forward": 0.23, "mouth/mouth-trans-down": 0.48,
            "mouth/mouth-upperlip-height-decr": 0.11, "eyebrows/eyebrows-trans-backward": 0.57,
            "eyebrows/eyebrows-trans-forward": 0.17, "eyebrows/eyebrows-trans-up": 0.4,
        },
        years=0.22, lines=0.12, iris=(0.15, 0.105, 0.05), hair=(0.12, 0.062, 0.034), wide=0.85, lift=0.2, arch=0.7,
        cheeks=1.2, heavy=0.3, apart=-1.2, tilt=-0.8,
    ),
    # 26, high cheekbones over a narrow chin
    "ellen": Cast(
        age=26, form="tall", old=0.1, weight=-0.02,
        own={
            "head/head-diamond": 0.55, "head/head-scale-horiz-decr": 0.02, "chin/chin-width-decr": 0.6,
            "chin/chin-bones-decr": 0.55, "chin/chin-height-incr": 0.3, "chin/chin-prominent-incr": 0.2,
            "chin/chin-triangle": 0.25, "cheek/cheek-bones-incr": 0.8, "cheek/cheek-trans-up": 0.55,
            "eyebrows/eyebrows-trans-up": 0.55, "eyebrows/eyebrows-angle-up": 0.3,
            "eyebrows/eyebrows-trans-backward": 0.6, "nose/nose-scale-vert-incr": 0.1,
            "nose/nose-scale-depth-decr": 0.4, "nose/nose-curve-concave": 0.25, "nose/nose-scale-horiz-incr": 0.12,
            "nose/nose-point-width-incr": 0.1, "nose/nose-point-up": 0.2, "mouth/mouth-scale-vert-incr": 0.45,
            "mouth/mouth-scale-horiz-incr": 0.1, "mouth/mouth-upperlip-volume-incr": 0.35,
            "mouth/mouth-cupidsbow-incr": 0.3, "mouth/mouth-angles-up": 0.4, "neck/neck-scale-horiz-decr": 0.35,
        },
        years=0.08, iris=(0.13, 0.2, 0.15), hair=(0.3, 0.12, 0.045), wide=0.95, lift=0.3, arch=1.15, cheeks=1.1,
    ),
    # 47, a broad face with a short broad nose and thin lips
    "innkeeper": Cast(
        age=47, small=0.08, form="stout", old=0.55, weight=0.85,
        own={
            "head/head-square": 0.25, "head/head-round": 0.45, "head/head-fat-incr": 0.2, "chin/chin-width-incr": 0.1,
            "chin/chin-bones-decr": 0.45, "chin/chin-height-decr": 0.25, "chin/chin-jaw-drop-incr": 0.35,
            "cheek/cheek-volume-incr": 0.6, "cheek/cheek-trans-down": 0.1, "neck/neck-double-incr": 0.65,
            "nose/nose-flaring-incr": 0.2, "nose/nose-point-width-incr": 0.6, "nose/nose-scale-depth-decr": 0.14,
            "nose/nose-scale-depth-incr": 0.1, "nose/nose-scale-horiz-incr": 0.61, "nose/nose-scale-vert-decr": 0.55,
            "nose/nose-trans-forward": 0.09, "nose/nose-volume-incr": 0.51, "mouth/mouth-angles-up": 0.56,
            "mouth/mouth-scale-horiz-incr": 0.62, "mouth/mouth-scale-vert-decr": 0.23,
            "mouth/mouth-trans-forward": 0.05, "mouth/mouth-trans-up": 0.31, "mouth/mouth-upperlip-height-decr": 0.5,
            "mouth/mouth-upperlip-width-incr": 0.05, "mouth/mouth-laugh-lines-out": 0.2,
            "eyebrows/eyebrows-trans-backward": 0.28, "eyebrows/eyebrows-trans-forward": 0.11,
            "eyebrows/eyebrows-trans-up": 0.35,
        },
        years=0.7, lines=0.55, iris=(0.14, 0.19, 0.15), hair=(0.235, 0.15, 0.085), wide=0.72, lift=0.3, arch=0.8,
        ink=0.7, shade=0.75, few=0.15, cheeks=1.6, heavy=0.8, apart=0.9, tilt=-1.5,
    ),
    # 64, thin, with a long nose that points down
    "widow": Cast(
        age=64, form="ancient", old=0.88, weight=-0.45,
        own={
            "head/head-oval": 0.45, "head/head-scale-horiz-decr": 0.35, "chin/chin-width-decr": 0.45,
            "chin/chin-bones-decr": 0.55, "chin/chin-prominent-incr": 0.15, "chin/chin-jaw-drop-incr": 0.4,
            "cheek/cheek-volume-decr": 0.35, "cheek/cheek-bones-incr": 0.55, "cheek/cheek-trans-up": 0.15,
            "neck/neck-scale-horiz-decr": 0.4, "nose/nose-hump-incr": 0.61, "nose/nose-point-down": 0.6,
            "nose/nose-scale-depth-decr": 0.22, "nose/nose-scale-horiz-decr": 0.3, "nose/nose-scale-vert-incr": 0.5,
            "mouth/mouth-angles-down": 0.15, "mouth/mouth-angles-up": 0.28, "mouth/mouth-lowerlip-height-decr": 0.25,
            "mouth/mouth-lowerlip-volume-decr": 0.35, "mouth/mouth-scale-horiz-decr": 0.11,
            "mouth/mouth-scale-horiz-incr": 0.6, "mouth/mouth-trans-backward": 0.53,
            "mouth/mouth-upperlip-height-decr": 0.5, "eyebrows/eyebrows-angle-down": 0.27,
            "eyebrows/eyebrows-trans-backward": 0.46, "eyebrows/eyebrows-trans-up": 0.25,
        },
        years=1.0, lines=0.95, iris=(0.17, 0.21, 0.23), hair=(0.44, 0.41, 0.355), wide=0.7, lift=-1.2, arch=0.6,
        ink=0.08, shade=0.95, few=0.5, cheeks=0.6, heavy=1.5, apart=-1.3, tilt=-2.5,
    ),
    # 23, a round face, wide eyes and a short nose that turns up
    "dairymaid": Cast(
        age=23, form="short", old=0.03, weight=0.2,
        own={
            "head/head-round": 0.45, "chin/chin-bones-decr": 0.45, "chin/chin-width-decr": 0.15,
            "chin/chin-height-decr": 0.1, "cheek/cheek-volume-incr": 0.4, "cheek/cheek-bones-incr": 0.3,
            "cheek/cheek-trans-up": 0.35, "neck/neck-scale-horiz-decr": 0.2, "nose/nose-curve-concave": 0.5,
            "nose/nose-hump-decr": 0.25, "nose/nose-point-up": 0.6, "nose/nose-scale-depth-decr": 0.48,
            "nose/nose-scale-horiz-incr": 0.1, "nose/nose-scale-vert-decr": 0.58, "nose/nose-trans-up": 0.07,
            "mouth/mouth-angles-up": 0.51, "mouth/mouth-cupidsbow-incr": 0.36,
            "mouth/mouth-lowerlip-volume-incr": 0.51, "mouth/mouth-scale-horiz-decr": 0.12,
            "mouth/mouth-trans-forward": 0.26, "mouth/mouth-trans-up": 0.41, "mouth/mouth-upperlip-volume-incr": 0.5,
            "eyebrows/eyebrows-angle-down": 0.12, "eyebrows/eyebrows-trans-backward": 0.6,
            "eyebrows/eyebrows-trans-up": 0.45,
        },
        iris=(0.14, 0.18, 0.17), hair=(0.384, 0.221, 0.088), wide=0.9, arch=0.9, shade=0.7, cheeks=1.35, apart=1.3,
        tilt=2.0,
    ),
    # 36, a long face with a narrow nose that has a small hump
    "wife": Cast(
        age=36, form="lean", old=0.22, weight=-0.05,
        own={
            "head/head-rectangular": 0.35, "head/head-oval": 0.35, "head/head-scale-horiz-decr": 0.25,
            "chin/chin-width-decr": 0.3, "chin/chin-bones-decr": 0.45, "chin/chin-height-incr": 0.35,
            "cheek/cheek-bones-incr": 0.55, "cheek/cheek-volume-decr": 0.2, "cheek/cheek-trans-up": 0.3,
            "neck/neck-scale-horiz-decr": 0.35, "nose/nose-base-down": 0.07, "nose/nose-hump-incr": 0.4,
            "nose/nose-point-width-decr": 0.35, "nose/nose-scale-depth-decr": 0.06,
            "nose/nose-scale-depth-incr": 0.15, "nose/nose-scale-horiz-decr": 0.46, "nose/nose-scale-vert-incr": 0.45,
            "nose/nose-trans-down": 0.09, "nose/nose-trans-forward": 0.11, "mouth/mouth-angles-up": 0.45,
            "mouth/mouth-lowerlip-volume-incr": 0.19, "mouth/mouth-scale-horiz-incr": 0.61,
            "mouth/mouth-scale-vert-decr": 0.07, "mouth/mouth-trans-backward": 0.18, "mouth/mouth-trans-up": 0.09,
            "mouth/mouth-upperlip-height-decr": 0.4, "mouth/mouth-upperlip-width-incr": 0.05,
            "eyebrows/eyebrows-angle-down": 0.09, "eyebrows/eyebrows-trans-backward": 0.5,
            "eyebrows/eyebrows-trans-forward": 0.25, "eyebrows/eyebrows-trans-up": 0.41,
        },
        years=0.3, lines=0.18, iris=(0.11, 0.095, 0.045), hair=(0.15, 0.07, 0.036), wide=0.85, lift=0.1, arch=0.9,
        cheeks=0.9, heavy=0.2, apart=-0.6, tilt=1.2,
    ),
    # 30, high cheekbones over a small chin, a fine nose
    "lady": Cast(
        age=30, form="thin", old=0.06, weight=-0.25,
        own={
            "head/head-oval": 0.45, "head/head-invertedtriangular": 0.35, "head/head-scale-horiz-decr": 0.2,
            "chin/chin-triangle": 0.3, "chin/chin-width-decr": 0.5, "chin/chin-bones-decr": 0.5,
            "cheek/cheek-bones-incr": 0.75, "cheek/cheek-trans-up": 0.55, "neck/neck-scale-horiz-decr": 0.45,
            "nose/nose-greek-incr": 0.4, "nose/nose-hump-decr": 0.2, "nose/nose-point-up": 0.15,
            "nose/nose-point-width-decr": 0.5, "nose/nose-scale-depth-decr": 0.41, "nose/nose-scale-horiz-decr": 0.54,
            "nose/nose-scale-vert-incr": 0.37, "nose/nose-trans-backward": 0.09, "mouth/mouth-angles-down": 0.09,
            "mouth/mouth-angles-up": 0.29, "mouth/mouth-cupidsbow-incr": 0.59,
            "mouth/mouth-lowerlip-volume-incr": 0.5, "mouth/mouth-scale-horiz-incr": 0.25,
            "mouth/mouth-trans-backward": 0.15, "mouth/mouth-trans-down": 0.56,
            "mouth/mouth-upperlip-volume-incr": 0.25, "eyebrows/eyebrows-angle-up": 0.17,
            "eyebrows/eyebrows-trans-backward": 0.65, "eyebrows/eyebrows-trans-up": 0.64,
        },
        years=0.05, iris=(0.17, 0.24, 0.29), hair=(0.33, 0.2, 0.095), wide=0.75, lift=0.6, arch=1.2, shade=0.75,
        cheeks=0.8, apart=0.2, tilt=2.6,
    ),
    # 50, a strong square face with a broad nose
    "matron": Cast(
        age=50, small=0.05, form="merchant", old=0.58, weight=0.4,
        own={
            "head/head-square": 0.5, "head/head-rectangular": 0.2, "chin/chin-bones-decr": 0.25,
            "chin/chin-prominent-incr": 0.25, "chin/chin-width-incr": 0.1, "chin/chin-jaw-drop-incr": 0.2,
            "cheek/cheek-bones-incr": 0.45, "cheek/cheek-volume-incr": 0.15, "neck/neck-double-incr": 0.25,
            "nose/nose-hump-incr": 0.5, "nose/nose-point-width-incr": 0.25, "nose/nose-scale-depth-decr": 0.13,
            "nose/nose-scale-depth-incr": 0.41, "nose/nose-scale-horiz-incr": 0.6, "nose/nose-scale-vert-incr": 0.5,
            "mouth/mouth-angles-up": 0.36, "mouth/mouth-lowerlip-volume-incr": 0.1,
            "mouth/mouth-scale-horiz-incr": 0.9, "mouth/mouth-trans-backward": 0.05, "mouth/mouth-trans-down": 0.29,
            "mouth/mouth-trans-up": 0.03, "mouth/mouth-upperlip-height-decr": 0.35,
            "eyebrows/eyebrows-trans-backward": 0.35, "eyebrows/eyebrows-trans-up": 0.24,
        },
        years=0.75, lines=0.6, iris=(0.085, 0.06, 0.032), hair=(0.19, 0.15, 0.11), wide=0.85, lift=-0.2, arch=0.6,
        ink=0.6, shade=0.75, few=0.1, cheeks=1.4, heavy=0.8, apart=0.9, tilt=-1.8,
    ),
    # 56, a round face with a small nose and a full chin
    "poulterer": Cast(
        age=56, small=0.05, form="stout", old=0.7, weight=0.55,
        own={
            "head/head-round": 0.6, "head/head-fat-incr": 0.15, "chin/chin-bones-decr": 0.45,
            "chin/chin-height-decr": 0.25, "chin/chin-jaw-drop-incr": 0.3, "cheek/cheek-volume-incr": 0.45,
            "cheek/cheek-trans-down": 0.15, "cheek/cheek-bones-incr": 0.2, "neck/neck-double-incr": 0.5,
            "nose/nose-point-up": 0.6, "nose/nose-point-width-incr": 0.4, "nose/nose-scale-depth-decr": 0.52,
            "nose/nose-scale-vert-decr": 0.63, "nose/nose-trans-up": 0.06, "mouth/mouth-angles-up": 0.56,
            "mouth/mouth-scale-horiz-decr": 0.22, "mouth/mouth-trans-backward": 0.48, "mouth/mouth-trans-up": 0.56,
            "mouth/mouth-upperlip-height-decr": 0.29, "eyebrows/eyebrows-angle-down": 0.1,
            "eyebrows/eyebrows-trans-backward": 0.42, "eyebrows/eyebrows-trans-forward": 0.17,
            "eyebrows/eyebrows-trans-up": 0.38,
        },
        years=0.85, lines=0.7, iris=(0.15, 0.19, 0.22), hair=(0.4, 0.36, 0.3), wide=0.8, lift=0.0, arch=0.9,
        ink=0.25, shade=0.9, few=0.3, cheeks=1.5, heavy=1.0, apart=-0.3, tilt=0.8,
    ),
}


@dataclass(frozen=True)
class Mix:
    """A woman who has `share` of the shape of a and the rest of b, and is
    finished as `look` says."""

    a: str
    b: str
    share: float
    look: Cast


#: More women, each between two heads that lie far apart.
BETWEEN = {
    # The widow of the village has the head of that of York and is fifteen years younger.
    "margaret": Mix("widow", "widow", 1.0, Cast(
        age=49, form="lean", years=0.72, lines=0.55, iris=(0.17, 0.21, 0.23), hair=(0.38, 0.34, 0.28), wide=0.75, lift=-0.4,
        arch=0.7, ink=0.4, shade=0.85, few=0.25, cheeks=0.9, heavy=0.6,
    )),
    "baker": Mix("goodwife", "maid", 0.45, Cast(
        age=32, form="craftsman", years=0.2, lines=0.1, iris=(0.13, 0.17, 0.12), wide=0.85, lift=0.3, arch=0.9, cheeks=1.3,
        traits={"nose-long": -0.5, "bow": -0.5, "cheekbones": 0.4, "chin-long": -0.4, "mouth-wide": -0.4, "head": 0.3},
    )),
    "water-woman": Mix("dairymaid", "lady", 0.5, Cast(
        age=26, form="fair", iris=(0.130, 0.170, 0.150), hair=(0.170, 0.085, 0.040), wide=0.95, arch=0.9, cheeks=1.3, apart=0.9, tilt=1.0,
    )),
    "lass": Mix("maid", "goodwife", 0.5, Cast(
        age=24, form="tall", years=0.05, iris=(0.120, 0.170, 0.190), hair=(0.300, 0.165, 0.070), wide=0.85, lift=0.4, arch=0.8, cheeks=1.1,
        apart=-0.5, tilt=1.6, shade=0.7,
    )),
    "merchant-wife": Mix("goodwife", "lady", 0.45, Cast(
        age=39, form="lean", years=0.35, lines=0.22, iris=(0.080, 0.055, 0.030), hair=(0.075, 0.042, 0.028), wide=0.9, arch=1.1,
        cheeks=0.8, heavy=0.5, apart=-0.3, tilt=0.6, shade=0.8,
    )),
    "goldsmith-wife": Mix("matron", "lady", 0.5, Cast(
        age=43, form="merchant", years=0.50, lines=0.35, iris=(0.130, 0.170, 0.200), hair=(0.210, 0.125, 0.065), wide=0.8, lift=0.3,
        cheeks=0.8, heavy=0.6, apart=0.6, tilt=0.3, ink=0.8, shade=0.75,
    )),
    "alewife": Mix("poulterer", "wife", 0.5, Cast(
        age=46, small=0.05, form="poor", years=0.65, lines=0.62, iris=(0.120, 0.090, 0.045), hair=(0.200, 0.095, 0.045), wide=0.85, lift=0.0, arch=0.8,
        cheeks=1.6, heavy=0.7, apart=-0.9, tilt=-0.6, ink=0.7, few=0.10,
    )),
    "herb-seller": Mix("widow", "poulterer", 0.5, Cast(
        age=61, form="old", years=0.95, lines=0.90, iris=(0.120, 0.150, 0.110), hair=(0.360, 0.330, 0.290), wide=0.8, lift=-1.0, arch=0.7,
        cheeks=1.2, heavy=1.4, apart=-1.0, tilt=-1.2, ink=0.15, shade=0.9, few=0.35,
    )),
    "old-widow": Mix("widow", "matron", 0.4, Cast(
        age=70, form="ancient", years=1.0, lines=1.0, iris=(0.150, 0.200, 0.240), hair=(0.500, 0.460, 0.385), wide=0.7, lift=-1.4, arch=0.6,
        cheeks=0.7, heavy=1.8, apart=0.3, tilt=-2.0, ink=0.06, shade=0.95, few=0.45,
    )),
}


def named(name):
    return BETWEEN[name].look if name in BETWEEN else CASTS[name]
