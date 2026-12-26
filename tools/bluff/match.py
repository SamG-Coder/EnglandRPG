"""Colour settings for DLSS 5, one set for each material, from a photograph.

    python -X utf8 tools/bluff/match.py PICTURE MAP PHOTO [OLD.args] > NEW.args

PICTURE is the engine's from the camera of the photograph, MAP the same with
--nr-view layers. Both sides are read in the same patches, so that sun and
shade fall on them alike. What comes out are the options --nr-colour. OLD.args
are those with which PICTURE was made: they are taken along and corrected."""
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion, minimum_filter
from scipy.optimize import least_squares

SIZE = (1000, 750)
# see shaders/nr_view.glsl
SHOWN = dict(other=(.52, .54, .57), sky=(.43, .77, 1.), soil=(.64, .38, .23), leaves=(.08, .50, .37), stone=(.51, .46, .67), bark=(1., .13, .53), water=(.5, .23, 1.))
# Patches in pixels of a photograph 2000 wide, what of the engine's picture
# counts there, and which quantiles are to agree.
PATCHES = dict(
    sky=([[(0, 0), (2000, 0), (2000, 560), (0, 560)]], ('sky',), (.1, .3, .5, .7, .9)),
    leaves=([[(0, 1040), (240, 1110), (660, 930), (820, 940), (560, 1140), (300, 1500), (0, 1500)], [(1330, 1010), (1560, 1100), (2000, 1230), (2000, 1500), (1250, 1500)]], ('leaves', 'soil', 'stone'), (.1, .3, .5, .7, .9)),
    stone=([[(930, 905), (1260, 905), (1230, 1100), (1080, 1490), (640, 1490), (880, 1100)]], ('stone', 'soil', 'leaves'), (.1, .3, .5, .7, .9)),
    bark=([[(268, 120), (365, 120), (360, 960), (275, 960)], [(1535, 250), (1600, 250), (1575, 950), (1525, 950)], [(1005, 420), (1035, 420), (1025, 860), (985, 860)]], ('bark',), (.2, .4, .6, .8)),
    water=([[(400, 735), (1480, 735), (1480, 860), (400, 860)]], ('water',), (.3, .5, .7, .9)),
    other=([[(690, 632), (1500, 632), (1500, 690), (690, 690)]], ('other',), (.3, .5, .7)))
# Twigs before the sky are thinner than a pixel. Whatever stands behind them has
# to be blended softly with their bark, or the picture is speckled there.
TOGETHER = dict(leaves=dict(leaves=1.), stone=dict(stone=1.), sky=dict(sky=1.), bark=dict(bark=1.), other=dict(other=1.), water=dict(water=1.))
# Less colour than this and every leaf looks like the next.
LEAST = np.array([-50., -50., -16., -50.])
LUMA = np.array([.2126, .7152, .0722])


def picture(path, how=Image.LANCZOS):
    return np.asarray(Image.open(path).convert('RGB').resize(SIZE, how), float)/255.


def inside(shapes):
    im = Image.new('L', SIZE)
    for s in shapes:
        ImageDraw.Draw(im).polygon([(x*SIZE[0]/2000., y*SIZE[1]/1500.) for x, y in s], fill=1)
    return np.asarray(im) > 0


def balance(rgb, trim):
    """As in shaders/nr_controls.glsl."""
    light, warm, rich, hard = trim
    y = (rgb@LUMA)[:, None]
    bias = .015*light+np.array([.005, .0003, -.010])*warm
    c = np.clip(rgb+rgb*(1.-rgb)*bias+(rgb-y)*.01*rich, 0., 1.)
    return c+c*(1.-c)*.04*((c@LUMA)[:, None]-.5)*hard


def features(rgb, at):
    """How light it is, and how warm and how green against its light."""
    y = rgb@LUMA
    return np.concatenate([1.5*np.quantile(y, at), np.quantile(rgb[:, 0]-rgb[:, 2], at), np.quantile(rgb[:, 1]-.5*(rgb[:, 0]+rgb[:, 2]), at)])


def main():
    ours, theirs = picture(sys.argv[1]), picture(sys.argv[3])
    codes = picture(sys.argv[2], Image.NEAREST)
    names = list(SHOWN)
    which = np.argmin([((codes-np.array(SHOWN[k]))**2).sum(-1) for k in names], 0)
    old = {}
    if len(sys.argv) > 4:
        for k, v in re.findall(r'--nr-colour (\w+)=([-\d,]+)', Path(sys.argv[4]).read_text(encoding='utf8')):
            old[k] = np.array([float(x) for x in v.split(',')])
    dark = minimum_filter(theirs@LUMA, 3)
    out, sides = {}, {}
    for name, (shapes, of, at) in PATCHES.items():
        patch = inside(shapes)
        mine = patch & np.isin(which, [names.index(k) for k in of])
        # Twigs stand before the sky, the ridge and the water in both.
        if name in ('sky', 'other'):
            mine &= binary_erosion(mine, iterations=1)
        yours = patch & (dark > dict(sky=.34, water=.25).get(name, -1.))
        a, b = ours[mine], theirs[yours]
        if min(len(a), len(b)) < 200:
            print(f'{name}: too little of it, {len(a)} and {len(b)}', file=sys.stderr)
            continue
        sides[name] = a, b, at
    for lead, share in TOGETHER.items():
        share = {k: w for k, w in share.items() if k in sides}
        had = old.get(lead, np.zeros(4))

        def off(t, names=share):
            return np.concatenate([names[k]*(features(balance(a, t), at)-features(b, at)) for k, (a, b, at) in sides.items() if k in names])
        fit = least_squares(lambda t: np.r_[off(t), .0006*(t+had)], np.zeros(4), bounds=(LEAST-.001-had, 50.001-had), diff_step=.02, x_scale=10.)
        for name in share:
            a, b, at = sides[name]
            out[name] = np.clip(np.round(had+fit.x), -50, 50).astype(int)
            error = [np.sqrt(np.mean((features(q, at)-features(b, at))**2)) for q in (a, balance(a, fit.x))]
            print(f'{name:7s} off {error[0]:.3f} -> {error[1]:.3f}  colour {(a.mean(0)*255).round()} -> {(balance(a, fit.x).mean(0)*255).round()} photo {(b.mean(0)*255).round()}  {out[name]}', file=sys.stderr)
    # Earth shows between the leaves and between the stones.
    if 'leaves' in out and 'stone' in out:
        out['soil'] = np.round(.5*(out['leaves']+out['stone'])).astype(int)
    print('--nr-layer sky=1,0,0,0 '+' '.join(f"--nr-colour {k}={','.join(str(v) for v in t)}" for k, t in out.items()))


main()
