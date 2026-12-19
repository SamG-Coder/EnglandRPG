// Shared material evaluation for transport and unresolved coverage.
const float PI=3.14159265359;
float sq(float x){return x*x;}
struct Surface {vec3 n; vec3 m; vec3 ng; vec3 rho; float spec; float alpha; float transmit;};
// Lift a smooth reflection that would start under the triangle. In the
// section spanned by n and ng, wo has coordinates (tangent, height).
// The outgoing ray keeps its length in that section. Set its height to
// the clearance and bisect the two directions to obtain the new half
// vector. The out-of-section components cancel. Keep diffuse n unchanged.
vec3 reflectionNormal(vec3 n,vec3 ng,vec3 wo) {
    float height=dot(ng,wo);
    float clearance=min(.01,.9*height);
    if(dot(ng,reflect(-wo,n))>=clearance)return n;
    vec3 axis=n-ng*dot(ng,n);
    if(dot(axis,axis)<1.e-14 || height<=0.)return ng;
    axis=normalize(axis);
    float tangent=dot(axis,wo);
    float spare=(height-clearance)*(height+clearance);
    float reach=sqrt(tangent*tangent+spare);
    // Avoid cancellation when the eye lies on the opposite side.
    float along=tangent<0.?spare/(reach-tangent):tangent+reach;
    return normalize((height+clearance)*ng+along*axis);
}
float smithG1(float cosV,float a){
    return (2.*cosV)/(cosV+sqrt(a*a+(1.-a*a)*cosV*cosV));
}
// Returns f * abs(cos_i) and the density of the complete proposal.
// Glossy is a weighted white single-scattering lobe, not a dielectric stack.
vec3 evaluate(Surface s,vec3 wo,vec3 wi,out float pdf,out float glossyTerm) {
    float cosine=dot(s.n,wi),side=dot(s.ng,wi);
    bool diffuse=cosine*side>0.;
    float matte=(1.-s.spec)*(cosine<0.?s.transmit:1.-s.transmit)*abs(cosine)/PI;
    vec3 f=diffuse?s.rho*matte:vec3(0.);
    // Count any component that can propose the direction even if only
    // the other contributes there after the geometric side test.
    pdf=matte;
    glossyTerm=0.;
    float ci=dot(s.m,wi),co=dot(s.m,wo);
    if(s.spec>0. && ci>0. && co>0.){
        float nh=clamp(dot(s.m,normalize(wi+wo)),0.,1.);
        float D=sq(s.alpha)/(PI*sq(1.+(sq(s.alpha)-1.)*sq(nh)));
        float go=smithG1(co,s.alpha),gi=smithG1(ci,s.alpha);
        float p=s.spec*D*go/(4.*co);
        pdf+=p;
        // Height-correlated Smith G2 / G1(wo). Keep the original VNDF proposal.
        if(side>0.)glossyTerm=p*gi/max(gi+go-gi*go,1.e-15);
        f+=vec3(glossyTerm);
    }
    if(!diffuse && glossyTerm==0.)pdf=0.;
    return f;
}

Surface material(Hit h,Vertex a,vec3 d,out bool entering,out float roughness) {
    Vertex b=verts[corner(h.tri,1)], c=verts[corner(h.tri,2)];
    mat3 rotation=mat3(objects[h.objectID].current);
    vec3 ng=normalize(rotation*cross(b.p.xyz-a.p.xyz,c.p.xyz-a.p.xyz));
    entering=dot(ng,d)<0.;
    ng=entering?ng:-ng;
    vec3 n=normalize(rotation*(a.n.xyz*h.b.x+b.n.xyz*h.b.y+c.n.xyz*h.b.z));
    bool reversed=dot(n,ng)<0.;
    if(reversed)n=-n;
    bool sheet=a.tex.z>=0. && a.tex.w>0.;
    if(!sheet && dot(n,d)>-1.e-4)n=ng;
    vec4 tint=a.tint*h.b.x+b.tint*h.b.y+c.tint*h.b.z;
    vec3 rho=tint.xyz;
    roughness=dot(h.b,vec3(a.p.w,b.p.w,c.p.w));
    if(a.tex.z>=0.){
        vec4 uv=a.tex;
        uv.xy=h.b.x*a.tex.xy+h.b.y*b.tex.xy+h.b.z*c.tex.xy;
        Footprint fp=footprint(uv);
        rho=min(vec3(1.),rho*samplePlane(fp,0u,true).rgb);
        roughness*=samplePlane(fp,2u,false).g;
        vec3 tn=samplePlane(fp,1u,false).rgb*2.-1.;
        // A thin sheet has the same physical slopes seen from either side.
        // Both UV axes stay fixed when the oriented base normal changes sign.
        if(reversed && a.tex.w>0.)tn.xy=-tn.xy;
        vec2 st1=b.tex.xy-a.tex.xy, st2=c.tex.xy-a.tex.xy;
        vec3 e1=rotation*(b.p.xyz-a.p.xyz),e2=rotation*(c.p.xyz-a.p.xyz);
        float det=st1.x*st2.y-st1.y*st2.x;
        vec3 du=(st2.y*e1-st1.y*e2)*sign(det);
        vec3 dv=(st1.x*e2-st2.x*e1)*sign(det);
        vec3 t=du-n*dot(n,du);
        if(abs(det)>1e-12 && dot(t,t)>1e-20){
            t=normalize(t);
            vec3 bt=cross(n,t);
            vec3 bumped=normalize(t*tn.x+bt*sign(dot(bt,dv))*tn.y+n*tn.z);
            if(dot(bumped,ng)>.15 && (sheet || dot(bumped,d)<-.01))n=bumped;
        }
    }
    if(sheet) {
        // Keep a mapped blade facing the viewer continuously through grazing
        // incidence. Snapping to the face normal can flip the lit hemisphere.
        float h=max(dot(ng,-d),1.e-8);
        float lift=max(0.,(min(.01,.95*h)-dot(n,-d))/h);
        n=normalize(n+ng*lift);
    }
    float spec=a.n.w*h.b.x+b.n.w*h.b.y+c.n.w*h.b.z;
    vec3 m=spec>0. && a.tex.z!=-2.?reflectionNormal(n,ng,-d):n;
    return Surface(n,m,ng,rho,spec,max(.01,sq(roughness)),a.tex.w);
}

mat3 basis(vec3 n) {
    vec3 x=normalize(cross(abs(n.z)<.99?vec3(0,0,1):vec3(0,1,0),n));
    return mat3(x,cross(n,x),n);
}
// Isotropic GGX visible normal sampling in the local normal frame.
vec3 visibleNormal(vec3 wo,float a,vec2 xi){
    vec3 v=normalize(vec3(wo.xy*a,wo.z));
    float len2=dot(v.xy,v.xy);
    vec3 t=len2>0.?vec3(-v.y,v.x,0)/sqrt(len2):vec3(1,0,0);
    vec2 p=sqrt(xi.x)*vec2(cos(2.*PI*xi.y),sin(2.*PI*xi.y));
    p.y=mix(sqrt(max(0.,1.-p.x*p.x)),p.y,.5*(1.+v.z));
    vec3 m=t*p.x+cross(v,t)*p.y+v*sqrt(max(0.,1.-dot(p,p)));
    return normalize(vec3(a*m.xy,max(0.,m.z)));
}
