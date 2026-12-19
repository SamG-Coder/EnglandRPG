"""A two-bay East Row dwelling, local U along the frontage, V towards Road 2B."""
import numpy as np

from holding_buildings import Building
from holding_build_parts import Parts, Piece, SKINS, ENDS
from holding_craft_maps import FAMILY
from holding_yard_surface import YardGroup


def layout(site):
    """E1 is deliberately independent of the numbered earthworks and H01."""
    if site.key!="E1" or (site.length,site.width,site.side)!=(11.,4.5,1):
        raise ValueError("E1 requires the agreed side-on floor")
    a,b=site.door-.56,site.door+.56
    return Building("E1 House",(-5.50,-2.25,5.50,2.25),0.,(-3.25,-.024,5.168),{
        'S':[('outer',a,b,.0,2.052)],
        'N':[('half',-3.934,-3.312,1.173,1.782),('door',a,b,.0,2.076),
             ('open',2.495,3.261,1.123,1.968)],
        'E':[('open',-1.022,-.26,1.137,1.944)]},
        9961,spring=2.514,pitch=1.107,drip=.396,wash=(.384,.302,.196),
        straw=(.286,.202,.103),vent=2.126,ageing=.62,liggers=1,
        spall=('N',-4.632,1.164,.376,.261),patch=('S',2.641,1.156,1.252,.484))


def apertures(site):
    """Visible openings as centre XYZ, horizontal half-edge XY and half-height."""
    spec=layout(site)
    x0,y0,x1,y1=spec.bounds
    openings=[]
    for side,items in spec.holes.items():
        for _,a,b,lo,hi in items:
            mid,extent=.5*(a+b),.5*(b-a)
            if side in "SN":
                u,v=mid,(y0+.143 if side=="S" else y1-.143)
                du,dv=extent,0.
            else:
                u,v=(x0+.143 if side=="W" else x1-.143),mid
                du,dv=0.,extent
            x,y=site.xy(u,v)
            xx,yy=site.xy(u+du,v+dv)
            z=site.centre[2]+.5*(lo+hi)
            openings.append([float(k) for k in (x,y,z,xx-x,yy-y,.5*(hi-lo))])
    return openings


class House(Parts):
    def __init__(self,ground,site):
        super().__init__(ground,layout(site))
        self.site=site
        self.fork=self.frames[0]
        self.other={}

    def stock(self,label,like):
        if label not in self.groups:
            part=Piece(self.spec.name,like)
            if not part.kind:
                raise ValueError("unknown E1 material "+like)
            part.name=self.spec.name+" | "+label
            self.groups[label]=part
        return self.groups[label]

    def craft(self,label,material):
        if label not in self.other:
            self.other[label]=YardGroup(self.spec.name+" | "+label,material)
        g=self.other[label]
        if g.material!=material:
            raise ValueError("inconsistent E1 material "+label)
        return g

    def block(self,a,b,margin=0.):
        # Bound cross-sections of rotated walls individually to keep the
        # corners of the axis-aligned walk boxes out of the two passages.
        lo=np.minimum(a,b)[:2]-margin
        hi=np.maximum(a,b)[:2]+margin
        step=np.where((hi-lo)>.51,.326,.241)
        nx,ny=np.maximum(1,np.ceil((hi-lo)/step).astype(int))
        u=np.linspace(lo[0],hi[0],nx+1)
        v=np.linspace(lo[1],hi[1],ny+1)
        x,y=self.site.xy(u[:,None],v[None,:])
        for i in range(nx):
            for j in range(ny):
                xs=x[i:i+2,j:j+2]
                ys=y[i:i+2,j:j+2]
                self.collisions.append([float(xs.min()),float(ys.min()),
                                        float(xs.max()),float(ys.max())])

    def finish(self):
        for part in (*self.groups.values(),*self.other.values()):
            if not part.first:
                continue
            xyz=np.concatenate(part.points)
            xyz[:,0],xyz[:,1]=self.site.xy(xyz[:,0],xyz[:,1])
            xyz[:,2]+=self.site.centre[2]
            part.points=[xyz]
            if isinstance(part,Piece):
                part.remember()
                material=part.kind
            else:
                material=FAMILY[part.material]
            obj=part.object()
            obj["holding_structure"]=self.spec.name
            obj["holding_material"]=material
            obj["holding_plot"]=self.site.key
        return self.collisions


def make(ground):
    """Append after the West Row so the same building maps cover both."""
    from holding_east_frame import structure
    from holding_east_wall import exterior,screen
    from holding_east_roof import covering
    from holding_east_hearth import hearth
    site=ground.green.plots["E1"]
    if abs(ground.height(*site.centre[:2])-site.centre[2])>.002:
        raise ValueError("E1 requires its own graded floor")
    h=House(ground,site)
    for registry in (SKINS,ENDS):
        for name in list(registry):
            if name.startswith(h.spec.name+" | "):
                del registry[name]
    structure(h)
    exterior(h)
    screen(h)
    covering(h)
    hearth(h)
    from holding_build_apron import house
    house(h)
    return h.finish()
