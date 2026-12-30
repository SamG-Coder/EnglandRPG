// Values are scene-linear for unit weather strength. All directions are
// world aligned. The table covers the full hemisphere, not the view cone.
const float SKY_TAU=6.28318530718;
// The solar disc subtends a half-angle of 0.004675 radians. Sampling
// 1-cos(theta) directly preserves precision near the axis.
const float SUN_WIDTH=.0000109277926;
const float SUN_OMEGA=SKY_TAU*SUN_WIDTH;
const uvec2 AIR_SIZE=uvec2(256,96);
const uvec2 SKY_SIZE=uvec2(2048,640);
const uint SKY_BEGIN=AIR_SIZE.x*AIR_SIZE.y;
const uint SHADE_BEGIN=SKY_BEGIN+SKY_SIZE.x*SKY_SIZE.y;
const uint SHADE_SIZE=512u;
const float SHADE_EXTENT=8192.;
layout(std430,set=0,binding=23) buffer Atmosphere {vec4 skyData[];};
#include "rain.glsl"
// Power of the sun that the village was built under.
const vec3 OLD_SUN=vec3(18000.,15250.,12000.);
// The air as the moon lights it, for the hours of the living village.
const uint MOON_BEGIN=RAIN_BEGIN+3u*uint(RAIN_SIDE)*uint(RAIN_SIDE);

vec4 weatherLookup(uint base,uvec2 size,vec2 st,bool wrap) {
    vec2 xy=st*vec2(size)-.5;
    ivec2 p=ivec2(floor(xy));
    vec2 f=fract(xy);
    ivec2 last=ivec2(size)-1;
    uvec2 a=uvec2(clamp(p,ivec2(0),last)),b=uvec2(clamp(p+1,ivec2(0),last));
    if(wrap) {
        a.x=uint((p.x+int(size.x))%int(size.x));
        b.x=(a.x+1u)%size.x;
    }
    uint low=base+size.x*a.y, high=base+size.x*b.y;
    return mix(mix(skyData[low+a.x],skyData[low+b.x],f.x),
               mix(skyData[high+a.x],skyData[high+b.x],f.x),f.y);
}
vec3 skyClear(float h,float mu) {
    vec2 uv=sqrt(clamp(vec2(.5-.5*mu,h),vec2(0.),vec2(1.)));
    return weatherLookup(0u,AIR_SIZE,uv,false).rgb;
}
vec3 skyMoonlit(float h,float mu) {
    vec2 uv=sqrt(clamp(vec2(.5-.5*mu,h),vec2(0.),vec2(1.)));
    return weatherLookup(MOON_BEGIN,AIR_SIZE,uv,false).rgb;
}
// The night sky glows a little by itself, most near the horizon.
vec3 nightGlow(float h) {
    return frame.night.x*.3*vec3(.75,.95,1.25)*(1.+1.2*exp(-4.*h));
}
// The air without clouds this high over the horizon in the direction d.
vec3 clearSky(vec3 d,float h) {
    vec3 sun=byHour()?frame.sunSky.xyz:normalize(frame.lightCenter.xyz);
    vec3 sky=skyClear(h,dot(sun,d));
    if(byHour())sky+=skyMoonlit(h,dot(frame.moonSky.xyz,d))+nightGlow(h);
    return sky;
}
vec3 skyDirection(uvec2 cell) {
    vec2 angles=(vec2(cell)+.5)/vec2(SKY_SIZE)*vec2(SKY_TAU,.25*SKY_TAU);
    return vec3(cos(angles.y)*vec2(cos(angles.x),sin(angles.x)),sin(angles.y));
}
vec4 skyDome(vec3 d) {
    float a=dot(d.xy,d.xy)>1.e-14?atan(d.y,d.x):0.;
    vec2 uv=vec2(fract(a/SKY_TAU),asin(clamp(d.z,0.,1.))*4./SKY_TAU);
    return weatherLookup(SKY_BEGIN,SKY_SIZE,uv,true);
}
vec3 daylight(vec3 d) {
    if(frame.daylight.w==0.)return vec3(0.);
    return skyDome(d).rgb*frame.daylight.w*mix(.13,1.,smoothstep(-.10,.001,d.z));
}
// What the clouds let through from beyond them.
float skyOpen(vec3 d) {
    return d.z>0.?skyDome(d).w:0.;
}

// Project the actual origin of the connection along the solar axis to
// the height datum. Camera and reflected rays use the same cloud shade.
float skyTransmission(vec3 p) {
    if(frame.daylight.w<=0.)return 1.;
    vec3 sun=normalize(frame.lightCenter.xyz);
    vec2 uv=(p.xy-p.z*sun.xy/max(sun.z,.01))/SHADE_EXTENT+.5;
    return weatherLookup(SHADE_BEGIN,uvec2(SHADE_SIZE),uv,false).x;
}
vec2 roomInterval(RoomBounds room,vec3 d,float distanceM) {
    vec3 halfSize=room.halfSize.xyz;
    vec3 eye=room.eye.xyz;
    vec3 direction=roomLocal(room,d);
    // Parallel rays have an unbounded slab interval when inside and
    // no interval when outside. Avoid multiplying zero by infinity.
    vec3 rcp=mix(vec3(-1.),vec3(1.),greaterThanEqual(direction,vec3(0.)))/
             max(abs(direction),vec3(1.e-8));
    vec3 a=(-halfSize-eye)*rcp, b=(halfSize-eye)*rcp;
    vec3 lo=min(a,b), hi=max(a,b);
    float entry=max(0.,max(lo.x,max(lo.y,lo.z)));
    float exitT=min(distanceM,min(hi.x,min(hi.y,hi.z)));
    return vec2(entry,exitT);
}
// Remove only the contiguous indoor segment. Overlap between adjacent
// bays counts once. A distant view through an opening still sees air.
float outdoorRange(vec3 d,float distanceM) {
    uint count=frame.reconstruction.x;
    if(count==0u)return distanceM;
    RoomBounds primary=frame.rooms[0];
    vec2 span=roomInterval(primary,d,distanceM);
    if(span.y<=span.x)return distanceM;
    for(uint pass=1u;pass<count;pass++) {
        vec2 before=span;
        for(uint i=1u;i<count;i++) {
            vec2 r=roomInterval(frame.rooms[i],d,distanceM);
            if(r.x<=span.y && r.y>=span.x)
                span=vec2(min(span.x,r.x),max(span.y,r.y));
        }
        if(span==before)break;
    }
    vec3 margin=primary.halfSize.xyz-abs(primary.eye.xyz);
    float fade=smoothstep(-1.2,0.,min(margin.x,min(margin.y,margin.z)));
    return distanceM-fade*(span.y-span.x);
}
// What a long way through rain adds is the light of the clouds behind it, so a
// hill fades into the sky over it and never stands out brighter than that. It
// is the mean of a wide piece of it, for one edge of a cloud would draw a
// stripe down the hill.
vec3 rainVeil(vec3 d) {
    float turn=dot(d.xy,d.xy)>1.e-14?atan(d.y,d.x):0.;
    float rise=clamp(d.z,0.,.6)+.035;
    float flat_=sqrt(1.-rise*rise);
    vec3 sum=vec3(0.);
    for(int k=-2;k<=2;k++) {
        float a=turn+.17*float(k);
        sum+=skyDome(vec3(flat_*cos(a),flat_*sin(a),rise)).rgb;
    }
    return min(rainHorizon(),.2*sum);
}
vec3 airlight(vec3 surface,vec3 d,float distanceM) {
    if(frame.daylight.w<=0. || distanceM<=18.)return surface;
    distanceM=outdoorRange(d,distanceM);
    if(distanceM<=18.)return surface;
    vec3 horizon=clearSky(d,.0)*frame.daylight.w;
    vec3 transmittance=exp(-.001*(1.-frame.stands.w)*(distanceM-18.)*vec3(.086,.105,.143));
    if(frame.storm.x>0.) {
        // In a shower the scattering colour must come from the same
        // overcast hemisphere that illuminates and reflects in the ground.
        // A long air path sees diffuse sky over a wide range of angles.
        // A single sharp cloud sample would project a stripe down a hill.
        horizon=mix(horizon,rainVeil(d)*frame.daylight.w,smoothstep(.0,.85,frame.storm.x));
        float haze=.00019*frame.storm.x+.0017*frame.storm.y;
        transmittance*=exp(-haze*(distanceM-18.));
    }
    return mix(horizon,surface,transmittance);
}

vec3 sunDirection(vec2 u) {
    vec3 axis=normalize(frame.lightCenter.xyz);
    vec3 right=normalize(frame.lightU.xyz-axis*dot(frame.lightU.xyz,axis));
    vec3 up=cross(axis,right);
    float q=u.x*SUN_WIDTH;
    float a=u.y*SKY_TAU;
    return (1.-q)*axis+sqrt(q*(2.-q))*(cos(a)*right+sin(a)*up);
}
// Preserve the solid-angle-integrated power at the site origin
// when replacing the finite rectangle with the distant sun.
float discShare() {
    vec3 center=frame.lightCenter.xyz;
    vec3 area=4.*cross(frame.lightU.xyz,frame.lightV.xyz);
    float projected=max(0.,dot(-normalize(center),area));
    return projected/(SUN_OMEGA*dot(center,center));
}
vec3 solarRadiance(vec3 p) {
    return discShare()*frame.emission.rgb*skyTransmission(p);
}
// The sun lights the moon from its side. All of the moon's light comes from
// that part of the disc.
float moonFace(vec3 d) {
    vec3 axis=frame.moonSky.xyz;
    vec3 off=d-axis*dot(d,axis);
    float r2=min(1.,dot(off,off)/(2.*SUN_WIDTH));
    vec3 n=off/sqrt(2.*SUN_WIDTH)-axis*sqrt(1.-r2);
    return smoothstep(-.04,.12,dot(n,frame.sunSky.xyz))/max(frame.moonDisc.w,.03);
}
vec3 solarDisc(vec3 p,vec3 d) {
    vec3 delta=d-normalize(frame.lightCenter.xyz);
    bool lamp=dot(delta,delta)<2.*SUN_WIDTH;
    vec3 disc=lamp?solarRadiance(p):vec3(0.);
    if(byHour()) {
        vec3 off=d-frame.moonSky.xyz;
        if(dot(off,off)<2.*SUN_WIDTH) {
            // While the sun is the lamp, the moon is only something to see.
            if(!lamp)disc=discShare()*OLD_SUN*frame.moonDisc.rgb*(frame.daylight.w*skyOpen(d));
            disc*=moonFace(d);
        }
    }
    return disc;
}
