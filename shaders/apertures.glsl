// A mixture of the BSDF and projected rectangles at the physical
// door and shutter openings. These proposals carry NO radiance. A
// sampled path still sees the real sill, eaves, shutter and exterior.
struct Openings {
    float total;
    float rate;
    float patchRate;
};

float windowWeight(int j, vec3 p, vec3 n) {
    vec4 mid=frame.windows[2*j], edge=frame.windows[2*j+1];
    vec3 d=mid.xyz-p;
    float projected=abs(dot(d.xy,vec2(-edge.y,edge.x)))*edge.z;
    float r2=dot(edge.xy,edge.xy)+mid.w*mid.w;
    float front=max(0.,dot(d,n)+.55*sqrt(r2));
    float d2=dot(d,d)+.27*r2;
    return edge.w*projected*front/(d2*d2);
}

Openings windowGuide(vec3 p, vec3 n, float rate) {
    float total=0.;
    for(int j=0;j<int(frame.climate.w);j++)total+=windowWeight(j,p,n);
    vec3 d=frame.sunPatch.xyz-p;
    float r2=max(.0001,dot(d,d));
    float weight=frame.sunPatch.w*max(0.,dot(n,d))*max(0.,-d.z)/(r2*r2);
    float towardFloor=.45*smoothstep(.0005,.005,weight)*smoothstep(.05,.2,-d.z);
    return Openings(total,total>1.e-6?rate:0.,towardFloor);
}

vec3 windowDirection(vec3 p, vec3 n, Openings g, vec2 u, float xi) {
    if(xi<g.patchRate) {
        vec2 offset=frame.patchU.xy*(2.*u.x-1.)+frame.patchV.xy*(2.*u.y-1.);
        return normalize((frame.sunPatch.xyz-p)+vec3(offset,0.));
    }
    float choice=(xi-g.patchRate)/(1.-g.patchRate)*g.total;
    int pick=0;
    for(int j=0;j<int(frame.climate.w);j++) {
        float w=windowWeight(j,p,n);
        if(w<=0.)continue;
        pick=j;
        choice-=w;
        if(choice<=0.)break;
    }
    vec4 mid=frame.windows[2*pick],edge=frame.windows[2*pick+1];
    return normalize(mid.xyz-p+vec3(edge.xy*(2.*u.x-1.),mid.w*(2.*u.y-1.)));
}

// Include every intersected rectangle, including overlapping projections.
// Convert a probability per square metre into one per steradian.
float windowDensity(vec3 p, vec3 n, Openings g, vec3 d, float fallback) {
    if(g.rate<=0.)return fallback;
    float sum=0.;
    for(int j=0;j<int(frame.climate.w);j++) {
        vec4 mid=frame.windows[2*j],edge=frame.windows[2*j+1];
        vec2 axis=edge.xy*edge.z, perp=vec2(-axis.y,axis.x);
        float side=dot(d.xy,perp);
        float span=abs(side);
        vec3 gap=mid.xyz-p;
        float travel=dot(gap.xy,perp);
        if(span<1.e-8 || travel*side<=0.)continue;
        // Multiply the plane hit and both extents by the same |side|.
        // Only a rectangle containing the hit needs a distance or PDF.
        vec3 off=d*travel-gap*side;
        if(abs(off.z)>mid.w*span || abs(dot(off.xy,axis))*edge.z>span)continue;
        float t=travel/side;
        sum+=windowWeight(j,p,n)*(t*t)/(span*edge.w);
    }
    // Sum the densities even if the projected targets overlap a window.
    float target=0.;
    if(g.patchRate>0. && d.z<0.) {
        float t=(frame.sunPatch.z-p.z)/d.z;
        vec2 offset=(p.xy-frame.sunPatch.xy)+t*d.xy;
        vec2 uv=vec2(dot(offset,frame.patchU.zw),dot(offset,frame.patchV.zw));
        if(all(lessThanEqual(abs(uv),vec2(1.))))target=t*t/(-d.z*frame.sunPatch.w);
    }
    return mix(fallback,mix(sum/g.total,target,g.patchRate),g.rate);
}
