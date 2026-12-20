"""Earth and fallen spalls gathered at the base of the exposed masonry."""
import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_build_parts import Wall
from holding_church_parts import row


def course(w,ground,a,b,key,clay,chips,local,origin_z):
    """A few low pockets of material. Keep the gap at each threshold clear."""
    if b-a<.249:
        return
    rng=np.random.default_rng(key)
    length=b-a
    for is_stone,g in ((False,clay),(True,chips)):
        count=max(1,round((4.59 if is_stone else 1.53)*length))
        mid=rng.uniform(a+.081,b-.081,count)
        run=noise(mid*1.067,mid*.471,key)
        pocket=ramp(.811*run+.371*noise(3.37*mid,mid*.281,key+8),-.459,.413)
        if is_stone:
            width=rng.uniform(.012,.063,count)
            deep=rng.uniform(.009,.032,count)
            offset=rng.uniform(.063,.137,count)-deep
            height=rng.uniform(.013,.053,count)*(.691+.43*pocket)
        else:
            width=rng.uniform(.137,.497,count)
            deep=rng.uniform(.066,.098,count)
            offset=rng.uniform(.106,.139,count)-deep
            height=rng.uniform(.023,.063,count)*(.32+.85*pocket)
        width=np.minimum(width,np.minimum(mid-a,b-mid)*.884)
        # The first ring sinks into the grade. Outer shoulders slope away
        # from the base and disappear in patches where the ground is swept.
        centre=w.p(mid,-offset,.0)
        if ground is None:
            grade=centre[:,2]
        else:
            x,y=local(centre[:,0],centre[:,1])
            grade=ground.height(x,y)-origin_z
        n=8 if is_stone else 10
        phi=TAU*np.arange(n)/n*(-1. if w.reverse else 1.)
        warp=rng.uniform(.761,1.083,(count,1,n))
        m=np.array([.936,1.,.805,.456])[None,:,None]
        swell=m*warp
        u=mid[:,None,None]+cos(phi)*width[:,None,None]*swell
        d=-offset[:,None,None]+deep[:,None,None]*sin(phi)*swell
        h=np.array([.0,.217,.671,.989])[None,:,None]*height[:,None,None]
        z=h*(.842+.267*sin(phi)+rng.uniform(-.123,.163,(count,1,n)))
        z[:,0]-=.019
        points=w.p(u,d,z)
        points[...,2]+=(grade-centre[:,2])[:,None,None]
        if is_stone:
            dye=mix([.197,.137,.079],[.412,.349,.246],rng.uniform(.106,.814,count))
        else:
            dye=mix([.097,.064,.039],[.164,.111,.071],pocket)
        density=rng.uniform(.757,1.153,(count,1,1))
        damp=.777+.249*ramp(z,-.003,.054)+.176*noise(u*28.7,d*42.36,key)
        start=g.first
        row(g,points,colour(dye[:,None,None,:],density*damp),.017,.866)
        if not is_stone and g.kind=='plaster' and g.label=="Daub and washes":
            # Match the earth render across shoulders, around high points
            # and under the edge. Stone uses its existing structural chart.
            p=g.points[-1]
            uv=np.column_stack((p[:,0]+.197*p[:,2],p[:,1]+.332*p[:,2]))
            g.layout.append((start,uv/[2.64,2.64]))


def house(h):
    """Grade is already local to H01. The other frames use a rotated site."""
    site=getattr(h,"site",None)
    xy,origin_z=(site.xy,site.centre[2]) if site else (lambda x,y:(x,y),.0)
    clay=h.group("Daub and washes")
    chips=h.group("Pad stones")
    for i,side in enumerate("SENW"):
        w=Wall(h,side)
        first=w.a
        gaps=[(l,r) for _,l,r,z,_ in w.holes if z<.069]
        # Worn thresholds survive just outside the two eastern stoppings.
        if getattr(h,"blocked",False) and side=="S":
            gaps=[(u-1.39,u+1.39) for u in site.doors]
        for j,(left,right) in enumerate(gaps+[(w.b+.143,w.b+.143)]):
            course(w,h.ground,first,left-.143,h.spec.seed+131*i+11*j,clay,chips,xy,origin_z)
            first=right+.143


def church(w):
    from holding_routes import church_xy, CHURCH
    f=w.house
    clay=f.group("Renders and reveals","limewash")
    chips=f.group("Fallen spalls","chalk")
    first=w.a
    gaps=[hole.span for hole in w.holes if hole.sill<.012]
    for j,(left,right) in enumerate(gaps+[(w.b+.176,w.b+.176)]):
        course(w,f.ground,first,left-.176,1041+227*w.salt+j,clay,chips,church_xy,CHURCH[2])
        first=right+.176
