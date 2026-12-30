// Common scene visibility for transport, motion probes and silhouette coverage.
layout(set=0,binding=1) uniform accelerationStructureEXT world;
struct Vertex { vec4 p, n, tint, tex; };
bool isPond(Vertex a) { return a.tex.z>=0. && a.tex.w>1.; }
// Its corners have the speed in the place of a roughness, see flowSlopes.
bool runs(Vertex a) { return isPond(a) && a.p.w>0.; }
bool isInterface(Vertex a) { return a.tex.z==-2. || a.tex.w>1.; }
// The ground of a village, soil and turf in one mesh.
bool isEarth(Vertex a) { return a.tex.z==0. && a.tex.w<0.; }

// Unmapped shells may specify the medium on the positive side of each
// boundary. A closed window defaults to air on both sides. A curved lens
// in contact with a fluid has a different exit and return interface.
float exteriorIOR(Vertex a) {
    return a.tex.z==-2. && a.tex.y==0. && a.tex.x>1. ? a.tex.x : 1.;
}
layout(std430,set=0,binding=3) readonly buffer Indices { uint indices[]; };
layout(std430,set=0,binding=4) readonly buffer Maps { uint texels[]; };
// The archive addresses stay absolute when a paired ground prefix is
// represented by images. All other records and table entries keep their IDs.
layout(constant_id=1) const uint omittedWords=0u;
uint mapWord(uint word) { return texels[word-omittedWords]; }
vec3 bary(vec2 b) {return vec3(1.-b.x-b.y,b);}
#include "hair.glsl"
#include "bodies.glsl"
#include "corners.glsl"
layout(std430,set=0,binding=2) readonly buffer Vertices { Corner verts[]; };
uint corner(int tri,int k) {
    if(isThread(tri))return THREAD|(3u*threadPiece(tri)+uint(k));
    uint id=faceCorner(uint(tri),uint(k));
    return isBody(tri)?BODY|id:id;
}
#include "vertex_pages.glsl"
// TreeGen TGE1 stores colour, normal and ORM in adjacent RGBA8 planes.
// Filter colour in linear space. Preserve alpha and all material data as-is.
// The highest bit in the width of a record marks one without a third plane.
// The alpha of its colours is the roughness (scene/fold.rs).
const uint FOLDED=0x80000000u;
ivec2 mapSize(uint off) { return ivec2(mapWord(off)&~FOLDED,mapWord(off+1u)); }
struct Footprint { uvec4 taps; vec2 f; uint stride; bool folded; };
// A repeated opaque footprint can cross either seam by at most one
// texel. The two neighbours independently wrap 0 and size-1.
Footprint opaqueFootprint(vec2 uv,uint off,ivec2 size) {
    vec2 p=fract(uv)*vec2(size)-.5;
    ivec2 lo=ivec2(floor(p));
    ivec2 hi=lo+1;
    lo=mix(lo,size-1,lessThan(lo,ivec2(0)));
    hi=mix(hi,ivec2(0),greaterThanEqual(hi,size));
    ivec4 xy=ivec4(lo,hi);
    return Footprint(off+2u+uvec4(xy.xzxz+xy.yyww*size.x),fract(p),uint(size.x*size.y),false);
}

Footprint footprintAt(vec4 uv,uint off) {
    uint wide=mapWord(off);
    ivec2 size=ivec2(wide&~FOLDED,mapWord(off+1u));
    if(uv.w<=0.) {
        Footprint fp=opaqueFootprint(uv.xy,off,size);
        fp.folded=(wide&FOLDED)!=0u;
        return fp;
    }
    vec2 p=clamp(uv.xy,0.,1.)*vec2(size)-.5;
    ivec4 xy=ivec4(floor(p).xyxy)+ivec4(0,0,1,1);
    xy=clamp(xy,ivec4(0),size.xyxy-1);
    return Footprint(off+2u+uvec4(xy.xzxz+xy.yyww*size.x),fract(p),uint(size.x*size.y),false);
}
Footprint footprint(vec4 uv) { return footprintAt(uv,uint(uv.z)); }
#if defined(SHARED_SRGB) && !defined(RAYGEN)
// A path can shade several textured hits. Decode the 256 possible
// colour codes once for the 8 by 8 group, including partial tiles.
shared float linear8[256];
void prepareColour() {
    uint i=gl_LocalInvocationIndex;
    vec4 t=unpackUnorm4x8(0xc0804000u+0x01010101u*i);
    vec4 v=mix(pow((t+.055)/1.055,vec4(2.4)),t/12.92,lessThanEqual(t,vec4(.04045)));
    linear8[i]=v.x;
    linear8[i+64u]=v.y;
    linear8[i+128u]=v.z;
    linear8[i+192u]=v.w;
    barrier();
}
#endif
vec4 decodeMap(uint p,bool colour) {
    vec4 t=unpackUnorm4x8(p);
#if defined(SHARED_SRGB) && !defined(RAYGEN)
    if(colour)t.rgb=vec3(linear8[p&255u],linear8[(p>>8)&255u],linear8[(p>>16)&255u]);
#else
    if(colour)t.rgb=mix(pow((t.rgb+.055)/1.055,vec3(2.4)),t.rgb/12.92,lessThanEqual(t.rgb,vec3(.04045)));
#endif
    return t;
}
vec4 fetchMap(uint i,bool colour) { return decodeMap(mapWord(i),colour); }
vec4 samplePlane(Footprint fp,uint layer,bool colour) {
    uvec4 k=fp.taps+layer*fp.stride;
    return mix(mix(fetchMap(k.x,colour),fetchMap(k.y,colour),fp.f.x),
               mix(fetchMap(k.z,colour),fetchMap(k.w,colour),fp.f.x),fp.f.y);
}
float coverageWeight(vec3 b,Vertex a,Vertex v,Vertex w) {
    return a.tex.w<0.?clamp(-1.-dot(b,vec3(a.tex.w,v.tex.w,w.tex.w)),0.,1.):0.;
}
bool covered(int tri,vec3 b) {
    vec4 uv=loadVertex(corner(tri,0)).tex;
    if(uv.z<0. || uv.w<=0. || uv.w>1.)return true;
    uv.xy=b.x*uv.xy+b.y*loadVertex(corner(tri,1)).tex.xy+b.z*loadVertex(corner(tri,2)).tex.xy;
    return samplePlane(footprint(uv),0u,false).w>=.43;
}
struct Hit { float t; int tri; int objectID; vec3 b; };
// The other two corners of the face that a ray met. A thread has no corners.
// It gets all three on a face around the place of the hit.
void loadFace(Hit h,inout Vertex a,out Vertex b,out Vertex c) {
    if(isThread(h.tri))loadThread(threadPiece(h.tri),threadSide(h.b),a,b,c);
    else {
        b=loadVertex(corner(h.tri,1));
        c=loadVertex(corner(h.tri,2));
    }
}
// The W channel of a mapped interface normal carries the signed water
// column in metres, packed by holding_pond.shoal_weight. A legacy zero
// means open water. The extra range above the lip preserves interpolation.
float bedDepth(float packedDepth) { return .30-.40*packedDepth; }
float openWater(float packedDepth) {
    return smoothstep(.002,.115,bedDepth(packedDepth));
}

// The waves of somebody in the water, see renderer::Ripples.
#extension GL_EXT_buffer_reference_uvec2 : require
layout(buffer_reference,std430,buffer_reference_align=4) readonly buffer WaterSlopes { uint data[]; };
const int WATER_ROW=256;
const float WATER_CELL=.05;
vec2 waterSlopes(vec2 p) {
    vec2 at=(p-uintBitsToFloat(frame.ripples.zw))/WATER_CELL;
    ivec2 cell=ivec2(floor(at));
    if(any(lessThan(cell,ivec2(1))) || any(greaterThan(cell,ivec2(WATER_ROW-2))))return vec2(0.);
    // Smooth over three cells, so that no mirror image has a corner.
    vec2 f=at-vec2(cell),low=.5*(1.-f)*(1.-f),high=.5*f*f;
    vec2 share[3]=vec2[3](low,1.-low-high,high);
    WaterSlopes water=WaterSlopes(frame.ripples.xy);
    vec2 sum=vec2(0.);
    for(int y=0;y<3;y++)for(int x=0;x<3;x++) {
        ivec2 q=cell+ivec2(x,y)-1;
        sum+=share[x].x*share[y].y*unpackSnorm2x16(water.data[q.y*WATER_ROW+q.x]);
    }
    return 2.*sum;
}
// Slopes of ripples whose crests lie across x, but for a turn. often says how
// many charts of them go into one along the stream and across it.
vec2 crests(vec2 p,vec2 often,float turn,uint band,float plane) {
    float c=cos(turn),s=sin(turn);
    mat2 chart=mat2(c,-s,s,c);
    vec2 g=samplePlane(footprint(vec4(often*(chart*p),plane,0.)),band,false).rg*2.-1.;
    return (g*vec2(1.,often.y/often.x))*chart;
}
// Slopes of running water in metres along the stream and across it. Its chart
// lies along the stream, and its corners say in the place of a roughness how
// many metres a second it runs there. Short waves ride with it in two copies
// that start again in turn, so soon that quick water beside slow water cannot
// draw them out into streaks. Over a shallow bed others stand still.
vec2 flowSlopes(vec2 p,float speed,float column,float plane,float t) {
    const float span=.7,wide=2.14;
    float quick=smoothstep(.15,1.05,speed),total=0.;
    // Nowhere do they all lie the same way.
    p+=.013*sin(vec2(dot(p,vec2(9.,23.)),dot(p,vec2(19.,-11.))));
    vec2 ride=vec2(0.);
    for(uint k=0u;k<2u;k++) {
        float turn=t/span+.5*float(k),part=fract(turn),weight=1.-abs(2.*part-1.);
        float cycle=mod(floor(turn),64.)+.5*float(k),lean=1.1*(fract(cycle*.618)-.5);
        float gone=speed*(part-.5)*span/wide;
        vec2 other=vec2(.37,.61)*cycle;
        ride+=weight*(.30*crests(p-vec2(.8*gone,0.)+other.yx,vec2(.55,.32),-.5*lean,0u,plane)
            +.95*crests(p-vec2(gone,0.)+other,vec2(1.15,.50),lean,1u,plane)
            +1.15*crests(p-vec2(1.25*gone,0.)+other.yx,vec2(1.10,.46),.25-lean,2u,plane));
        total+=weight*weight;
    }
    ride*=mix(.34,1.25,quick)/sqrt(total);
    float shallow=smoothstep(.23,.75,speed)*(1.-.75*smoothstep(.07,.22,column));
    vec2 sway=p+.004*sin(vec2(5.1,3.7)*t+17.*p.yx);
    vec2 stand=1.2*crests(sway,vec2(1.45,.62),.38,1u,plane)+1.3*crests(sway,vec2(.92,.40),-.31,2u,plane);
    return ride+shallow*stand;
}
// A lake or a wide river is one sheet that goes out of sight. Three copies of
// its map of waves go different ways, so that no pattern comes again. Longer
// waves go faster: parts of the map in a second.
const vec2 BROAD_AXIS[3]=vec2[3](vec2(1.,0.),vec2(.9336,-.3584),vec2(.9211,.3894));
const float BROAD_RATE[3]=float[3](1.,1.379,.613);
const vec2 BROAD_GOING[3]=vec2[3](vec2(.0207,-.0358),vec2(.0262,-.0410),vec2(.0150,-.0292));
const vec3 BROAD_SHARE=vec3(.60,.50,.6245);
// Only where there is one do the programs hold any of this.
layout(constant_id=8) const uint wideWater=0u;
bool isBroad(int part) { return wideWater!=0u && materialLayer(objects[part].flags)==WATER_LAYER; }
// Their slopes where one can look into the water, and small ripples on them
// that are finer than the map.
vec2 broadSlopes(vec2 uv,float plane) {
    vec2 steep=vec2(0.);
    for(uint k=0u;k<3u;k++) {
        mat2 turn=mat2(BROAD_AXIS[k],vec2(-BROAD_AXIS[k].y,BROAD_AXIS[k].x));
        vec2 at=BROAD_RATE[k]*(uv*turn)-frame.climate.x*BROAD_GOING[k]+.37*float(k);
        steep+=BROAD_SHARE[k]*(turn*(samplePlane(footprint(vec4(at,plane,0.)),1u,false).rg*2.-1.));
    }
    const mat2 aside=mat2(.8829,.4695,-.4695,.8829);
    vec2 fine=5.3*(uv*aside)-frame.climate.x*vec2(.036,-.062);
    return steep+.42*(aside*(samplePlane(footprint(vec4(fine,plane,0.)),1u,false).rg*2.-1.));
}
// Out there nobody looks into it any more, and what throws back the sky is a
// surface like any other, with the smaller waves in its roughness. More and
// more specks of the water belong to it, and over the shallows they begin
// farther away, so that no line is seen. From here on the corners of such a
// speck are those of that surface.
void sheetFromAfar(Hit h,inout Vertex a,inout Vertex b,inout Vertex c,vec3 d) {
    if(wideWater==0u)return;
    if(!isPond(a) || !isBroad(h.objectID) || dot(cross(b.p.xyz-a.p.xyz,c.p.xyz-a.p.xyz),d)>=0.)return;
    vec3 p=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
    float column=dot(h.b,vec3(a.n.w,b.n.w,c.n.w));
    float reach=mix(13.,34.,smoothstep(0.,.45,column));
    uvec2 speck=uvec2(ivec2(floor(p.xy/.045)));
    uint pick=speck.x*0x9e3779b9u^speck.y*0x85ebca6bu;
    pick=(pick^(pick>>15))*0x2c1b3c6du;
    pick=(pick^(pick>>12))*0x297a2d39u;
    if(smoothstep(reach,3.4*reach,distance(p,frame.eye.xyz))<=float(pick>>8)/16777216.)return;
    // Deep water gives back hardly any light of its own. The bed still shows
    // through the shallows.
    vec3 bed=vec3(.36,.30,.235)*exp(-2.2*a.tint.rgb*max(0.,bedDepth(column)))*smoothstep(0.,.4,column);
    vec3 own=vec3(.050,.049,.044)+bed;
    a.tint=b.tint=c.tint=vec4(own,0.);
    a.n.w=b.n.w=c.n.w=.02;
    a.tex.w=b.tex.w=c.tex.w=0.;
}
// Three travelling slope bands. Pull the sampled gradients back through
// each chart rotation and the long-wave distortion. These keep the waves
// attached to the world without a common repeat direction or grid.
vec3 pondNormal(Hit h,Vertex a,Vertex b,Vertex c,vec3 n,vec3 ng,vec3 d) {
    vec2 p=h.b.x*a.tex.xy+h.b.y*b.tex.xy+h.b.z*c.tex.xy;
    float t=frame.climate.x;
    const vec2 axis[3]=vec2[3](vec2(.9922,.1247),vec2(.9048,-.4259),vec2(.8354,.5496));
    const vec2 velocity[3]=vec2[3](vec2(.31,.092),vec2(.169,-.105),vec2(.076,.104));
    const float rate[3]=float[3](1.,1.143,1.217);
    const vec2 dx=vec2(1.41,.98),dy=vec2(-.77,1.65);
    vec2 phase=vec2(dot(p,dx),dot(p,dy))-vec2(.36,.27)*t;
    vec2 q=p+.11*sin(phase);
    vec2 steep=vec2(0.);
    bool broad=isBroad(h.objectID);
    // The roughness that no water has says how fast it runs, 1 for 2.5 m/s.
    // That of a broad sheet is for those who see it from afar.
    float flow=broad?0.:2.5*dot(h.b,vec3(a.p.w,b.p.w,c.p.w));
    float column=bedDepth(dot(h.b,vec3(a.n.w,b.n.w,c.n.w)));
    if(broad)steep=broadSlopes(p,a.tex.z);
    else if(flow>0.) {
        vec2 u=b.tex.xy-a.tex.xy,v=c.tex.xy-a.tex.xy;
        vec2 along=((b.p.xy-a.p.xy)*v.y-(c.p.xy-a.p.xy)*u.y)*sign(u.x*v.y-v.x*u.y);
        along/=max(length(along),1.e-9);
        steep=mat2(along,vec2(-along.y,along.x))*flowSlopes(p,flow,column,a.tex.z,t);
    } else for(uint k=0u;k<3u;k++) {
        mat2 chart=mat2(axis[k],vec2(-axis[k].y,axis[k].x));
        vec2 coord=chart*q*rate[k]-t*velocity[k];
        vec4 field=samplePlane(footprint(vec4(coord,a.tex.z,0.)),k,false);
        steep+=.125*((field.rg*2.-1.)*chart);
    }
    if(flow<=0. && !broad) {
        vec2 bend=.11*cos(phase)*steep;
        steep+=bend.x*dx+bend.y*dy;
    }
#ifdef OUTDOOR_RAIN
    steep*=1.-.39*frame.storm.y;
    if(frame.storm.y>0. && h.t<20.) {
        vec3 local=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
        vec3 pos=(objects[h.objectID].current*vec4(local,1.)).xyz;
        steep+=impactSlopes(pos,h.t)*rainExposure(pos)+dripSlopes(pos,h.t);
    }
#endif
    float amplitude=flow>0.?mix(.35,1.,smoothstep(.0,.05,column)):mix(.12,1.,smoothstep(.0,.19,column));
#ifdef OUTDOOR_RAIN
    // Puddles and gutters are not still while it pours into them.
    amplitude=min(1.,amplitude+.55*frame.storm.y);
#endif
    vec2 lean=steep*(amplitude*n.z);
    if(fixedSun==0u && frame.ripples.x!=0u) {
        vec3 local=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
        lean-=n.z*waterSlopes((objects[h.objectID].current*vec4(local,1.)).xy);
    }
    vec3 w=normalize(n+vec3(lean,0.));
    if(broad) {
        // One looks across a wide water so flat that many a wave would throw
        // the light down. The next one throws it up again.
        vec3 up=reflect(d,w);
        float low=dot(up,ng);
        return low>.004?w:normalize(up+(max(-low,.004)-low)*ng-d);
    }
    // Do not reflect across the wrong side of the actual interface.
    float clear=dot(reflect(d,w),ng);
    return normalize(mix(ng,w,smoothstep(.0,.06,clear)));
}
int triangleBase(int custom,int part) {
    if(custom!=0xffffff)return custom;
    return int(objects[part].flags.z>>1u);
}
// Parts that share a structure follow each other in the object table.
#define hitPart(q,committed) (rayQueryGetIntersectionInstanceIdEXT(q,committed)+ \
                              rayQueryGetIntersectionGeometryIndexEXT(q,committed))
// Different placements share a BLAS and therefore the same triangle IDs.
ivec2 hitKey(Hit hit) { return ivec2(hit.objectID,hit.tri); }
// What the next rays can meet. Only those of the lens leave something out:
// whoever stands right before it (UNSEEN in accel.rs).
uint beheld=0xffu;
// Some cards hang on a bad ray. Test the bits lest the compiler assume it is finite.
bool isNumber(vec3 v) {
    const uint most=0x7f800000u;
    return all(notEqual(floatBitsToUint(v)&uvec3(most),uvec3(most)));
}

bool query(vec3 o,vec3 d,float nearT,float farT,bool shadow,ivec2 skip,out Hit hit){
    if(shadow)rays.y++;else rays.x++;
    if(!isNumber(o) || !isNumber(d))return false;
    rayQueryEXT q;
    uint flags=shadow?gl_RayFlagsTerminateOnFirstHitEXT:gl_RayFlagsNoneEXT;
    if(skip.x>=0)flags|=gl_RayFlagsNoOpaqueEXT;
#ifdef LISTENER_PROBE
    uint instanceMask=frame.soles[0].w>0.?0x5fu:0xffu;
#elif defined(FIXED_ONLY)
    const uint instanceMask=0x40u;
#else
    uint instanceMask=beheld;
#endif
    rayQueryInitializeEXT(q,world,flags,instanceMask,o,nearT,d,farT);
    while(rayQueryProceedEXT(q)){
        // A round thread is a candidate of a kind of its own.
        if(roundHair!=0u ||
           rayQueryGetIntersectionTypeEXT(q,false)==gl_RayQueryCandidateIntersectionTriangleEXT){
            int part=hitPart(q,false);
            int tri=hitFace(
                triangleBase(rayQueryGetIntersectionInstanceCustomIndexEXT(q,false),part),
                rayQueryGetIntersectionPrimitiveIndexEXT(q,false));
            bool thread=isThread(tri);
            vec3 b=thread?vec3(0.):bary(rayQueryGetIntersectionBarycentricsEXT(q,false));
            if(ivec2(part,tri)!=skip && (thread || covered(tri,b)))rayQueryConfirmIntersectionEXT(q);
        }
    }
    if(rayQueryGetIntersectionTypeEXT(q,true)==gl_RayQueryCommittedIntersectionNoneEXT)return false;
    hit.objectID=hitPart(q,true);
    hit.tri=hitFace(
        triangleBase(rayQueryGetIntersectionInstanceCustomIndexEXT(q,true),hit.objectID),
        rayQueryGetIntersectionPrimitiveIndexEXT(q,true));
    if(!shadow){
        hit.t=rayQueryGetIntersectionTEXT(q,true);
        hit.b=bary(rayQueryGetIntersectionBarycentricsEXT(q,true));
        // On a thread the first of the two tells how far along its piece.
        if(isThread(hit.tri))
            hit.b=threadPoint(hit.tri,hit.b.y,rayQueryGetIntersectionObjectRayOriginEXT(q,true)+
                              hit.t*rayQueryGetIntersectionObjectRayDirectionEXT(q,true));
    }
    return true;
}

bool traceFrom(vec3 o,vec3 d,float nearT,float farT,bool shadow,out Hit hit) {
    return query(o,d,nearT,farT,shadow,ivec2(-1),hit);
}

bool trace(vec3 o,vec3 d,float farT,bool shadow,out Hit hit){
    return traceFrom(o,d,EPS,farT,shadow,hit);
}

// After rounding, long triangles can block light leaving their own
// surface. If and only if the source primitive won, re-test the entire
// segment with all candidates visible to the shader. Omit only that exact
// instance and triangle pair. Every other occluder still counts.
bool occluded(vec3 p,vec3 wi,float r,Hit source) {
    Hit blocker;
    // At the outdoor emitter, one float step can be larger than the
    // entire room-scale endpoint offset. Leave the final few steps clear.
    float end=r-max(2.*EPS,frame.daylight.w>0.?r*1.e-6:0.);
    if(!trace(p,wi,end,true,blocker))return false;
    if(hitKey(blocker)!=hitKey(source))return true;
    return query(p,wi,EPS,end,true,hitKey(source),blocker);
}

// Only the preview uses the spare albedo channel as a chart guide.
// Pack in [1,2] so the float remains normal throughout half conversion.
vec2 chart(Hit h,Vertex a) {
    if(a.tex.z<0. || a.tex.w>0.)return vec2(0.);
    vec2 uv=h.b.x*a.tex.xy+h.b.y*loadVertex(corner(h.tri,1)).tex.xy+h.b.z*loadVertex(corner(h.tri,2)).tex.xy;
    return 1.+clamp(uv,0.,1.);
}
vec2 primaryChart(uint i) { return unpackHalf2x16(floatBitsToUint(albedo[i].w)); }
