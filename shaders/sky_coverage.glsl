// Presentation-only coverage for a bright sky behind perforated foliage.
// This never feeds transport, the NGX input, motion vectors or history.
#include "daylight.glsl"
const float EPS=.000025;
uvec4 rays;
#include "visibility.glsl"

// At or below native input resolution, eight consecutive display pixels
// span at most eight nearest input samples. Pad by two on each side.
shared uint skyTags[12*12];
void skyFootprint(ivec2 size,out ivec2 samplePixel,out ivec2 localPixel) {
    vec2 scale=vec2(frame.film.xy)/vec2(size);
    vec2 origin=vec2(gl_WorkGroupID.xy*8u);
    vec2 start=(origin+.5)*scale-frame.jitter.xy+.5;
    ivec2 first=ivec2(floor(start));
    localPixel=ivec2(floor(fract(start)+vec2(gl_LocalInvocationID.xy)*scale));
    localPixel=clamp(localPixel,ivec2(0),ivec2(7));
    ivec2 last=ivec2(frame.film.xy)-1;
    samplePixel=clamp(first+localPixel,ivec2(0),last);
    for(uint i=gl_LocalInvocationIndex;i<144u;i+=64u) {
        ivec2 q=clamp(first+ivec2(i%12u,i/12u)-2,ivec2(0),last);
        uint tag=hitInfo[indexOf(uvec2(q))].z;
        bool leaf=(tag&LEAF)!=0u && objects[objectNumber(tag)-1u].flags.x!=0u;
        skyTags[i]=tag==0u?1u:(leaf?2u:0u);
    }
    barrier();
}

bool skyCutout(ivec2 localPixel) {
    // A narrow two-by-two gate repeatedly changes state under camera jitter
    // even at fixed wind. The gate selects work, never estimates visibility.
    int k=localPixel.x+12*localPixel.y;
    uint tags=0u;
    for(int y=0;y<5;y++,k+=12)
        tags|=skyTags[k]|skyTags[k+1]|skyTags[k+2]|skyTags[k+3]|skyTags[k+4];
    return tags==3u;
}

// Fixed, centred sets in display-pixel coordinates. No camera jitter or
// frame index here. Every probe sees the current acceleration structure.
const vec2 skyOffsets[4]=vec2[4](
    vec2(.125,.375),vec2(.375,.875),vec2(.625,.125),vec2(.875,.625));
// One sample per row and column, paired about the centre. The central
// samples cover small gaps in a canopy without a ring of empty space.
const vec2 stratifiedSky[8]=vec2[8](
    vec2(-7,-3),vec2(-5,7),vec2(-3,1),vec2(-1,-5),
    vec2(1,5),vec2(3,-1),vec2(5,-7),vec2(7,3));

vec3 resolveSky(ivec2 p,ivec2 size,ivec2 samplePixel,vec3 hdr) {
    vec2 pitch=2./vec2(size);
    vec2 film=(vec2(p)+.5)*pitch-1.;
    vec3 centre=frame.forward.xyz+film.x*frame.right.xyz-film.y*frame.up.xyz;
    // Diffuse, weather-dependent sky only. Never synthesise sunlight.
    vec3 sky=daylight(normalize(centre));
    float bright=luma(sky), value=luma(hdr);
    if(bright<=1.e-6 || value>=.95*bright)return hdr;

    // Response is relative to the sky radiance along this ray, independent
    // of display exposure, tone curve, tree species and scene coordinates.
    float lo=value,hi=value;
    const ivec2 crossOffsets[4]=ivec2[4](ivec2(-1,0),ivec2(1,0),ivec2(0,-1),ivec2(0,1));
    for(int j=0;j<4;j++) {
        ivec2 q=clamp(p+crossOffsets[j],ivec2(0),size-1);
        float y=luma(imageLoad(reconstructed,q).rgb);
        lo=min(lo,y);
        hi=max(hi,y);
    }
    float weight=smoothstep(.03,.18,(hi-lo)/bright)*(1.-smoothstep(.55,.95,value/bright));
    if(weight<=0.)return hdr;

    rays=uvec4(0);
    uint openCount=0u;
    for(uint j=0u;j<frame.streaming.y;j++) {
        vec2 dx=(frame.streaming.y==8u?stratifiedSky[j]/16.:skyOffsets[j&3u]-.5)*pitch;
        vec3 d=normalize(centre+dx.x*frame.right.xyz-dx.y*frame.up.xyz);
        Hit h;
        if(!trace(frame.eye.xyz,d,10000.,false,h))openCount++;
        else if(objects[h.objectID].flags.x==0u) {
            // An intervening roof, glass or any non-foliage surface needs
            // its own shaded solution. Leave that display pixel alone.
            openCount=0u;
            break;
        }
    }
    // Counter captures only. Several output pixels can address one input.
    if(frame.streaming.w!=0u)atomicAdd(counts[indexOf(uvec2(samplePixel))].w,rays.x);
    if(openCount==0u)return hdr;
    vec3 floorLight=sky*(float(openCount)/float(frame.streaming.y));
    return hdr+.25*weight*max(vec3(0.),floorLight-hdr);
}
