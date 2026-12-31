"""The leaf on which everything stands: one of a few skins that are folded and sewn into
a small book. On the left is the fold with its stitches, on the right and below one sees
the edges of the leaves that follow. The scribe has pricked the lines along both sides
and drawn them with a point of lead (docs/history/books-and-tallies.md)."""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

import skin
from pen import Sheet, drift

PLAN = json.loads((Path(__file__).resolve().parents[2]/'assets'/'book'/'plan.json').read_text(encoding='utf-8'))
FINE = 1.25                          # pixels for one step of the plan, which is one at 1440 lines
SEED = 4021


def edges(wide, high, seed):
    """How far each pixel lies from the edge of the leaf, which is cut on three sides."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:high, :wide].astype('f4')
    room = PLAN['room']*FINE

    def side(long, much=1.):
        at = np.arange(long)
        out = room+much*(5.*drift(rng, long, long/2.6)+1.1*drift(rng, long, 110.)+.4*drift(rng, long, 9.))
        for _ in range(3):
            out += (2.+4.*rng.random())*np.exp(-((at-long*rng.random())/(4.+9.*rng.random()))**2)
        return out.astype('f4')
    right, top, low = wide-1-x-side(high)[:, None], y-side(wide)[None], high-1-y-side(wide)[None]
    far = np.minimum(right, np.minimum(top, low))
    rough = 1.+.05*skin.noise((high, wide), 40., seed+1, 3)
    for a, b, r in ((right, top, 30.), (right, low, 62.)):
        r = r*rough
        far = np.where((a < r) & (b < r), np.minimum(far, r-np.hypot(np.minimum(a-r, 0.), np.minimum(b-r, 0.))), far)
    return far


def ruling(sheet):
    """Pricks, the lines of lead, and the two bands that part the page."""
    k, p, rng = FINE, PLAN, sheet.rng
    left, right, split = p['left'], p['right'], p['split']
    row, top = p['row'], p['rows']
    high = p['size'][1]
    thin = dict(ink='lead', wide=1.25, wobble=.35, press=(1., 1.), dark=.40, round_=False)
    lines = [top+row*i for i in range(p['count']+1)]
    for x in (left-14, left-7, right+7):
        sheet.stroke([(x*k, 26*k), (x*k, (high-30)*k)], **thin)
    for x in (split-6, split+6):
        sheet.stroke([(x*k, (p['band'][0]+20)*k), (x*k, (p['band'][1]-8)*k)], **thin)
    for y in lines:
        sheet.stroke([((left-24)*k, y*k), ((split+10)*k, y*k)], **thin)
    for y in lines:                                 # the pricks lie outside of all that
        for x in (left-34, right+26):
            sheet.dot((x+rng.normal()*.8)*k, (y+rng.normal()*.8)*k, 2.1, dark=.95)
    for y in p['band']:                             # as the frame of the maps has them
        a, b = (left-14)*k, (right+7)*k
        sheet.wash([(a, (y-5)*k), (b, (y-5)*k), (b, (y+5)*k), (a, (y+5)*k)], 'pink', .42, .7)
        for d in (-6, 6):
            sheet.stroke([(a, (y+d)*k), (b, (y+d)*k)], wide=1.7, wobble=.6, press=(1., 1.), round_=False)
        sheet.stroke([(a, (y+9.5)*k), (b, (y+9.5)*k)], wide=1.0, wobble=.6, press=(1., 1.), round_=False, dark=.75)


def leaf():
    wide, high = (int(round(v*FINE)) for v in PLAN['size'])
    sheet = Sheet(wide, high, SEED)
    ruling(sheet)
    far = edges(wide, high, SEED)
    fold = PLAN['fold']*FINE
    y, x = np.mgrid[:high, :wide].astype('f4')
    crease = ('y', int((PLAN['rows']+4*PLAN['row'])*FINE))
    page = .55*skin.finish(sheet, SEED, folds=(crease,), pad=(0, 0, 0, 0))[..., :3]+.45*skin.finish(sheet, SEED, pad=(0, 0, 0, 0))[..., :3]
    # it rises out of the fold and lies flat farther right
    bend = 1.-.34*np.exp(-((x-fold)/(30.*FINE))**2)-.10*np.exp(-(x-fold)/(95.*FINE))
    bend = np.where(x > fold, bend, 1.)
    page = page*bend[..., None]**np.array([1., 1.05, 1.16])
    # the leaf across the fold, of which one sees only the beginning
    over = np.clip(.60+.26*(fold-x)/fold+.05*skin.noise((high, wide), 60., SEED+9, 3), 0., 1.)
    page = np.where((x < fold)[..., None], page*over[..., None]**np.array([1., 1.06, 1.2]), page)
    page *= (1.-.55*np.exp(-((x-fold)/(1.5*FINE))**2))[..., None]
    cover = np.clip(far+.5, 0., 1.)
    left = x-PLAN['torn']*FINE-2.2*drift(np.random.default_rng(SEED+3), high, 60.)[:, None]
    cover = np.minimum(cover, np.clip(left+.5, 0., 1.))
    # three stitches of linen thread through the fold
    rng = np.random.default_rng(SEED+5)
    for at in (.17, .50, .83):
        a, b = (at-.055)*high, (at+.055)*high
        for off in (-1.7, 1.7):
            t = np.clip((y-a)/(b-a), 0., 1.)
            c = fold+off*FINE*np.sin(np.pi*t)+1.1*np.sin(9.*t+off)
            d = np.abs(x-c)
            on = np.clip(2.6*FINE-d+.5, 0., 1.)*((y > a) & (y < b))
            twist = .80+.20*np.sin((y+1.7*(x-c))/(1.55*FINE))
            tone = np.array([.90, .85, .72])*(twist*(1.-.42*(d/(2.8*FINE))**2))[..., None]
            shade = np.clip(1.-np.abs(x-c-3.4*FINE)/(5.*FINE), 0., 1.)*((y > a) & (y < b+3))*.45
            page = page*(1.-shade[..., None])
            page = page*(1.-on[..., None])+tone*on[..., None]
        for e in (a, b):                            # the holes through which it goes
            q = np.hypot(x-fold, (y-e)*.8)
            page *= (1.-.75*np.clip(1.6-q/(2.6*FINE), 0., 1.))[..., None]
    out = np.zeros((high, wide, 4), 'f4')
    # what follows below it, each a little farther out, and the shade of them all
    lower = []
    for i, (dx, dy) in enumerate(((13.5, 12.), (9., 7.5), (4.5, 4.))):
        # they turn about the fold a little, so that they come out below
        down = y/high
        k = edges(wide, high, SEED+40+i)+(dx*.35+(dy-dx*.35)*down)*FINE
        k = np.minimum(np.minimum(k, y-(PLAN['room']+5.-3.*i)*FINE), left)
        lower.append(np.clip(k+.5, 0., 1.))
    under = np.maximum.reduce([*lower, cover])
    m = int(40*FINE)
    dark = gaussian_filter(np.pad(under, m), 13.*FINE)
    dark = dark[m-int(6*FINE):m-int(6*FINE)+high, m-int(5*FINE):m-int(5*FINE)+wide]
    out[..., 3] = .62*dark
    tone = 1.+.05*skin.noise((high, wide), 30., SEED+60, 3)
    for i, c in enumerate(lower):
        shade = .70+.07*i+.05*skin.noise((high, wide), 260., SEED+70+i, 2)
        paint = np.clip(skin.BASE*(tone*shade)[..., None]*np.array([1., .97, .90]), 0., 1.)
        out[..., :3] = out[..., :3]*(1.-c[..., None])+paint*c[..., None]
        out[..., 3] = out[..., 3]*(1.-c)+c
        nxt = lower[i+1] if i+1 < len(lower) else cover
        s = np.clip(gaussian_filter(nxt, 2.6*FINE)*1.15-.08, 0., 1.)
        out[..., :3] *= (1.-.50*s*c)[..., None]
    out[..., :3] = out[..., :3]*(1.-cover[..., None])+page*cover[..., None]
    out[..., 3] = out[..., 3]*(1.-cover)+cover
    # colour without its share, as a PNG has it
    share = np.maximum(out[..., 3:], 1e-4)
    out[..., :3] = np.where(cover[..., None] > .999, out[..., :3], np.clip(out[..., :3]/share, 0., 1.))
    return np.clip(out, 0., 1.)
