// Roofs and paving of a town are strips and squares of one form in many
// copies. What a single tile or stone looks like belongs to the place where it
// lies, so that no roof repeats itself or another one. A copy says which roof
// it belongs to (tools/city/house.py, Look): its clay in bits 0 to 2, age in
// 3 to 5, moss in 6 and 7, mending in 8 and 9 and a number of its own in the
// rest. Each piece has a cell of the chart to itself, beyond LOOKS.
const float LOOKS=1000.,LOOK_CELL=1.37;
const uint BOARDS=6u,COBBLES=7u;
// Fired clay: orange, red, brown red, brown, buff and burnt too long.
const vec3 CLAYS[7]=vec3[7](vec3(.350,.140,.064),vec3(.285,.105,.060),vec3(.232,.112,.070),
                            vec3(.198,.124,.084),vec3(.385,.232,.132),vec3(.152,.093,.068),
                            vec3(.225,.200,.170));
// What the corners of a strip are painted with, see FIRED and OAK there.
const vec3 FIRED=vec3(.325,.134,.067),SAWN=vec3(.205,.158,.112);
const vec3 STONES[5]=vec3[5](vec3(1.,1.,.96),vec3(1.16,1.,.78),vec3(1.14,.92,.80),vec3(.82,.98,1.14),
                             vec3(.96,.88,.78));

// These bits tell of a body where its blood lies.
uint lookOf(uvec4 flags) { return (flags.w>>11u&7u)!=0u?0u:flags.w>>15u&0xffffu; }
uint lookHash(uint n) {
    n=(n^(n>>16u))*0x7feb352du;
    n=(n^(n>>15u))*0x846ca68bu;
    return n^(n>>16u);
}
uint lookSeed(vec2 chart,vec3 at) {
    ivec2 id=ivec2(floor((chart-LOOKS)/LOOK_CELL));
    return uint(id.x)*0x9e3779b9u^uint(id.y)*0x85ebca6bu^floatBitsToUint(at.x)*0xc2b2ae35u^
           floatBitsToUint(at.y);
}
// Another part of the map for each piece, else those with the same place in
// their strip have the same grain.
vec2 lookShift(vec2 chart,vec3 at) {
    uint h=lookHash(lookSeed(chart,at));
    return vec2(h&255u,(h>>8u)&255u)*(1./256.);
}
float lookNoise(vec3 p) {
    ivec3 c=ivec3(floor(p));
    vec3 f=fract(p);
    f=f*f*(3.-2.*f);
    vec2 row[2];
    for(int k=0;k<2;k++) {
        vec4 v;
        for(int j=0;j<4;j++) {
            uvec3 q=uvec3(c+ivec3(j&1,j>>1,k));
            v[j]=float(lookHash(q.x*0x9e3779b9u^q.y*0x85ebca6bu^q.z*0xc2b2ae35u)&0xffffu)*(1./65535.);
        }
        row[k]=mix(v.xz,v.yw,f.x);
    }
    vec2 low=mix(row[0],row[1],f.z);
    return mix(low.x,low.y,f.y);
}
// What the piece at this place takes of the light, as a share of what its
// corners say. at is the origin of the copy, pos the place itself, up the
// face, and near how close the eye is, from none to one.
vec3 lookOfPiece(uint look,vec2 chart,vec3 at,vec3 pos,vec3 up,float near) {
    ivec2 id=ivec2(floor((chart-LOOKS)/LOOK_CELL));
    uint kind=look&7u,own=look>>10u;
    uint h1=lookHash(lookSeed(chart,at)^look*0x27d4eb2fu),h2=lookHash(h1^0x5bd1e995u);
    vec4 r=vec4(h1&0xffffu,h1>>16u,h2&0xffffu,h2>>16u)*(1./65535.);
    float g=r.x+r.y-1.;
    // The mud round a stone has the colour of all mud.
    if(kind==COBBLES)
        return mix(vec3(1.),STONES[min(uint(r.z*5.),4u)]*exp(.75*g),.9*smoothstep(.45,.9,up.z));
    float age=float((look>>3u)&7u)/7.,moss=float((look>>6u)&3u)/3.,mend=float((look>>8u)&3u)/3.;
    // The corner of the piece, for a tile is mended as a whole.
    vec3 side=normalize(vec3(-up.y,up.x+1e-5,0.));
    vec2 in_=fract((chart-LOOKS)/LOOK_CELL)*LOOK_CELL*(kind==BOARDS?vec2(.497,1.54):vec2(.249));
    vec3 q=pos+7.3*float(own),c=q-side*in_.x-cross(up,side)*in_.y;
    float slow=lookNoise(vec3(q.xy*.62,q.z*1.1));
    // Courses that were laid anew, and places where a hole was closed. The
    // rows count from the ridge.
    uint row=lookHash(uint(id.y)*0x9e3779b9u^look);
    uint band=lookHash(uint(id.y+int(own)+int(row&1u))/4u*0x9e3779b9u^look);
    float wide=lookNoise(vec3(c.xy*.55,float(band&1023u)))+.10*g+.10*float(row>>16u)*(1./65535.);
    bool mended=float(band>>16u)<65535.*.24*mend && wide>.62;
    mended=mended || lookNoise(vec3(c.xy*.95,c.z*1.15)+31.)+.17*g>1.-.16*mend || r.w<.04*mend;
    if(mended) {
        kind=kind==BOARDS?kind:(kind+1u+own%4u)%BOARDS;
        age*=.30;
    }
    // A load of tiles comes from more than one place in the kiln.
    vec3 tone=CLAYS[kind];
    if(kind!=BOARDS && r.z<.22)tone=mix(tone,CLAYS[(kind+2u+(own>>2u)%3u)%BOARDS],.75);
    tone*=exp(.40*g+.16*(slow-.5))*(1.+(r.z-.5)*vec3(.12,0.,-.16));
    if(r.w>.945)tone*=vec3(.55,.52,.60);
    // Roofs far away have a sheet for each course, and the joints are drawn.
    tone*=1.-.45*smoothstep(.955,.985,fract((chart.x-LOOKS)/LOOK_CELL));
    // Weather takes the red out of it, most on the ridge and least where it
    // has been mended.
    float high=exp(-float(id.y)*.22);
    float bleak=clamp(age*(.35+.75*slow)+.26*(r.w-.5)*(.3+age)+.18*high*age,0.,.88);
    tone=mix(tone,(kind==BOARDS?vec3(.250,.240,.220):vec3(.172,.142,.108))*(1.+.30*high+.25*g),bleak);
    // Rain draws soot and dirt down the slope.
    float run=lookNoise(vec3(q.xy*2.7,q.z*.34));
    tone*=1.-(.10+.30*age)*smoothstep(.55,.85,run);
    // Moss and lichen like the north side and the foot of a roof.
    float north=smoothstep(-.35,.65,up.y),low=clamp(float(id.y)*(1./50.),0.,1.);
    float grown=lookNoise(q*1.9)*.40+lookNoise(q*6.1)*.17+slow*.33+.22*low+.16*g;
    float cover=moss*(.25+.75*north)*smoothstep(.62,.86,grown);
    if(near>0.) {
        float spots=smoothstep(.66,.82,lookNoise(q*23.)+.10*(slow-.5))*near;
        tone=mix(tone,vec3(.36,.35,.27),spots*age*(.25+.35*north));
        cover*=mix(1.,.45+1.1*lookNoise(q*31.),near);
    }
    tone=mix(tone,vec3(.062,.070,.026)*(1.+.4*g),clamp(cover,0.,.9));
    return tone/(look%8u==BOARDS?SAWN:FIRED);
}
