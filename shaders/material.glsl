// Shared material evaluation for transport and unresolved coverage.
const float PI=3.14159265359;
float sq(float x){return x*x;}
layout(std430,set=0,binding=11) readonly buffer OldPositions { vec4 oldPositions[]; };
#include "contact.glsl"
#include "flesh.glsl"
struct Surface {
    vec3 n, m, ng, rho;
    float spec, alpha, transmit, metalShare;
    bool groove, sloped;
    vec3 axis;
    vec4 film; // skin and eyes only, see skin_surface.glsl
};
#include "fibre.glsl"
#include "skin_surface.glsl"
#include "eye_film.glsl"
// Lift a smooth reflection that would start under the triangle. In the
// section spanned by n and ng, wo has coordinates (tangent, height).
// The outgoing ray keeps its length in that section. Set its height to
// the clearance and bisect the two directions to obtain the new half
// vector. The out-of-section components cancel. Keep diffuse n unchanged.
vec3 reflectionNormal(vec3 n,vec3 ng,vec3 wo) {
    float height=dot(ng,wo);
    float clearance=min(.01,.9*height);
    if(dot(ng,reflect(-wo,n))>=clearance)return n;
    vec3 axis=n-ng*dot(ng,n);
    if(dot(axis,axis)<1.e-14 || height<=0.)return ng;
    axis=normalize(axis);
    float tangent=dot(axis,wo);
    float spare=(height-clearance)*(height+clearance);
    float reach=sqrt(tangent*tangent+spare);
    // Avoid cancellation when the eye lies on the opposite side.
    float along=tangent<0.?spare/(reach-tangent):tangent+reach;
    return normalize((height+clearance)*ng+along*axis);
}
#include "fabric.glsl"
float smithG1(float cosV,float a){
    return (2.*cosV)/(cosV+sqrt(a*a+(1.-a*a)*cosV*cosV));
}
// Return from a tilted patch and its upright neighbour, in units
// of Lambert scattering. Their combined surface is white. Tint it
// once, after including all diffuse interreflections in the groove.
// See docs/engineering/foliage/bark-light.md for the derivation.
float grooveDiffuse(Surface s,vec3 wo,vec3 wi) {
    float c=clamp(dot(s.n,s.ng),.01,1.);
    vec3 along=c*s.ng-s.n;
    float t=length(along)/(1.+c);
    vec2 z=vec2(dot(wo,s.ng),dot(wi,s.ng));
    // Projected fraction of each direction seeing the upright patch.
    vec2 q=clamp(vec2(dot(wo,along),dot(wi,along))/max(c*z,vec2(1.e-15)),0.,1.);
    float mean=t/(1.+t);
    float contrast=(1.-t*t)/(2.+t+t*t);
    // Regularise near the horizon symmetrically, with a bound on
    // excess directional reflectance under the geometric cosine.
    const float band=0.160;
    vec2 b=smoothstep(0.,band,z)*(q-mean);
    float extra=contrast*min(mean,.30*band*band*(.5-mean));
    return (1.+contrast*b.x*b.y/max(mean,1.e-6))/(1.+extra);
}
// A bounded diffuse response for smooth meshes. The tangent term is
// odd on the geometric disk. Each factor therefore has unit cosine
// mean, even for directions below the shading normal. The brightest
// channel sets the available headroom for directional reflection.
float roomDiffuse(Surface s,vec3 wo,vec3 wi) {
    vec3 t=s.n-dot(s.n,s.ng)*s.ng;
    float pigment=max(max(s.rho.r,s.rho.g),s.rho.b);
    float m=clamp(1./max(pigment,1.e-6)-1.,0.,.75);
    if(m<=0.)return 1.;
    vec2 z=vec2(dot(wo,s.ng),dot(wi,s.ng));
    vec2 v=vec2(dot(wo,t),dot(wi,t));
    vec2 f=1.+m*v*inversesqrt(max(v*v+m*m*(z*z+.16*.16),vec2(1.e-30)));
    // The tilt of a thread toward its light is what shows it.
    return napDepth(s)>0.?f.y:mix(1.,f.x*f.y,0.500);
}
// Use the smaller projected area ratio at the two ends of a glossy
// path. The native VNDF includes the incoming shading cosine already.
// Rejected samples keep their probability mass as null events.
float coatMask(Surface s,vec3 wo,vec3 wi) {
    if(napDepth(s)>0.)return 1.; // each grain of a hide reflects for itself
    float zi=dot(s.ng,wi),zo=dot(s.ng,wo),ci=dot(s.m,wi),co=dot(s.m,wo);
    return clamp((zi*co)/max(zo*ci,1.e-30),0.,1.);
}
// The VNDF is sampled with p = (1-metal)*coat + metal. Of those
// samples metal/p see a conductor with RGB F0 and Schlick Fresnel.
// The rest keep the authored white coat. The ratio is bounded by one.
vec3 coatTint(Surface s,vec3 wo,vec3 wh) {
    if(s.metalShare<=0.)return vec3(1.);
    float v=1.-clamp(dot(wo,wh),0.,1.);
    return mix(vec3(1.),s.rho,s.metalShare*(1.-v*sq(sq(v))));
}
// Returns f * abs(cos_i) and the density of the complete proposal.
vec3 evaluate(Surface s,vec3 wo,vec3 wi,out float pdf,out vec3 glossyTerm) {
    if(isFibre(s))return fibreResponse(s,wo,wi,false,pdf,glossyTerm);
    float side=dot(s.ng,wi);
    float cosine=(s.groove || s.sloped)?side:dot(s.n,wi);
    bool diffuse=cosine*side>0.;
    float matte=(1.-s.spec)*(cosine<0.?s.transmit:1.-s.transmit)*abs(cosine)/PI;
    vec3 f=diffuse?s.rho*matte:vec3(0.);
    // An opposite-side connection sees the same geometry in reverse.
    // Fold both diffuse lobes onto the geometric upper hemisphere.
    if(s.groove && matte>0.)f*=grooveDiffuse(s,wo,side<0.?-wi:wi);
    if(s.sloped && matte>0.)f*=s.film.w>0.?skinDiffuse(s,wi):roomDiffuse(s,wo,side<0.?-wi:wi);
    // Count any component that can propose the direction even if only
    // the other contributes there after the geometric side test.
    pdf=matte;
    glossyTerm=vec3(0.);
    float ci=dot(s.m,wi),co=dot(s.m,wo);
    if(s.spec>0. && ci>0. && co>0.){
        vec3 wh=normalize(wi+wo);
        float nh=clamp(dot(s.m,wh),0.,1.);
        float D=sq(s.alpha)/(PI*sq(1.+(sq(s.alpha)-1.)*sq(nh)));
        float go=smithG1(co,s.alpha),gi=smithG1(ci,s.alpha);
        float p=s.spec*D*go/(4.*co);
        pdf+=p;
        // Height-correlated Smith G2 / G1(wo). Keep the original VNDF proposal.
        if(side>0.) {
            float weight=p*gi/max(gi+go-gi*go,1.e-15);
            if(s.film.w>0.)weight=skinReflection(s,wo,wh,nh,co,ci);
            if(s.sloped && s.film.w<2.)weight*=coatMask(s,wo,wi);
            glossyTerm=weight*coatTint(s,wo,wh);
            f+=glossyTerm;
        }
    }
    if(side>0. && napDepth(s)>0.)napResponse(s,wo,wi,f,glossyTerm);
    if(!diffuse && glossyTerm==vec3(0.))pdf=0.;
    return f;
}

#include "ground.glsl"
#include "looks.glsl"

// A lake or a wide river, seen from so far that nobody looks into it, see
// sheetFromAfar. What is too small for the picture lies in the roughness of
// the filtered levels.
Coating broadWater(vec4 uv,vec3 d,float t,vec3 du,vec3 dv,float det,bool filtered) {
    Coating sum=Coating(vec3(0.),vec3(0.),0.,0.,0.,0.);
    vec2 steep=vec2(0.);
    float lost=0.;
    for(uint k=0u;k<3u;k++) {
        vec2 axis=BROAD_AXIS[k];
        float rate=BROAD_RATE[k];
        mat2 turn=mat2(axis,vec2(-axis.y,axis.x));
        vec4 at=vec4(rate*(uv.xy*turn)-frame.climate.x*BROAD_GOING[k]+.37*float(k),uv.zw);
        // The same way across the water in the turned chart.
        vec3 x=rate*(axis.x*du+axis.y*dv),y=rate*(axis.x*dv-axis.y*du);
        Coating one=filtered?surfaceAt(at,d,t,x,y,rate*rate*det):layerAt(footprint(at),0.);
        steep+=BROAD_SHARE[k]*(turn*(one.normal.xy/max(one.normal.z,.2)));
        lost+=sq(BROAD_SHARE[k]*sq(one.roughness));
        sum.colour+=one.colour/3.;
    }
    sum.normal=normalize(vec3(steep,1.));
    sum.roughness=sqrt(sqrt(lost));
    return sum;
}
// What waves throw back at this angle, on the average of all their slopes.
// Bruneton, Neyret and Holzschuch 2010, equation 18.
float waterMirror(float up,float roughness) {
    float sigma=.7071*sq(roughness);
    return .02+.98*pow(1.-clamp(up,0.,1.),5.*exp(-2.69*sigma))/(1.+22.7*pow(sigma,1.5));
}

// TreeGen stores four independent cells. Clamp to the current cell's
// texel centres and use its filtered coverage only as a material weight.
// Opacity queries still see the original atlas at its original cutoff.
Coating leafTap(vec4 uv,uint off) {
    float inset=.5/float(mapWord(off));
    vec2 cell=.5*step(vec2(.5),uv.xy);
    vec4 local=uv;
    local.xy=clamp(uv.xy,cell+inset,cell+.5-inset);
    Footprint fp=footprintAt(local,off);
    uvec4 k=fp.taps;
    vec4 a=fetchMap(k.x,true), b=fetchMap(k.y,true);
    vec4 c=fetchMap(k.z,true), d=fetchMap(k.w,true);
    vec2 f=fp.f;
    vec4 w=vec4(a.a,b.a,c.a,d.a)*vec4(1.-f.x,f.x,1.-f.x,f.x)*vec4(1.-f.y,1.-f.y,f.y,f.y);
    float total=dot(w,vec4(1.));
    if(total<=0.)return layerAt(footprint(uv),0.);
    w/=total;
    vec3 colour=mat4x3(a.rgb,b.rgb,c.rgb,d.rgb)*w;
    k+=fp.stride;
    vec3 normal=mat4x3(fetchMap(k.x,false).rgb,fetchMap(k.y,false).rgb,
                       fetchMap(k.z,false).rgb,fetchMap(k.w,false).rgb)*w;
    k+=fp.stride;
    vec4 rough=vec4(fetchMap(k.x,false).g,fetchMap(k.y,false).g,
                    fetchMap(k.z,false).g,fetchMap(k.w,false).g);
    return Coating(colour,2.*normal-1.,sqrt(dot(w,rough*rough)),0.,0.,0.);
}

Coating leafAt(vec4 uv,vec3 d,float t,vec3 du,vec3 dv,float det) {
    uint base=uint(uv.z);
    vec4 unused;
    float span=surfaceSpan(d,t,du,dv,det,vec2(mapWord(base),mapWord(base+1u)),unused);
    if(span<=1.)return layerAt(footprint(uv),0.);
    uint head=surfaceRecord(base);
    if(head==0u)return layerAt(footprint(uv),0.);
    uint last=mapWord(head+1u);
    float lod=min(float(last),log2(span));
    // The first stored leaf level is 1/4, so interpolate over two stops.
    if(lod<2.)return blendLayers(layerAt(footprint(uv),0.),leafTap(uv,mapWord(head+3u)),.5*lod);
    uint level=uint(lod);
    Coating a=leafTap(uv,mapWord(head+level+1u));
    if(level==last)return a;
    return blendLayers(a,leafTap(uv,mapWord(head+level+2u)),fract(lod));
}

Surface materialAt(Hit h,Vertex a,Vertex b,Vertex c,vec3 d,bool eyeRay,out bool entering,
                   out float roughness,out float turf,out vec2 primaryUV) {
    primaryUV=vec2(0.);
    turf=0.;
    mat3 rotation=mat3(objects[h.objectID].current);
    // Cofactors transform normals under the world-space slope of a
    // draped field clump. These transforms have positive determinants.
    mat3 normals=rotation;
    if((objects[h.objectID].flags.y&0x80000000u)!=0u)
        normals=mat3(cross(rotation[1],rotation[2]),cross(rotation[2],rotation[0]),
                     cross(rotation[0],rotation[1]));
    vec3 ng=normalize(normals*cross(b.p.xyz-a.p.xyz,c.p.xyz-a.p.xyz));
    entering=dot(ng,d)<0.;
    ng=entering?ng:-ng;
    vec3 n=normalize(normals*(a.n.xyz*h.b.x+b.n.xyz*h.b.y+c.n.xyz*h.b.z));
    bool reversed=dot(n,ng)<0.;
    if(reversed)n=-n;
    bool sheet=a.tex.z>=0. && a.tex.w>0. && a.tex.w<=1.;
    bool groove=a.tex.z>=0. && objects[h.objectID].flags.x!=0u;
    bool sloped=a.tex.w<=0. && a.tint.w<.5 && a.tex.z!=-2. && !groove;
    // Keep the slope frame independent of the camera. Extremely steep
    // interpolated normals settle smoothly onto the geometric surface.
    if(groove || sloped) {
        float tilt=dot(n,ng);
        if(tilt<.35)n=normalize(mix(ng,n,smoothstep(.15,.35,tilt)));
    } else if(!sheet && dot(n,d)>-1.e-4)n=ng;
    vec3 surfaceNormal=n;
    vec4 tint=a.tint*h.b.x+b.tint*h.b.y+c.tint*h.b.z;
    vec3 rho=tint.xyz;
    float metal=0.;
    float transmit=max(0.,a.tex.w);
    uint fabric=sloped?fabricLayer(objects[h.objectID].flags):0u;
    bool broad=sloped && a.tex.z>=0. && a.tex.w==0. && isBroad(h.objectID);
    roughness=dot(h.b,vec3(a.p.w,b.p.w,c.p.w));
    if(isPond(a)) {
        n=pondNormal(h,a,b,c,n,ng,d);
        // Its corners hold the speed of the water there.
        roughness=0.;
    } else if(a.tex.z>=0.){
        vec4 uv=a.tex;
        uv.xy=h.b.x*a.tex.xy+h.b.y*b.tex.xy+h.b.z*c.tex.xy;
        // Reuse the chart interpolation for the live motion guide. Never
        // expose atlas coordinates of cutouts or fluid interfaces.
        if(eyeRay && uv.w<=0.)primaryUV=1.+clamp(uv.xy,0.,1.);
        float cover=coverageWeight(h.b,a,b,c);
        if(frame.landscape.z>0. && uv.z==0. && uv.w<0.) {
            vec3 local=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
            vec2 world=(objects[h.objectID].current*vec4(local,1.)).xy;
            vec4 land=landscapeAt(world,d,ng,h.t,eyeRay);
            // Erasure exposes the soil's own colour, even under dark
            // grazing. A fully bare tread inherits no green vertex tint.
            rho=mix(rho,vec3(1.),land.a)*land.rgb;
            cover*=1.-land.a;
        }
        vec2 st1=b.tex.xy-a.tex.xy, st2=c.tex.xy-a.tex.xy;
        vec3 e1=rotation*(b.p.xyz-a.p.xyz),e2=rotation*(c.p.xyz-a.p.xyz);
        float det=st1.x*st2.y-st1.y*st2.x;
        vec3 du=(st2.y*e1-st1.y*e2)*sign(det);
        vec3 dv=(st1.x*e2-st2.x*e1)*sign(det);
        uint look=lookOf(objects[h.objectID].flags);
        if(look!=0u && a.tex.x>=LOOKS) {
            vec3 local=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
            mat4 place=objects[h.objectID].current;
            rho*=lookOfPiece(look,uv.xy,place[3].xyz,(place*vec4(local,1.)).xyz,n,
                             eyeRay?1.-smoothstep(25.,60.,h.t):0.);
            uv.xy+=lookShift(uv.xy,place[3].xyz);
        }
        Coating tile;
        if(uv.z==0. && uv.w<0. && frame.daylight.x<0.) {
            if(eyeRay)tile=terrainAt(uv.xy,cover,d,h.t,du,dv,det);
            else tile=terrainPair(uv.xy,cover,vec2(0.),vec2(0.));
        } else if(eyeRay && uv.z==0. && uv.w<0. && frame.daylight.x>0.) {
            tile=groundAt(uv,cover,groundSpan(d,h.t,du,dv,det));
        } else if(eyeRay && groove && sheet && frame.daylight.z>0.)
            tile=leafAt(uv,d,h.t,du,dv,det);
        else if(broad)
            tile=broadWater(uv,d,h.t,du,dv,det,eyeRay && frame.daylight.z>0.);
        else if(eyeRay && !groove && uv.w==0. && frame.daylight.z>0.)
            tile=surfaceAt(uv,d,h.t,du,dv,det);
        else tile=layerAt(footprint(uv),cover);
        turf=tile.turf;
        if(isEarth(a) && turf<1.) {
            vec3 local=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
            float clay=clayHere((objects[h.objectID].current*vec4(local,1.)).xy);
            float reach=eyeRay?eyePixel(d,h.t)/(.003*sqrt(max(.02,abs(dot(d,ng))))):0.;
            if(clay>0.)tile.colour=mix(tile.colour,clayed(tile.colour,reach),clay*(1.-turf));
        }
        rho=min(vec3(1.),rho*tile.colour);
        roughness*=tile.roughness;
        if(fabric!=0u) {
            // Only the camera is close enough to see threads, creases and crumbs.
            float pixel=eyeRay?eyePixel(d,h.t):1.;
            // The threads of silk are too fine to be told apart.
            if(eyeRay && dot(h.b,vec3(a.n.w,b.n.w,c.n.w))<SILK_COAT)
                rho=min(vec3(1.),rho*spunShade(fabric,uv.xy,d,ng,pixel,du,dv,det));
            if(eyeRay && fabric==LINEN_LAYER)n=surfaceNormal=creaseNormal(uv.xy,n,d,pixel,du,dv);
            soilFabric(fabric,uv.xy,pixel,dot(h.b,vec3(a.n.w,b.n.w,c.n.w)),tile.colour.g,rho,
                       roughness);
        }
        // A modeled thin surface still occludes a visibility ray. ORM.a
        // divides its diffuse energy between its two sides without a
        // coverage test. Legacy solid surfaces retain the default 255.
        if(sloped && uv.w==0.) {
            metal=tile.metal;
            transmit=tile.transmit;
        }
        vec3 tn=tile.normal;
        // A thin sheet has the same physical slopes seen from either side.
        // Both UV axes stay fixed when the oriented base normal changes sign.
        if(reversed && transmit>0.)tn.xy=-tn.xy;
        vec3 t=du-n*dot(n,du);
        if(abs(det)>1e-12 && dot(t,t)>1e-20){
            t=normalize(t);
            vec3 bt=cross(n,t);
            vec3 bumped=normalize(t*tn.x+bt*sign(dot(bt,dv))*tn.y+n*tn.z);
            if(groove || sloped)n=normalize(mix(n,bumped,smoothstep(.15,.35,dot(bumped,ng))));
            else if(dot(bumped,ng)>.15 && (sheet || dot(bumped,d)<-.01))n=bumped;
        }
    }
    if(sheet && !groove) {
        // Keep a mapped blade facing the viewer continuously through grazing
        // incidence. Snapping to the face normal can flip the lit hemisphere.
        float h=max(dot(ng,-d),1.e-8);
        float lift=max(0.,(min(.01,.95*h)-dot(n,-d))/h);
        n=normalize(n+ng*lift);
    }
    float spec=a.n.w*h.b.x+b.n.w*h.b.y+c.n.w*h.b.z,dry=roughness;
    if(broad)spec=waterMirror(dot(n,-d),roughness);
    if(fabric!=0u && spec>GILT_COAT) {
        fabric=0u;
        metal=1.;
    }
    if(contactMarks!=0u && !isInterface(a) && tint.w<.5) {
        if(materialLayer(objects[h.objectID].flags)==FLESH_LAYER) {
            fleshDetail(h,a,b,c,ng,n,rho,roughness,spec);
            fleshBlood(h,d,n,rho,roughness,spec,metal);
        } else applyMarks(h,a,b,c,d,eyeRay,transmit>0.?-1.:turf,ng,n,rho,roughness,spec,metal);
    }
    // He has been in the pond, and it runs down in what he wears. Above the
    // line to which he was in it he is dry, and he dries from there.
    if(fixedSun==0u && frame.soaked.y>0. && (objects[h.objectID].flags.w>>11u&7u)==1u) {
        // What stands on his head as a whole, such as a helmet, has its place in
        // the corners. No rest is kept for it.
        float up=h.b.x*a.p.z+h.b.y*b.p.z+h.b.z*c.p.z;
        if(isThread(h.tri) || (objects[h.objectID].flags.w&0x80000000u)!=0u)
            up=h.b.x*motionRest(corner(h.tri,0)).z+h.b.y*motionRest(corner(h.tri,1)).z
              +h.b.z*motionRest(corner(h.tri,2)).z;
        float below=1.-smoothstep(frame.soaked.x-.05,frame.soaked.x+.03,up);
        float soak=below*smoothstep(0.,.45,frame.soaked.y*1.45-.45*up/max(frame.soaked.x,.1));
        if(fabric!=0u) {
            soakFabric(fabric,soak,surfaceNormal,n,rho,roughness,spec);
            // It is full of water, which no rain does so soon.
            rho*=1.-.40*soak;
            roughness*=1.-.30*soak;
        } else if(materialLayer(objects[h.objectID].flags)==HAIR_LAYER) {
            // Water between the hairs swallows light and lays their scales
            // flat, so that they are dark and shine.
            rho*=1.-.58*soak;
            roughness*=1.-.42*soak;
        } else {
            rho*=1.-.12*soak;
            roughness*=1.-.42*soak;
        }
    }
#ifdef OUTDOOR_RAIN
    if(fabric!=0u && frame.storm.z>0.) {
        vec3 local=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
        vec2 chart=h.b.x*a.tex.xy+h.b.y*b.tex.xy+h.b.z*c.tex.xy;
        wetFabric(fabric,(objects[h.objectID].current*vec4(local,1.)).xyz,
                  objects[h.objectID].current[3].xyz,chart,surfaceNormal,n,rho,roughness,spec);
    } else if(frame.storm.z>0. && tint.w<.5 && !isInterface(a)) {
        vec3 local=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
        vec3 pos=(objects[h.objectID].current*vec4(local,1.)).xyz;
        vec3 up=normalize(vec3(-frame.fall.xy,1.));
        float face=dot(surfaceNormal,up);
        float amount=frame.storm.z*(surfaceNormal.z>.75?rainReached(pos):rainExposure(pos));
        amount*=sheet?.87:.11+.89*smoothstep(.02,.84,face);
        bool earth=isEarth(a);
        float porous=earth?mix(1.,.46,turf):sheet?.34:materialLayer(objects[h.objectID].flags)==SKIN_LAYER?.12:.71;
        float pool=0.;
        // Under the eaves it is wet however dry it is behind them.
        float under=surfaceNormal.z>.6 && h.t<26.?dripWater(pos):0.;
        amount=max(amount,under*frame.storm.z);
        if(earth && amount>.02 && turf<.93) {
            float pores=soilPores(pos);
            pool=soilFilm(pos,pores,amount,surfaceNormal.z,turf);
            pool=max(pool,.86*smoothstep(.35,.95,under)*(1.-turf)*smoothstep(.90,.97,surfaceNormal.z));
            amount*=.76+.24*pores;
            // A thin standing film smooths the soil's microrelief. Retain
            // the geometric normal for masking and ray offsets.
            vec3 film=vec3(0.,0.,1.);
            if(pool>.25)film=normalize(film+vec3(impactSlopes(pos,h.t)+dripSlopes(pos,h.t),0.));
            n=normalize(mix(n,film,.92*pool));
        }
#ifdef KNOWS_SURFACES
        // Tiles and stone carry the water off, straw drinks it. Wet stones are
        // far darker than dry ones, and the sky shows in them.
        if(eyeRay && !earth && !sheet && amount>.05 && a.tex.z>=0. && face>.25) {
            uint kind=surfaceLayer(uint(a.tex.z))&31u;
            bool hard=kind==STONE_KIND || kind==CERAMIC_KIND;
            if(hard || kind==WOOD_KIND) {
                porous*=hard?2.1:1.4;
                float shine=amount*smoothstep(.25,.75,face);
                // Tiles and slates are flat and lead the water between them. A
                // rock is not: it is wet all over, without streams.
                bool rock=kind==STONE_KIND && min(dot(a.n.xyz,b.n.xyz),dot(a.n.xyz,c.n.xyz))<.9995;
                if(face<.93 && !rock) {
                    // A roof is under water after the first minute, more or
                    // less of it makes no difference to how it shines.
                    shine=smoothstep(.05,.55,amount)*smoothstep(.22,.5,face);
                    vec2 runs;
                    n=roofRun(pos,normalize(mix(n,surfaceNormal,.8*shine)),h.t,runs);
                    roughness=mix(roughness,.07,shine*(.72+.28*max(runs.x,runs.y)));
                    spec=mix(spec,.055+.30*min(1.,runs.y),shine);
                    rho*=1.-.68*runs.x*shine;
                } else if(hard) {
                    roughness=mix(roughness,.20,.72*shine);
                    n=normalize(mix(n,surfaceNormal,.45*shine)+vec3(.6*impactSlopes(pos,h.t)*shine,0.));
                }
            }
        }
#endif
        rho*=1.-(1.-metal)*min(.65,.37*porous*amount+.19*pool);
        // Wet blades darken, but their differently tilted faces cannot
        // carry one continuous glossy film. Preserve the rough turf lobe
        // even when a whole patch is smaller than a pixel. Bare ground
        // and standing water retain their own reflections.
        float filmWeight=earth?amount*(1.-.88*turf):amount;
        // What is smoother than such a film already stays so.
        roughness=mix(roughness,max(min(.23,roughness),roughness*(sheet?.52:.63)),filmWeight);
        roughness=mix(roughness,.14,pool);
        spec=mix(spec,max(spec,earth?.051:.042),filmWeight);
        spec=mix(spec,.23,pool);
    }
#endif
    spec=mix(spec,1.,metal);
    float metalShare=metal>0.?metal/spec:0.;
    // The ground has flat faces as wide as a hand and wider. A sun that
    // stands only some degrees high would give each of them a shade of its
    // own. Light falls on the smooth surface through their corners instead.
    if(byHour() && isEarth(a))ng=surfaceNormal;
    // The VNDF and cosine proposals both use the geometric half-space
    // for V01. Only the numerator includes the two visible slopes.
    vec3 m=n;
    if(fabric!=0u) {
        bool silk=fabric==WOOL_LAYER && spec>SILK_COAT;
        fabricCoat(fabric,surfaceNormal,ng,-d,n,roughness,m,spec,metalShare);
        if(silk)goldThread(rho,roughness,spec,metalShare);
    }
    else if(sloped)m=normalize(mix(n,ng,smoothstep(.48,.67,roughness)));
    else if(groove)m=ng;
    else if(spec>0. && !isInterface(a))m=reflectionNormal(n,ng,-d);
    // Inside a collar or a sleeve the linen glows with the daylight on its
    // other side.
    if(fabric==LINEN_LAYER && !entering) {
        rho+=FLAX_THROUGH;
        transmit=luma(FLAX_THROUGH)/luma(rho);
    }
    vec4 film=vec4(0.);
    if(eyeRay && sloped) {
        uint layer=materialLayer(objects[h.objectID].flags);
        if(layer==SKIN_LAYER)skinSurface(h,a,b,c,d,n,dry,m,rho,roughness,spec,film);
        else if(layer==EYES_LAYER)eyeSurface(h,a,b,c,d,n,m,rho,roughness,spec,film);
    }
    vec3 axis=vec3(0.);
    if(a.tex.z==-1. && materialLayer(objects[h.objectID].flags)==HAIR_LAYER)
        axis=fibreShape(a,b,c,rotation,surfaceNormal,d,eyeRay?h.t:0.,n,m,ng,rho,transmit,metalShare);
    return Surface(n,m,ng,rho,spec,max(.01,sq(roughness)),transmit,metalShare,groove,sloped,axis,film);
}

Surface materialAt(Hit h,Vertex a,vec3 d,bool eyeRay,out bool entering,out float roughness) {
    float unused;
    vec2 unusedUV;
    Vertex b,c;
    loadFace(h,a,b,c);
    return materialAt(h,a,b,c,d,eyeRay,entering,roughness,unused,unusedUV);
}

Surface material(Hit h,Vertex a,vec3 d,out bool entering,out float roughness) {
    return materialAt(h,a,d,false,entering,roughness);
}

mat3 basis(vec3 n) {
    vec3 x=normalize(cross(abs(n.z)<.99?vec3(0,0,1):vec3(0,1,0),n));
    return mat3(x,cross(n,x),n);
}
// Isotropic GGX visible normal sampling in the local normal frame.
vec3 visibleNormal(vec3 wo,float a,vec2 xi){
    vec3 v=normalize(vec3(wo.xy*a,wo.z));
    float len2=dot(v.xy,v.xy);
    vec3 t=len2>0.?vec3(-v.y,v.x,0)/sqrt(len2):vec3(1,0,0);
    vec2 p=sqrt(xi.x)*vec2(cos(2.*PI*xi.y),sin(2.*PI*xi.y));
    p.y=mix(sqrt(max(0.,1.-p.x*p.x)),p.y,.5*(1.+v.z));
    vec3 m=t*p.x+cross(v,t)*p.y+v*sqrt(max(0.,1.-dot(p,p)));
    return normalize(vec3(a*m.xy,max(0.,m.z)));
}
