// Concentrate samples near the sun refracted through a level interface.
// The tail covers connections through steeper wave slopes. Actual hits
// still determine visibility and transmission through the moving surface.
// For a=1-cos(theta), integrate
// p(a) over dOmega=2*pi*da to obtain F(a)=a*(1+c/2)/(a+c), F(2)=1.
const float WATER_SPREAD=.00115;
vec3 waterAxis(vec3 v) {
    float m=dot(v,v);
    return m>1.e-12?v*inversesqrt(m):vec3(0.,0.,1.);
}
float waterWidth(vec3 axis) {
    // Snell's normal coefficient cos(t)-eta*cos(i) grows at grazing sun.
    // Nominal water IOR shapes the guide only. Actual transport uses the
    // hit material and the resolved moving interface.
    const float eta=1./1.333;
    float ct=clamp(abs(axis.z),sqrt(1.-eta*eta),1.);
    float tilt=ct-sqrt(max(0.,ct*ct-(1.-eta*eta)));
    return WATER_SPREAD*tilt*tilt;
}
vec3 waterProposal(vec3 axis,vec2 u) {
    axis=waterAxis(axis);
    float c=waterWidth(axis);
    float a=min(2.,c*u.x/((1.-u.x)+.5*c));
    vec2 radial=sqrt(max(0.,a*(2.-a)))*vec2(cos(2.*PI*u.y),sin(2.*PI*u.y));
    return normalize(basis(axis)*vec3(radial,1.-a));
}
float waterPdf(vec3 axis,vec3 d,float bsdf,float rate) {
    if(rate<=0.)return bsdf;
    axis=waterAxis(axis);
    float c=waterWidth(axis);
    vec3 delta=d-axis;
    float a=.5*dot(delta,delta);
    float p=c*(1.+.5*c)/(2.*PI*(a+c)*(a+c));
    return mix(bsdf,p,rate);
}

// In the live view, integrate the sun over a locally level water surface.
// Keep both visibility segments in the actual scene. A bank, a submerged
// stone or a reed between the receiver and the sky can stop this path.
// The n^2 radiance change cancels the angular compression, leaving only
// the ratio of the two projected cosines. The camera still sees the
// moving normal, the real bed and the absorption on the return journey.
vec3 submergedSun(Surface s,vec3 p,vec3 wo,Vertex medium,vec2 sampleUV) {
    vec3 sun=sunDirection(sampleUV);
    if(sun.z<=0.)return vec3(0.);
    bool transmitted;
    float fresnel;
    vec3 wi=-sampleInterface(-sun,vec3(0.,0.,1.),1./medium.tex.w,1.,transmitted,fresnel);
    if(!transmitted || dot(s.ng,wi)<=0.)return vec3(0.);
    Hit exitHit;
    if(!trace(p,wi,10000.,false,exitHit))return vec3(0.);
    Vertex interfaceVertex=loadVertex(corner(exitHit.tri,0));
    if(!isPond(interfaceVertex) || interfaceVertex.tex.z!=medium.tex.z)return vec3(0.);
    vec3 outside=nextInterface(p+wi*exitHit.t,vec3(0.,0.,1.),false);
    if(occluded(outside,sun,10000.,exitHit))return vec3(0.);
    float pdf; vec3 coat;
    vec3 f=evaluate(s,wo,wi,pdf,coat);
    vec3 light=solarRadiance(outside)*(SUN_OMEGA*(1.-fresnel)*sun.z/wi.z);
    return f*light*exp(-medium.tint.rgb*exitHit.t);
}
