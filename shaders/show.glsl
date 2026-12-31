// A display of fireworks over a place. src/show.rs says what flies when, and
// src/renderer/show.rs what the passes do with it: stars.comp draws every star
// and its trail, stars_ink.comp makes a picture and its glare of them, and
// stars_air.comp lights the smoke. All of it lies behind one address, and
// without a display that is zero.
#ifndef SHOW
#define SHOW
#extension GL_EXT_buffer_reference : require
#extension GL_EXT_buffer_reference_uvec2 : require
layout(buffer_reference,std430,buffer_reference_align=4) buffer ShowSums { uint sum[]; };
layout(buffer_reference,std430,buffer_reference_align=8) buffer ShowPairs { uvec2 pair[]; };
struct ShowBurst {
    vec4 at;    // where it opens, and seconds since then
    vec4 carry; // how fast the shell still flew, and how long a star burns
    vec4 shape; // speed of the stars, how the air slows them, how fast they sink, how uneven they are
    vec4 hue;   // colour, how bright
    vec4 turn;  // the colour after a share of that time, none if that is nought
    vec4 trail; // seconds of it that are seen, how bright, how many pieces, how a star flickers
    vec4 axis;  // of a ring or a jet, or along a fall, and how wide that is
    uvec4 what; // kind, how many stars, a number of its own, how the trail looks
    vec4 more;  // seconds for which a fountain runs, metres across a star, sparks aside, reserved
};
struct ShowLight { vec4 at,power; }; // where and how wide, colour and strength
struct ShowPuff { vec4 at,look; };   // where and how wide, thickness, a number of its own, age
const uint SHOW_LIGHTS=48u, SHOW_PUFFS=160u, SHOW_BURSTS=1024u;
layout(buffer_reference,std430,buffer_reference_align=16) readonly buffer ShowTable {
    uvec4 rooms[3]; // addresses: sums and picture, sums and picture of the mirror, smoke and none
    uvec4 size;     // of the picture that is shown, side of the mirror
    uvec4 counts;   // bursts, lights, puffs, stars
    vec4 clock;     // seconds, how much water mirrors, height of the water, haze
    vec4 wind;      // metres a second, how bright the stars are
    ShowLight lights[SHOW_LIGHTS];
    ShowPuff puffs[SHOW_PUFFS];
    ShowBurst bursts[SHOW_BURSTS];
    uint firsts[SHOW_BURSTS];
};
bool showing() { return (frame.show.x|frame.show.y)!=0u; }

// The sums hold so many steps for a full white.
const float SHOW_STEPS=256.;
const uint SHOW_LEVELS=8u;
uvec2 showSize(uvec2 full,uint level) { return max((full+(1u<<level)-1u)>>level,uvec2(1u)); }
uint showBegin(uvec2 full,uint level) {
    uint first=0u;
    for(uint l=0u;l<level;l++) {
        uvec2 s=showSize(full,l);
        first+=s.x*s.y;
    }
    return first;
}
uvec2 showPack(vec4 c) { return uvec2(packHalf2x16(c.rg),packHalf2x16(c.ba)); }
vec4 showOpen(uvec2 w) { return vec4(unpackHalf2x16(w.x),unpackHalf2x16(w.y)); }

// What still water mirrors: the upper half of all directions on a disc, each
// with as much room as it has in the sky. Seen from under the water, as far
// below its surface as the eye is above it.
vec2 showDisc(vec3 d) {
    float flat2=dot(d.xy,d.xy);
    return .5+.5*(flat2>1.e-12?d.xy*sqrt(max(0.,1.-d.z)/flat2):vec2(0.));
}
vec4 showMirror(ShowTable show,vec3 d) {
    if(d.z<=.004)return vec4(0.);
    ShowPairs map=ShowPairs(show.rooms[1].zw);
    int side=int(show.size.z);
    vec2 at=showDisc(d)*float(side)-.5;
    ivec2 p=ivec2(floor(at));
    vec2 f=at-vec2(p);
    vec4 sum=vec4(0.);
    for(int k=0;k<4;k++) {
        ivec2 o=ivec2(k&1,k>>1),q=clamp(p+o,ivec2(0),ivec2(side-1));
        vec2 w=mix(1.-f,f,vec2(o));
        sum+=w.x*w.y*showOpen(map.pair[q.y*side+q.x]);
    }
    return sum;
}

// The smoke before the lens in columns, each summed up to so many distances.
const uvec2 AIR_COLUMNS=uvec2(640u,360u);
const uint AIR_STOPS=24u;
const float AIR_NEAR=24.,AIR_FAR=2600.;
float airStop(float metres) { return log(max(metres,AIR_NEAR)/AIR_NEAR)/log(AIR_FAR/AIR_NEAR)*float(AIR_STOPS); }
// What it adds before something so far away, and how much it leaves of it.
vec4 showAir(ShowTable show,vec2 share,float metres) {
    ShowPairs air=ShowPairs(show.rooms[2].xy);
    vec2 at=share*vec2(AIR_COLUMNS)-.5;
    ivec2 p=ivec2(floor(at));
    vec2 f=at-vec2(p);
    float stop=clamp(airStop(metres),0.,float(AIR_STOPS));
    uint low=min(uint(stop),AIR_STOPS-1u);
    float deep=stop-float(low);
    vec4 sum=vec4(0.);
    for(int k=0;k<4;k++) {
        ivec2 o=ivec2(k&1,k>>1),q=clamp(p+o,ivec2(0),ivec2(AIR_COLUMNS)-1);
        uint i=(uint(q.y)*AIR_COLUMNS.x+uint(q.x))*AIR_STOPS;
        vec4 before=low==0u?vec4(0.,0.,0.,1.):showOpen(air.pair[i+low-1u]);
        vec2 w=mix(1.-f,f,vec2(o));
        sum+=w.x*w.y*mix(before,showOpen(air.pair[i+low]),deep);
    }
    return sum;
}

uint showHash(uint x) {
    x=x*747796405u+2891336453u;
    x=((x>>((x>>28u)+4u))^x)*277803737u;
    return (x>>22u)^x;
}
float showRandom(inout uint s) {
    s=showHash(s);
    return float(s>>8u)*(1./16777216.);
}
#endif
