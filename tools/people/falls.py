"""Show recorded falls in the game, rendered offscreen.

    python tools/people/falls.py EXECUTABLE RESIDENT_JSON ROUTES NEW_FOLDER [names ...]

ROUTES is the folder written by the ignored test record_falls_in_the_village
in src/people/fall/review.rs. Every fall becomes a strip of ten frames cut
around the man, and its full frames are kept. With --movies each fall also
becomes an MP4. Give two folders of strips to --against to put the same
falls of two builds above each other.
"""

import argparse
import json
import subprocess
from pathlib import Path

from look import command
from PIL import Image, ImageDraw, ImageFont

COLUMNS = 10
# Standing before the fall, so that the picture and the cloth have settled.
HOLD = 72


def pick(raw, key, size, target):
    """Save one picture out of the raw frames of a film."""
    frame = size[0] * size[1] * 4
    with raw.open("rb") as stream:
        stream.seek(key * frame)
        picture = Image.frombytes("RGBA", size, stream.read(frame))
    picture.convert("RGB").save(target)


def strip(folder, name, keys, first, cut):
    """Ten moments of one fall, cut from the middle of the full frame."""
    page = Image.new("RGB", (COLUMNS * cut // 2, cut // 2))
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default(18)
    for x, key in enumerate(keys):
        picture = Image.open(folder / f"{name}-{x}.png").convert("RGB")
        left, top = (picture.width - cut) // 2, (picture.height - cut) // 2
        small = picture.crop((left, top, left + cut, top + cut)).resize((cut // 2, cut // 2))
        page.paste(small, (x * cut // 2, 0))
        when = (key - first - HOLD) / 60
        draw.text((x * cut // 2 + 6, 4), f"{name}  {when:.2f} s", fill="white", font=font,
                  stroke_width=2, stroke_fill="black")  # fmt: skip
    page.save(folder / f"{name}.jpg", quality=92)


def render(args, folder, names, movie):
    route, keys, spans = [], [], {}
    for name in names:
        steps = json.loads((args.routes / f"{name}.json").read_text())
        first, fall = len(route), len(steps) - HOLD - 1
        # Closer together at the start, where most of the movement is.
        picks = [HOLD + round(fall * (k / (COLUMNS - 1)) ** 1.35) for k in range(COLUMNS)]
        spans[name] = (first, len(steps), [first + k for k in picks])
        keys += spans[name][2]
        route += steps
    folder.parent.mkdir(parents=True, exist_ok=True)
    plan = folder.with_suffix(".route.json")
    plan.write_text(json.dumps(route, separators=(",", ":")))
    size = (args.width, args.height)
    line = command(args.executable.resolve(), args.resident.resolve(), folder, keys, *size, False)
    if movie:
        at = line.index("--keyframes")
        del line[at : at + 2]
    try:
        subprocess.run(line, cwd=args.project, check=True)
    finally:
        plan.unlink()
    return spans


def film(raw, target, first, count, size):
    """Encode one fall from the raw frames of all of them."""
    frame = size[0] * size[1] * 4
    line = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
            "-s", f"{size[0]}x{size[1]}", "-r", "60", "-i", "-",
            "-pix_fmt", "yuv420p", "-crf", "17", str(target)]  # fmt: skip
    encoder = subprocess.Popen(line, stdin=subprocess.PIPE)
    with raw.open("rb") as stream:
        # From a moment before the fall, once the picture is steady.
        stream.seek((first + HOLD - 30) * frame)
        for _ in range(count - HOLD + 30):
            encoder.stdin.write(stream.read(frame))
    encoder.stdin.close()
    if encoder.wait():
        raise RuntimeError(f"ffmpeg could not write {target}")


def against(before, after, sheet):
    names = [p.name for p in sorted(before.glob("*.jpg")) if (after / p.name).exists()]
    if not names:
        raise ValueError("The two folders share no strips")
    pairs = [[Image.open(d / n) for d in (before, after)] for n in names]
    page = Image.new("RGB", (pairs[0][0].width, sum(a.height + b.height + 12 for a, b in pairs)))
    y = 0
    for pair in pairs:
        for picture in pair:
            page.paste(picture, (0, y))
            y += picture.height
        y += 12
    page.save(sheet, quality=92)
    print(sheet, ", ".join(names))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("executable", type=Path)
    p.add_argument("resident", type=Path)
    p.add_argument("routes", type=Path)
    p.add_argument("folder", type=Path, nargs="?")
    p.add_argument("names", nargs="*")
    p.add_argument("--project", type=Path, default=Path("."), help="checkout with out/holding")
    p.add_argument("--movies", action="store_true", help="also one MP4 a fall, needs ffmpeg")
    p.add_argument("--against", action="store_true", help="BEFORE AFTER SHEET.jpg")
    p.add_argument("--cut", type=int, help="pixels cut from the middle, the full height if left out")
    p.add_argument("--width", type=int, default=2560)
    p.add_argument("--height", type=int, default=1440)
    args = p.parse_args()
    if args.against:
        return against(args.executable, args.resident, args.routes)
    folder = args.folder.resolve()
    if folder.exists():
        p.error(f"choose a new folder. {folder} already exists")
    names = args.names or [r.stem for r in sorted(args.routes.glob("*.json"))]
    spans = render(args, folder, names, args.movies)
    raw, size = folder / "preview.rgba", (args.width, args.height)
    for name, (first, count, keys) in spans.items():
        for k, key in enumerate(keys):
            target = folder / f"{name}-{k}.png"
            if args.movies:
                pick(raw, key, size, target)
            else:
                (folder / f"{key:05}.png").rename(target)
        strip(folder, name, keys, first, args.cut or args.height)
        if args.movies:
            film(raw, folder / f"{name}.mp4", first, count, size)
    # A raw second at full size takes almost a gigabyte.
    raw.unlink(missing_ok=True)
    print(folder)


if __name__ == "__main__":
    main()
