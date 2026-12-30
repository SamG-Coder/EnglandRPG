// The opening of a lens, worked out from the finished picture and from how far
// everything in it is. It comes after the network that clears up the light,
// which needs sharp guides. First a small picture is made of the light and of
// how far each point is drawn out (soft_field.glsl), and then each pixel of
// the screen gathers what reaches it from there.
//
// What is nearer than the sharp plane spreads over what is behind it, and what
// is behind never spreads over what is sharp before it. A pixel in which hair
// and background are mixed counts as hair.
const uint SOFT_TAPS=40u;

bool lensOpen() { return frame.lens.y>0. && frame.lens.w==0. && frame.mode.w==0u; }

ivec2 softCell(vec2 p,ivec2 size) {
    return clamp(ivec2(p*vec2(frame.film.xy)/vec2(size)),ivec2(0),ivec2(frame.film.xy)-1);
}
// Radius of the disc into which a point is drawn out, in pixels, less than
// nothing before the sharp plane. Very little of it is not seen, so a face
// stays clean from its nose to its ears.
float softDisc(float far,ivec2 size) {
    float scale=.5*float(size.x)/length(frame.right.xyz);
    float disc=frame.lens.y*scale*(1./frame.lens.z-1./max(far,.05));
    float sharp=.0011*float(size.y), most=.024*float(size.y);
    return sign(disc)*min(max(0.,abs(disc)-sharp),most);
}
// Bright points keep their light when they are drawn out.
vec3 softLight(vec3 srgb) { vec3 c=pow(max(srgb,0.),vec3(2.2)); return c/(1.06-min(c,vec3(1.))); }
vec3 softScreen(vec3 light) { return pow(max(1.06*light/(1.+light),0.),vec3(1./2.2)); }

#ifndef SOFT_FIELD
// The small picture lies where a replay counts the rays of each pixel. Nothing
// else needs that place once the picture is on its way to the screen.
vec4 softCellAt(ivec2 cell) { return uintBitsToFloat(counts[indexOf(uvec2(cell))]); }
vec4 softAt(vec2 p,ivec2 size) { return softCellAt(softCell(p,size)); }

vec3 soften(ivec2 p,ivec2 size,vec3 own) {
    vec2 here=vec2(p)+.5;
    // The sharpest of its neighbours says how sharp it is.
    ivec2 cell=softCell(here,size);
    float disc=1.e4;
    for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++) {
        ivec2 q=clamp(cell+ivec2(x,y),ivec2(0),ivec2(frame.film.xy)-1);
        float theirs=softCellAt(q).w;
        if(abs(theirs)<abs(disc))disc=theirs;
    }
    // Something before the sharp plane may spread as far as here.
    float reach=.024*float(size.y), before=0.;
    for(int k=0;k<12;k++) {
        float r=reach*sqrt((float(k)+.5)/12.), a=2.39996*float(k);
        float theirs=softAt(here+r*vec2(cos(a),sin(a)),size).w;
        if(theirs<min(disc-1.,0.) && -theirs>r-reach*.3)before=max(before,-theirs);
    }
    float radius=max(abs(disc),before);
    if(radius<.8)return own;
    float turn=6.2831853*fract(52.9829189*fract(dot(vec2(p),vec2(.06711056,.00583715))));
    float cell_=radius*radius/float(SOFT_TAPS);
    float backs=max(.05,min(1.,cell_/max(disc*disc,1.)));
    vec3 back=backs*softLight(own), front=vec3(0.);
    float fronts=0.;
    for(uint k=0u;k<SOFT_TAPS;k++) {
        float r=radius*sqrt((float(k)+.5)/float(SOFT_TAPS)), a=turn+2.39996*float(k);
        vec4 it=softAt(clamp(here+r*vec2(cos(a),sin(a)),vec2(.5),vec2(size)-.5),size);
        float theirs=abs(it.w);
        if(it.w<min(disc-1.,0.)) {
            float w=smoothstep(r-1.5,r+1.5,theirs)*cell_/max(theirs*theirs,1.);
            front+=w*it.rgb;
            fronts+=w;
        } else {
            // Something sharp before it does not run into what is behind.
            float w=smoothstep(r-1.5,r+1.5,min(theirs,abs(disc)))*cell_/max(disc*disc,1.);
            back+=w*it.rgb;
            backs+=w;
        }
    }
    vec3 light=back/backs;
    if(fronts>0.)light=mix(light,front/fronts,min(1.,1.15*fronts));
    return mix(own,softScreen(light),smoothstep(.8,2.2,radius));
}
#endif
