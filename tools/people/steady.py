"""Film a slow turn round one resident and ask whether the skin holds still.

    python tools/people/steady.py EXECUTABLE RESIDENT_JSON NEW_FOLDER [--weather rain]

The camera holds, turns for 80 frames and holds again. The last moving frame
and the settled picture after it show the same pose. Pores that swim show up
as a shift between the two, pores lost in a filter as weaker detail, and
crawling light as pixels that flash for a single frame. Needs 3 GB of disk
while it runs.
"""

import argparse
import json
import subprocess
from pathlib import Path

import look
import numpy as np
from review import camera
from scipy import ndimage

SIZE = 64
WINDOW = np.outer(np.hanning(SIZE), np.hanning(SIZE)).astype("f4")


def orbit(person, view, step, turning, settling, weather):
    """The first pose, a turn at a fixed rate, and the last pose."""
    (x, y, z), angle, distance, lift, fov = look.VIEWS[view]
    y += person["motion"]["stature"] * min(1.0, y / 1.6) if person.get("motion") else 0.0
    route = []
    for i in range(look.HOLD + turning + settling):
        turned = step * min(max(i - look.HOLD + 1, 0), turning)
        shot = camera(person, (x, y, z), angle + turned, distance, lift, fov)
        route.append(dict(shot, weather=weather, time={"wind": 0.0}, cut=i == 0))
    return route


def detail(channel):
    """What is finer than about four pixels and coarser than one."""
    a = channel.astype("f4")
    return ndimage.gaussian_filter(a, 0.6) - ndimage.gaussian_filter(a, 3.0)


def matched(a, b):
    """Shift of b against a in pixels, and how alike the two are there."""
    a, b = (a - a.mean()) * WINDOW, (b - b.mean()) * WINDOW
    c = np.fft.irfft2(np.fft.rfft2(a).conj() * np.fft.rfft2(b), (SIZE, SIZE))
    c = np.fft.fftshift(c) / max(1e-9, np.sqrt((a * a).sum() * (b * b).sum()))
    y, x = np.unravel_index(c.argmax(), c.shape)
    at = np.array((y - SIZE // 2, x - SIZE // 2), "f8")
    if 0 < y < SIZE - 1 and 0 < x < SIZE - 1:
        for axis, (low, high) in enumerate(
            ((c[y - 1, x], c[y + 1, x]), (c[y, x - 1], c[y, x + 1]))
        ):
            at[axis] += (low - high) / (2 * (low - 2 * c[y, x] + high) - 1e-12)
    return at, float(c[y, x])


def bare(rgb):
    """Lit skin, clear of hair and outlines."""
    r, g, b = np.moveaxis(ndimage.gaussian_filter(rgb.astype("f4"), (4, 4, 0)), 2, 0)
    return ndimage.binary_erosion((r > 105) & (r > 1.12 * g) & (g > 1.02 * b), iterations=6)


def tiles(mask, step=SIZE // 2):
    """Windows that hold nothing but skin."""
    for y in range(0, mask.shape[0] - SIZE + 1, step):
        for x in range(0, mask.shape[1] - SIZE + 1, step):
            if mask[y : y + SIZE, x : x + SIZE].mean() > 0.95:
                yield np.s_[y : y + SIZE, x : x + SIZE]


def lag(moving, settled):
    """Detail of the last moving frame against the same pose at rest."""
    a, b = detail(settled[..., 1]), detail(moving[..., 1])
    found = [(*matched(a[t], b[t]), b[t].std() / a[t].std()) for t in tiles(bare(settled))]
    shift = [float(np.hypot(*at)) for at, _, _ in found]
    return dict(
        patches=len(found),
        shift=round(float(np.median(shift)), 2),
        shift_90=round(float(np.percentile(shift, 90)), 2),
        likeness=round(float(np.median([f[1] for f in found])), 2),
        strength=round(float(np.median([f[2] for f in found])), 2),
    )


def flashes(before, now, after, limit=14):
    """Share of pixels that leave both neighbours by more than limit of 255,
    once each patch has been moved along with the skin."""
    fine = [detail(f[..., 1]) for f in (before, now, after)]
    share = []
    for t in tiles(bare(now), SIZE):
        come, go = matched(fine[0][t], fine[1][t])[0], matched(fine[2][t], fine[1][t])[0]
        here = now[..., 1][t].astype("f4")
        a = here - ndimage.shift(before[..., 1][t].astype("f4"), come, order=1, mode="nearest")
        b = here - ndimage.shift(after[..., 1][t].astype("f4"), go, order=1, mode="nearest")
        alone = np.minimum(np.abs(a), np.abs(b)) * (np.sign(a) == np.sign(b))
        share.append((alone[8:-8, 8:-8] > limit).mean())
    return float(np.mean(share))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("executable", type=Path)
    p.add_argument("resident", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--project", type=Path, default=Path("."), help="checkout with out/holding")
    p.add_argument("--view", choices=look.VIEWS, default="three-quarter")
    p.add_argument("--step", type=float, default=0.35, help="degrees of each frame")
    p.add_argument("--turning", type=int, default=80)
    p.add_argument("--settling", type=int, default=40)
    p.add_argument("--weather", default="fair")
    p.add_argument("--neural", action="store_true")
    a = p.parse_args()
    folder, wide, high = a.folder.resolve(), 2560, 1440
    if folder.exists():
        raise FileExistsError(f"Choose a new folder. {folder} already exists")
    person = json.loads(a.resident.read_text())
    route = orbit(person, a.view, a.step, a.turning, a.settling, a.weather)
    folder.parent.mkdir(parents=True, exist_ok=True)
    plan = folder.with_suffix(".route.json")
    plan.write_text(json.dumps(route, separators=(",", ":")))
    line = look.command(
        a.executable.resolve(), a.resident.resolve(), folder, [], wide, high, a.neural
    )
    at = line.index("--keyframes")
    del line[at : at + 2]
    try:
        subprocess.run(line, cwd=a.project, check=True)
    finally:
        plan.unlink()
    film = folder / "preview.rgba"
    frames = np.memmap(film, np.uint8, "r").reshape(-1, high, wide, 4)
    end = len(route) - a.settling - 1
    found = lag(frames[end, ..., :3], frames[-1, ..., :3])
    middle = np.linspace(look.HOLD + 4, end - 3, 6).astype(int)
    share = np.mean([flashes(*(frames[k + i, ..., :3] for i in (-1, 0, 1))) for k in middle])
    found.update(flashes=round(100 * float(share), 3), view=a.view, weather=a.weather)
    from PIL import Image

    for name, k in (("moving", end), ("settled", len(route) - 1)):
        Image.fromarray(np.asarray(frames[k, ..., :3])).save(folder / f"{name}.png")
    del frames
    film.unlink()
    (folder / "steady.json").write_text(json.dumps(found, indent=2) + "\n")
    print(json.dumps(found))


if __name__ == "__main__":
    main()
