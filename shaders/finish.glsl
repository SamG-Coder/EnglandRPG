// Frame Generation gets the scene without any text, and how much of it the
// text covers. The scene then moves in between and the letters stay sharp.
layout(set=1,binding=11,rgba8) writeonly uniform image2D sceneBelow;
layout(set=1,binding=12,r8) writeonly uniform image2D coveredShare;

#include "show.glsl"

// The stars of a display come last and lie as sharp on the screen as it can
// show them. What is too bright for it turns white from the middle on.
vec3 withShow(ivec2 p,ivec2 size,vec3 srgb) {
    if(!showing())return srgb;
    ShowTable show=ShowTable(frame.show.xy);
    if(any(notEqual(uvec2(size),show.size.xy)))return srgb;
    ShowPairs film=ShowPairs(show.rooms[0].zw);
    vec3 star=showOpen(film.pair[p.y*size.x+p.x]).rgb;
    uvec2 s=showSize(show.size.xy,1u);
    uint first=showBegin(show.size.xy,1u);
    vec2 at=(vec2(p)+.5)*.5-.5;
    ivec2 q=ivec2(floor(at));
    vec2 f=at-vec2(q);
    vec3 glare=vec3(0.);
    for(int k=0;k<4;k++) {
        ivec2 o=ivec2(k&1,k>>1),c=clamp(q+o,ivec2(0),ivec2(s)-1);
        vec2 w=mix(1.-f,f,vec2(o));
        glare+=w.x*w.y*showOpen(film.pair[first+uint(c.y)*s.x+uint(c.x)]).rgb;
    }
    // Where hundreds burn at once their colours have to stay, so the glare
    // round them does not grow for ever.
    vec3 e=star+glare*(.15/(1.+.055*dot(glare,vec3(.2126,.7152,.0722))));
    float top=max(e.r,max(e.g,e.b));
    // Beyond white the other colours follow, as in an eye that is dazzled.
    e+=vec3(.05*max(0.,top-1.6));
    vec3 lin=mix(srgb/12.92,pow((srgb+.055)/1.055,vec3(2.4)),greaterThan(srgb,vec3(.04045)));
    lin=1.-(1.-lin)*exp(-e);
    return mix(lin*12.92,1.055*pow(max(lin,vec3(0.)),vec3(1./2.4))-.055,greaterThan(lin,vec3(.0031308)));
}

// The HUD is drawn exactly once after every optional image transform.
void putDisplay(ivec2 p, ivec2 size, vec3 srgb) {
    srgb=withShow(p,size,srgb);
    srgb=overlaid(uint(p.y*size.x+p.x),srgb);
    vec4 shown=legendAt(uvec2(p),uint(size.x),srgb);
    if((frame.legend.w&0x40000000u)!=0u) {
        imageStore(sceneBelow,p,vec4(srgb*lightLeft(),1.));
        imageStore(coveredShare,p,vec4(shown.a));
    }
    encoded[p.y*size.x+p.x]=packUnorm4x8(vec4(frame.config.w!=0u?shown.bgr:shown.rgb,1.));
}
