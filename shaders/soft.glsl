// The opening of a lens, worked out from the finished picture and from how far
// everything in it is. It comes after the network that clears up the light,
// which needs sharp guides. Before the includer comes softTap(), the colour of
// a pixel for the screen.
//
// What is nearer than the sharp plane spreads over what is behind it, and what
// is behind never spreads over what is sharp before it. A pixel in which hair
// and background are mixed counts as hair.
const uint SOFT_TAPS=48u;

bool lensOpen() { return frame.lens.y>0. && frame.lens.w==0. && frame.mode.w==0u; }

// Metres to what this pixel of the screen shows.
float softFar(ivec2 q,ivec2 size) {
    vec2 pixel=(vec2(q)+.5)*vec2(frame.film.xy)/vec2(size)-frame.jitter.xy;
    ivec2 at=clamp(ivec2(floor(pixel+.5)),ivec2(0),ivec2(frame.film.xy)-1);
    uint i=indexOf(uvec2(at));
    return hitInfo[i].z==0u?1.e4:guide[i].w;
}
// Radius of the disc into which a point is drawn out, in pixels. Very little
// of it is not seen, so a face stays clean from its nose to its ears.
float softDisc(float far,ivec2 size) {
    float scale=.5*float(size.x)/length(frame.right.xyz);
    float most=.024*float(size.y);
    float disc=frame.lens.y*scale*abs(1./frame.lens.z-1./max(far,.05));
    float sharp=.0011*float(size.y);
    return min(max(0.,disc-sharp),most);
}
// Bright points keep their light when they are drawn out.
vec3 softLight(vec3 srgb) { vec3 c=pow(max(srgb,0.),vec3(2.2)); return c/(1.06-min(c,vec3(1.))); }
vec3 softScreen(vec3 light) { return pow(max(1.06*light/(1.+light),0.),vec3(1./2.2)); }

vec3 soften(ivec2 p,ivec2 size) {
    vec3 own=softTap(p);
    float reach=.024*float(size.y);
    // The sharpest of its neighbours says how sharp it is.
    float far=softFar(p,size), disc=softDisc(far,size);
    int step_=max(1,size.x/int(frame.film.x));
    for(int k=0;k<8;k++) {
        const ivec2 round_[8]=ivec2[8](ivec2(1,0),ivec2(-1,0),ivec2(0,1),ivec2(0,-1),
                                       ivec2(1,1),ivec2(-1,1),ivec2(1,-1),ivec2(-1,-1));
        float other=softFar(p+step_*round_[k],size), theirs=softDisc(other,size);
        if(theirs<disc) { disc=theirs; far=other; }
    }
    // Something before the sharp plane may spread as far as here.
    float before=0.;
    for(int k=0;k<12;k++) {
        float a=2.39996*float(k);
        ivec2 q=p+ivec2(reach*sqrt((float(k)+.5)/12.)*vec2(cos(a),sin(a)));
        float there=softFar(q,size);
        if(there<frame.lens.z && there<far-.15)before=max(before,softDisc(there,size));
    }
    float radius=max(disc,before);
    if(radius<.8)return own;
    float turn=6.2831853*fract(52.9829189*fract(dot(vec2(p),vec2(.06711056,.00583715))));
    vec3 back=softLight(own), front=vec3(0.);
    float backs=1., fronts=0.;
    float cell=radius*radius/float(SOFT_TAPS);
    backs=max(1.,1./max(disc*disc,1.)*cell);
    back*=backs;
    for(uint k=0u;k<SOFT_TAPS;k++) {
        float r=radius*sqrt((float(k)+.5)/float(SOFT_TAPS)), a=turn+2.39996*float(k);
        ivec2 q=clamp(p+ivec2(round(r*vec2(cos(a),sin(a)))),ivec2(0),size-1);
        float there=softFar(q,size), theirs=softDisc(there,size);
        vec3 light=softLight(softTap(q));
        if(there<frame.lens.z && there<far-.15) {
            float w=smoothstep(r-1.5,r+1.5,theirs)*cell/max(theirs*theirs,1.);
            front+=w*light;
            fronts+=w;
        } else {
            // Something sharp before it does not run into what is behind.
            float mine=there<far-.08?theirs:disc;
            float w=smoothstep(r-1.5,r+1.5,mine);
            back+=w*light;
            backs+=w;
        }
    }
    vec3 light=back/backs;
    if(fronts>0.)light=mix(light,front/fronts,min(1.,1.25*fronts));
    return softScreen(light);
}
