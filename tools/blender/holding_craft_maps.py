"""Surface recipes for the West Row tools, household equipment and plants.

U crosses a shaft and V follows its length. On cut ends both axes are in
the plane of the cut. Textiles use yarn spacing, not a screen-space weave.
Arrays are periodic, heights in metres, colour factors in linear light.
"""
import numpy as np

from holding_build_maps import Field, encode, quantize, smooth
from holding_textile import textile
import holding_work_maps as work
import holding_rick_straw as rick
import holding_bank_detail as bank
from holding_wood import CARVED, CARVED_SPEC, hardwood

PHI = 2*np.pi
CLAY, GLAZE, WOOL, LINEN, EDGE, FRUIT, CHAR, BLADE, HIDE = range(11, 20)
FADED_WOOL = 33
# Numbers 1–10 are the cross-module codes in holding_yard_surface.
FAMILY = {1:'timber', 2:'bark', 3:'endgrain', 4:'osier', 5:'iron', 6:'cord',
          7:'straw', 8:'earth', 9:'veins', 10:'chalk', CLAY:'clay', GLAZE:'glaze',
          WOOL:'wool', LINEN:'linen', EDGE:'edge', FRUIT:'fruit', CHAR:'char',
          BLADE:'blade', HIDE:'hide', 20:'pea', 21:'rosette', 22:'stubble',
          27:'striped',28:'tabby',31:'extended', FADED_WOOL:'faded_wool', CARVED:'carved'}
# Texel counts, physical repeat, generator seed and albedo retention.
SPEC = {
    'bark':     (512,768, .348,.685, 431, .91),
    'endgrain': (512,512, .406,.406, 183, .98),
    'carved':   CARVED_SPEC,
    'osier':    (320,768, .118,.546, 719, .97),
    'cord':     (256,512, .046,.092, 573, .96),
    'earth':    (512,512, .572,.572,  76, .93),
    'veins':    (768,768, .54,.54, 147, .96),
    'pea':      (256,512, .101,.144, 819, .96),
    'rosette':  (256,512, .078,.174, 111, .96),
    'clay':     (512,512, .249,.249, 197, .96),
    'glaze':    (512,512, .224,.224, 267, .99),
    'wool':     (512,512, .080,.080, 956, .96),
    'faded_wool':(512,512,.080,.080, 956, .96),
    'striped':  (512,512, .080,.080, 264, .96),
    'extended': (512,1024,.080,.080, 871, .96),
    'tabby':    (512,512, .080,.080, 608, .97),
    'linen':    (512,512, .050,.050, 947, .99),
    'edge':     (256,512, .043,.091, 647, .99),
    'fruit':    (384,384, .101,.101, 153, .98),
    'char':     (384,384, .235,.235, 991, .96),
    'blade':    (128,512, .024,.139, 644, .94),
    'hide':     (256,256, .078,.078, 873, .97),
    'stubble':  (768,768, .292,.292, 784, .94),
}


def bark(f):
    bow = .027*f(6,4)+.007*f(21,12)+.002*f(81,52)
    plate = f(27,9,bow)
    ridge = f(69,23,bow)
    scale = f(129,69,bow)
    grit = f(362,359)
    furrow = smooth((.235-abs(plate+ridge*.14))*5.8)
    growth = smooth((f(8,13)+.29*scale+.18*grit-.43)*3.)
    z = .0026*abs(plate)+.0012*ridge+.00056*scale+.00033*grit-.0038*furrow+.0006*growth
    gain = 1.+.19*plate+.24*ridge+.16*scale+.15*grit-.48*furrow+.49*growth
    return z,gain,.1*scale-.22*growth,.892+.07*furrow+.06*grit


def endgrain(f):
    # Tangential growth is eccentric. Saw / axe marks cross the rings.
    p = f(15,14)
    # Offset the pith. A board seldom contains a complete centred section.
    a,b = f.u-.041,f.v+.066
    x,y = np.sin(PHI*a)/PHI,np.sin(PHI*b)/PHI
    r = np.hypot(.97*np.sin(np.pi*a),1.08*np.sin(np.pi*b))/np.pi
    phase = r*106.+.34*f(7,6)+.087*p
    late = (.5+.5*np.cos(PHI*phase))**3
    cut = f(14,164,.005*p,.005*p)
    pore = smooth((-f(376)-.61)*3.4)
    check = smooth((.0047-abs(x*.43-y+.004*p))*227.)*smooth((.26-r)*14.)*smooth(x*9.)
    check += smooth((.0036-abs(x-y*.14+.003*p))*260.)*smooth((r-.12)*16.)*smooth(-y*11.)
    z = -.00019*late+.00027*cut-.00037*pore-.0013*check+.00021*p
    return z,1.1+.094*p-.32*late+.18*cut-.33*pore-.57*check,.09*p+.04*late,.802+.069*cut+.11*pore


def osier(f):
    """Fine bark on the younger shoots, in the fibre frame of each rod."""
    drift = .018*f(7, 5)+.005*f(29, 19)
    cambium = f(21, 8, drift)
    grain = f(83, 17, drift)
    crease = f(125, 39, drift)
    skin = f(237, 427)
    # Light, short pores run across the fibre. The lip is slightly
    # proud of the darker core. Leave uninterrupted skin between groups.
    lenticel = f(17, 244, drift, .002*f(9, 49))
    pore = smooth((lenticel+.19*skin-.653)*5.)
    lip = smooth((lenticel+.13*skin-.418)*5.)-pore
    rub = smooth((.77*cambium+.42*grain+.33*crease+.23*skin-.487)*3.7)
    split = smooth((.136-abs(grain+.22*crease))*9.)*smooth((-cambium-.33)*3.)
    z = (.00023*cambium+.000128*grain+.000085*crease+.000066*skin
         +.00029*lip-.000148*pore-.00033*rub-.00038*split)
    gain = (1.+.197*cambium+.161*grain+.132*crease+.109*skin
            +.57*lip-.47*pore+.491*rub-.365*split)
    warmth = .139*grain+.091*rub-.221*lip-.099*skin
    return z, gain, warmth, .763+.073*crease+.13*pore-.148*rub


def stubble(f):
    """Broken, hollow culms packed against each other at the cut butt."""
    n=72
    warp = f(13,15)
    u,v = f.u*n+.64*warp, f.v*n+.53*f(13)
    i,j = np.floor(u).astype('i'),np.floor(v).astype('i')
    x,y = u-i, v-j
    centre = np.full((f.h,f.w),4.,'f')
    field = f.rng.uniform(-1.,1.,(n,n,4)).astype('f')
    shade = np.zeros_like(centre)
    for row in (-1,0,1):
        for col in (-1,0,1):
            a,b,k,l = field[(j+row)%n,(i+col)%n].transpose(2,0,1)
            dx = x-col-.5-.27*a-.18*np.where((j+row)%2,1.,-1.)
            dy = y-row-.5-.29*b
            d = np.hypot(dx+.33*l*dy,dy*(1.+.26*b))/(.49+.109*k)
            shade = np.where(d<centre,l,shade)
            np.minimum(centre,d,out=centre)
    rind = smooth((.354-abs(centre-.765))*6.39)
    shell = smooth((1.2-centre)*5.4)
    grit = f(589)
    # The wall of each stalk is thin. Keep the depth of an open pith
    # separate from that of its projecting rim. Pressed ends within one
    # handful fray and weather together, even at coarser sampling scales.
    group = f(16, 8, .021*warp)+.61*f(45, 12, .012*warp)
    z = .00031*shell+.00034*rind+.00044*shade+.000085*grit+.00065*group
    gain = .697+.123*shell+.453*rind+.182*shade+.15*warp+.056*grit+.261*group
    return z,gain,.15*shade-.049*rind+.068*group,.91-.098*rind+.047*grit-.028*group


def cord(f):
    u,v = f.u+.005*f(8,21), f.v+.003*f(19,9)
    twist = .5+.5*np.sin(PHI*(12*u+9*v))
    yarn = np.cos(PHI*(63*u-41*v))
    nap = f(202,361)
    z = .00059*twist**.44+.000076*yarn+.000062*nap
    return z,.68+.41*twist**.48+.116*yarn+.21*nap,.072*nap,.884+.089*nap


def earth(f):
    crumb = f(27)
    dry = f(9)
    grit = f(136)
    sand = f(362)
    chalk = f.cuts(1436,1.89,1.7)
    straw = f.cuts(208,.77,7.43)
    z = .005*crumb+.0026*grit+.00066*sand+.0029*chalk+.0016*straw
    gain = .96+.23*dry+.21*crumb+.25*grit+.172*sand+.7*chalk+.5*straw
    return z,gain,.1*dry-.168*chalk+.33*straw,.88+.094*dry+.054*grit


def veins(f,kind):
    # The centre rib is on U=0. V follows each leaf from base to tip.
    width,length = SPEC[kind][2:4]
    u = abs(np.sin(np.pi*f.u))/np.pi
    mid = np.exp(-(u*(94. if kind=='veins' else 123.))**2)
    if kind=='rosette':
        row = 15.*u+.69*np.sin(PHI*f.v)
    else:
        step = .045 if kind=='veins' else .016
        row = (length*f.v-.54*width*u+.0012*f(13))/step
    rib = (.5+.5*np.cos(PHI*row))**23*smooth((.316-u)*14.)
    cells = smooth((.061-abs(f(89,104)+.13*f(160,208)))*19.)
    pulp = f(19,17)
    pores = f(237,376)
    pest = smooth((-pulp-.28*pores-.72)*5.)
    z = .0008*mid+.00029*rib+.00021*pulp+.000073*pores-.0002*pest+.000056*cells
    if kind=='veins':
        z *= 1.65
    return z,1.+.44*mid+.26*rib+.127*pulp+.093*pores-.33*pest+.068*cells,.28*pest+.11*mid,.681+.08*pores+.15*pest


def blade(f):
    vein = f(26,4,.003*f(6,10))
    ridges = f(62,12)
    stress = f(15,25)
    cells = f(112,432)
    z = .000068*vein+.000031*ridges+.000034*stress+.000016*cells
    return z,1.+.17*vein+.149*ridges+.111*stress+.084*cells,.118*stress,.718+.083*vein+.11*stress


def ceramic(f, glass):
    # Body and handle retain the artist's glaze boundary and soot. Thrown
    # lines breathe with the profile, with occasional mineral inclusions.
    drift = .003*f(6,7)+.0012*f(19,10)
    turns = f(3,76,0.,drift)
    wipe = f(27,182,0.,drift)
    sand = f(357,374)
    firing = f(11,8)
    pit = smooth((-sand-.46*wipe-.831)*5.)
    grit = f.cuts(1806,1.16,.62)
    if glass:
        # The painted vessel already carries the firing clouds, glaze runs,
        # flecks and a spatially varying gloss lobe. A fused coat levels the
        # fine grit more strongly than the broader throwing ridges. Keep the
        # relief in metres before differencing, with muted pigment variation.
        z = .000027*turns+.000004*wipe+.000002*sand-.000009*pit+.000008*grit
        gain = 1.+.033*firing+.028*turns+.014*wipe+.012*sand-.114*pit+.112*grit
        return z,gain,.053*firing-.057*grit,.92+.013*turns+.019*pit-.025*grit
    z = .00016*turns+.000097*wipe+.000061*sand-.00023*pit+.00017*grit
    gain = 1.+.088*firing+.08*turns+.047*wipe+.065*sand-.38*pit+.31*grit
    return z,gain,.111*firing-.128*grit,.83+.043*turns+.093*pit-.064*grit


def edge(f):
    whet = f(137,14,.003*f(3,7))
    score = f.cuts(229,.72,6.2)
    pits = smooth((-f(90,212)-.586)*3.65)
    scale = f(13,19)
    z = .000019*whet-.000026*score-.000043*pits+.000028*scale
    # Breaks in the whetted lines hold scale. A new score exposes metal
    # and leaves the adjacent oxidised patch rougher than the cut.
    oxide = smooth((.54*scale-.43*whet-.45*score-.39)*2.5)
    metal = (.91-.29*oxide)*(1.-.44*pits)
    gain = .148+.016*whet+(.716+.045*whet+.051*score)*metal
    rough = .635+.075*whet-.062*score+.263*(1.-metal)
    return z,gain,.32*(1.-metal)-.042*score,rough,metal


def fruit(f):
    blush = f(12,5)
    skin = f(284)
    freckle = f.cuts(423,1.32,.07)
    mark = smooth((f(22)+.36*skin-.85)*4.68)
    z = .000017*skin-.000091*freckle-.0001*mark+.000056*blush
    return z,1.+.155*blush+.051*skin+.47*freckle-.39*mark,.14*blush-.16*freckle,.78+.14*mark+.087*skin


def char(f):
    crack = smooth((.102-abs(f(18,11)+.112*f(58,42)))*13.)
    flake = f(63)
    silver = smooth((f(8,9)+.28*flake-.39)*2.8)
    dust = f(312)
    z = -.00194*crack+.0011*flake+.00038*dust+.00044*silver
    return z,.79-.59*crack+.93*silver+.38*flake+.24*dust,-.24*silver,.92+.063*flake-.068*silver


def hide(f):
    grain = f(92,84)
    fold = f(18,7)
    pores = smooth((-f(201)-.51)*3.4)
    crease = smooth((.091-abs(fold+.12*grain))*12.)
    z = .000051*grain+.00015*fold-.000082*pores-.00025*crease
    return z,1.+.15*grain+.19*fold-.17*pores-.26*crease,.094*grain+.11*crease,.774+.11*grain+.08*crease


RECIPES = dict(bark=bark,endgrain=endgrain,osier=osier,cord=cord,earth=earth,
               carved=lambda f: hardwood(f, carved=True),
               veins=lambda f: veins(f,'veins'),pea=lambda f: veins(f,'pea'),
               rosette=lambda f: veins(f,'rosette'),
               clay=lambda f: ceramic(f,False),glaze=lambda f: ceramic(f,True),
               wool=lambda f: textile(f,'wool'),linen=lambda f: textile(f,'linen'),
               faded_wool=lambda f: textile(f,'faded_wool'),
               striped=lambda f: textile(f,'striped'),tabby=lambda f: textile(f,'tabby'),
               extended=lambda f: textile(f,'extended'),
               edge=edge,fruit=fruit,char=char,blade=blade,hide=hide,stubble=stubble)


FAMILY.update(work.FAMILY)
SPEC.update(work.SPEC)
RECIPES.update(work.RECIPES)
FAMILY.update(rick.FAMILY)
SPEC.update(rick.SPEC)
RECIPES.update(rick.RECIPES)
FAMILY.update(bank.FAMILY)
SPEC.update(bank.SPEC)
RECIPES.update(bank.RECIPES)


# Earlier blade paint described reflected light only. Give the tracer a
# total scattering budget and the fraction that leaves the far side.
# These are artistic material parameters, shared by all modeled blades.
BLADE_TILES = frozenset(('blade', 'bank_blade'))
BLADE_SCATTER = 1.425
BLADE_TRANSMISSION = .245


def tile(name):
    f=Field(name,SPEC)
    fields=RECIPES[name](f)
    if not all(np.isfinite(a).all() for a in fields):
        raise ValueError('Non-finite pigment, height or roughness in '+name)
    payload, mean, rough = encode(f, *fields)
    if name in BLADE_TILES:
        payload[2, :, :, 3] = quantize(1.-BLADE_TRANSMISSION)
    return payload, mean, rough
