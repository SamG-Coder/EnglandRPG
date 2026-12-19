"""Re-run the two-estimator room regression on an actual Vulkan device."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "room"
REGIONS = {
    "back": (158,111,70,36),
    "occluded": (112,278,64,51),
    "tall": (205,195,52,105),
    "floor": (220,350,66,24),
    "red": (20,85,37,100),
    "green": (325,104,35,120),
    "source": (162,45,53,10),
}
Y = np.array([.2126,.7152,.0722])


def load_pfm(path):
    with path.open("rb") as f:
        if f.readline().strip()!=b"PF":
            raise ValueError("expected RGB PFM")
        w,h=map(int,f.readline().split())
        if float(f.readline())!=-1.0:
            raise ValueError("expected little-endian PFM scale 1")
        a=np.fromfile(f,dtype='<f4').reshape(h,w,3)[::-1].astype(float)
    if not np.isfinite(a).all() or (a<0).any():
        raise ValueError("invalid radiance")
    return a


def l2(a,b,mask=None):
    if mask is not None:
        a,b=a[mask],b[mask]
    return float(np.sqrt(np.sum((a-b)**2)/np.sum(b**2)))


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def opaque_response(first, *others):
    """All native films must use one supported response. Older captures lack the tag."""
    for record in (first, *others):
        if "opaque_response" in record:
            check(record["opaque_response"] == "projected_v1", "unknown opaque response")
        check(record.get("opaque_response") == first.get("opaque_response"), "mixed opaque responses")
    return first.get("opaque_response")


def mean(a,rect):
    x,y,w,h=rect
    return a[y:y+h,x:x+w].mean((0,1))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("exe",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--adapter",default="")
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    hashes={"room.bin":"de7ac1bd6e28238b8015a68af9bd1f321adcf91c87908063b22c735f2ddf3f08",
            "cycles.pfm":"107b421ca5ad7a0121feb96cccebf8ea04dc212fe8b99cfbb35078b5f79c3b0f"}
    for name,digest in hashes.items():
        check(sha256((FIXTURE/name).read_bytes()).hexdigest()==digest,"review reference change: "+name)
    ref=load_pfm(FIXTURE/"cycles.pfm")
    check(ref.shape==(384,384,3) and ref[:3,:3].max()==0,"ambient light in Cycles control")
    mask=(ref.max(axis=2)<1.0)
    results={}
    def run(name,samples,depth=20,seed=1,batch=4,extra=()):
        path=args.out/name
        cmd=[str(args.exe.resolve()),"fixtures/room/room.json","--output",str(path.resolve()),
             "--samples",str(samples),"--batch",str(batch),"--depth",str(depth),"--seed",str(seed),
             "--adapter",args.adapter,"--validate",*extra]
        sub=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True,timeout=180)
        if sub.returncode: raise RuntimeError(sub.stderr+sub.stdout)
        if "Vulkan " in sub.stderr: print(sub.stderr)
        meta=json.loads(sub.stdout)
        meta['scene']="fixtures/room/room.json"
        check(meta["path_rays"]>=384*384*samples,"primary ray count")
        a=load_pfm(path.with_suffix(".pfm"))
        check(a.shape==ref.shape,"resolution mismatch")
        results[name]={"frame_l2":l2(a,ref),"non_emitter_l2":l2(a,ref,mask),"profile":meta}
        print(name,meta['device'],"relative L2 %.4f%%, away from emitter %.4f%%"%(100*l2(a,ref),100*l2(a,ref,mask)))
        return a
    dark=run("off",4,extra=("--power","0"))
    check(not dark.any(),"light with emitter disabled")
    direct=run("direct",256,depth=1)
    check(mean(direct,REGIONS["occluded"]).max()<1e-6,"direct leak")
    raw=run("raw",16)
    filtered=run("filtered",16,extra=("--filter",))
    check(np.array_equal(raw,filtered),"display filter changed radiance")
    serial=run("serial",16,batch=1)
    check(l2(serial,raw)<1e-5,"batch-dependent path sampling")
    medium=run("medium",256)
    deep=run("native",2048)
    independent=run("independent",4096,depth=24,seed=9001)
    check(l2(deep,ref,mask)<l2(medium,ref,mask)<l2(raw,ref,mask),"noise did not decrease")
    check(l2(deep,ref)<.05 and l2(deep,ref,mask)<.045,"room mismatch")
    table={}
    for name,rect in REGIONS.items():
        target=mean(ref,rect)
        actual=mean(deep,rect)
        delta=float((actual@Y)/(target@Y)-1)
        repeat=float((mean(independent,rect)@Y)/(actual@Y)-1)
        table[name]={"cycles":target.tolist(),"native":actual.tolist(),"luminance_delta":delta,
                     "deeper_independent_delta":repeat,"direct_Y":float(mean(direct,rect)@Y)}
        check(abs(delta)<.03 and abs(repeat)<.03,"region mismatch: "+name)
        print(name,"delta %.3f%%, repeat %.3f%%"%(100*delta,100*repeat))
    check(table["occluded"]["native"][1]>.01,"missing indirect light")
    opaque_response(*(entry["profile"] for entry in results.values()))
    result={"reference_sha256":hashes,"regions":table,"runs":results}
    (args.out/"comparison.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
