// What a burst throws on the city. It is as wide as its stars have flown, so
// what it casts has soft shadows, and one of them is drawn by how much it gives.
#include "show.glsl"
void connectShow(vec3 p,Hit source,Surface s,vec3 wo,vec3 weight,vec3 share,
                 bool primaryHit,inout vec3 sum,inout vec3 highlights) {
    ShowTable show=ShowTable(frame.show.xy);
    uint n=show.counts.y,tries=primaryHit?2u:1u;
    if(n==0u)return;
    for(uint t=0u;t<tries;t++) {
        float total=0.,chosen=0.;
        uint pick=0u;
        for(uint k=0u;k<n;k++) {
            vec4 at=show.lights[k].at;
            vec3 to=at.xyz-p;
            float d2=dot(to,to)+at.w*at.w*.4;
            float c=dot(to,s.ng)/sqrt(d2);
            c=s.transmit>0.?.35+.65*abs(c):max(c+.5*at.w/sqrt(d2),0.);
            float w=luma(show.lights[k].power.rgb)*c/d2;
            total+=w;
            if(w>0. && rand()*total<=w) {
                pick=k;
                chosen=w;
            }
        }
        if(chosen<=0.)return;
        vec4 at=show.lights[pick].at;
        vec3 way=vec3(random2(),rand());
        float z=2.*way.x-1.,a=2.*PI*way.y;
        vec3 off=vec3(sqrt(max(0.,1.-z*z))*vec2(cos(a),sin(a)),z)*(at.w*sqrt(way.z));
        vec3 to=at.xyz+off-p;
        float d2=dot(to,to);
        if(d2<4.)continue;
        float r=sqrt(d2);
        vec3 wi=to/r;
        float pdf;
        vec3 spec;
        vec3 f=isFibre(s)?fibreResponse(s,wo,wi,true,pdf,spec):evaluate(s,wo,wi,pdf,spec);
        float skip=fibreSkip(s,wi);
        if(pdf<=0. || occluded(p+wi*skip,wi,min(r-skip,900.),source))continue;
        // Eyes close for what goes off right beside them.
        float felt=d2/(d2+28000.);
        vec3 e=weight*show.lights[pick].power.rgb*(felt*total/(chosen*float(tries)*d2));
        // A smooth face mirrors all of the burst and never one point of it.
        vec3 g=min(f,vec3(6.));
        sum+=e*g;
        highlights+=primaryHit?e*min(spec,vec3(6.)):share*e*g;
    }
}
// What water, glass or an eye mirrors of the display along such a way, so far.
vec3 mirroredShow(vec3 d,float metres) {
    ShowTable show=ShowTable(frame.show.xy);
    vec4 it=showMirror(show,d);
    // The mirror holds what the screen shows, so it goes back to light.
    return it.a<metres?it.rgb*(.62/max(frame.view.x,1.e-6)):vec3(0.);
}
