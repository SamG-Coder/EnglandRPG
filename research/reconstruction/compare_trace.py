"""Verify the general trace optimization in scene-linear space and on display."""
import argparse
import json
import numpy as np

from films import OUT, report, read, png, require
from base_check import verify


def compare(a,b,case):
    folders = [OUT/f"{label}-{case}" for label in (a,b)]
    r,other = map(report,folders)
    verify(other,r,r["reconstruction"])
    data = [read(d/"provenance.json") for d in folders]
    for field in ("binary","runtime","args","shader","raw","metrics"):
        require(data[0][field]==data[1][field],field)
    require(data[0]["raw"] and data[0]["trace"] in (None,"") and data[1]["traceHash"],"unexpected input")
    w,h=r["render_size"]
    frames={}
    for k in r["keyframes"]:
        counter=r["frames"][k]["rays"]
        require(counter==other["frames"][k]["rays"] and counter is not None,"ray count mismatch")
        paths=[d/f"{k:05}.base" for d in folders]
        require(all(p.stat().st_size==64*w*h for p in paths),"bad analysis frame")
        x,y=[np.memmap(p,dtype="<u4",mode="r",shape=(4,w*h,4)) for p in paths]
        # The first buffer is the raw Monte Carlo estimator. The second
        # contains the filtered image. Hit data and geometry are bit fields.
        for slot in (0,2,3):
            require(np.array_equal(x[slot],y[slot]),f"trace changed at {case} {k} slot {slot}")
        filt=np.abs(x[1].view("<f4")-y[1].view("<f4"))
        require(np.isfinite(filt).all(),"nonfinite filter")
        p,q=[png(d/f"{k:05}.png") for d in folders]
        diff=np.abs(p.astype("i2")-q)
        frames[k]=dict(rays=counter,filter_max=float(filt.max()),display_max=int(diff.max()),
                       changed_pixels=int(np.count_nonzero(diff.any(-1))))
    timing={}
    for series,run in [(a,r),(b,other)]:
        arr=np.array([f["ms"] for f in run["frames"]][min(24,len(run["frames"])//3):])
        timing[series] = {"trace":float(np.median(arr[:,1])),"gpu":float(np.median(arr[:,4]))}
    return dict(input=[w,h],output=[r["width"],r["height"]],timing=timing,
                method=r["reconstruction"],native=a,candidate=b,
                binary=data[0]["binary"],trace=data[1]["traceHash"],raw_and_guides_exact=True,
                changed_pixels=sum(x["changed_pixels"] for x in frames.values()),
                display_max=max(x["display_max"] for x in frames.values()),frames=frames)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--prefix",default="verify")
    p.add_argument("--variant",default="generalC")
    p.add_argument("--cases",nargs="+",default=["size2160","glass","thorn","oak"])
    args=p.parse_args()
    require(args.prefix.isalnum() and args.variant.isalnum(),"unexpected path")
    out={}
    for case in args.cases:
        r=compare(args.prefix+"native",args.prefix+args.variant,case)
        out[case]=r
        print(case,len(r["frames"]),"exact raw, counts, hits and geometry",
              r["changed_pixels"],"changed display pixels, max",r["display_max"],flush=True)
    (OUT/f"{args.prefix}-comparison.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
