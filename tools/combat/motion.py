"""Measure fixed-camera sword practice. Source films remain local.

python tools/combat/motion.py out/combat/reference
Use --clip instead for a fixed-view game recording. Frames are decoded at
the source cadence. The plot contains no film frames, only measurements.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


# Independent shots. Stop before the camera moves or a new shot begins.
REFERENCE = [
    ("cutswithantiqueblade", 0.50, 1.30, "Arming sword   /   profile"),
    ("cutswithantiqueblade", 8.48, 9.32, "Arming sword   /   reverse"),
    ("hrsmooth", 4.05, 4.95, "Outdoor   /   stepping"),
    ("woodcuts1", 28.85, 29.65, "Indoor   /   short motion"),
]


def measure(path, start, end):
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not 0 < fps <= 1000 or not 0 <= start < end:
            raise ValueError(f"Unreadable film or invalid interval for {path}")
        first = round(start * fps)
        stop = round(end * fps)
        cap.set(cv2.CAP_PROP_POS_FRAMES, first)
        previous, cumulative, curve = None, None, []
        for i in range(first, stop + 1):
            ok, frame = cap.read()
            if not ok:
                break
            grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            grey = cv2.GaussianBlur(grey, (3, 3), 0.8).astype(np.float32)
            if previous is not None:
                change = grey - previous
                change -= np.median(change)
                # Suppress compression noise. Cap the weight of glints.
                signal = np.clip(np.abs(change) - 12, 0, 100)
                cumulative += signal
                curve.append((i, i / fps, float(signal.mean())))
            else:
                cumulative = np.zeros_like(grey)
            previous = grey
        if len(curve) < 3 or not cumulative.any():
            raise ValueError(f"No measurable motion in {path} at {start}")
        return cumulative, np.array(curve), fps
    finally:
        cap.release()


def label(panel, text, x, y, size=0.49, colour=(217, 223, 229)):
    cv2.putText(panel, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, size, colour, 1, cv2.LINE_AA)


def plot(heat, curve, fps, title):
    panel = np.full((380, 524, 3), (25, 21, 19), dtype=np.uint8)
    peak = int(curve[:, 2].argmax())
    energy = curve[:, 2]
    norm = energy / energy.max()
    level = np.percentile(heat[heat > 0], 99.8)
    norm_map = np.uint8(255 * np.sqrt(np.minimum(1, heat / level)))
    m = cv2.applyColorMap(norm_map, cv2.COLORMAP_INFERNO)
    s = min(472 / heat.shape[1], 220 / heat.shape[0])
    m = cv2.resize(m, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR)
    x = (524 - m.shape[1]) // 2
    panel[48:48 + len(m), x:x + m.shape[1]] = m
    label(panel, title, 26, 29, 0.56)
    label(panel, f"{fps:.2f} fps", 410, 29, 0.44, (140, 185, 222))
    pts = np.column_stack((np.linspace(26, 498, len(norm)), 341 - 53 * norm)).astype(np.int32)
    cv2.line(panel, (26, 341), (498, 341), (65, 67, 71))
    cv2.polylines(panel, [pts], False, (87, 181, 249), 2, cv2.LINE_AA)
    cv2.circle(panel, tuple(pts[peak]), 4, (194, 248, 255), -1, cv2.LINE_AA)
    label(panel, f"{curve[0, 1]:.3f}s", 26, 364)
    label(panel, f"Peak change  {curve[peak, 1]:.3f}s", 166, 364)
    label(panel, f"{curve[-1, 1]:.3f}s", 430, 364)
    return panel


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path)
    args.add_argument("--clip", nargs=3, metavar=("BASENAME", "START", "END"), action="append")
    args.add_argument("--name", default="motion")
    opt = args.parse_args()
    shots = REFERENCE
    if opt.clip:
        shots = [(s, float(a), float(b), s) for s, a, b in opt.clip]
    results, panels = [], []
    for stem, start, end, name in shots:
        heat, curve, fps = measure(opt.folder / (stem + ".mp4"), start, end)
        peak = curve[curve[:, 2].argmax()]
        results.append(dict(clip=stem, fps=fps, first_frame=round(start * fps),
                            peak_frame=int(peak[0]), samples=curve.round(6).tolist()))
        print(f"{name}   {len(curve)} differences   peak {peak[1]:.3f}s")
        panels.append(plot(heat, curve, fps, name))
    if len(panels) > 1 and len(panels) % 2 == 0:
        panels = [np.hstack(panels[i:i + 2]) for i in range(0, len(panels), 2)]
    if not cv2.imwrite(str(opt.folder / (opt.name + ".png")), np.vstack(panels)):
        raise OSError("Could not write chart")
    (opt.folder / (opt.name + ".json")).write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
