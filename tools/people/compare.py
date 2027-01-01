"""Shows the shape of heads without skin and light: depth with lines, and how far each
place lies before or behind a head as measured people have it.

python tools/people/compare.py depth OUT.png [--views front,left,...] FOLDER ...
python tools/people/compare.py heat OUT.png LIGHT_MEN [--men] [--views ...] FOLDER ...

`depth` is grey, near is light, with a line for every four millimetres. `heat` lays
each head over the average of all undamaged heads of the generator (LIGHT_MEN), whose
landmarks were brought to the means of anthropometry.py for women or for men, both
scaled to the same width between the pupils. Red stands out, blue lies back, up to
six millimetres, and grey is within one. Eyes are left out.

Every new head goes through this and through anthropometry.py before anybody looks at
it with skin on. Nothing that these pictures show is the game.
"""

import sys
from pathlib import Path

import anthropometry
import average
import heads
import numpy as np
from makehuman import Near
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

#: Turn round the upright axis and tilt, in degrees. Tilt is up from below.
VIEWS = {"front": (0, 0), "left": (-40, 0), "right": (40, 0), "profile": (-90, 0), "other": (90, 0), "below": (0, 62), "above": (0, -50)}
STEP = 0.55  # millimetres to a pixel
WIDE, LOW, HIGH = 178.0, 1448.0, 1668.0
MIDDLE = np.array((0.0, -40.0, 1558.0))
MOST = 6.0


def placed(body):
    """The skin with the middle of the eyes at one place and one width between them."""
    m = body.p[body.turning()]
    width = abs(m[:, 0]).min() + abs(m[:, 0]).max()
    return (body.p - [0, -95.0, 1600.0]) * (63.4 / width) + [0, -95.0, 1600.0]


def distance(body, ref):
    """How far each corner of the skin lies before (more than 0) or behind. The neck, the
    skin under the jaw and what lies behind the ears were not measured and stay unknown."""
    p, q = placed(body), placed(ref)
    near = Near(q, ref.skin)
    if (near.n * (q - [0, -20.0, 1575.0])).sum(1).mean() < 0:
        near.n = -near.n
    out = np.zeros(len(p))
    own = np.unique(body.skin)
    f, w, far = near(p[own], None, 6)
    foot = (w[..., None] * q[ref.skin[f]]).sum(1)
    n = (w[..., None] * near.n[ref.skin[f]]).sum(1)
    known = (far < 25) & (average.of_face(foot - [0, 0, 7]) > 0.5) & ((n[:, 2] > -0.8) | (foot[:, 1] < -100))
    out[own] = np.where(known, np.sign(((p[own] - foot) * n).sum(1)) * np.where(known, far, 0.0), np.nan)
    return out


def raster(p, t, value, view):
    """What is seen of a surface: its depth, and the value of its corners there."""
    turn, tilt = np.radians(VIEWS[view])
    # A profile goes from the nose to behind the ear.
    q = p - MIDDLE - [0, 24.0 * abs(np.sin(turn)) * -1, 0]
    q = np.column_stack((q[:, 0] * np.cos(turn) + q[:, 1] * np.sin(turn), -q[:, 0] * np.sin(turn) + q[:, 1] * np.cos(turn), q[:, 2]))
    q = np.column_stack((q[:, 0], q[:, 1] * np.cos(tilt) + q[:, 2] * np.sin(tilt), -q[:, 1] * np.sin(tilt) + q[:, 2] * np.cos(tilt)))
    high, wide = int((HIGH - LOW) / STEP), int(WIDE / STEP)
    column, row = (q[:, 0] + WIDE / 2) / STEP, ((HIGH - MIDDLE[2]) - q[:, 2]) / STEP
    f = np.stack((column, row, q[:, 1], value), -1)[t]
    size = np.ptp(f[:, :, :2], axis=1).max(1)
    depth, seen = np.full(high * wide, np.inf), np.full(high * wide, np.nan)
    # Large faces need more places than small ones.
    for n, low, top in ((3, 0, 1.5), (7, 1.5, 4), (16, 4, 10), (44, 10, 30), (90, 30, 62)):
        some = f[(size >= low) & (size < top)]
        a = np.linspace(0, 1, n)
        s = np.array([(1 - x - y, x, y) for x in a for y in a if x + y <= 1.0001])
        for part in np.array_split(some, max(len(some) * len(s) // 4_000_000, 1)):
            g = np.einsum("sk,fkj->fsj", s, part).reshape(-1, 4)
            c, r = np.floor(g[:, 0]).astype(int), np.floor(g[:, 1]).astype(int)
            k = (c >= 0) & (c < wide) & (r >= 0) & (r < high)
            i, d, v = r[k] * wide + c[k], g[k, 2], g[k, 3]
            order = np.argsort(-d)
            i, d, v = i[order], d[order], v[order]
            better = d < depth[i]
            depth[i[better]], seen[i[better]] = d[better], v[better]
    return depth.reshape(high, wide), seen.reshape(high, wide)


def lined(depth, every=4.0):
    """Where a line of equal depth runs."""
    there = np.isfinite(depth)
    d = np.where(there, depth, 0.0)
    soft = gaussian_filter(d, 1.0) / np.maximum(gaussian_filter(there.astype(float), 1.0), 1e-6)
    step = np.floor(soft / every)
    edge = np.zeros_like(there)
    edge[:-1] |= step[:-1] != step[1:]
    edge[:, :-1] |= step[:, :-1] != step[:, 1:]
    return edge & there


def deep(body, view):
    depth, _ = raster(placed(body), np.concatenate((body.skin, *body.layers("eyes"))) if hasattr(body, "layers") else body.skin, np.zeros(len(body.p)), view)
    near = np.nanmin(np.where(np.isfinite(depth), depth, np.nan))
    grey = np.clip(1.0 - (depth - near) / 150.0, 0.0, 1.0) * 0.86 + 0.10
    out = np.repeat(np.where(np.isfinite(depth), grey, 0.05)[..., None], 3, -1)
    out[lined(depth)] = (0.05, 0.10, 0.30)
    return out


def coloured(x):
    """Grey within a millimetre, then to red before and to blue behind."""
    s = np.clip((abs(x) - 1.0) / (MOST - 1.0), 0, 1)[..., None]
    grey, half = np.array((0.84, 0.84, 0.82)), np.where(x[..., None] > 0, (0.97, 0.62, 0.35), (0.45, 0.70, 0.95))
    full = np.where(x[..., None] > 0, (0.62, 0.02, 0.05), (0.03, 0.08, 0.50))
    return np.where(s < 0.4, grey + s / 0.4 * (half - grey), half + (s - 0.4) / 0.6 * (full - half))


def heat(body, far, view):
    depth, value = raster(placed(body), body.skin, far, view)
    # A little of the form, so that one sees what is what.
    there = np.isfinite(depth)
    d = np.where(there, depth, 0)
    shade = np.clip(1.0 - 0.05 * np.hypot(*np.gradient(gaussian_filter(d, 1.5) / STEP)), 0.72, 1.0)
    out = np.where((there & np.isfinite(value))[..., None], coloured(np.nan_to_num(value)) * shade[..., None], np.where(there[..., None], 0.30 * shade[..., None], 0.05))
    out[lined(depth, 8.0)] *= 0.80
    return out


def zones(body, far):
    """How far the parts of a face are off: half of a part and nine tenths of it."""
    r, c = body.at()
    v, side = far[body.mapped], abs(c)
    parts = {
        "chin": (r > 205) & (r < 275) & (side < 110), "jaw": (r > 215) & (r < 330) & (side > 130) & (side < 330),
        "below lips": (r > 262) & (r < 300) & (side < 110), "lips": (r > 285) & (r < 335) & (side < 110), "upper lip": (r > 330) & (r < 358) & (side < 90),
        "nose": (r > 358) & (r < 520) & (side < 70), "cheeks": (r > 340) & (r < 470) & (side > 110) & (side < 330), "brow": (r > 540) & (r < 700) & (side < 260),
    }
    return {n: (float(np.nanmedian(v[k])), float(np.nanpercentile(abs(v[k]), 90))) for n, k in parts.items()}


def sheet(rows, names, views, out, title, scale=None):
    h, w = rows[0][0].shape[:2]
    font, small = (ImageFont.truetype("arial.ttf", k) for k in (22, 17))
    im = Image.new("RGB", (170 + len(views) * (w + 4), 60 + len(rows) * (h + 4)), (16, 16, 18))
    draw = ImageDraw.Draw(im)
    draw.text((12, 14), title, font=font, fill="white")
    for i, view in enumerate(views):
        draw.text((180 + i * (w + 4), 38), view, font=small, fill=(200, 200, 200))
    if scale:
        for i in range(260):
            x = (i / 259 * 2 - 1) * MOST
            draw.line((im.width - 330 + i, 14, im.width - 330 + i, 32), fill=tuple((255 * coloured(np.array(x))).astype(int)))
        draw.text((im.width - 395, 12), "-6 mm", font=small, fill="white")
        draw.text((im.width - 62, 12), "+6 mm", font=small, fill="white")
    for j, (row, name) in enumerate(zip(rows, names, strict=True)):
        for k, word in enumerate(name.split("\n")):
            draw.text((12, 70 + j * (h + 4) + 24 * k), word, font=small if k else font, fill="white")
        for i, tile in enumerate(row):
            im.paste(Image.fromarray((255 * tile).clip(0, 255).astype("u1")), (170 + i * (w + 4), 60 + j * (h + 4)))
    im.save(out, quality=93)


def main(kind, out, *args):
    views, men, args = list(VIEWS), "--men" in args, [a for a in args if a != "--men"]
    if "--views" in args:
        i = args.index("--views")
        views, args = args[i + 1].split(","), args[:i] + args[i + 2 :]
    if kind == "depth":
        rows = [[deep(heads.woman(f)[1][0], view) for view in views] for f in args]
        sheet(rows, [Path(f).name for f in args], views, out, "depth, a line for every 4 mm")
        return
    ref = average.reference(args[0], anthropometry.MEN if men else anthropometry.WOMEN)
    rows, names = [], []
    print(f"{'half of the part / nine tenths of it, mm':42s}" + "".join(f"{n:>14s}" for n in zones(ref, np.zeros(len(ref.p)))))
    for f in args[1:]:
        body = heads.woman(f)[1][0]
        far = distance(body, ref)
        z = zones(body, far)
        print(f"{'/'.join(Path(f).parts[-2:]):42s}" + "".join(f"{a:+7.1f} /{b:4.1f} " for a, b in z.values()))
        rows.append([heat(body, far, view) for view in views])
        names.append("\n".join(reversed(Path(f).parts[-2:])))
    sheet(rows, names, views, out, "before (red) or behind (blue) the measured average; dark: not measured", True)


if __name__ == "__main__":
    main(*sys.argv[1:])
