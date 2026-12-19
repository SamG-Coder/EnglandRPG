// A mixture of the BSDF and projected rectangles at the physical
// door and shutter openings. These proposals carry NO radiance. A
// sampled path still sees the real sill, eaves, shutter and exterior.
struct Openings {
    float total;
    float rate;
};

float windowWeight(int j, vec3 p, vec3 n) {
    vec4 mid=frame.windows[2*j], edge=frame.windows[2*j+1];
    vec3 d=mid.xyz-p;
    float height=mid.w, width=1./edge.z;
    float projected=abs(dot(d.xy,vec2(-edge.y,edge.x)))*edge.z;
    float r2=width*width+height*height;
    float front=max(0.,dot(d,n)+.55*sqrt(r2));
    float d2=dot(d,d)+.27*r2;
    return edge.w*projected*front/(d2*d2);
}

Openings windowGuide(vec3 p, vec3 n, float rate) {
    float total=0.;
    for(int j=0;j<int(frame.climate.w);j++)total+=windowWeight(j,p,n);
    return Openings(total,total>1.e-6?rate:0.);
}

vec3 windowDirection(vec3 p, vec3 n, Openings g, vec2 u, float xi) {
    float choice=xi*g.total;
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
        if(abs(side)<1.e-8)continue;
        vec3 gap=mid.xyz-p;
        float t=dot(gap.xy,perp)/side;
        if(t<=0.)continue;
        vec3 off=d*t-gap;
        if(abs(off.z)<=mid.w && abs(dot(off.xy,axis))*edge.z<=1.)
            sum+=windowWeight(j,p,n)*(t*t)/(abs(side)*edge.w);
    }
    return mix(fallback,sum/g.total,g.rate);
}
