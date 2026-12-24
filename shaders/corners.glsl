// Corners and faces of everything but people, see accel/corners.rs. The list
// of kinds lies in front of the faces, three words for each.
const uint KINDS=4096u;
const uint EARTH=0x8000u;

Vertex openCorner(Corner c) {
    uint kind=c.specularKind>>16u;
    vec3 surface=vec3(0.,float(kind&0x7fffu)/32767.-2.,0.);
    if((kind&EARTH)==0u)
        surface=uintBitsToFloat(uvec3(indices[3u*kind],indices[3u*kind+1u],indices[3u*kind+2u]));
    vec2 last=unpackHalf2x16(c.blueRough);
    return Vertex(vec4(c.x,c.y,c.z,unpackUnorm2x16(c.blueRough).y),
                  vec4(unpackNormal(c.normal),unpackUnorm2x16(c.specularKind).x),
                  vec4(unpackHalf2x16(c.redGreen),last.x,surface.z),
                  vec4(c.u,c.v,surface.xy));
}

// Sixty-four faces share their lowest corner. The others count from there in
// one, two or four bytes.
uint faceCorner(uint face,uint k) {
    uint head=3u*KINDS+2u*(face>>6u);
    uint low=indices[head];
    uint bits=8u<<(low>>30u);
    uint bit=(3u*(face&63u)+k)*bits;
    uint word=indices[indices[head+1u]+(bit>>5u)];
    return (low&0x3fffffffu)+bitfieldExtract(word,int(bit&31u),int(bits));
}
