"""Reproduce the first camera checkpoint. Does not select the interactive defaults."""
from camera_build import SH, OUT, compile_shader, edge_source
from camera_trials import kernel
from filter_trials import schedule
from trace_options import prepare
import hashlib
import json
from pathlib import Path


def sources(folder):
    flags="STATIC_MIX=.92 HOLD=.87 CAMASS=3.4 TENSION=.7 LIGHTS=4 PIGMENT=1 CONTRAST=0.12 INK=0.9 FOOT_TAPS=8 FRESH=0.9"
    body=kernel(static=12,shade=1.,layers=True,triple=True,stable=True,clip=True,surface=True,
                smooth_surface=True,table=True)
    edge_source(folder/"camZ.comp",dict(q.split("=") for q in flags.split()),body)
    (folder/"Wsoft.comp").write_text(schedule([9]*3,.50,(3,9),.35,True),newline="\n")
    (folder/"camAnchor.comp").write_text(prepare(["lut","anchor"]),newline="\n")


def generate():
    here=OUT/"camera_checkpoint"
    here.mkdir(exist_ok=True)
    sources(here)
    modules={}
    for name in ("camZ","camAnchor","Wsoft"):
        dest=here/(name+".spv")
        compile_shader(here/(name+".comp"),dest)
        modules[name]=hashlib.sha256(dest.read_bytes()).hexdigest().upper()
    return here,modules


def embed():
    here,modules=generate()
    for name,out in [("camZ.comp","fused3.comp"),("Wsoft.spv","camera_filter.spv"),
                     ("camAnchor.spv","trace_table.spv")]:
        (SH/out).write_bytes((here/name).read_bytes())


def record(hashes):
    run=json.loads((OUT/"t7k-camTune2160-scores.json").read_bytes())
    baseline=run["methods"]["trialDLSS"]
    candidate=run["methods"]["camZ"]
    if any(baseline["provenance"][k]!=candidate["provenance"][k] for k in
           ["binary","runtime","args","traceHash","waveletHash"]):
        raise ValueError("unmatched test setup")
    if any(candidate["provenance"][key]!=hashes[name] for key,name in
           [("shader","camZ"),("waveletHash","Wsoft"),("traceHash","camAnchor")]):
        raise ValueError("candidate differs from measured shader set")
    run["methods"]={"trialDLSS":baseline,"camZ":candidate}
    for method in run["methods"].values(): del method["frames"]
    text=json.dumps(run,sort_keys=True,indent=2,allow_nan=False)+"\n"
    Path(__file__).with_name("camera-checkpoint.json").write_text(text,encoding="utf8",newline="\n")


if __name__=="__main__":
    import sys
    folder,hashes=generate()
    if "--record" in sys.argv: record(hashes)