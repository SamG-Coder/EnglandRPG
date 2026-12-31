// Two world-aligned precipitation grids follow the eye in whole cells.
// p.xy + p.z * drift is invariant along a falling drop. A lookup queries
// the same line through space from either side of the camera.
#define OUTDOOR_RAIN
const int RAIN_SIDE=384;
const uint RAIN_BEGIN=SHADE_BEGIN+SHADE_SIZE*SHADE_SIZE;

vec3 rainHorizon() {
    vec3 grey=vec3(.232,.251,.277)*(1.24-.35*frame.storm.x);
    if(byHour())grey*=frame.lowCloud.w;
    return grey;
}
uint rainHash(uint n) {
    n=(n^(n>>16))*0x7feb352du;
    n=(n^(n>>15))*0x846ca68bu;
    return n^(n>>16);
}
uint rainSeed(ivec2 cell) {
    return rainHash(uint(cell.x)*0x9e3779b9u+uint(cell.y)*0x85ebca6bu);
}
vec2 rainNoise(uint x) { return vec2(x&65535u,x>>16u)*(1./65536.); }
float rainPitch(int level) { return level==0?.0625:.25; }
vec2 rainPlane(vec3 p) { return p.xy+p.z*frame.fall.xy; }
ivec2 rainOrigin(int level) {
    return ivec2(floor(rainPlane(frame.eye.xyz)/rainPitch(level)))-RAIN_SIDE/2;
}
uint rainIndex(ivec2 c,int level) {
    return RAIN_BEGIN+uint(c.x+RAIN_SIDE*(c.y+level*RAIN_SIDE));
}
// Behind the two grids lies one of what drips from the eaves, by where it lands:
// the place within the cell, how often, at what moment, and how much.
uint dripIndex(ivec2 c) { return rainIndex(c,2); }
vec2 rainColumn(ivec2 cell,int level) {
    // Stable jitter keeps the drop positions from drawing a visible grid.
    vec2 jitter=(rainNoise(rainSeed(cell))-.5)*.74;
    return (vec2(cell)+.5+jitter)*rainPitch(level);
}
float rainReach(vec4 cell,float z,float pitch) {
    // Compare heights before interpolation to keep a wall vertical. Close
    // blades and litter intercept rain but pass moisture to the soil.
    float pass=smoothstep(.03,.12+pitch,cell.x-z);
    return mix(1.,cell.y,pass);
}
float rainLevel(vec3 p,int level) {
    float pitch=rainPitch(level);
    vec2 cell=rainPlane(p)/pitch-.5;
    ivec2 c=ivec2(floor(cell))-rainOrigin(level);
    vec2 f=fract(cell);
    uint i=rainIndex(c,level);
    vec2 a=vec2(rainReach(skyData[i],p.z,pitch),rainReach(skyData[i+1u],p.z,pitch));
    i+=uint(RAIN_SIDE);
    vec2 b=vec2(rainReach(skyData[i],p.z,pitch),rainReach(skyData[i+1u],p.z,pitch));
    vec2 q=mix(a,b,f.y);
    return mix(q.x,q.y,f.x);
}
float rainExposure(vec3 p) {
    vec2 r=abs(rainPlane(p)-rainPlane(frame.eye.xyz));
    float d=max(r.x,r.y);
    if(d<9.)return rainLevel(p,0);
    if(d>46.)return 1.;
    float far=rainLevel(p,1);
    if(d<11.5)return mix(rainLevel(p,0),far,smoothstep(9.,11.5,d));
    return mix(far,1.,smoothstep(36.,46.,d));
}

// On the ground the wet goes some way in under a roof and behind a house. The
// wind turns, drops spring in, and what falls there runs on over the stones.
float rainReached(vec3 p) {
    float here=rainExposure(p);
    if(here>.95)return here;
    vec2 way=length(frame.fall.xy)>.01?normalize(frame.fall.xy):vec2(1.,0.);
    for(int k=1;k<=4;k++) {
        float far=.55*float(k);
        vec3 aside=vec3(way*far,0.);
        float near=max(rainExposure(p+aside),rainExposure(p-aside));
        here=max(here,near*(1.-.62*smoothstep(.9,2.6,far)));
    }
    return here;
}

float moistureNoise(vec2 p) {
    ivec2 i=ivec2(floor(p));
    vec2 f=smoothstep(vec2(0.),vec2(1.),fract(p));
    float a=rainNoise(rainSeed(i)).x;
    float b=rainNoise(rainSeed(i+ivec2(1,0))).x;
    float c=rainNoise(rainSeed(i+ivec2(0,1))).x;
    float d=rainNoise(rainSeed(i+1)).x;
    return mix(mix(a,b,f.x),mix(c,d,f.x),f.y);
}

// Estimate the lip of a hollow and its easiest downhill exit over the
// same quarter-metre footprint. A rut may be deep across the wheel bed
// but nearly open along it. Only opposing soil samples can form a bank.
float rainHollow(uint i) {
    const uint n=uint(RAIN_SIDE)*4u;
    vec4 left=skyData[i-4u],right=skyData[i+4u];
    vec4 down=skyData[i-n],up=skyData[i+n];
    vec4 centre=skyData[i];
    vec2 a=vec2(left.x,down.x)-centre.x;
    vec2 b=vec2(right.x,up.x)-centre.x;
    vec2 ground=vec2(left.w*right.w,down.w*up.w)*centre.w;
    vec2 low=min(a,b)*ground;
    vec2 depth=ground*clamp(.5*(a+b)+low,vec2(0.),vec2(.05));
    float closed=smoothstep(-.019,.008,min(low.x,low.y));
    return max(depth.x,depth.y)*mix(.34,1.,closed);
}
float retainedWater(vec3 p) {
    vec2 g=rainPlane(p)/rainPitch(0)-.5;
    ivec2 c=ivec2(floor(g))-rainOrigin(0);
    if(any(lessThan(c,ivec2(4))) || any(greaterThanEqual(c,ivec2(RAIN_SIDE-5))))return 0.;
    uint i=rainIndex(c,0);
    vec2 t=fract(g);
    float a=mix(rainHollow(i),rainHollow(i+1u),t.x);
    i+=uint(RAIN_SIDE);
    float b=mix(rainHollow(i),rainHollow(i+1u),t.x);
    float basin=smoothstep(.008,.05,mix(a,b,t.y));
    vec2 r=abs(rainPlane(p)-rainPlane(frame.eye.xyz));
    return basin*(1.-smoothstep(8.5,11.,max(r.x,r.y)));
}

float soilPores(vec3 pos) {
    return .62*moistureNoise(pos.xy*1.43)+.38*moistureNoise(pos.xy*6.7);
}
float soilFilm(vec3 pos,float pores,float amount,float normalZ,float turf) {
    float grain=moistureNoise(pos.xy*23.1)+.21*moistureNoise(pos.xy*67.3);
    float retention=.51*retainedWater(pos)+1.04*pores+.31*grain+.55*amount;
    return smoothstep(1.16,1.61,retention)*smoothstep(.942,.993,normalZ)
        *(1.-smoothstep(.12,.93,turf))*smoothstep(.22,.78,amount);
}

// Composite the finite shutter exposure in linear light once, outside
// temporal history. The HUD and material diagnostics stay unaffected.
vec3 rainFilm(vec3 surface,uint i) {
    // The eaves go on dripping after the rain, as long as rain.rs lets them.
    if((frame.storm.y==0. && frame.storm.z==0.) || frame.mode.w!=0u)return surface;
    uint word=encoded[i];
    if(word==0u)return surface;
    float depth=float(word&65535u)/4096.;
    float scattered=float(word>>16u)/4096.;
    vec3 light=vec3(.955,1.,1.085)*frame.daylight.w*(scattered/max(depth,.0001));
    return mix(surface,light,1.-exp(-depth));
}

// A falling column and its impact use the same trajectory and clock.
// Vertical phases are independent of the camera and the update rate.
struct Drop {
    float speed, gap, phase;
    vec2 noise;
};
Drop fallingDrop(uint seed,vec2 dice) {
    float speed=mix(3.6,7.9,dice.y);
    vec2 noise=rainNoise(rainHash(seed^0xd24187edu));
    // An integral number of periods in 64 s allows a bounded clock
    // without a jump at wrap. Keep the gap longer than a visible ring.
    float hz=round(64.*min(2.4,speed/mix(2.35,4.2,noise.x)))/64.;
    float gap=speed/hz;
    float phase=fract(noise.y-frame.storm.w*hz);
    return Drop(speed,gap,phase,noise);
}
float impactTime(Drop drop,float z) {
    return fract(z/drop.gap-drop.phase)*drop.gap/drop.speed;
}
float dropDensity() { return .71*frame.storm.y; }

// Resolve one large impact per 3 x 3 group of columns. Its radial slope
// drives Fresnel and the direction of both reflected and transmitted
// rays. Smaller drops contribute the short surface chop and spray.
vec2 impactSlopes(vec3 p,float range) {
    float scale=1.-smoothstep(6.,20.,range);
    if(scale<=0. || frame.storm.y<=0.)return vec2(0.);
    vec2 slope=vec2(0.);
    vec2 uv=rainPlane(p);
    ivec2 base=ivec2(floor(uv/(3.*rainPitch(0))));
    for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++) {
        ivec2 group=base+ivec2(i,j);
        ivec2 cell=group*3+ivec2(rainNoise(rainSeed(group))*3.);
        uint key=rainSeed(cell);
        vec2 dice=rainNoise(rainHash(key));
        if(dice.x>dropDensity())continue;
        vec2 delta=uv-rainColumn(cell,0);
        float radius=length(delta);
        if(radius>=.18)continue;
        Drop drop=fallingDrop(key,dice);
        float age=impactTime(drop,p.z);
        float wave=radius-age*.43;
        float decay=(1.-smoothstep(.18,.41,age))*(1.-smoothstep(.136,.18,radius));
        float envelope=exp(-wave*wave*1060.)*smoothstep(.0,.043,age)*decay;
        float ring=sin(wave*196.)-.31*cos(wave*123.);
        slope+=envelope*ring*delta/max(radius,.006);
    }
    return .111*scale*slope;
}

// The rings under the eaves are wider and come again at the same places.
vec2 dripSlopes(vec3 p,float range) {
    float scale=1.-smoothstep(7.,14.,range);
    if(scale<=0. || frame.storm.z<=0.)return vec2(0.);
    vec2 uv=rainPlane(p),slope=vec2(0.);
    ivec2 at=ivec2(floor(uv/rainPitch(0))),c=at-rainOrigin(0);
    if(any(lessThan(c,ivec2(3))) || any(greaterThanEqual(c,ivec2(RAIN_SIDE-3))))return slope;
    for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++) {
        ivec2 o=ivec2(i,j);
        vec4 v=skyData[dripIndex(c+o)];
        if(v.y<=0.)continue;
        vec2 delta=uv-(vec2(at+o)+.5)*rainPitch(0)-unpackHalf2x16(floatBitsToUint(v.x));
        float radius=length(delta);
        if(radius>=.15)continue;
        float age=fract(frame.storm.w*v.y+v.z)/v.y;
        float wave=radius-age*.40;
        float decay=(1.-smoothstep(.20,.42,age))*(1.-smoothstep(.10,.15,radius));
        slope+=exp(-wave*wave*760.)*smoothstep(0.,.03,age)*decay*sin(wave*150.)*delta/max(radius,.006);
    }
    return .21*scale*slope;
}
// How much of the ground here is wet from it.
float dripWater(vec3 p) {
    vec2 uv=rainPlane(p);
    ivec2 at=ivec2(floor(uv/rainPitch(0))),c=at-rainOrigin(0);
    if(any(lessThan(c,ivec2(3))) || any(greaterThanEqual(c,ivec2(RAIN_SIDE-3))))return 0.;
    float dry=1.;
    for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++) {
        ivec2 o=ivec2(i,j);
        vec4 v=skyData[dripIndex(c+o)];
        if(v.y<=0.)continue;
        vec2 delta=uv-(vec2(at+o)+.5)*rainPitch(0)-unpackHalf2x16(floatBitsToUint(v.x));
        dry*=1.-.86*exp(-dot(delta,delta)/.0075)*smoothstep(0.,.10,v.w);
    }
    vec2 r=abs(uv-rainPlane(frame.eye.xyz));
    return (1.-dry)*(1.-smoothstep(9.,11.5,max(r.x,r.y)));
}

// Water on a hard roof runs down in small streams between the tiles, thicker
// and thinner in turn, over a film that never quite stands still. n is the
// normal of the roof, and what comes back is a new one, how thick it runs and
// where it glints.
vec3 roofRun(vec3 pos,vec3 n,float range,out vec2 runs) {
    runs=vec2(0.);
    float flat_=length(n.xy);
    float much=max(frame.storm.y,.35*frame.storm.z*frame.storm.z);
    float scale=1.-smoothstep(6.,17.,range);
    if(flat_<.2 || much<.02 || scale<=0.)return n;
    // Neighbouring tiles tilt a little. They share their streams all the same.
    const float TURN=6.2831853/48.;
    float turn=floor(atan(n.y,n.x)/TURN+.5)*TURN;
    vec2 way=vec2(cos(turn),sin(turn));
    vec3 across=vec3(-way.y,way.x,0.),down=normalize(vec3(way*n.z,-flat_));
    float u=dot(pos.xy,across.xy),v=-pos.z/max(.3,flat_),t=frame.storm.w;
    vec2 slope=vec2(0.);
    for(int k=0;k<2;k++) {
        float lane=k==0?.190:.105;
        float bend=.020*sin(v*5.3+float(k)*2.1)+.007*sin(v*17.+1.7*float(k));
        float cell=floor((u+bend)/lane);
        vec2 dice=rainNoise(rainHash(rainSeed(ivec2(int(cell),48*k+int(turn/TURN)))));
        if(dice.x>.40+.60*much)continue;
        float x=u+bend-(cell+.3+.4*dice.y)*lane;
        float w=mix(.0120,.0260,dice.y)*(k==0?1.:.6);
        float beat=round(64.*mix(.55,1.25,dice.x))/64.;
        float swell=.66+.34*sin(6.2831853*(v*mix(1.1,2.3,dice.y)-t*beat)+9.*dice.x);
        float h=exp(-x*x/(w*w))*swell;
        slope.x+=-2.*x/w*h;
        // Its middle is dark, and one of its sides catches the light.
        runs=max(runs,vec2(h,2.2*max(0.,-x/w)*h));
    }
    // The film between them, driven by every drop that strikes.
    slope.y+=.20*sin(v*61.-t*round(64.*3.1)/64.*6.2831853+4.*sin(u*37.))
        +.05*sin(v*113.-t*round(64.*5.3)/64.*6.2831853+3.*sin(u*71.));
    slope+=1.6*impactSlopes(pos,range);
    slope*=scale*smoothstep(.02,.3,much)*vec2(.80,.30);
    return normalize(n-slope.x*across-slope.y*down);
}
