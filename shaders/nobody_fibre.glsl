// Chiang's four fibre lobes as used by src/kil/kil.wgsl. We have actual
// triangles and ray hits, so sample the scene lights directly and
// apply the longitudinal model without its point-light angular broadening.
const float FIBRE_ETA=1.55;
float fibreFresnel(float c) {
    float g=sqrt(1.-(1.-c*c)/(FIBRE_ETA*FIBRE_ETA));
    float a=(FIBRE_ETA*c-g)/(FIBRE_ETA*c+g), b=(c-FIBRE_ETA*g)/(c+FIBRE_ETA*g);
    return .5*(a*a+b*b);
}
float fibreLogistic(float x,float width) {
    x=abs(x-2.*PI*round(x/(2.*PI)));
    float e=exp(-x/width), p=1./(1.+exp(-PI/width));
    return e/(width*(1.+e)*(1.+e)*(2.*p-1.));
}
float fibreLnI0(float x) {
    if (x>12.) return x-.5*log(2.*PI*x)+1./(8.*x)+1./(16.*x*x);
    float t=1., sum=1., q=.25*x*x;
    for (int i=1; i<16; ++i) {
        t*=q/float(i*i);
        sum+=t;
    }
    return log(sum);
}
float fibreM(float si,float ci,float so,float co,float v) {
    float e=fibreLnI0(ci*co/v)-si*so/v;
    if (v<=.1) return exp(e-1./v+.6931+log(.5/v));
    return exp(e)/(v*(exp(1./v)-exp(-1./v)));
}
vec4 fibreLongitudinal(float si,float ci,float so,float co,float grey) {
    const vec3 A=.0436*vec3(2.,-1.,-4.);
    const float bm=.18;
    const float sd=.726*bm+.812*bm*bm+3.7*pow(bm,20.);
    const float v=sd*sd;
    vec3 s=so*cos(A)-co*sin(A), c=abs(co*cos(A)+so*sin(A));
    return vec4(fibreM(si,ci,s.x,c.x,v),fibreM(si,ci,s.y,c.y,.25*v),
                fibreM(si,ci,s.z,c.z,4.*v),fibreM(si,ci,so,co,4.*v+.6*grey));
}

// Reflectance integrated by native/hair/colour.cpp PigmentTable for
// grey=0 and grey=1. Undo only this part of the vertex colour. The original
// root, tip, white beard and tuft variation remains in the gain.
float fibreAlbum(float sa,float grey) {
    const float lut[32]=float[32](
        1.,.92398417,.73239553,.50254893,.30071604,.15755036,.07244302,.02926123,
        .01039687,.00325852,.00091006,.00023306,.00004719,.00001078,.00001078,.00001078,
        1.,.92394853,.73238963,.50255340,.30069974,.15755625,.07243999,.02925687,
        .01039905,.00325878,.00090669,.00023454,.00005174,.00001319,.00001002,.00001002);
    float z=15.*sqrt(clamp(sa/8.,0.,1.));
    int j=min(14,int(z)), base=j+int(grey)*16;
    return mix(lut[base],lut[base+1],z-float(j));
}

struct Fibre {
    vec3 sigmaA, gain;
    float grey, width;
    bool beard;
};
Fibre fibreInit(Surface s) {
    // UV carries the two original pigments after boyTonu(). X below
    // zero marks a grey fibre, with (-1,0) reserved for peach fuzz and
    // values at or below -2 for the glinting white beard (akS).
    vec2 p=s.film.xy;
    bool fuzz=abs(p.x+1.)<1e-5 && abs(p.y)<1e-6;
    float grey=p.x<0. && !fuzz ? 1. : 0.;
    bool beard=p.x<=-2.;
    if (grey>0.) p.x=(beard?-2.:-1.)-p.x;
    vec3 sigmaA=fuzz ? vec3(.01,.015,.025) :
        p.x*vec3(.419,.697,1.37)+max(p.y,0.)*vec3(.187,.4,1.05)+max(-p.y,0.)*vec3(1.,1.04,1.12);
    vec3 album=vec3(fibreAlbum(sigmaA.x,grey),fibreAlbum(sigmaA.y,grey),fibreAlbum(sigmaA.z,grey));
    float b=mix(.3,.55,grey);
    float width=.6267*(.265*b+1.194*b*b+5.372*pow(b,22.));
    // hairReflectance explicitly removed the scale reflection from the
    // integrated colour. Restore it to both hemispherical estimates before
    // computing gains for the complete response (R, TT, TRT, remainder).
    // In dark melanin the transmitted blue component alone tends to zero.
    vec3 gain=mix(s.rho,vec3(1.),s.spec)/mix(album,vec3(1.),s.spec);
    return Fibre(sigmaA,gain,grey,sqrt(width*width+.0091),beard);
}

vec3 fibreBSDF(Fibre f,vec3 T,vec3 L,vec3 V) {
    float si=clamp(dot(T,L),-.999,.999), so=clamp(dot(T,V),-.999,.999);
    float ci=sqrt(1.-si*si), co=sqrt(1.-so*so);
    vec3 Vd=(V-so*T)/co, Ld=(L-si*T)/ci;
    float phi=atan(dot(Ld,cross(T,Vd)),dot(Ld,Vd));
    vec4 M=fibreLongitudinal(si,ci,so,co,f.grey);
    float et=sqrt(FIBRE_ETA*FIBRE_ETA-so*so)/co;
    float ct=sqrt(1.-so*so/(FIBRE_ETA*FIBRE_ETA));
    vec3 sum=vec3(0.);
    // NpOrt across the projected width, using the original seven-point cap.
    for(int i=0;i<7;++i) {
        float h=(float(i)-3.)/3.5;
        float sg=h/et, gt=asin(sg), go=asin(h);
        vec3 tr=exp(f.sigmaA*(-2.*sqrt(1.-sg*sg)/ct));
        float F=fibreFresnel(co*sqrt(1.-h*h));
        vec3 a1=(1.-F)*(1.-F)*tr;
        vec3 a2=a1*tr*F;
        vec3 a3=a2*F*tr/max(1.-F*tr,vec3(1e-4));
        float oz=.42*f.grey*(1.-smoothstep(.5,.9,abs(h)));
        sum+=M.x*F*fibreLogistic(phi+2.*go,f.width)
            +M.y*(1.-oz)*a1*fibreLogistic(phi-(2.*gt-2.*go+PI),f.width)
            +M.z*a2*fibreLogistic(phi-(4.*gt-2.*go+2.*PI),f.width)
            +M.w*(a3+oz*a1)/(2.*PI);
    }
    vec3 intensity=sum/7.;
    if(f.beard) {
        float glint=(dot(T,normalize(L+V))+.04)/.16;
        intensity+=.09*exp(-glint*glint);
    }
    return f.gain*intensity;
}
