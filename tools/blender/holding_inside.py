"""A working inventory for the West Row studies, September 1368.

All assignments to households are provisional. W1, W5 and the table,
hearth and leisure section of docs/history/people.md inform the choices.
Grain remains in its straw. Cooking heat and a cold hearth are time-of-day
choices. Fire is evaluated in the native integrator, never in these colours.
"""
import bpy
import numpy as np
from mathutils import Matrix
from aperture_craft import TAU, timber, colour, noise, ramp, cos, sin
import holding_yard_surface as surface
from holding_yard_surface import YardGroup as Group
from holding_craft_maps import FRUIT, GLAZE, EDGE, WOOL, LINEN, CLAY, CHAR, BLADE, HIDE
from holding_yard_forms import (UP, X, Y, OAK, IRON, RUST, RIND, PALE, STRAW,
                                stem, rod, wrap, lump, cut_pole)

WALNUT = np.array([.119, .056, .025])
WARM = np.array([.244, .123, .058])

# Local bed centre, floor, shape seed and source scale. The north house
# has a raked-out hearth during this part of the working day.
HEARTHS = [(-10.60,15.68,0.,71,.86),(-6.97,-4.18,-.50,45,.48),
           (-11.30,35.56,.65,61,0.)]


def group_at(name, p):
    """Use a local object origin for wearable and reusable small forms."""
    g = Group(name)
    def finish():
        obj = g.object()
        obj.location = p
    return g, finish


def turned(g, profile, tint, *, shift=(0.,0.,0.), sections=40, key=0, gloss=.018,
           rough=.69, soot=0., oval=1., wobble=.01, caps=True, stock=None):
    """Horizontal rings run foot to lip then back down the inner wall."""
    from aperture_board import half_section
    family = g.material if stock is None else stock
    profile = np.asarray(profile, float)
    if family==CLAY:
        profile = half_section(profile*1000,5.)*.001
    sections = max(sections,96 if family==CLAY else 72)
    r, z = profile.T[:, :, None]
    a = np.arange(sections)[None,:]*TAU/sections
    b = a+key*1.347
    rim = ramp(z, z.max()*.8, z.max())
    rr = r*(1.+wobble*(cos(b*3.+.6*z)+.52*sin(b*5.-2.*z)+.20*cos(9*b)))
    dz = wobble*.45*r*rim*sin(4.*b+.15)
    p = np.stack((rr*cos(a),oval*rr*sin(a),z+dz), axis=2)+np.asarray(shift)
    wear = noise(a*12,z*92,key+34)*.13+.091*cos(b*8.+z*4.8)+.071*sin(z*524.2)
    black = soot*ramp(z+.008*sin(2*b), z.max()*.71, z.max()*.11)
    g.grid(p,colour(tint,(1.+wear)*(1.-black)),gloss,rough+.08*black,
           around=True,caps=caps,material=family,cap_material=family)


class Tableware(Group):
    """Wrap the room's proven contact geometry with the correct physical finish."""

    def grid(self, xyz, *args, **kwargs):
        head = self.name.partition(' |')[0]
        family = {'Working board':surface.TIMBER, 'Bowl':surface.CARVED,
                  'Comparator':GLAZE, 'Crop':FRUIT, 'Linen':LINEN,
                  'Personal knife':EDGE}[head]
        cap = None
        if head=='Personal knife' and self.first:
            family, cap = surface.CARVED, surface.END
        if head=='Crop' and len(xyz[0])==6:
            family = BLADE
        if head in ('Bowl','Comparator'):
            cap = family
        if head=='Bowl':
            # The wood was turned with the grain crossing the vessel. Keep
            # the floor stripes on the same stock as the raised lip.
            p = xyz-xyz.mean(axis=(0,1))
            kwargs['uv'] = np.stack((p[...,1]+.36*p[...,2],p[...,0]),axis=-1)
            kwargs['blank'] = p
        return super().grid(xyz,*args,material=family,cap_material=cap,**kwargs)


def workbench(barriers):
    # The trestles and all the ware share a single transform. Retain the
    # individual translations found by the paired fruit contact checks.
    import aperture
    import aperture_board
    from grain_seating import OFFSETS, CROP
    before = {obj.name for obj in bpy.context.scene.objects}
    # Do not alter the separately versioned room or its reference meshes.
    a,b = aperture.Group,aperture_board.Group
    try:
        aperture.Group = aperture_board.Group = Tableware
        aperture_board.worktop(aperture.TOP, aperture.board())
    finally:
        aperture.Group,aperture_board.Group = a,b
    fruit = bpy.context.scene.objects[CROP].data
    xyz = np.empty((8,902,3),np.float32)
    if len(fruit.vertices) != xyz.shape[0]*xyz.shape[1]:
        raise ValueError('unexpected apple topology')
    fruit.vertices.foreach_get('co', xyz.ravel())
    for i, mm in OFFSETS.items():
        xyz[i] += np.asarray(mm)*.001
    fruit.vertices.foreach_set('co', xyz.ravel())
    fruit.update()
    place = Matrix.Translation((-15.57,13.34,0.)) @ Matrix.Rotation(np.pi,4,'Z')
    for obj in bpy.context.scene.objects:
        if obj.name not in before:
            obj.matrix_world = place @ obj.matrix_world
    barriers.append([-16.086,13.594,-14.156,14.365])


def stool(barriers, x, y, z, angle, size=1.):
    g, finish = group_at('Stool | bored seat and three splayed legs', (x,y,z))
    turned(g,np.array([(.135,.370),(.149,.378),(.155,.403),(.151,.409),(.138,.414)] )*size,
           OAK*1.19,key=22,sections=27,oval=.93,wobble=.023,gloss=.027,rough=.47)
    for i in range(3):
        t = angle+i*TAU/3.
        u = cos(t)*X + sin(t)*Y
        p = np.array([.182,.166,.187])[i]*u-.006*UP
        q = .096*u+.380*UP
        stem(g,np.array([p,p*.84+q*.16,p*.37+q*.63,q])*size,
             np.array([.022,.025,.030,.027])*size, OAK*(.76+.13*i),24,key=3*i)
        rod(g, (.096*u+.370*UP)*size,(.092*u+.415*UP)*size,.013*size,OAK*.65,18)
    finish()
    r = size*.18
    barriers.append([x-r,y-r,x+r,y+r])


def kist(barriers,x,y,z,angle,scale=1.):
    """Six-board chest with iron strap hinges and a separate hasp."""
    g = Group('Chest | rubbed lid, clenched strap ends and hasp')
    def plank(p,q,w,h,key):
        timber(g,p,q,w,h,key,udir=Y if p[0]!=q[0] else X,
               tint=OAK*(.85+.17*cos(key*2.1)),cuts=(36,11,7),segments=4,
               bevel=min(.004,min(w,h)*.18),wander=.0008,knot=key%3==0,weather=.17)
    for side in (-1,1):
        u = side*.501
        plank((u,-.251,.246),(u,.251,.246),.052,.508,7+side)
        v = side*.230
        plank((-.481,v,.279),(.481,v,.279),.044,.424,46+side)
        for end in (-1,1):
            for h in (.109,.259,.441):
                rod(g,[.479*end,v,h],[.479*end,side*.258,h],.007,IRON,sides=14,material=surface.METAL)
    plank((-.48,0.,.082),(.48,0.,.082),.426,.045,33)
    plank((-.543,0.,.519),(.543,0.,.519),.531,.044,39)
    g.material = surface.METAL
    for x0 in (-.361,.347):
        rod(g,[x0,.257,.132],[x0,.257,.515],.010,IRON,sides=6,oval=1.6,hint=X)
        rod(g,[x0,.265,.516],[x0,-.165,.544],.008,IRON,sides=6,oval=1.85,hint=X)
        for b in (.15,.024,-.147):
            lump(g,[x0,b,.545],.007,.006,.004,IRON*1.39,22,6)
    rod(g,[0.,.017,.545],[0.,-.266,.545],.007,RUST,hint=X,oval=2.7)
    rod(g,[0.,-.265,.545],[0.,-.265,.334],.007,RUST,hint=X,oval=2.6)
    stem(g,[[0.,-.249,.389],[0.,-.292,.387],[0.,-.299,.37],[0.,-.293,.355],[0.,-.249,.354]],
         .005,IRON,7,key=289)
    obj = g.object()
    obj.rotation_euler.z = angle
    obj.scale = (scale,)*3
    obj.location = x,y,z
    u,v = abs(cos(angle)),abs(sin(angle))
    w,h = scale*(.545*u+.272*v),scale*(.272*u+.545*v)
    barriers.append([x-w,y-h,x+w,y+h])


def hearth(barriers,x,y,z,key=71):
    rng = np.random.default_rng(key)
    g,finish = group_at('Hearth | ash rake, pot and blackened billets', (x,y,z))
    # Irregular shallow bed, flat chalk at two sides. Do not build
    # a modern decorative fire ring.
    a = np.arange(66)[None,:]*TAU/66
    f = np.linspace(.012,1.,25)[:,None]
    r = f*(.694+.05*sin(a*3.)+.04*cos(a*7+.4))
    l,m = r*cos(a),r*sin(a)
    cinders = noise(l*26,m*34,key)
    p = np.stack([l,.868*m,.029+.009*cinders+.006*sin(6.*l+5*m)-.049*f**5],axis=-1)
    tint = colour([.091,.080,.069], np.clip(.8+.71*cinders+.29*sin(18*l+2.*m),.14,1.7))
    g.grid(p,tint,.003,.91,around=True,uv=p[...,:2],material=CHAR)
    for i in range(12):
        t = (i%6)*.3-.66+np.pi*(i//6)
        lump(g,[.626*cos(t),.543*sin(t),.018],rng.uniform(.082,.130),.096,
             rng.uniform(.042,.084),rng.uniform(.51,1.25)*np.array([.201,.170,.141]),i,18,
             material=surface.STONE)
    g.material = CHAR
    for i in range(86):
        px,py = rng.uniform(-.45,.45,2)
        if px*px+py*py > .214 or (px+.17)**2+(py-.04)**2 < .034:
            continue
        w = .009+.028*rng.random()
        lump(g,[px,py,.026],w,w*.79,w*.56, rng.uniform(.55,1.46)*np.array([.043,.033,.026]),i,10)
    ash = np.array([.025,.022,.018])
    for k in range(4):
        u = k*.077
        rod(g,[.082+u,-.384,.070],[.038+.81*u,.047,.068],.044,ash*(.69+.27*k),sides=28,key=k,bow=.007,steps=18)
    pot = np.array([-.173,.061,.032])
    g.material = CLAY
    turned(g,[(.085,.000),(.111,.005),(.119,.027),(.139,.068),(.154,.139),(.156,.170),
              (.152,.188),(.141,.213),(.124,.234),(.122,.253),(.136,.266),(.14,.271),
              (.139,.276),(.137,.283),(.124,.286),(.117,.275),(.113,.255),
              (.115,.231),(.131,.206),(.142,.166),(.135,.090),(.098,.015)],
           [.159,.065,.033],key=7,sections=64,shift=pot,soot=.91,gloss=.032,rough=.47)
    for v in (-1.,1.):
        path = [[.14*v,-.037,.195],[.174*v,-.05,.233],[.185*v,-.031,.25],
                [.183*v,.027,.248],[.172*v,.044,.232],[.14*v,.036,.192]]
        from aperture_board import half_section
        curve = half_section(np.array(path)*1000,4.)*.001
        stem(g, curve+pot,.014,[.126,.043,.019],24,oval=1.27)
    finish()
    barriers.append([x-.708,y-.614,x+.708,y+.614])


def basket(barriers, x,y,z, size, key):
    g, finish = group_at('Basket | spiral weavers on uprights', (x,y,z))
    g.material = surface.WICKER
    # Odd upright count, successive coils alternate around the ribs.
    n = 19
    for j in range(n):
        t = TAU*j/n
        axis = X*cos(t)+Y*sin(t)
        path = [[0.,0.,.005],.118*axis+.006*UP,.143*axis+.098*UP,.178*axis+.235*UP]
        stem(g,np.array(path)*size,.0048*size,WARM*(.89+.18*sin(4*j)),6,key=j+3)
    for i in range(3):
        a = np.linspace(i*8., i*8.+8.,8*76+1)
        r = .118+.00255*a+.006*sin(np.pi*n*a)+.0019*sin(2.4*a)
        line = np.stack((r*cos(TAU*a),r*sin(TAU*a),.011+a*.0094+.00085*cos(a*10)),axis=-1)
        stem(g,line*size,.0048*size, PALE*(.55+.164*sin(key+i)),sides=10,hint=UP)
    wrap(g,UP*.230*size,UP,.180*size,.180*size,2,.0055*size,.011*size,WARM,key)
    turned(g,np.array([(.114,.004),(.125,.011),(.166,.205)])*size,[.077,.033,.013],key=key,sections=19,caps=False)
    turned(g,np.array([(.116,.003),(.117,.011)])*size,OAK,key=key,sections=22)
    finish()
    s = .185*size
    barriers.append([x-s,y-s,x+s,y+s])

def pallet(barriers, x, y, z, tint, key):
    g, finish = group_at('Rest | bound straw tick and folded worsted cover', (x,y,z))
    # The shafts of split willow support a low pack. The sagged middle
    # keeps the edge of the wool gathered without a perfectly flat top.
    rng = np.random.default_rng(key)
    for yp in (-.405,.405):
        stem(g,[[u, yp+.011*sin(3.2*u),.063] for u in np.linspace(-1.02,1.02,11)],
             .067,WALNUT,sides=10,key=key)
    for i,xp in enumerate(np.linspace(-.95,.95,15)):
        rod(g,[xp,-.463,.121],[xp+.013,.462,.128],.018,PALE*.59,6,oval=1.63,key=i)
    t = np.linspace(0.,TAU,60,endpoint=False)[None,:]
    u = np.linspace(-1.,1.,76)[:,None]
    s = .51+.49*ramp(abs(u),1.,.9)
    a = np.sign(cos(t))*np.abs(cos(t))**.69
    b = np.sign(sin(t))*np.abs(sin(t))**.68
    q = noise(u*18.,t*4.,key)*.009
    pos = np.stack((.972*u+q, .466*a*s+q, .226+.084*b*s+q),axis=2)
    g.grid(pos,colour([.288,.2,.116],1.+.122*noise(t*25,u*78,key+11)),.006,.88,
           around=True,caps=True,material=LINEN,cap_material=LINEN)
    # Folded blanket with a narrow pair of woven stripes. The roll turns
    # down over both long edges with alternating pressure from the cords.
    fabric = {42:27,12:28,54:WOOL}[key]
    # Preserve the same warp across changes of weft at the two ends.
    bands = ((.057,.012,[.166,.032,.014]),(.086,.006,[.085,.047,.022]),
             (.940,.013,[.199,.041,.025]),(.917,.005,[.104,.059,.03])) if fabric==27 else ()
    bounds = sorted([0.,1.,*(a for c,r,_ in bands for a in (c-r,c+r))])
    runs = [np.linspace(a,b,max(3,int(np.ceil((b-a)*260))+1))[:-1]
            for a,b in zip(bounds,bounds[1:])]
    f,v = np.meshgrid(np.concatenate([*runs,[1.]]),np.linspace(-1.,1.,131))
    xx = -.531+1.395*f+.021*sin(4.*v+key)+.012*cos(13*v+1.)
    yy = .479*np.clip(v*1.19,-1.,1.)+.033*ramp(abs(v),.81,1.)*v
    pleat = .021*sin(24.*f+5.6*v)+.009*cos(47*f+5*v+key)+.0036*sin(101*f-6*v)
    drop = ramp(abs(v),.765,1.)
    zz = .356+pleat-.24*drop+.011*cos(7.*v+2.*f)+.024*ramp(f,.15,0.)
    rgb = colour(tint,1.+.088*noise(f*67,v*50,key)+pleat*3.)
    blanket = np.stack([xx,yy,zz],axis=2)
    uv = surface.chart(blanket,False)[:,::-1].reshape((*f.shape,2))
    start = 0
    for run in runs:
        col = slice(start,start+len(run)+1)
        mid = .5*(run[0]+f[0,start+len(run)])
        dye = next((t for c,r,t in bands if abs(c-mid)<r),None)
        tint_run = rgb[:,col] if dye is None else rgb[:,col]*(np.array(dye)/tint)
        g.grid(blanket[:,col],tint_run,.012,.875,material=fabric if dye is None else 31,
               uv=uv[:,col])
        start += len(run)
    # Folded sack at the head. Radius contracts under the knotted ends.
    u = np.linspace(-1.,1.,27)[:,None]
    k = .245+.755*ramp(abs(u),1.,.64)
    a,b = np.cos(t), np.sin(t)
    q = noise(u*6.,t*4.,key)*.0065
    p = np.stack((-.761-.147*a*k+q,.406*u+q,.374+.109*b*k+q),axis=2)
    g.grid(p,colour([.36,.29,.205],1.+.087*noise(t*25,u*29,key+3)),.009,.94,
           around=True,caps=True,material=LINEN,cap_material=LINEN)
    g.material = surface.STRAW
    # Loose bindings pick up the light against the upright.
    for i in range(42):
        p = [rng.uniform(-.9,.9),rng.choice([-1,1])*.455,rng.uniform(.124,.204)]
        rod(g,p,np.asarray(p)+[rng.uniform(-.162,.143),np.sign(p[1])*.072,-.045],
            .0018,STRAW*rng.uniform(.64,.97),4)
    finish()
    barriers.append([x-1.036,y-.522,x+1.036,y+.522])


def store(barriers,x,y,z,size,key):
    """Individual splayed staves, flexible wood bands and a separate lid."""
    g,finish = group_at('Store | tapered staves and split-wood bindings', (x,y,z))
    for j in range(16):
        a = j*TAU/16 + np.linspace(-.192,.192,12)[None,:]
        c = np.array([.225,.232,.249,.254,.25,.226,.218,.218,.193,.212,.232,.220,.197,.197])[:,None]
        h = np.array([0.,.057,.198,.337,.465,.639,.681,.683,.683,.606,.332,.152,.027,.002])[:,None]
        c *= size
        h *= size
        r = c+.0011*sin(a*4.+j*.013+h*4.)
        p = np.stack([r*cos(a),r*sin(a),h+.002*sin(a+key+j)],axis=2)
        g.grid(p,colour(OAK,(.97+.136*sin(a*106.+h*4.)+.17*cos(j*1.38+key))),.014,.69)
    for j, (h,r) in enumerate(((.053,.235),(.112,.242),(.543,.246),(.619,.234))):
        wrap(g,UP*h*size,UP,r*size,r*size,2.02,.009*size,.02*size,WALNUT,key+7*j,
             material=surface.WICKER)
    turned(g,np.array([(.193,.632),(.203,.644),(.202,.657)])*size,PALE*.68,key=key,sections=30)
    finish()
    s = .267*size
    barriers.append([x-s,y-s,x+s,y+s])


def barn(barriers,z):
    from holding_yard_work import bundle
    rng = np.random.default_rng(1382)
    g = Group('Under cover | grain kept in the straw',surface.STRAW)
    for j,(x,y) in enumerate(((-17.46,3.03),(-6.36,5.13))):
        for k in range(4):
            dx = x+k*.382
            bundle(g,np.array([dx,y+.103*sin(k*5),z+.015]),
                   np.array([dx+.067*cos(k),y+.105,z+1.27+.074*sin(k*2)]),k+j*11,rng)
        barriers.append([x-.20,y-.30,x+1.36,y+.36])
    g.object()
    # Flail on a low drying rail, with a short hide link and spare handles.
    g = Group('Threshing | handstaff, swivel thong, swingle and rail')
    for x in (-9.16,-6.43):
        cut_pole(g,[x,2.68,z-.033],[x,2.72,z+.884],.055,int(-x*45))
    timber(g,[-9.46,2.76,z+.738],[-6.16,2.76,z+.738],.089,.081,192,tint=RIND)
    rod(g,[-8.93,3.04,z+.01],[-8.57,2.67,z+1.45],.017,PALE*.76,sides=12,end=.022,steps=10)
    rod(g,[-8.51,2.84,z+1.355],[-8.35,2.91,z+.665],.031,WARM,sides=9)
    stem(g,[[-8.57,2.67,z+1.405],[-8.52,2.75,z+1.466],[-8.51,2.83,z+1.32]],
         .009,RIND,sides=14,material=HIDE)
    for i in range(5):
        x = -7.32+i*.133
        rod(g,[x,3.+.081*sin(i),z-.004],[x+.077*sin(i*2.1),2.68,z+1.53+.24*cos(i*1.5)],
            .016,PALE*(.35+.12*i),sides=7,steps=7,bow=[.021,.005,.001])
    g.object()
    barriers.append([-9.47,2.56,-6.12,3.12])
    basket(barriers,-15.11,5.39,z,1.79,24)
    store(barriers,-18.24,5.44,z,1.27,81)
    store(barriers,-17.48,5.42,z,.98,56)


def make(ground):
    from holding_hooks import make as wall_pegs
    barriers = []
    workbench(barriers)
    stool(barriers,-14.81,14.84,0.,.31)
    stool(barriers,-11.69,14.14,0.,1.11,.91)
    for x,y,z,key,_ in HEARTHS:
        hearth(barriers,x,y,z,key)
    kist(barriers,-10.81,17.25,0.,.014)
    pallet(barriers,-15.31,16.86,0.,[.283,.215,.140],42)
    basket(barriers,-8.26,13.86,0.,1.20,35)
    basket(barriers,-11.65,16.97,0.,.86,45)
    store(barriers,-5.45,16.97,0.,1.,15)
    store(barriers,-6.06,17.14,0.,.83,56)
    barriers.extend(wall_pegs())
    barn(barriers, ground.barn_z)
    # Each neighbouring interior has a different arrangement and clear
    # entrance. Keep a folding stool and chest together on the dry side.
    kist(barriers,-15.36,-6.06,-.50,np.pi-.035,.92)
    stool(barriers,-8.06,-5.14,-.50,.61)
    pallet(barriers,-15.23,-3.31,-.50,[.159,.112,.061],12)
    store(barriers,-5.34,-5.8,-.50,.75,92)
    stool(barriers,-10.25,34.47,.65,1.32,.93)
    basket(barriers,-14.62,34.35,.65,1.21,89)
    pallet(barriers,-15.24,36.93,.65,[.072,.120,.125],54)
    kist(barriers,-5.17,36.38,.65,np.pi/2,.88)
    return barriers
