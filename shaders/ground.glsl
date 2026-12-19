// Primary outdoor rays can cover hundreds of soil texels across the
// hillside. Only filter when even the *short* pixel axis is unresolved.
// Preserve the longitudinal detail of wheel cuts and the original source
// for offline accumulation and indirect hits.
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

float groundSpan(vec3 d,float t,vec3 du,vec3 dv,float det) {
    // Compute the largest singular value of the texel-to-screen
    // derivative. The reciprocal is the smaller singular value of
    // the ray footprint. du and dv include a common factor abs(det).
    vec3 forward=frame.forward.xyz;
    float cosView=max(1.e-4,dot(forward,d));
    vec3 u=du-d*(dot(du,forward)/cosView);
    vec3 v=dv-d*(dot(dv,forward)/cosView);
    float x=dot(u,u),y=dot(v,v),z=dot(u,v);
    float major=.5*(x+y+sqrt((x-y)*(x-y)+4.*z*z));
    float width=2.*cosView*t*length(frame.right.xyz)/frame.daylight.y;
    return 2048.*abs(det)*width*inversesqrt(max(major,1.e-30));
}

// The paired 256², 128², ... 1² records each contain four header
// words and six planes. All the internal addresses stay integers.
Coating groundAt(vec4 uv,float cover,float span) {
    if(span<=5.)return layerAt(footprint(uv),cover);
    float level=clamp(log2(span)-3.,0.,8.);
    uint index=uint(level);
    uint side=256u>>index;
    uint address=uint(frame.daylight.x)+4u*index+8u*(65536u-side*side);
    Coating field=layerAt(footprintAt(uv,address),cover);
    float q=fract(level);
    if(q>0. && index<8u) {
        uint next=address+4u+6u*side*side;
        field=blendLayers(field,layerAt(footprintAt(uv,next),cover),q);
    }
    if(span>=12.)return field;
    return blendLayers(layerAt(footprint(uv),cover),field,smoothstep(5.,12.,span));
}
