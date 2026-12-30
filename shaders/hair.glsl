// Hair as round threads. The scene structure can hold a strand as a chain of
// straight pieces with a round section, see accel/hair.rs. A piece stands for
// the six faces between two rings of the fitted tube. A hit gets the number of
// the first of them, and whoever asks for the corners of that face finds them
// on a tube around the same axis.
#extension GL_EXT_buffer_reference_uvec2 : require
layout(constant_id=5) const uint roundHair=0u;
struct Middle { float x,y,z; };
layout(buffer_reference,std430,buffer_reference_align=4) readonly buffer HairWords {
    uint data[];
};
layout(buffer_reference,std430,buffer_reference_align=4) readonly buffer HairMiddles {
    Middle data[];
};
layout(buffer_reference,std430,buffer_reference_align=16) readonly buffer HairRest {
    vec4 data[]; // w is the radius of the thread
};
layout(buffer_reference,std430,buffer_reference_align=8) readonly buffer HairPigments {
    vec2 data[];
};
vec4 threadTex(uint ring) {
    if(ring<frame.hair.pigmentCount)
        return vec4(HairPigments(frame.hair.pigments).data[ring],-1.,0.);
    return vec4(0.,0.,-1.,0.);
}
// Marks the number of a corner. The rest counts three to a piece.
const uint THREAD=0x80000000u;

bool isThread(int face) {
    return roundHair!=0u && uint(face)-frame.hair.first<frame.hair.end-frame.hair.first;
}
// The face that a hit primitive is, or the first one it stands for.
int hitFace(int base,int primitive) { return base+primitive*(isThread(base)?6:1); }
uint threadPiece(int face) { return (uint(face)-frame.hair.first)/6u; }
// A piece runs from this ring to the next.
uint threadRing(uint piece) { return HairWords(frame.hair.pieces).data[piece]; }
vec3 threadMiddle(uvec2 at,uint ring) {
    Middle m=HairMiddles(at).data[ring];
    return vec3(m.x,m.y,m.z);
}

// How far along its piece a ray met a thread, and on which side of the axis.
// The side takes the place of the second weight. Read as a weight it is far
// too small to count.
vec3 threadPoint(int face,float along,vec3 p) {
    uint ring=threadRing(threadPiece(face));
    vec3 side=p-mix(threadMiddle(frame.hair.now,ring),threadMiddle(frame.hair.now,ring+1u),along);
    side/=max(1.e-12,abs(side.x)+abs(side.y)+abs(side.z));
    vec2 fold=mix(vec2(-1.),vec2(1.),greaterThanEqual(side.xy,vec2(0.)));
    vec2 q=side.z<0.?(1.-abs(side.yx))*fold:side.xy;
    uvec2 code=uvec2(round((.5+.5*q)*4095.));
    return vec3(1.-along,uintBitsToFloat(0x20000000u|code.x|code.y<<12u),along);
}
vec3 threadSide(vec3 b) {
    uint code=floatBitsToUint(b.y);
    vec2 q=vec2(code&4095u,code>>12u&4095u)/2047.5-1.;
    vec3 side=vec3(q,1.-abs(q.x)-abs(q.y));
    vec2 fold=mix(vec2(-1.),vec2(1.),greaterThanEqual(side.xy,vec2(0.)));
    if(side.z<0.)side.xy=(1.-abs(side.yx))*fold;
    return normalize(side);
}

// One face of the tube around a piece. Its lengthwise edge lies on this side
// of the axis, or anywhere if that says nothing.
void loadThread(uint piece,vec3 side,out Vertex a,out Vertex b,out Vertex c) {
    uint ring=threadRing(piece);
    vec3 from=threadMiddle(frame.hair.now,ring),axis=threadMiddle(frame.hair.now,ring+1u)-from;
    // Behind a cut a hair has pieces without any length.
    float reach=length(axis);
    axis=reach>0.?axis/reach:vec3(0.,0.,1.);
    side-=axis*dot(axis,side);
    if(dot(side,side)<1.e-6)side=cross(axis,abs(axis.z)<.9?vec3(0.,0.,1.):vec3(1.,0.,0.));
    side=normalize(side);
    // The rings of a tube lie further out than a thread of the same width.
    HairRest rest=HairRest(frame.hair.rest);
    float radius=max(rest.data[ring].w,rest.data[ring+1u].w)/.827;
    HairWords looks=HairWords(frame.hair.looks);
    vec4 near=unpackUnorm4x8(looks.data[ring]),far=unpackUnorm4x8(looks.data[ring+1u]);
    a=Vertex(vec4(from+radius*side,near.w),vec4(side,frame.hair.specular),
             vec4(near.rgb*near.rgb,0.),threadTex(ring));
    b=a;
    b.n.xyz=cross(axis,side);
    b.p.xyz+=1.7320508*radius*b.n.xyz;
    c=Vertex(vec4(a.p.xyz+max(reach,1.e-6)*axis,far.w),a.n,vec4(far.rgb*far.rgb,0.),threadTex(ring+1u));
}
// The ring that a numbered corner belongs to.
uint cornerRing(uint id) {
    id&=~THREAD;
    return threadRing(id/3u)+id%3u/2u;
}
// What there is to say about one corner without knowing where a ray met the
// thread. It has the colour and the kind, but its place is the middle.
Vertex threadVertex(uint id) {
    uint ring=cornerRing(id);
    vec4 look=unpackUnorm4x8(HairWords(frame.hair.looks).data[ring]);
    return Vertex(vec4(threadMiddle(frame.hair.now,ring),look.w),
                  vec4(0.,0.,1.,frame.hair.specular),vec4(look.rgb*look.rgb,0.),threadTex(ring));
}
// The middle of its ring before anything moved.
vec3 threadRest(uint id) { return HairRest(frame.hair.rest).data[cornerRing(id)].xyz; }
// The same point in the last picture. A thread is so thin that it does not
// matter how far it has turned meanwhile.
vec3 threadBefore(int face,vec3 b) {
    uint ring=threadRing(threadPiece(face));
    HairRest rest=HairRest(frame.hair.rest);
    vec3 middle=mix(threadMiddle(frame.hair.before,ring),
                    threadMiddle(frame.hair.before,ring+1u),b.z);
    return middle+mix(rest.data[ring].w,rest.data[ring+1u].w,b.z)*threadSide(b);
}
