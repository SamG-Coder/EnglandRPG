// Private-build trace log for four named pixels and two moving frames.
// Each sample gets a header, 24 rays and ten vec4 values per entry.
layout(std430,set=0,binding=21) buffer Audit { vec4 rayLog[]; };
uint auditStart;
uint auditCount;
const uint AUDIT_WORDS=10u;
void beginAudit(uvec2 xy,uint seq){
    auditStart=0xffffffffu;
    auditCount=0u;
    const uvec2 locations[4]=uvec2[4](uvec2(184,121),uvec2(89,211),uvec2(134,244),uvec2(142,253));
    if(live()){
        if(any(notEqual(frame.film.xy,uvec2(320u))))return;
        if((seq==29u && all(equal(xy,uvec2(195,85)))) ||
           (seq==117u && all(equal(xy,uvec2(77,164)))))auditStart=0u;
    }else if(seq<128u && all(equal(frame.film.xy,uvec2(384u)))){
        for(uint j=0;j<4u;j++)if(all(equal(xy,locations[j])))
            auditStart=(j*128u+seq)*25u*AUDIT_WORDS;
    }
    if(auditStart!=0xffffffffu)
        for(uint k=0;k<25u*AUDIT_WORDS;k++)rayLog[auditStart+k]=vec4(0.);
}
void finishAudit(vec3 luminance){
    if(auditStart!=0xffffffffu)rayLog[auditStart]=vec4(luminance,float(auditCount));
}
vec4 trianglePoint(int tri,int k){
    return vec4(verts[corner(tri,k)].p.xyz,float(corner(tri,k)));
}
// Use an independent second query with all candidates exposed and none
// confirmed. Identity transforms hold for the elder bark and leaves.
// Keep the two nearest alpha-passing triangles in ascending distance order.
void auditRay(vec3 o, vec3 d,float farT,bool shadow,int tri,float distanceT,vec3 bc){
    if(auditStart==0xffffffffu || auditCount>=24u)return;
    uint index=auditStart+(++auditCount)*AUDIT_WORDS;
    rayLog[index]=vec4(o,farT);
    rayLog[index+1]=vec4(d,shadow?1.:0.);
    rayLog[index+2]=vec4(bc,float(tri));
    if(tri>=0)for(int k=0;k<3;k++)rayLog[index+4+k]=trianglePoint(tri,k);
    rayQueryEXT witness;
    rayQueryInitializeEXT(witness,world,gl_RayFlagsNoOpaqueEXT,0xff,o,EPS,d,farT);
    float t0=farT,t1=farT;
    vec4 first=vec4(-1.),second=vec4(-1.);
    uint count=0u, opaqueCount=0u;
    while(rayQueryProceedEXT(witness)) {
        if(rayQueryGetIntersectionTypeEXT(witness,false)!=gl_RayQueryCandidateIntersectionTriangleEXT) continue;
        count++;
        int j=rayQueryGetIntersectionInstanceCustomIndexEXT(witness,false)+
              rayQueryGetIntersectionPrimitiveIndexEXT(witness,false);
        vec3 b=bary(rayQueryGetIntersectionBarycentricsEXT(witness,false));
        if(!covered(j,b))continue;
        opaqueCount++;
        float t=rayQueryGetIntersectionTEXT(witness,false);
        if(t<=t0) {
            t1=t0;
            second=first;
            t0=t;
            first=vec4(b,float(j));
        }else if(t<=t1) {
            t1=t;
            second=vec4(b,float(j));
        }
    }
    rayLog[index+3]=vec4(distanceT,t0,t1,float(opaqueCount));
    rayLog[index+7]=first;
    rayLog[index+8]=second;
    rayLog[index+9]=vec4(float(count),0.,0.,0.);
}
