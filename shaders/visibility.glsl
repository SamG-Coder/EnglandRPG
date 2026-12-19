// Common scene visibility for transport, motion probes and silhouette coverage.
layout(set=0,binding=1) uniform accelerationStructureEXT world;
struct Vertex { vec4 p, n, tint, tex; };
layout(std430,set=0,binding=2) readonly buffer Vertices { Vertex verts[]; };
layout(std430,set=0,binding=3) readonly buffer Indices { uint indices[]; };
layout(std430,set=0,binding=4) readonly buffer Maps { uint texels[]; };
vec3 bary(vec2 b) {return vec3(1.-b.x-b.y,b);}
uint corner(int tri,int k) {return indices[3*tri+k];}
// TreeGen TGE1 stores colour, normal and ORM in adjacent RGBA8 planes.
// Filter colour in linear space. Preserve alpha and all material data as-is.
struct Footprint { uvec4 taps; vec2 f; uint stride; };
Footprint footprint(vec4 uv) {
    uint off=uint(uv.z);
    ivec2 size=ivec2(texels[off],texels[off+1]);
    vec2 p=(uv.w>0.?clamp(uv.xy,0.,1.):fract(uv.xy))*vec2(size)-.5;
    ivec4 xy=ivec4(floor(p).xyxy)+ivec4(0,0,1,1);
    xy=uv.w>0.?clamp(xy,ivec4(0),size.xyxy-1):(xy+size.xyxy)%size.xyxy;
    return Footprint(off+2u+uvec4(xy.xzxz+xy.yyww*size.x),fract(p),uint(size.x*size.y));
}
vec4 fetchMap(uint i,bool colour) {
    vec4 t=unpackUnorm4x8(texels[i]);
    if(colour)t.rgb=mix(pow((t.rgb+.055)/1.055,vec3(2.4)),t.rgb/12.92,lessThanEqual(t.rgb,vec3(.04045)));
    return t;
}
vec4 samplePlane(Footprint fp,uint layer,bool colour) {
    uvec4 k=fp.taps+layer*fp.stride;
    return mix(mix(fetchMap(k.x,colour),fetchMap(k.y,colour),fp.f.x),
               mix(fetchMap(k.z,colour),fetchMap(k.w,colour),fp.f.x),fp.f.y);
}
bool covered(int tri,vec3 b) {
    vec4 uv=verts[corner(tri,0)].tex;
    if(uv.z<0. || uv.w==0.)return true;
    uv.xy=b.x*uv.xy+b.y*verts[corner(tri,1)].tex.xy+b.z*verts[corner(tri,2)].tex.xy;
    return samplePlane(footprint(uv),0u,false).w>=.43;
}
struct Hit { float t; int tri; int objectID; vec3 b; };
bool traceFrom(vec3 o,vec3 d,float nearT,float farT,bool shadow,out Hit hit){
    if(shadow)rays.y++;else rays.x++;
    rayQueryEXT q;
    uint flags=shadow?gl_RayFlagsTerminateOnFirstHitEXT:gl_RayFlagsNoneEXT;
    rayQueryInitializeEXT(q,world,flags,0xff,o,nearT,d,farT);
    while(rayQueryProceedEXT(q)){
        if(rayQueryGetIntersectionTypeEXT(q,false)==gl_RayQueryCandidateIntersectionTriangleEXT){
            int tri=rayQueryGetIntersectionInstanceCustomIndexEXT(q,false)+
                    rayQueryGetIntersectionPrimitiveIndexEXT(q,false);
            vec3 b=bary(rayQueryGetIntersectionBarycentricsEXT(q,false));
            if(covered(tri,b))rayQueryConfirmIntersectionEXT(q);
        }
    }
    if(rayQueryGetIntersectionTypeEXT(q,true)==gl_RayQueryCommittedIntersectionNoneEXT)return false;
    if(!shadow){
        hit.t=rayQueryGetIntersectionTEXT(q,true);
        hit.tri=rayQueryGetIntersectionInstanceCustomIndexEXT(q,true)+
                rayQueryGetIntersectionPrimitiveIndexEXT(q,true);
        hit.objectID=rayQueryGetIntersectionInstanceIdEXT(q,true);
        hit.b=bary(rayQueryGetIntersectionBarycentricsEXT(q,true));
    }
    return true;
}

bool trace(vec3 o,vec3 d,float farT,bool shadow,out Hit hit){
    return traceFrom(o,d,EPS,farT,shadow,hit);
}
