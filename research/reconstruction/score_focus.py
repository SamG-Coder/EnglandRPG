"""Verify the extra-ray control and compare the same surfaces and reveals."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from films import OUT, Y, MOVING, ground_truth, read_method, report, display, png, require, read
from score import masks_for_room, mae, mean_rows

METHODS = ("dlss", "resolve", "perspective", "parallel")


def alpha(folder, k, m):
    return np.fromfile(folder/f"{k:05}.{m}.f16", "<f2").reshape(900, 1600, 4)[:, :, 3].astype("f4")


def score(series, baseline, library):
    d, nominal = OUT/f"{series}-focus", OUT/f"{baseline}-room"
    r, normal = report(d), report(nominal)
    masks = masks_for_room(r, library)
    require(r["lab_stage_order"] == ["sr_input","spatial","gather","resolve","perspective",
                                    "parallel","dlss"], "wrong pass order")
    for key in ("seed", "samples", "render_size", "width", "height", "device", "reconstruction"):
        require(r[key] == normal[key], f"baseline {key} mismatch")
    rows, prev = {}, {}
    w, h = 272, 188
    plate = Image.new("RGB", (5*(w+4), 44+(h+87)*2), "#121820")
    draw = ImageDraw.Draw(plate)
    font = ImageFont.truetype("segoeui.ttf", 17)
    for j, label in enumerate(["Reference", "DLSS 4.5 Quality", "Resolve", "+ Perspective", "+ Orthographic"]):
        draw.text((j*(w+4)+8, 8), label, fill="#d9ecff", font=font)
    for k in r["keyframes"]:
        frame = r["frames"][k]
        target, links = ground_truth(r, "focus", k, "first")
        goal = display(target, frame["multiplier"])
        raw = alpha(d,k,"parallel")
        hit = raw>0
        require(np.array_equal(hit, alpha(d,k,"perspective")>0) and hit.any(), "mismatched selection")
        require(raw.max()<=257, "bad path count")
        require(np.array_equal(png(d/f"{k:05}.png"), png(nominal/f"{k:05}.png")), "DLSS drift")
        row = dict(links=links, pixels=int(hit.sum()), samples=int(hit.sum())*256,
                   parallel_accepted=float(np.mean(raw[hit]-1)/256),
                   gpu_ms=dict(zip(r["lab_stage_order"],frame["lab_ms"])))
        rows[k] = row
        images = [goal]
        for m in METHODS:
            linear, rgb = read_method(d,r,k,m)
            images.append(rgb)
            if m in ("dlss","resolve"):
                control = read_method(nominal, normal, k, m)[0]
                require(np.array_equal(linear, control), f"{m} linear drift at {k}")
            if m == "resolve":
                base = linear
            if m in ("perspective", "parallel"):
                require(np.array_equal(linear[~hit],base[~hit]),"correction escaped its footprint")
            residual = rgb-goal
            metrics = dict(mae=mae(residual), selected=mae(residual[hit]),
                           selected_linear=mae((linear-target)[hit]))
            if k in masks:
                crop, reveal, cover = masks[k]
                y = residual[crop] @ Y
                change = (previous_goal[crop]-goal[crop]) @ Y
                for name, mask in (("reveal",reveal), ("cover",cover)):
                    metrics[name] = mae(y[mask])
                    use = mask & (np.abs(change)>30)
                    v = change[use]
                    metrics[name+"_prior"] = float((y[use] @ v)/(v @ v))
                metrics["temporal"] = mae((residual-prev[m])[hit | previous_hit])
            prev[m] = residual
            row[m] = metrics
        previous_goal, previous_hit = goal, hit
        if k in (198, 234):
            cx, cy = [int(v.mean()) for v in np.nonzero(hit)[::-1]]
            crop = np.s_[cy-h//2:cy+h//2, cx-w//2:cx+w//2]
            yy = 44+(h+87)*int(k==234)
            for j, img in enumerate(images):
                xx = j*(w+4)+2
                plate.paste(Image.fromarray(img[crop].round().astype("u1")), (xx,yy))
                delta = np.abs(img[crop]-goal[crop])
                band = np.clip(delta[64:120]*6,0,255).astype("u1")
                plate.paste(Image.fromarray(band), (xx,yy+h+1))
                label = f"Frame {k}    1024 spp" if not j else f"Crop MAE   {delta.mean():.3f}"
                draw.text((xx+6,yy+h+58),label,fill="#afc5d9",font=font)
    summary = {m:mean_rows([v[m] for v in rows.values()]) for m in METHODS}
    times = {m:float(np.median([v["gpu_ms"][m] for v in rows.values()])) for m in r["lab_stage_order"]}
    result = dict(summary=summary, gpu_median=times, mean_pixels=float(np.mean([v["pixels"] for v in rows.values()])),
                  acceptance=float(np.mean([v["parallel_accepted"] for v in rows.values()])),
                  frames=rows, provenance=read(d/"provenance.json"))
    (d/"scores.json").write_text(json.dumps(result, allow_nan=False, indent=2)+"\n")
    plate.save(OUT/f"{series}-focus.png")
    print(json.dumps(summary,indent=2), times, result["mean_pixels"], result["acceptance"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("series")
    p.add_argument("--baseline", default="second")
    p.add_argument("--embree", type=Path, default=Path("D:/BlenderCLR/install/blender.shared"))
    a = p.parse_args()
    score(a.series, a.baseline, a.embree)
