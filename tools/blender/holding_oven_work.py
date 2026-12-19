"""Serving board, ready dough, fuel and removable tools for the oven trial."""
from math import pi
import numpy as np

from holding_oven_parts import (X,Y,Z,OAK,SMOKE,PEGS,IRON,BURN,FLAX,RED,
                                TIMBER,METAL,CORD,BARK,CLAY,LINEN,
                                rod,stick,cord,octants,triple,ramp,mix,colour,noise,sheet)

DOUGH=32


def oven_tools(s):
    g=s.group("Peel and rake",TIMBER)
    rack=s.group("Tool rests",TIMBER)
    iron=s.group("Rake edge",METAL)
    # Both shafts rest on arms. The rake lies below the peel towards the
    # inner wall so a hand can take the peel before putting loaves in.
    for x in (-.981,1.024):
        q=X*x-2.924*Y
        s.beam(rack,q-.025*Z,q+1.217*Z,.119,.133,X,SMOKE,14)
        s.beam(rack,q-.284*Y+.412*Z,q+.408*Y+.412*Z,.104,.109,X,OAK,8)
        s.block(q-.111*Y,q+.349*Y,.111)
        for z in (.724,1.131):
            rod(rack,q-.094*Y+z*Z,q+.303*Y+z*Z,.078,.074,OAK,X)
            stick(rack,q+.251*Y+z*Z,q+.251*Y+(z+.087)*Z,.0184,PEGS,sides=12)
            stick(rack,q-.088*X+z*Z,q+.088*X+z*Z,.013,PEGS,sides=12)
    # One piece of stock from the blistered heel of the blade to a
    # slender handhold. The upper face stays nearly flat.
    shape=octants(.273)
    sequence=[(-1.774,.021,.019),(-1.762,.024,.022),(-1.695,.023,.022),
              (-1.581,.021,.018),(-1.31,.017,.016),(-.945,.019,.017),
              (-.236,.018,.016),(.437,.019,.017),(.873,.018,.016),
              (1.044,.022,.017),(1.201,.021,.016),(1.257,.033,.014),
              (1.391,.105,.012),(1.423,.123,.012),(1.588,.126,.009),
              (1.773,.122,.007),(1.929,.118,.006),(1.989,.107,.004),(1.999,.098,.003)]
    x,w,h=np.array(sequence).T[:,:,None]
    y=w*shape[None,:,0]
    tip=ramp(x,1.103,1.496)
    z=1.199-h+h*shape[None,:,1]-.003*tip*(1.-abs(shape[None,:,0]))
    p=triple(x,-2.817+y,z)
    burn=ramp(x+.049*np.cos(y*92.),1.392,1.996)*(1.-.511*ramp(z,1.186,1.198))
    tint=mix([.266,.163,.076],BURN,.823*burn)
    g.grid(p,tint,.023,.69,around=True,caps=True)
    p=Z*.778-Y*2.836
    stick(g,p-X*1.646,p+X*1.461,.0174,SMOKE,end=.0221,sides=18)
    rod(iron,p+X*1.34,p+X*1.549,.043,.046,IRON,Z,.362,.224,.391)
    rod(iron,p+X*1.546-Y*.183,p+X*1.546+Y*.183,.023,.112,IRON,X,.181,.151,.51)
    for d in (-.097,.097):
        stick(iron,p+X*1.528+Y*d,p+X*1.563+Y*d,.0106,IRON*1.58,sides=14)
    # Keep the two long arms within a single conservative collision envelope.
    s.block((-1.763,-3.105),(2.011,-2.594))


def stopper(s):
    """An experimental removable clay stop leaning against the southern base."""
    g=s.group("Mouth stop",CLAY)
    iron=s.group("Stop staple",METAL)
    x=np.linspace(-.996,.996,92)[None,:,None]
    t=np.linspace(.0,1.,37)[None,None,:]
    z=-.003+.611*np.sqrt(1.-x*x)*t
    depth=np.array([-.053,-.047,.034,.047])[:,None,None]
    y=-1.928+.661*z+depth+.009*noise(x*5.,z*9.,7)
    p=triple(.549+.674*x,y,z)
    black=ramp(z+.069*noise(x*8.,z*11.,8),.38,.078)
    tint=mix(RED,[.072,.046,.027],np.clip(.531+depth*8.3+.431*black,0.,1.))
    sheet(g,p,tint,False)
    t=np.linspace(0.,pi,29)
    handle=triple(.546+.149*np.cos(t),-1.833-.111*np.sin(t),.284+.019*np.sin(t))
    cord(iron,handle,.017,IRON,15,Z,.19,.442)
    for side in (-1.,1.):
        p=np.array([.546+.149*side,-1.965,.284])
        stick(iron,p+.092*Y,p+.234*Y,.014,IRON,sides=16)
    s.block((-.124,-2.046),(1.226,-1.519))


def tray(s):
    g=s.group("Bench and tray",TIMBER)
    pins=s.group("Bench wedges",TIMBER)
    # Cleats under a broad working top. The little board lifts out whole.
    for x in (-2.374,-.879):
        for y in (2.296,2.908):
            a=X*x+Y*y
            s.beam(g,a-Z*.026,a+Z*.893,.112,.125,X,SMOKE,16)
            stick(pins,a-X*.082+Z*.782,a+X*.081+Z*.782,.0121,PEGS,sides=13)
        s.beam(g,x*X+Y*2.149+Z*.831,x*X+Y*3.034+Z*.831,.127,.132,X,OAK,11)
        rod(g,x*X+Y*2.209+Z*.267,x*X+Y*2.965+Z*.267,.081,.096,OAK,X)
    s.beam(g,-2.469*X+Y*2.581+Z*.316,-.758*X+Y*2.581+Z*.316,.106,.122,Y,SMOKE)
    for i in range(4):
        p=Y*(2.241+i*.23)+Z*.933
        s.beam(g,p-X*2.578,p-X*.698,.229,.089,Y,OAK*1.116,21)
        for x in (-2.374,-.879):
            stick(pins,p+X*x-Z*.023,p+X*x+Z*.05,.0116,PEGS,sides=12)
    s.block((-2.588,2.126),(-.687,3.049))
    for sign in (-1,1):
        p=-1.891*X+(2.508+.091*sign)*Y+.998*Z
        rod(g,p-.473*X,p+.473*X,.181,.042,PEGS,Y,.411)
    for x in (-2.323,-1.458):
        p=x*X+Y*2.508+Z*1.03
        rod(g,p-.183*Y,p+.183*Y,.057,.031,OAK,X,.43)
        for side in (-1,1):
            stick(pins,p+side*.117*Y-.029*Z,p+side*.117*Y+.019*Z,.0073,PEGS,sides=13)
    for i,x in enumerate((-2.157,-1.887,-1.619)):
        dough(s,X*x+Y*(2.509+.015*np.sin(6.*x))+1.017*Z,.107+.006*np.cos(i*2.),i)
    textile(s)


def dough(s,p,r,seed):
    """Hand-shaped rounds waiting for the oven, with a floured lower margin."""
    g=s.group("Waiting dough",DOUGH)
    rng=s.rng
    m,n=29,59
    # From a gently flattened base to a shallow, slightly uneven crown.
    theta=np.linspace(-.951,pi*.5-.027,m)[:,None]
    phi=np.arange(n)[None,:]*(2.*pi/n)
    radius=r*np.cos(theta)**.87
    a=radius*np.cos(phi)
    b=.918*radius*np.sin(phi)
    skin=noise(a*94.,b*94.,seed+171)
    palm=noise(a*15.,b*15.,seed+417)
    surface=1.+.027*palm+.008*skin+.043*np.sin(3.*phi+seed)
    z=.039*(np.sin(theta)+.824)+.0037*palm+.0017*skin
    z*=r/.109
    cloud=ramp(z-.006*palm,.027,.003)
    tint=mix([.421,.306,.181],[.528,.443,.296],.776*cloud)
    tint=colour(tint,rng.uniform(.92,1.071)*(1.+.062*skin+.106*palm))
    # Polar chart with monotonically diminishing radius over the shoulder.
    measure=r*(pi*.5-theta)
    uv=np.stack((measure*np.cos(phi),measure*np.sin(phi)),axis=-1)
    g.grid(p+triple(a*surface,b*surface,z),tint,.021,.719,around=True,caps=True,uv=uv)


def textile(s):
    """A creased linen cover drawn back and draped down the counter edge."""
    g=s.group("Drawn linen",LINEN)
    u=np.linspace(-1.,1.,61)[None,:,None]
    t=np.linspace(-.279,.458,89)[None,None,:]
    depth=np.array([0.,.0011,.0037])[:,None,None]
    sway=.011*np.sin(8.*t+1.11*u)+.005*np.cos(u*6.1)
    x=-1.062+.255*u+sway
    bend=np.clip((t+.075)/.075,0.,1.)*pi*.5
    fold=.011*np.cos(u*13.276+t*5.)+.008*np.sin(u*25.82+.61*t)+.004*np.cos(u*44.)
    radius=.047+np.maximum(.002,.014+fold)-depth
    y=2.126-np.cos(bend)*radius+np.maximum(t,0.)
    z=.931+np.sin(bend)*radius+np.minimum(t+.075,0.)
    z+=ramp(t,-.087,-.241)*(.013*u+.007*np.cos(13.*u))
    p=triple(x,y,z)
    stripe=ramp(abs(abs(u)-.861),.044,.022)
    dye=mix(FLAX,[.201,.136,.071],.777*stripe)
    sheet(g,p,colour(dye,1.+.123*noise(17.*u,t*31.,617)),False,.031,.813,
          np.stack((X,.937*Y+.914*Z),axis=-1))


def fuel(s):
    """Split and unsplit billets, held away from the oven mouth."""
    wood=s.group("Fuel rack",TIMBER)
    bark=s.group("Dry billets",BARK)
    lash=s.group("Firewood cords",CORD)
    rng=s.rng
    for x in (-2.474,-1.567):
        p=x*X-Y*2.418
        s.beam(wood,p-Y*.518+.071*Z,p+Y*.518+.071*Z,.142,.142,X,SMOKE,7)
        for sign in (-1,1):
            v=p+Y*.466*sign
            stick(wood,v-Z*.042,v+Z*.591,.044,SMOKE,sides=16)
    for y,z in ((-2.608,.312),(-2.231,.312),(-2.423,.619)):
        p=X*(-1.93+rng.uniform(-.046,.062))+Y*y+Z*z
        for r,n,offset in ((.0,1,.0),(.048,7,.037),(.099,13,.122),(.151,19,.337)):
            for j in range(n):
                angle=2*pi*j/n+offset
                q=p+r*(Y*np.cos(angle)+Z*np.sin(angle))
                length=rng.uniform(1.129,1.314)
                run=np.linspace(-.5,.5,12)[:,None,None]
                a=np.arange(11)[None,:,None]*(2.*pi/11.)
                radius=rng.uniform(.0241,.0294)*rng.uniform(.813,1.086,(1,11,1))
                radius=radius*(1.-.13*run+.051*np.sin(18.*run))
                base=q+X*length*run+Y*.007*np.sin(run*4.+angle)
                points=base+radius*(Y*np.cos(a)+Z*np.sin(a))
                tint=colour(OAK,rng.uniform(.312,1.046)*(1.+.141*np.cos(a[...,0]*4.)))
                bark.grid(points,tint,.013,.831,around=True,caps=True)
        for x in (-.353,.296):
            a=np.linspace(.026,2.*pi+.067,66)
            for shift in (-.008,.008):
                path=p+(x+shift)*X+.177*triple(0.,np.cos(a),np.sin(a))
                cord(lash,path,.0072,FLAX*.526,9,X,.012,.837)
    s.block((-2.641,-2.967),(-1.208,-1.892))


def work(s):
    oven_tools(s)
    stopper(s)
    tray(s)
    fuel(s)
