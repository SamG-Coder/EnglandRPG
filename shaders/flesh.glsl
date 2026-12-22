// Fine structure of opened tissue, below the spacing of its vertices. Those
// carry their own coordinates in millimetres, with z along the fibres, so
// the grain stays with a wound however the body moves. Their third coordinate
// is -1.5 on muscle, -0.5 on spongy bone and -1 on everything else. In place
// of a reflectance they carry smooth noise that says where blood lies. The
// caller specializes this away together with the contact marks.

// The grids of the noise lie aslant, or their rows would show on a flat cut.
const mat3 ASLANT=mat3(0.,.8,.6,-.8,.36,-.48,-.6,-.48,.64);

float fleshGrain(vec3 p){
    vec3 base=floor(p),f=p-base;
    f=f*f*(3.-2.*f);
    uvec3 k=uvec3(ivec3(base)+4096);
    float v[8];
    for(uint i=0u;i<8u;++i){
        uvec3 c=k+uvec3(i&1u,(i>>1u)&1u,i>>2u);
        uint s=c.x*0x8da6b343u+c.y*0xd8163841u+c.z*0xcb1ab31fu;
        s=(s^(s>>15u))*0x2c1b3c6du;
        s=(s^(s>>12u))*0x297a2d39u;
        v[i]=float((s^(s>>15u))>>8u)/16777216.;
    }
    vec4 x=mix(vec4(v[0],v[2],v[4],v[6]),vec4(v[1],v[3],v[5],v[7]),f.x);
    vec2 y=mix(x.xz,x.yw,f.y);
    return mix(y.x,y.y,f.z);
}

// Bundles of threads side by side: width of the seam between two of them,
// and a number for each one. They run on along z.
vec2 fleshBundle(vec2 p){
    ivec2 base=ivec2(floor(p));
    float near=9.,next=9.;
    uint owner=0u;
    for(int i=0;i<9;++i){
        ivec2 c=base+ivec2(i%3-1,i/3-1);
        uint s=uint(c.x+4096)*0x8da6b343u+uint(c.y+4096)*0xd8163841u;
        s=(s^(s>>15u))*0x2c1b3c6du;
        s=(s^(s>>12u))*0x297a2d39u;
        s^=s>>15u;
        vec2 d=vec2(c)+.12+.76*vec2(s&0xffffu,s>>16u)/65535.-p;
        float r=dot(d,d);
        if(r<near){next=near;near=r;owner=s;}
        else next=min(next,r);
    }
    return vec2(sqrt(next)-sqrt(near),float((owner>>8u)&0xffu)/255.);
}

// Pale tissue between small and large bundles, then a tint for each small
// one. It is thicker in some places than in others, and fades out once a pixel
// no longer shows it.
vec3 fleshWeave(vec3 q,float pixel){
    vec2 bend=.55*vec2(fleshGrain(q*vec3(.42,.42,.05)),fleshGrain(q*vec3(.42,.42,.05)+31.));
    vec2 small=fleshBundle((q.xy+bend)/1.35+vec2(0.,.004*q.z));
    vec2 large=fleshBundle((q.xy+1.6*bend)/5.6);
    vec2 seen=1.-smoothstep(vec2(.35,1.2),vec2(1.1,4.),vec2(pixel));
    float edge=.5*pixel;
    float thin=1.-smoothstep(.02+edge*.5,.17+edge,small.x*1.35);
    float wide=1.-smoothstep(.08+edge*.5,.42+edge,large.x*5.6);
    float full=smoothstep(.30,.72,fleshGrain(q*vec3(.34,.34,.05)+57.));
    thin*=.12+.88*full;
    wide*=.45+.55*full;
    return vec3(thin*seen.x,wide*seen.y,(small.y-.5)*seen.x);
}

// The net of fine struts inside a bone, with marrow between them.
float fleshStrut(vec3 q){
    q=ASLANT*q;
    vec2 way=abs(2.*vec2(fleshGrain(q/.95),fleshGrain(q/.80+9.))-1.);
    return 1.-smoothstep(.08,.36,min(way.x,way.y));
}

// Height in millimetres. Muscle shows threads and spongy bone its struts,
// everything else fine lumps.
float fleshSeam(vec3 weave){return .045*weave.x+.11*weave.y;}
float fleshHeight(vec3 q,float muscle,float spongy,vec2 seen,float pixel){
    vec3 along=ASLANT*(q*vec3(1.,1.,mix(1.,.06,muscle)));
    float coarse=fleshGrain(along/mix(.62,.34,muscle))-.5;
    float fine=fleshGrain(along/.15+17.)-.5;
    float bundles=0.;
    if(muscle>.02)bundles=-muscle*fleshSeam(fleshWeave(q,pixel));
    if(spongy>.02)bundles+=spongy*seen.x*.22*fleshStrut(q);
    return .11*coarse*seen.x+.045*fine*seen.y+bundles;
}

void fleshDetail(Hit h,Vertex a,Vertex b,Vertex c,vec3 ng,inout vec3 n,
                 inout vec3 rho,inout float roughness,inout float spec){
    vec3 qa=vec3(a.tex.xy,-a.tex.w),qb=vec3(b.tex.xy,-b.tex.w),qc=vec3(c.tex.xy,-c.tex.w);
    vec3 q=h.b.x*qa+h.b.y*qb+h.b.z*qc;
    mat3 turn=mat3(objects[h.objectID].current);
    vec3 e=turn*(b.p.xyz-a.p.xyz)*1000.,g=turn*(c.p.xyz-a.p.xyz)*1000.;
    float le=length(e),lg=length(g);
    float pixel=2000.*h.t*length(frame.right.xyz)/float(frame.film.x);
    // Smears end in a clear edge that runs through the faces. The film on them
    // is thin and light there and gets deeper and darker further in.
    vec3 lies=10.*vec3(a.n.w,b.n.w,c.n.w)-.4;
    float blood=dot(h.b,lies);
    spec=.040;
    if(blood>.5){
        float steep=max(abs(lies.y-lies.x)/max(le,.05),abs(lies.z-lies.x)/max(lg,.05));
        float fringe=clamp(pixel*steep,.008,.08);
        blood+=.05*(fleshGrain(ASLANT*q/.4)-.5)*(1.-smoothstep(.2,.8,pixel));
        float depth=.32*smoothstep(.61-fringe,.61+fringe,blood)
                    +1.5*smoothstep(.61,.74,blood)+2.4*smoothstep(.72,.95,blood);
        // As `wet` in src/combat/flesh/look.rs.
        vec3 through=exp(vec3(-.32,-3.4,-4.3)*depth);
        float cover=1.-exp(-2.2*depth);
        rho=rho*through+vec3(.086,.0030,.0032)*(1.-through);
        roughness=mix(roughness,.17,cover);
        spec=mix(spec,.046,cover);
    }
    vec3 along=qb-qa,across=qc-qa;
    // The threads turn between two muscles. Leave the seam plain.
    if(le<1.e-4 || lg<1.e-4 || dot(along,along)>9.*le*le || dot(across,across)>9.*lg*lg)return;
    vec2 seen=1.-smoothstep(vec2(.22,.07),vec2(.9,.30),vec2(pixel));
    if(pixel>4.)return;
    float kind=-2.-2.*dot(h.b,vec3(a.tex.z,b.tex.z,c.tex.z));
    float muscle=clamp(kind,0.,1.),spongy=clamp(-kind,0.,1.);
    // Blood hides the pale seams and fills the marrow.
    float film=1.-smoothstep(.18,.33,roughness),seam=0.;
    if(muscle>.02){
        vec3 weave=fleshWeave(q,pixel);
        seam=muscle*fleshSeam(weave);
        vec3 pale=vec3(.36,.20,.16);
        rho*=1.+.42*weave.z*muscle;
        rho=mix(rho,pale,muscle*mix(.50,.10,film)*max(.75*weave.x,weave.y));
    }
    if(spongy>.02){
        float shown=spongy*(1.-smoothstep(.18,.65,pixel))*mix(1.,.3,film);
        rho*=mix(vec3(1.),mix(vec3(.62,.36,.28),vec3(1.38,1.75,1.85),fleshStrut(q)),shown);
    }
    if(seen.x<=0.)return;
    const float reach=.03;
    e/=le;
    g/=lg;
    float centre=fleshHeight(q,muscle,spongy,seen,pixel);
    vec2 rise=vec2(fleshHeight(q+along*(reach/le),muscle,spongy,seen,pixel),
                   fleshHeight(q+across*(reach/lg),muscle,spongy,seen,pixel))-centre;
    rise/=reach;
    float k=dot(e,g),scale=1./max(1.-k*k,.05);
    vec3 slope=(e*(rise.x-k*rise.y)+g*(rise.y-k*rise.x))*scale;
    // A film of blood fills the finest grooves.
    slope*=mix(.85,.35,film)*min(1.,1.1/max(length(slope),1.e-4));
    vec3 bumped=normalize(n-slope);
    n=normalize(mix(n,bumped,smoothstep(.08,.3,dot(bumped,ng))));
    // Seams are pale, not dark.
    rho*=clamp(1.+(centre+seam)*mix(3.2,1.6,film),.6,1.4);
    roughness=clamp(roughness+centre*.35,.10,.6);
}

// Blood that stands in an opening or runs down its walls, as the fight fills
// and dries it.
void fleshBlood(Hit h,vec3 d,vec3 n,inout vec3 rho,inout float roughness,inout float spec,
                inout float metal){
    vec3 p=h.b.x*motionRest(corner(h.tri,0))
          +h.b.y*motionRest(corner(h.tri,1))
          +h.b.z*motionRest(corner(h.tri,2));
    vec2 film=woundFilm((objects[h.objectID].flags.w>>11u)&7u,p);
    rho=bloodTint(rho,2.*film.x,film.y,bloodDeep(film.x,film.y));
    bloodSheen(smoothstep(.02,.1,film.x)*(1.-film.y),.24,n,d,roughness,spec,metal);
}
