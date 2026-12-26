"""Colour settings for DLSS 5, one set for each material, from a photograph.

    python -X utf8 tools/photo/colours.py PICTURE MAP PHOTO PATCHES.json [OLD.args] > NEW.args

PICTURE is the engine's from the camera of the photograph, MAP the same with
--nr-view layers. PATCHES.json says where in the photograph a material is seen:

    {"wide": 2000, "patches": {
        "bark":  {"in": [[[268, 120], [365, 120], [360, 960], [275, 960]]]},
        "sky":   {"in": [[[0, 0], [2000, 0], [2000, 560], [0, 560]]], "lighter": 0.34},
        "stone": {"in": [[[930, 905], [1260, 905], [640, 1490]]], "of": ["stone", "soil"]}}}

The corners count in pixels of a photograph `wide` pixels wide. `of` names the
materials of the engine that count there, if not only this one. `lighter` leaves
out of the photograph what is darker, as twigs before the sky. Both sides are
read in the same patches, so that sun and shade fall on them alike.

What comes out are the options --nr-colour. OLD.args are those with which PICTURE
was made: they are taken along and corrected. Two or three rounds are enough."""
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion, minimum_filter
from scipy.optimize import least_squares

WIDE = 1000
# The palette of shaders/nr_view.glsl by the names of src/nvidia/layers.rs.
SHOWN = dict(other=(.52, .54, .57), sky=(.43, .77, 1.), soil=(.64, .38, .23), grass=(.59, .8, .22), leaves=(.08, .50, .37), wood=(.78, .47, .18), straw=(.99, .8, .28),
             plaster=(.97, .89, .72), stone=(.51, .46, .67), metal=(.38, .58, .76), cloth=(.78, .32, .52), ceramic=(.85, .31, .19), glass=(.11, .84, .92), light=(1., 1., 1.),
             bark=(1., .13, .53), water=(.5, .23, 1.), skin=(1., .64, .54), hair=(.37, .235, .18), eyes=(.14, .97, .61), linen=(.98, .81, .60), wool=(.53, .19, .43),
             leather=(.68, .34, .09), flesh=(.74, .05, .09))
AT = (.1, .3, .5, .7, .9)               # the quantiles that are to agree
# Less colour than this and every leaf looks like the next.
LEAST = np.array([-50., -50., -16., -50.])
LUMA = np.array([.2126, .7152, .0722])


def picture(path, size, how=Image.LANCZOS):
    return np.asarray(Image.open(path).convert('RGB').resize(size, how), float)/255.


def inside(shapes, size, scale):
    im = Image.new('L', size)
    for s in shapes:
        ImageDraw.Draw(im).polygon([(x*scale, y*scale) for x, y in s], fill=1)
    return np.asarray(im) > 0


def balance(rgb, trim):
    """As in shaders/nr_controls.glsl."""
    light, warm, rich, hard = trim
    y = (rgb@LUMA)[:, None]
    bias = .015*light+np.array([.005, .0003, -.010])*warm
    c = np.clip(rgb+rgb*(1.-rgb)*bias+(rgb-y)*.01*rich, 0., 1.)
    return c+c*(1.-c)*.04*((c@LUMA)[:, None]-.5)*hard


def features(rgb):
    """How light it is, and how warm and how green against its light."""
    y = rgb@LUMA
    return np.concatenate([1.5*np.quantile(y, AT), np.quantile(rgb[:, 0]-rgb[:, 2], AT), np.quantile(rgb[:, 1]-.5*(rgb[:, 0]+rgb[:, 2]), AT)])


def fitted(a, b, had):
    """The trim that makes `a`, seen with the trim `had`, most like `b`."""
    want = features(b)
    off = lambda t: np.r_[features(balance(a, t))-want, .0006*(t+had)]  # noqa: E731
    fit = least_squares(off, np.zeros(4), bounds=(LEAST-.001-had, 50.001-had), diff_step=.02, x_scale=10.)
    return fit.x, [float(np.sqrt(np.mean((features(q)-want)**2))) for q in (a, balance(a, fit.x))]


def settings(path):
    text = Path(path).read_text(encoding='utf8')
    old = {k: np.array([float(x) for x in (v.split(',')+['0'])[:4]]) for k, v in re.findall(r'--nr-colour (\w+)=([-\d.,]+)', text)}
    # Whatever else stands there goes along unchanged.
    return old, re.sub(r'\s*--nr-colour \w+=[-\d.,]+', '', text).strip()


def main():
    if len(sys.argv) not in (5, 6):
        sys.exit(__doc__)
    asked = json.loads(Path(sys.argv[4]).read_text(encoding='utf8'))
    w, h = Image.open(sys.argv[3]).size
    size = WIDE, round(WIDE*h/w)
    ours, theirs = picture(sys.argv[1], size), picture(sys.argv[3], size)
    codes = picture(sys.argv[2], size, Image.NEAREST)
    names = list(SHOWN)
    which = np.argmin([((codes-np.array(SHOWN[k]))**2).sum(-1) for k in names], 0)
    old, rest = settings(sys.argv[5]) if len(sys.argv) > 5 else ({}, '')
    dark = minimum_filter(theirs@LUMA, 3)
    out = dict(old)
    for name, patch in asked['patches'].items():
        of = patch.get('of', [name])
        unknown = {name, *of}-set(names)
        if unknown:
            sys.exit(f'no such material: {", ".join(sorted(unknown))}')
        here = inside(patch['in'], size, WIDE/asked['wide'])
        mine = here & np.isin(which, [names.index(k) for k in of])
        if 'lighter' in patch:
            mine &= binary_erosion(mine)
        a, b = ours[mine], theirs[here & (dark > patch.get('lighter', -1.))]
        if min(len(a), len(b)) < 200:
            print(f'{name}: too little of it, {len(a)} and {len(b)}', file=sys.stderr)
            continue
        had = old.get(name, np.zeros(4))
        more, error = fitted(a, b, had)
        out[name] = np.clip(np.round(had+more), -50, 50)
        print(f'{name:7s} off {error[0]:.3f} -> {error[1]:.3f}  colour {(a.mean(0)*255).round()} -> {(balance(a, more).mean(0)*255).round()} photo {(b.mean(0)*255).round()}  {out[name].astype(int)}', file=sys.stderr)
    print(' '.join([rest]*bool(rest)+[f"--nr-colour {k}={','.join(f'{v:g}' for v in t)}" for k, t in out.items()]))


if __name__ == '__main__':
    main()
