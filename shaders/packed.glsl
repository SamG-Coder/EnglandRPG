// How accel/bodies.rs packs a corner of a body, and accel/corners.rs one of
// anything else.

// Colours in half precision, then roughness and specular weight. The kind
// stands for its map, how that blends and its lamp.
struct Corner {
    float x,y,z;
    uint normal;
    float u,v;
    uint redGreen,blueRough,specularKind;
};

// A place in the bind pose, in steps of a thousandth of a millimetre.
vec3 restPlace(uint a,uint b) {
    ivec3 q=ivec3(a&0x1fffffu,a>>21u|(b&0x3ffu)<<11u,b>>10u)-(1<<20);
    return vec3(q)/1048576.;
}
uint packNormal(vec3 n) {
    n/=abs(n.x)+abs(n.y)+abs(n.z);
    vec2 fold=mix(vec2(-1.),vec2(1.),greaterThanEqual(n.xy,vec2(0.)));
    return packSnorm2x16(n.z<0.?(1.-abs(n.yx))*fold:n.xy);
}
vec3 unpackNormal(uint code) {
    vec2 q=unpackSnorm2x16(code);
    vec3 n=vec3(q,1.-abs(q.x)-abs(q.y));
    vec2 fold=mix(vec2(-1.),vec2(1.),greaterThanEqual(q,vec2(0.)));
    if(n.z<0.)n.xy=(1.-abs(q.yx))*fold;
    return normalize(n);
}
