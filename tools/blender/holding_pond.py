"""Capped water reach in the south dale. World metres, z up.

An interpretation of the raised dam phase. Use the same datum as the
bed and marginal plants. Colour comes from the real bed, attenuation
and reflected surroundings, without a reflected image in the maps.
"""
import numpy as np

from holding_routes import WATER, water_polygon, _shore_distance

NAME = "Pond | water over the southern bed"
SIZE = 512
PERIOD = 2.14
# Assumed bulk loss per metre for a pool with suspended material.
LOSS = np.array([1.17, .71, 1.03])
IOR = 1.333


def surface():
    border = water_polygon()
    half = len(border)//2
    p, q = border[:half], border[:half-1:-1]
    north = p[:,1]
    # Retain the survey stations and refine all long intervals.
    y = np.concatenate([np.linspace(a,b,int(np.ceil((a-b)/.105)),endpoint=False)
                        for a,b in zip(north,north[1:])]+[north[-1:]])
    west, east = [np.interp(y,north[::-1],side[::-1,0]) for side in (p,q)]
    w = int(np.ceil(np.max(east-west)/.104))+1
    x = west[:,None]+np.linspace(0.,1.,w)[None,:]*(east-west)[:,None]
    y = np.broadcast_to(y[:,None],x.shape)
    # A low, irregular swell, reduced in shallow water. Smaller moving
    # capillary and gravity waves travel over this surface in the shader.
    edge = np.clip(-_shore_distance(x,y)/1.65,0.,1.)
    z = WATER + edge*edge*(3.-2.*edge)*(
        .0035*np.sin(5.48*x+1.415*y+.75*np.cos(1.53*y))+
        .0019*np.cos(2.79*x-4.386*y+.91*np.sin(.75*x))+
        .0016*np.sin(8.824*x+5.896*y+.592*np.cos(1.261*y))+
        .0012*np.sin(6.214*x-1.137*y+.623*np.cos(.754*x)))
    xyz = np.stack((x,y,z),axis=2).reshape(-1,3).astype('f')
    i = np.arange(x.size,dtype='i4').reshape(x.shape)[:-1,:-1].ravel()
    faces = np.column_stack((i,i+w,i+w+1,i,i+w+1,i+1)).reshape(-1,3)
    a,b,c = xyz[faces].transpose(1,0,2)
    if (np.cross(b-a,c-a)[:,2]<=0.).any():
        raise ValueError('water winding')
    return xyz, faces


def shoal(ground):
    # Walking remains possible in shallow water. Stop before the player
    # would need wading or swimming motion. Use the rendered bed heights.
    y = np.arange(-323.25,-289.,.24)
    x = np.arange(-65.,-30.,.105)
    xx, yy = np.meshgrid(x,y)
    deep = ground.height(xx,yy)<WATER-.265
    boxes = []
    for along,mask in zip(y,deep):
        ext = np.flatnonzero(np.diff(np.r_[False,mask,False]))
        for i,j in ext.reshape(-1,2):
            boxes.append([float(x[i]-.055),float(along-.123),
                          float(x[j-1]+.055),float(along+.123)])
    return boxes


def make(ground):
    from aperture_craft import Group
    xyz, faces = surface()
    boundary = np.r_[xyz[:len(xyz[xyz[:,1]==xyz[0,1]])],xyz[xyz[:,1]==xyz[-1,1]]]
    # Verify burial along both banks as well as the upstream and dam caps.
    ext = np.flatnonzero(np.diff(xyz[:,1])!=0.)
    boundary = np.vstack((boundary,xyz[ext],xyz[ext+1]))
    cover = ground.height(*boundary[:,:2].T)-boundary[:,2]
    if cover.min()<=.003:
        raise ValueError('exposed edge, water level or bank not compatible')
    group = Group(NAME)
    group.points.append(xyz)
    group.colours.append(np.zeros((len(xyz),5),'f'))
    group.faces.append(faces)
    group.first=len(xyz)
    group.object()
    print('POND', len(faces),'triangles, edge cover',round(float(cover.min()),4),flush=True)
    return shoal(ground)


def ripples():
    """Three seamless travelling slope fields. Each texel stores XYZ data."""
    a = (np.arange(SIZE,dtype='f')+.5)/SIZE
    x, y = np.meshgrid(a,a)
    rng = np.random.default_rng(13680916)
    result = np.empty((3,SIZE,SIZE,4),'u1')
    for plane,(scale,spread,angle,slope) in enumerate(((7,5,.32,.022),
                                                       (16,9,-.17,.016),
                                                       (42,23,.67,.011))):
        dx,dy,z = [np.zeros_like(x) for _ in range(3)]
        for j in range(19):
            theta = rng.normal(angle,.42)
            count = max(3,rng.normal(scale,spread*.48))
            k = np.rint(count*np.array([np.cos(theta),np.sin(theta)]))
            p = 2.*np.pi*(k[0]*x+k[1]*y)+rng.uniform(-np.pi,np.pi)
            height = rng.uniform(.68,1.28)/np.linalg.norm(k)
            v = height*np.cos(p)
            dx-=k[0]*v
            dy-=k[1]*v
            z+=height*np.sin(p)
        factor = slope/np.sqrt(np.mean(dx*dx+dy*dy))
        for channel,values in enumerate((dx*factor/.125,dy*factor/.125,z/(4.*z.std()))):
            result[plane,:,:,channel] = np.rint(np.clip(.5+.5*values,0.,1.)*255.)
        result[plane,:,:,3] = 255
    return result


def assign(v,materials,out):
    import struct
    from hashlib import sha256
    planes=ripples()
    out.write(bytes((-out.tell())%64))
    address=out.tell()//4
    if address!=int(np.float32(address)):
        raise ValueError('pond map alignment')
    out.write(struct.pack('<II',SIZE,SIZE))
    out.write(planes)
    materials['ripples']=dict(address=address,metres=(PERIOD,PERIOD))
    v[:,3]=0.
    v[:,7]=0.
    v[:,8:11]=LOSS
    v[:,12:14]=(v[:,:2]-[-58.,-301.])/PERIOD
    v[:,14]=address
    v[:,15]=IOR
    print('WATER slopes',sha256(planes).hexdigest(),flush=True)
