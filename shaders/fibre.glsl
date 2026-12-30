// Light scattered by one hair, averaged over its visible width. A strand is
// usually narrower than a pixel. Its answer therefore depends on the
// direction of the shaft and not on the facet that a ray happened to meet.
//
// White reflection from the tilted scales, light passing through the shaft
// and the coloured return from its far wall follow Marschner et al. 2003.
// The azimuthal terms use the closed fits of Karis 2016. The broad share
// stands for light scattered on between neighbouring strands.
mat3 basis(vec3 n);
const float SCALE_TILT=.045;    // radians, towards the root
const float FIBRE_THROUGH=.28;  // broad light leaving by the far side
const float FIBRE_BODY=.95;     // keeps the authored colour at front light
const float FIBRE_SHEEN=.35;    // worn, dusty scales reflect less than clean ones
const float FIBRE_GLOW=.25;     // light of a lamp passing straight through
#include "nobody_fibre.glsl"

float fibreRidge(float x,float width) {
    return exp(-.5*sq(x/width))/(2.5066283*width);
}

// Projected cosine of a matte round shaft, averaged over its width. This is
// ((pi-phi) cos(phi)+sin(phi))/4 for light on the near side plus the same
// from behind, within one per cent.
float fibreWrap(float turn,float through) {
    return .25+.3927*turn*(1.-2.*through)+.1427*turn*turn;
}

// Two edges of every tube facet run around one ring. The third vertex shares
// its radial normal with the end of the lengthwise edge, which always points
// from root to tip. This holds for each fitting without another stream.
bool fibreEven(Vertex a,Vertex b,Vertex c) {
    return dot(a.n.xyz,c.n.xyz)>=dot(b.n.xyz,c.n.xyz);
}
vec3 fibreAxis(Vertex a,Vertex b,Vertex c,bool even,mat3 turn,vec3 facet) {
    vec3 axis=turn*(c.p.xyz-(even?a.p.xyz:b.p.xyz));
    float d2=dot(axis,axis);
    return d2>1.e-16?axis*inversesqrt(d2):
        normalize(cross(facet,abs(facet.z)<.9?vec3(0,0,1):vec3(1,0,0)));
}
// The normal of the shaft that faces the eye. Unlike the three facets it is
// steady across a strand and between neighbours in one lock.
vec3 fibreFacing(vec3 axis,vec3 d,vec3 facet) {
    vec3 n=axis*dot(d,axis)-d;
    float d2=dot(n,n);
    return d2>1.e-6?n*inversesqrt(d2):normalize(facet-axis*dot(facet,axis));
}
// Turn the facet that a ray met into the shaft it belongs to. The result is
// Surface.axis. It runs from root to tip, is as long as the radius of the
// strand and stays zero on everything that is not hair.
vec3 fibreShape(Vertex a,Vertex b,Vertex c,mat3 turn,vec3 radial,vec3 d,float range,
                inout vec3 n,inout vec3 m,inout vec3 ng,inout vec3 rho,
                inout float through,inout float relief) {
    bool even=fibreEven(a,b,c);
    vec3 axis=fibreAxis(a,b,c,even,turn,ng);
    float radius=max(1.e-7,.57735*distance(a.p.xyz,even?b.p.xyz:c.p.xyz));
    m=ng;
    n=ng=fibreFacing(axis,d,ng);
    rho=min(rho*FIBRE_BODY,vec3(.90));
    through=FIBRE_THROUGH;
    // Close up a strand spans several pixels and must look round. A range of
    // zero stands for a ray that only needs the mean.
    float pitch=range*2.*length(frame.right.xyz)/float(frame.film.x);
    relief=mix(1.,1.27324*max(0.,dot(radial,n)),range>0.?smoothstep(1.2,3.,2.*radius/pitch):0.);
    return axis*radius;
}
bool isFibre(Surface s) {return dot(s.axis,s.axis)>0.;}

// Returns f * cos_i and the density of fibreSample(). The narrow forward
// lobe only connects to lamps. Scattered paths carry its energy in the broad
// share, because one sample a pixel cannot follow it through a whole lock.
vec3 fibreResponse(Surface s,vec3 wo,vec3 wi,bool lamp,out float pdf,out vec3 glossyTerm) {
    vec3 axis=normalize(s.axis);
    float si=dot(axis,wi),so=dot(axis,wo);
    float ci=sqrt(max(1.e-6,1.-si*si)),co=sqrt(max(1.e-6,1.-so*so));
    float turn=clamp((dot(wo,wi)-si*so)/(ci*co),-1.,1.);
    float halfTurn=sqrt(.5+.5*turn);
    float lean=max(.25,sqrt(.5+.5*(ci*co+si*so)));
    pdf=ci*fibreWrap(turn,s.transmit)/PI;
    if(s.film.w<0.) {
        // Match the native portrait renderer's four directional lobes.
        // The broad component from nearby skin is traced in this scene.
        Fibre strand=fibreInit(s);
        glossyTerm=fibreBSDF(strand,axis,wi,wo)*s.metalShare;
        return glossyTerm;
    }
    float x=si+so,width=max(.04,s.alpha);
    float v=1.-sqrt(clamp(.5+.5*dot(wo,wi),0.,1.));
    // The rough scales soften the mirror-like rise towards grazing light.
    float fresnel=FIBRE_SHEEN*s.spec*(1.+9.*v*sq(sq(v)));
    vec3 tint=pow(s.rho,vec3(.8/lean));
    float white=fibreRidge(x+2.*SCALE_TILT*halfTurn*co,width)*.25*halfTurn*fresnel;
    vec3 inner=vec3(fibreRidge(x-4.*SCALE_TILT,2.*width)*.065*exp(17.*turn-16.78));
    // The broad share of pale hair already returns most of this energy.
    if(lamp)inner+=fibreRidge(x-SCALE_TILT,width)*FIBRE_GLOW*exp(-3.65*turn-3.98)*(1.-s.rho*s.rho);
    glossyTerm=vec3(white)+inner*tint;
    glossyTerm*=ci*s.metalShare/lean;
    return s.rho*(1.-s.spec)*pdf*s.metalShare+glossyTerm;
}

// Choose a point across the width, then scatter from the shaft's surface
// there. Averaged over the width this has the density above.
vec3 fibreSample(Surface s,vec2 u,float pick) {
    bool through=pick<s.transmit;
    pick=through?pick/s.transmit:(pick-s.transmit)/(1.-s.transmit);
    float h=2.*pick-1.;
    vec3 n=s.n*sqrt(max(0.,1.-h*h))+cross(normalize(s.axis),s.n)*h;
    float z=sqrt(1.-u.x)*(through?-1.:1.);
    return basis(n)*vec3(sqrt(u.x)*cos(2.*PI*u.y),sqrt(u.x)*sin(2.*PI*u.y),z);
}

// Light from behind has already crossed this strand in fibreResponse(). Start
// its ray beyond the far wall. Every other strand still casts its shadow.
float fibreSkip(Surface s,vec3 wi) {
    float r2=dot(s.axis,s.axis);
    if(r2<=0. || dot(s.m,wi)>0.)return 0.;
    return 1.8*sqrt(r2)/max(.2,sqrt(max(0.,1.-sq(dot(s.axis,wi))/r2)));
}
// Where a scattered path goes on. On the near side it needs the same small
// margin as at any surface, or rounding lets it meet its own strand again.
vec3 fibreLaunch(Surface s,vec3 p,vec3 wi,float margin) {
    float skip=fibreSkip(s,wi);
    return skip>0.?p+wi*skip:p+s.m*margin;
}
