// Where the lids meet the eye. Two rays of a few millimetres run along the
// globe, up and down, and find how far each lid is. The corner between them
// holds tears that climb both sides in a small hollow arc. Its upturned part
// catches the light as the thin bright line of a living eye. The oil that
// floats on tears reflects more than water does. The same distances shade the
// white below the upper lid and let its colour run into the lid's own.
const float TEAR=.00042, TEAR_MIRROR=.036, LID_REACH=.0032;

struct Lids {
    float low, high; // metres to each lid along the globe
    vec3 up;         // tangent of the globe towards the upper lid
    float place;     // millimetres along the lower lid where tears are near
};

// Vertex-painted globes and menisci both use the Eyes layer. The meniscus
// reaches the lid and must stop a lid-distance ray, unlike the globe.
bool meniscus(Vertex a) { return a.tex.z==-1. && a.tex.x==-2.; }
bool lidLining(Vertex a) { return a.tex.z==-1. && a.tex.x!=-1.; }
float alongLid(Vertex a,Vertex b,Vertex c,vec3 at) {
    return skinPlaced(a)?dot(at,vec3(skinRest(a).x,skinRest(b).x,skinRest(c).x)):0.;
}

// Look past the shell, the film and the lashes that root beside them.
float lidAt(int globe,vec3 o,vec3 d,float reach,out Hit q) {
    float from=0.;
    for(int k=0;k<6;k++) {
        if(!traceFrom(o,d,from,reach,false,q))return reach;
        if(q.objectID!=globe) {
            uint layer=materialLayer(objects[q.objectID].flags);
            if(layer==EYES_LAYER?lidLining(loadVertex(corner(q.tri,0))):layer!=HAIR_LAYER)
                return q.t;
        }
        from=q.t+.00002;
    }
    return reach;
}
Lids lidsAt(int globe,vec3 p,vec3 n) {
    // The lids go along with his head, whether he stands, nods or lies.
    uint flags=objects[globe].flags.w,man=flags>>11u&7u;
    vec3 up=man==1u || man==2u?frame.crowns[flags>>15u&31u].xyz:objects[globe].current[2].xyz;
    up=normalize(up-n*dot(up,n));
    vec3 o=p+n*.00004;
    Hit q;
    float high=lidAt(globe,o,up,LID_REACH,q),low=lidAt(globe,o,-up,LID_REACH,q),place=0.;
    if(low<TEAR)place=alongLid(loadVertex(corner(q.tri,0)),loadVertex(corner(q.tri,1)),
                               loadVertex(corner(q.tri,2)),q.b);
    return Lids(low,high,up,place);
}

// Sky that the open lids still let in. The filters blur the traced shade
// over more than its true width, so this part belongs to the surface.
float lidShade(Lids l) {
    return (1.-.52*exp(-l.high/.00085))*(1.-.20*exp(-l.low/.00040));
}

// Normal where the sight line enters the tears, a quarter circle that touches
// the globe and the lid. at is the point it aims at, as the distance from the
// corner along the globe (x) or along the lid (y). up and away are those two
// directions. The edge of a lid runs in small waves that break the image of
// the sun into short dashes. place is where along it, in millimetres. slack
// is the mean square angle that one sample spans.
bool tearLine(vec2 at,vec3 up,vec3 away,float place,vec3 d,float pitch,inout vec3 n,
              out float slack) {
    slack=0.;
    if(max(at.x,at.y)>=TEAR || pitch>TEAR)return false;
    vec2 v=-vec2(dot(d,up),dot(d,away));
    float size=length(v);
    if(size<.05)return false;
    v/=size;
    vec2 q=max(at,vec2(0.))/TEAR-1.;
    float b=dot(q,v),inside=b*b-dot(q,q)+1.;
    if(inside<=0.)return false;
    vec2 m=v*(b+sqrt(inside))-q;
    if(min(m.x,m.y)<=0.)return false;
    const vec2 wave=vec2(2.9,7.6),lean=vec2(.10,.11);
    vec2 keep=exp(-.5*sq(360.*pitch)*wave*wave);
    n=normalize(up*m.x+away*m.y+cross(up,away)*dot(lean*keep,sin(wave*place)));
    slack=min(.16,.10*sq(pitch/(TEAR*max(.3,dot(m,v))))+.5*dot(lean*lean,1.-keep*keep));
    return true;
}

// Height over the globe, which the paint keeps in the reflectance.
float lidHeight(Vertex a) { return ((a.n.w-.022)*64.-.6)*.001; }

// The moist rim of each lid and the flesh in the corner. Fine uneven bumps
// break up the light on it.
void lidRim(Hit h,Vertex a,Vertex b,Vertex c,vec3 d,vec3 n,inout vec3 m,inout float roughness,
            inout float spec) {
    // Tears climb the first fraction of a millimetre.
    float ha=lidHeight(a),hb=lidHeight(b),hc=lidHeight(c),slack;
    float high=dot(h.b,vec3(ha,hb,hc));
    if(high<TEAR) {
        vec3 e=b.p.xyz-a.p.xyz,g=c.p.xyz-a.p.xyz,face=cross(e,g);
        vec3 away=mat3(objects[h.objectID].current)*(cross(g,face)*(hb-ha)+cross(face,e)*(hc-ha));
        away-=n*dot(away,n);
        float pitch=h.t*2.*length(frame.right.xyz)/float(frame.film.x);
        if(dot(away,away)>0. &&
           tearLine(vec2(0.,high),n,normalize(away),alongLid(a,b,c,h.b),d,pitch,m,slack)) {
            roughness=sqrt(sqrt(sq(.010)+slack));
            spec=TEAR_MIRROR;
            m=normalize(m-d*max(0.,.06+dot(m,d)));
            return;
        }
    }
    vec2 sa,sb,sc,slope=vec2(0.);
    SkinPatch s;
    skinAxes(a,b,c,sa,sb,sc);
    if(!skinPatch(h,a,b,c,d,sa,sb,sc,false,s))return;
    // Tears level the moist part.
    float hidden=0.,even=mix(.45,1.,smoothstep(.12,.30,roughness));
    for(int k=0;k<2;k++) {
        float scale=k==0?1.7:4.1,bump=even*(k==0?.15:.12);
        float keep=exp(-4.95*(s.spread.x+s.spread.y)*sq(scale));
        slope+=bump*keep*skinSwell(s.q*scale,0x6d2bu+uint(k));
        hidden+=2.*sq(bump)*(1.-sq(keep));
    }
    m=skinTilt(s,n,slope);
    m=normalize(m-d*max(0.,.10+dot(m,d)));
    roughness=sqrt(sqrt(sq(sq(roughness))+hidden));
}

// The white of the eye at the primary hit.
void eyeWhite(Hit h,vec3 d,vec3 n,inout vec3 m,inout vec3 rho,inout float roughness,
              inout float spec) {
    vec3 p=frame.eye.xyz+h.t*d;
    Lids l=lidsAt(h.objectID,p,n);
    float pitch=h.t*2.*length(frame.right.xyz)/float(frame.film.x);
    // Thin moist tissue folds onto the globe at the lid.
    float fold=1.-smoothstep(.00006,.00038,l.low),above=1.-smoothstep(.00004,.00030,l.high);
    rho=mix(rho,vec3(.46,.215,.165),max(.85*fold,.8*above))*lidShade(l);
    float slack;
    if(tearLine(vec2(l.low,0.),l.up,n,l.place,d,pitch,m,slack)) {
        roughness=sqrt(sqrt(sq(.010)+slack));
        spec=TEAR_MIRROR;
        m=normalize(m-d*max(0.,.06+dot(m,d)));
    }
}

// film holds one wet lobe, laid out like the two of skin. Its last entry
// marks an eye. spec only sets how many paths follow the reflection. At its
// true share of a few hundredths the bright sky would be met so rarely that
// the temporal pass takes each hit for an outlier and cuts it.
void eyeSurface(Hit h,Vertex a,Vertex b,Vertex c,vec3 d,vec3 n,inout vec3 m,inout vec3 rho,
                inout float roughness,inout float spec,inout vec4 film) {
    if(meniscus(a)) {
        // siviAg supplies the curved wet surface itself. Keep its edge
        // colour, tear coverage and authored GGX alpha. Reapplying the
        // synthetic scleral fold here would wash out that narrow strip.
        m=normalize(n-d*max(0.,.06+dot(n,d)));
        roughness=sqrt(max(.01,roughness));
    }
    else if(!lidLining(a))eyeWhite(h,d,n,m,rho,roughness,spec);
    else if(skinPlaced(a))lidRim(h,a,b,c,d,n,m,roughness,spec);
    else return;
    film=vec4(max(.01,sq(roughness)),1.,spec,2.);
    spec=max(spec,.095);
}
