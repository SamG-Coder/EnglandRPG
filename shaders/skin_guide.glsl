// The filters average over several pixels and many frames. Pores and the line
// of tears along a lid are smaller than that. Keep their part of the primary
// response beside the noisy signal, take it out before filtering and put it
// back for each pixel.
//
// The spare channel of the glossy record is free on skin and on the eyes:
//   sun     reflected sunlight per unit of diffuse sunlight, 12 bits
//   relief  diffuse sunlight on the pore wall over that on smooth skin, 8 bits
//   sheen   reflected surroundings over those on the smooth surface, 9 bits
// One fixed bit keeps the word a normal positive float in every buffer.
const float SKIN_GLINT=24.,SKIN_SHEEN=8.;

struct SkinDetail { float sun, relief, sheen; };

uint packSkin(SkinDetail s) {
    vec3 v=clamp(vec3(s.sun/SKIN_GLINT,.5*s.relief,s.sheen/SKIN_SHEEN),0.,1.);
    uvec3 q=uvec3(vec3(sqrt(v.x),v.y,sqrt(v.z))*vec3(4095.,255.,511.)+.5);
    return (1u<<29u)|(q.x<<17u)|(q.y<<9u)|q.z;
}
SkinDetail skinDetail(uint i) {
    uint w=floatBitsToUint(glossy[i].w);
    if((w&(1u<<29u))==0u)return SkinDetail(0.,1.,1.);
    vec3 q=vec3((uvec3(w)>>uvec3(17u,9u,0u))&uvec3(4095u,255u,511u))*vec3(1./4095.,2./255.,1./511.);
    return SkinDetail(SKIN_GLINT*q.x*q.x,q.y,SKIN_SHEEN*q.z*q.z);
}
bool skinPrimary(uint tag) {
    if(tag==0u || (tag&(GLASS|LAMP|LEAF))!=0u)return false;
    uint layer=materialLayer(objects[objectNumber(tag)-1u].flags);
    return layer==SKIN_LAYER || layer==EYES_LAYER;
}
// The iris carries the key that glass.glsl gives to pigment behind a clear
// shell of its own part. The light on it is even, and the window in front
// does not matter to it.
bool irisBand(uint i) {
    uint tag=hitInfo[i].z;
    return (tag&GLASS)!=0u && glossy[i].w==.5 &&
           materialLayer(objects[objectNumber(tag)-1u].flags)==EYES_LAYER;
}
vec3 skinLight() { return frame.emission.rgb/max(1.e-20,luma(frame.emission.rgb)); }

// The measured reflection without the sun. Both come from the same light
// samples, so the shadowed share cancels exactly.
vec3 skinResidual(uint i,float direct,vec3 seen) {
    SkinDetail s=skinDetail(i);
    return max(vec3(0.),seen-skinLight()*(direct*s.sun))/max(.2,s.sheen);
}
// The inverse, once both parts have been filtered.
vec3 skinSheen(uint i,float direct,vec3 residual) {
    if(!skinPrimary(hitInfo[i].z))return residual;
    SkinDetail s=skinDetail(i);
    return residual*max(.2,s.sheen)+skinLight()*(direct*s.sun);
}
