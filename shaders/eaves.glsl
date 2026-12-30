// Water that has run down a roof and leaves it at the eaves. The grids of
// first contacts say where a roof ends above open ground, and a few rays from
// above find its very edge. Nothing in a scene has to be marked for this.
const float EAVES_ABOVE=.9;     // metres of open air under an edge that drips
const float GRAVITY=9.81;

struct Eave {
    vec3 lip;       // where the drops hang
    vec3 land;      // where they arrive
    float hz;       // so many of them in a second
    float phase;
    float feed;     // how much runs down to here
    uint seed;
    bool pond;
};

bool roofed(vec4 v) { return v.x>-9000. && v.y==0. && v.w==0.; }

// The world position of what the drop of a column meets first.
vec3 contactAt(ivec2 cell,int level,float z) {
    return vec3(rainColumn(cell,level)-z*frame.fall.xy,z);
}

// How wet it is up there. After the rain the roofs go on dripping for a while.
float roofWater() {
    return max(frame.storm.y,.12*frame.storm.z*frame.storm.z);
}

bool eaveAt(ivec2 c,int level,out Eave e) {
    const int near=level==0?3:1;
    float pitch=rainPitch(level);
    if(any(lessThan(c,ivec2(8))) || any(greaterThanEqual(c,ivec2(RAIN_SIDE-8))))return false;
    vec4 mid=skyData[rainIndex(c,level)];
    if(!roofed(mid))return false;
    ivec2 origin=rainOrigin(level),cell=origin+c;
    uint seed=rainSeed(cell+ivec2(level*7919,0));
    vec2 dice=rainNoise(rainHash(seed^0x51ed270bu));
    if(dice.x>(level==0?.62:.96))return false;
    // The slope of the roof here, from as much of it as lies around.
    vec3 p=contactAt(cell,level,mid.x);
    vec3 square=vec3(0.);
    vec2 side=vec2(0.);
    int found=0;
    for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++) {
        if(i==0 && j==0)continue;
        ivec2 o=ivec2(i,j)*near;
        vec4 v=skyData[rainIndex(c+o,level)];
        if(!roofed(v))continue;
        vec3 q=contactAt(cell+o,level,v.x)-p;
        if(abs(q.z)>1.5*length(q.xy)+.05)continue;
        square+=vec3(q.x*q.x,q.x*q.y,q.y*q.y);
        side+=q.xy*q.z;
        found++;
    }
    float det=square.x*square.z-square.y*square.y;
    if(found<3 || det<1.e-9)return false;
    vec2 up=vec2(square.z*side.x-square.y*side.y,square.x*side.y-square.y*side.x)/det;
    float steep=length(up);
    if(steep<.14)return false;
    vec2 down=-up/steep;
    // The next cell that way is off the roof, and there is air under the edge.
    ivec2 next=abs(down.x)>abs(down.y)?ivec2(down.x>0.?1:-1,0):ivec2(0,down.y>0.?1:-1);
    float below=skyData[rainIndex(c+next,level)].x;
    float beyond=skyData[rainIndex(c+ivec2(round(down*(level==0?2.3:1.5))),level)].x;
    if(mid.x-max(below,beyond)<EAVES_ABOVE)return false;
    // What has come together on the way down to here.
    float run=0.,z=mid.x,stride=float(near)*pitch;
    vec2 at=vec2(c);
    for(int i=0;i<24;i++) {
        at-=down*float(near);
        ivec2 q=ivec2(round(at));
        if(any(lessThan(q,ivec2(1))) || any(greaterThanEqual(q,ivec2(RAIN_SIDE-1))))break;
        vec4 v=skyData[rainIndex(q,level)];
        float rise=v.x-z;
        if(!roofed(v) || rise<-.08 || rise>1.7*stride+.08)break;
        run+=stride;
        z=v.x;
    }
    if(run<.5)return false;
    // The very edge, between a point on the roof and one beside it.
    vec2 on=p.xy,off=p.xy+down*(level==0?2.6:1.8)*pitch;
    float high=mid.x;
    Hit h;
    for(int i=0;i<5;i++) {
        vec2 m=.5*(on+off);
        if(traceFrom(vec3(m,high+.30),vec3(0.,0.,-1.),0.,.30+.55,false,h)) {
            on=m;
            high+=.30-h.t;
        } else off=m;
    }
    e.lip=vec3(on+down*.008,high-.012);
    // A drop is heavy, and the wind moves it less than the rain.
    vec3 way=vec3(-.18*frame.fall.xy,-1.);
    if(!traceFrom(e.lip,way,.02,16.,false,h) || h.t<.5)return false;
    e.pond=isPond(loadVertex(corner(h.tri,0)));
    e.land=e.lip+way*h.t;
    // Some places on an edge take most of the water.
    float share=mix(.38,2.6,dice.y*dice.y)*(level==0?1.:1.5);
    e.feed=clamp(run/2.6,.25,1.7)*share;
    float amount=max(.045,floor(roofWater()*8.+.5)*.125);
    e.hz=max(12.,round(64.*clamp(e.feed*amount*11.5,.18,14.)))/64.;
    vec2 more=rainNoise(rainHash(seed^0x2c1b3c6du));
    e.phase=more.x;
    e.seed=seed;
    return true;
}

// Which drop is the last that has let go, and how long ago.
vec2 lastDrop(Eave e) {
    float turn=frame.storm.w*e.hz+e.phase;
    return vec2(floor(turn),fract(turn)/e.hz);
}

float fallingTime(Eave e) { return sqrt(2.*(e.lip.z-e.land.z)/GRAVITY); }
