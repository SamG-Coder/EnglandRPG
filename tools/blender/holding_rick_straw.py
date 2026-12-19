"""Crushed cut ends and lengthwise grain for the West Row rick only.

The maps wrap in metres. A flattened straw exposes some flank at a cut,
with loose shreds lying across the ends behind it.
"""
import numpy as np

from holding_build_maps import smooth

CUT, CULM = 35, 36
FAMILY = {CUT: 'rick_cut', CULM: 'rick_culm'}
SPEC = {
    'rick_cut':  (576, 576, .212, .212, 1427, .945),
    'rick_culm': (384, 480, .144, .180, 6193, .953),
}


def shreds(f):
    """Lay short split husks at varying angles over the underlying stems."""
    relief=np.zeros((f.h,f.w),'f')
    pale=np.zeros_like(relief)
    rng=f.rng
    for n,num in ((11,385),(24,291),(49,149)):
        def field(lo,hi):
            return rng.uniform(lo,hi,(num,1,1)).astype('f')
        i=rng.integers(0,f.w,(num,1,1))
        j=rng.integers(0,f.h,(num,1,1))
        a=field(.0,2.*np.pi)
        u,v=np.cos(a),np.sin(a)
        j0=np.arange(-n,n+1)
        x=j0[None,None,:]
        y=j0[None,:,None]
        t=((x*u+y*v)/field(.57*n,.947*n)).astype('f')
        r=field(1.16,3.37)*(1.-.44*t)
        w=((x*v-y*u).astype('f')+field(-2.1,2.1)*t*t)/np.maximum(.52,r)
        # A bent centreline, split edges and a taper at the broken end.
        edge=smooth((1.24-np.abs(w))*2.6)*smooth((1.-np.abs(t))*4.7)
        split=.21*np.sin(w*8.+t+field(.0,6.28))
        ridge=edge*(.854+.117*np.cos(w*4.)+.37*split)
        tint=field(.46,1.002)+split
        idx=((j+y)%f.h,(i+x)%f.w)
        np.maximum.at(relief,idx,ridge)
        np.maximum.at(pale,idx,ridge*tint)
    return relief,pale


def cut(f):
    """A mix of oblique, broken and almost closed straw ends."""
    # Preserve the darker openings at a close viewing distance. Broken
    # edges expose strips of the shaft beneath the almost transverse cuts.
    n=45
    bend,tuft,chaff=f(18),f(10,13),f(27,24)
    angle=2.1*f(8)+1.19*f(17,14)
    x=f.u*n+.289*bend+.133*chaff
    y=f.v*n+.24*f(21)+.21*tuft
    i,j=np.floor(x).astype('i'),np.floor(y).astype('i')
    x,y=x-i.astype('f'),y-j.astype('f')
    grain=f(402)
    cells=f.rng.uniform(-1.,1.,(n,n,6)).astype('f')
    nearest=np.full(x.shape,8.,'f')
    shade=np.zeros_like(nearest)
    hollow=np.zeros_like(nearest)
    grainline=np.zeros_like(nearest)
    for b in (-1,0,1):
        for a in (-1,0,1):
            cx,cy,turn,r,h,tint=cells[(j+b)%n,(i+a)%n].transpose(2,0,1)
            dx=x-.5-a-.42*cx
            dy=y-.5-b-.42*cy
            u,v=np.cos(angle+turn*.73),np.sin(angle+turn*.73)
            along=(dx*u+dy*v)/(.689+.19*r)
            across=(dy*u-dx*v+.074*along*along*h)/(.419+.137*h)
            slit=across+.21*r+.27*turn
            d=np.hypot(along,across)+.046*grain
            choose=d<nearest
            opening=np.hypot(along*1.04+.137*turn,slit*(1.142-.33*h))
            hole=smooth((.729-opening)*5.32)*smooth(1.067+.869*h-.487*tuft)
            hollow=np.where(choose,hole,hollow)
            shade=np.where(choose,tint,shade)
            line=np.sin(7.4*across+1.711*turn)+.61*np.cos(13.*across+along)
            grainline=np.where(choose,line,grainline)
            np.minimum(nearest,d,out=nearest)
    shell=smooth((1.26-nearest)*2.3)
    rim=smooth((.248-abs(.793-nearest))*5.87)
    shred,pale=shreds(f)
    fibre=grainline*shell*(1.-hollow)
    relief=.00092*shell+.00038*rim-.00136*hollow+.00023*shade
    z=relief+.00014*chaff+.00011*fibre+.000066*grain+.00109*shred
    value=.356+.574*shell+.295*rim-.662*hollow+.184*shade+.064*fibre
    value+=.124*tuft+.107*chaff+.043*grain
    value=value*(1.-.78*shred)+.375*shred+.941*pale
    warm=.064*shade-.092*shred+.075*bend+.049*chaff
    rough=.864+.043*chaff-.049*shred-.046*rim+.053*hollow
    return z*.738,value,warm,rough


def culm(f):
    """Compressed shafts with exposed outer skins, checks and long splits."""
    twist=f(10,3)
    rub=f(49,5)
    fibre=f(276,23)
    stain=f(17,5)
    grain=f(321,387)
    bend=.0132*twist+.0035*f(31,4)+.0013*rub
    u=f.u+bend
    v=f.v+.047*f(14,4,du=bend)
    field=f.rng.uniform(-1.,1.,(3,47,3)).astype('f')
    span=np.full((f.h,f.w),4.,'f')
    lit=np.zeros_like(span)
    split=np.zeros_like(span)
    # Independent lengths run past each other. The edge of a split sheath
    # casts a fine ridge alongside the adjacent, often paler, exposed fibre.
    for row in range(3):
        along=(v*3.+row)%3.-1.5
        for col in (-1,0,1):
            i=np.floor(u*47.).astype('i')+col
            skew,hue,length=field[row,i%47].transpose(2,0,1)
            x=(u*47.-i.astype('f')-.5+.31*skew+.24*along*length)
            x+=.037*fibre+.113*hue
            y=np.maximum(.0,abs(along+.16*hue)-(.716+.15*length))
            d=abs(x)/(.53+.113*length)+y*5.7
            seam=smooth((.151-abs(x+.271*skew))*8.)*smooth(.702-hue+.43*rub)
            choose=d<span
            split=np.where(choose,seam,split)
            lit=np.where(choose,hue,lit)
            np.minimum(span,d,out=span)
    shell=smooth((1.247-span)*1.12)
    z=.00147*shell+.00028*lit+.00019*stain+.000131*fibre
    z+=.00012*grain-.00038*split+.00026*rub
    value=.573+.608*shell+.221*lit+.152*fibre+.065*grain
    value+=.117*stain-.237*split+.103*rub
    return z*.693,value,.106*stain+.122*lit-.084*shell,.811-.041*lit+.072*split+.045*grain


RECIPES = {'rick_cut': cut, 'rick_culm': culm}
