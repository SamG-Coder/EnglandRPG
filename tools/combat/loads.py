"""Compare measured muscle recruitment, wrist loading and weapon slip.

Each input is a poses.ndjson with a neighbouring combat.json, or the
pair-*.ndjson and matching JSON from the fitted CPU replay. No renderer
readback or controller changes are required for this chart.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def font(size, strong=False):
    for name in (["segoeuib.ttf", "DejaVuSans-Bold.ttf"] if strong
                 else ["segoeui.ttf", "DejaVuSans.ttf"]):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


class Trace:
    def __init__(self, path, actor, length):
        report = path.with_name("combat.json") if path.name == "poses.ndjson" else path.with_suffix(".json")
        run = json.loads(report.read_text(encoding="utf8"))
        self.actor = actor
        self.hz = run.get("step_hz", 60)
        self.names = run["muscles"]
        self.events = [e for e in run["events"] if e.get("by") == actor]
        with path.open(encoding="utf8") as source:
            data = [json.loads(s)[actor] for _, s in zip(range(length), source)]
        self.frames = len(data)
        self.held = np.array([not d["grip"]["released"] for d in data])
        self.lost = np.flatnonzero(~self.held)
        self.forces = np.array([d["arm"]["activation"]["activation"] for d in data]).T
        self.pressure = np.array([d["arm"]["hand"]["pad_n"] for d in data]).T
        self.tip = np.array([d["grip"]["speed"] for d in data])
        self.load = np.linalg.norm([d["arm"]["wrist_load"] for d in data], axis=1)
        self.gravity = np.linalg.norm([d["arm"]["gravity_nm"] for d in data], axis=1)
        self.angle = np.array([d["grip"]["angle_deg"] for d in data])
        self.slip = np.array([d["grip"]["slip_mm"] for d in data])


PALETTE = [(26, 43, 52), (22, 86, 102), (21, 145, 151), (101, 202, 175),
           (226, 210, 125), (247, 145, 77), (255, 100, 71)]
INK, SUB, DIM = "#f1f3ef", "#abbfca", "#809ca9"
GOLD, BLUE, RED, LINE = "#f3c96d", "#6ddbc8", "#ff826d", "#29404b"


def render(runs, title, labels, out):
    rows = len(runs[0].names)
    bottom = 864 + 23 * rows
    width = 1640
    pic = Image.new("RGB", (width, bottom + 89), "#0d1a21")
    g = ImageDraw.Draw(pic)

    def text(x, y, msg, size=17, colour=SUB, strong=False, anchor="lt"):
        g.text((x, y), msg, font=font(size, strong), fill=colour, anchor=anchor)

    text(43, 32, "ENGLAND RPG     /     PHYSICS SHOWROOM", 16, BLUE, True)
    text(42, 68, title, 35, INK, True)
    total = min(r.frames for r in runs)
    hz = runs[0].hz
    if total < 2 or any(r.hz != hz or r.names != runs[0].names for r in runs):
        raise ValueError("Two comparable recordings at the same cadence are required")
    text(44, 125, f"{total} frames at {hz} Hz     /     Player arm     /     Same horizontal scale throughout", 18)
    heat = np.asarray(PALETTE)
    xp = np.linspace(0, 1, len(heat))
    w = 627
    tracks = [("Wrist moment", "N·m", "load", 14, GOLD),
              ("Blade tip speed", "m/s", "tip", 16, BLUE),
              ("Hilt rotation in palm", "degrees", "angle", 50, RED)]
    for i, (key, units, attr, limit, colour) in enumerate(tracks):
        y = 263 + i * 118
        text(43, y + 11, key, 18, INK, True)
        text(44, y + 44, f"0 – {limit} {units}", 17, colour)
    text(44, 643, "Finger pressure", 18, INK, True)
    for i, key in enumerate(["Little", "Ring", "Middle", "Index"]):
        text(44, 690 + i * 23, key, 16)
    text(44, 810, "Muscle activation", 18, INK, True)
    for i, name in enumerate(runs[0].names):
        text(44, 852 + i * 23, name.capitalize(), 16)
    for idx, (r, label) in enumerate(zip(runs, labels)):
        left = 290 + 676 * idx
        right = left + w
        x = lambda i: left + round((w - 1) * i / (total - 1))
        text(left, 183, label, 23, INK, True)
        dropped = r.lost.size and r.lost[0] < total
        status = f"Release · frame {r.lost[0]}" if dropped else "Held throughout"
        text(right, 189, status, 16, RED if dropped else BLUE, True, "rt")
        for k in range(6):
            t = round((total - 1) * k / 5)
            text(x(t), 226, f"{t / hz:.2f} s", 14, DIM, anchor="mt")
        for i, (_, _, attr, limit, colour) in enumerate(tracks):
            y = 263 + i * 118
            for j in range(3):
                g.line((left, y + j * 44, right, y + j * 44), LINE, 1)
            def path(values, solid, count=total, thickness=3):
                pts = [(x(k), y + 88 - int(87 * min(1, val / limit)))
                       for k, val in enumerate(values[:count])]
                if len(pts) > 1:
                    g.line(pts, solid, thickness, joint="curve")
            if attr == "load":
                path(r.gravity, DIM, thickness=2)
            n = r.lost[0] + 1 if dropped and attr == "angle" else total
            path(getattr(r, attr), colour, n)
        text(left, 643, "Individual pad capacity     /     0 to 161 N", 16, SUB)
        text(left, 810, "Fraction of excitation     /     0 to 100%", 16, SUB)
        for data, y in [(r.pressure * r.held / 161, 688), (r.forces, 850)]:
            rgb = np.stack([np.interp(data[:, :total], xp, c) for c in heat.T], axis=-1)
            for i, row in enumerate(rgb.astype("uint8")):
                for k, c in enumerate(row):
                    g.rectangle((x(k), y + 23*i, x(min(total-1, k+1)), y + 23*i + 19), tuple(c))
        for event in r.events:
            t = round(event["time"] * hz) - 1
            if 0 <= t < total and event['kind'] in {'contact', 'release', 'parry', 'obstruction'}:
                colour = RED if event["kind"] == "release" else INK
                for start, end in [(253, 592), (688, 776), (850, 850 + 23*rows - 2)]:
                    for a in range(start, end, 9):
                        g.line((x(t), a, x(t), min(a + 4, end)), colour, 1)
        if dropped:
            x1 = x(int(r.lost[0]))
            for start, end in [(263, 351), (499, 587)]:
                g.line((x1, start, x1, end), RED, 2)
    text(44, bottom + 25, "Dashes mark measured contacts. Coral marks release. Grey shows the sword’s static gravity moment about the wrist.", 17)
    for i in range(210):
        c = tuple(int(np.interp(i / 209., xp, channel)) for channel in heat.T)
        g.line((1314 + i, bottom + 25, 1314 + i, bottom + 43), c)
    text(1301, bottom + 25, "Low", 16, SUB, anchor="rt")
    text(1538, bottom + 25, "High", 16)
    pic.save(out, compress_level=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", type=Path, nargs=2)
    parser.add_argument("--frames", type=int, default=130)
    parser.add_argument("--title", default="What changes when the grip weakens?")
    parser.add_argument("--labels", nargs=2, required=True)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    render([Trace(t, 0, args.frames) for t in args.traces], args.title, args.labels, args.output)
