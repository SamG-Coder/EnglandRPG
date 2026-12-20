"""Work surfaces in the south and north households. Values in metres.

Vesicles run through the quern, a handle burnishes the near rim. The
dressing grooves, working face and holes are modelled separately. Fleece
locks are the larger relief. Individual yarn fragments vary along V.
"""
import numpy as np

from holding_build_maps import smooth

FAMILY = {23:'lava', 24:'fleece', 25:'flax', 26:'meal', 29:'parchment', 30:'latten', 32:'dough'}
SPEC = {
    'lava':    (768,768, .378,.378, 2067, .91),
    'fleece':  (512,512, .162,.162, 1991, .95),
    'flax':    (384,512, .037,.094, 1512, .98),
    'meal':    (512,512, .072,.072, 1184, .96),
    'parchment':(512,1536,.116,.086,1308, .98),
    'latten':  (512,512, .108,.119, 4241, .95),
    'dough':   (512,512, .116,.105, 1217, .99),
}


def lava(f):
    # Different sizes and depths of broken void, sparse light mineral
    # inclusions and a little wear on the cutting edges of the larger ones.
    body = f(16)
    c = f(53,49)
    grain = f(168,136)
    grit = f(533,512)
    pore = f.cuts(5351,1.31,.76)
    vesicle = f.cuts(1367,3.94,2.13)
    crystal = f.cuts(1847,1.28,1.35)
    hollow = smooth((-grain+.39*c+.36*grit-.61)*3.8)
    wear = .08*smooth((body+.36*grain-.22)*2.8)
    z = (.00072*c+.00056*grain+.00031*grit-.00096*pore-.00189*vesicle+
         .00021*crystal-.00088*hollow)
    gain = (1.12+.135*body+.156*c+.194*grain+.207*grit+.67*crystal-
            .34*pore-.63*vesicle-.36*hollow)
    return z,gain,.079*c-.13*crystal,.857+.11*hollow+.078*grit-wear


def fleece(f):
    # A wavy, matted fibre field with short hooks and darker dirty tips.
    clump = f(12,9)
    tuft = f(22,19)
    s = .03*clump+.018*tuft+.0046*f(48,37)
    crimp = f(123,42,s)
    fibre = f(221,61,s+.0027*crimp)
    fluff = f(437)
    lock = np.sin(2.*np.pi*(13.*f.v+.22*clump+.13*tuft))
    dirt = smooth((.74*clump+.38*crimp+.23*tuft-.49)*2.22)
    z = .0018*clump+.00125*tuft+.00063*lock+.00024*crimp+.000145*fibre+.000064*fluff
    gain = 1.04+.12*tuft+.056*lock+.119*crimp+.16*fibre+.181*fluff-.43*dirt
    return z,gain,.254*dirt+.052*tuft,.913+.063*fluff-.057*dirt


def flax(f):
    shift = .0066*f(9,5)+.0023*f(29,13)
    cambium = f(49,5,shift)
    fibre = f(179,16,shift)
    split = f(287,52,shift)
    glint = f(112,159)
    chaff = f.cuts(147,.89,2.46)
    z = .000126*cambium+.000064*fibre+.000027*split+.000013*glint+.000062*chaff
    gain = 1.+.211*cambium+.189*fibre+.144*split+.07*glint-.29*chaff
    return z,gain,.094*cambium+.149*chaff,.768-.082*glint+.07*cambium


def meal(f):
    grain = f(101)
    powder = f(347)
    bran = f.cuts(1048,1.58,3.42)
    husk = f.cuts(86,1.13,5.12)
    crumb = smooth((.74*grain+.48*powder-.33)*4.36)
    z = .00023*grain+.0001*powder+.00035*bran+.000148*husk+.00032*crumb
    return z,1.+.132*grain+.15*powder-.41*bran-.24*husk+.104*crumb,.39*bran+.164*husk,.923+.053*powder-.16*bran


def parchment(f):
    # Along the fore-edge and across the stack. Ten leaves per gathering
    # here is a choice for the closed fore-edge, not a collation of a codex.
    wear = f(5,12)
    speckle = f(375,1037)
    grain = f(46,539)
    stack = f(3,32)
    v = f.v+.00057*wear+.00099*stack+.00028*f(11,80)
    leaf = (.5+.5*np.cos(320*np.pi*2.*v))**3
    gathering = (.5+.5*np.cos(32*np.pi*2.*v))**23
    dimple = smooth((-speckle-.718)*4.)
    z = .000089*stack+.000031*grain-.00005*leaf-.000138*gathering-.00003*dimple
    gain = 1.+.091*wear+.057*grain+.106*stack-.21*leaf-.31*gathering-.148*dimple
    return z,gain,.123*wear+.089*stack+.112*dimple,.754+.06*grain+.069*leaf


def latten(f):
    # Slightly hammered sheet and impressions, streaked along the strap.
    dints = f(11,13)
    grain = f(107,76)
    score = f(393,21,.0014*dints)
    scratches = f.cuts(440,.61,8.6)
    grit = f(407)
    corrosion = smooth((-grain+.42*grit+.63*dints-.96)*3.5)
    pock = smooth((-grit-.58)*4.)*corrosion
    z = .000093*dints+.000026*grain+.000014*score-.000055*scratches-.000087*pock
    tarnish = smooth((-.53*grain+.46*dints+.23*score-.48*scratches-.28)*3.3)
    metal = (.83-.59*corrosion)*(1.-.43*tarnish)
    gain = .232+.026*grain-.066*pock+(.613+.053*dints+.052*score)*metal
    rough = .526+.074*grain+.047*score+.27*(1.-metal)-.046*scratches
    return z,gain,.046*grain-.63*corrosion,rough,metal


def dough(f):
    """Knuckle lines in a moist skin, a few trapped bubbles and bran."""
    skin=f(7,9)
    slip=.041*skin+.012*f(15,14)
    drag=f(28,9,slip)
    grain=f(171,157)
    dust=f(411)
    bran=f.cuts(1132,.82,2.35)
    gas=f.cuts(357,2.8,.81)
    fold=smooth((.15-abs(drag))*7.)*smooth((.18-skin+.28*grain)*2.8)
    flour=smooth((.55*dust+.65*grain+.455*drag-.36)*3.8)
    z=(.00021*skin+.00013*drag+.000057*grain+.000044*dust-.00028*fold+
       .00028*gas+.000073*bran+.000049*flour)
    gain=1.+.074*skin+.054*grain+.083*drag+.192*flour-.49*bran-.117*fold
    return z,gain,.296*bran-.097*flour,.719+.062*grain+.141*flour-.081*gas


RECIPES = dict(lava=lava,fleece=fleece,flax=flax,meal=meal,
               parchment=parchment,latten=latten,dough=dough)
