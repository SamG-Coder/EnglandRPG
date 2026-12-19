"""Compare frozen poses of the moving scene against independent Blender renders."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import subprocess

import numpy as np
from check_room import ROOT, check, l2, load_pfm

FIXTURE=ROOT/"fixtures/slit"
HASHES=[
    "38eac5666bd6839d859f52ce195cec512a5fe7e7d3c4e497ff9d5dcace37b66b",
    "21d345701b7ce9c60336afa6b8e1b280fb135cb99aab52591099e31f74c4df5e",
    "942a66ca9bbf3f23da809061badad409a7b47d47ca0c8987597de962c8fbc42d",
]


def trial(exe, work, adapter):
    work.mkdir(exist_ok=True,parents=True)
    results=[]
    for k,digest in enumerate(HASHES):
        path=FIXTURE/f"slit-{k}.pfm"
        check(sha256(path.read_bytes()).hexdigest()==digest, "changed reference")
        ref=load_pfm(path)
        mask=ref.max(2)<1.
        # Exclude the source, but keep its narrow silhouettes as a separate control.
        partial=(ref.max(2)>=1.)&(ref.max(2)<5.)
        raws=[]
        for method in ["refit","build"]:
            output=work/f"pose-{k}-{method}"
            cmd=[str(exe),str(FIXTURE/"slit.json"),"--output",str(output),
                 "--width","384","--batch","4","--phase",str(k/2),"--samples","4096",
                 "--depth","20","--validate","--seed","1"]
            if method=="build": cmd.append("--rebuild")
            if adapter: cmd.extend(["--adapter",adapter])
            proc=subprocess.run(cmd,check=True,text=True,capture_output=True,timeout=240)
            raw=load_pfm(output.with_suffix(".pfm"))
            raws.append(raw)
            frame=l2(raw,ref)
            shaded=l2(raw,ref,mask)
            mean_delta=(raw[mask]-ref[mask]).mean(axis=0)
            results.append(dict(phase=k/2,method=method,device=json.loads(proc.stdout)["device"],
                                frame_l2=frame,shaded_l2=shaded,edge_l2=l2(raw,ref,partial),
                                interior_mean_error=mean_delta.tolist()))
            check(frame<.01 and shaded<.035 and np.abs(mean_delta).max()<.001, str(results[-1]))
        diff=l2(raws[0],raws[1])
        check(diff<.0005,"refit diverges from rebuild")
        results[-1]["vs_refit_l2"]=diff
        print(f"phase {k/2:.1f}  all {frame:.3%}  away from panel {shaded:.3%}  build/refit {diff:.3g}")
    (work/"comparison.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("exe",type=Path)
    p.add_argument("work",type=Path)
    p.add_argument("--adapter")
    a=p.parse_args()
    trial(a.exe.resolve(),a.work.resolve(),a.adapter)
