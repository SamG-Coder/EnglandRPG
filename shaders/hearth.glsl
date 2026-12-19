// A thin emitting volume over blackened billets. The same normalised
// density is integrated along the camera segment and importance sampled
// for light paths. Each wisp bends continuously as it rises.
struct Tongue {
    vec3 root;
    float width, height;
    vec2 lean;
    float phase, intensity;
};
const int LOBES=7;
const float FLAME_PI=3.14159265359;

Tongue tongue(vec4 fire,int k) {
    float arm=float(k);
    float t=frame.climate.x+fire.x*2.16+arm*3.6;
    float a=sin(9.7*t+sin(6.83*t)), b=sin(13.2*t+1.24*cos(5.7*t));
    float swell=sin(frame.climate.x*6.4+fire.y)+.57*b;
    float rise=.21+.049*swell+.058*a;
    if(k==0)rise+=.184;
    if(k==3 || k==5)rise+=.079;
    vec2 root=vec2(.097*cos(arm*2.55),.131*sin(arm*2.55));
    if(k==0)root*=.15;
    vec2 bend=vec2(.023+.047*b,-.012+.036*a)-.28*root;
    float width=.041+.007*a;
    float energy=fire.w*(1.+.087*swell+.06*a)/float(LOBES);
    return Tongue(fire.xyz+vec3(root,-.028),width,rise,bend,9.31*t+.76*b,energy);
}

// For height fraction h use 3(1-h)^2. The horizontal cross section
// has its own normalised quadratic profile, even at a moving pinch.
vec3 sliceAt(Tongue f,float h) {
    float turn=f.phase-h*9.83;
    vec2 bend=h*(f.lean+vec2(.028*sin(turn),.022*cos(turn*1.27)));
    bend+=.011*h*vec2(cos(2.31*turn),sin(2.86*turn));
    float width=f.width*(1.-h)*(.88+.53*h+.22*sin(turn*1.8)+.095*cos(turn*3.17));
    return vec3(bend,max(width,1.e-6));
}
vec3 flameColor(float h,float r2) {
    float hot=(1.-smoothstep(.06,.76,h))*(1.-smoothstep(.09,.99,r2));
    return vec3(1.,.042+.337*hot,.000065+.007*hot*hot);
}

vec3 flameIntegral(Tongue f,vec3 o,vec3 d,float lo,float hi) {
    vec3 q=o-f.root;
    if(abs(d.z)>1.e-6) {
        float z0=-q.z/d.z,z1=(f.height-q.z)/d.z;
        lo=max(lo,min(z0,z1));
        hi=min(hi,max(z0,z1));
    }
    if(lo>=hi)return vec3(0.);
    // Bound the curved axis by a straight cylinder with a small margin.
    vec2 source=q.xy-q.z*f.lean/f.height;
    vec2 axis=d.xy-d.z*f.lean/f.height;
    float den=dot(axis,axis);
    if(den>1.e-8) {
        float mid=-dot(axis,source)/den;
        vec2 closest=source+mid*axis;
        float gap=.088*.088-dot(closest,closest);
        if(gap<=0.)return vec3(0.);
        float halfLen=sqrt(gap/den);
        lo=max(lo,mid-halfLen);
        hi=min(hi,mid+halfLen);
    }
    if(hi<=lo)return vec3(0.);
    const int STEPS=52;
    float stepSize=(hi-lo)/float(STEPS);
    vec3 total=vec3(0.);
    for(int j=0;j<STEPS;j++) {
        vec3 p=q+(lo+stepSize*(float(j)+.5))*d;
        float h=p.z/f.height;
        if(h<0. || h>=1.)continue;
        vec3 slice=sliceAt(f,h);
        vec2 xy=(p.xy-slice.xy)/slice.z;
        float r2=dot(xy,xy);
        if(r2>=1.)continue;
        float density=(1.-h)/slice.z;
        total+=flameColor(h,r2)*((1.-r2)*density*density);
    }
    return total*(6.*stepSize*f.intensity/(FLAME_PI*f.height));
}

vec3 fireSight(vec3 o,vec3 d,float extent) {
    vec3 result=vec3(0.);
    for(int i=0;i<int(frame.climate.y);i++) {
        vec4 fire=frame.fires[i];
        vec3 offset=fire.xyz+vec3(0.,0.,.232)-o;
        float at=dot(d,offset);
        vec3 delta=offset-d*clamp(at,0.,extent);
        if(fire.w<=0. || dot(delta,delta)>.217)continue;
        for(int k=0;k<LOBES;k++) {
            result+=flameIntegral(tongue(fire,k),o,d,max(at-.47,0.),min(at+.47,extent));
        }
    }
    return result;
}

#ifdef FIRE_CONNECTION
void connectFire(vec3 p,int source,Surface s,vec3 wo,vec3 weight,vec3 share,
                 bool primaryHit,inout vec3 sum,inout vec3 highlights) {
    for(int i=0;i<int(frame.climate.y);i++) {
        vec4 fire=frame.fires[i];
        vec3 center=fire.xyz-p;
        // Distant openings have a small solid angle. Thin the attempts
        // with roulette, retaining the reciprocal sampling probability.
        float chance=min(1.,34./max(.001,dot(center,center)));
        if(fire.w<=0. || rand()>=chance)continue;
        int k=min(int(rand()*float(LOBES)),LOBES-1);
        Tongue l=tongue(fire,k);
        vec2 xi=random2();
        float h=1.-pow(max(1.e-8,1.-xi.x),1./3.),angle=6.28318530718*xi.y;
        float r2=1.-sqrt(1.-rand());
        vec3 slice=sliceAt(l,h);
        vec2 xy=slice.xy+slice.z*sqrt(r2)*vec2(cos(angle),sin(angle));
        vec3 toLight=l.root-p+vec3(xy,h*l.height);
        float d2=dot(toLight,toLight);
        if(d2<16.*EPS*EPS)continue;
        float r=sqrt(d2);
        vec3 wi=toLight/r;
        float pdf,spec;
        vec3 f=evaluate(s,wo,wi,pdf,spec);
        if(pdf<=0. || occluded(p,wi,r,source))continue;
        vec3 e=weight*flameColor(h,r2)*(float(LOBES)*l.intensity/(chance*d2));
        sum+=e*f;
        highlights+=primaryHit?e*spec:share*e*f;
    }
}
#endif
