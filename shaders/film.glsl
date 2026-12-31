layout(set=1,binding=3,rgba16f) readonly uniform image2D reconstructed;
#include "sky_coverage.glsl"
#include "sparks.glsl"
#include "show.glsl"

// The smoke of a display before what is seen here, and the haze that it lights.
vec3 throughSmoke(vec3 hdr,vec2 p,vec2 size) {
    if(!showing())return hdr;
    vec2 film=(p+.5)*vec2(frame.film.xy)/size-frame.jitter.xy;
    ivec2 at=clamp(ivec2(floor(film+.5)),ivec2(0),ivec2(frame.film.xy)-1);
    float far=guide[indexOf(uvec2(at))].w;
    vec4 air=showAir(ShowTable(frame.show.xy),(p+.5)/size,far>0.?far:AIR_FAR);
    return hdr*air.a+air.rgb;
}

// Part of the light of a sun in the picture spreads over all of it inside a
// lens, as in an eye. By the general formula of the CIE for the glare of a
// small source, its two terms for angles of one to thirty degrees. What stands
// before the sun covers a share of its disc. C
vec3 lensVeil(vec2 p,vec2 size) {
    if(frame.lens.x<=0. || frame.daylight.w<=0.)return vec3(0.);
    vec3 sun=normalize(frame.lightCenter.xyz);
    float ahead=dot(sun,frame.forward.xyz)/dot(frame.forward.xyz,frame.forward.xyz);
    if(ahead<=.05)return vec3(0.);
    vec2 at=vec2(dot(sun,frame.right.xyz)/dot(frame.right.xyz,frame.right.xyz),
                -dot(sun,frame.up.xyz)/dot(frame.up.xyz,frame.up.xyz))/ahead;
    vec2 edge=smoothstep(vec2(1.),vec2(.94),abs(at));
    if(edge.x*edge.y<=0.)return vec3(0.);
    vec2 middle=(.5*at+.5)*size;
    float wide=.0044*.5*size.x/(length(frame.right.xyz)*ahead);
    float open=0.;
    for(int k=0;k<12;k++) {
        float a=2.39996*float(k);
        vec2 q=middle+wide*sqrt((float(k)+.5)/12.)*vec2(cos(a),sin(a));
        vec3 c=imageLoad(reconstructed,clamp(ivec2(q),ivec2(0),ivec2(size)-1)).rgb;
        open+=smoothstep(6.,24.,dot(c,vec3(.2126,.7152,.0722)))/12.;
    }
    if(open<=0.)return vec3(0.);
    vec2 uv=2.*(p+.5)/size-1.;
    vec3 d=normalize(frame.forward.xyz+uv.x*frame.right.xyz-uv.y*frame.up.xyz);
    float degrees_=max(57.29578*acos(clamp(dot(d,sun),-1.,1.)),.8);
    float spread=(10./degrees_+5.)/(degrees_*degrees_);
    return solarRadiance(frame.eye.xyz)*(SUN_OMEGA*frame.lens.x*open*edge.x*edge.y*spread);
}

bool readFilm(out ivec2 p,out ivec2 size,out vec3 srgb) {
    p=ivec2(gl_GlobalInvocationID.xy);
    size=imageSize(reconstructed);
    // Uniform across the workgroup. Partial edge groups must finish the
    // shared hit-tag fetch and the probes before dropping out-of-bounds
    // lanes.
    bool supplement=(frame.streaming.y==4u || frame.streaming.y==8u)
                 && live() && frame.mode.w==0u && frame.daylight.w>0.;
    ivec2 samplePixel,localPixel;
    if(supplement)skyFootprint(size,samplePixel,localPixel);
    bool inside=all(lessThan(p,size));
    vec3 hdr=inside?imageLoad(reconstructed,p).rgb:vec3(0.);
    if(supplement)hdr=resolveSky(inside && skyCutout(localPixel),p,size,samplePixel,hdr);
    if(!inside)return false;
    hdr=withSparks(hdr,vec2(p),vec2(size))+lensVeil(vec2(p),vec2(size));
    hdr=throughSmoke(hdr,vec2(p),vec2(size));
    srgb=toDisplay(rainFilm(hdr,uint(p.y*size.x+p.x)));
    return true;
}
