"""Two-bay shelter with open smoke exits, a service shelf and overlapping tiles."""
from math import ceil,pi
import numpy as np

from holding_oven_parts import (X,Y,Z,PEAK,PITCH,OAK,SMOKE,PEGS,CHALK,RED,DUST,
                                STONE,TIMBER,CLAY,EARTH,BARK,
                                colour,mix,noise,ramp,unit,triple,rod,stick,blocks,
                                sheet,rubble,lengths)


def perimeter(s):
    # A two-metre western throat remains open when the oven is in use.
    for sign in (-1,1):
        y=3.278*sign
        p=y*Y
        rubble(s,-2.909*X+p,-.06*X+p,.337,.726 if sign>0 else .993)
        rubble(s,-.06*X+p,2.909*X+p,.337,1.288 if sign>0 else 1.149)
        rubble(s,-2.823*X+sign*1.211*Y,-2.823*X+sign*3.171*Y,.308,.788)
    rubble(s,2.789*X-3.209*Y,2.789*X+3.209*Y,.37,1.627)
    # A thicker face of weathered dark stone interrupts the back wall
    # immediately behind the hot chamber.
    rubble(s,2.654*X-1.523*Y,2.654*X+1.523*Y,.263,2.29,hue=CHALK*.638)
    top=s.group("Serving ledge",TIMBER)
    for sign in (-1.,1.):
        a=1.183*Y*sign-2.823*X+Z*.831
        q=3.166*Y*sign-2.823*X+Z*.831
        for offset in (-.112,.115):
            s.beam(top,a+X*offset,q+X*offset,.223,.094,X,OAK,21)
        for y in (1.527,2.218,2.987):
            for x in (-2.694,-2.973):
                p=x*X+y*Y*sign
                stick(top,p+Z*.791,p+Z*.886,.017,PEGS,end=.015)


def timber_frame(s):
    g=s.group("Pairs and ties",TIMBER)
    pins=s.group("Frame pins",TIMBER)
    common=s.group("Rafters and side plates",TIMBER)
    trusses=(-2.814,-.071,2.788)
    for x in trusses:
        p=x*X
        s.beam(g,p-3.393*Y+2.699*Z,p+3.393*Y+2.699*Z,.247,.296,X,SMOKE,29)
        s.beam(g,p-1.635*Y+4.257*Z,p+1.635*Y+4.257*Z,.164,.187,X,OAK*.7,21)
        for sign in (-1,1):
            a=p+3.196*Y*sign
            t=s.group("Padstones",STONE)
            rod(t,a-.178*X+Z*.146,a+.178*X+Z*.146,.351,.321,CHALK*.672,Y,.331)
            s.beam(g,a+.205*Z,a+2.871*Z,.233,.255,X,OAK*.792,22)
            s.block(a,a,.148)
            q=p+sign*2.315*Y+2.669*Z
            s.beam(g,a+1.761*Z,q,.166,.185,X,OAK*.891,12)
            s.beam(g,p+Z*(PEAK-.241),p+sign*3.471*Y+Z*(PEAK-.241-3.471*PITCH),
                   .187,.254,X,SMOKE,28)
            for y,z in ((3.195,2.662),(3.159,1.869),(2.421,2.676),(1.394,4.257)):
                q=p+y*sign*Y+z*Z
                stick(pins,q-.147*X,q+.147*X,.022,PEGS,end=.018,sides=16)
            for front in (-1,1):
                if abs(x+.758*front)>2.915:
                    continue
                s.beam(g,a+1.859*Z,a+front*.796*X+2.694*Z,.121,.146,Y,OAK,13)
    # Paired door posts give the hand-off and the short queue definite edges.
    for sign in (-1,1):
        p=-2.827*X+1.296*Y*sign
        s.beam(g,p-.028*Z,p+2.806*Z,.19,.186,X,OAK,25)
        s.block(p,p,.121)
        s.beam(g,p+1.884*Z,p+2.69*Z+.783*sign*Y,.113,.117,X,SMOKE)
        q=p+2.611*Z
        stick(pins,q-.117*X,q+.112*X,.0181,PEGS,sides=16)
        for y,z in ((3.196,2.716),(1.661,4.041)):
            a=Y*sign*y+Z*z
            s.beam(common,-3.183*X+a,3.103*X+a,.182,.211,Y,SMOKE,31)
    s.beam(common,-3.211*X+Z*(PEAK-.278),3.215*X+Z*(PEAK-.278),
           .204,.218,Y,SMOKE,34)
    for x in np.linspace(-3.138,3.147,13):
        for sign in (-1.,1.):
            p=x*X+Z*(PEAK-.125)
            s.beam(common,p,p+3.677*(Y*sign-Z*PITCH),.122,.132,X,SMOKE,16)


def windbreak(s):
    """An open western bay, with an infilled panel over the rear masonry."""
    g=s.group("Smoke-dark lining",EARTH)
    for sign in (-1.,1.):
        z0=1.269 if sign>0 else 1.133
        x=np.linspace(-.067,2.794,49)[None,:,None]
        z=np.linspace(z0,2.634,31)[None,None,:]
        t=np.array([-.054,-.045,.047,.069])[:,None,None]
        rough=noise(x*4.69,z*6.52,416)
        d=3.23+t+.013*rough+.017*noise(x*1.728,z*3.178,419)
        p=triple(x,sign*d,z)
        dye=mix([.147,.107,.067],[.322,.261,.17],np.clip(.428+t*5.2+.216*rough,0.,1.))
        sheet(g,p,dye,sign<0.)
    y=np.linspace(-3.153,3.153,108)[None,:,None]
    v=np.linspace(0.,1.,27)[None,None,:]
    z=1.55+v*(1.174+.81*(1.-abs(y)/3.153))
    rough=noise(y*4.514,z*5.176,283)
    t=np.array([-.077,-.062,.071,.087])[:,None,None]
    x=2.811+t+.012*rough+.018*noise(y*1.88,z*1.22,92)
    p=triple(x,y,z)
    soot=np.exp(-.54*y*y)
    dye=mix([.101,.073,.037],[.342,.274,.167],np.clip(.532+4.41*t-.391*soot+.13*rough,0.,1.))
    sheet(g,p,dye,True)
    # Short woven windbreak on one exposed return. Above this edge the
    # front stays open to daylight, the sight of the oven and the queue.
    g=s.group("Woven windbreak",BARK)
    for x in np.linspace(-2.691,-.22,11):
        stick(g,X*x-3.27*Y+Z*.914,X*(x+.016)-3.27*Y+Z*1.821,.0182,
              OAK*.792,end=.0146,sides=13)
    for i in range(30):
        t=np.linspace(0.,1.,82)
        x=-2.731+2.542*t
        y=-3.271+.032*np.cos((x+2.691)*np.pi/.2471+i*pi)
        z=1.011+i*.0237+.009*np.sin(x*5.41+i*.2878)
        line=triple(x,y,z)
        p=np.arange(8)[None,:,None]*(pi*.25)
        radius=s.rng.uniform(.009,.0136)*(1.+.119*np.sin(x*9.38+i))[:,None,None]
        pts=line[:,None,:]+radius*(Y*np.cos(p)+Z*np.sin(p))
        g.grid(pts,colour(OAK,s.rng.uniform(.597,1.098)),.016,.807,around=True,caps=True)


def covering(s):
    """Double-lapped plain clay tiles, laid on the rake in staggered rows."""
    a,b=-3.319,3.256
    width=b-a
    apex=PEAK*Z
    rng=s.rng
    deck=s.group("Roof underlay",EARTH)
    ceramic=s.group("Fired tiles",CLAY)
    frame=s.group("Tile battens",TIMBER)
    ridge=s.group("Ridge tiles",CLAY)
    exposed=3.751*np.hypot(1.,PITCH)
    count=ceil(exposed/.138)
    gauge=exposed/count
    for sign in (-1.,1.):
        normal=unit(Z+sign*Y*PITCH)
        down=unit(sign*Y-Z*PITCH)
        soffit=triple(np.linspace(a+.052,b-.047,44)[:,None],0.,0.)+apex
        layer=soffit[None]+down*np.linspace(.019,exposed-.063,49)[None,None,:,None]
        p=layer+np.array([.016,.001,-.018])[:,None,None,None]*normal
        sheet(deck,p,SMOKE*.61,sign<0.)
        pieces=[]
        for j in range(1,count+1):
            # A short second eaves course protects the open end of the
            # double lap. At the ridge, cut the top course back to the
            # near side of the apex. Every upper edge bears on its lath.
            lower=(j+1)*gauge if j<count else exposed-.011
            upper=max(.006,lower-(.302 if j<count else .161))
            fixing=upper+.023
            t=apex+down*fixing+normal*.0395
            rod(frame,t+X*(a+.035),t+X*(b-.036),.053,.048,OAK*.847,normal,.241)
            n=34
            edges=np.linspace(a,b,n+1) if j%2 else np.r_[a,a+(np.arange(n)+.5)*width/n,b]
            edges[1:-1]+=rng.uniform(-.008,.008,len(edges)-2)
            for l,r in zip(edges,edges[1:]):
                bottom=lower+rng.uniform(-.008,.009)
                reach=.5*(upper+bottom)
                wide=r-l
                height=.0695+.112*(reach-fixing)+rng.uniform(-.0016,.0019)
                p=apex+.5*(r+l)*X+reach*down+normal*height
                u=X*sign*.497*wide
                v=down*.5*(bottom-upper)+normal*.056*(bottom-upper)
                z=normal*rng.uniform(.0071,.0086)
                pieces.append((p,u,v,z))
        p=np.stack(pieces)[:,0]
        weather=noise(p[:,0]*.757,p[:,1]*.943,486)
        fired=mix([.312,.141,.066],[.147,.079,.052],rng.uniform(.027,.811,len(p)))
        fired=mix(fired,[.095,.092,.053],.453*ramp(weather,.179,.776))
        axes=np.stack((X,down),axis=-1)+np.outer(normal,[.191,.413])
        blocks(s,ceramic,pieces,fired,.0,True,axes)
        for x in (a+.059,b-.059):
            p=apex+X*x+normal*.021
            s.beam(frame,p,p+down*(exposed-.037),.097,.154,X,OAK,31)
    # Separate barrel-shaped ridge sections and supporting mortar.
    rod(deck,apex+a*X+.076*Z,apex+b*X+.076*Z,.221,.116,DUST,Y,.689)
    for x in np.linspace(a+.127,b-.127,24):
        d=np.array([-.149,-.143,-.122,-.081,.026,.106,.139,.147])[None,:,None]
        angle=np.linspace(-1.261,1.261,27)[None,None,:]
        radius=np.array([.164,.157,.133,.129])[:,None,None]-.047*d
        radius=radius+.0038*noise(d*18.,angle*3.,21)
        xyz=triple(x+d,radius*np.sin(angle),PEAK+.021+radius*np.cos(angle))
        dye=colour(RED,rng.uniform(.646,1.009)*(1.+.079*noise(d*11.,angle*4.,74)))
        sheet(ridge,xyz,dye)


def shelter(s):
    perimeter(s)
    timber_frame(s)
    windbreak(s)
    covering(s)
