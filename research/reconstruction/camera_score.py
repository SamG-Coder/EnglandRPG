"""Compare produced Studio output to independent film, with and without motion compensation."""
import argparse, json, sys
import numpy as np
from films import OUT, Y, read, report, ground_truth, display, png, require
from camera_masks import GEOM, CONTRAST, TRACK, REVEAL, GRID, identity, directory
from camera_plan import N, spec, all_keys
from base_check import verify, LABELS
from edge_build import LABEL
from score import mae, mean_rows


def validate(case,method,base):
    # "Tune" is the exact same replay with fewer retained PNGs.
    root=OUT/f"{method}-{case}"
    if not root.is_dir() and case.startswith("camTune"):
        root=OUT/f"{method}-{case.replace('Tune','Move')}"
    r=report(root)
    b=report(base)
    require(r["reconstruction"] in (LABELS[0],LABEL),"unexpected reconstruction")
    want=all_keys(spec(case))
    require(set(want)<=set(r["keyframes"]) and set(want)<=set(b["keyframes"]),"missing poses")
    verify(dict(r,keyframes=want),dict(b,keyframes=want),r["reconstruction"])
    p=read(root/"provenance.json")
    control=read(base/"provenance.json")
    require(control["runtime"]==p["runtime"] and p["args"]==read(OUT/f"{root.name.split('-')[-1]}.job.json")["args"],
            "unmatched DLL or command")
    require(abs(r["exposure"]-2.3)<1.e-5 and [r[k] for k in
            ("seed","samples","depth","primary_nee","bounce_nee")]==[1,1,10,2,1],"wrong sample budget")
    require(r["mode"]=="Movie" and r["temporal"] and not r["filter"] and r["curve"]=="filmic","wrong replay")
    metrics=np.array([row["ms"] for row in r["frames"]]).reshape(-1,N,len(r["frames"][0]["ms"]))[:,8:,:]
    times=metrics[:,:,4]
    clock=dict(gpu_median=float(np.median(times)),gpu_p95=float(np.percentile(times,95)),
               base=float(np.median(metrics[:,:,1])),post=float(np.median(metrics[:,:,2]+metrics[:,:,3])),
               count=times.size)
    return root,dict(name=r["reconstruction"],timing=clock,provenance=p,frames={},groups={})


def compare(mask,rgb,goal,y,last,quick):
    """Errors in display codes. Gather from previous signed error, never raw colour."""
    h,w=y.shape
    idx=mask["indices"]
    flags=mask["flags"]
    brightness=rgb@Y
    diff=brightness-y
    point=diff.ravel()[idx]
    edge=(flags&GEOM)!=0
    texture=(flags&CONTRAST)!=0
    out=dict(geometry=mae(point[edge]),contrast=mae(point[texture]),
             luma=mae(diff),large=float(np.mean(np.abs(point[edge])>20.)))
    if not quick:
        out["rgb"]=mae(rgb-goal)
    if np.any(flags&REVEAL):
        new=(flags&REVEAL)!=0
        out.update(reveal=mae(point[new]),reveal_count=int(new.sum()))
    # Signed edge step versus its reference. Excess blur and overshoot both cost.
    ce=idx[texture]
    ce=ce[(ce%w<w-1)&(ce<w*(h-1))]
    a=np.concatenate([ce,ce])
    b=np.concatenate([ce+1,ce+w])
    sign=y.ravel()[a]-y.ravel()[b]
    pick=abs(sign)>=15.
    slope=(brightness.ravel()[a]-brightness.ravel()[b])[pick]
    ref=sign[pick]
    out["slope_error"]=mae(slope-ref)
    out["contrast_ratio"]=float((slope*np.sign(ref)).sum()/abs(ref).sum())
    if last is not None:
        valid=(flags&TRACK)!=0
        addr=mask["addr"]
        weights=mask["weights"].astype("f4")
        require(len(addr)==valid.sum() and weights.shape==(len(addr),4),"invalid correspondence")
        prev=sum(last.ravel()[addr+offset]*weights[:,i] for i,offset in enumerate((0,1,w,w+1)))
        dt=np.abs(point[valid]-prev)
        geom=dt[edge[valid]]
        strong=dt[texture[valid]]
        out.update(flicker=float(geom.mean()),flicker95=float(np.percentile(geom,95)),
                   flicker_large=float(np.mean(geom>15.)),tracked=int(len(geom)),
                   flicker_detail=float(strong.mean()),field=float(dt[(flags[valid]&GRID)!=0].mean()),
                   temporal=mae(diff-last))
    return out,diff


def summary(results):
    keys=["luma","geometry","contrast","flicker","flicker95","flicker_detail","field",
          "temporal","slope_error","contrast_ratio","reveal","flicker_large"]
    print("method gpu_med gpu_p95"," ".join(keys))
    for method,d in results.items():
        print(method,*(round(d["timing"][k],3) for k in ["gpu_median","gpu_p95"]),
              *(round(d["summary"].get(k,0.),4) for k in keys),flush=True)


def run(case,methods,control,quick):
    base=OUT/f"{control}-{case.replace('Tune','Move')}"
    r=report(base)
    require(r["reconstruction"]==LABELS[0],"missing DLSS control")
    result=dict(case=case,size=[r["width"],r["height"]],input=r["render_size"],device=r["device"],
                driver=r["driver_raw"],skip_per_segment=8,reference={},methods={})
    roots={}
    for m in methods:
        roots[m],result["methods"][m]=validate(case,m,base)
    for name,keys in spec(case).items():
        last={}
        for k in keys:
            with np.load(directory(case)/f"{k}.npz") as src:
                mask=dict(src)
            require(identity(r,case,k)==mask["id"].item(),"stale geometry")
            raw,links=ground_truth(r,case,k,"native")
            result["reference"][k]=links
            require(len(links)==1 and links[0][-1]==256,"wrong reference")
            goal=display(raw,np.exp2(np.float32(r["exposure"])))
            del raw
            y=goal@Y
            if quick: del goal
            for m in methods:
                rgb=png(roots[m]/f"{k:05}.png")
                rec,last[m]=compare(mask,rgb,None if quick else goal,y,last.get(m),quick)
                result["methods"][m]["frames"][k]=rec
            if not quick: del goal
        for m,d in result["methods"].items():
            d["groups"][name]=mean_rows([d["frames"][k] for k in keys])
        print(name,"geometry / flicker / texture flicker",
              ", ".join(f"{m} "+"/".join(f"{d['groups'][name][key]:.3f}" for key in
              ["geometry","flicker","flicker_detail"]) for m,d in result["methods"].items()),flush=True)
    for d in result["methods"].values(): d["summary"]=mean_rows(list(d["frames"].values()))
    summary(result["methods"])
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("case")
    p.add_argument("methods",nargs="+")
    p.add_argument("--base",default="stock1")
    p.add_argument("--name",default="comparison")
    p.add_argument("--quick",action="store_true")
    args=p.parse_args()
    require(args.name.isalnum() and args.case.isalnum(),"bad label")
    data=run(args.case,args.methods,args.base,args.quick)
    (OUT/f"{args.name}-{args.case}-scores.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
