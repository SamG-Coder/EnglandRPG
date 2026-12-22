// Direct light on the iris and on the white of the eye behind the cornea. A
// shadow ray that starts behind a refracting shell stops at the shell. Light
// then arrives only by scattered rays that leave between the lids and happen
// to meet its source. That is one in fifty thousand for the sun and one in
// eighty for a lamp of the showroom. The filters take such hits for outliers,
// and the iris looks dead beside a lit face.
//
// Solve the refracted segment instead. The front of the cornea is close to a
// sphere, so a few steps give the point where the light enters. Rays through
// the actual mesh still decide whether a lid, a lash or the brow is in the
// way. The curved front also gathers the light. That bright crescent lies on
// the side of the iris facing away from the source. trace.comp leaves out the
// scattered rays that would bring the same light again.
const float AQUEOUS=1.336;

bool isEye(int object) { return materialLayer(objects[object].flags)==EYES_LAYER; }

// Tears along the lower lid in front of the iris. The mirror term of the
// shell itself stays as it is, a few hundredths of the sky.
vec3 eyeTear(vec3 p,vec3 d,vec3 n,Lids lids,float pitch) {
    vec3 m=n;
    float slack;
    if(!tearLine(vec2(lids.low,0.),lids.up,n,lids.place,d,pitch,m,slack))return vec3(0.);
    float co=-dot(m,d);
    if(co<=.02)return vec3(0.);
    float v=1.-co,fresnel=TEAR_MIRROR+(1.-TEAR_MIRROR)*v*sq(sq(v));
    vec3 seen=vec3(0.),r=reflect(d,m),sun=normalize(frame.lightCenter.xyz);
    Hit q;
    if(r.z>0. && !trace(p+n*.0001,r,60.,true,q))seen=fresnel*daylight(r);
    vec3 half_=normalize(sun-d);
    float nh=dot(m,half_),ci=dot(m,sun);
    if(nh>0. && ci>0. && !trace(p+n*.0001,sun,10000.,true,q)) {
        float a2=sq(.012)+slack,g=a2/(PI*sq(1.+(a2-1.)*nh*nh));
        float w=1.-dot(half_,sun);
        fresnel=TEAR_MIRROR+(1.-TEAR_MIRROR)*w*sq(sq(w));
        seen+=fresnel*g*.25/max(co,.1)*solarRadiance(p)*SUN_OMEGA;
    }
    return seen;
}

// The sun in the tears over the cornea. Its image is a twentieth of a
// millimetre wide, so a ray through the pixel meets it by rare chance and
// then flashes for one frame. Spread that light over the pixel instead. The
// mirror point does not depend on the jitter, and one ray from there tells
// for all pixels around it whether a lid or a lash is in the way.
vec3 eyeGlint(vec3 p,vec3 d,vec3 n,float ior,float radius,float pitch,inout vec3 known) {
    vec3 sun=normalize(frame.lightCenter.xyz);
    bool passed;
    float fresnel;
    vec3 r=sampleInterface(d,n,1./ior,-1.,passed,fresnel);
    vec3 chance=fresnel*solarDisc(p,r);
    if(chance.g>0. && known.g>.5*chance.g)known=max(vec3(0.),known-chance);
    float along=dot(r,sun),co=-dot(d,n);
    if(along<=0. || co<=.05)return vec3(0.);
    // Turning the normal turns the reflection twice as far in the plane of
    // incidence and less across it.
    vec2 wide=.72*pitch/radius*vec2(1./co,co);
    wide=sqrt(wide*wide+sq(.012));
    vec3 a=normalize(n-r*dot(n,r)),off=sun-r*along;
    vec2 delta=vec2(dot(off,a),dot(off,cross(r,a)))/wide;
    float bell=exp(-.5*dot(delta,delta))/(SKY_TAU*wide.x*wide.y);
    if(bell<.002)return vec3(0.);
    vec3 half_=normalize(sun-d),from=p+(half_-n)*radius+half_*.00015;
    Hit q;
    if(trace(from,sun,10000.,true,q))return vec3(0.);
    return fresnel*bell*SUN_OMEGA*solarRadiance(p);
}

// Light passes the clear shell and is dimmed by the thin edge of the white.
// Nothing gets through a lid, a lash or the skin.
bool thinWhite(Hit h,inout vec3 veil) {
    if(!isEye(h.objectID))return false;
    Vertex a=loadVertex(corner(h.tri,0));
    if(lidLining(a))return false;
    if(!isInterface(a))veil=min(veil,vec3(.62,.50,.40)*exp(-max(0.,h.t-.0006)/.0011));
    return true;
}

// The first surface behind the shell on the sight line of a pixel.
struct IrisPoint {
    Surface s;
    vec3 p, view, centre; // the point, the ray that finds it, the cornea's centre
    float radius, weight; // the cornea's radius, and what it lets back out
};

bool irisPoint(Hit h,vec3 d,float radius,out IrisPoint q) {
    vec3 o=frame.eye.xyz,centre=vec3(0.);
    float weight=1.,ior=1.;
    Vertex a=loadVertex(corner(h.tri,0));
    // Follow the sight line through the front and the rear of the shell.
    for(int k=0;isInterface(a);k++) {
        if(k==3)return false;
        Vertex b=loadVertex(corner(h.tri,1)),c=loadVertex(corner(h.tri,2));
        mat3 r=mat3(objects[h.objectID].current);
        vec3 ng=normalize(r*cross(b.p.xyz-a.p.xyz,c.p.xyz-a.p.xyz));
        bool entering=dot(ng,d)<0.;
        ng=entering?ng:-ng;
        vec3 n=normalize(r*(a.n.xyz*h.b.x+b.n.xyz*h.b.y+c.n.xyz*h.b.z));
        if(dot(n,ng)<0.)n=-n;
        if(dot(n,d)>-1.e-4)n=ng;
        if(k==0)centre=o+h.t*d-n*radius;
        float next=entering?a.tex.w:exteriorIOR(a),fresnel;
        bool passed;
        vec3 wi=sampleInterface(d,n,ior/next,1.,passed,fresnel);
        if(!passed || dot(ng,wi)>=0.)return false;
        weight*=(1.-fresnel)*sq(ior/next);
        o=nextInterface(o+h.t*d,ng,true);
        d=wi;
        ior=next;
        if(!traceFrom(o,d,0.,.03,false,h) || !isEye(h.objectID))return false;
        a=loadVertex(corner(h.tri,0));
    }
    bool entering;
    float roughness;
    Surface s=material(h,a,d,entering,roughness);
    q=IrisPoint(s,o+h.t*d+s.ng*.00003,d,centre,radius,weight);
    return true;
}

// The share of light from direction l, at a distance of range, that the point
// returns to the pixel. It is per unit of radiance and solid angle.
vec3 irisLight(IrisPoint o,vec3 l,float range) {
    // Where does the light that reaches the point enter the sphere?
    vec3 q=o.p-o.centre,wi=l,n=l;
    float reach=0.,bent=0.,radius=o.radius;
    for(int k=0;k<4;k++) {
        float along=dot(q,wi);
        reach=sqrt(max(0.,along*along-dot(q,q)+radius*radius))-along;
        n=normalize(q+wi*reach);
        bool passed;
        wi=-sampleInterface(-l,n,1./AQUEOUS,1.,passed,bent);
    }
    float ci=dot(n,l),cr=dot(n,wi);
    if(ci<=.02 || dot(o.s.ng,wi)<=0.)return vec3(0.);

    // Leave through the real shell, then look for the source. The white thins
    // out over the edge of the cornea. It glows there and keeps the rim of
    // the iris from turning black on the side of the light.
    Hit leave,front;
    vec3 veil=vec3(1.);
    float from=EPS;
    for(int k=0;;k++) {
        if(k==4 || !traceFrom(o.p,wi,from,.02,false,leave) || !thinWhite(leave,veil))
            return vec3(0.);
        if(isInterface(loadVertex(corner(leave.tri,0))))break;
        from=leave.t+.00002;
    }
    vec3 surface=o.p+wi*leave.t;
    if(traceFrom(surface+wi*2.e-6,wi,0.,.003,false,front) &&
       isInterface(loadVertex(corner(front.tri,0)))) {
        surface+=wi*(front.t+2.e-6);
        leave=front;
    }
    surface+=n*.00003;
    from=0.;
    for(int k=0;k<3 && traceFrom(surface,l,from,.003,false,front);k++) {
        if(!thinWhite(front,veil))return vec3(0.);
        from=front.t+.00002;
    }
    if(occluded(surface+l*from,l,range-from,leave))return vec3(0.);

    // Convergence of a parallel beam behind one spherical surface, along and
    // across the plane of incidence. Stop short of the focus.
    float power=(AQUEOUS*cr-ci)/(AQUEOUS*radius);
    float gather=ci/(cr*max(.22,(1.-reach*power)*(1.-reach*power/sq(cr))));
    float pdf;
    vec3 coat;
    vec3 f=evaluate(o.s,-o.view,wi,pdf,coat);
    return f*veil*(o.weight*(1.-bent)*gather);
}

// Both lamps of a room, each at one point of its face. The points of
// successive frames spread evenly over it.
vec3 irisLamps(IrisPoint o,vec3 from) {
    ivec2 pixel=ivec2(gl_GlobalInvocationID.xy);
    vec2 xi=vec2(skinHash(pixel,0x3c91u),skinHash(pixel,0x71e5u))*(1./4294967296.);
    xi+=vec2(.754877666,.569840291)*float(frame.mode.z&1023u);
    vec3 sum=vec3(0.);
    for(int k=0;k<2;k++) {
        vec3 centre=k==0?frame.lightCenter.xyz:frame.fillCenter.xyz;
        vec3 u=k==0?frame.lightU.xyz:frame.fillU.xyz,v=k==0?frame.lightV.xyz:frame.fillV.xyz;
        vec3 emission=k==0?frame.emission.rgb:frame.fillEmission.rgb;
        vec2 xy=2.*fract(xi+.5*float(k))-1.;
        vec3 l=centre+xy.x*u+xy.y*v-from;
        float r=length(l),facing=-dot(cross(u,v),l);
        if(luma(emission)<=0. || facing<=0.)continue;
        // Stop short of the lamp. The ray starts a few millimetres from here.
        sum+=irisLight(o,l/r,r-.02)*emission*(4.*facing/(r*r*r));
    }
    return sum;
}

// All direct light on the clear part of an eye. known is what the pixel's own
// ray found behind it and in its mirror. The sun is added to it. The light of
// lamps still varies from frame to frame, so soft joins the noisy signal.
vec3 eyeLight(Hit h,vec3 d,vec3 known,out vec3 soft) {
    soft=vec3(0.);
    if(!isEye(h.objectID))return known;
    vec3 at=frame.eye.xyz+h.t*d;
    Vertex f0=loadVertex(corner(h.tri,0)),f1=loadVertex(corner(h.tri,1));
    Vertex f2=loadVertex(corner(h.tri,2));
    // The curvature of the mesh here. No two people share one.
    vec3 e=f1.p.xyz-f0.p.xyz,g=f2.p.xyz-f0.p.xyz;
    float bend=dot(e,f1.n.xyz-f0.n.xyz)+dot(g,f2.n.xyz-f0.n.xyz);
    float radius=clamp((dot(e,e)+dot(g,g))/max(abs(bend),1.e-9),.0055,.0105);
    IrisPoint q;
    bool seen=irisPoint(h,d,radius,q);
    if(frame.daylight.w<=0.) {
        if(seen)soft=irisLamps(q,at);
        return known;
    }
    vec3 face=normalize(mat3(objects[h.objectID].current)*
                        (f0.n.xyz*h.b.x+f1.n.xyz*h.b.y+f2.n.xyz*h.b.z));
    if(dot(face,d)>0.)face=-face;
    float pitch=h.t*2.*length(frame.right.xyz)/float(frame.film.x);
    vec3 glint=eyeGlint(at,d,face,f0.tex.w,radius,pitch,known);
    known+=glint+eyeTear(at,d,face,lidsAt(h.objectID,at,face),pitch);
    if(seen)
        known+=irisLight(q,normalize(frame.lightCenter.xyz),10000.)*solarRadiance(at)*SUN_OMEGA;
    return known;
}
