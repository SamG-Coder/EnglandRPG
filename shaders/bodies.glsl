// Skin, eyes, clothes and opened flesh of everybody, see accel/bodies.rs.
// What a corner keeps for good is stored once. Its place and its normal lie
// in two runs, one for this frame and one for the last.
#include "packed.glsl"
layout(constant_id=7) const uint people=0u;
struct Look { vec2 uv; vec2 map; uvec2 shade; };
layout(buffer_reference,std430,buffer_reference_align=8) readonly buffer BodyLooks {
    Look data[];
};
layout(buffer_reference,std430,buffer_reference_align=16) readonly buffer BodyPlaces {
    uvec4 data[];
};
layout(buffer_reference,std430,buffer_reference_align=4) readonly buffer BodyBindings {
    uint data[];
};
// Marks the number of a corner.
const uint BODY=0x40000000u;

bool isBody(int face) { return people!=0u && uint(face)>=frame.bodies.first; }
bool isBodyCorner(uint id) { return people!=0u && (id&BODY)!=0u; }
Vertex bodyVertex(uint id) {
    id&=~BODY;
    uvec4 at=BodyPlaces(frame.bodies.now).data[id];
    Look look=BodyLooks(frame.bodies.looks).data[id];
    uvec2 w=look.shade;
    vec3 c=vec3(w.x&4095u,w.x>>12u&4095u,w.x>>24u|(w.y&15u)<<8u)/4095.;
    vec2 finish=vec2(w.y>>4u&16383u,w.y>>18u)/16383.;
    return Vertex(vec4(uintBitsToFloat(at.xyz),finish.x),vec4(unpackNormal(at.w),finish.y),
                  vec4(2.*c*c,0.),vec4(look.uv,look.map));
}
vec3 bodyBefore(uint id) {
    return uintBitsToFloat(BodyPlaces(frame.bodies.before).data[id&~BODY].xyz);
}
// Where a corner was before anything moved. Cloth that hangs on a cell of its
// weave stores no joints. It keeps the place there, to 0.3 mm, see rest_word.
vec3 bodyRest(uint id) {
    BodyBindings words=BodyBindings(frame.bodies.bindings);
    id=5u*(id&~BODY);
    if(words.data[id+3u]>>24u==0u)return restPlace(words.data[id],words.data[id+1u]);
    uint word=words.data[id+4u],row=word/1365u;
    return vec3(uvec3(word%1365u,row%1040u,row/1040u))/1625.-vec3(.42,.33,.045);
}
