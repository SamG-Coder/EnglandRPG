#ifdef OPEN_GROUP
layout(local_size_x_id=3, local_size_y_id=4) in;
#elif !defined(RAYGEN)
layout(local_size_x=8, local_size_y=8) in;
#endif
struct RoomBounds {
    vec4 eye, halfSize; // local origin and half extents, w pair holds horizontal axis
};
// A flame that somebody carries, see torch.glsl. Its place and power are
// among the fires, behind the hearths.
struct Torch {
    vec4 turn;    // of the box round the flame, as a quaternion
    vec4 size;    // of the box against that of a hearth, w is a clock of its own
    vec4 before;  // middle of its light in the last picture, w its power then
    vec4 line[8]; // middle of the flame from root to tip, w the age of the gas
    vec4 was[8];  // where the same gas was in the last picture, and in w its
                  // smoke, the glow of its embers, its size, whether it is the
                  // candle of a lantern, how much daylight falls on the smoke,
                  // and how wide the coals of a forge under it are and how
                  // hot, in kelvin
};
// Crumbs of fire in the air, see sparks.glsl. All places are in pixels.
struct Spark {
    vec4 ends;
    vec4 look; // distance from the eye, light, half width, heat
};
struct Sparks {
    vec4 around; // the rectangle in which all of them are
    Spark lines[24];
};
// Hair as round threads, see hair.glsl.
struct Hair {
    uvec2 pieces, looks, rest, now, before; // device addresses
    uint first;     // its first face
    float specular; // of all hair
    uint end;       // one more than the last face
};
// Everything else of people, see bodies.glsl.
struct Bodies {
    uvec2 looks, bindings, now, before; // device addresses
    uint first; // their first face
};
layout(std140,set=0,binding=0) uniform Frame {
    vec4 eye, forward, right, up;
    vec4 lightCenter, lightU, lightV, emission;
    uvec4 film;     // width, height, samples so far, new samples
    uvec4 config;   // depth, seed, filter, BGRA
    vec4 view;      // scene-linear multiplier, display curve, edge coverage (-1 NGX), second vertex NEE
    vec4 oldEye, oldForward, oldRight, oldUp;
    uvec4 mode;     // movement, valid history, frame index, debug display
    vec4 jitter;    // [0,1) camera offset, current xy and previous zw
    vec4 change;    // power ratio, panel travel, rigid change, wind delta
    vec4 portal;    // centre in world coordinates, half thickness
    vec4 proposal;  // portal half width and height, mixture weight, primary NEE count
    vec4 reflector; // projected lower, upper bounds of the static envelope
    vec4 daylight;  // ground (-2 raw images, -1 images, 0 raw words, >0 mip table), output width, material directory, daylight exposure
    vec4 climate;   // seconds, local source count, indoor stops, opening count
    vec4 fires[8];  // base x,y,z and peak radiant intensity of each open hearth
    vec4 windows[48]; // 24 pairs, see site::WINDOW_WORDS. Center xyz, half-height then half-edge xy, 1/length, full area
    uvec4 legend;     // displayed pixel width, height, top row, opacity and marks, see legend.rs
    vec4 weather;     // fire time, cloud phase, direct shadow travel, identical camera
    vec4 fillCenter, fillU, fillV, fillEmission;
    uvec4 streaming;    // streamed vertex prefix, sky probes, first old position, count probes
    uvec4 pageAddresses; // two device pointers (low, high) for page table and feedback
    uvec4 reconstruction; // connected bounds, Ray Reconstruction, NR mask, layer enable + diagnostic
    RoomBounds rooms[128]; // site::MAX_INTERIORS
    vec4 sunPatch, patchU, patchV; // estimated target only, no emitted energy
    uvec4 materialLayers[32]; // open-addressed map word -> surface group
    uvec4 layerControls[6]; // three mask gains and a path count
    uvec4 layerColours[6]; // signed lightness, warmth, saturation
    vec4 storm; // cloud deck, rain rate, surface water, precipitation time
    vec4 fall;  // rain drift per metre of descent, full output width and height
    uvec4 listener; // host-visible acoustic samples address, eye height bits, reserved
    vec4 landscape; // ground modifier origin XY and inverse extent, zero when absent
    vec4 soles[2]; // left and right contact probes, w=1 for a controlled actor
    uvec4 blood;   // device address, one bit for each stained surface, time as a float
    vec4 crowns[32]; // which way is up for the head of whoever has each room
    vec4 sight[2]; // what he aims at, see sightAt in legend.glsl
    uvec4 carried; // number of hearths, places for fires, number of sparks, object of hot iron plus one
    Torch torches[4]; // fire::CARRIED
    Hair hair;
    Bodies bodies;
    Sparks sparks;
    // The hours of the living village. All zero elsewhere.
    vec4 sunSky;    // where the sun stands, what the air makes of its light
    vec4 moonSky;   // the same for the moon
    vec4 lowCloud;  // colour of sun or moon on the low clouds, light under a closed deck
    vec4 highCloud; // the same on the high veil, how far the small clouds have gone
    vec4 moonDisc;  // colour of the moon itself, lit share of it
    vec4 night;     // glow of the night sky, fires near the eye, loss of colour, how blue it is
    vec4 cones;     // what each kind of cones makes of light once used to a fire, how much they are
    uvec4 meter;    // host-visible address for how bright the picture is, middle and half width of a man on a page
    vec4 iron;      // the middle of what is hot on that iron, and how hot it is, in kelvin
    vec4 smokes[8]; // louvres near the eye, and how thick the smoke from each is
    vec4 town;      // how many of them, and how bright a flame is there that nobody carries
    uvec4 ripples;  // device address of the slopes of the water, corner of the first cell as floats
    vec4 soaked;    // the player is wet so many metres up from his soles, and so much
    vec4 clay;      // the soil is clay up to a line: a direction, where it begins to end and has ended
    vec4 stands;    // where the zero of this place lies, seen from the village, and how clear the air is
    vec4 lens;      // how much it scatters when it looks into the sun, radius of its opening, metres to what is sharp, whether the rays go through the opening
    uvec4 held;     // device address of a picture that goes, how much of it is left as a float, reserved
    // The compass at the top, see legend/compass.rs and compassAt in legend.glsl.
    uvec4 ring;     // first word, length of the whole circle, height, top row
    vec4 turned;    // where the middle lies on it, pixels seen on each side, side of a sign, share
    vec4 signs[8];  // pixels from the middle, number of the sign, reserved, strength
    uvec4 named;    // first word of the name below, width, height, top row
    uvec4 show;     // device address of a display of fireworks, see show.glsl
} frame;
layout(std430,set=0,binding=5) buffer Accum { vec4 mean[]; };
layout(std430,set=0,binding=6) buffer Geometry { vec4 guide[]; };
layout(std430,set=0,binding=7) buffer RadianceGuide { vec4 albedo[]; };
layout(std430,set=0,binding=8) buffer Rays { uvec4 counts[]; };
layout(std430,set=0,binding=9) buffer Output { uint encoded[]; };
layout(std430,set=0,binding=12) buffer HitBuffer { uvec4 hitInfo[]; };
layout(std430,set=0,binding=13) buffer GlossBuffer { vec4 glossy[]; };
layout(std430,set=0,binding=18) buffer FinalBuffer { vec4 finalImage[]; };
layout(std430,set=0,binding=19) buffer SampleBuffer { vec4 signalNow[]; };
layout(std430,set=0,binding=20) buffer ReflectionBuffer { uvec4 reflection[]; };
float luma(vec3 x){return dot(x,vec3(.2126,.7152,.0722));}
uint indexOf(uvec2 p){return p.y*frame.film.x+p.x;}
bool inBounds(ivec2 p){return all(greaterThanEqual(p,ivec2(0)))&&all(lessThan(p,ivec2(frame.film.xy)));}
const uint WATER_LAYER=15u, SKIN_LAYER=16u, HAIR_LAYER=17u, EYES_LAYER=18u,
           LINEN_LAYER=19u, WOOL_LAYER=20u, LEATHER_LAYER=21u, FLESH_LAYER=22u;
uint materialLayer(uvec4 flags) { return (flags.w>>3u)&0xffu; }
uint thermalKind(uvec4 flags) { return ((flags.w>>1u)&3u)|((flags.w>>12u)&4u); }
bool live(){return frame.mode.x!=0u;}
// Set outside the living village, so that the card never sees the hours there
// and rounds as before. The passes of DLSS do not get it and test instead.
layout(constant_id=6) const uint fixedSun=0u;
bool byHour(){return fixedSun==0u && frame.night.x>0.;}
const uint GLASS=0x10000u;
const uint LAMP=0x20000u;
const uint LEAF=0x40000u;
const uint RIGID=0x80000u;
// Keep the original low 16 bits and flag locations for recorded films.
// Woodland placements use the upper bits as a continuation of the ID.
// Zero is the sky. Object and part numbers on film start at one.
uint objectTag(uint number) {
    return (number&0xffffu)|((number&0x0fff0000u)<<4u);
}
uint objectNumber(uint tag) {
    return (tag&0xffffu)|((tag>>4u)&0x0fff0000u);
}
// The number of a part that a surface mirrors, for half a float. That holds
// every whole number up to 2048. Beyond, the numbers take the values that it
// still can tell apart, up to 7167 parts, which are the PARTS in scene.rs.
float mirrorKey(uint number) {
    if(number<=2048u)return float(number);
    uint more=number-2048u;
    return float((1024u+(more&1023u))<<(1u+(more>>10u)));
}
// The packed motion of a virtual reflection is finite. Its x word
// cannot be a pair of NaNs. Glass and leaf triangle IDs cannot be -1.
const uint NO_COAT=0xffffffffu;
bool coatAbsent(uint i) {
    return reflection[i].x==NO_COAT && reflection[i].y==0u;
}
struct Transform {mat4 current; mat4 previous; uvec4 flags;};
#ifdef MEADOW_WRITE
layout(std430,set=0,binding=10) buffer Transforms { Transform objects[]; };
#else
layout(std430,set=0,binding=10) readonly buffer Transforms { Transform objects[]; };
#endif

// A front-facing hit on a static matte can face entirely away from
// the light. Its optical record carries no reflection or leaf data.
const uint BELOW_PANEL=0xffffffffu;

// Vertex tint.w selects the emitting rectangle. Keep geometric coverage
// even when the selected panel is switched off.
bool panelHit(float tag,vec3 ray,out vec3 radiance) {
    bool fill=tag>1.5;
    vec3 normal=fill?cross(frame.fillU.xyz,frame.fillV.xyz):
                     cross(frame.lightU.xyz,frame.lightV.xyz);
    radiance=fill?frame.fillEmission.rgb:frame.emission.rgb;
    return dot(ray,normal)<0.;
}

// Maximum signed height of a point on the rectangle above this triangle.
// Only valid for opaque receivers. Keep grazing cases on the sampled path.
bool panelBehind(vec3 p,vec3 ng) {
    if(frame.daylight.w>0.)return dot(normalize(frame.lightCenter.xyz),ng)<-.0047;
    float extent=abs(dot(frame.lightU.xyz,ng))+abs(dot(frame.lightV.xyz,ng));
    return dot(frame.lightCenter.xyz-p,ng)+extent<-.0001;
}

// Project a camera-relative vector onto the axes of the occupied volume.
// These are proposal and reconstruction hints. Visibility still uses the BVH.
vec3 roomLocal(RoomBounds room,vec3 delta) {
    vec2 axis=vec2(room.eye.w,room.halfSize.w);
    return vec3(dot(axis,delta.xy),dot(vec2(-axis.y,axis.x),delta.xy),delta.z);
}
float roomMargin(vec3 delta) {
    float margin=-1.e6;
    for(uint i=0u;i<frame.reconstruction.x;i++) {
        RoomBounds room=frame.rooms[i];
        vec3 q=room.halfSize.xyz-abs(room.eye.xyz+roomLocal(room,delta));
        margin=max(margin,min(q.x,min(q.y,q.z)));
        if(margin>=0.)break;
    }
    return margin;
}
