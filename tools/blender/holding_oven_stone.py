"""Broken chalk and fire-darkened platform facings in beds of varying height."""
from math import ceil
import numpy as np
from holding_build_stone import cut, piece
from holding_build_parts import Z
from aperture_craft import noise, colour


def faces(rng,length,base,high,spacing):
    """Allow one deep stone to carry two narrow beds and small joint packings."""
    n=max(2,ceil((high-base)/.174))
    heights=rng.uniform(.752,1.257,n)
    bounds=np.r_[base,base+np.cumsum(heights)*(high-base)/heights.sum()]
    scale=rng.uniform(1.43,1.785)
    sites=[]
    for j,(a,b) in enumerate(zip(bounds,bounds[1:])):
        u=0.
        average=spacing*rng.uniform(.88,1.122)
        while u<length-.01:
            gap=average*rng.uniform(.59,1.299)
            if u+gap+.114>length:
                gap=length-u
            x=u+rng.uniform(.383,.626)*gap
            h=a+(b-a)*rng.uniform(.295,.704)
            if not j or j==n-1 or rng.random()>.111:
                sites.append([x,h*scale])
            u+=gap
    xy=np.array(sites)
    for x,h in sites:
        outline=[(0.,base*scale),(length,base*scale),(length,high*scale),(0.,high*scale)]
        dist=np.sum((xy-[x,h])**2,axis=1)
        for i in np.argsort(dist)[1:]:
            if dist[i]>1.51:
                break
            u,v=sites[i]
            outline=cut(outline,u-x,v-h,.5*(u*u+v*v-x*x-h*h))
        if rng.random()<.117 and np.ptp(np.array(outline)[:,0])>.223:
            dx=rng.uniform(-.874,.811)
            at=dx*x+h+rng.uniform(-.059,.051)
            bits=(cut(outline,dx,1.,at),cut(outline,-dx,-1.,-at))
        else:
            bits=(outline,)
        for bit in bits:
            if len(bit)<3:
                continue
            p=np.asarray(bit)
            p[:,1]/=scale
            p=p[np.linalg.norm(p-np.roll(p,1,axis=0),axis=1)>.018]
            if len(p)>=3 and np.ptp(p[:,0])>.059 and np.ptp(p[:,1])>.041:
                yield p


class Facing:
    """Map the house chalk fracture model to free-standing short walls."""
    reverse=False

    def __init__(self,group,start,axis,side,depth,hue):
        self.group=group
        self.start=start
        self.axis=axis
        self.side=side
        self.depth=depth
        self.hue=hue

    def p(self,u,d,z):
        self.uv=np.stack((u+.249*d,z+.167*d),axis=-1)
        return (self.start+u[...,None]*self.axis+z[...,None]*Z
                +((d-.137)*self.depth/.387)[...,None]*self.side)

    def grid(self,xyz,rgb,gloss,rough,*,around,caps):
        shadow=noise(xyz[...,0]*2.461+xyz[...,1]*4.,xyz[...,2]*3.85,706)
        dye=colour(rgb*self.hue,1.+.139*shadow)
        self.group.grid(xyz,dye,gloss,rough,around=around,caps=caps,uv=self.uv)
        # The two fan centres touch the broad weathered faces. Use the
        # same chart as their rims, preserving the chalk flecks across them.
        self.group.charts[-1][-2:,:2]=self.uv[[0,-1]].mean(1)


def facing(group,rng,start,length,depth,axis,side,base,high,hue,spacing):
    sheet=Facing(group,start,axis,side,depth,hue)
    key=int(rng.integers(1,41903))
    for stone in faces(rng,length,base,high,spacing):
        piece(sheet,sheet,stone,rng,key)
