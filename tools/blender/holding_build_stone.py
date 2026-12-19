"""Broken chalk, wedges and a damp earth core for the H01 wall bases."""
import numpy as np

from aperture_craft import colour, mix, ramp, noise, sin
from holding_build_parts import rod


def cut(loop,u,v,a):
    """Intersect a convex piece in the wall plane with one fracture."""
    x,y=loop[-1]
    before=x*u+y*v-a
    result=[]
    for q,r in loop:
        after=q*u+r*v-a
        if (before<0.)!=(after<0.):
            t=before/(before-after)
            result.append((x+t*(q-x),y+t*(r-y)))
        if after<0.:
            result.append((q,r))
        x,y,before=q,r,after
    return result


def courses(a,b,rng):
    """Lay a broken bottom bed, a lighter fill and intermittent capping pieces."""
    stretch=rng.uniform(1.64,2.21)
    base=-.069*stretch
    upper=.388*stretch
    sites=[]
    for j in range(3):
        start=a
        while start<b-.016:
            w=rng.uniform(.162,.457)*([1.18,.863,.935][j])
            if b-start<w+.106:
                w=b-start
            center=start+w*rng.uniform(.385,.62)
            if j!=1 or rng.random()>.276:
                z=[.057,.212,.332][j]+rng.uniform(-.064,.056)
                sites.append((center,z*stretch))
            start+=w
    if not sites:
        return
    sample=np.asarray(sites)
    for x,y in sites:
        bounds=[(a,base),(b,base),(b,upper),(a,upper)]
        dist=(sample[:,0]-x)**2+(sample[:,1]-y)**2
        for k in np.argsort(dist)[1:]:
            if dist[k]>1.35:
                break
            p,q=sites[k]
            bounds=cut(bounds,p-x,q-y,.5*((p*p+q*q)-(x*x+y*y)))
            if not bounds:
                break
        if len(bounds)<3:
            continue
        # A fractured return or a second, flatter chink in a wide joint.
        span=max(xx for xx,_ in bounds)-min(xx for xx,_ in bounds)
        if rng.random()<.17 and span>.255:
            nx,ny=rng.uniform(-.81,.74),1.
            at=nx*x+ny*y+rng.uniform(-.049,.065)
            shapes=[cut(bounds,nx,ny,at),cut(bounds,-nx,-ny,-at)]
        else:
            shapes=[bounds]
        for shape in shapes:
            if len(shape)<3:
                continue
            poly=np.asarray(shape)
            poly[:,1]/=stretch
            keep=np.linalg.norm(poly-np.roll(poly,1,axis=0),axis=1)>.006
            poly=poly[keep]
            if len(poly)>=3 and np.ptp(poly[:,0])>.031 and np.ptp(poly[:,1])>.021:
                yield poly


def piece(w,g,shape,rng,key,depth=None):
    """A faceted cut face, two shoulders and a different rear bearing face."""
    n=len(shape)
    if not w.reverse:
        shape=shape[::-1]
    c=shape.mean(axis=0)
    local=shape-c
    compact=depth is not None
    if depth is None:
        front=rng.uniform(-.057,-.009)
        back=rng.uniform(.294,.335)
    else:
        front,back=depth
    if compact:
        stations=np.array([front,front+.021,back-.025,back])
        scale=np.array([.709,.956,.912,.73])
    else:
        stations=np.array([front-.004,front+.005,front+.034,back-.042,back-.009,back])
        scale=np.array([.562,.831,.954,.934,.799,.57])
    size=(len(scale),n)
    pressure=rng.uniform(-.067,.049,(1,n))
    skew=scale[:,None]+pressure+rng.uniform(-.064,.057,size)
    u=c[0]+local[:,0]*skew
    z=c[1]+local[:,1]*skew
    z+=.017*sin(u*8.54+key)+.014*sin(u*2.6-key*.26)
    u+=.016*sin(z*10.72+key)
    # Accumulated soil and moisture are carried by the lower facets. A rare
    # warmer piece tests the interpretive sandstone component of the mix.
    inward=rng.uniform(-.098,.091)*local[:,0]+rng.uniform(-.203,.264)*local[:,1]
    d=stations[:,None]+inward+rng.uniform(-.007,.006,size)
    x=rng.random()
    dye=([.224,.157,.097] if x<.059 else [.223,.221,.191] if x<.172 else
         [.46,.426,.374] if x>.66 else [.363,.311,.244])
    face=colour(dye,rng.uniform(.716,1.178))
    stain=ramp(z+.058*sin(u*6.05+key),.30,.009)
    fracture=rng.uniform(.689,1.187,size)
    mottled=mix(face,[.116,.087,.058],stain*.63)
    rgb=colour(mottled,fracture)
    g.grid(w.p(u,d,z),rgb,.014+.014*stain,.85-.22*stain,around=True,caps=True)


def masonry(w,a,b):
    h=w.h
    key=h.key()
    rng=np.random.default_rng(key)
    # Dark bearing material sits within the facing. Both faces are full
    # geometry, with smaller chalk fillets between the exposed shoulders.
    g=h.group("Chalk core")
    rod(g,w.p(a,.147,.017),w.p(b,.147,.017),.234,.703,
        [.139,.106,.071],w.d,.089)
    g=h.group("Course work")
    if w.long:
        a=max(a,w.a+.185)
        b=min(b,w.b-.185)
    profile=[*courses(a,b,rng)]
    for rock in profile:
        piece(w,g,rock,rng,key)
    for rock in profile:
        if rng.random()<.295:
            continue
        # Pack the larger shoulder voids with smaller wedge-shaped fragments.
        u,z=rock[int(rng.integers(len(rock)))]
        if not (.04<z<.339 and a+.067<u<b-.067):
            continue
        small=np.array([[-1.,0.],[-.37,-.76],[.52,-.78],[1.,.18],[.07,.98]])
        scale=np.array([rng.uniform(.027,.076),rng.uniform(.014,.05)])
        chip=small*scale+[u,z]
        piece(w,g,chip,rng,key,(-.027,.083))
