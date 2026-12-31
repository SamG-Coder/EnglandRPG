// The filters share light between neighbouring pixels. Threads, grain and small
// creases are too fine for that. Divide the light by what the tilt of each
// pixel does to it, as the dye is divided out, and multiply it back at the end.
// A patch of even cloth is unchanged.
uint clothLayer(uint i) {
    uint tag=hitInfo[i].z;
    if(tag==0u || (tag&(GLASS|LAMP|LEAF))!=0u)return 0u;
    uint layer=materialLayer(objects[objectNumber(tag)-1u].flags);
    return layer>=LINEN_LAYER && layer<=LEATHER_LAYER?layer:0u;
}
vec3 clothRay(uint i) {
    vec2 uv=2.*(vec2(i%frame.film.x,i/frame.film.x)+frame.jitter.xy)/vec2(frame.film.xy)-1.;
    return normalize(frame.forward.xyz+uv.x*frame.right.xyz-uv.y*frame.up.xyz);
}
// roomDiffuse softens cloth in the same way near grazing light.
float facingLight(float c) { return .5*(c+sqrt(c*c+.1)); }
// x divides direct light and y everything else.
vec2 clothFacing(uint i) {
    if(clothLayer(i)==0u)return vec2(1.);
    vec3 n=guide[i].xyz;
    if(frame.daylight.w>0.)
        return vec2(facingLight(dot(n,normalize(frame.lightCenter.xyz))),1.+.4*n.z);
    // Indoors the key lamp has its own signal. The rest is mostly the fill.
    vec3 p=frame.eye.xyz+guide[i].w*clothRay(i);
    float key=dot(n,normalize(frame.lightCenter.xyz-p));
    bool filled=luma(frame.fillEmission.rgb)>0.;
    float fill=filled?max(0.,dot(n,normalize(frame.fillCenter.xyz-p))):0.;
    return vec2(facingLight(key),1.+.6*fill);
}

// The shine of a hide changes several times more from one grain to the next
// than its matte light. Both come from the same rays to the sun or the key
// lamp, so the normal predicts one from the other. This returns the reflection
// for one unit of the direct signal. It stays a little low, since only what
// was measured can be taken out of the glossy record. Under a lamp each sample
// comes from another part of it, so stay lower there.
vec3 hideShine(uint i) {
    vec2 coat=unpackHalf2x16(hitInfo[i].w); // roughness, reflectance
    // A hide mirrors half at most, see fabricCoat. What mirrors more on the same
    // piece is gilt. It has no matte light that could foretell its shine.
    if(clothLayer(i)!=LEATHER_LAYER || coat.y>.5 || reflection[i].x==NO_COAT)return vec3(0.);
    vec3 n=guide[i].xyz,view=-clothRay(i),light;
    float a2=max(.01,coat.x*coat.x),share=.85;
    a2*=a2;
    if(frame.daylight.w>0.)light=normalize(frame.lightCenter.xyz);
    else {
        share=.75;
        // A lamp of some width blurs its own reflection.
        light=frame.lightCenter.xyz-(frame.eye.xyz-guide[i].w*view);
        float r2=dot(light,light);
        a2=min(1.,a2+.12*length(cross(frame.lightU.xyz,frame.lightV.xyz))/r2);
        light*=inversesqrt(r2);
    }
    float co=dot(n,view),ci=dot(n,light);
    if(co<=.02 || ci<=.02)return vec3(0.);
    float nh=dot(n,normalize(view+light));
    float q=1.+(a2-1.)*nh*nh;
    // D * G2 / (4 co), without the 1/PI that the direct signal also lacks.
    float masked=ci*sqrt(a2+(1.-a2)*co*co)+co*sqrt(a2+(1.-a2)*ci*ci);
    float f=share*coat.y*a2*ci/(2.*q*q*masked*(1.-coat.y));
    return f*frame.emission.rgb/max(1.e-20,luma(frame.emission.rgb));
}
// Take the predicted shine out of the raw and the glossy record alike.
vec3 withoutShine(uint i,float direct,inout vec4 raw) {
    vec3 shine=min(glossy[i].rgb,direct*hideShine(i));
    raw.rgb-=shine;
    return glossy[i].rgb-shine;
}
