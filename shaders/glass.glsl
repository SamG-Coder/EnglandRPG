const float EPS=.000025;
uvec4 rays;
#include "visibility.glsl"

// Exact delta connections for the moving image. Trace the transmitted ray
// and the two paths that reflect once, at the first or second interface where both directions exist.
// Only paths terminating on the one-sided source within the original depth
// limit contribute. Ignore all other emission here. The ordinary sampled
// estimator remains intact in mean and signalNow.
vec3 connection(Hit h,vec3 o,vec3 d,int reflectAt,out uint terminal) {
    uvec4 media=uvec4(0u);
    int nesting=0;
    vec3 weight=vec3(1.);
    terminal=0u;
    int choices=0;
    bool used=reflectAt<0;
    for(int level=0;level<8 && level+1<int(frame.config.x);level++) {
        Vertex a=verts[corner(h.tri,0)], b=verts[corner(h.tri,1)], c=verts[corner(h.tri,2)];
        mat3 r=mat3(objects[h.objectID].current);
        vec3 ng=normalize(r*cross(b.p.xyz-a.p.xyz,c.p.xyz-a.p.xyz));
        bool entering=dot(ng,d)<0.;
        ng=entering?ng:-ng;
        vec3 n=normalize(r*(a.n.xyz*h.b.x+b.n.xyz*h.b.y+c.n.xyz*h.b.z));
        if(dot(n,ng)<0.)n=-n;
        if(dot(n,d)>-1.e-4)n=ng;
        if(isPond(a))n=pondNormal(h,a,b,c,n,ng,d);

        bool inside=!entering && nesting==0;
        if(nesting>0)weight*=exp(-verts[media[nesting-1]].tint.xyz*h.t);
        else if(inside)weight*=exp(-a.tint.xyz*h.t);
        float fromIOR=nesting>0?verts[media[nesting-1]].tex.w:(inside?a.tex.w:1.);
        float toIOR=entering?a.tex.w:(nesting>1?verts[media[nesting-2]].tex.w:1.);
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
            if(used)return weight*(daylight(d)+solarDisc(o,d));
#endif
            break;
        }
        Vertex target=verts[corner(h.tri,0)];
        if(!isInterface(target)) {
            terminal=uint(h.objectID+1);
            if(target.tint.w>.5 && used &&
               dot(d,cross(frame.lightU.xyz,frame.lightV.xyz))<0.)
                return weight*frame.emission.rgb;
            break;
        }
    }
    return vec3(0.);
}

vec3 through(Hit h,vec3 d,out uint key) {
    key=0u;
    vec3 known=vec3(0.);
    for(int side=-1;side<2;side++) {
        uint target;
        known+=connection(h,frame.eye.xyz,d,side,target);
        if(side<0)key=target;
    }
    return known;
}
