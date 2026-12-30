"""What fifty years of rain, mud, moss and smoke do to pale stone."""
import numpy as np

import kit

MUD = np.array([.118, .079, .044])
STREAK = np.array([.125, .120, .104])
MOSS = np.array([.150, .160, .080])
SOOT = np.array([.042, .037, .031])
LICHEN = np.array([[.36, .37, .28], [.40, .33, .13], [.20, .205, .17]])


def smooth(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


def noise(p, size, seed=0):
    """Smooth noise from zero to one with bumps of about this size."""
    q = np.asarray(p, float)/size+1000.
    cell = np.floor(q).astype('i8')
    f = q-cell
    f = f*f*(3.-2.*f)
    out = np.zeros(len(q))
    # points on one level need only the corners of that level
    for c in range(8 if f[:, 2].any() else 4):
        step = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
        h = (cell+step)@np.array([374761393, 668265263, 2147483647])+seed*1274126177
        h = (h ^ (h >> 13))*1274126177 & 0xffffffff
        h = (h ^ (h >> 16)) & 0xffff
        out += np.prod(np.where(step, f, 1.-f), 1)*h/65535.
    return out


def soil(mesh, rng, low=0.):
    """What the street does to a timber house: mud thrown up against its foot,
    damp in the lowest wood, and rain that runs down where it is not sheltered."""
    v, _ = mesh.arrays()
    kinds = [kit.KIND[k] for k in ('timber', 'render', 'plaster', 'endgrain', 'limestone', 'lime_mortar')]
    ids = np.where(np.isin(v[:, 12].astype(int), kinds))[0]
    if not len(ids):
        return
    p, rgb = v[ids, :3].astype(float)+rng.uniform(0., 90., 3)*[1., 1., 0.], v[ids, 6:9].astype(float)
    high = p[:, 2]-low
    wood = np.isin(v[ids, 12].astype(int), [kit.KIND['timber'], kit.KIND['endgrain']])
    streak = noise(p*[1., 1., .07], .10, 81)*noise(p*[1., 1., .3], .9, 82)
    rgb *= (1.-np.where(wood, .30, .20)*smooth((streak-.22)/.3))[:, None]
    grey = noise(p, .8, 83)
    lean = rgb.mean(1, keepdims=True)*[1.02, 1., .95]
    rgb += (wood*.42*smooth(grey*1.6-.3))[:, None]*(lean-rgb)
    rise = noise(p*[1., 1., .3], .40, 84)*.65+noise(p*[1., 1., .5], .11, 85)*.35
    damp = np.exp(-np.maximum(high-.05, 0.)/.22)
    rgb *= (1.-damp*np.where(wood, .50, .22))[:, None]
    splash = smooth(1.3-high/(.20+.72*rise))
    drops = smooth((noise(p, .055, 86)-.55)/.14)*smooth(1.35-high/.85)
    # Mud dries pale at the top of a splash. The foot stays wet.
    dirt = MUD*(1.14-.67*damp[:, None])
    rgb += np.clip(.86*splash+.58*drops, 0., .93)[:, None]*(dirt-rgb)
    v[ids, 6:9] = np.clip(rgb, .004, .95)


def age(mesh, floor, years=1., soot=(), green=1.):
    """Colour the stones of a mesh that stands where it belongs. floor gives the
    height of the ground at a point. soot has places with their reach."""
    v, _ = mesh.arrays()
    if not len(v):
        return mesh
    ids = np.where(np.isin(v[:, 12].astype(int), kit.STONES))[0]
    p, n = v[ids, :3].astype(float), v[ids, 3:6].astype(float)
    rgb = v[ids, 6:9].astype(float)
    wall = np.clip(1.4-2.*abs(n[:, 2]), 0., 1.)
    broad, small = noise(p, 1.3, 1), noise(p, .27, 2)
    # the bloom of the fresh stone has gone, not everywhere alike
    rgb *= (1.-years*(.15*smooth(broad*1.5-.35)+.09*smooth(small*1.6-.5)))[:, None]
    rgb *= 1.+years*(broad-.5)[:, None]*np.array([.05, 0., -.07])
    # Rain runs down in narrow bands below every edge that throws it off.
    lines = noise(p*[1., 1., .05], .085, 3)*.6+noise(p*[1., 1., .04], .31, 4)*.55
    lines = smooth((lines-.47)/.36)
    reach = .5+2.1*noise(p*[1., 1., 0.], .55, 5)
    wet = np.zeros(len(p))
    order = np.argsort(p[:, 0])
    sorted_ = p[order, 0]
    for a, b, wide, strength in mesh.ledges:
        lo, hi = min(a[0], b[0])-wide-.3, max(a[0], b[0])+wide+.3
        some = order[np.searchsorted(sorted_, lo):np.searchsorted(sorted_, hi)]
        q = p[some]
        d = (b-a)[:2]
        t = np.clip((q[:, :2]-a[:2])@d/max(d@d, 1e-9), 0., 1.)
        below = a[2]+(b-a)[2]*t-q[:, 2]
        far = np.hypot(*(q[:, :2]-a[:2]-t[:, None]*d).T)
        on = (below > -.02) & (below < 4.5) & (far < wide+.3)
        some, below = some[on], below[on]
        # close under the edge it stays dry
        w = strength*np.exp(-below/reach[some])*(.35+.65*smooth(below/.22))
        wet[some] = np.maximum(wet[some], w)
    w = years*wall*np.clip(.95*wet*lines+.10*wet, 0., .66)
    rgb += w[:, None]*(STREAK-rgb)
    # near the ground
    high = p[:, 2]-floor(p[:, 0]+n[:, 0]*.3, p[:, 1]+n[:, 1]*.3)
    rise = noise(p*[1., 1., .3], .33, 6)*.7+noise(p*[1., 1., .5], .09, 7)*.3
    damp = np.exp(-np.maximum(high, 0.)/.55)*smooth(noise(p, .42, 8)*1.7-.35)*wall
    rgb += (years*green*.34*damp)[:, None]*(MOSS-rgb)
    splash = smooth(1.25-high/(.12+.70*rise))
    drops = smooth((noise(p, .07, 9)-.5)/.14)*smooth(1.3-high/.8)
    w = years*np.clip(.74*splash+.42*drops, 0., .86)
    rgb += w[:, None]*(MUD-rgb)
    # grey and yellow spots where the stone lies open to the sky
    top = smooth((n[:, 2]-.35)/.4)
    for k, tone in enumerate(LICHEN):
        spots = smooth((noise(p, (.075, .05, .11)[k], 10+k)-(.56, .72, .55)[k])/.1)
        rgb += (years*spots*(.42*top+.05*smooth(broad*2.-.9)))[:, None]*(tone-rgb)
    for at, far, strength in soot:
        d = np.linalg.norm((p-at)/far, axis=1)
        w = strength*np.exp(-d*d)*(.6+.8*small)
        rgb += np.clip(w, 0., .9)[:, None]*(SOOT-rgb)
    v[ids, 6:9] = np.clip(rgb, .004, .95)
    return mesh
