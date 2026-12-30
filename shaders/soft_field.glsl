// The first small picture for soft.glsl. Before the includer comes softTap(), the
// colour of a pixel for the screen, and how large that screen is.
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
    float flame=uintBitsToFloat(counts[i].w);
    float far=flame>0.?flame:hitInfo[i].z==0u?1.e4:guide[i].w;
    float disc=softDisc(far);
    counts[i]=uvec4(floatBitsToUint(.25*light),flame>0. && disc==0.?SOFT_FLAME:floatBitsToUint(disc));
}
