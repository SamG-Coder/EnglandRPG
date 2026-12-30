// The small picture for soft.glsl. Before the includer comes softTap(), the
// colour of a pixel for the screen, and how large that screen is.
#define SOFT_FIELD
#include "soft.glsl"

void main() {
    ivec2 at=ivec2(gl_GlobalInvocationID.xy);
    if(!inBounds(at))return;
    ivec2 size=softSize();
    // Around the point that this pixel has seen. Four of the screen lie there.
    vec2 p=(vec2(at)+frame.jitter.xy)*vec2(size)/vec2(frame.film.xy);
    ivec2 base=ivec2(floor(p-.5));
    vec3 light=vec3(0.);
    for(int k=0;k<4;k++)light+=softLight(softTap(clamp(base+ivec2(k&1,k>>1),ivec2(0),size-1)));
    uint i=indexOf(uvec2(at));
    float far=hitInfo[i].z==0u?1.e4:guide[i].w;
    counts[i]=floatBitsToUint(vec4(.25*light,softDisc(far,size)));
}
