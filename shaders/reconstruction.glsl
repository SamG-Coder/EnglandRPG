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
};
layout(std430,set=0,binding=14) readonly buffer Last { History old[]; };
layout(std430,set=0,binding=15) buffer Current { History records[]; };
layout(std430,set=0,binding=16) buffer First { Signal ping[]; };
layout(std430,set=0,binding=17) buffer Second { Signal pong[]; };

vec3 demod(uint i) {return max(albedo[i].rgb,vec3(.025));}
vec3 directBase(uint i){
    return albedo[i].rgb * (frame.emission.rgb/max(1.e-20,luma(frame.emission.rgb)));
}
float variance(vec2 p){return max(0.,p.y-p.x*p.x);}
float variance(vec4 v){float y=luma(v.rgb);return max(0.,v.w-y*y);}
bool passthrough(uint id){return id==0u || (id&LAMP)!=0u;}
vec3 oldDirection(vec2 pixel) {
    vec2 uv=(pixel+frame.jitter.zw)*2./vec2(frame.film.xy)-1.;
    return normalize(frame.oldForward.xyz+uv.x*frame.oldRight.xyz-uv.y*frame.oldUp.xyz);
}
