"""Split stone, diminishing courses and weathering at St Martin's."""
import numpy as np

from aperture_craft import colour, mix, noise, ramp
from holding_church_parts import SLATE, row


def beds(r0,r1,fall):
    """Sort the heaviest slabs to the foot of each roof, working in batches."""
    length=(r1-r0)*np.hypot(1.,fall)
    # The continuous nave roof is made in three portions to clear the
    # tower and north aisle. Do not start the smallest grade a second time.
    if fall==.741:
        grade=.171+.157*(r0+r1)*.5/8.478
        spread=.066 if r0<1. else .084
    else:
        grade=.239
        spread=.227
    n=max(2,round(length/grade))
    step=np.searchsorted([.132,.447,.808],(np.arange(n)+.5)/n)
    gauge=1.+spread*np.array([-1.,-.447,.36,1.])[step]
    return r0+(r1-r0)*np.r_[0.,gauge.cumsum()]/gauge.sum()


def widths(rng,lo,hi,margin):
    """Variable side-by-side widths, keeping full stones against the verge."""
    span=hi-lo
    target=.169+.611*margin
    count=max(1,round(span/target))
    w=rng.uniform(.699,1.419,count)
    narrow=rng.random(count)<.163
    w[narrow]*=.666
    w[0]=rng.uniform(.836,1.446)
    w[-1]=rng.uniform(.841,1.379)
    w*=span/w.sum()
    return zip(lo+np.cumsum(w)-w*.5,w)


def lay(f,cuts):
    """Dress a distinct broken tail on the visible margin of each slate."""
    g=f.group("Stone slates","slate")
    p,a,b,c=np.stack(cuts).transpose((1,0,2))
    count=len(p)
    if (np.einsum("ij,ij->i",np.cross(a,b),c)<=0.).any():
        raise ValueError("inverted slate frame")
    rng=f.rng
    outline=np.array([[-.881,-1.],[.026,-1.],[.916,-1.],[1.,-.882],
                      [1.,-.226],[1.,.587],[1.,.864],[.91,.971],[.627,1.],
                      [.318,1.],[.061,1.],[-.236,1.],[-.526,1.],[-.841,.981],
                      [-.983,.828],[-1.,.316],[-1.,-.361],[-.987,-.891]])
    n=len(outline)
    u,v=outline.T
    # Keep the side joints close and leave a sharp irregular split at the
    # lower lip. Several slates have lost one of their exposed corners.
    along=u+rng.uniform(-.014,.012,(count,n))
    foot=ramp(v,.546,1.)
    toe=rng.uniform(.016,.186,(count,1))
    scar=ramp(rng.random((count,1)),.707,1.)
    hand=rng.choice([-1.,1.],(count,1))
    chip=scar*foot*ramp(hand*u,.271,.997)
    along-=hand*.174*chip
    notch=rng.uniform(-.059,.061,(count,n))*foot
    notch-=chip*toe+rng.uniform(.0,.063,(count,n))*foot
    tail=v+notch+rng.uniform(-.059,.056,(count,1))*u*foot
    side=a[:,None,:]*along[...,None]+b[:,None,:]*tail[...,None]
    # A partly chipped lower arris and a harder top edge. The four layers
    # keep the intervening split visible to shallow rays.
    size=np.array([.945,.994,1.,.981])[None,:,None,None]
    bevel=rng.uniform(-.013,.012,(count,4,n,1))
    sweep=rng.uniform(-.144,.156,(count,1))*u+rng.uniform(-.089,.114,(count,n))
    rise=np.array([-1.,-.637,.688,1.])[None,:,None]
    axial=rise+sweep[:,None,:]+rng.uniform(-.067,.067,(count,4,n))
    xyz=p[:,None,None,:]+(size+bevel)*side[:,None,:,:]+c[:,None,None,:]*axial[...,None]
    # Quarry colour and mineral deposits vary over several courses, while
    # run-off follows local water paths. Every face still receives real sun.
    x,y,z=xyz.transpose((3,0,1,2))
    run=x+.113*y+.18*np.sin(z*1.36+.36*y)
    cloud=noise(.443*x+.13*y,.553*z,63)
    scale=noise(1.35*run,1.24*z,47)
    bands=noise(5.016*run+.378*cloud,.668*z,49)
    grain=noise(10.71*x+2.79*y,9.072*z,51)
    patina=ramp(.831*cloud+.443*scale+.197*grain,-.126,.817)
    runoff=ramp(bands+.628*scale-.266*cloud,.271,.873)
    lichen=ramp(.664*scale+.661*grain+.212*cloud,.434,.86)
    slab=mix(SLATE,[.097,.121,.139],rng.uniform(.081,.673,count))
    body=mix(slab,[.316,.246,.154],rng.uniform(.034,.611,count))[:,None,None,:]
    dye=mix(body,[.101,.086,.057],.506*patina+.181*runoff)
    dye=mix(dye,[.314,.314,.19],.594*lichen)
    tones=rng.uniform(.792,1.298,(count,1,1))
    light=tones*(.961+.148*bands+.121*grain+.094*scale-.243*runoff)
    light*=1.-.088*foot+.138*chip[:,None,:]
    row(g,xyz,colour(dye,light),.019,.784+.091*patina-.089*runoff)
