"""Matched native size sweep. Masks are computed from 4x4 Embree silhouettes."""
import argparse
import json
from pathlib import Path

import numpy as np

from films import OUT, DYN, Y, read, report, ground_truth, display, png, require
from base_check import verify, LABELS
from score import mae, mean_rows
from edge_build import LABEL
from sizes import SIZES, PAIRS, GROUPS


def geometry(r):
    import check_jug_motion as test
    # The existing mesh test uses module dimensions. Limit changes to
    # this single-threaded process and restore them before returning.
    old = test.WIDTH,test.HEIGHT
    try:
        test.WIDTH,test.HEIGHT = r["width"],r["height"]
        require(all(r["frames"][k]["axes"]==r["frames"][179]["axes"] for pair in PAIRS[1:3] for k in pair),
                "invalid fixed-camera mask")
        return test.silhouettes(Path(r["scene"]),r["frames"][179]["axes"],read(DYN/"motion.json"),
                                Path("D:/BlenderCLR/install/blender.shared"))
    finally:
        test.WIDTH,test.HEIGHT=old


def level(height, methods):
    case=f"size{height}"
    folders=[OUT/f"{m}-{case}" for m in methods]
    base=report(folders[0])
    require(base["reconstruction"]==LABELS[0] and base["height"]==height and base["width"]==SIZES[height],
            "expected matching DLSS baseline")
    require(base["keyframes"]==[k for pair in PAIRS for k in pair],"wrong retained frames")
    roi,mask=geometry(base)
    result=dict(size=[base["width"],height],input=base["render_size"],device=base["device"],
                driver=base["driver_raw"],discard=24,methods={},reference={})
    for method,d in zip(methods,folders):
        run=report(d)
        require(run["reconstruction"] in (LABELS[0],LABEL),"unexpected reconstruction")
        verify(run,base,run["reconstruction"])
        provenance=read(d/"provenance.json")
        for key in ("runtime","args"):
            require(provenance[key]==read(folders[0]/"provenance.json")[key],key)
        timings=np.array([row["ms"] for row in run["frames"]])
        stats={}
        for group,segment in [("all",timings[24:]),("shake",timings[60:120]),
                              ("object",timings[180:270]),("combined",timings[270:])]:
            stats[group]=dict(median=float(np.median(segment[:,4])),p95=float(np.percentile(segment[:,4],95)),
                              trace=float(np.median(segment[:,1])),reconstruct=float(np.median(segment[:,2])))
        result["methods"][method]=dict(timing=stats,method=run["reconstruction"],frames={},provenance=provenance)
    for name,(a,b) in zip(GROUPS,PAIRS):
        last={}
        for k in (a,b):
            raw,src=ground_truth(base,case,k,"native")
            result["reference"][k]=src
            spp=128 if height==4320 else 256
            require(base["frames"][k]["step"]["gain"] is None and len(src)==1 and src[0][-1]==spp,"reference drift")
            goal=display(raw,np.exp2(np.float32(base["exposure"])))
            del raw
            for method,d in zip(methods,folders):
                pixels=png(d/f"{k:05}.png")
                if method!=methods[0] and report(d)["reconstruction"]==LABELS[0]:
                    require(np.array_equal(pixels,png(folders[0]/f"{k:05}.png")),"DLSS control changed")
                delta=pixels-goal
                row=dict(mae=mae(delta))
                if k==b:
                    change=delta-last[method]
                    row["temporal"]=mae(change)
                if name in ("outbound","return"):
                    obj=mask[k]>0
                    row["object"]=mae(delta[roi][obj])
                    partial=(mask[k]>0)&(mask[k]<16)
                    row["rim"]=mae(delta[roi][partial])
                    if k==b:
                        row["object_temporal"]=mae(change[roi][obj|(mask[a]>0)])
                        y=delta[roi]@Y
                        row["reveal"]=mae(y[(mask[a]>=15)&(mask[b]<=1)])
                        row["cover"]=mae(y[(mask[a]<=1)&(mask[b]>=15)])
                result["methods"][method]["frames"][k]=row
                if k==a: last[method]=delta
    for method,r in result["methods"].items():
        r["summary"]=mean_rows(list(r["frames"].values()))
        for group,pair in zip(GROUPS,PAIRS):
            r[group]=mean_rows([r["frames"][k] for k in pair])
        print(height,method,"GPU",round(r["timing"]["all"]["median"],3),
              {k:round(x,3) for k,x in r["summary"].items()},"shake",round(r["shake"]["mae"],3),
              "combined",round(r["combined"]["mae"],3),flush=True)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("methods",nargs="+")
    p.add_argument("--height",type=int,nargs="+",default=[n for n in SIZES if n<=2160])
    p.add_argument("--name",default="sizes")
    args=p.parse_args()
    require(args.name.isalnum(),"bad output name")
    table={}
    for size in args.height:
        table[size]=level(size,args.methods)
        (OUT/(args.name+"-scores.json")).write_text(json.dumps(table,indent=2,allow_nan=False)+"\n")
