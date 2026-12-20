// Fused perspective reconstruction, METHOD 2 / REVISION 3 of the Studio
// control. Render pixels carry unjittered previous-minus-current motion.
// Display pixels carry colour, sample mass and the preceding hit record.
layout(set=1,binding=0,rgba16f) readonly uniform image2D sourceFilm;
layout(set=1,binding=2,rg16f) readonly uniform image2D velocity;
layout(set=1,binding=4,rgba16f) uniform image2D result;
layout(set=1,binding=5,rgba16f) uniform image2D alternate;
layout(set=1,binding=6,rgba32ui) uniform uimage2D meta0;
layout(set=1,binding=7,rgba32ui) uniform uimage2D meta1;

ivec2 bounded(ivec2 p) { return clamp(p,ivec2(0),ivec2(frame.film.xy)-1); }
vec3 sampleAt(ivec2 p) { return imageLoad(sourceFilm,bounded(p)).rgb; }

vec4 coeff(float t) {
    float u=1.-t;
    return vec4(-t*u*u, 2.-5.*t*t+3.*t*t*t, 2.-5.*u*u+3.*u*u*u, -u*t*t)*.5;
}

bool odd() { return (frame.mode.z&1u)!=0u; }
vec4 oldColor(ivec2 p) { return odd()?imageLoad(result,p):imageLoad(alternate,p); }
uvec4 oldHit(ivec2 p) { return odd()?imageLoad(meta0,p):imageLoad(meta1,p); }
void finishPixel(ivec2 p,vec3 color,float mass,uvec4 hit) {
    vec4 c=vec4(clamp(color,vec3(0.),vec3(64000.)),mass);
    temporalPixel=c;
    if(odd()) {imageStore(alternate,p,c);imageStore(meta1,p,hit);}
    else {imageStore(result,p,c);imageStore(meta0,p,hit);}
}

struct Current { vec3 rgb,low,high; float weight; };
Current currentAt(vec2 at,ivec2 center) {
    vec3 sum=vec3(0.),lo=vec3(65504.),hi=vec3(0.);
    float total=0.;
    for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++) {
        ivec2 q=center+ivec2(i,j);
        vec3 c=sampleAt(q);
        lo=min(lo,c);hi=max(hi,c);
        vec2 d=vec2(q)-at;
        // The footprint is close to an output pixel. Carry the actual
        // support through history when the jittered sample misses it.
        float w=exp2(-10.0*dot(d,d));
        total+=w; sum+=c*w;
    }
    return Current(sum/total,lo,hi,total);
}

// Local motion disagreement distinguishes parallax from translation of
// the same coverage fraction across a silhouette.
float spreadAt(ivec2 p,vec2 center) {
    float r=0.;
    for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++) {
        vec2 d=imageLoad(velocity,bounded(p+ivec2(i,j))).xy-center;
        r=max(r,dot(d,d));
    }
    return sqrt(r);
}

vec3 sharpHistory(vec2 uv,ivec2 extent) {
    ivec2 q=ivec2(floor(uv));
    vec4 x=coeff(fract(uv.x)),y=coeff(fract(uv.y));
    vec3 s=vec3(0.),lo=vec3(65504.),hi=vec3(0.);
    for(int j=0;j<4;j++)for(int i=0;i<4;i++) {
        vec3 v=oldColor(clamp(q+ivec2(i-1,j-1),ivec2(0),extent-1)).rgb;
        if(i>=1 && i<=2 && j>=1 && j<=2) { lo=min(lo,v); hi=max(hi,v); }
        s+=v*(x[i]*y[j]);
    }
    return clamp(s,lo,hi);
}

vec4 historyAt(vec2 uv,ivec2 extent,uvec4 hit,vec4 g,vec2 mv,float spread) {
    if(frame.mode.y==0u)return vec4(0.);
    vec3 sum=vec3(0.);
    float mass=0.;
    vec2 f=fract(uv);
    for(int k=0;k<4;k++) {
        ivec2 offset=ivec2(k&1,k>>1);
        ivec2 q=ivec2(floor(uv))+offset;
        if(any(lessThan(q,ivec2(0)))||any(greaterThanEqual(q,extent)))continue;
        uvec4 prev=oldHit(q);
        vec2 w=mix(1.-f,f,vec2(offset));
        float valid=w.x*w.y;
        float z=uintBitsToFloat(hit.y);
        bool match=prev.x==hit.z && abs(uintBitsToFloat(prev.y)-z)<=.02*z+.0005;
        if(!match && spread>.48)continue;
        if(!match && (hit.z&GLASS)!=0u && length(mv)>.2)continue;
        if(match && spread>.48 && hit.z!=0u && dot(unpackSnorm4x8(prev.w).xyz,g.xyz)<.65)valid*=.4;
        vec4 old=oldColor(q);
        float support=old.a*valid;
        sum+=old.rgb*support;
        mass+=support;
    }
    if(spread<=.48 && mass>0. && length(mv)>.015)return vec4(sharpHistory(uv,extent),mass);
    return vec4(sum/max(.00001,mass),mass);
}

void reconstructPixel() {
    ivec2 p=ivec2(gl_GlobalInvocationID.xy);
    ivec2 extent=imageSize(result);
    if(any(greaterThanEqual(p,extent)))return;
    vec2 scale=vec2(frame.film.xy)/vec2(extent);
    vec2 at=(vec2(p)+.5)*scale-frame.jitter.xy;
    ivec2 q=bounded(ivec2(floor(at+.5)));
    uint i=indexOf(uvec2(q));
    uvec4 h=hitInfo[i];
    vec4 g=guide[i];
    vec2 mv=imageLoad(velocity,q).xy;
    vec2 material=unpackHalf2x16(h.w);
    Current c=currentAt(at,q);
    float spread=spreadAt(q,mv);
    vec4 old=historyAt(vec2(p)+mv/scale,extent,h,g,mv,spread);
    float mass=old.w;
    // sr_input already supplies virtual motion for pure mirrors. Shorten
    // support for parallax and layered motion, then measure local error.
    float cap=mix(9.,2.7,smoothstep(.015,.35,length(mv)));
    if(spread>.48)cap=min(cap,1.2);
    if((h.z&GLASS)!=0u && length(mv)>.04) cap=.25;
    if(material.y>.2 && material.x<.35 && length(mv)>.2)cap=min(cap,1.8);
    vec3 clipped=clamp(old.rgb,c.low,c.high);
    float err=luma(abs(old.rgb-clipped))/(.0002+luma(c.rgb)+luma(old.rgb));
    mass=min(mass,cap)*(1.-smoothstep(.08,.48,err));
    old.rgb=mix(old.rgb,clipped,smoothstep(.02,.35,err));

    // An emitter or an occluder can change illumination even when the
    // surface itself reprojects exactly. Compare the local light in both
    // frames and retain compatible detail. A cut has zero initial mass.
    float transport=max(32.*frame.change.y,1.5*frame.change.z);
    float reactive=smoothstep(.025,.23,transport);
    if(frame.climate.y>0. && frame.change.w>0.) {
        float hot=luma(abs(sampleAt(q)-finalImage[i].rgb));
        float glow=hot/(.00004+luma(sampleAt(q)));
        reactive=max(reactive,smoothstep(.01,.5,glow));
    }
    if(mass>.0 && reactive>.0) {
        vec3 now=vec3(0.),before=vec3(0.);
        ivec2 prev=ivec2(floor(vec2(p)+mv/scale+.5));
        for(int j=-1;j<=1;j++)for(int n=-1;n<=1;n++) {
            ivec2 offset=ivec2(n,j);
            now+=sampleAt(q+offset);
            before+=oldColor(clamp(prev+ivec2(round(vec2(offset)/scale)),ivec2(0),extent-1)).rgb;
        }
        vec3 ratio=(now+.00001)/(before+.00001);
        float distanceY=abs(luma(now)-luma(before))/(.0001+luma(now)+luma(before));
        float activeFraction=reactive*smoothstep(.025,.17,distanceY);
        vec3 adapted=clamp(old.rgb*clamp(ratio,vec3(.45),vec3(2.2)),c.low,c.high);
        old.rgb=mix(old.rgb,adapted,activeFraction);
        mass=min(mass,mix(cap,.35,reactive));
        mass*=1.-activeFraction*smoothstep(.12,.48,distanceY);
    }
    if(mass<.02) {
        // A wider preview fills a new hole without inflating its mass.
        vec3 s=vec3(0.);
        float w=0.;
        for(int j=-1;j<=1;j++)for(int n=-1;n<=1;n++) {
            ivec2 tap=q+ivec2(n,j);
            vec2 d=vec2(tap)-at;
            float t=exp2(-3.7*dot(d,d));
            s+=sampleAt(tap)*t; w+=t;
        }
        c.rgb=s/w;
    }
    vec3 rgb=mix(c.rgb,old.rgb,mass/(mass+c.weight));
    uvec4 meta=uvec4(h.z,floatBitsToUint(g.w),packHalf2x16(mv),packSnorm4x8(vec4(g.xyz,0.)));
    finishPixel(p,rgb,mass+c.weight,meta);
}
