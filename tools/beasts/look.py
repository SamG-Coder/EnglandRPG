"""Grey pictures straight from a distance field, for judging a shape in seconds."""
import numpy as np
import torch
from PIL import Image

from field import read


class Sampler:
    def __init__(self, field):
        self.axes = field.axes
        self.eyes = getattr(field, "eyes", [])
        self.value = field.value[None, None]
        self.low = [float(a[0]) for a in field.axes]
        self.high = [float(a[-1]) for a in field.axes]
        self.even = []
        for a in field.axes:
            n = 16384
            line = torch.linspace(float(a[0]), float(a[-1]), n)
            i = torch.searchsorted(a, line).clamp(1, len(a) - 1)
            place = i - 1 + (line - a[i - 1]) / (a[i] - a[i - 1])
            self.even.append(place / (len(a) - 1) * 2 - 1)

    def __call__(self, p):
        q = []
        out = torch.zeros(len(p))
        for i in range(3):
            v = p[:, i].abs() if i == 0 else p[:, i]
            c = v.clamp(self.low[i], self.high[i])
            out += (v - c) ** 2
            n = len(self.even[i])
            s = (c - self.low[i]) / (self.high[i] - self.low[i]) * (n - 1)
            j = s.long().clamp(0, n - 2)
            q.append(self.even[i][j] * (1 - (s - j)) + self.even[i][j + 1] * (s - j))
        grid = torch.stack([q[2], q[1], q[0]], -1)[None, None, None]
        d = torch.nn.functional.grid_sample(self.value, grid, mode="bilinear", padding_mode="border",
                                            align_corners=True)[0, 0, 0, 0]
        return d + out.sqrt()

    def normal(self, p, h=0.0015):
        n = torch.zeros_like(p)
        for i in range(3):
            e = torch.zeros(3)
            e[i] = h
            n[:, i] = self(p + e) - self(p - e)
        return n / n.norm(dim=1, keepdim=True).clamp_min(1e-9)


def camera(eye, to, fov, size):
    eye, to = np.asarray(eye, float), np.asarray(to, float)
    f = to - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    w, h = size
    s = np.tan(np.radians(fov) / 2)
    px = (np.arange(w) + 0.5 - w / 2) / (h / 2) * s
    py = -(np.arange(h) + 0.5 - h / 2) / (h / 2) * s
    d = f[None, None] + px[None, :, None] * r + py[:, None, None] * u
    d /= np.linalg.norm(d, axis=2, keepdims=True)
    return torch.tensor(eye, dtype=torch.float32), torch.tensor(d.reshape(-1, 3), dtype=torch.float32)


def march(field, start, way, far, near=0.0, steps=220, least=0.0012, most=0.03):
    """Where each ray first meets the body, or nothing."""
    s = torch.full([len(way)], near) if not torch.is_tensor(near) else near.clone()
    live = torch.arange(len(way))
    hit = torch.full([len(way)], float("inf"))
    for _ in range(steps):
        if not len(live):
            break
        p = start[live] + way[live] * s[live, None]
        d = field(p)
        done = d < 0.0006
        hit[live[done]] = s[live[done]]
        go = ~done
        live, d = live[go], d[go]
        s[live] += (d * 0.8).clamp(least, most)
        live = live[s[live] < far]
    return hit


def meet_eyes(eyes, start, way, s):
    """The eyeballs are not part of the field. They are met as plain spheres."""
    ball = torch.zeros_like(s, dtype=torch.bool)
    for c, r in eyes:
        for side in (1.0, -1.0):
            m = start - torch.tensor([c[0] * side, c[1], c[2]], dtype=torch.float32)
            b = way @ m
            q = b * b - (m @ m - r * r)
            at = torch.where(q > 0, -b - q.clamp_min(0).sqrt(), torch.full_like(b, float("inf")))
            nearer = at < s
            s = torch.where(nearer, at, s)
            ball |= nearer
    return s, ball


def picture(field, eye, to, fov=30, size=(900, 700), floor=True, light=None, tone=0.62, spec=0.05, path=None):
    f = field if isinstance(field, Sampler) else Sampler(field)
    if light is None:
        # Unless told otherwise the lamp stands behind the viewer's left shoulder.
        back = np.asarray(eye, float) - np.asarray(to, float)
        back /= np.linalg.norm(back)
        light = back * 0.55 + np.cross(back, [0, 0, 1.0]) * 0.55 + np.array([0, 0, 0.75])
    eye, way = camera(eye, to, fov, size)
    start = eye[None].expand_as(way)
    low = torch.tensor([-f.high[0], f.low[1], f.low[2]])
    high = torch.tensor([f.high[0], f.high[1], f.high[2]])
    a, b = (low - eye) / way, (high - eye) / way
    enter = torch.minimum(a, b).amax(1).clamp_min(0)
    leave = torch.maximum(a, b).amin(1)
    inside = torch.nonzero(leave > enter)[:, 0]
    s = torch.full([len(way)], float("inf"))
    s[inside] = march(f, start[inside], way[inside], float(leave[inside].max()), near=enter[inside])
    s, eyeball = meet_eyes(f.eyes, eye, way, s)
    ground = torch.where(way[:, 2] < 0, -eye[2] / way[:, 2], torch.full_like(s, float("inf")))
    on_floor = floor & (ground < s) if floor else torch.zeros_like(s, dtype=torch.bool)
    s = torch.where(on_floor, ground, s)
    seen = torch.nonzero(torch.isfinite(s) & (s < 40))[:, 0]
    p = start[seen] + way[seen] * s[seen, None]
    n = torch.zeros_like(p)
    fl = on_floor[seen]
    n[fl] = torch.tensor([0.0, 0.0, 1.0])
    n[~fl] = f.normal(p[~fl])
    glassy = eyeball[seen] & ~fl
    for c, _ in f.eyes:
        for side in (1.0, -1.0):
            m = torch.tensor([c[0] * side, c[1], c[2]], dtype=torch.float32)
            here = glassy & (p[:, 0] * side > 0)
            n[here] = (p[here] - m) / (p[here] - m).norm(dim=1, keepdim=True)
    sun = torch.tensor(np.asarray(light) / np.linalg.norm(light), dtype=torch.float32)
    # Shadow towards the lamp, soft at its edge.
    shade = torch.ones(len(p))
    q = p + n * 0.004
    travel = torch.full([len(p)], 0.004)
    for _ in range(48):
        d = f(q + sun * travel[:, None])
        shade = torch.minimum(shade, (0.5 + 0.5 * d / (0.09 * travel)).clamp(0, 1))
        travel = travel + d.clamp(0.006, 0.05)
    shade = shade * shade * (3 - 2 * shade)
    hidden = torch.zeros(len(p))
    total = 0.0
    for h in (0.012, 0.03, 0.07, 0.15):
        d = f(p + n * h)
        hidden += ((h - d) / h).clamp(0, 1)
        total += 1
    open_sky = (1 - hidden / total * 0.95).clamp(0.05, 1)
    # The floor also darkens what looks down at it.
    sky = open_sky * (0.62 + 0.38 * n[:, 2])
    lit = (n @ sun).clamp_min(0) * shade
    half = sun[None] - way[seen]
    half = half / half.norm(dim=1, keepdim=True)
    shine = (n * half).sum(1).clamp_min(0) ** 24 * spec * shade
    value = torch.where(fl, torch.full_like(lit, 0.34), torch.full_like(lit, tone)) * (0.95 * lit + 0.42 * sky) + shine * (~fl)
    value = torch.where(glassy, 0.05 * (lit + sky) + 0.6 * (n * half).sum(1).clamp_min(0) ** 300, value)
    image = torch.full([len(way)], 0.80)
    fade = torch.exp(-(s[seen] / 25.0))
    image[seen] = torch.where(fl, value * fade + 0.8 * (1 - fade), value)
    image = image.clamp(0, 1) ** (1 / 2.0)
    out = Image.fromarray((read(image.reshape(size[1], size[0])) * 255).astype(np.uint8))
    if path:
        out.save(path)
    return out


VIEWS = {
    # The lens stands far off, as in the photographs of standing ponies.
    "left": ([7.5, -0.12, 1.05], [0, -0.12, 0.76], 14.5),
    "right": ([-7.5, -0.12, 1.05], [0, -0.12, 0.76], 14.5),
    "front": ([0.0, -7.6, 1.15], [0, 0, 0.76], 13.5),
    "back": ([0.0, 7.6, 1.15], [0, 0, 0.76], 13.5),
    "front-quarter": ([4.6, -5.2, 1.35], [0, -0.1, 0.74], 15.5),
    "back-quarter": ([4.8, 5.0, 1.35], [0, -0.1, 0.74], 15.5),
    "above": ([0.5, 0.0, 7.5], [0, -0.1, 0.8], 14.5),
    "head": ([2.1, -2.5, 1.38], [0, -1.10, 1.27], 17),
    "head-side": ([3.0, -1.10, 1.27], [0, -1.10, 1.27], 14.5),
    "head-front": ([0.0, -3.7, 1.15], [0, -1.1, 1.27], 15),
    "fore-leg": ([2.2, -1.1, 0.5], [0.11, -0.46, 0.33], 20),
    "hind-leg": ([2.2, 0.9, 0.55], [0.11, 0.56, 0.36], 22),
    "eye": ([1.0, -1.65, 1.36], [0.07, -1.12, 1.27], 10),
    "mouth": ([1.6, -1.55, 1.12], [0.02, -1.28, 1.05], 12),
    "hoof": ([0.75, -1.05, 0.28], [0.107, -0.51, 0.09], 16),
}


def views(field, names, folder, size=(750, 583), **more):
    f = Sampler(field)
    for name in names:
        eye, to, fov = VIEWS[name]
        picture(f, eye, to, fov, size, path=f"{folder}/{name}.png", **more)
