"""Check the embedded shaders, native 4K evidence and shared tile bounds."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

import numpy as np
from films import OUT, read, report, require
from base_check import verify, LABELS
from edge_build import LABEL
from sizes import SIZES, PROFILE

HERE=Path(__file__).resolve().parent


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def halo():
    dims=sorted(set([*range(1,130),255,256,257,431,432,599,600,601,767,768,899,901,
                     *SIZES,*SIZES.values(),3839,3841,4097,8191,8192]))
    for n in dims:
        film=max(1,(2*n+1)//3)
        jitter=np.linspace(0,1,129,dtype="f4")[:,None]
        p=np.arange(n,dtype="f4")
        def nearest(x):
            return np.floor((x+.5)*np.float32(film/n)-jitter+.5)
        first=nearest(p-p%8)
        origin=np.clip(first-1,0,max(film-8,0))
        center=np.clip(nearest(p),0,film-1)
        for sign in (-1,0,1):
            tap=np.clip(center+sign,0,film-1)
            slot=tap-origin
            require(np.all((slot>=0)&(slot<8)) and np.array_equal(np.minimum(origin+slot,film-1),tap),
                    f"unstaged tap at size {n}")
    return dict(dimensions=len(dims),jitter_positions=129,smallest=min(dims),largest=max(dims))


def check_kernel():
    binary=OUT/"ReconstructionStudioEdge.exe"
    data=binary.read_bytes()
    edge=OUT/"variants/camOrig.spv"
    if not edge.exists():
        edge,=(OUT/"target").glob("release/build/englandrpg-*/out/fused3.spv")
    trace=OUT/"variants/generalC.spv"
    if not trace.exists():
        trace=OUT/"lab/shaders/trace_table.spv"
    for shader in (edge,trace):
        require(shader.read_bytes() in data,"stale SPIR-V for "+str(shader))
        subprocess.run(["spirv-val","--target-env","vulkan1.2",shader],check=True)
        dis=subprocess.check_output(["spirv-dis",shader],text=True)
        require(dis.count("OpEntryPoint GLCompute")==1 and " LocalSize 8 8 1" in dis
                and dis.count("OpControlBarrier")==1 and "OpRayQueryInitializeKHR" in dis,
                "unexpected compute interface")
    driver=(OUT/"lab/src/dlss/driver.rs").read_text()
    part=driver.split("if f.studio == 3 {",1)[1].split("return Ok(());",1)[0]
    require(part.count("self.dispatch(")==1 and "self.calls.get()==1" in part and
            "er_dlss_evaluate" not in part,"unexpected dispatch count")
    render=(OUT/"lab/src/renderer.rs").read_text()
    require(render.count("dispatch(0);")==1 and "if self.studio == 1 { sr.display(" in render,
            "unexpected render path")
    return dict(binary=sha(binary),edge=sha(edge),trace=sha(trace),
                shared_tile=halo(),orthographic_dispatches=1,base_dispatches=1)


def window():
    log=(OUT/"edge4k-smoke.log").read_text(encoding="utf-8-sig")
    lines,tail=log.split("WSI ",1)
    wsi=json.loads(tail.splitlines()[0])
    checks=[int(x.split()[-1]) for x in lines.splitlines() if x.startswith("PRESENT ")]
    require(len(checks)==7 and max(checks)<=1 and lines.count("SWITCH ")==6
            and lines.count("PRESENT "+LABEL)==2 and "Presented 18 frames" in tail
            and wsi["validation"] and wsi["hidden"],"4K switch test")
    require([wsi["width"],wsi["height"]]==[3840,2160] and wsi["render_size"]==[2560,1440],
            "4K input/output mismatch")
    return dict(frames=18,switches=6,max_display_errors=checks,validation=wsi["validation"],
                surface=wsi["surface"],film=wsi["render_size"],output=[wsi["width"],wsi["height"]])


def profile(run):
    folder=OUT/run
    r=report(folder)
    require(len(r["frames"])==16*len(PROFILE) and r["filter_order"][5]=="super_resolution",
            "unexpected profiling layout")
    series=[]
    for j,f in enumerate(r["frames"]):
        ms=f["ms"]
        p=f["filter_ms"]
        require(abs(sum(ms[:4])-ms[4])<1.e-6 and abs(sum(p)-ms[2])<1.e-6,"lost timestamp")
        require(bool(f["step"]["cut"])==(j%16==0),"unexpected profile history")
        if j%16>=6:
            series.append([ms[0],ms[1],*p[0:5],sum(p[:5]),p[5],ms[3],ms[4]])
    labels=["update","trace","glass","reproject","atrous1","atrous2","atrous4",
            "base_filter","super_resolution","display","total"]
    a=np.asarray(series)
    return dict(medians_ms=dict(zip(labels,np.median(a,axis=0).tolist())),
                per_scene_sr_ms=dict(zip(PROFILE,np.median(a[:,8].reshape(-1,10),axis=1).tolist())),
                provenance=read(folder/"provenance.json"))


def light(folder):
    d=OUT/folder
    r=report(d)
    response=read(d/"response.json")
    for key,row in response["summary"].items():
        stamps=[r["frames"][int(k)]["ms"][4] for k,event in response["events"].items()
                if event["direction"]==key and event["age"]==0]
        row["event_gpu_median_ms"]=float(np.median(stamps))
    return dict(summary=response["summary"],binary=response["provenance"]["binary"],
                runtime=response["provenance"]["runtime"])


def collect():
    kernel=check_kernel()
    live=read(OUT/"live4k-scores.json")["2160"]
    base=report(OUT/"final1-size2160")
    ortho=report(OUT/"final3-size2160")
    verify(ortho,base,LABEL)
    require(base["reconstruction"]==LABELS[0],"wrong reference method")
    for prefix in ("final1-size2160","final3-size2160","final3-pulse","final3-spark"):
        stamp=read(OUT/prefix/"provenance.json")
        require(stamp["binary"].lower()==kernel["binary"] and not stamp["variant"],
                f"stale final binary {prefix}")
    controls=read(OUT/"verify-comparison.json")
    require(all(result["trace"].lower()==kernel["trace"] and result["raw_and_guides_exact"]
                for result in controls.values()),"raw controls mismatch")
    studies={}
    for case,series in {"glass":["second","verifygeneralC"],"thorn":["second","verifygeneralC"],
                        "oak":["second","verifygeneralC"],"response":["third","edgeH"],
                        "focus":["speed1","edgeH"],"check":["second","edgeH"]}.items():
        studies[case]={}
        for v in series:
            d=OUT/f"{v}-{case}"
            a=read(d/"edge.json")
            studies[case][v]=dict(summary=a["summary"],binary=a["provenance"]["binary"],
                                   shader=a["provenance"].get("shader"))
    runs=[n+"-profile2160" for n in ("timedDLSS","timedoriginal","costedgeH","costbenchA",
                                    "costbenchB","costbenchC","testnative","testgeneralA",
                                    "testgeneralB","testgeneralC","testgeneralD")]
    return dict(kernel=kernel,window=window(),matched_4k=live,trace_equivalence=controls,
                timings={v:profile(v) for v in runs},stress=studies,
                fixed_gain={f"{m}-{case}":light(f"{m}-{case}") for m in ("light1","final3")
                            for case in ("pulse","spark")})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--kernel-only",action="store_true")
    p.add_argument("--write",action="store_true",help="save the checked run to edge-results.json")
    args=p.parse_args()
    if args.kernel_only: print(json.dumps(check_kernel(),indent=2))
    else:
        data=collect()
        print(json.dumps(dict(kernel=data["kernel"],window=data["window"]),indent=2))
        if args.write:
            (HERE/"edge-results.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
