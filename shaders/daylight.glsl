// A simple over-land sky for outdoor scenes. Trace escape to it for every
// bounce. The narrow source has its own physical geometry and sampler.
float vapourHash(vec2 p) {
    vec3 h=fract(p.xyx*vec3(.1031,.11369,.13787));
    h+=dot(h,h.yzx+19.19);
    return fract((h.x+h.y)*h.z);
}
float vapour(vec2 p) {
    vec2 f=fract(p);
    f=f*f*(3.-2.*f);
    vec2 i=floor(p);
    return mix(mix(vapourHash(i),vapourHash(i+vec2(1,0)),f.x),
               mix(vapourHash(i+vec2(0,1)),vapourHash(i+1.),f.x),f.y);
}
vec3 daylight(vec3 d) {
    if(frame.daylight.w==0.)return vec3(0.);
    vec3 sun=normalize(frame.lightCenter.xyz);
    float mu=max(dot(d,sun),0.);
    float h=clamp(d.z,0.,1.);
    vec3 horizon=vec3(.82,.93,1.06)*frame.daylight.w;
    vec3 air=mix(frame.daylight.rgb,horizon,exp(-3.9*h));
    air+=frame.daylight.w*vec3(1.,.80,.56)*(.18*mu*mu+.45*pow(mu,20.)+3.2*pow(mu,360.));
    // Broken layers at different frequencies, projected above the horizon.
    if(h>.018) {
        vec2 p=d.xy/(h+.06)*1.24+vec2(23.,43.);
        mat2 turn=mat2(1.65,-1.18,1.18,1.65);
        float n=0.,amp=.54;
        for(int i=0;i<6;i++) {
            n+=amp*vapour(p);
            p=turn*p;
            amp*=.48;
        }
        float k=smoothstep(.46,.66,n)*smoothstep(.018,.24,h);
        vec3 cloud=mix(vec3(1.27,1.28,1.33),vec3(.63,.71,.84),smoothstep(.46,.84,n));
        air=mix(air,cloud*frame.daylight.w*(1.+.72*mu*mu),k*(1.-smoothstep(.92,1.,mu)));
    }
    return air*mix(.12,1.,smoothstep(-.08,.008,d.z));
}
