"""Fixed-exposure step responses measured in scene-linear RGB, before display."""
from pathlib import Path
import json
import sys
import numpy as np

from films import OUT, read, report, ground_truth, require, Y
from base_check import verify, LABELS
from edge_build import LABEL


def assess(series, case, quiet=False):
    d = OUT/f"{series}-{case}"
    r = report(d)
    base = OUT/f"light1-{case}"
    baseline = report(base)
    label = r["reconstruction"]
    require(label in [LABELS[0],LABELS[2],LABEL], "unexpected method")
    verify(r,baseline,label)
    for key in ("args","runtime","metrics"):
        require(read(d/"provenance.json")[key]==read(base/"provenance.json")[key],key)
    require(r["width"]==1600 and r["height"]==900, "expected 50px blocks")
    frames = r["frames"]
    ref = {}
    def state(i):
        step = frames[i]["step"]
        return tuple(step["lamps"]+[step["fire_power"]])
    for i in r["keyframes"]:
        if state(i) not in ref:
            target,_ = ground_truth(baseline,case,i,"first")
            ref[state(i)] = target.reshape(18,50,32,50,3).sum((1,3),dtype="f8").reshape(-1,3)
    rows = {}
    for k in r["keyframes"]:
        new = state(k)
        start = k
        while start>0 and state(start-1)==new: start-=1
        if start==0: continue
        before = state(start-1)
        require(not frames[start]["step"]["cut"],"unexpected hard cut")
        old = ref[before]
        want = ref[new]
        delta = want-old
        meter = frames[k]["meter"]
        recorded = np.asarray(meter["sum_rgb"],dtype="f8")
        total = float(np.sum(np.abs(delta)))
        require(total>0 and np.isfinite(recorded).all(), "unmeasurable step")
        direction = "on" if not old.any() else ("off" if not want.any() else
                    ("brighter" if want.sum()>old.sum() else "dimmer"))
        reach = float(((recorded-old)*delta).sum()/(delta*delta).sum())
        error = float(np.abs(recorded-want).sum()/total)
        # Secondary view reduces weighting of bright sources by using block
        # luminance, measuring the step seen on indirectly lit surfaces too.
        a,b,c = (x@Y for x in (old,want,recorded))
        mask = (np.abs(b-a)>np.max(np.abs(b-a))*.001)
        ratios = (c[mask]-a[mask])/(b[mask]-a[mask])
        rows[k] = dict(start=start,age=k-start,direction=direction,before=before,after=new,
                       reach=reach,relative_error=error,median_block=float(np.median(ratios)),
                       p10_block=float(np.percentile(ratios,10)),peak=meter["peak"])
    summary={}
    for direction in ("on","off","brighter","dimmer"):
        events=[(k,row) for k,row in rows.items() if row["direction"]==direction and row["age"]==0]
        if not events: continue
        t90=[]
        for start,event in events:
            consecutive=[]
            for age in range(4):
                if start+age not in rows or rows[start+age]["start"]!=start: break
                consecutive.append(rows[start+age]["reach"])
            t90.append(next((i for i,x in enumerate(consecutive) if x>=.9),None))
        s = {name:float(np.mean([row[name] for _,row in events]))
             for name in ("reach","relative_error","median_block","p10_block")}
        s.update(n=len(events),first90_frames=t90,min_reach=min(row["reach"] for _,row in events),
                 max_peak=max(row["peak"] for _,row in events))
        summary[direction]=s
        if not quiet:
            print(series,case,direction,"n",s["n"],"mean / worst / err / block / p10",
                  *[round(s[name]*100,2) for name in ("reach","min_reach","relative_error","median_block","p10_block")],
                  "90%",t90,"peak",round(s["max_peak"],7))
    result=dict(summary=summary,events=rows,provenance=read(d/"provenance.json"))
    (d/"response.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result


if __name__=="__main__":
    for series in sys.argv[1:]:
        for case in ("pulse","spark"):
            if (OUT/f"{series}-{case}/provenance.json").is_file(): assess(series,case)
