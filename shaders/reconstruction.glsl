// Raw colour remains untouched. Filter irradiance and the glossy remainder
// separately so a mottled albedo is restored at full resolution after filtering.
struct History {
    vec4 geom;              // world shading normal and ray distance
    uvec4 meta;             // part, albedo/roughness, lengths, distance or -reflected ID/spec
    vec4 diffuse, specular;  // linear RGB, second luminance moment
    vec4 direct;             // direct irradiance, its second moment, age, local support
};
struct Signal {
    vec4 diffuse, specular;  // w is variance of the mean
    vec2 direct;             // direct irradiance and variance of the mean
    uvec2 notes;             // history lengths with two flags, reflected footprint
};
// The wavelet passes need three facts from the wide history and reflection
// records. They travel in the eight bytes that would otherwise pad a signal.
// Lengths are positive half floats, which leaves both sign bits free.
const uint COATLESS=0x8000u,UNLIT=0x80000000u;
vec2 historyLengths(Signal s) { return unpackHalf2x16(s.notes.x&~(COATLESS|UNLIT)); }
layout(std430,set=0,binding=14) readonly buffer Last { History old[]; };
layout(std430,set=0,binding=15) buffer Current { History records[]; };
// A reflected part is kept by its number, with a minus, in half a float. That
// holds every whole number up to 2048, and no scene has more parts (PARTS in
// src/scene.rs). No part has a fraction, so these two stand for a path that
// met nothing and for a pixel without one.
const float MISSED_PATH=-.5;
// Read this stable record in coverage. The reflection scratch storage
// can be reused by canopy probes in other workgroups by that point.
const float NO_COAT_PATH=-.25;
bool noGlossAtPrimary(uint i){
    return unpackHalf2x16(records[i].meta.w).x==NO_COAT_PATH;
}
layout(std430,set=0,binding=16) buffer First { Signal ping[]; };
layout(std430,set=0,binding=17) buffer Second { Signal pong[]; };

// A bark pigment can be darker than the general reconstruction floor.
// Use its own safe denominator both here and when evaluating wood probes.
const float BARK_FLOOR=.005;
// For broad illumination reflected by the outer wall, separate a
// bounded projected hemisphere factor from the measured irradiance.
// It cancels on a patch with uniform normals. The light still comes
// entirely from this frame's path estimates and valid history.
float barkFacing(vec3 n) {
    if(frame.proposal.z<=0.)return 1.;
    vec3 axis=normalize(cross(frame.lightU.xyz,frame.lightV.xyz));
    return 1.+1.*max(0.,dot(n,axis));
}
#include "fabric_guide.glsl"
vec3 demod(uint i) {
    uint tag=hitInfo[i].z;
    bool bark=tag!=0u && (tag&LEAF)==0u && objects[objectNumber(tag)-1u].flags.x!=0u;
    return max(albedo[i].rgb,vec3(bark?BARK_FLOOR:.025))*clothFacing(i).y;
}
vec3 directBase(uint i){
    return albedo[i].rgb * (frame.emission.rgb/max(1.e-20,luma(frame.emission.rgb)))*clothFacing(i).x;
}
float variance(vec2 p){return max(0.,p.y-p.x*p.x);}
float variance(vec4 v){float y=luma(v.rgb);return max(0.,v.w-y*y);}
bool passthrough(uint id){return id==0u || (id&LAMP)!=0u;}
vec3 oldDirection(vec2 pixel) {
    vec2 uv=(pixel+frame.jitter.zw)*2./vec2(frame.film.xy)-1.;
    return normalize(frame.oldForward.xyz+uv.x*frame.oldRight.xyz-uv.y*frame.oldUp.xyz);
}
