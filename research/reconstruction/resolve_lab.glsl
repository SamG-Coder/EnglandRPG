// Compute in scene units. Only sr_display (or the offline scorer) applies exposure.
#ifndef FUSED
#include "frame.glsl"
#endif
layout(set=1,binding=0,rgba16f) readonly uniform image2D sourceFilm;
layout(set=1,binding=2,rg16f) readonly uniform image2D velocity;
#if METHOD == 0
layout(set=1,binding=4,rgba16f) writeonly uniform image2D result;
#else
#if METHOD == 1
#define PAIR 5
#define TAGS 9
#else
#ifdef FUSED
#define PAIR 4
#define TAGS 6
#else
#define PAIR 7
#define TAGS 11
#endif
#endif
layout(set=1,binding=PAIR,rgba16f) uniform image2D result;
layout(set=1,binding=PAIR+1,rgba16f) uniform image2D alternate;
layout(set=1,binding=TAGS,rgba32ui) uniform uimage2D meta0;
layout(set=1,binding=TAGS+1,rgba32ui) uniform uimage2D meta1;
#endif

ivec2 bounded(ivec2 p) { return clamp(p,ivec2(0),ivec2(frame.film.xy)-1); }
vec3 sampleAt(ivec2 p) { return imageLoad(sourceFilm,bounded(p)).rgb; }

// Interpolating cubic, with local bounds to suppress lobes around emitters.
vec4 coeff(float t) {
    float u=1.-t;
    return vec4(-t*u*u, 2.-5.*t*t+3.*t*t*t, 2.-5.*u*u+3.*u*u*u, -u*t*t)*.5;
}
vec3 spatial(vec2 at) {
    ivec2 q=ivec2(floor(at));
    vec4 x=coeff(fract(at.x)),y=coeff(fract(at.y));
    vec3 c=vec3(0.),lo=vec3(65504.),hi=vec3(0.);
    for(int j=0;j<4;j++)for(int i=0;i<4;i++) {
        vec3 a=sampleAt(q+ivec2(i-1,j-1));
        if(i>=1 && i<=2 && j>=1 && j<=2) { lo=min(lo,a); hi=max(hi,a); }
        c+=a*(x[i]*y[j]);
    }
    return clamp(c,lo,hi);
}

#if METHOD > 0
bool odd() { return (frame.mode.z&1u)!=0u; }
vec4 oldColor(ivec2 p) { return odd()?imageLoad(result,p):imageLoad(alternate,p); }
uvec4 oldHit(ivec2 p) { return odd()?imageLoad(meta0,p):imageLoad(meta1,p); }
void finishPixel(ivec2 p,vec3 color,float mass,uvec4 hit) {
    vec4 c=vec4(clamp(color,vec3(0.),vec3(64000.)),mass);
#ifdef FUSED
    temporalPixel=c;
#endif
    if(odd()) {imageStore(alternate,p,c);imageStore(meta1,p,hit);}
    else {imageStore(result,p,c);imageStore(meta0,p,hit);}
}

struct Current { vec3 rgb,low,high; float weight; };
Current currentAt(vec2 at,ivec2 center) {
    vec3 sum=vec3(0.),lo=vec3(65504.),hi=vec3(0.);
    float total=0.;
    for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++) {
        ivec2 q=center+ivec2(i,j);
        vec3 c=sampleAt(q);
        lo=min(lo,c);hi=max(hi,c);
        vec2 d=vec2(q)-at;
#if METHOD == 1
        float w=exp2(-4.0*dot(d,d));
#else
        // A footprint comparable to an output pixel. Carry its actual support
        // into future frames instead of giving a missed sample a full vote.
        float w=exp2(-10.0*dot(d,d));
#endif
        total+=w; sum+=c*w;
    }
#if METHOD == 1
    return Current(sum/total,lo,hi,1.);
#else
    return Current(sum/total,lo,hi,total);
#endif
}

#if REVISION >= 2
// Estimate parallax over the current 3x3 footprint. A translation common
// to both sides of an edge can transport a coverage fraction intact.
float spreadAt(ivec2 p,vec2 center) {
    float r=0.;
    for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++) {
        vec2 d=imageLoad(velocity,bounded(p+ivec2(i,j))).xy-center;
        r=max(r,dot(d,d));
    }
    return sqrt(r);
}

// Avoid repeated tent filtering in a pan. Limit negative cubic lobes to
// the four central taps and do not extrapolate across a visibility break.
vec3 sharpHistory(vec2 uv,ivec2 extent) {
    ivec2 q=ivec2(floor(uv));
    vec4 x=coeff(fract(uv.x)),y=coeff(fract(uv.y));
    vec3 s=vec3(0.),lo=vec3(65504.),hi=vec3(0.);
    for(int j=0;j<4;j++)for(int i=0;i<4;i++) {
        vec3 v=oldColor(clamp(q+ivec2(i-1,j-1),ivec2(0),extent-1)).rgb;
        if(i>=1 && i<=2 && j>=1 && j<=2) { lo=min(lo,v); hi=max(hi,v); }
        s+=v*(x[i]*y[j]);
    }
    return clamp(s,lo,hi);
}
#endif
vec4 historyAt(vec2 uv,ivec2 extent,uvec4 hit,vec4 g,vec2 mv,float spread) {
    if(frame.mode.y==0u)return vec4(0.);
    vec3 sum=vec3(0.);
    float mass=0.;
    vec2 f=fract(uv);
    for(int k=0;k<4;k++) {
        ivec2 offset=ivec2(k&1,k>>1);
        ivec2 q=ivec2(floor(uv))+offset;
        if(any(lessThan(q,ivec2(0)))||any(greaterThanEqual(q,extent)))continue;
        uvec4 prev=oldHit(q);
        vec2 w=mix(1.-f,f,vec2(offset));
        float valid=w.x*w.y;
        float z=uintBitsToFloat(hit.y);
        bool match=prev.x==hit.z && abs(uintBitsToFloat(prev.y)-z)<=.02*z+.0005;
#if METHOD == 2
#if REVISION >= 2
        if(!match && spread>.48)continue;
        if(!match && (hit.z&GLASS)!=0u && length(mv)>.2)continue;
        if(match && spread>.48 && hit.z!=0u && dot(unpackSnorm4x8(prev.w).xyz,g.xyz)<.65)valid*=.4;
#else
        // Jitter alone can switch ownership at silhouettes. Retain the
        // coverage integral if both layers are stationary in screen space.
        vec2 previousMotion=unpackHalf2x16(prev.z);
        if(!match && max(length(mv),length(previousMotion))>.04)continue;
        if(match && hit.z!=0u && dot(unpackSnorm4x8(prev.w).xyz,g.xyz)<.65)valid*=.4;
#endif
#else
        if(!match)continue;
#endif
        vec4 old=oldColor(q);
        float support=old.a*valid;
        sum+=old.rgb*support;
        mass+=support;
    }
#if REVISION >= 2
    if(spread<=.48 && mass>0. && length(mv)>.015)return vec4(sharpHistory(uv,extent),mass);
#endif
    return vec4(sum/max(.00001,mass),mass);
}
#endif

#ifdef FUSED
void reconstructPixel() {
#else
void main() {
#endif
    ivec2 p=ivec2(gl_GlobalInvocationID.xy);
    ivec2 extent=imageSize(result);
    if(any(greaterThanEqual(p,extent)))return;
    vec2 scale=vec2(frame.film.xy)/vec2(extent);
    vec2 at=(vec2(p)+.5)*scale-frame.jitter.xy;
#if METHOD == 0
    imageStore(result,p,vec4(spatial(at),1.));
#else
    ivec2 q=bounded(ivec2(floor(at+.5)));
    uint i=indexOf(uvec2(q));
    uvec4 h=hitInfo[i];
    vec4 g=guide[i];
    vec2 mv=imageLoad(velocity,q).xy;
    vec2 material=unpackHalf2x16(h.w);
    Current c=currentAt(at,q);
    float spread=0.;
#if REVISION >= 2
    spread=spreadAt(q,mv);
#endif
    vec4 old=historyAt(vec2(p)+mv/scale,extent,h,g,mv,spread);
    float mass=old.w;
#if METHOD == 1
    old.rgb=clamp(old.rgb,c.low,c.high);
    mass=min(mass,7.);
#else
    // Preserve rough signals on their physical surface. Polished virtual
    // motion already comes from sr_input. Shorten confidence for layered
    // motion, and for changes outside this neighbourhood's radiance span.
#if REVISION >= 2
    float cap=mix(9.,2.7,smoothstep(.015,.35,length(mv)));
    if(spread>.48)cap=min(cap,1.2);
    if((h.z&GLASS)!=0u && length(mv)>.04) cap=.25;
    if(material.y>.2 && material.x<.35 && length(mv)>.2)cap=min(cap,1.8);
#else
    float cap=4.5;
    if((h.z&(GLASS|LEAF))!=0u && length(mv)>.04)cap=1.;
    if(material.y>.2 && material.x<.35 && length(mv)>.2)cap=min(cap,1.4);
#endif
    vec3 clipped=clamp(old.rgb,c.low,c.high);
    float err=luma(abs(old.rgb-clipped))/(.0002+luma(c.rgb)+luma(old.rgb));
    mass=min(mass,cap)*(1.-smoothstep(.08,.48,err));
    old.rgb=mix(old.rgb,clipped,smoothstep(.02,.35,err));
#if REVISION >= 3
    // A moving emitter or occluder changes illumination even on surfaces
    // with perfect geometric reprojection. Measure local illumination in
    // both frames. Compare a low frequency residual, then keep only the
    // compatible part of the older detail. A hard cut always has zero mass.
    float transport=max(32.*frame.change.y,1.5*frame.change.z);
    float reactive=smoothstep(.025,.23,transport);
    if(frame.climate.y>0. && frame.change.w>0.) {
        float hot=luma(abs(sampleAt(q)-finalImage[i].rgb));
        float glow=hot/(.00004+luma(sampleAt(q)));
        reactive=max(reactive,smoothstep(.01,.5,glow));
    }
    if(mass>.0 && reactive>.0) {
        vec3 now=vec3(0.),before=vec3(0.);
        ivec2 prev=ivec2(floor(vec2(p)+mv/scale+.5));
        for(int j=-1;j<=1;j++)for(int n=-1;n<=1;n++) {
            ivec2 offset=ivec2(n,j);
            now+=sampleAt(q+offset);
            before+=oldColor(clamp(prev+ivec2(round(vec2(offset)/scale)),ivec2(0),extent-1)).rgb;
        }
        vec3 ratio=(now+.00001)/(before+.00001);
        float distanceY=abs(luma(now)-luma(before))/(.0001+luma(now)+luma(before));
        float activeFraction=reactive*smoothstep(.025,.17,distanceY);
        vec3 adapted=clamp(old.rgb*clamp(ratio,vec3(.45),vec3(2.2)),c.low,c.high);
        old.rgb=mix(old.rgb,adapted,activeFraction);
        mass=min(mass,mix(cap,.35,reactive));
        mass*=1.-activeFraction*smoothstep(.12,.48,distanceY);
    }
#endif
    if(mass<.02) {
#if REVISION >= 2
        // Fill holes with a wider, positive kernel when no credible sample
        // survives. Do not give this preview a full sample's future mass.
        vec3 s=vec3(0.);
        float w=0.;
        for(int j=-1;j<=1;j++)for(int n=-1;n<=1;n++) {
            ivec2 tap=q+ivec2(n,j);
            vec2 d=vec2(tap)-at;
            float t=exp2(-3.7*dot(d,d));
            s+=sampleAt(tap)*t; w+=t;
        }
        c.rgb=s/w;
#else
        c.rgb=mix(spatial(at),c.rgb,smoothstep(.2,.8,c.weight));
#endif
    }
#endif
    vec3 rgb=mix(c.rgb,old.rgb,mass/(mass+c.weight));
    uvec4 meta=uvec4(h.z,floatBitsToUint(g.w),packHalf2x16(mv),packSnorm4x8(vec4(g.xyz,0.)));
    finishPixel(p,rgb,mass+c.weight,meta);
#endif
}
