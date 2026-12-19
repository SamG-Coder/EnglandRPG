// Direct proposal at a rough sheet. U, V and N are unit vectors. Use only
// for the orthogonal combined room panel with no portal restriction at p.
// This is a solid-angle proposal for the SAME emitter, with a null event
// when the sampled GGX direction does not intersect it.
struct SheetLamp {
    vec2 offset,extent,angle,span;
    float height,rate;
};
SheetLamp sheetLamp(vec3 p,vec3 N,vec3 U,vec3 V,float rate) {
    SheetLamp off=SheetLamp(vec2(0.),vec2(0.),vec2(0.),vec2(0.),0.,0.);
    vec3 from=frame.lightCenter.xyz-p;
    float h=-dot(from,N);
    if(rate<=0. || h<=4.*EPS)return off;
    vec2 center=vec2(dot(from,U),dot(from,V));
    vec2 box=vec2(length(frame.lightU.xyz),length(frame.lightV.xyz));
    vec2 low=atan((center-box)/h);
    vec2 d=atan((center+box)/h)-low;
    if(any(lessThan(d,vec2(.0001))))return off;
    return SheetLamp(center,box,low,d,h,rate);
}
bool sheetDirection(SheetLamp a,Surface s,vec3 wo,vec3 N,vec3 U,vec3 V,vec2 u,
                    out vec3 wi,out float r) {
    if(u.x<a.rate) {
        u.x/=a.rate;
        mat3 axes=basis(s.m);
        wi=reflect(-wo,axes*visibleNormal(transpose(axes)*wo,s.alpha,u));
        float c=-dot(N,wi);
        if(c<=0. || dot(s.m,wi)<=0. || dot(s.ng,wi)<=0.)return false;
        r=a.height/c;
        vec2 q=r*vec2(dot(wi,U),dot(wi,V))-a.offset;
        return all(lessThanEqual(abs(q),a.extent));
    }
    u.x=(u.x-a.rate)/(1.-a.rate);
    vec2 t=tan(a.angle+a.span*u);
    vec3 direction=-N+U*t.x+V*t.y;
    float norm=length(direction);
    wi=direction/norm;
    r=norm*a.height;
    return true;
}
// Relative to uniform area density. Call after evaluate, with its native
// BSDF pdf BEFORE the room-return proposal is mixed into the outgoing path.
// As this is used only on valid emission links, direction already hits the
// rectangle (or it misses, in which case previous is never consumed).
float sheetScale(SheetLamp a,Surface s,vec3 U,vec3 V,vec3 wi,
                 float c,float area,float bsdfPdf) {
    vec2 t=vec2(dot(wi,U),dot(wi,V))/c;
    vec2 du=a.span*(1.+t*t);
    float qGloss=0.;
    if(dot(s.ng,wi)>0. && dot(s.m,wi)>0.) {
        float cosN=dot(s.groove?s.ng:s.n,wi);
        float matte=(1.-s.spec)*(cosN<0.?s.transmit:1.-s.transmit)*abs(cosN)/PI;
        qGloss=max(0.,bsdfPdf-matte)/s.spec;
    }
    // q_area = 1 / (product(du)*c^3), q_uniform = h^2 / (area*c^3).
    return (area/(a.height*a.height))*mix(1./(du.x*du.y),qGloss*c*c*c,a.rate);
}
