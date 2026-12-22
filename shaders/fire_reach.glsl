// How far the light of a hearth gets through the fixed scene, for every
// direction. One octahedral map per fire stands behind all the volumes.
const uint REACH_SIDE=64u;
const float REACH_LIMIT=1000.;

vec2 turnedCorner(vec2 q) {
    return (1.-abs(q.yx))*vec2(q.x<0.?-1.:1.,q.y<0.?-1.:1.);
}
vec2 foldDirection(vec3 d) {
    d/=abs(d.x)+abs(d.y)+abs(d.z);
    return .5+.5*(d.z<0.?turnedCorner(d.xy):d.xy);
}
vec3 unfoldDirection(vec2 st) {
    vec2 q=2.*st-1.;
    float z=1.-abs(q.x)-abs(q.y);
    return normalize(vec3(z<0.?turnedCorner(q):q,z));
}
uint reachCell(uvec2 cell) { return cell.y*REACH_SIDE+cell.x; }
uint reachWord(uint fire) {
    return uint(frame.climate.y)*FIRE_WORDS+fire*(REACH_SIDE*REACH_SIDE/4u);
}
float fireReach(uint fire,vec3 d) {
    uint i=reachCell(min(uvec2(foldDirection(d)*float(REACH_SIDE)),uvec2(REACH_SIDE-1u)));
    return uintBitsToFloat(furnace[reachWord(fire)+(i>>2u)][i&3u]);
}
