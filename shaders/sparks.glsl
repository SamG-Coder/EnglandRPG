// Crumbs of fire that fly off a torch. Their places in the picture come from
// src/renderer/sparks.rs. Each draws a short line, brightest where it is now.
vec3 withSparks(vec3 hdr,vec2 p,vec2 size) {
    vec4 box=frame.sparks.around;
    if(frame.carried.z==0u || any(lessThan(p,box.xy)) || any(greaterThan(p,box.zw)))return hdr;
    vec2 film=(p+.5)*vec2(frame.film.xy)/size-frame.jitter.xy;
    uvec2 pixel=uvec2(clamp(floor(film),vec2(0.),vec2(frame.film.xy)-1.));
    float before=guide[indexOf(pixel)].w;
    for(uint i=0u;i<frame.carried.z;i++) {
        vec4 ends=frame.sparks.lines[i].ends,look=frame.sparks.lines[i].look;
        if(before>0. && look.x>before)continue;
        vec2 a=p-ends.xy,ab=ends.zw-ends.xy;
        float t=clamp(dot(a,ab)/max(dot(ab,ab),1.e-6),0.,1.);
        vec2 off=(a-t*ab)/look.z;
        float line=exp(-dot(off,off))*(.5+t);
        hdr+=vec3(1.,.06+.28*look.w*look.w,.002+.03*pow(look.w,4.))*(look.y*line);
    }
    return hdr;
}
