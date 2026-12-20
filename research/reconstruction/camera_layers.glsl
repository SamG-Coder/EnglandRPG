// At an occlusion the spatially resolved history contains a mixture of
// unrelated surfaces. Carry each incident layer with its own motion vector.
// Positive half values share the exponent layout with R11G11B10.
uint packLight(vec3 v) {
    v=clamp(v,vec3(0.),vec3(64000.));
    uint rg=packHalf2x16(v.rg)+0x00080008u;
    uint b=packHalf2x16(v.bb)+16u;
    return ((rg>>4u)&2047u)|(((rg>>20u)&2047u)<<11u)|(((b>>5u)&1023u)<<22u);
}
vec3 unpackLight(uint v) {
    uint rg=((v&2047u)<<4u)|(((v>>11u)&2047u)<<20u);
    return vec3(unpackHalf2x16(rg),unpackHalf2x16((v>>22u)<<5u).x);
}
uint labelOf(uint key) {
    uint id=objectNumber(key);
    return (id^(id>>16u))&65535u;
}
uvec4 layerRecord(float depth,uint key,vec3 c0,float depth1,uint other,vec3 c1) {
    return uvec4(packHalf2x16(vec2(depth,depth1)),packLight(c0),packLight(c1),
                 labelOf(key)|(labelOf(other)<<16u));
}

vec3 layerSample(vec3 current,vec2 position,ivec2 extent,float depth,uint id,
                 float amount) {
    if(frame.mode.y==0u || amount<=.001 || any(lessThan(position,vec2(0.))) ||
       any(greaterThan(position,vec2(extent-1))))return current;
    ivec2 q=ivec2(floor(position));
    vec2 f=fract(position);
    uint label=labelOf(id);
    vec4 acc=vec4(0.);
    for(int j=0;j<4;j++) {
        ivec2 o=ivec2(j&1,j>>1);
        uvec4 rec=previous(min(q+o,extent-1));
        vec2 z=unpackHalf2x16(rec.x);
        vec2 gap=abs(z-depth);
        bool first=(rec.w&65535u)==label && gap.x<=.026*max(depth,z.x);
        bool second=(rec.w>>16u)==label && gap.y<=.026*max(depth,z.y);
        if(!first && !second)continue;
        vec3 value=unpackLight(first && (!second || gap.x<gap.y)?rec.y:rec.z);
        vec2 w=mix(1.-f,f,vec2(o));
        acc+=vec4(value,1.)*(w.x*w.y);
    }
    vec3 priorValue=acc.rgb/max(1.e-6,acc.w);
    float excursion=luma(abs(current-priorValue))/(.0001+luma(current+priorValue));
    float retention=amount*smoothstep(.04,.60,acc.w)*(1.-smoothstep(.28,.79,excursion));
    return mix(current,priorValue,retention);
}