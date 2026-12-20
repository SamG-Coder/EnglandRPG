"""Score individual orthographic kernels against deterministic native replays."""
import json
import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np

from films import OUT, Y, report, ground_truth, read, display, require, png
from score import mae, masks_for_room, mean_rows, areas, groups
from base_check import verify, LABELS
from edge_build import LABEL
from score_focus import alpha


@lru_cache(None)
def masks():
    return masks_for_room(report(OUT/"ortho-focus"),Path("D:/BlenderCLR/install/blender.shared"))


def score(case, variants, quiet=False, matched=False):
    control = OUT/{"focus":"ortho-focus","response":"third-response"}.get(case,f"second-{case}")
    base = report(control)
    rows = {}
    for v in variants:
        d = OUT/f"{v}-{case}"
        run = report(d)
        meta = read(d/"provenance.json")
        method = run["reconstruction"]
        require(method in (LABELS[0],LABEL,LABELS[2],"[3] Orthographic - base only - one pass","DLSS 4.5 Quality"), "unsupported control")
        verify(run,base,method)
        for key in ("runtime","args"):
            require(meta[key]==read(control/"provenance.json")[key],"unmatched "+key)
        ms = np.array([f["ms"][:5] for f in run["frames"]])
        costs = {}
        for name,elapsed in [("all",ms[min(24,len(ms)//3):]),("motion",ms[180:] if case=="focus" else ms)]:
            costs[name] = dict(median=float(np.median(elapsed[:,4])), trace=float(np.median(elapsed[:,1])),
                               reconstruct=float(np.median(elapsed[:,2])),p95=float(np.percentile(elapsed[:,4],95)))
        rows[v]=dict(case=case,method=method,provenance=meta,timing=costs,frames={})
    if matched:
        # Both keys share the same upstream trace and filters. A second
        # frozen control is still scored independently for regressions.
        require(len(variants)>=2 and rows[variants[0]]["method"]==LABELS[0],"expected Quality key")
        meta=rows[variants[0]]["provenance"]
        for name in variants[1:]:
            p=rows[name]["provenance"]
            require(rows[name]["method"]==LABEL,"expected orthographic key")
            for field in ("binary","traceHash","waveletHash","reprojectHash","args","runtime"):
                require(p.get(field)==meta.get(field),"changed input "+field)
    last={}
    for k in base["keyframes"]:
        target, links = ground_truth(base,case,k,"first")
        goal = display(target,base["frames"][k]["multiplier"])
        if case=="focus":
            mask=alpha(control,k,"parallel")>0
        for v in variants:
            d = OUT/f"{v}-{case}"
            image=png(d/f"{k:05}.png")
            if rows[v]["method"]==LABELS[0] and not matched:
                require(np.array_equal(image,png(control/f"{k:05}.png")), "NGX drift")
            delta=image-goal
            y=delta@Y
            m=dict(mae=mae(delta),gradient=.5*(mae(np.diff(y,axis=0))+mae(np.diff(y,axis=1))))
            step=report(d)["frames"][k]
            if "meter" in step and rows[v]["method"]==LABEL:
                m.update(probes=step["meter"]["probes"],active=step["meter"]["active"])
            for name,reg in areas(case,k,goal).items():
                m[name]=mae(delta[reg])
            if case=="focus":
                m["selected"]=mae(delta[mask])
                m["sel_grad"]=.5*(mae(np.diff(y,axis=0)[mask[:-1]])+mae(np.diff(y,axis=1)[mask[:,:-1]]))
            if v in last and last[v][0]==k-1:
                diff=delta-last[v][1]
                m["temporal"]=mae(diff)
                if case=="focus":
                    m["selected_temporal"]=mae(diff[mask | prev_mask])
                for name,reg in areas(case,k,goal).items():
                    m[name+"_temporal"]=mae(diff[reg])
            if case in ("room","focus") and k in masks():
                roi,reveal,cover=masks()[k]
                m.update(reveal=mae(y[roi][reveal]),cover=mae(y[roi][cover]))
            last[v]=k,delta
            rows[v]["frames"][k]=m
        if case=="focus":
            prev_mask=mask
    for v,r in rows.items():
        r["summary"] = {k:mean_rows([r["frames"][i] for i in ids]) for k,ids in groups(case,base["keyframes"]).items()}
        d=OUT/f"{v}-{case}"
        (d/"edge.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
        if not quiet:
            print(v,case, "GPU",*[round(r["timing"]["motion"][t],3) for t in ("median","p95","trace","reconstruct")],
                  {k:round(x,3) for k,x in r["summary"]["all"].items()},flush=True)
    return rows


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("case")
    cli.add_argument("variants",nargs="+")
    args=cli.parse_args()
    score(args.case,args.variants)
