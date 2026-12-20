"""Compare actual presentation bytes, including both fused shaders, on 8 matched poses."""
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from films import OUT, display, read_method, report, png, ground_truth, read, require
from score import mae, mean_rows
from score_focus import alpha

LABELS = ["[1] DLSS 4.5 Quality", "[2] Perspective tracing", "[3] Orthographic tracing"]


def compare():
    control = OUT/"ortho-focus"
    base = report(control)
    rows, timings = {}, {}
    plate = Image.new("RGB", (1500, 436), "#131c25")
    draw = ImageDraw.Draw(plate)
    font = ImageFont.truetype("segoeui.ttf", 20)
    sub = ImageFont.truetype("segoeui.ttf", 16)
    for k in base["keyframes"]:
        name = f"{k:05}.png"
        target, links = ground_truth(base, "focus", k, "first")
        goal = display(target, base["frames"][k]["multiplier"])
        mask = alpha(control,k,"parallel")>0
        row = dict(reference=links)
        rows[k] = row
        for j, m in enumerate(("dlss", "perspective", "parallel")):
            d = OUT/f"studio{j+1}-focus"
            r = report(d)
            require(r["reconstruction"] == LABELS[j], "incorrect Studio selection")
            require(r["keyframes"] == base["keyframes"], "different frames")
            require(all(f["step"]==g["step"] and f["axes"]==g["axes"] and f["light"]==g["light"]
                        and f["fill"]==g["fill"] for f,g in zip(r["frames"],base["frames"],strict=True)),
                    "different frame inputs")
            for key in ("width","height","render_size","depth","seed","samples","exposure","filter",
                        "primary_nee","bounce_nee","device","driver_raw","scene","curve"):
                require(r[key] == base[key], f"unmatched {key}")
            if m not in timings:
                ms = [f["ms"][4] for f in r["frames"][24:]]
                timings[m] = dict(median=float(np.median(ms)),p95=float(np.percentile(ms,95)),
                                  binary=read(d/"provenance.json")["binary"])
            image = png(d/name)
            if j == 0:
                require(np.array_equal(image,png(control/name)), "native baseline drift")
            prior = read_method(control,base,k,m)[1].round()
            diff = np.abs(image-prior)
            row[m] = dict(mae=mae(image-goal), selected=mae((image-goal)[mask]),
                          control_mae=mae(diff), control_max=float(diff.max()),
                          selected_control_mae=mae(diff[mask]), gt1=int((diff>1.).sum()))
            if k==198:
                x = j*500
                draw.text((x+20,12),LABELS[j],font=font,fill="#f7f7f8")
                tile = Image.fromarray(image[372:552,348:588]).resize((480,360),Image.Resampling.NEAREST)
                plate.paste(tile,(x+10,46))
                draw.text((x+20,409),"Frame 198    /    2× nearest    /    1600 × 900",
                          font=sub,fill="#b7ccde")
    result = dict(timing=timings,frames=rows,summary={m:mean_rows([v[m] for v in rows.values()])
                                                   for m in timings})
    for m in timings:
        result["summary"][m]["control_max"] = max(v[m]["control_max"] for v in rows.values())
    (OUT/"studio-check.json").write_text(json.dumps(result,indent=2)+"\n")
    plate.save(OUT/"studio-compare.png")
    print(timings, result["summary"])


if __name__ == "__main__":
    compare()
