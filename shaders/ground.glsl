// Outdoor rays can span a long strip of ground even a few metres ahead.
// Integrate elongated primary footprints along the projected chart axis.
// Offline accumulation and indirect hits retain the original source.
struct Coating {
    vec3 colour;
    vec3 normal;
    float roughness;
};

Coating layerAt(Footprint fp,float cover) {
    return Coating(sampleLayer(fp,0u,true,cover).rgb,
                   2.*sampleLayer(fp,1u,false,cover).rgb-1.,
                   sampleLayer(fp,2u,false,cover).g);
}

Coating blendLayers(Coating a,Coating b,float w) {
    return Coating(mix(a.colour,b.colour,w),mix(a.normal,b.normal,w),mix(a.roughness,b.roughness,w));
}

float surfaceSpan(vec3 d,float t,vec3 du,vec3 dv,float det,vec2 size,out vec4 shape) {
    // Compute the largest singular value of the texel-to-screen
    // derivative. The reciprocal is the smaller singular value of
    // the ray footprint. du and dv include a common factor abs(det).
    vec3 forward=frame.forward.xyz;
    float cosView=max(1.e-4,dot(forward,d));
    vec3 u=du-d*(dot(du,forward)/cosView);
    vec3 v=dv-d*(dot(dv,forward)/cosView);
    // Equivalent to dividing the two columns by their source width
    // and height, with a common factor W*H for numerical headroom.
    u*=size.y;
    v*=size.x;
    float x=dot(u,u),y=dot(v,v),z=dot(u,v);
    float major=.5*(x+y+sqrt((x-y)*(x-y)+4.*z*z));
    // The short eigenvector of the projected chart points along the long
    // texel footprint. Choose the better conditioned row. Its sign cancels
    // between symmetric taps. The projected area is the singular-value
    // product, stable even when the two columns are nearly parallel.
    vec2 axis=x>=y?vec2(-z,major-y):vec2(major-x,-z);
    shape=vec4(axis,major,abs(dot(forward,cross(u,v))));
    float width=2.*cosView*t*length(frame.right.xyz)/frame.daylight.y;
    return size.x*size.y*abs(det)*width*inversesqrt(max(major,1.e-30));
}

// xy is a symmetric pair of offsets in UV space. z is the short width
// in source texels and w interpolates between the source and mip tail.
vec4 groundSpan(vec3 d,float t,vec3 du,vec3 dv,float det) {
    vec4 shape;
    float span=surfaceSpan(d,t,du,dv,det,vec2(2048.),shape);
    float field=smoothstep(5.,12.,span);
    vec4 result=vec4(0.,0.,span,field);
    if(t<=4. || span>=12. || span*shape.z<=1.5*max(1.,span)*shape.w ||
       shape.z<=1.e-30)return result;
    // Split the long axis into two strips. Limit the separation near the
    // horizon, where a tangent plane can run well beyond the receiver.
    float major=min(32.,span*shape.z/max(shape.w,1.e-30));
    float split=smoothstep(4.,5.5,t)*smoothstep(1.5,2.25,major/max(1.,span))*(1.-field);
    result.xy=(.225/2048.)*major*split*normalize(shape.xy/shape.z);
    // The source is followed by an 8x8 box mip. Interpolate across that
    // gap using the mean width of each strip, retaining cross-track detail.
    float width=.5*span+.25*major;
    result.w=mix(field,max(field,clamp((width-1.)/7.,0.,1.)),split);
    return result;
}

// A repeated opaque footprint can cross either seam by at most one
// texel. The two neighbours independently wrap 0 and size-1.
Footprint opaqueFootprint(vec2 uv,uint off,ivec2 size) {
    vec2 p=fract(uv)*vec2(size)-.5;
    ivec2 lo=ivec2(floor(p));
    ivec2 hi=lo+1;
    lo=mix(lo,size-1,lessThan(lo,ivec2(0)));
    hi=mix(hi,ivec2(0),greaterThanEqual(hi,size));
    ivec4 xy=ivec4(lo,hi);
    return Footprint(off+2u+uvec4(xy.xzxz+xy.yyww*size.x),fract(p),uint(size.x*size.y));
}

Coating surfaceTap(vec2 uv,uint lo,uint hi,float w,ivec2 size) {
    Coating a=layerAt(opaqueFootprint(uv,lo,size),0.);
    if(w>0.) {
        ivec2 next=max(ivec2(1),size>>1u);
        a=blendLayers(a,layerAt(opaqueFootprint(uv,hi,next),0.),w);
    }
    return a;
}

// Match the bounded open-addressed table in scene/surface_table.rs.
uint surfaceRecord(uint base) {
    uint hash=((base>>4u)*0x9e3779b9u)>>22u;
    for(uint i=0u;i<8u;i++) {
        uint head=uint(frame.daylight.z)+16u*((hash+i)&1023u);
        uint id=texels[head];
        if(id==0u)break;
        if(id==base+1u)return head;
    }
    return 0u;
}

// Primary opaque materials such as thatch have sub-millimetre chart
// details. Integrate the part smaller than a reconstructed pixel while
// keeping the original record at close inspection. All lookups are exact
// word addresses, including the small NPOT levels of cut straw.
Coating surfaceAt(vec4 uv,vec3 d,float t,vec3 du,vec3 dv,float det) {
    uint base=uint(uv.z);
    ivec2 full=ivec2(texels[base],texels[base+1u]);
    vec2 size=vec2(full);
    vec4 shape;
    float span=surfaceSpan(d,t,du,dv,det,size,shape);
    // Long width / max(1, short width). Keep the exact source if both
    // directions are resolved. Separate the pair gradually beyond 1.5:1.
    float numerator=shape.z*min(1.,span);
    bool pair=numerator>1.5*max(shape.w,1.e-30);
    if(span<=1. && !pair)return layerAt(opaqueFootprint(uv.xy,base,full),0.);
    vec2 delta=vec2(0.);
    if(pair) {
        // Limit separation at grazing incidence. Modestly widen the taps
        // there to avoid two distant, unrelated high-frequency samples.
        float ratio=numerator/max(shape.w,numerator/6.);
        float width=max(1.,span);
        float reach=.225*width*ratio*smoothstep(1.5,2.25,ratio);
        delta=reach*normalize(shape.xy/shape.z)/size;
        span=width*(1.+smoothstep(3.,5.,ratio)/3.);
    }
    uint head=surfaceRecord(base);
    if(head==0u)return layerAt(opaqueFootprint(uv.xy,base,full),0.);
    uint last=texels[head+1u];
    float lod=min(float(last),log2(span));
    uint level=uint(lod);
    uint lo=level>0u?texels[head+level+1u]:base;
    // Match the V01 writer and share both sizes across taps. Even
    // a single remaining texel along either axis keeps its width.
    ivec2 dims=max(ivec2(1),full>>level);
    if(level==last)return layerAt(opaqueFootprint(uv.xy,lo,dims),0.);
    uint hi=texels[head+level+2u];
    Coating value=surfaceTap(uv.xy-delta,lo,hi,fract(lod),dims);
    if(pair)value=blendLayers(value,surfaceTap(uv.xy+delta,lo,hi,fract(lod),dims),.5);
    return value;
}

Coating groundPair(vec2 uv,float cover,vec2 delta,uint base,uint side) {
    Coating a=layerAt(opaqueFootprint(uv-delta,base,ivec2(side)),cover);
    if(all(equal(delta,vec2(0.))))return a;
    Coating b=layerAt(opaqueFootprint(uv+delta,base,ivec2(side)),cover);
    return blendLayers(a,b,.5);
}

// The paired 256², 128², ... 1² records each contain four header
// words and six planes. All the internal addresses stay integers.
Coating groundAt(vec4 uv,float cover,vec4 area) {
    if(area.w<=0.)return groundPair(uv.xy,cover,area.xy,uint(uv.z),2048u);
    float span=area.z;
    float level=clamp(log2(span)-3.,0.,8.);
    uint index=uint(level);
    uint side=256u>>index;
    uint address=uint(frame.daylight.x)+4u*index+8u*(65536u-side*side);
    Coating field=groundPair(uv.xy,cover,area.xy,address,side);
    float q=fract(level);
    if(q>0. && index<8u) {
        uint next=address+4u+6u*side*side;
        field=blendLayers(field,groundPair(uv.xy,cover,area.xy,next,side>>1u),q);
    }
    if(area.w>=1.)return field;
    return blendLayers(groundPair(uv.xy,cover,area.xy,uint(uv.z),2048u),field,area.w);
}
