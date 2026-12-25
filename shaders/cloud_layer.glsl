layout(set=0,binding=25) uniform sampler3D cloudBasis;
const float CLOUD_BASE=.94;
const float CLOUD_DEPTH=.68;
const float CLOUD_EXTINCTION=38.;

vec3 cloudPoint(vec3 eye){
    // Kilometres, with an eastward prevailing wind.
    return (eye+frame.stands.xyz)*.001+vec3(12.47,7.36,0.)-vec3(.0085,.0028,0.)*frame.climate.x;
}
vec4 vapour(vec3 p) { return textureLod(cloudBasis,p,0.); }
// A separate, thin high layer. Advect the streaks in world space,
// stretch them along the wind and shear them through broader ripples.
float cirrusDepth(vec3 eye,vec3 d) {
    vec2 r=eye.xy+d.xy*(6.4-eye.z)/max(.03,d.z)-vec2(.013,-.003)*frame.climate.x;
    vec2 uv=vec2(dot(r,vec2(.94,.34)),dot(r,vec2(-.34,.94)));
    vec4 bank=vapour(vec3(uv*vec2(.023,.046),.813));
    vec2 curl=vec2(bank.g,bank.r)*.271;
    vec2 q=uv*vec2(.095,.227)+curl;
    vec4 drifts=vapour(vec3(q*.67,.183));
    vec2 comb=vec2(q.x,q.y*1.86)+.19*drifts.ar;
    vec4 lines=vapour(vec3(comb,.391+bank.a*.12));
    float detail=vapour(vec3(comb*vec2(1.85,2.27)+.061*lines.gr,.203)).g;
    float body=.72*bank.a+.22*bank.r+.31*drifts.a+.193*lines.g+.085*detail;
    return .132*smoothstep(.66,.982,body)*smoothstep(.064,.22,d.z);
}
float weatherAt(vec2 p) {
    vec4 system=vapour(vec3(p*.054,.421));
    return clamp(.122+.79*system.a+.35*(system.r-.44),0.,1.);
}
float cloudDensity(vec3 p, float detail) {
    float h=(p.z-CLOUD_BASE)/CLOUD_DEPTH;
    if(h<=0. || h>=1.)return 0.;
    vec2 r=p.xy+vec2(-.13,.034)*h;
    float weather=weatherAt(r);
    weather+=frame.storm.x*(.51-weather*.43);
    // The small clouds of a fine day go when the ground gets no more sun.
    if(byHour())weather-=.2*frame.highCloud.w*(1.-frame.storm.x);
    float top=.42+.92*(weather-.35);
    vec3 uv=vec3(r*.315,h*.177);
    vec4 body=vapour(uv);
    float floorH=.046+.084*(body.g-.5)+.069*(body.a-.5);
    float cap=smoothstep(floorH,floorH+.065,h)*(1.-smoothstep(top-.22,top+.32,h));
    float mass=.47*body.r+.53*body.a;
    float field=mass+.80*(weather-.48)-.534-.34*(1.-cap)+.27*(body.g-.46);
    if(field<-.195 || cap<.0001)return 0.;
    if(detail>0.) {
        float age=frame.climate.x;
        vec3 curl=uv*4.13+vec3(.49,.17,-.0009*age)+body.bgr*.089;
        vec4 wisps=vapour(curl);
        float small=dot(wisps.rgb-vec3(.46),vec3(.187,.112,.040));
        vec4 filaments=vapour(curl*3.81+wisps.bgr*.106);
        small+=detail*dot(filaments.rgb-vec3(.46),vec3(.073,.039,.019));
        field+=detail*small;
    }
    return cap*smoothstep(.005,.181,field);
}
float sunCloud(vec3 p,vec3 sun) {
    // Optical depth to the sun. Use progressively wider intervals as
    // the light path leaves the detailed outer curls of the cloud.
    float tau=0.,d=.0,ds=.044;
    for(int k=0;k<6;k++){
        if(p.z+sun.z*(d+.5*ds)>CLOUD_BASE+CLOUD_DEPTH)break;
        tau+=ds*cloudDensity(p+sun*(d+.5*ds),0.);
        d+=ds;
        ds*=1.47;
    }
    return tau*CLOUD_EXTINCTION;
}
