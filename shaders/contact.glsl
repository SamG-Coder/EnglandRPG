// Blood on skin, garments, blades and ground. It is stored where it lies, as
// thickness in small cells of the bind pose or of the level ground, so eye,
// reflection and diffuse rays agree and nothing slides when a body moves.
// The renderer specializes the whole path away for scenes with no weapon
// encounter, and a clean encounter costs one test of frame.blood.z.
#extension GL_EXT_buffer_reference_uvec2 : require
layout(constant_id=2) const uint contactMarks=0u;

// Matches combat::blood::atlas.
layout(buffer_reference,std430,buffer_reference_align=16) readonly buffer Stains {
    vec4 bounds[24];    // corner and cells per metre, then corner and capacity
    vec4 cuts[64];      // four for each open wound, see woundAt
    uvec2 table[16384]; // key, then page in 13 bits and a value above it
    uint words[];       // 512 for each page
};
const uint STAIN_GROUND=11u;
const uint STAIN_NONE=0xffffffffu;
const float STAIN_DEEPEST=4.;
const float TILE_STEP=.002;

// Bind-space point of a skinned vertex, to 0.3 mm. Matches rest_word.
vec3 motionRest(uint id){
    uint bits=floatBitsToUint(oldPositions[id-frame.streaming.z].w);
    // Two runs of words that are ordinary numbers when read as a float.
    bits-=(bits>=0x80000000u)?0x01800000u:0x00800000u;
    uint row=bits/1365u;
    return vec3(uvec3(bits%1365u,row%1040u,row/1040u))/1625.-vec3(.42,.33,.045);
}

uint stainPage(uint key,out uint value){
    Stains s=Stains(frame.blood.xy);
    uint slot=key*0x9e3779b1u>>18u;
    value=0u;
    for(uint i=0u;i<24u;i++){
        uvec2 row=s.table[(slot+i)&16383u];
        if(row.x==key){
            value=row.y>>13u;
            return row.y&8191u;
        }
        if(row.x==0u)break;
    }
    return STAIN_NONE;
}

// Millimetres in all, the liquid part on the outside, and dryness. The word
// keeps the second in which the blood came. Thick layers dry more slowly.
vec3 stainWord(uint w){
    float all=float(w&2047u)/2047.,film=float(w>>11u&1023u)/1023.;
    all*=all*STAIN_DEEPEST;
    float seconds=mod(uintBitsToFloat(frame.blood.w)-float(w>>21u&1023u),1024.);
    return vec3(all,film*film*STAIN_DEEPEST,min(1.,seconds/(45.+420.*all)));
}

struct Stain {
    vec3 amount;  // as from stainWord
    vec3 slope;   // rise of the film per length, in the space of the cells
    float hold;   // what this cloth can take up, zero for skin and steel
    float cover;  // share of the cells around here that carry any blood
};

// Height of the wet surface, flattened where it is deep. Cells of a bead or
// a puddle differ in depth, and its rim would glitter with them otherwise.
float stainRise(float mm){
    return .8*(1.-exp(-1.7*mm));
}

// Only cells that the surface really crosses have a value. Dividing by the
// weight of those keeps a film from fading towards the empty ones.
bool stainAt(uint coat,vec3 p,bool fine,out Stain stain){
    stain=Stain(vec3(0.),vec3(0.),0.,0.);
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
        uvec3 at=uvec3(from+step+ivec3(256,256,64));
        uint unused;
        page[k]=stainPage(coat<<28u|(at.z&1023u)<<18u|(at.y&511u)<<9u|(at.x&511u),unused);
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
        stain.cover+=weight*smoothstep(.0015,.016,amount.x);
    }
    if(sum.w<1.e-4)return false;
    stain.amount=sum.xyz/sum.w;
    stain.cover/=sum.w;
    stain.slope=(rise-lean*height/sum.w)/sum.w*lo.w*.001;
    return stain.amount.x>.0008;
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
// have no cells of their own. `group` is 1 or 2 as in the instance flags and
// p a point of the bind pose. Returns millimetres and dryness. It fills the
// cut from its floor to its lips, and what stands clear keeps a thin film.
vec2 woundFilm(uint group,vec3 p){
    if(frame.blood.z==0u)return vec2(0.);
    Stains s=Stains(frame.blood.xy);
    vec2 most=vec2(0.);
    for(uint i=0u;i<16u;i++){
        vec4 entry=s.cuts[4u*i];
        if(uint(entry.w)!=group)continue;
        vec4 along=s.cuts[4u*i+1u],inward=s.cuts[4u*i+2u],state=s.cuts[4u*i+3u];
        vec3 r=p-entry.xyz;
        float x=abs(dot(r,along.xyz))/(.5*along.w+.005);
        float z=dot(r,inward.xyz)/max(inward.w,.002);
        float y=length(r-dot(r,along.xyz)*along.xyz-dot(r,inward.xyz)*inward.xyz);
        if(x>1.3 || z<-.6 || z>1.6 || y>.03)continue;
        float full=smoothstep(.75-state.x,1.05-state.x,z);
        float film=smoothstep(0.,.4,state.y)*mix(.045,1.2,full)*smoothstep(1.3,.9,x);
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

vec3 bloodDeep(float dry){
    return mix(vec3(.086,.0030,.0032),vec3(.030,.0078,.0056),dry);
}

// A wet film is smooth and reflects like water with a little more body.
void bloodSheen(float wet,float smoothness,vec3 n,vec3 d,inout float roughness,
                inout float spec,inout float metal){
    float edge=1.-clamp(-dot(n,d),0.,1.);
    float reflect=.029+.60*edge*edge*edge*edge*edge;
    metal*=1.-wet;
    roughness=mix(roughness,smoothness,wet);
    spec=mix(spec,min(.4,reflect),wet);
}

// How light this place is against the cloth around it, so that a stain keeps
// the light and dark fibres that it colours. `density` is chart lengths per
// metre. The record of the smaller copies is looked up in ground.glsl.
uint surfaceRecord(uint base);
float clothGrain(vec2 uv,uint base,float density,vec3 tint,vec3 rho){
    ivec2 full=ivec2(mapWord(base),mapWord(base+1u));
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

void groundStain(vec3 p,vec3 ng,bool blade,bool eyeRay,vec3 d,inout vec3 n,inout vec3 rho,
                 inout float roughness,inout float spec,inout float metal){
    Stains s=Stains(frame.blood.xy);
    vec4 lo=s.bounds[2u*STAIN_GROUND],hi=s.bounds[2u*STAIN_GROUND+1u];
    if(any(lessThan(p,lo.xyz)) || any(greaterThan(p,hi.xyz)))return;
    vec2 q=(p.xy-vec2(lo.w,hi.w))/TILE_STEP;
    // Grains and pores carry the front of a stain ahead or hold it back.
    if(!eyeRay)q=floor(q)+.5;
    else if(!blade)q+=1.7*stainWander(p.xy*31.)+.45*stainWander(p.xy*85.)+.18*stainWander(p.xy*230.);
    vec2 base=floor(q),f=q-base;
    mat3x2 w=mat3x2(.5*(1.-f)*(1.-f),.75-(f-.5)*(f-.5),.5*f*f);
    mat3x2 g=mat3x2(f-1.,1.-2.*f,f);
    ivec2 last=ivec2(0x7fffffff);
    uint page=STAIN_NONE;
    float level=0.;
    vec4 sum=vec4(0.); // on top, liquid, sunk in, dryness
    vec2 slope=vec2(0.);
    float earth=0.,cover=0.;
    for(int y=0;y<3;y++)for(int x=0;x<3;x++){
        ivec2 c=ivec2(base)+ivec2(x,y)-1;
        ivec2 t=c>>4;
        if(any(notEqual(t,last))){
            last=t;
            uint value;
            page=stainPage(10u<<28u|uint(t.x+8192)<<14u|uint(t.y+8192),value);
            level=float(value)/256.-1024.;
        }
        if(page==STAIN_NONE)continue;
        // Stay on the surface that was hit, not on a shelf or a floor below.
        float above=p.z-level;
        if(above<-.06 || above>(blade?.22:.035))continue;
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
    if(blade){
        // Drops meet a blade of grass on the way down. Each blade keeps the
        // part that struck it, higher ones a little less.
        uvec3 c=uvec3(ivec3(floor(p/vec3(.004,.004,.011)))+65536);
        float luck=stainHash(c.x*73856093u^c.y*19349663u^c.z*83492791u);
        float film=.11*smoothstep(luck,luck+.4,held*3.2)*(.4+.9*luck);
        if(film<=0.)return;
        rho=bloodTint(rho,2.*film,sum.w,bloodDeep(sum.w));
        bloodSheen(smoothstep(0.,.05,film)*(1.-sum.w),.27,n,d,roughness,spec,metal);
        return;
    }
    // What has sunk in darkens the earth and tints it. What stands on it, or
    // on boards and stone, is a film with its own surface.
    float damp=1.-exp(-2.6*sum.z);
    rho*=1.-.52*damp;
    rho=bloodTint(rho,.55*sum.z,sum.w,mix(vec3(.034,.0062,.0048),vec3(.021,.0088,.0062),sum.w));
    // The rim of a drop or puddle is a steep line, not a fading one. It lies
    // where half of the cells around are wet.
    vec2 rim=mix(vec2(.34,.62),vec2(.10,.80),earth);
    float inside=eyeRay?smoothstep(rim.x,rim.y,cover):step(.0015,sum.x);
    if(eyeRay)sum.xy/=max(cover,.3);
    rho=mix(rho,bloodTint(rho,2.*sum.x,sum.w,bloodDeep(sum.w)),inside);
    float pool=inside*smoothstep(.02,.16,sum.y)*(1.-.85*sum.w);
    if(eyeRay && pool>0.){
        // A deep pool hides the grain below it and curves down at its rim.
        vec3 calm=normalize(vec3(-clamp(slope*.5,-.8,.8),1.));
        n=normalize(mix(n,calm,pool*smoothstep(.03,.4,sum.y)));
    }
    bloodSheen(max(pool,.5*damp*(1.-sum.w)),mix(.50,.17,pool),n,d,roughness,spec,metal);
    roughness=mix(roughness,.62,smoothstep(.5,1.,sum.w)*smoothstep(.02,.1,sum.x));
}

void applyMarks(Hit h,Vertex a,Vertex b,Vertex c,vec3 d,bool eyeRay,vec3 ng,inout vec3 n,
                inout vec3 rho,inout float roughness,inout float spec,inout float metal){
    if(frame.blood.z==0u)return;
    uvec4 flags=objects[h.objectID].flags;
    uint group=(flags.w>>11u)&7u;
    if(group>=5u)return;
    mat4x3 place=mat4x3(objects[h.objectID].current);
    float pixel=2.*h.t*length(frame.right.xyz)/float(frame.film.x);
    if(group==0u){
        if((frame.blood.z>>STAIN_GROUND&1u)==0u)return;
        vec3 local=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
        vec3 p=place*vec4(local,1.);
        // A clump leans in the wind by a shear that is zero at its root.
        bool blade=flags.x!=0u;
        if(blade)p=place[0]*local.x+place[1]*local.y+vec3(0.,0.,length(place[0])*local.z)+place[3];
        groundStain(p,ng,blade,eyeRay,d,n,rho,roughness,spec,metal);
        return;
    }
    // Skin, linen, wool and leather of one man, or one of the two blades.
    uint layer=materialLayer(flags);
    uint coat=group+5u;
    if(group<=2u){
        if(layer==16u)coat=0u;
        else if(layer>=19u && layer<=21u)coat=layer-18u;
        else return;
        coat+=4u*(group-1u);
    }
    if((frame.blood.z>>coat&1u)==0u)return;
    vec3 ra=a.p.xyz,rb=b.p.xyz,rc=c.p.xyz;
    if((flags.w&0x80000000u)!=0u){
        ra=motionRest(corner(h.tri,0));
        rb=motionRest(corner(h.tri,1));
        rc=motionRest(corner(h.tri,2));
    }
    vec3 p=h.b.x*ra+h.b.y*rb+h.b.z*rc;
    vec3 e1=rb-ra,e2=rc-ra;
    // The surface itself, without its pores, threads or scratches.
    vec3 up=normalize(mat3(place)*(h.b.x*a.n.xyz+h.b.y*b.n.xyz+h.b.z*c.n.xyz));
    if(dot(up,n)<0.)up=-up;
    bool cloth=layer==19u || layer==20u;
    float grain=1.;
    if(cloth && eyeRay){
        // The front runs ahead along some threads and lags in others.
        vec2 st1=b.tex.xy-a.tex.xy,st2=c.tex.xy-a.tex.xy;
        vec2 uv=h.b.x*a.tex.xy+h.b.y*b.tex.xy+h.b.z*c.tex.xy;
        float det=st1.x*st2.y-st1.y*st2.x;
        vec3 warp=(st2.y*e1-st1.y*e2)*sign(det),weft=(st1.x*e2-st2.x*e1)*sign(det);
        vec2 count=layer==19u?vec2(124.,112.):vec2(96.,88.);
        uvec2 yarn=uvec2(ivec2(floor(uv*count))+65536);
        uvec2 cord=yarn/5u;
        uvec2 part=uvec2(ivec2(floor(uv*count/21.))+4096);
        float thin=1.-smoothstep(.0005,.0016,pixel);
        vec2 lead=vec2(stainHash(cord.y*7919u+part.x*104729u),stainHash(cord.x*6007u+part.y*92821u))-.5;
        lead+=thin*(vec2(stainHash(yarn.y*15485863u),stainHash(yarn.x*32452843u))-.5);
        float reach=layer==19u?.0013:.0008;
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
    vec3 deep=bloodDeep(dry);
    if(cloth){
        // Fibres send light through the blood more than once, and a dark dye
        // leaves little of it to come back until blood coats them all.
        float body=smoothstep(.02,.35,luma(rho));
        float full=clamp(s.amount.x/max(s.hold,.01),0.,1.);
        body=mix(mix(.22,.80,smoothstep(.12,.85,full)),.94,body);
        rho*=1.-.30*smoothstep(.05,.7,full)*(1.-dry);
        rho=bloodTint(rho,3.*min(s.amount.x,.5),dry,deep*grain*body);
        float damp=full*(1.-dry);
        roughness=mix(roughness,.52,.7*damp);
        spec=mix(spec,.034,damp);
        // Nap stands through a film that would lie smooth on linen.
        float loose=smoothstep(.02,.16,film)*(1.-dry)*(layer==20u?.55:.9);
        n=normalize(mix(n,up,.8*loose));
        bloodSheen(loose,layer==20u?.34:.26,n,d,roughness,spec,metal);
        return;
    }
    float inside=1.;
    if(eyeRay && pixel<.004){
        // On skin and steel it ends in a steep rim that the cells only blur.
        inside=smoothstep(.26,.58,s.cover);
        s.amount.xy/=max(s.cover,.3);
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
    bloodSheen(wet,mix(.32,.20,smoothstep(.02,.12,film)),n,d,roughness,spec,metal);
    // Dry blood is dull and a little rough where it lies thick.
    float crust=inside*smoothstep(.004,.03,s.amount.x)*smoothstep(.3,1.,dry);
    metal*=1.-crust;
    roughness=mix(roughness,.58,crust);
    spec=mix(spec,.034,crust);
}
