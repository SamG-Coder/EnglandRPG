// Thin tissue can transmit sunlight. Follow the light through one
// contiguous thickness of the same closed part, then test the entire
// remaining shadow segment. Never connect through hair, a second fold,
// an open mesh or a different object.
vec3 skinSun(Hit h, Surface s,vec3 p,vec3 wi) {
    float back=-dot(s.ng,wi);
    if(back<=0.)return vec3(0.);
    Hit farSide;
    if(!trace(p-s.ng*EPS,wi,.012,false,farSide) ||
       farSide.objectID!=h.objectID || farSide.tri==h.tri)return vec3(0.);
    vec3 a=loadVertex(corner(farSide.tri,0)).p.xyz;
    vec3 b=loadVertex(corner(farSide.tri,1)).p.xyz;
    vec3 c=loadVertex(corner(farSide.tri,2)).p.xyz;
    vec3 outward=normalize(mat3(objects[h.objectID].current)*cross(b-a,c-a));
    float front=dot(outward,wi);
    if(front<=0.)return vec3(0.);
    vec3 exitPoint=p-s.ng*EPS+wi*farSide.t;
    if(occluded(exitPoint+outward*EPS,wi,10000.,farSide))return vec3(0.);
    float mm=farSide.t*1000.;
    vec3 tint=min(s.rho,1.-s.rho);
    vec3 transmission=vec3(.67,.32,.22)*exp2(-mm*vec3(.38,1.13,1.85));
    float coverage=sqrt(back*front)*(1.-smoothstep(8.,12.,mm));
    return solarRadiance(exitPoint)*(SUN_OMEGA/PI)*tint*transmission*((1.-s.spec)*coverage);
}
