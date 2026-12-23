layout(set=1,binding=3,rgba16f) readonly uniform image2D reconstructed;
#include "sky_coverage.glsl"
#include "sparks.glsl"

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
    hdr=withSparks(hdr,vec2(p),vec2(size));
    srgb=toDisplay(rainFilm(hdr,uint(p.y*size.x+p.x)));
    return true;
}
