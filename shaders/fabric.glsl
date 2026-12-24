// Linen, wool and leather as worn. The shared maps hold the relief of one
// small repeat. This file adds what belongs to the whole garment and to the
// light: separate yarns, loose fibres, dust, water and the shine of a hide.
// See docs/engineering/people/fabric.md for the derivations.
const uint LINEN_LAYER=19u, WOOL_LAYER=20u, LEATHER_LAYER=21u;
// Reflectance of a clean surface, as authored in tools/people/wardrobe.
const float CLOTH_COAT=.028, LEATHER_COAT=.039;
// Clothes of rank carry two more materials in the same maps. Points that
// reflect more than the first number are silk, and those above the second one
// are gilt or silver: buttons, plaques and the mounts of a dagger.
const float SILK_COAT=.045, GILT_COAT=.3;
// The share of the light that crosses one washed layer of linen, partly
// between the yarns.
const vec3 FLAX_THROUGH=vec3(.30,.235,.155);

uint fabricLayer(uvec4 flags) {
    uint layer=materialLayer(flags);
    return layer>=LINEN_LAYER && layer<=LEATHER_LAYER?layer:0u;
}
// Millimetres of cloth or hide across one repeat of its map.
float swatchWidth(uint layer) {
    return layer==LINEN_LAYER?76.58:(layer==WOOL_LAYER?89.6:102.4);
}
// Width in metres of one displayed pixel, square to the view.
float eyePixel(vec3 d,float t) {
    return 2.*max(1.e-4,dot(frame.forward.xyz,d))*t*length(frame.right.xyz)/frame.daylight.y;
}

// A step of one along a lattice adds the same constant to its key, so four
// neighbours share their two multiplications.
const uint SPUN_X=0x9e3779b9u,SPUN_Y=0x85ebca6bu;
uint spunMix(uint h) {
    h=(h^(h>>15))*0x2c1b3c6du;
    h=(h^(h>>12))*0x297a2d39u;
    return h^(h>>15);
}
uint spunBits(ivec2 p) { return spunMix(uint(p.x)*SPUN_X^uint(p.y)*SPUN_Y); }
// The corners of one cell: xy along x at the lower y, zw at the upper y.
vec4 spunCell(ivec2 p) {
    uint x=uint(p.x)*SPUN_X,y=uint(p.y)*SPUN_Y;
    uint x1=x+SPUN_X,y1=y+SPUN_Y;
    return vec4(spunMix(x^y),spunMix(x1^y),spunMix(x^y1),spunMix(x1^y1))*(2./4294967296.)-1.;
}
// Shade of a run of yarns, each drifting along its own length. w is the
// width of the pixel in runs. It softens the step from one to the next.
float spunRun(float across,float along,float w,int salt) {
    w=clamp(w,.12,1.);
    float edge=floor(across+.5*w);
    float t=clamp((across+.5*w-edge)/w,0.,1.);
    float row=floor(along);
    float f=smoothstep(0.,1.,along-row);
    vec4 c=spunCell(ivec2(edge-1.,row)+salt*ivec2(7919,3571));
    vec2 a=mix(c.xy,c.zw,f);
    return mix(a.x,a.y,t);
}
// One set of yarns. Bands of 1, 2, 4 ... yarns are drawn separately. Each
// is left out once a pixel spans it, so its mean never changes with distance.
// Their strengths are packed as thousandths, ten bits each. A table that is
// read by a loop counter can end up in slow memory.
const uvec2 LINEN_RUNS=uvec2(1000u|940u<<10|760u<<20,610u|260u<<10|180u<<20);
const uvec2 WOOL_RUNS=uvec2(450u|230u<<10|420u<<20,340u|260u<<10|180u<<20);
float spunSet(float across,float along,float w,bool linen,int salt) {
    float sum=0.;
    uvec2 strengths=linen?LINEN_RUNS:WOOL_RUNS;
    along/=13.;
    for(int k=0;k<6;k++) {
        uint strength=((k<3?strengths.x:strengths.y)>>(10*(k%3)))&1023u;
        float seen=.001*float(strength)*(1.-smoothstep(.6,1.4,w));
        if(seen>0.) {
            float v=spunRun(across,along,w,salt+k);
            // Most yarns are near the mean. A few thick or dark ones stand out.
            sum+=seen*(k<3?v*(.35+1.3*v*v):v);
        }
        // The next band is twice as wide and changes more slowly along it.
        across*=.5;
        along*=.70710678;
        w*=.5;
    }
    return sum;
}
// No two hand-spun yarns take the dye or the sun alike. Follow the warp and
// weft of the map over the whole piece, so that nothing repeats with it.
vec3 spunShade(uint layer,vec2 uv,vec3 d,vec3 ng,float pixel,vec3 du,vec3 dv,float det) {
    if(layer==LEATHER_LAYER)return vec3(1.);
    bool linen=layer==LINEN_LAYER;
    vec2 count=linen?vec2(154.,122.):vec2(96.,90.);
    vec2 span=vec2(length(du),length(dv));
    if(min(span.x,span.y)<1.e-12)return vec3(1.);
    // Width of the pixel across each set, on the tilted plane of the cloth.
    vec2 lean=vec2(dot(du,d),dot(dv,d))/(span*max(.05,abs(dot(ng,d))));
    vec2 w=pixel*abs(det)*count/span*sqrt(1.+lean*lean);
    vec2 p=uv*count;
    float warp=.055*spunSet(p.x,p.y,w.x,linen,11);
    float weft=.070*spunSet(p.y,p.x,w.y,linen,71);
    // In the tabby, warp and weft take turns on the face.
    float turn=mod(floor(p.x)+floor(p.y),2.)<.5?1.:0.;
    float top=linen?mix(turn,.5,smoothstep(.3,.8,max(w.x,w.y))):.5;
    float shade=2.1*mix(weft,warp,top);
    // Darker flax is also browner. Deeper dye is also bluer.
    return 1.+shade*(linen?vec3(.82,1.,1.24):vec3(1.1,1.,.88));
}

float spunCloud(vec2 p,int salt) {
    vec2 cell=floor(p),f=p-cell;
    f*=f*(3.-2.*f);
    vec4 c=spunCell(ivec2(cell)+salt*ivec2(5077,8641));
    vec2 a=mix(c.xy,c.zw,f.y);
    return mix(a.x,a.y,f.x);
}
vec3 crumpleCorner(vec2 cell,vec2 d,int salt) {
    uint h=spunBits(ivec2(cell)+salt*ivec2(5077,8641));
    vec2 g=vec2(h&65535u,h>>16)*(2./65535.)-1.;
    float t=max(0.,.5-dot(d,d)),v=dot(g,d);
    return t*t*t*vec3(t*v,t*g-8.*v*d);
}
// Smooth noise on a lattice of triangles. x is its value and yz its slope.
vec3 crumple(vec2 p,int salt) {
    const float K=.366025404,U=.211324865;
    vec2 i=floor(p+(p.x+p.y)*K);
    vec2 a=p-i+(i.x+i.y)*U;
    vec2 o=a.x>a.y?vec2(1.,0.):vec2(0.,1.);
    return 70.*(crumpleCorner(i,a,salt)+crumpleCorner(i+o,a-o+U,salt)
                +crumpleCorner(i+1.,a-1.+2.*U,salt));
}
// Flax has no spring. It keeps every small crease from wear, washing and
// sleep: thin, long ridges between smooth hollows, many in some patches and few
// in others. The garment mesh holds all that are longer than its points are
// apart. These lie between them.
vec2 linenCreases(vec2 mm,float pixel) {
    const vec2 LONG=vec2(.5,1.),along=vec2(.829,-.559),across=vec2(.559,.829);
    const float SIZE=23.,RIDGE=1.7; // millimetres
    mm.y*=.78;
    float hold=.055*(1.-smoothstep(.3,.8,2.*pixel/SIZE));
    if(hold<=0.)return vec2(0.);
    hold*=.12+.88*smoothstep(-.3,.6,spunCloud(mm/(2.3*SIZE),71));
    vec3 n=crumple(LONG*vec2(dot(along,mm),dot(across,mm))/SIZE,2);
    n.yz*=LONG;
    float width=2.2*max(RIDGE,pixel)/SIZE;
    vec2 slope=hold*n.x*inversesqrt(n.x*n.x+width*width)*(along*n.y+across*n.z);
    return vec2(slope.x,.78*slope.y);
}
vec3 creaseNormal(vec2 uv,vec3 n,vec3 d,float pixel,vec3 du,vec3 dv) {
    vec2 span=vec2(length(du),length(dv));
    if(min(span.x,span.y)<1.e-12)return n;
    vec2 slope=linenCreases(uv*swatchWidth(LINEN_LAYER),1000.*pixel/max(.2,-dot(n,d)));
    return normalize(n-slope.x*du/span.x-slope.y*dv/span.y);
}

// Dry soil lies in crumbs and clots. Zero on average, and at a distance.
float soilGrain(vec2 mm,float pixel) {
    vec2 seen=1.-smoothstep(vec2(.45),vec2(1.15),pixel/vec2(2.3,.85));
    if(seen.x<=0.)return 0.;
    float clot=spunCloud(mm/2.3,5);
    return .6*seen.x*clot+.45*seen.y*spunCloud(mm/.85+.6*clot,6);
}
// Dust and mud from the lanes settle below the raised yarn or grain. The coat
// is authored as the share left clean, since soil also hides the reflection.
void soilFabric(uint layer,vec2 uv,float pixel,float spec,float paint,inout vec3 rho,
                inout float roughness) {
    float amount=clamp(1.-spec/(layer==LEATHER_LAYER?LEATHER_COAT:CLOTH_COAT),0.,1.);
    if(amount<=0.)return;
    // The map is darker in its hollows. Stay linear in that shade, so that
    // the filtered levels hold the same total.
    float relief=paint*(layer==LINEN_LAYER?1.57:1.43);
    float cover=clamp(amount*(1.+2.2*(1.-relief)),0.,1.);
    float broken=smoothstep(.02,.06,cover)*cover*(1.-cover)*(layer==LEATHER_LAYER?1.:.5);
    if(broken>0.)
        cover=clamp(cover+broken*soilGrain(uv*swatchWidth(layer),1000.*pixel),0.,1.);
    // A thick crust of mud keeps some damp and stays darker than dust.
    vec3 soil=mix(vec3(.285,.246,.202),vec3(.165,.134,.100),smoothstep(.12,.6,amount));
    vec3 among=1./((1.-cover)/max(rho,vec3(.001))+cover/soil);
    // A hide carries its soil on top. Cloth takes some in between its fibres,
    // where the dye still absorbs the light that the soil scatters.
    rho=mix(rho,soil,cover);
    if(layer!=LEATHER_LAYER)rho=mix(among,rho,.6);
    roughness=mix(roughness,.95,cover);
}

// Light in a wet mat of fibres meets the film again from inside. The share
// sent back darkens every colour, and the deeper ones most.
void soakFabric(uint layer,float soak,vec3 smoothNormal,inout vec3 n,inout vec3 rho,
                inout float roughness,inout float spec) {
    float back=layer==LINEN_LAYER?.50:(layer==WOOL_LAYER?.40:.34);
    rho=mix(rho,rho*(1.-back)/(1.-back*rho),soak);
    float film=layer==LEATHER_LAYER?.46:(layer==LINEN_LAYER?.70:.90);
    roughness*=mix(1.,film,soak);
    // Water reflects half as much as dry hide, but from a smoother surface.
    spec=mix(spec,layer==LEATHER_LAYER?.030:.022,soak);
    // It also fills the grain. Creases of the piece itself stay.
    if(layer==LEATHER_LAYER)n=normalize(mix(n,smoothNormal,.6*soak));
}
#ifdef OUTDOOR_RAIN
float rainExposure(vec3 p);
float rainLevel(vec3 p,int level);
vec2 rainPlane(vec3 p);
// Fulled wool and waxed hide keep the water out for longer than linen.
void wetFabric(uint layer,vec3 pos,vec3 root,vec2 uv,vec3 smoothNormal,inout vec3 n,
               inout vec3 rho,inout float roughness,inout float spec) {
    float face=dot(smoothNormal,normalize(vec3(-frame.fall.xy,1.)));
    // The head and shoulders are no roof for the rest. What strikes them runs
    // down inside the cloth, so ask above the man whether he stands in the rain.
    // The coarse grid is as wide as he is, so he crosses the drip line slowly.
    vec3 above=root+vec3(0.,0.,2.);
    vec2 away=abs(rainPlane(above)-rainPlane(frame.eye.xyz));
    float reach=max(away.x,away.y);
    float open=reach<46.?mix(rainLevel(above,1),1.,smoothstep(36.,46.,reach)):1.;
    // A soaking patch still has an edge where it spreads.
    vec2 p=uv*(layer==LINEN_LAYER?9.:7.);
    float patchy=.6*spunRun(p.x,p.y,1.,5)+.6*spunRun(2.3*p.y,2.3*p.x,1.,6);
    float hold=layer==LINEN_LAYER?.10:(layer==WOOL_LAYER?.26:.18);
    float amount=frame.storm.z*max(rainExposure(pos),.85*open)*(.6+.4*smoothstep(-.25,.75,face));
    float soak=smoothstep(hold,hold+.42,amount*(1.+.2*patchy));
    if(soak>0.)soakFabric(layer,soak,smoothNormal,n,rho,roughness,spec);
}
#endif

// Optical depth of the loose fibres standing over a cloth. Rubbing lays
// them flat, which is authored as a lower roughness. Leather keeps a
// token depth so that it shares the full relief of the other two.
float fabricNap(uint layer,float roughness) {
    if(layer==WOOL_LAYER)return .075*smoothstep(.68,.97,roughness);
    return layer==LINEN_LAYER?.014:1.e-5;
}
// Cloth and hide hold no metal. Their surfaces carry the depth of the nap in
// the same place, below zero.
float napDepth(Surface s) { return max(0.,-s.metalShare); }
// The broad reflection of cloth follows its smooth fall. That of a hide
// follows each grain, and grows toward grazing view as on any dielectric.
// Silk does the same, and takes part of its colour along, since much of that
// light has crossed a dyed thread. It has no nap.
void fabricCoat(uint layer,vec3 smoothNormal,vec3 ng,vec3 wo,vec3 n,float roughness,
                inout vec3 m,inout float spec,out float metalShare) {
    metalShare=-fabricNap(layer,roughness);
    bool silk=layer!=LEATHER_LAYER && spec>SILK_COAT;
    m=reflectionNormal(layer==LEATHER_LAYER || silk?n:smoothNormal,ng,wo);
    if(layer!=LEATHER_LAYER && !silk)return;
    float c=1.-clamp(dot(m,wo),0.,1.);
    if(silk) {
        metalShare=.45;
        spec+=(.30-spec)*c*sq(sq(c));
        return;
    }
    float edge=max(spec,.75*(1.-roughness)*(spec/LEATHER_COAT));
    spec+=(min(edge,.5)-spec)*c*sq(sq(c));
}
// Gold thread is a gilt strip wound round a core of silk. It shines where it
// faces the light and is dull beside that. Its colour tells it from the
// ground: both reds and blues have little green in them.
void goldThread(inout vec3 rho,inout float roughness,inout float spec,inout float metalShare) {
    float gold=smoothstep(.30,.48,rho.g/max(rho.r,1.e-3));
    rho*=mix(1.,1.25,gold);
    roughness=mix(roughness,.37,gold);
    spec=mix(spec,.42,gold);
    metalShare=mix(metalShare,.93,gold);
}
// Single scattering in a thin layer of fibres in front of the cloth. The
// fibres are paler than the piece because the piece has reabsorbed its own
// light many times. Invert its reflectance for the albedo of one fibre.
void napResponse(Surface s,vec3 wo,vec3 wi,inout vec3 f,inout vec3 coat) {
    float depth=napDepth(s);
    if(depth<.001)return;
    vec2 mu=max(vec2(dot(s.m,wo),dot(s.m,wi)),vec2(.03));
    float path=depth*(1./mu.x+1./mu.y);
    float through=exp(-path);
    vec3 rest=(1.-s.rho)/(1.+2.*s.rho);
    vec3 fibre=1.-rest*rest;
    // Fibres send more light onward than back. g = 0.25.
    float phase=inversesqrt(max(1.0625+.5*dot(wo,wi),1.e-3));
    phase*=.9375*phase*phase;
    vec3 nap=(fibre+.045)*(phase*(1.-through)*mu.y/(4.*PI*(mu.x+mu.y)));
    f=f*through+nap;
    coat=coat*through+nap;
}
