"""Looks for the piece of the moving sky that is most like the photograph: broken
cloud on both sides of the sun and none before it, for as long as possible.
    python -X utf8 tools/bluff/clouds.py [PICTURE]
It works out the clouds as shaders/cloud_noise.comp and cloud_layer.glsl do."""
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
import view  # noqa: E402

DEV = 'cuda' if torch.cuda.is_available() else 'cpu'
BASE, DEPTH, THICK, SIDE = .94, .68, 38., 128


def scatter(p, n):
    a = (((p+n) % n)*1664525+1013904223) & 0xffffffff
    x, y, z = a.unbind(-1)
    for last in (False, True):
        if last:
            x, y, z = (v ^ (v >> 16) for v in (x, y, z))
        x = (x+y*z) & 0xffffffff
        y = (y+z*x) & 0xffffffff
        z = (z+x*y) & 0xffffffff
    return torch.stack([x >> 8, y >> 8, z >> 8], -1).float()/16777216.


def volume():
    g = (torch.arange(SIDE, device=DEV)+.5)/SIDE
    p = torch.stack(torch.meshgrid(g, g, g, indexing='ij')[::-1], -1)          # z, y, x

    def cells(n):
        q = p*n
        i, f = q.floor().long(), q-q.floor()
        near = torch.ones(p.shape[:-1], device=DEV)
        for z in (-1, 0, 1):
            for y in (-1, 0, 1):
                for x in (-1, 0, 1):
                    o = torch.tensor([x, y, z], device=DEV)
                    v = o+scatter(i+o, n)*.94+.03-f
                    near = torch.minimum(near, (v*v).sum(-1))
        return 1.-near.sqrt()

    def smooth(n):
        q = p*n
        i, f = q.floor().long(), q-q.floor()
        f = f*f*f*(f*(f*6.-15.)+10.)
        out = 0.
        for c in range(8):
            o = torch.tensor([c & 1, c >> 1 & 1, c >> 2], device=DEV)
            out = out+scatter(i+o, n)[..., 0]*torch.where(o.bool(), f, 1.-f).prod(-1)
        return out
    a, b, c, d = cells(4), cells(8), cells(16), cells(32)
    w = .52*smooth(4)+.26*smooth(8)+.14*smooth(16)+.08*smooth(32)
    v = torch.stack([.59*a+.255*b+.112*c+.043*d, .55*b+.29*c+.16*d, c*.61+d*.39, w])
    v = (v.clamp(0., 1.)*255.).round()/255.
    v = torch.cat([v[:, -1:], v, v[:, :1]], 1)                                  # it repeats
    v = torch.cat([v[:, :, -1:], v, v[:, :, :1]], 2)
    return torch.cat([v[..., -1:], v, v[..., :1]], 3)[None]


VOLUME = volume()


def vapour(p):
    s = p.shape[:-1]
    q = ((p-p.floor())*SIDE+1.)/(SIDE+2.)*2.-1.
    out = torch.nn.functional.grid_sample(VOLUME, q.reshape(1, 1, 1, -1, 3), align_corners=False)
    return out.reshape(4, *s).movedim(0, -1)


def step(a, b, x):
    t = ((x-a)/(b-a)).clamp(0., 1.)
    return t*t*(3.-2.*t)


def density(p):
    h = (p[..., 2]-BASE)/DEPTH
    r = p[..., :2]+torch.tensor([-.13, .034], device=DEV)*h[..., None]
    s = vapour(torch.cat([r*.054, torch.full_like(h[..., None], .421)], -1))
    w = (.122+.79*s[..., 3]+.35*(s[..., 0]-.44)).clamp(0., 1.)
    top = .42+.92*(w-.35)
    uv = torch.cat([r*.315, h[..., None]*.177], -1)
    b = vapour(uv)
    foot = .046+.084*(b[..., 1]-.5)+.069*(b[..., 3]-.5)
    cap = step(foot, foot+.065, h)*(1.-step(top-.22, top+.32, h))
    field = .47*b[..., 0]+.53*b[..., 3]+.80*(w-.48)-.534-.34*(1.-cap)+.27*(b[..., 1]-.46)
    c = vapour(uv*4.13+torch.tensor([.49, .17, 0.], device=DEV)+b[..., [2, 1, 0]]*.089)
    field = field+((c[..., :3]-.46)*torch.tensor([.187, .112, .040], device=DEV)).sum(-1)
    return torch.where((h > 0.) & (h < 1.), cap*step(.005, .181, field), 0.)


def through(o, d, steps=26):
    """How much light comes through the clouds along directions d from o, km."""
    near = (BASE-o[..., 2])/d[..., 2]
    ds = DEPTH/d[..., 2]/steps
    tau = 0.
    for k in range(steps):
        tau = tau+density(o+d*(near+(k+.5)*ds)[..., None])
    return torch.exp(-THICK*tau*ds)


def eye(stands, seconds=0.):
    o = torch.as_tensor(np.asarray(stands, float)*.001, device=DEV, dtype=torch.float32)
    o = o+torch.tensor([12.47-.0085*seconds, 7.36-.0028*seconds], device=DEV, dtype=torch.float32)
    return torch.cat([o, torch.full_like(o[..., :1], .0016)], -1)


def main():
    # A piece of the sky 13 km wide, as far east and north as the numbers say.
    side = np.arange(-6400., 6400., 80.)
    spots = np.stack(np.meshgrid(side, side, indexing='ij'), -1).reshape(-1, 2)+[float(v) for v in sys.argv[2:4] or (0, 0)]
    sun = torch.tensor(view.SUN, device=DEV, dtype=torch.float32)
    clear = torch.stack([through(eye(spots, t), sun.expand(len(spots), 3)) for t in np.arange(0., 901., 20.)], 1)
    print('the sun is out on', round(float((clear[:, 0] > .8).float().mean()), 3), 'of the places')
    # How much cloud the photograph shows where, by eye: column, row, share.
    seen = np.array([(60, 60, .1), (200, 60, .1), (420, 60, .05), (560, 100, .0), (700, 60, .1), (900, 60, .6), (1100, 70, .5), (1250, 60, .0), (1450, 60, .0),
                     (1700, 60, .0), (1950, 60, .0), (60, 250, .8), (200, 300, .9), (420, 250, .8), (560, 330, .7), (700, 250, .3), (820, 190, .5),
                     (1080, 280, .6), (1220, 180, .4), (1400, 250, .05), (1700, 250, .0), (1950, 250, .1), (60, 420, .3), (200, 470, .4), (430, 470, .5),
                     (600, 470, .5), (740, 420, .7), (950, 420, .7), (1100, 450, .9), (1250, 480, .7), (1450, 460, .2), (1700, 500, .4), (1950, 400, .4)])
    d = torch.tensor(view.rays(seen[:, 0], seen[:, 1]), device=DEV, dtype=torch.float32)
    d = d/d.norm(dim=1, keepdim=True)
    want = torch.tensor(seen[:, 2], device=DEV, dtype=torch.float32)
    o = eye(spots)
    cloud = torch.stack([1.-through(o, q.expand(len(spots), 3)) for q in d], 1)
    cx, cw = cloud-cloud.mean(1, keepdim=True), want-want.mean()
    like = (cx*cw).sum(1)/(cx.norm(dim=1)*cw.norm()+1e-6)
    score = 1.6*like-1.4*(cloud.mean(1)-want.mean()).abs()+1.2*clear[:, :6].amin(1)+.6*clear.mean(1)
    best = []
    for k in score.argsort(descending=True).tolist():
        if all(np.hypot(*(spots[k]-spots[q])) > 700. for q in best):
            best.append(k)
        if len(best) == 6:
            break
    for k in best:
        print('stands', spots[k].tolist(), 'like', round(float(like[k]), 2), 'cloud', round(float(cloud[k].mean()), 2),
              'sun out for', round(float(clear[k].mean())*100), 'of a hundred parts of a quarter of an hour')
    if len(sys.argv) > 1:
        from PIL import Image
        x, y = np.meshgrid(np.arange(0., 2000., 5.), np.arange(0., 660., 5.))
        q = torch.tensor(view.rays(x, y), device=DEV, dtype=torch.float32).reshape(-1, 3)
        q = q/q.norm(dim=1, keepdim=True)
        q[:, 2] = q[:, 2].clamp(min=.02)
        rows = [255.*(1.-through(eye(spots[k]).expand(len(q), 3), q, 40)).reshape(x.shape).cpu().numpy() for k in best]
        Image.fromarray(np.vstack([np.hstack(rows[:3]), np.hstack(rows[3:])]).astype('u1')).save(sys.argv[1])


if __name__ == '__main__':
    main()
