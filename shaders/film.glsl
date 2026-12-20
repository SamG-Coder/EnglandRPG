layout(set=1,binding=3,rgba16f) readonly uniform image2D reconstructed;
#include "sky_coverage.glsl"

bool readFilm(out ivec2 p,out ivec2 size,out vec3 srgb) {
    p=ivec2(gl_GlobalInvocationID.xy);
    size=imageSize(reconstructed);
    // Uniform across the workgroup. Partial edge groups must finish the
    // shared hit-tag fetch before dropping out-of-bounds lanes.
    bool supplement=(frame.streaming.y==4u || frame.streaming.y==8u)
                 && live() && frame.mode.w==0u && frame.daylight.w>0.;
    ivec2 samplePixel,localPixel;
    if(supplement)skyFootprint(size,samplePixel,localPixel);
    if(any(greaterThanEqual(p,size)))return false;
    vec3 hdr=imageLoad(reconstructed,p).rgb;
    if(supplement && skyCutout(localPixel))
        hdr=resolveSky(p,size,samplePixel,hdr);
    srgb=toDisplay(rainFilm(hdr,uint(p.y*size.x+p.x)));
    return true;
}
