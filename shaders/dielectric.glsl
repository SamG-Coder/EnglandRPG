// Ideal interfaces. The probability of the chosen delta event cancels its
// Fresnel weight. Camera transport still needs (eta_i / eta_t)^2 for transmission.
// The input normal points into the incident medium, including on an exit.
vec3 sampleInterface(vec3 d,vec3 n,float eta,float xi,out bool refracted,out float F) {
    float ci=clamp(-dot(d,n),0.,1.);
    float st2=eta*eta*max(0.,1.-ci*ci);
    refracted=false;
    F=1.;
    if(st2>=1.)return reflect(d,n);
    float ct=sqrt(max(0.,1.-st2));
    float rs=(eta*ci-ct)/max(eta*ci+ct,1.e-10);
    float rp=(ci-eta*ct)/max(ci+eta*ct,1.e-10);
    F=0.5*(rs*rs+rp*rp);
    if(xi<F)return reflect(d,n);
    refracted=true;
    return normalize(eta*d+(eta*ci-ct)*n);
}
vec3 scatterInterface(vec3 d,vec3 n,float eta,float xi,out bool refracted) {
    float fresnel;
    return sampleInterface(d,n,eta,xi,refracted,fresnel);
}

// Interfaces can be much closer together than the regular scene epsilon
// near a corner. Offset once on the selected geometric side. Use a zero
// ray lower bound for this already-offset segment, including its probes.
vec3 nextInterface(vec3 p,vec3 ng,bool transmitted) {
    vec3 size=abs(p);
    float reach=max(max(size.x,size.y),max(size.z,1.));
    float offset=reach*9.5367431640625e-7;
    return p+ng*(transmitted?-offset:offset);
}
