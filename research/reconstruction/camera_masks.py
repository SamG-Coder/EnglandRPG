"""Independent centre-ray visibility and temporal correspondences for camera tests."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from films import OUT, Y, require, report, display, ground_truth, sources
from camera_plan import spec, all_keys
from verify_room import load, intersector

GEOM, CONTRAST, REVEAL, TRACK, GRID = (1, 2, 4, 8, 16)
LIB = Path("D:/BlenderCLR/install/blender.shared")
VERSION = 2


def digest(p):
    with open(p,"rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def axes(r,k):
    # Reject any motion besides the camera. The independent mesh is at its rest pose.
    f=r["frames"][k]
    step=f["step"]
    require(step["time"]["rigid"]==step["time"]["light"]==step["prop"]==0 and
            step["lamps"]==[1.,1.] and step["fire_power"]==1. and
            step["time"]["wind"]==1.5 and step["gain"] is None, "requires rest-pose room")
    a=np.asarray(f["axes"],"f4")[:,:3]
    require(np.max(np.abs((a[1:]@a[1:].T)-np.diag(np.sum(a[1:]**2,axis=1))))<1.e-6
            and abs(np.linalg.norm(a[1])-1)<1.e-6, "unexpected camera basis")
    return a


def intersect(r,k,cast,labels):
    eye,forward,right,up=axes(r,k)
    w,h=r["width"],r["height"]
    u=2.*(np.arange(w,dtype="f4")+.5)/w-1.
    v=2.*(np.arange(h,dtype="f4")+.5)/h-1.
    base=forward+u[:,None]*right
    depth=np.empty((h,w),"f4")
    tag=np.empty((h,w),"u2")
    for y in range(0,h,128):
        block=base[None,:,:]-v[y:y+128,None,None]*up
        face,t=cast(eye,block.reshape(-1,3))
        tag[y:y+128]=labels[face+1].reshape(-1,w)
        depth[y:y+128]=t.reshape(-1,w)
    return depth,tag


def boundaries(depth,tag,brightness):
    """Two symmetric edge masks, independent of both native outputs."""
    edges=np.zeros(tag.shape,"u1")
    # A two-sided 4-connected boundary. Luminance catches detail within a part.
    for a,b in ((np.s_[:-1,:],np.s_[1:,:]),(np.s_[:,:-1],np.s_[:,1:])):
        m=((tag[a]!=tag[b]) | (abs(depth[a]-depth[b])>.018*np.minimum(depth[a],depth[b])))
        c=abs(brightness[a]-brightness[b])>=15.
        bits=m.astype("u1") | (c.astype("u1")*CONTRAST)
        edges[a]|=bits
        edges[b]|=bits
    # One extra pixel either side includes the flickering halo.
    out=edges.copy()
    out[1:]|=edges[:-1]
    out[:-1]|=edges[1:]
    out[:,1:]|=edges[:,:-1]
    out[:,:-1]|=edges[:,1:]
    out[3::8,3::8]|=GRID
    return out


def project(indices,depth,tag,basis,old):
    """Map an actual visible point to its preceding pose, testing all four taps."""
    h,w=depth.shape
    prevDepth, prevTag, prevBasis=old
    oldEye,oldF,oldR,oldU=prevBasis
    eye,fwd,right,up=basis
    y,x=np.divmod(indices,w)
    u=2.*(x.astype("f4")+.5)/w-1.
    v=2.*(y.astype("f4")+.5)/h-1.
    P=(eye-oldEye)+(fwd+u[:,None]*right-v[:,None]*up)*depth.ravel()[indices,None]
    z=np.einsum("ij,j->i",P,oldF)
    x0=(1.+np.einsum("ij,j->i",P,oldR)/np.dot(oldR,oldR)/np.maximum(z,1.e-6))*(w*.5)-.5
    y0=(1.-np.einsum("ij,j->i",P,oldU)/np.dot(oldU,oldU)/np.maximum(z,1.e-6))*(h*.5)-.5
    valid=(z>.015)&(x0>=0)&(x0<w-1)&(y0>=0)&(y0<h-1)&(tag.ravel()[indices]!=0)
    x0=x0.clip(0,w-1.001)
    y0=y0.clip(0,h-1.001)
    xx,yy=x0.astype("i4"),y0.astype("i4")
    dx,dy=x0-xx.astype("f4"),y0-yy.astype("f4")
    addr=yy*w+xx
    taps=addr[:,None]+np.array([0,1,w,w+1],"i4")
    t=prevDepth.ravel()[taps]
    weights=np.stack(((1.-dx)*(1.-dy),dx*(1.-dy),(1.-dx)*dy,dx*dy),axis=1)
    same=(prevTag.ravel()[taps]==tag.ravel()[indices,None]) & (abs(z[:,None]-t)<.012*z[:,None])
    weights*=same
    support=weights.sum(axis=1)
    # Require at least half the footprint. Reject samples leaving the view.
    tracked=valid&(support>=.5)
    uncovered=valid&(t.max(axis=1)<.98*z)
    return addr,(weights/np.maximum(support[:,None],1.e-5)).astype("f2"),tracked,uncovered


def directory(case):
    return OUT/"visibility"/case.replace("camTune","camMove")


def identity(r,case,k):
    step=r["frames"][k]["step"]
    [(path,i)]=sources(case,k,step,"native")
    f=path/f"{i:05}.bin"
    sig=[VERSION,case.replace("camTune","camMove"),k,r["frames"][k-1]["axes"],
         r["frames"][k]["axes"],step,r["exposure"],digest(path/"report.json"),
         f.stat().st_size,f.stat().st_mtime_ns,digest(Path(__file__))]
    return hashlib.sha256(json.dumps(sig,sort_keys=True).encode()).hexdigest()


def create(case,base):
    root=directory(case)
    root.mkdir(exist_ok=True,parents=True)
    r=report(OUT/f"{base}-{case}")
    require(r["keyframes"]==all_keys(spec(case)), "capture keyframes differ")
    header,v,f,parts=load(Path(r["scene"]))
    require(len(parts)<65535,"part labels")
    labels=np.repeat(np.arange(len(parts)+1,dtype="u2"),[1]+[len(p) for p in parts.values()])
    with intersector(v[:,:3],f,LIB) as cast:
        for name,keys in spec(case).items():
            signatures=[identity(r,case,k) for k in keys]
            if all((root/f"{k}.npz").exists() and np.load(root/f"{k}.npz")["id"].item()==sig
                   for k,sig in zip(keys,signatures)):
                print(case,name,"cached",flush=True)
                continue
            old=None
            for k,sig in zip(keys,signatures):
                raw,src=ground_truth(r,case,k,"native")
                require(len(src)==1 and src[0][-1]==256,"reference sample count")
                y=display(raw,np.exp2(np.float32(r["exposure"])))@Y
                del raw
                depth,tag=intersect(r,k,cast,labels)
                mask=boundaries(depth,tag,y)
                # For a real reveal, a point may be far from the current boundary.
                # Also test the full image for occlusion during translation.
                if old and not np.array_equal(axes(r,k)[0],old[-1][0]):
                    for a in range(0,tag.size,262144):
                        pixels=np.arange(a,min(a+262144,tag.size),dtype="i4")
                        _,_,_,new=project(pixels,depth,tag,axes(r,k),old)
                        mask.ravel()[pixels[new]]|=REVEAL
                indices=np.flatnonzero(mask).astype("i4")
                data={"id":sig,"indices":indices}
                if old:
                    addr,wt,tracked,_=project(indices,depth,tag,axes(r,k),old)
                    mask.ravel()[indices[tracked]]|=TRACK
                    data.update(addr=addr[tracked],weights=wt[tracked])
                old=depth,tag,axes(r,k)
                flags=mask.ravel()[indices]
                data["flags"]=flags
                np.savez(root/f"{k}.npz",**data)
                print(case,name,k,"geometry, contrast, reveal, tracked",
                      *(int(np.count_nonzero(flags&m)) for m in [GEOM,CONTRAST,REVEAL,TRACK]),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("cases",nargs="+")
    p.add_argument("--base",default="stock1")
    a=p.parse_args()
    for name in a.cases: create(name,a.base)
