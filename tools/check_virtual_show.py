"""Show matched frames from a virtual walk, using the native display bytes."""

from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess

import numpy as np

from check_motion import Film, matched
from check_room import check


def frame(film, i):
    if film.analysis:
        # Top-down display recorded immediately after four float4 buffers.
        display = np.fromfile(film.path/f"{i:05}.bin", "u1", offset=film.w*film.h*64)
        return display.reshape(film.h, film.w, 4)[..., :3]
    # Reference films contain linear radiance only. Same exposure and transfer.
    rgb = np.clip(film.load(i)[0, ..., :3], 0., 1.)
    value = np.where(rgb < .0031308, rgb*12.92, 1.055*rgb**(1/2.4)-.055)
    return np.rint(value*255).astype('u1')


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("scene", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("labels", nargs="+")
    p.add_argument("--frames", type=int, nargs="+", help="ordered still rows for a PNG")
    args = p.parse_args()
    films = []
    for name in args.labels:
        path = args.scene/name
        mode = json.loads((path/"report.json").read_text(encoding="utf8"))["mode"]
        check(mode in ("Reference", "Analysis"), "unsupported film type")
        films.append(Film(path, mode))
    for f in films:
        matched(films[0], f)
        r = f.report
        check(not r['exposure'] and not r['reinhard'] and not r['display'], "expected standard sRGB")
    args.output.parent.mkdir(exist_ok=True, parents=True)

    def row(i):
        return np.concatenate([frame(f, i) for f in films], axis=1)

    if args.frames:
        from PIL import Image
        check(args.output.suffix == ".png", "use .png for frame rows")
        Image.fromarray(np.concatenate([row(i) for i in args.frames], axis=0)).save(args.output)
    else:
        check(args.output.suffix == ".mp4", "use .mp4 for motion")
        size = f"{sum(f.w for f in films)}x{films[0].h}"
        command = ["ffmpeg", "-v", "error", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
                   "-s", size, "-framerate", "24", "-i", "-", "-c:v", "libx264",
                   "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", args.output]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            with encoder.stdin:
                for i in range(len(films[0].frames)):
                    encoder.stdin.write(row(i).tobytes())
            check(encoder.wait() == 0, "ffmpeg failed")


if __name__ == "__main__":
    main()
