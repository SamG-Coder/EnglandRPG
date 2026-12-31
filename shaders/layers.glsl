// One record per primary hit. Bits 0..4 identify the authored material,
// bits 5..12 hold grass coverage, 13..20 hold a one-based map slot for
// asset reviews, 21..28 hold exposed bed coverage under a shallow film,
// and the top three bits count light paths.
// Keep object tags, motion vectors and all four ray counters independent.
layout(std430,set=0,binding=29) buffer LayerHits { uint layerHits[]; };

const uint SKY_LAYER=1u, EARTH_LAYER=2u, GRASS_LAYER=3u, LEAVES_LAYER=4u;
const uint GLASS_LAYER=12u, LIGHT_LAYER=13u;
const uint BARK_LAYER=14u, STONE_LAYER=8u;
// Stone that the picture shows as it does any surface without a name.
const uint PLAIN_STONE=31u;

bool layered() { return (frame.reconstruction.w&1u)!=0u; }
uint layerView() { return (frame.reconstruction.w>>1u)&0xffu; }
bool softColours() { return (frame.reconstruction.w>>31u)!=0u; }

uint control(uint k) { return frame.layerControls[k/4u][k%4u]; }

uint dominantLayer(uint record) {
    if((record&(1u<<12u))!=0u)return GRASS_LAYER;
    return record&31u;
}

float bedFraction(uint record) { return float((record>>21u)&255u)/255.; }

#ifdef TRACE_LAYERS
// Matches scene/layer_index.rs. Missing catalogues leave unclassified
// materials on Other. Attributes of actual hits still work in every scene.
uint surfaceWord(uint base) {
    uint first=((base>>4u)*0x9e3779b9u)>>25u;
    for(uint n=0u;n<8u;n++) {
        uint i=(first+n)&127u;
        uint word=frame.materialLayers[i/4u][i%4u];
        if(word==0u)break;
        if((word>>5u)==base+1u)return (word&31u)|((i+1u)<<13u);
    }
    return 0u;
}
// What it is for rain and feet, and what it is for the picture.
uint surfaceKind(uint base) {
    uint kind=surfaceWord(base)&31u;
    return kind==PLAIN_STONE?STONE_LAYER:kind;
}
uint surfaceLayer(uint base) {
    uint word=surfaceWord(base);
    return (word&31u)==PLAIN_STONE?word&~31u:word;
}

uint layerRecord(Hit h,Vertex a,bool glass,float grass,float spec) {
    uint group=0u;
    uvec4 flags=objects[h.objectID].flags;
    if(a.tint.w>.5 || thermalKind(flags)!=0u)return LIGHT_LAYER;
    if(materialLayer(flags)!=0u) {
        uint bed=wideWater!=0u && isPond(a)?uint((1.-openWater(spec))*255.+.5):0u;
        return materialLayer(flags)|(bed<<21u);
    }
    if(flags.x!=0u)return a.tex.w>0.?LEAVES_LAYER:BARK_LAYER;
    if(a.tex.z>=0.)group=surfaceLayer(uint(a.tex.z));
    if(isPond(a)) {
        uint bed=uint((1.-openWater(spec))*255.+.5);
        return (group&~31u)|WATER_LAYER|(bed<<21u);
    }
    if(glass)group=(group&~31u)|GLASS_LAYER;
    else if(a.tex.w<0. && a.tex.z>=0.) {
        group=(group&~31u)|EARTH_LAYER;
    } else if(a.tex.z<0. && a.tex.w>0.)group=LEAVES_LAYER;

    return group | (uint(clamp(grass,0.,1.)*255.+.5)<<5u);
}
#endif
