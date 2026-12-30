// The opening of a lens, worked out from the finished picture and from how far
// everything in it is. It comes after the network that clears up the light,
// which needs sharp guides. It takes three steps. A small picture is made of
// the light and of how far each point is drawn out (soft_field.glsl). In it
// each point gathers what reaches it from the others (soft_gather.comp). And
// each pixel of the screen takes its share of that, or stays as sharp as it is.
//
// What is nearer than the sharp plane spreads over what is behind it, and what
// is behind never spreads over what is sharp before it. A pixel in which hair
// and background are mixed counts as hair, as far as hair covers it. Hair that
// is itself too near to be sharp leaves no line on what is behind it.

bool lensOpen() { return frame.lens.y>0. && frame.lens.w==0. && frame.mode.w==0u; }

// Radius of the disc into which a point is drawn out, as a share of the height
// of the picture, less than nothing before the sharp plane. Very little of it
// is not seen, so a face stays clean from its nose to its ears.
const float SOFT_MOST=.024;
float softDisc(float far) {
    float disc=frame.lens.y*(1./frame.lens.z-1./max(far,.05))*.5/length(frame.up.xyz);
    return sign(disc)*min(max(0.,abs(disc)-.0011),SOFT_MOST);
}
// Something is drawn out before the sharp plane from this radius on, in pixels.
const float SOFT_NEAR=1.5;
// A sharp flame has this in place of a radius of nothing. It is the other zero.
const uint SOFT_FLAME=0x80000000u;
// Bright points keep their light when they are drawn out.
vec3 softLight(vec3 srgb) { vec3 c=pow(max(srgb,0.),vec3(2.2)); return c/(1.06-min(c,vec3(1.))); }
vec3 softScreen(vec3 light) { return pow(max(1.06*light/(1.+light),0.),vec3(1./2.2)); }

// The two small pictures lie where a replay counts the rays of each pixel and
// where a still picture adds up its light. Nothing else needs those places once
// the picture is on its way to the screen.
ivec2 softEdge(ivec2 cell) { return clamp(cell,ivec2(0),ivec2(frame.film.xy)-1); }
vec4 softField(ivec2 cell) { return uintBitsToFloat(counts[indexOf(uvec2(softEdge(cell)))]); }
vec4 softGathered(ivec2 cell) { return mean[indexOf(uvec2(softEdge(cell)))]; }

#ifdef SOFT_SCREEN
vec3 soften(ivec2 p,ivec2 size,vec3 own) {
    // What has been seen lies around this pixel at the places of the jitter.
    vec2 at=(vec2(p)+.5)*vec2(frame.film.xy)/vec2(size)-frame.jitter.xy;
    ivec2 cell=ivec2(round(at));
    vec4 soft=vec4(0.),behind=vec4(0.);
    float sharp=0.,all=0.,wide=0.,near=0.;
    bool flame=false;
    for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++) {
        ivec2 q=cell+ivec2(x,y);
        vec2 d=vec2(q)-at;
        float w=exp(-1.1*dot(d,d));
        vec4 field=softField(q);
        float disc=field.w*float(size.y);
        flame=flame || counts[indexOf(uvec2(softEdge(q)))].w==SOFT_FLAME;
        all+=w;
        sharp+=w*(1.-smoothstep(.6,2.2,abs(disc)));
        near+=w*smoothstep(SOFT_NEAR,2.*SOFT_NEAR,-disc);
        behind+=w*smoothstep(1.,2.2,disc)*vec4(field.rgb,1.);
        vec4 it=softGathered(q);
        soft+=w*vec4(it.rgb,1.);
        wide+=w*it.w;
    }
    // How much of the pixel is sharp by itself, and how much of what is before
    // the sharp plane lies over it.
    float own_=smoothstep(.04,.42,sharp/all)*(1.-clamp(wide/all,0.,1.))*(1.-smoothstep(0.,.12,near/all));
    vec3 round_=softScreen(soft.rgb/soft.w);
    // The network leaves single black pixels beside a flame.
    if(flame)own=max(own,round_);
    // What is seen between hairs is soft like the rest of it, or a dark gap in
    // a wall would stand sharp there and nowhere else.
    if(behind.a>.02*all) {
        vec3 there=soft.rgb/soft.w-behind.rgb/behind.a;
        own=softScreen(max(softLight(own)+behind.a/all*there,vec3(0.)));
    }
    return mix(round_,own,own_);
}
#endif
