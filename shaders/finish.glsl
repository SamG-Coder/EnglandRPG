// The HUD is drawn exactly once after every optional image transform.
void putDisplay(ivec2 p, ivec2 size, vec3 srgb) {
    srgb=legendAt(uvec2(p),uint(size.x),srgb);
    encoded[p.y*size.x+p.x]=packUnorm4x8(vec4(frame.config.w!=0u?srgb.bgr:srgb,1.));
}
