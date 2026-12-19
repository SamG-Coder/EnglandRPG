// Shared 8 x 8 tile layout. Red, green, blue and extinction are binary16.
// The last word of each tile's record carries its unnormalised prefix.
layout(std430,set=0,binding=22) buffer ThermalField { uvec4 furnace[]; };
const vec3 FIRE_MIN=vec3(-.25,-.25,-.04);
const vec3 FIRE_DX=vec3(1./128.,1./128.,1./160.);
const vec3 FIRE_MAX=FIRE_MIN+vec3(64.,64.,128.)*FIRE_DX;
const uint FIRE_TILE=64u*64u*128u;
const uint FIRE_PLANE=FIRE_TILE+8u*8u*128u;
const uint FIRE_TABLE=FIRE_PLANE+128u;
const uint FIRE_N=8192u;
const uint FIRE_WORDS=FIRE_TABLE+FIRE_N;

uint voxelID(uvec3 cell) {
    uint tile=cell.z*64u+(cell.y>>3u)*8u+(cell.x>>3u);
    return tile*64u+(cell.y&7u)*8u+(cell.x&7u);
}
uvec3 voxelXYZ(uint id) {
    return uvec3((id&7u)|((id>>3u)&56u),((id>>3u)&7u)|((id>>6u)&56u),id>>12u);
}
vec4 hotGas(uvec2 paired) {
    return vec4(unpackHalf2x16(paired.x),unpackHalf2x16(paired.y));
}
float fuelWeight(vec3 emission) {
    return dot(emission,vec3(1.,.55,.20));
}
