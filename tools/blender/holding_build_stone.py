"""Broken chalk, wedges and a damp earth core for the H01 wall bases."""
import numpy as np

from aperture_craft import colour, mix, ramp, noise, sin
from holding_build_parts import skin, station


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


def courses(a,b,rng,width,broken=False):
    """Lay a broken bottom bed, a lighter fill and intermittent capping pieces."""
    stretch=rng.uniform(1.57,2.03) if broken else rng.uniform(1.34,1.82)
    base=-.069*stretch
    upper=.371*stretch
    sites=[]
    for j in range(3):
        start=a
        while start<b-.016:
            w=rng.uniform(.158,.381)*([1.243,.947,.817][j])*width
            if broken:
                w*=rng.uniform(.713,1.287)
            if b-start<w+.106:
                w=b-start
            center=start+w*rng.uniform(.385,.62)
            if j!=1 or rng.random()>(.194 if broken else .137):
                z=[.044,.193,.326][j]+rng.uniform(-.031,.037)
                if broken:
                    z+=.026*sin(4.719*center+j*2.19)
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
        if rng.random()<(.264 if broken else .094) and span>.277:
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
            keep=np.linalg.norm(poly-np.roll(poly,1,axis=0),axis=1)>.016
            poly=poly[keep]
            if len(poly)>=3 and np.ptp(poly[:,0])>.061 and np.ptp(poly[:,1])>.042:
                yield poly


def piece(w,g,shape,rng,key,depth=None):
    """Ease each fracture point into a broken shoulder and a rounded face."""
    if not w.reverse:
        shape=shape[::-1]
    c=shape.mean(axis=0)
    compact=depth is not None
    if compact:
        front,back=depth
        stations=np.array([front,front+.009,back-.013,back])
        scale=np.array([.562,.938,.813,.493])
        local=shape-c
    else:
        # The narrow facets at both arrises transition from the darker
        # packed joints into a lighter broad face without a projecting tip.
        front=rng.uniform(-.069,-.043)
        back=rng.uniform(.313,.341)
        stations=np.array([front,front+.005,front+.014,front+.028,front+.052,
                           back-.049,back-.022,back-.008,back])
        scale=np.array([.373,.659,.827,.925,.985,.972,.881,.747,.459])
        a=np.roll(shape,1,axis=0)-shape
        b=np.roll(shape,-1,axis=0)-shape
        tangent=rng.uniform(.192,.407,(len(shape),1))
        p=shape+a*tangent
        q=shape+b*tangent
        # Corner fillet. Preserve flatter split areas on larger blocks.
        middle=shape+.243*(a+b)*tangent
        local=np.stack((p,middle,q),axis=1).reshape(-1,2)-c
    n=len(local)
    size=(len(scale),n)
    pressure=rng.uniform(-.037,.02,(1,n))
    skew=scale[:,None]+pressure+rng.uniform(-.019,.023,size)
    u=c[0]+local[:,0]*skew
    z=c[1]+local[:,1]*skew
    z+=.013*sin(u*6.88+key)+.017*sin(u*2.6-key*.26)
    u+=.009*sin(z*10.72+key)
    inward=rng.uniform(-.062,.068)*local[:,0]+rng.uniform(-.104,.113)*local[:,1]
    d=stations[:,None]+inward+rng.uniform(-.0021,.0021,size)
    # A minority of darker pieces interrupts the pale chalk beds. Damp
    # runs across adjoining blocks and carries into the packed earth.
    x=rng.random()
    dye=([.213,.163,.109] if x<.057 else [.238,.223,.185] if x<.231 else
         [.397,.364,.294] if x>.72 else [.322,.292,.239])
    patch=noise(u*1.741,z*4.977,key+17)
    crust=noise(u*17.1,z*21.64,key+23)
    salt=noise(u*8.42,z*10.13,key+29)
    face=colour(dye,rng.uniform(.711,1.263))
    stain=ramp(z+.063*sin(u*6.05+key)+.044*patch,.308,.003)
    fracture=1.+.256*patch+.117*crust+.168*salt+rng.uniform(-.094,.136,size)
    mottled=mix(face,[.122,.089,.057],stain*.691)
    spots=ramp(.69*crust+.447*salt+.217*patch,.309,.626)
    rgb=colour(mix(mottled,[.119,.116,.054],(.47*stain+.27)*spots),fracture)
    g.grid(w.p(u,d,z),rgb,.012+.019*stain,.857-.177*stain,around=True,caps=True)


def backing(w,a,b,key,broken=False):
    """A rippled, near-flush earth bed with both faces below the stone arrises."""
    u=station(a,b,[],.074)[None,:,None]
    z=np.array([-.235,-.081,.015,.088,.181,.259,.32,.352,.361])[None,None,:]
    depth=np.array([0.,.051,.934,1.])[:,None,None]
    void=noise(u*6.839,z*7.184,key+283)
    grit=noise(u*11.72,z*16.24,key+128)
    tuck=.034*ramp(z,.296,.354)
    if w.long:
        tuck=tuck+.027*ramp(np.minimum(u-a,b-u),.226,.062)
    d=-.017+.313*depth+.007*void+.003*grit+tuck*(1.-depth)
    if broken:
        d-=(.014+.004*grit)*(1.-depth)
    wet=ramp(z+.081*void,.303,.007)
    tint=mix([.213,.171,.125],[.087,.059,.036],.83*wet)
    rgb=colour(tint,1.+.231*grit+.238*void)
    xyz=w.p(u,d,z)
    skin(w.h.group("Chalk core"),xyz,rgb,.018,.87-.088*wet,
         np.ones((u.size-1,z.size-1),bool),w.reverse)


def masonry(w,a,b):
    h=w.h
    key=h.key()
    rng=np.random.default_rng(key)
    broken=h.spec.name in ('H01 House','H01 Barn')
    backing(w,a,b,key,broken)
    g=h.group("Course work")
    if w.long:
        a=max(a,w.a+.146)
        b=min(b,w.b-.146)
    else:
        a-=.028
        b+=.028
    profile=[*courses(a,b,rng,h.spec.stone_spacing,broken)]
    if broken:
        import holding_build_plinth
        for rock in profile:
            holding_build_plinth.piece(w,g,rock,rng,key)
        holding_build_plinth.packing(w,g,profile,rng,key,a,b,.371)
        return
    for rock in profile:
        piece(w,g,rock,rng,key)
    # Small pieces of chalk in open joints. Avoid duplicating the same
    # packing piece under two or three neighbouring stones.
    packed=set()
    for rock in profile:
        for u,z in rock:
            point=round(u*15.),round(z*20.)
            if point in packed or not (.034<z<.338 and a+.048<u<b-.048):
                continue
            packed.add(point)
            if rng.random()<.277:
                continue
            small=np.array([[-1.,.12],[-.795,-.47],[-.121,-.92],[.641,-.702],
                            [1.,.031],[.627,.632],[-.169,.884],[-.773,.568]])
            scale=np.array([rng.uniform(.031,.062),rng.uniform(.018,.038)])
            chip=small*scale+[u,z]
            piece(w,g,chip,rng,key,(rng.uniform(-.044,-.027),.057))
