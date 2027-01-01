"""The colours of a woman's face on her map: one fair tone with a little blood in
it, lips, brows, lines of age and the shadow in the nostrils.

Her map came from a man. Only its pores and small veins stay. The broad colour
comes from the skins of adult women of MakeHuman (heads-skin.jpg), the lines
partly from their old skin and partly from the folds that skin.py presses into
the slopes. Rows and columns are those of a map of 512 texels over the head,
counted in the texels of the whole one, lengths millimetres.
"""

import json
import os
import shutil
from pathlib import Path

import face
import fair
import features
import hairdo
import living
import numpy as np
import skin as men
from complexion import TONES
from grain import noise
from PIL import Image
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, zoom
from skull import ramp

N = fair.NEUTRAL
SKINS = Path(__file__).resolve().parent / "heads-skin.jpg"  # young, middle, old
RED = np.array((0.52, 0.215, 0.165))  # linear colour of the lips
NOSTRIL = np.array((0.19, 0.080, 0.062))
LID = np.array((-0.01, 0.12, 0.0))  # the edge of a lid is a little redder
CORNER = 312.0, 121.0  # row and column of the corner of the mouth
#: Lines right across the brow, which run out before the temples, and two round
#: the throat: places, depth in millimetres and breadth.
ACROSS = (
    (((-215, 612), (-150, 606), (-75, 600), (0, 594), (80, 601), (150, 607), (208, 615)), 0.12, 1.27),
    (((-222, 640), (-155, 634), (-80, 627), (4, 620), (78, 627), (160, 634), (218, 641)), 0.17, 1.44),
    (((-212, 668), (-150, 661), (-70, 653), (-6, 648), (72, 654), (148, 661), (206, 667)), 0.15, 1.36),
    (((-190, 694), (-120, 686), (-50, 679), (10, 676), (74, 681), (130, 687), (184, 694)), 0.10, 1.27),
    (((-230, 168), (-110, 150), (0, 144), (120, 152), (240, 172)), 0.17, 2.04),
    (((-220, 104), (-100, 90), (0, 86), (104, 92), (214, 108)), 0.14, 2.04),
)
#: The folds of skin.py, shallower and broader. Not the one that would lie below a
#: cloth, nor the two between the brows, which make a box with a line across, nor
#: those beside the mouth: they are in her shape, see features.py.
FOLDS = tuple((p, 0.55 * deep, 1.7 * wide) for p, deep, wide in men.FOLDS if p[0][0] not in (15, 172, 68, 90))


def even(d, w, wide):
    """What is left of a sheet when only broad things count, weighed."""
    k = np.maximum(gaussian_filter(w, wide), 1e-6)
    return np.stack([gaussian_filter(d[..., j] * w, wide) / k for j in range(d.shape[-1])], -1)


def density(sheet):
    return -np.log(np.clip(sheet.reshape(-1, 3), 0.002, 1))


def skins():
    sheet = men.linear(np.asarray(Image.open(SKINS).convert("RGB")))
    return sheet.reshape(3, 512, 512, 3)


def places():
    r, c = np.mgrid[0:512, 0:512] * 2 + 1.0
    return r, c - 512


def coloured(years):
    """How her skin differs from its tone from place to place."""
    young, middle, old = skins()
    d = density((1 - years) * young + years * 0.5 * (middle + old)) @ fair.UNMIX.T
    d = d.reshape(512, 512, 3)
    d = 0.3 * d + 0.7 * (d + d[:, ::-1]) / 2
    # Every other row of the sheets is a little darker.
    d = gaussian_filter1d(d, 1.0, axis=0)
    r, c = places()
    plain = (r > 380) & (r < 440) & (abs(c) > 150) & (abs(c) < 230) | (r > 620) & (r < 700) & (abs(c) < 120)
    return d - np.median(d[plain], 0)


def lined(years):
    """The lines of the older skins, without their broad colour."""
    _, middle, old = skins()
    d = density((1 - years) * middle + years * old).mean(1).reshape(512, 512, 1)
    d = 0.5 * d + 0.5 * d[:, ::-1]
    # Every other row of the sheet is a little darker.
    d = gaussian_filter1d(d, 0.8, axis=0)
    whole = np.ones((512, 512))
    thin = gaussian_filter((d - even(d, whole, 5))[..., 0], 0.6)
    thin = np.sign(thin) * np.maximum(abs(thin) - 0.03, 0)
    fold = np.maximum((even(d, whole, 2.2) - even(d, whole, 13))[..., 0] - 0.02, 0)
    r, c = places()
    x = abs(c)
    mouth = np.exp(-(((x - 122) / 42) ** 4) - ((r - 278) / 62) ** 4)
    return (np.clip(thin, -0.02, 0.15) + 0.75 * np.minimum(fold, 0.14)) * ramp(300, 215, x) * (1 - mouth) * ramp(590, 560, r)


def folded(years, seed, brow=0.7):
    """The folds that years press into a face, in millimetres."""
    r, c = np.mgrid[0:1024, 0:1024].astype("f4")
    kept = men.FURROWS, men.FOLDS
    men.FURROWS, men.FOLDS = ACROSS, FOLDS
    try:
        h = men.aged_relief(r, c, seed, years, brow)
    finally:
        men.FURROWS, men.FOLDS = kept
    return gaussian_filter(h, 0.8).reshape(512, 2, 512, 2).mean((1, 3))


def calmed(planes, seams=0.35):
    """The slopes that somebody had in the map before, with a share of the lines
    that skin.py cut into them. Pores are finer and stay."""
    s = slope(planes[1, :512])
    lines = np.stack([gaussian_filter(s[..., k], 0.9) for k in (0, 1)], -1)
    planes[1, :512, :, :3] = steps(s - (1 - seams) * lines)


def pressed(planes, height, at, where):
    """Lines pressed into the slopes of the map. `at` gives the place of a texel
    on her."""
    r, c = places()
    p = np.full((*r.shape, 3), np.nan)
    p[where] = at(np.column_stack((r[where], c[where])))
    h, more = np.where(where, height, 0), []
    for axis in (1, 0):
        step = np.linalg.norm(np.gradient(p, axis=axis), axis=-1)
        more.append(np.nan_to_num(np.gradient(h, axis=axis) / np.maximum(step, 0.12)))
    slopes = slope(planes[1, :512]) + np.clip(np.stack(more, -1), -0.7, 0.7)
    planes[1, :512, :, :3] = steps(slopes)


def slope(plane):
    n = plane[..., :3].astype("f4") / 127.5 - 1
    return -n[..., :2] / np.maximum(n[..., 2:3], 0.2)


def steps(slopes):
    lift = 1 / np.sqrt(1 + (slopes * slopes).sum(-1))
    n = np.dstack((-slopes * lift[..., None], lift))
    return np.clip(n * 127.5 + 128, 0, 255).astype("u1")


def brow_ink(q, cast):
    """The colour below the hairs of the brows."""
    x, z = abs(q[:, 0]) - cast.apart, q[:, 2] - cast.lift
    high, half = np.interp(x, features.BROW, features.arch(cast)), np.interp(x, features.BROW, features.HALF)
    ink = np.exp(-(((z - high) / (0.95 * half)) ** 2)) * ramp(10, 17, x) * ramp(55, 47, x)
    return 0.12 * cast.ink * ink * (q[:, 1] < -75)


def saved(path, raw):
    fresh = path.with_suffix(".fresh")
    raw.tofile(fresh)
    os.replace(fresh, path)


def paint(folder, cast, tone, seed, fine_corners=False):
    """The map of a light woman, and the colours in the corners of her body. A full
    one has fine corners, and nostrils of her own."""
    import heads

    _, forms = heads.woman(folder)
    path = next(Path(folder).glob("english-*.maps"))
    raw, planes, sheet = fair.paper(path)
    bare = -np.log(np.array(TONES[tone]) * N) @ fair.UNMIX.T
    d, own, (r, c) = coloured(cast.years), sheet[:512], places()
    x = abs(c)
    body = forms[0]
    rows, columns = body.at()
    k = (rows > 190) & (rows < 770) & (abs(columns) < 345)
    at = LinearNDInterpolator(np.column_stack((rows, columns))[k], body.p[body.mapped][k])
    lip = fair.lip_red(r.astype("f4"), (c + 512).astype("f4"))
    eye = np.hypot((x - 150) / 85, (r - 508) / 52)
    ear = ramp(322, 340, x) * ramp(385, 415, r) * ramp(612, 590, r)
    hairy, neck = ramp(-25, 15, r - hairdo.line(c)), ramp(205, 150, r)
    free = (1 - lip) * (1 - ear) * ramp(1.05, 1.25, eye) * (1 - hairy) * (1 - neck) * ramp(20, 60, x + abs(r - 385)) + 1e-4
    p = placed(at, r, c)
    own_ = living.drawn(seed, cast.age, 0.6 if tone == "weathered" else 0.25, **cast.skin)
    parts = living.laid(p, r.ravel(), c.ravel(), bare[1], own_, seed)
    skin = np.stack([k.reshape(r.shape) for k in parts], -1)
    # The tone of her face is that of her neck: what is added evens out.
    skin -= np.minimum(np.median(skin[free > 0.5], 0), 0.04)
    skin *= 1 - 0.75 * neck[..., None]
    folds = lined(cast.years) * gaussian_filter((free > 0.5) * 1.0, 1.5)
    aged = 0 * r
    if cast.lines:
        aged = folded(cast.lines, seed) * gaussian_filter((free > 0.3) * 1.0, 1.0)
    skin += cast.lines * gaussian_filter(folds, 1.0)[..., None] * (0.12, 0.30, 0.10)
    skin += np.clip(-aged, 0, 0.5)[..., None] * (0.05, 0.18, 0.06)
    # Ears, the edges of the lids and the scalp.
    there = np.clip(d - np.median(d[ear > 0.9], 0), -0.12, 0.25) * (0.3, 0.6, 0.3) + (0, 0.14, 0)
    skin += ear[..., None] * (there - skin)
    edge = np.hypot((x - 150) / 84, (r - 508) / 30)
    skin += 0.6 * ramp(1.2, 0.8, edge)[..., None] * (LID - skin)
    skin *= 1 - hairy[..., None]
    # The red has no edge like a drawn line: it frays by half a millimetre and is
    # weakest at the corners and along the lower border.
    frays = noise(p, 2.2, seed + 81).reshape(r.shape) + 0.6 * noise(p, 1.0, seed + 82).reshape(r.shape)
    lip = fair.lip_red((r + 2.2 * frays).astype("f4"), (c + 512 + 2.0 * frays).astype("f4"))
    soft = (np.where(r > 309, gaussian_filter(lip, (1.8, 1.5)), gaussian_filter(lip, (3.6, 2.0))) * ramp(130, 112, x) * (0.94 + 0.06 * frays).clip(0.7, 1.05))[..., None]
    red = (-np.log(RED) @ fair.UNMIX.T - bare) * (1 - 0.12 * ramp(306, 322, r)[..., None])
    grain = np.clip(d - even(d, lip + 1e-4, 5), -0.06, 0.06) * (lip > 0.6)[..., None]
    skin += soft * (red * np.array((0.62, 0.72, 0.34)) * cast.lips + 0.5 * grain - 0.6 * skin)
    whole = np.ones(own.shape[:2])
    fine = np.clip(own - even(own, whole, 2.2), -0.07, 0.07)
    calmed(planes)
    if cast.lines:
        pressed(planes, -0.4 * cast.lines * gaussian_filter(folds, 1.6) + aged, at, (free > 0.02) & (r > 215) & (r < 745) & (x < 330))
    high = (r > 520) & (r < 720) & (x < 300)
    ink = np.zeros(r.shape)
    ink[high] = np.nan_to_num(brow_ink(np.nan_to_num(at(np.column_stack((r[high], c[high])))), cast))
    flat = -np.log(N) * np.array((0, 0, 1.0))
    skin += 0.8 * fine * (1 - soft) * (1 - hairy[..., None])
    skin += (ink[..., None] * (0.55, 0.75, 0.95)) @ fair.UNMIX.T
    low = flat + 0.6 * fine + 0.15 * np.clip(even(own, whole, 10) - flat, -0.1, 0.1)
    low += ramp(26, 4, r)[..., None] * (own - low)
    new = skin + flat + neck[..., None] * (low - skin - flat)
    if len(cast.iris):
        # Even a blue iris is mostly grey.
        iris = np.array(cast.iris)
        fair.tinted(planes[0, 512:640], iris.mean() + 0.6 * (iris - iris.mean()))
    planes[0, :512, :, :3] = seen(new)
    saved(path, raw)
    corner = None if fine_corners else at(np.array(((CORNER[0], CORNER[1]), (CORNER[0], -CORNER[1]))))
    for body in forms:
        corners(body, np.array(TONES[tone]), corner)
        body.save()


def placed(at, r, c):
    """Where each texel lies on her, also where the map shows nothing."""
    p = at(np.column_stack((r.ravel(), c.ravel())))
    gone = distance_transform_edt(np.isnan(p[:, 0]).reshape(r.shape), return_indices=True)[1]
    p = p.reshape(*r.shape, 3)[gone[0], gone[1]]
    # Beyond the edge the same place would come again and again.
    far = np.stack((c - c[gone[0], gone[1]], 0 * r, r - r[gone[0], gone[1]]), -1)
    return (p + 0.3 * far).reshape(-1, 3)


def seen(d):
    colour = fair.rgb(d.reshape(-1, 3)).reshape(d.shape)
    return fair.encoded(np.clip(colour, 0, 1))


def corners(body, tone, corner):
    """The corners of her head multiply the map: they have her tone."""
    v, p = body.v, body.p
    share = ramp(110, 175, body.at()[0])[:, None]
    old = np.log(np.maximum(v[body.mapped, 8:11], 1e-4))
    v[body.mapped, 8:11] = np.exp(old + share * (np.log(tone) - old))
    skin = np.zeros(len(v), bool)
    skin[np.unique(body.skin)] = True
    bare = skin & ~body.mapped & (v[:, 14] != face.MAPPED)
    lid = bare & (p[:, 1] < -70) & (abs(p[:, 2] - 1600) < 25)
    v[lid, 8:11] = tone * N * fair.rgb(LID[None])
    if corner is None:
        return
    # It gets dark in the nostrils and in the corners of the mouth.
    inside = np.flatnonzero(skin & (abs(p[:, 0]) < 24) & (p[:, 1] < -97) & (p[:, 2] > 1542) & (p[:, 2] < 1575))
    v[inside[bare[inside]], 8:11] = tone * N
    free = openness(p, body.skin, inside)
    near = np.exp(-((p[inside][:, None] - p[inside][None]) ** 2).sum(2) / (2 * 0.9**2))
    deep = ramp(0.66, 0.42, (near @ free) / near.sum(1))[:, None]
    dark = np.where(bare[inside][:, None], 1, 1 / N) * NOSTRIL
    v[inside, 8:11] = np.exp((1 - deep) * np.log(v[inside, 8:11]) + deep * np.log(dark))
    for q in corner:
        far = ((p[:, 0] - q[0]) / 2.0) ** 2 + ((p[:, 2] - q[2]) / 1.8) ** 2
        k = skin & (far < 6) & (p[:, 1] < -92) & (v[:, 8] > 0.3)
        v[k, 8:11] *= 1 - np.exp(-far[k])[:, None] * (0.18, 0.34, 0.36)


def openness(p, t, ids, rays=70, reach=14.0):
    """How much of the light in front of these places comes in."""
    a = p[t]
    a = a[np.linalg.norm(a.mean(1) - p[ids].mean(0), axis=1) < 45]
    n = features.unit(face.upright(p, t)[ids])
    i = np.arange(rays) + 0.5
    up, round_ = np.arccos(1 - 2 * i / rays), np.pi * (1 + 5**0.5) * i
    ways = np.column_stack((np.cos(round_) * np.sin(up), np.sin(round_) * np.sin(up), np.cos(up)))
    b, c = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]
    free, whole = np.zeros(len(ids)), np.zeros(len(ids))
    s = (p[ids] + 0.25 * n)[:, None] - a[None, :, 0]
    q = np.cross(s, b[None])
    for w in ways:
        h = np.cross(w, c)
        det = (b * h).sum(1)
        meets = abs(det) > 1e-9
        share = np.where(meets, 1 / np.where(meets, det, 1), 0)
        u, v, far = (s * h).sum(2) * share, (q @ w) * share, (q * c).sum(2) * share
        hit = (meets & (u >= 0) & (v >= 0) & (u + v <= 1) & (far > 0.05) & (far < reach)).any(1)
        much = np.maximum(n @ w, 0)
        free += much * ~hit
        whole += much
    return free / np.maximum(whole, 1e-9)


# A full woman has twice the texels.


def halved(a):
    return 0.25 * (a[..., ::2, ::2, :] + a[..., 1::2, ::2, :] + a[..., ::2, 1::2, :] + a[..., 1::2, 1::2, :])


def doubled(a):
    out = [zoom(np.pad(a[..., k], 1, mode="edge"), 2, order=1, grid_mode=True, mode="nearest") for k in range(a.shape[-1])]
    return np.clip(np.stack(out, -1), -9, 9)[2:-2, 2:-2]


def whole(folder, cast, tone, seed):
    """The map of a full woman: painted at half its size, with its own grain."""
    folder = Path(folder)
    path = next(folder.glob("english-*.maps"))
    raw, planes, sheet = fair.paper(path)
    half = folder / "half"
    shutil.rmtree(half, ignore_errors=True)
    half.mkdir()
    high, wide = planes.shape[1:3]
    x = planes.astype("f4") / 255
    x[0, ..., :3] **= 2.2
    x = np.stack([halved(q) for q in x])
    x[0, ..., :3] **= 1 / 2.2
    small = (x * 255).round().astype("u1")
    with (half / path.name).open("wb") as f:
        np.array((wide // 2, high // 2), "<u4").tofile(f)
        small.tofile(f)
    man = json.loads((folder / "resident.json").read_text())
    body = next(i for i in man["items"] if i["slot"] == "body")
    os.link(folder / (body["asset"] + ".bin"), half / (body["asset"] + ".bin"))
    (half / "resident.json").write_text(json.dumps(man | {"items": [body]}))
    paint(half, cast, tone, seed, fine_corners=True)
    _, new, done = fair.paper(half / path.name)
    own = sheet[:1024]
    grain = own - np.stack([gaussian_filter(own[..., k], 2.5) for k in range(3)], -1)
    planes[0, :1024, :, :3] = seen(doubled(done[:512]) + 0.55 * np.clip(grain, -0.08, 0.08))
    if len(cast.iris):
        fair.tinted(planes[0, 1024:1280], cast.iris)
    more = doubled(slope(new[1, :512]) - slope(small[1, :512]))
    planes[1, :1024, :, :3] = steps(0.62 * slope(planes[1, :1024]) + more)
    saved(path, raw)
    os.replace(half / (body["asset"] + ".bin"), folder / (body["asset"] + ".bin"))
    shutil.rmtree(half)
