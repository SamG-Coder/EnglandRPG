"""Local construction helpers for an independent common oven siting trial."""
import numpy as np

from aperture_craft import colour, mix, noise, ramp, timber
from holding_build_parts import X, Y, Z, skin, rod, stick
from holding_church_parts import column, courses, cord, octants, triple, unit
from holding_craft_maps import CLAY, CHAR, LINEN, FAMILY
from holding_oven_ground import SITES
from holding_oven_stone import facing
from holding_yard_surface import YardGroup, BARK, TIMBER, METAL, STONE, EARTH, CORD

OAK=np.array([.204,.122,.057])
SMOKE=np.array([.104,.063,.039])
PEGS=np.array([.282,.18,.094])
IRON=np.array([.062,.049,.037])
DUST=np.array([.177,.141,.096])
CHALK=np.array([.354,.315,.246])
GRIT=np.array([.274,.211,.156])
RED=np.array([.321,.132,.062])
BURN=np.array([.043,.029,.021])
FLAX=np.array([.551,.459,.306])
PITCH=.904
PEAK=5.854


class Shop:
    """Build once in metres about a local origin, then translate for either test."""
    def __init__(self,ground,trial):
        self.ground=ground
        self.trial=trial
        self.origin=np.array(SITES[trial])
        self.rng=np.random.default_rng(75412)
        self.groups={}
        self.colliders=[]

    def group(self,label,material):
        if label not in self.groups:
            self.groups[label]=YardGroup("Common oven | "+label,material)
        g=self.groups[label]
        if g.material!=material:
            raise ValueError("label reused for different construction "+label)
        return g

    def beam(self,g,p,q,w,h,axis,tint=OAK,n=14):
        timber(g,p,q,w,h,int(self.rng.integers(1,10003)),udir=axis,
               bevel=min(w,h)*.114,cuts=(n,4,3),segments=3,
               tint=colour(tint,self.rng.uniform(.842,1.149)),
               weather=self.rng.uniform(.153,.374),wander=min(w,h)*.029,knot=True)

    def block(self,p,q,extra=0.):
        a=np.minimum(p,q)[:2]-extra+self.origin[:2]
        b=np.maximum(p,q)[:2]+extra+self.origin[:2]
        self.colliders.append([*map(float,a),*map(float,b)])

    def finish(self):
        for g in self.groups.values():
            if not g.first:
                continue
            g.points=[np.concatenate(g.points)+self.origin]
            obj=g.object()
            obj['holding_structure']='Common oven'
            obj['oven_trial']=self.trial
            obj['holding_material']=FAMILY[g.material]
        return self.colliders


def chart(g,uv=None):
    """Append a metre chart after a bulk shape built outside YardGroup.grid."""
    p=g.points[-1]
    if uv is None:
        # Skew a little in each plane to keep the narrow edge charts open.
        uv=p@np.array([[.931,-.173],[.622,.891],[.179,.817]])
    if len(uv)!=len(p):
        raise ValueError("bad bulk chart "+g.name)
    g.charts.append(np.column_stack((uv,np.full(len(p),g.material))))


def blocks(shop,g,cells,dye,age=.0,thin=False,chart_axes=None):
    """A batch of chipped stone, tiles or smaller threshold pavers."""
    p,u,v,z=np.stack(cells).transpose((1,0,2))
    courses(g,p,u,v,z,dye,shop.rng,age,thin)
    chart(g,None if chart_axes is None else g.points[-1]@chart_axes)


def sheet(g,xyz,dye,reverse=False,gloss=.013,rough=.871,chart_axes=None):
    """Return a continuous material on both faces and around every edge."""
    keep=np.ones(np.subtract(xyz.shape[1:3],1),bool)
    skin(g,xyz,dye,gloss,rough,keep,reverse)
    chart(g,None if chart_axes is None else g.points[-1]@chart_axes)


def lengths(shop,a,b,size):
    n=max(1,round((b-a)/size))
    widths=shop.rng.uniform(.738,1.259,n)
    if n>=3:
        widths[0]*=shop.rng.uniform(.586,1.139)
    ends=np.r_[a,a+np.cumsum(widths)*(b-a)/widths.sum()]
    return zip((ends[1:]+ends[:-1])*.5,np.diff(ends))


def rubble(shop,p,q,depth,high,*,base=-.112,hue=CHALK,spacing=.269,collision=True):
    """Short irregular chalk beds in a continuous soil core."""
    axis=unit(q-p)
    side=np.cross(Z,axis)
    g=shop.group("Earth joints",EARTH)
    z=.5*(base+high)
    rod(g,p+Z*z,q+Z*z,depth-.043,high-base-.019,DUST,side,.116)
    length=np.linalg.norm(q-p)
    facing(shop.group("Packed stone",STONE),shop.rng,p,length,depth,axis,side,
           base,high,hue/CHALK,spacing)
    if collision:
        shop.block(p-.5*depth*side,q+.5*depth*side,.017)


def loose_stones(shop,g,points,radii,tint):
    """A few flattened, unequal pieces of flint or charcoal."""
    n=len(points)
    p=shop.rng.uniform(-.55,.55,n)[:,None]
    axis=X*np.cos(p)+Y*np.sin(p)
    side=np.cross(Z,axis)
    a,b,c=radii.T
    blocks(shop,g,list(zip(points,axis*a[:,None],side*b[:,None],Z*c[:,None])),
           tint,thin=True)
