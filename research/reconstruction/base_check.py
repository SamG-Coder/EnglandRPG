"""Pair native Studio PNG outputs with the same reference and masks."""
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from films import OUT, Y, display, read, report, png, ground_truth, require, MARKS
from score import areas, groups, mae, mean_rows, masks_for_room
from score_focus import alpha

LABELS = ["[1] DLSS 4.5 Quality", "[2] Perspective tracing + extra paths",
          "[3] Orthographic - base render only"]
NAMES = ["dlss", "perspective", "orthographic"]


def verify(run, original, label):
    require(run["reconstruction"] == label, "wrong key")
    for key in ("width","height","render_size","depth","seed","samples","exposure","filter",
                "primary_nee","bounce_nee","device","driver_raw","scene","curve","sky_coverage",
                "keyframes","power","temporal","display","warmup"):
        require(run[key] == original[key], f"unmatched {key}")
    require(run["render_size"]==[(2*run[k]+1)//3 for k in ("width","height")] and run["samples"]==1, "input budget")
    for a,b in zip(run["frames"],original["frames"],strict=True):
        require(all(a.get(name)==b.get(name) for name in ("axes","step","light","fill")), "pose mismatch")


def check(case, series="base", controls="base"):
    control = OUT/("ortho-focus" if case=="focus" else f"second-{case}")
    base = report(control)
    masks = masks_for_room(base, Path("D:/BlenderCLR/install/blender.shared")) if case in ("focus","room") else {}
    folders = [OUT/f"{controls}1-{case}",OUT/f"{controls}2-{case}",OUT/f"{series}3-{case}"] if case=="focus" else [control,None,OUT/f"{series}3-{case}"]
    labels = LABELS.copy()
    if series != "base":
        labels[2] = "[3] Orthographic - base only - one pass"
    rows, timing, last = {}, {}, {}
    plate = Image.new("RGB",(1500,436),"#131c25")
    draw = ImageDraw.Draw(plate)
    font = ImageFont.truetype("segoeui.ttf",20)
    sub = ImageFont.truetype("segoeui.ttf",16)
    builds = {}
    for j,d in enumerate(folders):
        if d is None or d==control:
            continue
        run = report(d)
        verify(run,base,labels[j])
        revision = "Base" if (series if j==2 else controls)=="base" else "Motion"
        binary = hashlib.sha256((OUT/f"ReconstructionStudio{revision}.exe").read_bytes()).hexdigest().upper()
        provenance = read(d/"provenance.json")
        require(provenance["binary"]==binary,"stale Studio image")
        require(provenance["args"]==read(control/"provenance.json")["args"],"different arguments")
        builds[NAMES[j]] = dict(series=d.name, binary=binary, runtime=provenance["runtime"])
        require(read(d/"provenance.json")["runtime"]==read(control/"provenance.json")["runtime"],
                "runtime mismatch")
        ms = [f["ms"][4] for f in run["frames"][24:]]
        timing[NAMES[j]] = dict(median=float(np.median(ms)),p95=float(np.percentile(ms,95)))
    for k in base["keyframes"]:
        target, links = ground_truth(base,case,k,"first")
        goal = display(target,base["frames"][k]["multiplier"])
        row = dict(reference=links)
        rows[k]=row
        if case=="focus":
            # Use the original moving-surface mask only to score the result.
            mask=alpha(control,k,"parallel")>0
        for j,d in enumerate(folders):
            if d is None:
                continue
            image=png(d/f"{k:05}.png")
            if j==0 and d!=control:
                require(np.array_equal(image,png(control/f"{k:05}.png")),"control drift")
            delta = image-goal
            entry = dict(mae=mae(delta))
            for label,region in areas(case,k,goal).items():
                entry[label]=mae(delta[region])
            if target.max()==0:
                entry["dark_max"]=int(image.max())
            if case=="focus":
                entry["selected"]=mae(delta[mask])
            if j in last and last[j][0]==k-1:
                diff=delta-last[j][1]
                entry["temporal"]=mae(diff)
                if case=="focus":
                    entry["selected_temporal"]=mae(diff[mask | previous_mask])
            last[j]=k,delta
            if k in masks:
                crop,reveal,cover=masks[k]
                y=delta[crop] @ Y
                entry.update(reveal=mae(y[reveal]),cover=mae(y[cover]))
            row[NAMES[j]]=entry
            if case=="focus" and k==198:
                x=500*j
                draw.text((x+20,12),labels[j],font=font,fill="#f7f7f8")
                tile=Image.fromarray(image[372:552,348:588]).resize((480,360),Image.Resampling.NEAREST)
                plate.paste(tile,(x+10,46))
                draw.text((x+20,409),"Frame 198    /    2× nearest    /    1600 × 900",font=sub,fill="#b7ccde")
        if case=="focus":
            previous_mask=mask
    subsets=groups(case,base["keyframes"])
    summary={name:{m:mean_rows([rows[k][m] for k in keys]) for m in NAMES if m in rows[keys[0]]}
             for name,keys in subsets.items()}
    result=dict(builds=builds, timing=timing,summary=summary, frames=rows)
    (OUT/f"{series}-{case}.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    if case=="focus":
        plate.save(OUT/f"{series}-compare.png")
    print(case,timing,summary)
    return result


if __name__ == "__main__":
    focus=check("focus")
    room=check("room")
    smoke=(OUT/"base-smoke.log").read_text(encoding="utf-8-sig").split("WSI ")[0]
    require(smoke.count("SWITCH ")==6 and smoke.count("PRESENT ")==7,"hidden Studio switch test")
    evidence=dict(smoke=smoke.splitlines(),focus=focus,room=room["summary"])
    for case in ("check","glass","panels","embers","thorn","oak"):
        if (OUT/f"base3-{case}"/"report.json").exists():
            evidence[case]=check(case)["summary"]
    Path(__file__).with_name("base-results.json").write_text(json.dumps(evidence,indent=2,allow_nan=False)+"\n")
