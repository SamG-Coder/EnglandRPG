"""Derive a metrically checkable, modern terrain study from the public SE86se tile.

Usage: python tools/terrain.py --import-tile /path/to/SE86se.zip
       python tools/terrain.py --check

Import uses NumPy and Pillow. Verification and profile export use the standard library.
"""
import argparse
import array
import base64
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import zipfile
import zlib

HERE = Path(__file__).resolve().parents[1] / "docs/history/atlas"
DATA = HERE / "ground.js"
CSV = HERE / "profiles.csv"
SOURCE = "https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/1/SE8560"
SHA = "7e3f6898ac40d2820ca669f5380a781bf55988e449916ce69936ff022fa5acd9"
WEST, NORTH, WIDTH, HEIGHT = 485500, 464700, 700, 800
# Zero-based cell indices, north up. These are original study transects, not survey lines.
LINES = {
    "carry": [(313, 568), (310, 553), (302, 531), (309, 498), (310, 467),
              (324, 433), (343, 392), (361, 358), (378, 322), (383, 292),
              (388, 269), (364, 250)],
    "cross": [(215, 262), (650, 262)],
}
PREFIX = "/* Modern elevation only. Environment Agency 2022, OGL v3. See README.md. */\nwindow.surveyGrid = "


def import_tile(path):
    import numpy as np
    from PIL import Image
    with zipfile.ZipFile(path) as archive:
        raw = archive.read("SE86se_DTM_1m.tif")
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("Different source revision. Review the georeferencing and provenance first.")
    with Image.open(io.BytesIO(raw)) as geo:
        tags = geo.tag_v2
        keys = dict((k, value) for k, _, _, value in zip(*[iter(tags[34735][4:])] * 4))
        if (geo.size != (5000, 5000) or geo.mode != "F" or keys[3072] != 27700
                or keys[1025] != 1 or tags[33550][:2] != (1, 1)
                or tags[33922][:5] != (0, 0, 0, 485000, 465000)):
            raise ValueError("Expected one-metre British National Grid, pixel-is-area, north up")
        x, y = WEST - 485000, 465000 - NORTH
        heights = np.asarray(geo.crop((x, y, x+WIDTH, y+HEIGHT)), dtype=float)
    if not np.all((heights > 50) & (heights < 250)):
        raise ValueError("Missing or invalid samples in study extent")
    cm = np.rint(heights * 100).astype("<u2")
    # Centimetres are storage units, never an accuracy claim.
    delta = np.diff(cm, axis=1, prepend=np.zeros((HEIGHT, 1), dtype="<u2")).astype("<u2")
    entry = {
        "west": WEST, "north": NORTH, "width": WIDTH, "height": HEIGHT, "lines": LINES,
        "source": SOURCE, "tile_sha256": SHA,
        "grid_sha256": hashlib.sha256(cm.tobytes()).hexdigest(),
        "delta_cm": base64.b64encode(zlib.compress(delta.tobytes(), 9)).decode("ascii"),
    }
    HERE.mkdir(exist_ok=True, parents=True)
    DATA.write_text(PREFIX + json.dumps(entry, separators=(",", ":")) + ";\n", encoding="ascii", newline="\n")
    CSV.write_text(profiles(cm.flatten().tolist()), encoding="ascii", newline="\n")


def load_grid():
    js = DATA.read_text("ascii")
    if not (js.startswith(PREFIX) and js.endswith(";\n")):
        raise ValueError("Malformed survey payload")
    payload = json.loads(js[len(PREFIX):-2])
    for k, expected in zip(("west", "north", "width", "height", "source", "tile_sha256", "lines"),
                           (WEST, NORTH, WIDTH, HEIGHT, SOURCE, SHA, json.loads(json.dumps(LINES)))):
        if payload[k] != expected:
            raise ValueError(f"Inconsistent survey property {k}")
    vals = array.array("H")
    vals.frombytes(zlib.decompress(base64.b64decode(payload["delta_cm"], validate=True)))
    if len(vals) != WIDTH * HEIGHT:
        raise ValueError("Truncated grid")
    if sys.byteorder == "big":
        vals.byteswap()
    for i, v in enumerate(vals):
        vals[i] = (v + vals[i-1]) & 65535 if i % WIDTH else v
    check = vals[:]
    if sys.byteorder == "big":
        check.byteswap()
    if hashlib.sha256(check.tobytes()).hexdigest() != payload["grid_sha256"]:
        raise ValueError("Height checksum failed")
    if (min(vals), max(vals), vals[250*WIDTH+364], vals[568*WIDTH+313]) != (12588, 18478, 15320, 13685):
        raise ValueError("Unexpected elevation range or reversed axes")
    return vals


def samples(vals, line):
    # Horizontal distance along the polyline, nearest cell at <=1 m intervals.
    length = 0.0
    for i, ((x0, y0), (x1, y1)) in enumerate(zip(line, line[1:])):
        segment = math.hypot(x1-x0, y1-y0)
        count = math.ceil(segment)
        for j in range(1 if i else 0, count+1):
            x = math.floor(x0 + (x1-x0)*j/count + 0.5)
            y = math.floor(y0 + (y1-y0)*j/count + 0.5)
            if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
                raise ValueError("Transect leaves survey grid")
            yield length + segment*j/count, x, y, vals[y*WIDTH+x]/100
        length += segment


def profiles(vals):
    data = io.StringIO()
    rows = csv.writer(data, lineterminator="\n")
    rows.writerow(["study_line", "plan_distance_m", "easting_m", "northing_m", "modern_elevation_m_ODN"])
    for name, line in LINES.items():
        for d, x, y, z in samples(vals, line):
            rows.writerow([name, f"{d:.3f}", WEST+x+0.5, NORTH-y-0.5, f"{z:.2f}"])
    return data.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--import-tile", type=Path)
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.import_tile:
        import_tile(args.import_tile)
    vals = load_grid()
    if CSV.read_text("ascii") != profiles(vals):
        raise ValueError("Profiles have drifted from the archived heights")
    for name, line in LINES.items():
        s = list(samples(vals, line))
        print(f"{name} | {s[-1][0]:.2f} m plan | {s[0][3]:.2f} -> {s[-1][3]:.2f} m ODN "
              f"| net {s[-1][3]-s[0][3]:+.2f} m | low {min(v[3] for v in s):.2f} m")


if __name__ == "__main__":
    main()
