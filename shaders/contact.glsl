// Blood on skin, garments, blades and ground. It is stored where it lies, as
// thickness in small cells of the bind pose or of the level ground, so eye,
// reflection and diffuse rays agree and nothing slides when a body moves.
// The renderer specializes the whole path away for scenes with no weapon
// encounter, and a clean encounter costs one test of frame.blood.z.
#extension GL_EXT_buffer_reference_uvec2 : require
layout(constant_id=2) const uint contactMarks=0u;

// Matches combat::blood::atlas.
layout(buffer_reference,std430,buffer_reference_align=16) readonly buffer Stains {
    vec4 bounds[512];   // corner and cells per metre, then corner and capacity
    vec4 cuts[1024];    // eight for each room, of four rows, see woundFilm
    uvec2 table[65536]; // key, then page and above 16 bits the rest of the key
    uint notes[19712];  // one for each page
    uint words[];       // 512 for each page
};
// Skin, linen, wool and leather in each of 32 rooms, a blade for each of
// them, and the ground. Whose they are is in the instance flags.
const uint STAIN_BLADES=128u;
const uint STAIN_GROUND=255u;
const uint STAIN_NONE=0xffffffffu;
const float STAIN_DEEPEST=4.;
const float TILE_STEP=.002;

// Where somebody's corner was in the bind pose.
vec3 motionRest(uint id){
    if(roundHair!=0u && (id&THREAD)!=0u)return threadRest(id);
    return bodyRest(id);
}

// Who has blood, as stains.rs numbers them: 0 the ground and all that stands
// on it, 1 the player, 2 somebody else, 3 a blade, 7 nothing that it stays on.
uint stainGroup(uvec4 flags){ return flags.w>>11u&7u; }
uint stainRoom(uvec4 flags){ return flags.w>>15u&31u; }

uint stainPage(uint coat,uint at){
    Stains s=Stains(frame.blood.xy);
    uint low=coat<<28u|at,high=coat>>4u;
    uint slot=(low*0x9e3779b1u+high*0x85ebca6bu)>>16u;
    for(uint i=0u;i<24u;i++){
        uvec2 row=s.table[(slot+i)&65535u];
        if(row.x==low && row.y>>16u==high)return row.y&65535u;
        if(row.x==0u)break;
    }
    return STAIN_NONE;
}
uint stainBrick(uint coat,ivec3 b){
    uvec3 at=uvec3(b+ivec3(256,256,64));
    return stainPage(coat,(at.z&1023u)<<18u|(at.y&511u)<<9u|(at.x&511u));
}
float stainAge(uint second){
    return mod(uintBitsToFloat(frame.blood.w)-float(second&1023u),1024.);
}

// Millimetres in all, the liquid part on the outside, and dryness. The word
// keeps the second in which the blood came. Thick layers dry more slowly.
vec3 stainWord(uint w){
    float all=float(w&2047u)/2047.,film=float(w>>11u&1023u)/1023.;
    all*=all*STAIN_DEEPEST;
    return vec3(all,film*film*STAIN_DEEPEST,min(1.,stainAge(w>>21u)/(45.+420.*all)));
}

struct Stain {
    vec3 amount;  // as from stainWord
    vec3 slope;   // rise of the film per length, in the space of the cells
    float hold;   // what this cloth can take up, zero for skin and steel
    float cover;  // share of the cells around here that carry any blood
    float rim;    // the same, with a shallow cell counting for less
};

// Height of the wet surface, flattened where it is deep. Cells of a bead or
// a puddle differ in depth, and its rim would glitter with them otherwise.
float stainRise(float mm){
    return .8*(1.-exp(-1.7*mm));
}

// Only cells that the surface really crosses have a value. Dividing by the
// weight of those keeps a film from fading towards the empty ones.
bool stainAt(uint coat,vec3 p,bool fine,out Stain stain){
    stain=Stain(vec3(0.),vec3(0.),0.,0.,0.);
    Stains s=Stains(frame.blood.xy);
    vec4 lo=s.bounds[2u*coat],hi=s.bounds[2u*coat+1u];
    if(any(lessThan(p,lo.xyz)) || any(greaterThan(p,hi.xyz)))return false;
    stain.hold=hi.w;
    vec3 q=p*lo.w;
    if(!fine)q-=.5;
    vec3 base=floor(q),f=q-base;
    int span=fine?3:2;
    ivec3 first=ivec3(base)-(fine?1:0);
    mat3 w,g;
    if(fine){
        w=mat3(.5*(1.-f)*(1.-f),.75-(f-.5)*(f-.5),.5*f*f);
        g=mat3(f-1.,1.-2.*f,f);
    }else{
        w=mat3(1.-f,f,vec3(0.));
        g=mat3(0.);
    }
    ivec3 from=first>>3,to=(first+span-1)>>3;
    uint page[8];
    bool any_page=false;
    for(uint k=0u;k<8u;k++){
        ivec3 step=ivec3(k&1u,k>>1u&1u,k>>2u);
        page[k]=STAIN_NONE;
        if(any(greaterThan(from+step,to)))continue;
        page[k]=stainBrick(coat,from+step);
        any_page=any_page || page[k]!=STAIN_NONE;
    }
    if(!any_page)return false;
    vec4 sum=vec4(0.);
    vec3 rise=vec3(0.),lean=vec3(0.);
    float height=0.;
    for(int z=0;z<span;z++)for(int y=0;y<span;y++)for(int x=0;x<span;x++){
        ivec3 v=first+ivec3(x,y,z);
        ivec3 b=(v>>3)-from;
        uint id=page[b.x+2*b.y+4*b.z];
        if(id==STAIN_NONE)continue;
        uvec3 l=uvec3(v)&7u;
        uint word=s.words[id*512u+l.z*64u+l.y*8u+l.x];
        if(word==0u)continue;
        vec3 a=vec3(w[x].x,w[y].y,w[z].z);
        vec3 amount=stainWord(word);
        float weight=a.x*a.y*a.z;
        vec3 slope=vec3(g[x].x*a.y*a.z,a.x*g[y].y*a.z,a.x*a.y*g[z].z);
        sum+=weight*vec4(amount,1.);
        float up=stainRise(amount.y);
        height+=weight*up;
        rise+=slope*up;
        lean+=slope;
        float any_blood=smoothstep(.0015,.016,amount.x);
        stain.cover+=weight*any_blood;
        stain.rim+=weight*min(any_blood,sqrt(amount.x/.09));
    }
    if(sum.w<1.e-4)return false;
    stain.amount=sum.xyz/sum.w;
    stain.cover/=sum.w;
    stain.rim/=sum.w;
    stain.slope=(rise-lean*height/sum.w)/sum.w*lo.w*.001;
    return stain.amount.x>.0008;
}

// How much of the skin within a few millimetres of this place is wet, and how
// dry that blood is. The note tells it for each eighth of a brick, so that
// hair, which stands beside the cells and not in them, needs no other read.
vec2 stainNear(uint coat,vec3 p){
    Stains s=Stains(frame.blood.xy);
    vec4 lo=s.bounds[2u*coat],hi=s.bounds[2u*coat+1u];
    if(any(lessThan(p,lo.xyz)) || any(greaterThan(p,hi.xyz)))return vec2(0.);
    vec3 q=p*lo.w*.25-.5,f=fract(q);
    ivec3 first=ivec3(floor(q)),from=first>>1,to=(first+1)>>1;
    vec2 near=vec2(0.);
    for(uint k=0u;k<8u;k++){
        ivec3 b=from+ivec3(k&1u,k>>1u&1u,k>>2u);
        if(any(greaterThan(b,to)))continue;
        uint page=stainBrick(coat,b);
        if(page==STAIN_NONE)continue;
        uint note=s.notes[page];
        for(uint i=0u;i<8u && note!=0u;i++){
            ivec3 at=2*b+ivec3(i&1u,i>>1u&1u,i>>2u)-first;
            if((note>>i&1u)==0u || any(lessThan(at,ivec3(0))) || any(greaterThan(at,ivec3(1))))continue;
            vec3 w=mix(1.-f,f,vec3(at));
            near+=w.x*w.y*w.z*vec2(1.,stainAge(note>>8u));
        }
    }
    return vec2(near.x,min(1.,near.y/max(near.x,1.e-6)/90.));
}

float stainHash(uint x){
    x=(x^(x>>15u))*0x85ebca6bu;
    return float((x^(x>>13u))&0xffffu)/65535.;
}
// Two smooth values from -1 to 1 with a period of one unit.
vec2 stainWander(vec2 p){
    vec2 cell=floor(p),t=p-cell;
    t=t*t*(3.-2.*t);
    uvec2 c=uvec2(ivec2(cell)+65536);
    vec2 v[4];
    for(uint i=0u;i<4u;i++){
        uint k=(c.x+(i&1u))*73856093u^(c.y+(i>>1u))*19349663u;
        v[i]=vec2(stainHash(k),stainHash(k^0x5bd1e995u));
    }
    return 2.*mix(mix(v[0],v[1],t.x),mix(v[2],v[3],t.x),t.y)-1.;
}

// Blood on the walls of an opening, for surfaces that lie inside a body and
// have no cells of their own. `flags` are those of the instance and p a point
// of the bind pose. Returns millimetres and dryness. It fills the
// cut from its floor to its lips, and what stands clear keeps a thin film.
vec2 woundFilm(uvec4 flags,vec3 p){
    if(frame.blood.z==0u)return vec2(0.);
    Stains s=Stains(frame.blood.xy);
    vec2 most=vec2(0.);
    uint first=8u*stainRoom(flags);
    for(uint i=first;i<first+8u;i++){
        vec4 entry=s.cuts[4u*i];
        if(entry.w==0.)break;
        vec4 along=s.cuts[4u*i+1u],inward=s.cuts[4u*i+2u],state=s.cuts[4u*i+3u];
        vec3 r=p-entry.xyz;
        float x=abs(dot(r,along.xyz))/(.5*along.w+.005);
        float z=dot(r,inward.xyz)/max(inward.w,.002);
        float y=length(r-dot(r,along.xyz)*along.xyz-dot(r,inward.xyz)*inward.xyz);
        if(x>1.3 || z<-.6 || z>1.6 || y>.03)continue;
        float full=smoothstep(.75-state.x,1.05-state.x,z);
        float film=smoothstep(0.,.4,state.y)*mix(.045,1.2,full)*(1.-smoothstep(.9,1.3,x));
        // It stays moist for longer than a drop on the skin.
        if(film>most.x)most=vec2(film,min(1.,state.y/(260.+900.*film)));
    }
    return most;
}

// Light that comes back through blood of this thickness. It takes nearly all
// green and blue within a twentieth of a millimetre and lets red through, so
// a thin film is red, a deep one almost black, and an old one brown. Half of
// the light that rises is turned back at the surface and passes once more.
vec3 bloodTint(vec3 base,float mm,float dry,vec3 deep){
    vec3 through=exp(-1.2*mm*mix(vec3(1.7,18.,23.),vec3(4.2,15.,19.),dry));
    vec3 rising=through*base/(1.+base);
    return rising/(1.-rising)+deep*(1.-through);
}

// What a layer of its own sends back. Deep blood gives up its oxygen and only
// its upper part still shows red, so a pool is darker than a run.
vec3 bloodDeep(float mm,float dry){
    vec3 fresh=mix(vec3(.080,.0030,.0032),vec3(.054,.0021,.0025),smoothstep(.12,1.3,mm));
    return mix(fresh,vec3(.026,.0072,.0052),dry);
}

// A wet film is smooth and reflects like water with a little more body.
void bloodSheen(float wet,float smoothness,vec3 n,vec3 d,inout float roughness,
                inout float spec,inout float metal){
    float edge=1.-clamp(-dot(n,d),0.,1.);
    float reflect=.021+.42*edge*edge*edge*edge*edge;
    metal*=1.-wet;
    roughness=mix(roughness,smoothness,wet);
    spec=mix(spec,min(.4,reflect),wet);
}

// How light this place is against the cloth around it, so that a stain keeps
// the light and dark fibres that it colours. `density` is chart lengths per
// metre. The record of the smaller copies is looked up in ground.glsl.
uint surfaceRecord(uint base);
float clothGrain(vec2 uv,uint base,float density,vec3 tint,vec3 rho){
    ivec2 full=mapSize(base);
    uint head=frame.daylight.z>0.?surfaceRecord(base):0u;
    float texels=max(1.,.008*density*float(full.x));
    uint level=head==0u?0u:min(mapWord(head+1u),uint(log2(texels)));
    vec3 mean=vec3(0.);
    if(level>0u){
        uint at=mapWord(head+level+1u)&0x7fffffffu;
        mean=samplePlane(opaqueFootprint(uv,at,max(ivec2(1),full>>level)),0u,true).rgb;
    }else{
        // A scene without smaller copies, such as the showroom.
        for(int i=0;i<4;i++){
            float turn=1.1+1.5708*float(i);
            vec2 to=(i%2==0?.0032:.0019)*density*vec2(cos(turn),sin(turn));
            mean+=.25*samplePlane(opaqueFootprint(uv+to,base,full),0u,true).rgb;
        }
    }
    return clamp(luma(rho)/max(luma(tint*mean),1.e-4),.45,1.8);
}

// `turf` is the share of grass in the ground's own texture. What stands on the
// ground is a real blade of grass, or the side of a stone or post. `near` is
// zero where a pixel is too wide for the finest detail.
void groundStain(vec3 p,bool standing,bool eyeRay,float near,float turf,vec3 d,inout vec3 n,
                 inout vec3 rho,inout float roughness,inout float spec,inout float metal){
    Stains s=Stains(frame.blood.xy);
    vec4 lo=s.bounds[2u*STAIN_GROUND],hi=s.bounds[2u*STAIN_GROUND+1u];
    if(any(lessThan(p,lo.xyz)) || any(greaterThan(p,hi.xyz)))return;
    vec2 q=(p.xy-vec2(lo.w,hi.w))/TILE_STEP;
    // Grains and pores carry the front of a stain ahead or hold it back.
    if(!eyeRay)q=floor(q)+.5;
    else if(!standing)q+=1.7*stainWander(p.xy*31.)+.34*stainWander(p.xy*85.)+.10*stainWander(p.xy*230.);
    vec2 base=floor(q),f=q-base;
    mat3x2 w=mat3x2(.5*(1.-f)*(1.-f),.75-(f-.5)*(f-.5),.5*f*f);
    mat3x2 g=mat3x2(f-1.,1.-2.*f,f);
    ivec2 last=ivec2(0x7fffffff);
    uint page=STAIN_NONE;
    float level=0.;
    vec4 sum=vec4(0.); // on top, liquid, sunk in, dryness
    vec2 slope=vec2(0.);
    float earth=0.,cover=0.,high=1.;
    for(int y=0;y<3;y++)for(int x=0;x<3;x++){
        ivec2 c=ivec2(base)+ivec2(x,y)-1;
        ivec2 t=c>>4;
        if(any(notEqual(t,last))){
            last=t;
            page=stainPage(STAIN_GROUND,uint(t.x+8192)<<14u|uint(t.y+8192));
            level=page==STAIN_NONE?0.:float(s.notes[page])/256.-1024.;
        }
        if(page==STAIN_NONE)continue;
        // Stay on the surface that was hit, not on a shelf or a floor below.
        float above=p.z-level;
        if(above<-.06 || above>(standing?.22:.035))continue;
        high=min(high,max(0.,above));
        uvec2 l=uvec2(c)&15u;
        uint at=page*512u+2u*(l.y*16u+l.x);
        uint top=s.words[at],below=s.words[at+1u];
        vec3 a=stainWord(top),b=stainWord(below);
        float k=w[x].x*w[y].y;
        sum+=k*vec4(a.xy,b.x,a.z);
        slope+=vec2(g[x].x*w[y].y,w[x].x*g[y].y)*stainRise(a.y);
        earth=max(earth,b.y);
        cover+=k*smoothstep(.0015,.016,a.x);
    }
    float held=sum.x+sum.z;
    if(held<.0015)return;
    if(standing){
        // It stands in the puddle with its foot and draws a little of it up
        // between its ribs. Higher it only keeps spots and streaks of the
        // drops that struck it on their way down.
        float side=dot(p.xy,vec2(.79,.61));
        vec2 rib=.5+.5*near*stainWander(vec2(side*900.,p.z*125.));
        vec2 spot=.5+.5*near*stainWander(vec2(side*430.+7.,p.z*310.));
        float foot=.0010*sum.y+.0030+.0065*rib.y*rib.y;
        float struck=smoothstep(.02,.7,held)*exp(-high/.045);
        float film=.16*(1.-smoothstep(foot,foot+.0045,high))*smoothstep(.02,.25,held)
                  +.11*min(1.,4.*struck)
                  *smoothstep(.70-.24*struck,.86-.24*struck,.6*spot.x+.4*rib.x);
        if(film<=.001)return;
        rho=bloodTint(rho,2.*film,sum.w,bloodDeep(film,sum.w));
        bloodSheen(smoothstep(.01,.06,film)*(1.-sum.w),.27,n,d,roughness,spec,metal);
        return;
    }
    float dry=sum.w;
    vec3 sunk=mix(vec3(.028,.0040,.0034),vec3(.019,.0076,.0056),dry);
    if(earth*turf>.5){
        // Turf hides its soil. Blood sinks between the stalks and coats them
        // up to some height, and light ones that lie on top stay clean, so no
        // puddle ever shows here.
        float much=smoothstep(0.,1.1,held),light=luma(rho);
        float share=.75*much,film=.07+.25*much;
        if(eyeRay){
            vec2 at=p.xy+.0045*stainWander(p.xy*38.)+.0013*stainWander(p.xy*120.);
            float u=stainWander(vec2(dot(at,vec2(.88,.47))*70.,dot(at,vec2(-.47,.88))*300.)).x;
            float v=stainWander(vec2(dot(at,vec2(.34,-.94))*60.,dot(at,vec2(.94,.34))*270.)).y;
            float high=.62*smoothstep(.10,.40,light)+.17+.20*near*max(u,v);
            float level=.78*pow(much,.6);
            share=(1.-smoothstep(level-.16,level+.10,high))*smoothstep(0.,.10,much);
            film=.03+.42*clamp(level-high+.10,0.,1.);
        }
        float gap=1.-smoothstep(.05,.13,light);
        share=mix(share,smoothstep(.01,.4,held),gap);
        vec3 coat=bloodTint(rho,film,dry,.6*bloodDeep(.1,dry));
        rho=mix(rho,mix(coat,sunk,gap),share);
        bloodSheen(.10*share*(1.-gap)*(1.-dry),.40,n,d,roughness,spec,metal);
        return;
    }
    // Grains and pebbles reach through a shallow puddle on earth, the light
    // ones further, in millimetres.
    float relief=0.,soak=sum.z+earth*sum.x;
    if(earth>.5 && eyeRay){
        vec2 grit=near*stainWander(p.xy*430.);
        relief=.42*near*stainWander(p.xy*190.).x+.30*grit.y+1.1*clamp(luma(rho)/.17-1.,-.5,1.);
        soak*=1.+.5*grit.x;
    }
    // Earth drinks what touches it. Its wet grains are dark and dull, and
    // light meets blood many times between them.
    float damp=1.-exp(-5.*soak);
    rho*=pow(mix(vec3(.30,.060,.055),vec3(.34,.19,.17),dry),vec3(damp));
    rho=mix(rho,sunk,1.-exp(-.9*soak));
    roughness=mix(roughness,.66,.6*damp*(1.-dry));
    spec=mix(spec,.016,damp);
    // What stands on it, or on boards and stone, is a film with a surface of
    // its own. Its rim is a steep line, not a fading one, where half of the
    // cells around are wet.
    float inside=eyeRay?smoothstep(.34,.62,cover):step(.0015,sum.x);
    if(eyeRay)sum.xy/=max(cover,.3);
    inside*=mix(1.,smoothstep(.25,.70,sum.y-relief),earth);
    vec3 deep=bloodDeep(sum.x,dry)*(1.-.4*smoothstep(.4,1.6,sum.x));
    rho=mix(rho,bloodTint(rho,2.*sum.x,dry,deep),inside);
    float pool=inside*smoothstep(.02,.22,sum.y)*(1.-.85*dry);
    if(eyeRay && pool>0.){
        // A deep pool hides the grain below it and curves down at its rim.
        vec3 calm=normalize(vec3(-clamp(slope*.34,-.5,.5)+.03*earth*stainWander(p.xy*70.),1.));
        n=normalize(mix(n,calm,pool*smoothstep(.02,.24,sum.y)));
    }
    // Over grains a thin film is too uneven to shine like a deep one.
    float still=pool*smoothstep(.15,.8,sum.y);
    bloodSheen(mix(pool,still,.6*earth),mix(.20,.10,still),n,d,roughness,spec,metal);
    roughness=mix(roughness,.62,smoothstep(.5,1.,dry)*smoothstep(.02,.1,sum.x));
}

// `turf` is below zero for a thin sheet that lets light through, such as a leaf.
void applyMarks(Hit h,Vertex a,Vertex b,Vertex c,vec3 d,bool eyeRay,float turf,vec3 ng,
                inout vec3 n,inout vec3 rho,inout float roughness,inout float spec,
                inout float metal){
    if(frame.blood.z==0u)return;
    uvec4 flags=objects[h.objectID].flags;
    uint group=stainGroup(flags);
    if(group==7u)return;
    mat4x3 place=mat4x3(objects[h.objectID].current);
    float pixel=2.*h.t*length(frame.right.xyz)/float(frame.film.x);
    if(group==0u){
        if((frame.blood.z&2u)==0u)return;
        vec3 local=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
        vec3 p=place*vec4(local,1.);
        // A clump leans in the wind by a shear that is zero at its root.
        if(flags.x!=0u)p=place[0]*local.x+place[1]*local.y+vec3(0.,0.,length(place[0])*local.z)+place[3];
        bool standing=flags.x!=0u || turf<0. || abs(ng.z)<.45;
        float near=1.-smoothstep(.0012,.0045,pixel);
        groundStain(p,standing,eyeRay,near,turf,d,n,rho,roughness,spec,metal);
        return;
    }
    // Skin, linen, wool and leather of one man, or his blade.
    uint layer=materialLayer(flags);
    uint coat=STAIN_BLADES+stainRoom(flags);
    bool hair=layer==HAIR_LAYER,eye=layer==EYES_LAYER;
    if(group<3u){
        if(layer==SKIN_LAYER || hair || eye)coat=0u;
        else if(layer>=LINEN_LAYER && layer<=LEATHER_LAYER)coat=layer-(LINEN_LAYER-1u);
        else return;
        coat+=4u*stainRoom(flags);
    }
    // A clean surface has no bounds.
    if(Stains(frame.blood.xy).bounds[2u*coat].x>1.e8)return;
    vec3 ra=a.p.xyz,rb=b.p.xyz,rc=c.p.xyz;
    if((flags.w&0x80000000u)!=0u){
        ra=motionRest(corner(h.tri,0));
        rb=motionRest(corner(h.tri,1));
        rc=motionRest(corner(h.tri,2));
    }
    vec3 p=h.b.x*ra+h.b.y*rb+h.b.z*rc;
    if(hair || eye){
        vec2 near=stainNear(coat,p);
        if(near.x<=0.)return;
        if(eye){
            // Lids that blood runs over wipe a little of it across the globe,
            // where tears thin it.
            rho=bloodTint(rho,.05*smoothstep(.1,1.,near.x)*(1.-.6*near.y),0.,vec3(0.));
            return;
        }
        // It draws the blood up between its strands, which cling together.
        if(eyeRay)near.x+=min(.24,near.x)*stainWander(vec2(p.x+.8*p.z,p.y-.6*p.z)*420.).x;
        float share=smoothstep(.10,.50,near.x);
        rho=mix(rho,bloodTint(rho,.11,near.y,.5*bloodDeep(.1,near.y)),share);
        roughness=mix(roughness,mix(.26,.5,near.y),.7*share);
        spec=mix(spec,mix(.05,.03,near.y),share);
        return;
    }
    vec3 e1=rb-ra,e2=rc-ra;
    // The surface itself, without its pores, threads or scratches.
    vec3 up=normalize(mat3(place)*(h.b.x*a.n.xyz+h.b.y*b.n.xyz+h.b.z*c.n.xyz));
    if(dot(up,n)<0.)up=-up;
    bool cloth=layer==LINEN_LAYER || layer==WOOL_LAYER;
    float grain=1.;
    if(cloth && eyeRay){
        // The front runs ahead along some threads and lags in others.
        vec2 st1=b.tex.xy-a.tex.xy,st2=c.tex.xy-a.tex.xy;
        vec2 uv=h.b.x*a.tex.xy+h.b.y*b.tex.xy+h.b.z*c.tex.xy;
        float det=st1.x*st2.y-st1.y*st2.x;
        vec3 warp=(st2.y*e1-st1.y*e2)*sign(det),weft=(st1.x*e2-st2.x*e1)*sign(det);
        vec2 count=layer==LINEN_LAYER?vec2(154.,122.):vec2(96.,90.);
        uvec2 yarn=uvec2(ivec2(floor(uv*count))+65536);
        uvec2 cord=yarn/5u;
        uvec2 part=uvec2(ivec2(floor(uv*count/21.))+4096);
        float thin=1.-smoothstep(.0005,.0016,pixel);
        vec2 lead=vec2(stainHash(cord.y*7919u+part.x*104729u),stainHash(cord.x*6007u+part.y*92821u))-.5;
        lead+=thin*(vec2(stainHash(yarn.y*15485863u),stainHash(yarn.x*32452843u))-.5);
        float reach=layer==LINEN_LAYER?.0013:.0008;
        p+=reach*(lead.x*normalize(warp+1.e-9)+lead.y*normalize(weft+1.e-9));
        if(a.tex.z>=0. && a.tex.w==0.){
            vec3 tint=h.b.x*a.tint.xyz+h.b.y*b.tint.xyz+h.b.z*c.tint.xyz;
            grain=clothGrain(uv,uint(a.tex.z),abs(det)/max(length(warp),1.e-9),tint,rho);
        }
    }
    Stain s;
    if(!stainAt(coat,p,eyeRay && pixel<.004,s))return;
    float dry=s.amount.z,film=s.amount.y;
    float wet=smoothstep(.003,.035,film)*(1.-smoothstep(.35,.95,dry));
    if(cloth){
        // Fibres send light through the blood more than once, and a dark dye
        // leaves little of it to come back until blood coats them all.
        float nap=layer==WOOL_LAYER?1.:0.;
        float body=smoothstep(.02,.35,luma(rho));
        float full=clamp(s.amount.x/max(s.hold,.01),0.,1.);
        body=mix(mix(.42,.62,smoothstep(.12,.85,full)),.94,body);
        rho*=1.-.30*smoothstep(.05,.7,full)*(1.-dry);
        // Linen draws it in evenly. On a nap it lies in patches until they
        // meet, and wool of its own colour shows between them.
        float laid=1.-nap*exp(-s.amount.x*(.4+.6*grain*grain)/.07);
        float held=s.amount.x/max(laid,.02);
        vec3 deep=bloodDeep(.6*held,dry)*grain*body*mix(1.,.78,nap);
        rho=mix(rho,bloodTint(rho,3.*min(held,.5),dry,deep),laid);
        // Wet fibres mirror less than dry ones, since blood bends light
        // almost as they do.
        float damp=full*(1.-dry);
        roughness=mix(roughness,mix(.52,.74,nap),.7*damp);
        spec=mix(spec,mix(.021,.010,nap),damp);
        // Blood that the yarns cannot hold shines between them. Nap stands
        // through a film that would lie smooth on linen and breaks it up.
        float loose=smoothstep(.02,.16,film)*(1.-dry);
        loose*=mix(.9,.55-.55*smoothstep(.74,1.02,grain),nap);
        n=normalize(mix(n,up,mix(.8,.2,nap)*loose));
        bloodSheen(loose,mix(.26,.36,nap),n,d,roughness,spec,metal);
        return;
    }
    vec3 deep=bloodDeep(s.amount.x/max(s.cover,.3),dry);
    float inside=1.;
    if(eyeRay && pixel<.004){
        // On skin and steel it ends in a steep rim that the cells only blur.
        // How deep they are tells where between them it lies.
        inside=smoothstep(.22,.50,s.rim);
        s.amount.xy/=max(s.cover,.3);
        if(coat>=STAIN_BLADES){
            // Blood does not wet polished steel. The pull of the cut draws a
            // film out into streaks with bare metal between them. Beads stay
            // whole, and from afar only the mean of it is left.
            float line=.5+.5*stainWander(vec2((p.x+.22*p.z)*1150.,p.z*70.)).x;
            float tear=.5+.5*stainWander(p.xz*vec2(420.,190.)).y;
            float near=1.-smoothstep(.0007,.0018,pixel);
            float bead=smoothstep(.12,.30,s.amount.y);
            s.amount.xy*=mix(mix(1.1,.15+2.3*line*line*(.5+tear),near),1.,bead);
            inside*=mix(mix(.7,smoothstep(.0025,.009,s.amount.x),near),1.,bead);
        }
        film=s.amount.y*inside;
        wet*=inside;
    }
    rho=mix(rho,bloodTint(rho,2.*s.amount.x,dry,deep),inside);
    if(eyeRay && pixel<.004 && film>.004){
        // Carry the rise of the film from the bind pose to this pose through
        // the edges of the triangle that both share.
        mat3 turn=mat3(place);
        vec3 w1=turn*(b.p.xyz-a.p.xyz),w2=turn*(c.p.xyz-a.p.xyz);
        vec3 side=cross(w1,w2);
        float area=dot(side,side);
        if(area>1.e-18){
            vec3 grade=(dot(s.slope,e1)*cross(w2,side)+dot(s.slope,e2)*cross(side,w1))/area;
            grade*=min(1.,.95/max(length(grade),1.e-6));
            // The film itself is smooth over pores and scratches.
            vec3 bent=normalize(mix(n,up,.8*wet)-grade);
            if(dot(bent,ng)>.15 && dot(bent,d)<-.01)n=bent;
        }
    }
    // Steel still mirrors through a thin film, only redder.
    float mirror=metal*(1.-inside*(1.-exp(-5.*s.amount.x)));
    if(metal>.5)wet=min(wet,1.-exp(-9.*film));
    bloodSheen(wet,mix(.32,.20,smoothstep(.02,.12,film)),n,d,roughness,spec,metal);
    metal=max(metal,mirror);
    // Dry blood is dull and a little rough where it lies thick.
    float crust=inside*smoothstep(.004,.03,s.amount.x)*smoothstep(.3,1.,dry);
    metal*=1.-crust;
    roughness=mix(roughness,.58,crust);
    spec=mix(spec,.034,crust);
}
