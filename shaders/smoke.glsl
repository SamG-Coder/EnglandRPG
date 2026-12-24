// Smoke of a hearth that leaves the roof through a louvre. It rises slowly,
// bends over with the wind, spreads and is torn into wisps on the way.
// Metres in a second, across and up.
const vec3 PLUME_WAY=vec3(.95,.32,.85);
const float PLUME_HIGH=11.;

float smokeHash(ivec3 c) {
    uint h=uint(c.x)*0x9e3779b9u^uint(c.y)*0x85ebca6bu^uint(c.z)*0xc2b2ae35u;
    return float(rainHash(h)&0xffffu)*(1./65535.);
}
float smokeNoise(vec3 p) {
    ivec3 c=ivec3(floor(p));
    vec3 f=fract(p);
    f=f*f*(3.-2.*f);
    vec4 low=vec4(smokeHash(c),smokeHash(c+ivec3(1,0,0)),smokeHash(c+ivec3(0,1,0)),smokeHash(c+ivec3(1,1,0)));
    vec4 top=vec4(smokeHash(c+ivec3(0,0,1)),smokeHash(c+ivec3(1,0,1)),smokeHash(c+ivec3(0,1,1)),smokeHash(c+ivec3(1,1,1)));
    vec4 m=mix(low,top,f.z);
    return mix(mix(m.x,m.y,f.x),mix(m.z,m.w,f.x),f.y);
}
// The middle of the plume at a height over the louvre, and its half width.
vec3 plumeMiddle(float up,float own,float t) {
    float bend=up*up/(up+1.6);
    vec2 sway=vec2(sin(.75*up-.62*t+own),sin(.61*up-.47*t+2.3*own))*(.07*up);
    return vec3(PLUME_WAY.xy/PLUME_WAY.z*bend+sway,.30+.17*up);
}
float plumeDensity(vec3 q,float own,float t) {
    if(q.z<=0. || q.z>=PLUME_HIGH)return 0.;
    vec3 middle=plumeMiddle(q.z,own,t);
    vec2 off=q.xy-middle.xy;
    float r2=dot(off,off)/(middle.z*middle.z);
    if(r2>5.)return 0.;
    vec3 s=q-PLUME_WAY*t+vec3(own*17.);
    float torn=.55*smokeNoise(s*1.35)+.30*smokeNoise(s*3.1+4.)+.15*smokeNoise(s*7.3+9.);
    torn=smoothstep(.30+.018*q.z,.78,torn);
    return exp(-r2)*torn*(.09/(middle.z*middle.z))*smoothstep(0.,.35,q.z)*
           (1.-smoothstep(.45*PLUME_HIGH,PLUME_HIGH,q.z));
}
// What the plumes add before the first surface, and how much they leave of it.
vec4 plumeSight(vec3 o,vec3 d,float extent) {
    vec4 result=vec4(0.,0.,0.,1.);
    float t=frame.climate.x;
    for(int i=0;i<int(frame.town.x);i++) {
        vec4 it=frame.smokes[i];
        vec3 rel=o-it.xyz;
        float own=6.28*fract(sin(dot(it.xy,vec2(12.9898,78.233)))*43758.5453);
        // The nearest it comes to the chord of the plume.
        vec3 tip=plumeMiddle(PLUME_HIGH,own,t);
        vec3 axis=normalize(vec3(tip.xy,PLUME_HIGH));
        float c=dot(d,axis),sine=max(1.-c*c,.02);
        float along=(dot(rel,axis)*c-dot(rel,d))/sine;
        float up=clamp((dot(rel,axis)+along*c)*axis.z,0.,PLUME_HIGH);
        float wide=2.6*(.30+.17*up)+.9;
        along=clamp(along,0.,extent);
        vec3 near=rel+along*d-axis*clamp(dot(rel+along*d,axis),0.,PLUME_HIGH/axis.z);
        float left=wide*wide-dot(near,near);
        if(left<=0.)continue;
        float reach=min(sqrt(left/sine),14.);
        float a=max(0.,along-reach),b=min(extent,along+reach);
        if(a>=b)continue;
        const int STEPS=9;
        float ds=(b-a)/float(STEPS),thick=0.;
        for(int j=0;j<STEPS;j++)
            thick+=plumeDensity(rel+(a+(float(j)+.5)*ds)*d,own,t);
        thick*=ds*6.3*it.w;
        if(thick<=.0005)continue;
        // White ash and tar in small drops: most of the light goes on ahead.
        vec3 sun=normalize(frame.lightCenter.xyz);
        float ahead=dot(d,sun);
        float phase=.0796*(.51/pow(1.49-1.4*ahead,1.5)*.6+.4);
        vec3 dome=.5*(skyDome(normalize(vec3(-sun.xy,.6))).rgb+skyDome(vec3(0.,0.,1.)).rgb);
        vec3 light=dome*frame.daylight.w*.62+solarRadiance(it.xyz)*(SUN_OMEGA*phase);
        float keep=exp(-thick);
        result.rgb+=result.a*(1.-keep)*vec3(.80,.82,.86)*light;
        result.a*=keep;
    }
    return result;
}
