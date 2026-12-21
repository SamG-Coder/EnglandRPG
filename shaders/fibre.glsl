// The two adjacent radial normals on a strand span its cross section.
// Recover the longitudinal axis without another vertex stream. The axis
// is unoriented, so either winding gives the same highlight.
vec3 strandDirection(vec3 radialA,vec3 radialB,vec3 m) {
    vec3 t=cross(radialA,radialB);
    t-=m*dot(m,t);
    float d2=dot(t,t);
    return d2>1.e-8?t*inversesqrt(d2):vec3(0.);
}

float fibreSmith(vec2 slope,float cosine) {
    return (2.*cosine)/(cosine+sqrt(cosine*cosine+dot(slope,slope)));
}

// Elliptical GGX, with a narrower lobe along the cuticle than around
// the fibre. The existing isotropic VNDF remains the proposal in both
// direct-light MIS and continuation sampling. Only the BSDF changes.
float fibreReflection(Surface s,vec3 wo,vec3 wi,vec3 h,float nh,float co,float ci) {
    vec3 b=cross(s.m,s.axis);
    vec2 alpha=s.alpha*vec2(.66,1.88);
    vec2 delta=vec2(dot(h,s.axis),dot(h,b))/alpha;
    float D=1./(PI*alpha.x*alpha.y*sq(dot(delta,delta)+nh*nh));
    float go=fibreSmith(alpha*vec2(dot(wo,s.axis),dot(wo,b)),co);
    float gi=fibreSmith(alpha*vec2(dot(wi,s.axis),dot(wi,b)),ci);
    return s.spec*D*go*gi/(4.*co*max(gi+go-gi*go,1.e-15));
}
