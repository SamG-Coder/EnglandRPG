// Appended to the offline transport kernel, replacing its film-writing main.
// Only the output patch is writable. Correct view-dependent scattering uses
// the direction back to the real eye, including for accepted parallel hits.
#ifdef FUSED
#define flow velocity
layout(set=1,binding=3,rgba16f) writeonly uniform image2D corrected;
#else
layout(set=1,binding=2,rg16f) readonly uniform image2D flow;
layout(set=1,binding=7,rgba16f) readonly uniform image2D primaryA;
layout(set=1,binding=8,rgba16f) readonly uniform image2D primaryB;
#if PARALLEL
layout(set=1,binding=14,rgba16f) writeonly uniform image2D corrected;
#else
layout(set=1,binding=13,rgba16f) writeonly uniform image2D corrected;
#endif
#endif

vec3 planeRay(vec2 xy,vec2 size) {
    vec2 uv=2.*xy/size-1.;
    return frame.forward.xyz+uv.x*frame.right.xyz-uv.y*frame.up.xyz;
}

vec2 projectEye(vec3 v,vec2 size) {
    vec3 x=frame.right.xyz, y=frame.up.xyz;
    vec2 clip=vec2(dot(v,x)/dot(x,x),-dot(v,y)/dot(y,y))/dot(v,frame.forward.xyz);
    return (clip+1.)*.5*size;
}

// Select a two-input-pixel margin around mobile or optically expensive
// surfaces, without screen-space boxes, part names or replay keys.
float focusDepth(ivec2 center) {
    float best=1.e20;
    float range=0.;
    for(int j=-2;j<=2;++j)for(int k=-2;k<=2;++k) {
        ivec2 q=center+ivec2(k,j);
        if(!inBounds(q))continue;
        uint i=indexOf(uvec2(q));
        uvec4 h=hitInfo[i];
        vec2 rs=unpackHalf2x16(h.w);
        bool rigid=(h.z&RIGID)!=0u;
        bool optical=(h.z&GLASS)!=0u || (rs.y>.75 && rs.x<.55);
        if(!rigid && !optical)continue;
#ifndef FUSED
        if(length(imageLoad(flow,q).xy)<.075)continue;
#endif
        float dist=float(j*j+k*k);
        if(dist>=best)continue;
        vec3 d=planeRay(vec2(q)+frame.jitter.xy,vec2(frame.film.xy));
        range=guide[i].w/length(d);
        best=dist;
    }
    return range;
}

// A 32x32 local orthographic camera. Shift the ray origin in the image
// plane so its parallel beam and the perspective ray meet at the guide's Z.
// Re-focus once when the first surface lands outside the sample footprint.
bool parallelSample(vec2 pixel,vec2 size,vec3 axis,vec3 desired,float z,out vec3 direction) {
    for(int iter=0;iter<2;iter++) {
        vec3 offset=(desired-axis)*z;
        Hit probe;
        if(!trace(frame.eye.xyz+offset,normalize(axis),10000.,false,probe))return false;
        vec3 v=offset+normalize(axis)*probe.t;
        z=dot(v,frame.forward.xyz);
        if(z<=EPS)return false;
        vec2 actual=projectEye(v,size);
        if(any(notEqual(floor(actual),floor(pixel))) || distance(actual,pixel)>.16)continue;
        // Parallel rays can see around an occluder. Require the actual
        // perspective eye to see the same triangle at the projected point.
        Hit witness;
        vec3 back=normalize(v);
        if(!trace(frame.eye.xyz,back,10000.,false,witness) ||
           hitKey(witness)!=hitKey(probe) || abs(witness.t-length(v))>.0005*z)return false;
        firstHit=probe;
        firstHit.t=length(v);
        direction=back;
        return true;
    }
    return false;
}

void outputPixel(ivec2 p,vec4 c) {
    imageStore(corrected,p,c);
#ifdef FUSED
    uint width=uint(imageSize(corrected).x);
    vec3 hdr=unpackFilm(c).rgb;
    vec3 srgb=legendAt(uvec2(p),width,toDisplay(hdr));
    encoded[uint(p.y)*width+uint(p.x)]=packUnorm4x8(vec4(frame.config.w!=0u?srgb.bgr:srgb,1.));
#endif
}

void main() {
    ivec2 p=ivec2(gl_GlobalInvocationID.xy);
    ivec2 extent=imageSize(corrected);
    if(any(greaterThanEqual(p,extent)))return;
    vec2 size=vec2(extent);
    ivec2 center=ivec2(floor((vec2(p)+.5)*vec2(frame.film.xy)/size-frame.jitter.xy+.5));
#ifdef FUSED
    reconstructPixel();
    vec3 base=unpackFilm(temporalPixel).rgb;
#else
    vec3 base=(frame.mode.z&1u)!=0u?imageLoad(primaryB,p).rgb:imageLoad(primaryA,p).rgb;
#endif
    float z=frame.mode.w==0u?focusDepth(center):0.;
    if(z<=0.) {
        outputPixel(p,vec4(base,0.));
        return;
    }

    vec3 axis=planeRay(floor(vec2(p)/32.)*32.+16.,size);
    uint id=uint(p.y*extent.x+p.x);
    rays=uvec4(0);
    branches=1u;
    vec3 sum=vec3(0.);
    float moment=0.;
    uint accepted=0u;
#ifdef FUSED
    // Keep a zoomed-in patch from scaling quadratically in total work.
    float pitch=2.*length(frame.right.xyz)*z/size.x;
    uint side=pitch>.002?16u:(pitch>.001?8u:(pitch>.0005?4u:2u));
    uint n=side*side;
#else
    const uint side=16u;
    const uint n=side*side;
#endif
    for(uint k=0u;k<n;++k) {
        state=scramble(id^scramble(frame.mode.z+0x6441de9bu)^scramble(k+0xb53e13b5u));
        vec2 xy=vec2(p)+(vec2(k%side,k/side)+random2())/float(side);
        vec3 desired=planeRay(xy,size);
        vec3 d=normalize(desired);
        branch=0u;
#if PARALLEL
        vec3 projected;
        if(parallelSample(xy,size,axis,desired,z,projected)) {
            d=projected;
            // The engine uses this slot to start a continuation from
            // an existing hit. One path per stratum, no branch splitting.
            branch=1u;
            ++accepted;
        }
#endif
        vec4 highlight,flame;
        float visible;
        vec3 c=radiance(id,k+1u,frame.eye.xyz,d,highlight,visible,flame);
        c=c*flame.a+flame.rgb;
        sum+=c;
        moment+=sq(luma(c));
    }
    vec3 estimate=sum/float(n);
    float energy=luma(estimate);
    float variance=max(0.,moment/float(n)-energy*energy)/float(n-1u);
    // Limit takeover by a single high-variance specular path.
    float relative=variance/sq(.0005+energy);
    float trust=1./(1.+8.*relative);
    vec3 rgb=mix(base,estimate,trust);
    // Alpha is diagnostic only. 0 = untouched, 1 + count otherwise.
    outputPixel(p,vec4(clamp(rgb,vec3(0.),vec3(64000.)),1.+float(accepted)));
}
