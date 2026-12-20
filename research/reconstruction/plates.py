"""Render contact sheets of native linear results. No interpolation in a crop."""
import argparse
from PIL import Image, ImageDraw, ImageFont
import numpy as np

from films import OUT, METHODS, display, ground_truth, read_method, validate_live

CROPS = {
    "quick": [(59, (300, 350)), (88, (300, 350))],
    "room": [(59, (300, 350)), (198, (286, 365)), (120, (326, 350)), (480, (1130, 520))],
    "panels": [(107, (300, 350)), (109, (300, 350)), (113, (300, 350))],
    "glass": [(19, (230, 110)), (22, (230, 110))],
    "embers": [(149, (1140, 520)), (153, (1140, 520))],
    "thorn": [(55, (0, 95)), (202, (0, 95))],
    "oak": [(175, (1280, 0)), (162, (1280, 0))],
    "check": [(86, (300, 350)), (89, (300, 350))],
}


def sheet(series, case, refs):
    folder = OUT/f"{series}-{case}"
    r = validate_live(folder)
    w, h = 304, 206
    plate = Image.new("RGB", ((w+3)*5+1, 42+len(CROPS[case])*(h+98)), "#121820")
    draw = ImageDraw.Draw(plate)
    font = ImageFont.truetype("segoeui.ttf", 17)
    for j, title in enumerate(["Linear reference", "DLSS 4.5 Quality", "Spatial", "Gather", "Resolve"]):
        draw.text((9+j*(w+3), 8), title, font=font)
    for n, (k, (x,y)) in enumerate(CROPS[case]):
        dst = 42+n*(h+98)
        linear, links = ground_truth(r, case, k, refs)
        target = display(linear, r["frames"][k]["multiplier"])
        for j, method in enumerate(("ref", *METHODS)):
            rgb = target if not j else read_method(folder, r, k, method)[1]
            crop = np.s_[y:y+h, x:x+w]
            a = rgb[crop]
            delta = np.abs(a-target[crop])
            xx = 2+j*(w+3)
            plate.paste(Image.fromarray(a.round().astype("u1")), (xx, dst))
            band = np.clip(delta[h//2-30:h//2+30]*6, 0, 255)
            plate.paste(Image.fromarray(band.astype("u1")), (xx, dst+h+2))
            title = (f"{case}   {k}    {sum(v[-1] for v in links)} spp" if not j else
                     f"Crop MAE   {delta.mean():.3f}")
            draw.text((xx+6,dst+h+65), title, font=font, fill="#afc5d9")
    plate.save(OUT/f"{series}-{case}.png")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("series")
    p.add_argument("cases", nargs="+", choices=CROPS)
    p.add_argument("--refs", default="first")
    args = p.parse_args()
    for name in args.cases:
        sheet(args.series, name, args.refs)
