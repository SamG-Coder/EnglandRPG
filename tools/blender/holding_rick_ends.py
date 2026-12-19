"""The broken outside ends of the West Row stack. Recess each hollow physically."""
import numpy as np

from aperture_craft import TAU, colour, cos, sin
from holding_build_parts import Z


def unit(a):
    return a/np.linalg.norm(a,axis=-1,keepdims=True)


def tubes(g,rng,start,end,shade):
    """Cut a ring through the wall, then turn down into the actual open lumen."""
    n=len(start)
    axis=unit(end-start)
    major=unit(np.cross(Z,axis))
    minor=np.cross(axis,major)
    phase=rng.uniform(.0,TAU,(n,1))
    angle=TAU*np.arange(6)/6.+phase
    r=rng.uniform(.00129,.00286,(n,1))
    r*=1.+.038*sin(angle[:,:1])
    flat=rng.uniform(.631,.997,(n,1))
    oval=cos(angle)[...,None]*major[:,None]+(flat*sin(angle))[...,None]*minor[:,None]
    wall=(r*(1.+.07*cos(angle*2.+phase)))[...,None]*oval
    # A small bevel on some ends, a ragged slant and a darker broken edge on others.
    shear=r*rng.uniform(-1.49,1.23,(n,1))*sin(angle+.32*phase)
    shear+=.14*r*sin(angle*3.+phase)
    slope=shear[...,None]*axis[:,None]
    inner=rng.uniform(.574,.791,(n,1,1))
    point=end[:,None]+wall+slope
    lip=end[:,None]+inner*(wall+slope)
    low=end[:,None]+inner*(wall*.834+slope)-axis[:,None]*rng.uniform(.0039,.008,(n,1,1))
    base=start[:,None]+1.037*wall
    p=np.stack((base,point,lip,low),axis=1)
    gain=rng.uniform(.691,1.332,(n,1,1))
    gain=gain*(1.+.139*sin(3.*angle+phase))[:,None]
    gain=gain*np.array([.721,1.036,1.203,.244])[None,:,None]
    # Close the buried foot and the very bottom of the recess. A small
    # taper at each avoids coplanar cap fans after conversion to float32.
    for shape,rgb,u in zip(p,colour(shade,gain),axis):
        g.grid(shape,rgb,.012,.849,around=True,caps=True)
        g.points[-2]-=u*.0018
        g.points[-1]-=u*.0031


def husks(g,rng,start,end,fold,shade,middle=None):
    """Bent, split skins cross several of the projecting stalks."""
    n=len(start)
    if middle is None:
        middle=end-.228*(end-start)+.0061*fold
    end=end+fold*rng.uniform(.017,.064,(n,1))-Z*rng.uniform(.003,.038,(n,1))
    # Near the stand, the overhanging tips bend along the laid bedding.
    for ring in (middle,end):
        ring[:,2]=np.maximum(ring[:,2],.004+.211*abs(ring[:,2]))
    p=np.stack((start,middle,end),axis=1)
    direction=unit(np.gradient(p,axis=1))
    a=unit(np.cross(middle-start,end-middle))[:,None]
    b=np.cross(direction,a)
    angle=np.pi*(np.arange(4)/2.+.226)
    width=rng.uniform(.00221,.00483,(n,1,1))*np.array([1.,1.,.342])[None,:,None]
    h=a[:,:,None]*cos(angle)[:,None]+b[:,:,None]*sin(angle)[:,None]*.203
    shape=p[:,:,None]+width[...,None]*h
    light=rng.uniform(.641,1.279,(n,1,1))*rng.uniform(.76,1.108,(n,3,4))
    for xyz,rgb,u in zip(shape,colour(shade,light),direction):
        g.grid(xyz,rgb,.012,.827,around=True,caps=True)
        g.points[-2]-=u[0]*.0018
        g.points[-1]+=u[-1]*.0013


def heel(g,start,radial,tangent,width,i,tint,rim,shoulder,waist):
    """Gather the broken stalks into small groups with varied break lengths."""
    rng=np.random.default_rng(13072+i)
    count=25+int(np.rint(2.1*sin(2.178*i)))
    j=np.arange(count)
    a=j*2.39996+.711*i+rng.uniform(-.29,.25,count)
    d=np.sqrt((j+rng.uniform(.13,.876,count))/count)
    centre=tangent*(width*d*cos(a))[:,None]-Z*(.103*d*sin(a))[:,None]
    n=7
    phase=rng.uniform(.0,TAU,(count,1))
    t=phase+np.arange(n)*2.39996
    r=np.sqrt(np.arange(n)+.2)*rng.uniform(.0077,.0141,(count,1))
    pad=centre[:,None]+((r*cos(t))[...,None]*tangent+(r*sin(t))[...,None]*Z)
    angle=rng.uniform(.0,TAU,(count,1))+.491*sin(t)
    slew=cos(angle)[...,None]*tangent+sin(angle)[...,None]*Z
    coarse=rng.uniform(.022,.094,(count,1))
    straight=coarse+rng.uniform(-.012,.026,(count,n))
    # A bundle leans as one across the one beneath it. Lateral motion of the
    # exposed group is shared, with a little more variation at broken tips.
    side=tangent*(.016*sin(2.56*i)+.012*cos(a*3.+i))[:,None]
    fall=Z*(.008*sin(a*4.83+i)+.0085*cos(3.23*i)-.007)[:,None]
    lean=(side+fall)[:,None]
    root=start+pad*np.minimum(.81,.405/np.maximum(d,.01))[:,None,None]
    root-=radial*rng.uniform(.071,.093,(count,n,1))
    root-=lean*.083
    tip=start+pad+lean+radial*straight[...,None]+slew*rng.uniform(.007,.032,(count,1,1))
    tip[:,:,2]=np.maximum(tip[:,:,2],.006+.167*abs(tip[:,:,2]))
    tone=tint*np.array([1.012,.99,1.063])

    def span(a,b):
        return [p[:,a:b].reshape(-1,3) for p in (root,tip,slew)]

    u,v,_=span(0,5)
    tubes(g,rng,u,v,tone)
    husks(g,rng,*span(5,7),tone)

    # Split outer skins lying across the shoulders of the sheaf. Keep these
    # long as they emerge between adjacent bundles and tear across the cuts.
    m=21
    ring=rim-start
    p=np.floor((np.arange(m)+rng.uniform(.1,.96,m))*len(ring)/m).astype(int)
    s=waist[p]-start
    root=start+.517*s-.061*radial
    turn=tangent*rng.uniform(-.028,.029,(m,1))+Z*rng.uniform(-.019,.019,(m,1))
    middle=start+(shoulder[p]-start)*rng.uniform(1.034,1.158,(m,1))+.277*turn
    tip=start+ring[p]*rng.uniform(1.035,1.12,(m,1))+.035*radial+turn
    axis=unit(np.cross(radial,ring[p]))
    fold=unit(axis*rng.choice((1.,-1.),(m,1))+.421*unit(turn))
    husks(g,rng,root,tip,fold,tone*.906,middle)
