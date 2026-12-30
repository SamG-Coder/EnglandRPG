// Frame Generation gets the scene without any text, and how much of it the
// text covers. The scene then moves in between and the letters stay sharp.
layout(set=1,binding=11,rgba8) writeonly uniform image2D sceneBelow;
layout(set=1,binding=12,r8) writeonly uniform image2D coveredShare;

// The HUD is drawn exactly once after every optional image transform.
void putDisplay(ivec2 p, ivec2 size, vec3 srgb) {
    srgb=overlaid(uint(p.y*size.x+p.x),srgb);
    vec4 shown=legendAt(uvec2(p),uint(size.x),srgb);
    if((frame.legend.w&0x40000000u)!=0u) {
        imageStore(sceneBelow,p,vec4(srgb*lightLeft(),1.));
        imageStore(coveredShare,p,vec4(shown.a));
    }
    encoded[p.y*size.x+p.x]=packUnorm4x8(vec4(frame.config.w!=0u?shown.bgr:shown.rgb,1.));
}
