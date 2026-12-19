"""Split billets, scales and the recessed cracks beneath those scales."""
import numpy as np

from aperture_craft import TAU, colour, cos, mix, noise, ramp, sin
from holding_build_roof import sample
from holding_hob import HOT, BLACK, DUST, flake
from holding_yard_forms import UP as Z, stem
from holding_yard_surface import BARK, END


def channel(g,start,stop,left,right,rng):
    """Extrude short discontinuous patches in the bottom of a fissure."""
    p=left[start:stop]
    q=right[start:stop]
    a=TAU*np.arange(8)/8.
    t=np.linspace(.0,1.,len(p))
    taper=.281+.719*ramp(t,.0,.213)*ramp(t,1.,.823)
    width=taper*rng.uniform(.464,.89,len(t))
    across=width[:,None]*cos(a)
    rings=mix(p[:,None,:],q[:,None,:],.5+.5*across)
    rings+=Z*(.00024+.00094*sin(a))[None,:,None]
    tint=colour(BLACK,rng.uniform(.86,1.63,(len(t),1)))
    g.grid(rings,tint,.005,.841,around=True,caps=True)


def scales(bed,upper,taxis,count,axis,width):
    """Lay torn black and powder-grey islands onto the two lips of the cleft."""
    rng=bed.rng
    b=upper.shape[1]
    across=np.linspace(.0,1.,b)
    angle=np.arctan2(axis[1],axis[0])
    for i in range(count):
        s=rng.uniform(.041,.972)
        u=rng.uniform(.114,.85)
        t=np.array([s,s-.019,s+.019,s,s])
        v=np.array([u,u,u,u-.115,u+.115])
        centre,left,right,low,high=sample(taxis,across,upper,t,v)
        dark=rng.random()<.719
        colour0=BLACK*rng.uniform(.372,1.87) if dark else DUST*rng.uniform(.246,.856)
        w=rng.uniform(.006,.022)
        d=width*rng.uniform(.061,.191)
        h=rng.uniform(.00169,.00412)
        along=(right[2]-left[2])/np.linalg.norm(right-left)
        cross=(high[2]-low[2])/np.linalg.norm(high-low)
        slope=np.array([along*w,cross*d])
        flake(bed.scales,centre+.00031*Z,(w,d),h,colour0,rng,
              angle=angle+rng.uniform(-.219,.219),sides=7,uv_scale=1.32,slope=slope)


def splinters(bed,xyz,taxis,axis,side,seed):
    """Thin lengths of bark turning back from the split on either flank."""
    rng=np.random.default_rng(bed.key*193+seed*11)
    u=np.linspace(.0,1.,xyz.shape[1])
    for sign in (-1,1):
        for _ in range(9 if bed.full else 6):
            a=rng.uniform(.041,.84)
            b=min(.971,a+rng.uniform(.088,.334))
            t=np.linspace(a,b,10)
            s=rng.uniform(.062,.244)+.022*sin(t*13.+rng.uniform(.0,TAU))
            if sign<0:
                s=1.-s
            p=sample(taxis,u,xyz,t,s)
            up=side*sign+.228*Z
            cross=np.cross(up,axis)
            angle=TAU*np.arange(7)/7.
            end=np.linspace(.0,1.,len(t))
            width=rng.uniform(.0019,.0064)
            curl=rng.uniform(.0016,.0037)
            arc=.31+.69*sin(np.pi*end)
            p+=((.51*sin(np.pi*end)-.151)*curl)[:,None]*up
            curl*=rng.uniform(.868,1.152)
            ring=width*cos(angle)[:,None]*cross+curl*sin(angle)[:,None]*up
            surface=p[:,None,:]+arc[:,None,None]*ring
            tint=BLACK*rng.uniform(.279,.899) if rng.random()<.711 else DUST*rng.uniform(.192,.511)
            shade=colour(tint,rng.uniform(.741,1.163,(len(t),len(angle))))
            bed.scales.grid(surface,shade,.012,.889,around=True,caps=True)


def cuts(bed,xyz,seed):
    """Keep the heart of the original bole to one side of both splits."""
    rng=np.random.default_rng(1728+seed)
    # The plane of a split seldom passes through the very centre of
    # the parent stem. Both cuts share its offset in the end-grain map.
    away=rng.uniform(.041,.103,2)*rng.choice([-1.,1.],2)
    for _,uv,_,end,_,_ in bed.fuel.cuts[-2:]:
        uv[:,:2]+=away
        bed.fuel.charts[-1][-2+end,:2]+=away
    for edge in (xyz[0],xyz[-1]):
        # Narrow darkened checks run from the bark and the long cleft
        # into the end face. Start a little inside the worn arris.
        centre=edge.mean(axis=0)
        normal=np.cross(edge-centre,np.roll(edge,-1,axis=0)-centre).sum(axis=0)
        normal/=np.linalg.norm(normal)
        for k in (14,int(rng.integers(32,43))):
            p=edge[k]
            along=centre-p
            cross=np.cross(along,normal)
            cross/=np.linalg.norm(cross)
            t=np.linspace(.0,1.,9)
            line=p+(.017+rng.uniform(.491,.972)*t[:,None])*along
            line+=rng.uniform(-.0011,.0011,(len(t),1))*cross
            width=rng.uniform(.0011,.0023)*(.21+.79*(1.-t))
            a=TAU*np.arange(6)/6.
            ring=cos(a)[:,None]*normal*.413+sin(a)[:,None]*cross
            patch=line[:,None,:]+width[:,None,None]*ring
            bed.scales.grid(patch,BLACK*.316,.009,.864,around=True,caps=True)


def billet(bed,p,q,w,h,seed,charred=1.):
    """A worn half-round with a cleft across its upper split surface."""
    rng=bed.rng
    p,q=np.asarray(p),np.asarray(q)
    axis=(q-p)*np.array([1.,1.,.0])
    axis/=np.linalg.norm(axis)
    side=np.cross(Z,axis)
    n=71 if bed.full else 56
    t=np.r_[.0,.004,.011,np.linspace(.022,.973,n),.986,.995,1.][:,None]
    track=p+(q-p)*t
    track+=sin(t*np.pi)*(.128*w*side+.138*h*Z)
    turn=.193*sin(t*7.51+seed)+.184*noise(t*12.4,.538,seed)+.062*noise(t*37.,1.,seed)
    spread=noise(t*17.,.41,seed+31)
    burn=ramp(t,.013,.23)*ramp(t,.982,.769)
    gap=.042+.068*burn+.027*spread
    split=(.00471+.00204*noise(t*8.34,.71,seed+47))*burn
    left=-.922+(turn-1.862*gap+.922)*np.linspace(.0,1.,11)
    right=turn+1.862*gap+(.924-turn-1.862*gap)*np.linspace(.0,1.,11)
    throat=turn+gap*np.array([-1.34,-.956,-.738,-.625,.625,.738,.956,1.34])
    v=np.concatenate((left,throat,right),axis=1)
    ripple=noise(t*12.22,v*2.81,seed+6)
    grain=noise(t*6.03,v*11.19,seed+17)
    ridge=noise(t*2.147,v*3.16,seed+8)
    # One face retains a strip of the original round. Form fracture lips
    # with three shoulder stations on either side of a recessed channel.
    upper=.948-.529*v*v-.118*v+burn*(.098*ripple+.083*grain+.048*ridge)
    # The axe shears off an oblique chord near the end. Leave less
    # unburned stock at the narrower end and a shallow broken arris.
    heel=ramp(t,.091,.0)+ramp(t,.901,1.)
    lean=.112*sin(seed*.873)+.134*cos(seed*1.764)
    shear=.243+.123*cos(seed+3.11*t)
    upper-=heel*(shear*(1.-v*v)+lean*v*(1.-abs(v)))
    upper[:,11:19]+=split/h*np.array([.161,.238,.113,-1.,-1.,.08,.247,.123])
    down=np.array([.961,.997,.979,.932,.809,.661,.482,.224,-.103,-.312,-.553,-.766,-.916,-.984,-.999,-.969])
    rise=np.array([.269,.141,-.139,-.343,-.578,-.72,-.853,-.913,-.947,-.863,-.811,-.647,-.41,-.17,.147,.421])
    bottom=rise+.064*noise(t*17.,np.arange(len(down))*1.16,seed+82)
    v=np.concatenate((v,down+0.*t),axis=1)
    z=np.concatenate((upper,bottom),axis=1)
    end=(1.-.137*heel)
    width=w*(1.-.132*t+.074*spread)*end
    height=h*(1.-.121*t+.088*noise(t*9.1,.211,seed+9))*end
    xyz=track[:,None,:]+(v*width)[...,None]*side+(z*height)[...,None]*Z
    # Carry the split along its fibres to a broken, canted end grain.
    offset=(.192+.098*cos(seed))*(v*width)+(.071+.103*sin(seed))*(z*height)
    xyz+=axis*(offset*heel)[...,None]
    heat=np.linalg.norm((xyz[...,:2]-HOT)/[.136,.161],axis=-1)
    exposed=ramp(heat+.174*noise(v*3.98,t*7.491,seed),.74,1.741)
    exposed*=.412+.531*heel+.167*(1.-charred)
    bark=mix([.051,.029,.018],[.133,.078,.049],.593*heel+.191*v)
    scale=.832+.241*noise(v*7.43,t*14.,seed+81)+.14*z
    bark+=np.array([.046,.022,.009])*(heel*exposed*1.61)[...,None]
    tint=mix(BLACK,bark,exposed)
    powder=ramp(.62*noise(v*5.07,t*8.91,seed+45)+.41*z,.417,.996)
    tint=mix(tint,DUST,.571*powder)
    tint[:,13:17]*=.453
    bed.fuel.grid(xyz[:,::-1],colour(tint,scale)[:,::-1],.009,.893,
                  around=True,caps=True,cap_material=END)
    cuts(bed,xyz,seed)
    # A narrow dull interval separates the brightest parts. Keep these
    # inside the live part of the fire and below the charred shoulders.
    active=heat[:,14]<1.105
    active[:6]=False
    active[-6:]=False
    for a,b in ((.112,.404),(.446,.691),(.721,.914)):
        take=np.flatnonzero(active&(t[:,0]>=a)&(t[:,0]<=b))
        if len(take)>=4:
            channel(bed.cracks,take[0],take[-1]+1,xyz[:,14],xyz[:,15],rng)
    count=33 if bed.full else 25
    for portion in (xyz[:,:12],xyz[:,18:30]):
        scales(bed,portion,t[:,0],count,axis,w)
    splinters(bed,xyz[:,30:],t[:,0],axis,side,seed)


def billets(bed):
    # Grounded lengths about the hot hollow and a shorter, slanting
    # split resting against a neighbour. There is no iron fire furniture.
    if bed.full:
        pieces=[((-.081,-.319,.041),(.351,-.242,.051),.046,.039),
                ((.088,-.317,.108),(.038,.078,.045),.047,.038),
                ((.003,-.106,.127),(.365,.072,.04),.044,.036),
                ((.348,-.396,.029),(.166,-.213,.139),.034,.027),
                ((.367,.164,.029),(.212,-.062,.132),.023,.021)]
    else:
        pieces=[((.022,-.386,.043),(.291,-.232,.051),.042,.034),
                ((.074,-.25,.057),(.01,.072,.048),.038,.036),
                ((.006,-.06,.108),(.352,-.027,.042),.048,.031),
                ((.417,-.209,.028),(.216,-.284,.105),.033,.026)]
    for i,(a,b,w,h) in enumerate(pieces):
        billet(bed,a,b,w,h,bed.key+214*i,.341 if i==4 else 1.)


def brush(bed):
    """Bent and forked brush ends, burned short on the inner side."""
    rng=bed.rng
    if bed.live:
        across=((-.19,-.204,.021),(.066,-.333,.084))
        hot=((.152,-.198,.061),(.24,-.039,.094))
        if bed.full:
            # Leave the cut faces clear. One narrow branch lies against
            # the shoulder of the stock and two lie low among the cinders.
            ends=[((.009,-.308,.083),(.197,-.455,.002)),
                  ((.138,-.337,.021),(.393,-.311,.002)),across,
                  ((.223,-.031,.093),(.446,.028,.016)),hot,
                  ((.016,.091,.053),(.201,.206,.014)),
                  ((.247,-.187,.046),(.441,-.137,.016))]
        else:
            ends=[((.004,-.253,.074),(.197,-.455,.006)),
                  ((.158,-.338,.066),(.394,-.243,.037)),across,
                  ((.237,-.051,.099),(.446,.137,.016)),hot]
    else:
        ends=[((.306,-.161,.026),(.239,-.044,.026)),
              ((-.027,-.264,.024),(.127,-.237,.028))]
    for i,(start,end) in enumerate(ends):
        t=np.linspace(.0,1.,17)
        p=mix(start,end,t)
        p+=np.array([.011*cos(i),.009*sin(i),.008])*sin(t*np.pi)[:,None]
        p+=.0013*rng.uniform(-1.,1.,p.shape)
        radius=rng.uniform(.0044,.0087)
        r=radius*(1.-.29*t+.103*sin(t*6.+i))
        shade=BLACK*rng.uniform(.41,1.876)
        stem(bed.fuel,p,r,shade,key=bed.key+i,sides=13,material=BARK)
        if i%2:
            s=np.linspace(.0,1.,9)
            line=mix(p[7],p[13],s)
            axis=p[13]-p[7]
            axis/=np.linalg.norm(axis)
            line+=np.cross(Z,axis)*(.047*s**1.36)[:,None]
            line+=Z*(.038*s+.009*sin(s*np.pi))[:,None]
            stem(bed.fuel,line,radius*(.754-.471*s),shade,key=bed.key+i+47,
                 sides=11,material=BARK)
