// For dense jobs pong.direct.x is either the original emitter fraction
// in [0,1), or -1 minus that fraction for an additional coat estimate.
// These two zero-emitter cases cannot overlap either encoding.
const float LAYERED_GAP=2.;
const float FRONT_CANOPY=-3.;

// An index identifies the same primary position in both passes. The
// 32-point sequence visits its 16-point prefix in dispersed order.
vec2 probePosition(uint j,uint count) {
    const uint row[32]=uint[32](6,14,25,31,19,4,11,0,23,28,17,8,12,3,24,20,
        30,13,7,1,16,21,29,10,26,2,15,22,5,9,27,18);
    const uint rotated[16]=uint[16](12,5,2,8,14,0,10,6,3,11,15,7,1,13,4,9);
    uint k=j;
    uint y;
    if(count==32u) {
        k=j<8u?4u*j+1u:(j<16u?4u*(j-8u)+2u:j<24u?4u*(j-16u):4u*(j-24u)+3u);
        y=row[k];
    } else if(count==16u)y=rotated[k];
    else if(count==4u)y=(2u*k+1u)%5u;
    else y=((count==64u?25u:3u)*k+count/4u)%count;
    return (vec2(k,y)+.5)/float(count);
}
vec3 probeRay(uvec2 pixel,vec2 sub) {
    vec2 uv=2.*(vec2(pixel)+sub)/vec2(frame.film.xy)-1.;
    return normalize(frame.forward.xyz+uv.x*frame.right.xyz-uv.y*frame.up.xyz);
}
