// Project both faces of a rectangular opening onto the moving rectangular
// source. The opening influences only the proposal. It never emits light,
// replaces a visibility query or removes support from the rest of the light.
struct Panel {
    vec4 box;   // bounds in [-1,1]^2 in the emitter basis
    float mixIn;
    float extra;
};
vec2 lightAxes(vec3 v) {
    return vec2(dot(v,frame.lightU.xyz)/dot(frame.lightU.xyz,frame.lightU.xyz),
                dot(v,frame.lightV.xyz)/dot(frame.lightV.xyz,frame.lightV.xyz));
}
Panel panelBounds(vec3 p,vec3 normal) {
    Panel all=Panel(vec4(-1.,-1.,1.,1.),0.,0.);
    if(frame.proposal.z==0.)return all;
    vec3 origin=p-frame.lightCenter.xyz;
    float d=dot(origin,normal);
    if(d<=EPS)return all;
    vec2 at=lightAxes(origin);
    vec3 toOpening=frame.portal.xyz-p;
    vec2 gate=lightAxes(toOpening);
    vec2 extent=frame.proposal.xy/vec2(length(frame.lightU.xyz),length(frame.lightV.xyz));
    vec2 points=-dot(toOpening,normal)+vec2(-frame.portal.w,frame.portal.w);
    vec2 low=vec2(-1.),high=vec2(1.);
    for(int k=0;k<2;k++) {
        float r=points[k];
        if(r<=EPS || r>=d)continue;
        low=max(low,at+(gate-extent)*(d/r));
        high=min(high,at+(gate+extent)*(d/r));
    }
    vec2 size=max((high-low)*.5,vec2(0.));
    float fraction=size.x*size.y;
    if(fraction<1.e-5 || fraction>=.9999)return all;
    return Panel(vec4(low,high),frame.proposal.z,frame.proposal.z/fraction);
}
// Project the receiver's positive geometric half-space onto the panel.
// At a fixed u the best height over v is h + q.x*u + abs(q.y).
// Apply the same bound on v. Keep a uniform component in the mixture.
Panel frontBounds(vec3 p,vec3 ng,Panel all) {
    vec2 q=vec2(dot(frame.lightU.xyz,ng),dot(frame.lightV.xyz,ng));
    float h=dot(frame.lightCenter.xyz-p,ng);
    vec2 b=clamp((h+abs(q.yx))/max(abs(q),vec2(1.e-6)),-1.,1.);
    vec2 lo=mix(vec2(-1.),-b,greaterThan(q,vec2(1.e-6)));
    vec2 hi=mix(vec2( 1.), b,lessThan(q,vec2(-1.e-6)));
    float area=.25*(hi.x-lo.x)*(hi.y-lo.y);
    if(area<1.e-5 || area>=.9999)return all;
    return Panel(vec4(lo,hi),frame.proposal.z,frame.proposal.z/area);
}
// Ratio of proposal area density to uniform density. The very same function
// weights direct lighting and a BSDF-sampled direction that hits the panel.
float densityScale(Panel p,vec2 xy) {
    bool inside=all(greaterThanEqual(xy,p.box.xy)) && all(lessThanEqual(xy,p.box.zw));
    return 1.-p.mixIn+(inside?p.extra:0.);
}
vec2 lightSample(Panel p,vec2 u) {
    if(p.mixIn==0.)return u*2.-1.;
    if(u.x<p.mixIn)return mix(p.box.xy,p.box.zw,vec2(u.x/p.mixIn,u.y));
    return 2.*vec2((u.x-p.mixIn)/(1.-p.mixIn),u.y)-1.;
}
// One random shift of a low-discrepancy set on the unit square. Each
// connection retains the same marginal density. No extra camera path.
vec2 shifted(vec2 start,uint k,float count) {
    return k==0u ? start : fract(start+vec2(float(k)/count,
                                float(bitfieldReverse(k))*2.3283064365386963e-10));
}

// A rectangle on the outer face of the opening, bounded by the static
// geometry projected onto its two axes. Sample two truncated Cauchy
// distributions and keep a BSDF component to cover all other directions.
// This proposal never supplies light or substitutes for a traced hit.
struct ReturnGuide {
    vec2 lo,hi;
    vec2 angle,span;
    float h,rate;
};
ReturnGuide returnGuide(vec3 p,vec3 ng,bool opaque,vec3 N,vec3 U,vec3 V,float strength) {
    ReturnGuide g=ReturnGuide(vec2(0.),vec2(0.),vec2(0.),vec2(0.),0.,0.);
    float h=dot(frame.portal.xyz-p,N)-frame.portal.w;
    if(strength<=0. || frame.proposal.z<=0. || h<=.05 ||
       any(lessThanEqual(frame.reflector.zw,frame.reflector.xy)))return g;
    vec2 at=vec2(dot(p,U),dot(p,V));
    vec2 lo=frame.reflector.xy-at,hi=frame.reflector.zw-at;
    vec2 axis=vec2(dot(ng,U),dot(ng,V));
    vec2 reach=max(lo*axis,hi*axis);
    if(opaque && h*dot(N,ng)+reach.x+reach.y<=0.)return g;
    vec2 a=atan(lo/h);
    vec2 d=atan(hi/h)-a;
    if(any(lessThan(d,vec2(.0001))))return g;
    return ReturnGuide(lo,hi,a,d,h,strength);
}
vec3 returnDirection(ReturnGuide g,vec3 N,vec3 U,vec3 V,vec2 u) {
    vec2 t=tan(g.angle+g.span*u);
    return normalize(N+U*t.x+V*t.y);
}
float returnDensity(ReturnGuide g,vec3 N,vec3 U,vec3 V,vec3 d) {
    float c=dot(N,d);
    if(c<=0.)return 0.;
    float r=g.h/c;
    vec2 q=r*vec2(dot(U,d),dot(V,d));
    if(any(lessThan(q,g.lo)) || any(greaterThan(q,g.hi)))return 0.;
    // Area density times squared distance over the projected cosine.
    vec2 density=g.h/(g.span*(g.h*g.h+q*q));
    return density.x*density.y*(r*r/c);
}
