const float EPS=.000025;
uvec4 rays;
#include "visibility.glsl"

// Exact delta connections for the moving image. Trace the transmitted ray
// and the two paths that reflect once, at the first or second interface where both directions exist.
// Use the same one-sided panels and outdoor sky as the sampled paths.
// The ordinary estimator remains intact in mean and signalNow.
vec3 connection(Hit h,vec3 o,vec3 d,int reflectAt,out uint terminal,out uint pigment) {
    int outer=h.objectID;
    pigment=0u;
    uvec4 media=uvec4(0u);
    int nesting=0;
    vec3 weight=vec3(1.);
    terminal=0u;
    int choices=0;
    bool used=reflectAt<0;
    for(int level=0;level<8 && level+1<int(frame.config.x);level++) {
        Vertex a=loadVertex(corner(h.tri,0)), b=loadVertex(corner(h.tri,1)), c=loadVertex(corner(h.tri,2));
        mat3 r=mat3(objects[h.objectID].current);
        vec3 ng=normalize(r*cross(b.p.xyz-a.p.xyz,c.p.xyz-a.p.xyz));
        bool entering=dot(ng,d)<0.;
        ng=entering?ng:-ng;
        vec3 n=normalize(r*(a.n.xyz*h.b.x+b.n.xyz*h.b.y+c.n.xyz*h.b.z));
        if(dot(n,ng)<0.)n=-n;
        if(dot(n,d)>-1.e-4)n=ng;
        if(isPond(a))n=pondNormal(h,a,b,c,n,ng,d);

        bool inside=!entering && nesting==0;
        if(nesting>0)weight*=exp(-loadVertex(media[nesting-1]).tint.xyz*h.t);
        else if(inside)weight*=exp(-a.tint.xyz*h.t);
        float fromIOR=nesting>0?loadVertex(media[nesting-1]).tex.w:(inside?a.tex.w:exteriorIOR(a));
        float toIOR=entering?a.tex.w:(nesting>1?loadVertex(media[nesting-2]).tex.w:exteriorIOR(a));
        float eta=fromIOR/toIOR;
        bool transmit;
        float fresnel;
        // -1 selects the reflection even at zero Fresnel. 1 selects
        // transmission whenever possible. A zero-weight branch stops here.
        vec3 wi=sampleInterface(d,n,eta,reflectAt==choices?-1.:1.,transmit,fresnel);
        // Total internal reflection has no alternative. Do not consume
        // an optional split for it or add an identical path twice.
        if(fresnel>=1.) {
            wi=reflect(d,n);
            transmit=false;
        } else {
            if(!transmit)used=true;
            choices++;
        }
        if((dot(ng,wi)<0.)!=transmit)break;
        weight*=transmit?(1.-fresnel)*eta*eta:fresnel;
        if(max(max(weight.r,weight.g),weight.b)<=0.)break;
        if(transmit) {
            if(entering) {
                if(nesting==4)break;
                media[nesting++]=corner(h.tri,0);
            } else if(nesting>0)nesting--;
        }
        o=nextInterface(o+h.t*d,ng,transmit);
        d=wi;
        if(!traceFrom(o,d,0.,10000.,false,h)) {
#ifdef OPEN_SKY
            // The measured tear film is integrated over the sky and solar
            // disc by eyeLight(). Leave the sharp refracted path intact.
            if(level==0 && reflectAt==0 && a.tex.y>0. &&
               materialLayer(objects[outer].flags)==EYES_LAYER)return vec3(0.);
            if(used && frame.daylight.w>0.)return weight*(daylight(d)+solarDisc(o,d));
#endif
            break;
        }
        Vertex target=loadVertex(corner(h.tri,0));
        if(!isInterface(target)) {
            terminal=uint(h.objectID+1);
            // A clear shell and its coloured substrate can be one part.
            // Keep the substrate's fine pigment out of the lighting filter.
            if(reflectAt<0 && h.objectID==outer && target.tex.w==0. &&
               (target.tex.z==-1. || target.tex.z>=float(omittedWords)) && target.tint.w==0.) {
                Vertex v=loadVertex(corner(h.tri,1)),w=loadVertex(corner(h.tri,2));
                vec4 uv=target.tex;
                uv.xy=uv.xy*h.b.x+v.tex.xy*h.b.y+w.tex.xy*h.b.z;
                vec3 colour=target.tint.rgb*h.b.x+v.tint.rgb*h.b.y+w.tint.rgb*h.b.z;
                if(uv.z>=0.)colour*=samplePlane(footprint(uv),0u,true).rgb;
                pigment=packUnorm4x8(vec4(max(colour,vec3(.008)),1.));
            }
            vec3 radiance;
            if(used && target.tint.w>.5 && panelHit(target.tint.w,d,radiance))
                return weight*radiance;
            break;
        }
    }
    return vec3(0.);
}

// Same-part pigment is a distinct, exactly representable history band.
// Object keys are positive integers and a miss is zero.
const float SUBSTRATE=.5;
float bandKey(uvec2 met) { return met.y==0u?float(met.x):SUBSTRATE; }
vec3 through(Hit h,vec3 d,out float key,out uint pigment) {
    key=0.;
    pigment=0u;
    vec3 known=vec3(0.);
    for(int side=-1;side<2;side++) {
        uvec2 met;
        known+=connection(h,frame.eye.xyz,d,side,met.x,met.y);
        if(side<0){key=bandKey(met);pigment=met.y;}
    }
    return known;
}
