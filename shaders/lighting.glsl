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
