"""Wharram Percy North Manor barn, with an independent eastern blocking trial."""
import numpy as np

from holding_build_parts import Parts, SKINS, ENDS
from holding_buildings import Building
from holding_east import House

NAME="North Manor barn"
LENGTH=28.72
WIDTH=8.22
WEST=3.
EAST=2.78
SERVICE=1.44


def layout(site,blocked=False):
    """Local U points towards the north end and V towards the western yard."""
    south,north=site.doors
    half=WIDTH*.5
    frames=(-14.169,-10.871,south-2.112,south+2.112,
            north-2.089,north+2.089,10.125,14.154)
    apertures={
        "N":[("yard",p-.5*WEST,p+.5*WEST,.0,2.891) for p in site.doors],
        "E":[("field",-.5*SERVICE,.5*SERVICE,.0,2.166)]
    }
    if not blocked:
        apertures["S"]=[("cross",p-.5*EAST,p+.5*EAST,.0,2.613) for p in site.doors]
    return Building(NAME,(-.5*LENGTH,-half,.5*LENGTH,half),0.,frames,apertures,136807,
                    spring=3.426,pitch=1.017,drip=.414,barn=True,
                    wash=(.346,.261,.163),straw=(.302,.222,.139),ageing=.517)


def apertures(site,blocked=False):
    """World-space aperture planes. A stopped doorway contributes no portal."""
    spec=layout(site,blocked)
    result=[]
    for side,items in spec.holes.items():
        for _,l,r,lo,hi in items:
            s,t=(l+r)*.5,(r-l)*.5
            if side=="E":
                u,v,du,dv=LENGTH*.5-.18,s,.0,t
            else:
                u,v,du,dv=s,(WIDTH*.5-.18)*(1. if side=="N" else -1.),t,.0
            x,y=site.xy(u,v)
            xx,yy=site.xy(u+du,v+dv)
            z=site.centre[2]+.5*(hi+lo)
            result.append([float(k) for k in (x,y,z,xx-x,yy-y,.5*(hi-lo))])
    return result


class Barn(House):
    """Use the same local timber chart and final world placement as the cottages."""
    def __init__(self,ground,site,blocked=False):
        Parts.__init__(self,ground,layout(site,blocked))
        self.site=site
        self.other={}
        self.blocked=blocked

    def bar(self,p,q,margin,step=.291):
        """Segment each open leaf along the hinge-to-edge direction."""
        pts=np.linspace(p,q,max(2,1+int(np.ceil(np.linalg.norm(q-p)/step))))
        x,y=self.site.xy(pts[:,0],pts[:,1])
        for i in range(len(x)-1):
            a,b=slice(i,i+2),margin
            self.collisions.append([float(x[a].min()-b),float(y[a].min()-b),
                                    float(x[a].max()+b),float(y[a].max()+b)])


def make(ground,blocked=False):
    """Build after any house layers and before the shared material pack."""
    from holding_manor_frame import structure
    from holding_manor_wall import shell
    from holding_manor_roof import covering
    from holding_manor_work import work
    from holding_manor_tools import prepare
    site=ground.manor
    if abs(ground.height(*site.centre[:2])-site.centre[2])>.002:
        raise ValueError("North Manor requires the graded barn floor")
    for registry in (SKINS,ENDS):
        for name in list(registry):
            if name.startswith(NAME+" | "):
                del registry[name]
    h=Barn(ground,site,blocked)
    structure(h)
    shell(h)
    covering(h)
    work(h)
    prepare(h)
    from holding_build_apron import house
    house(h)
    return h.finish()
