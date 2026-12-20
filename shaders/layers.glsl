// One record per primary hit. Bits 0..3 identify the authored material,
// bits 4..11 hold grass coverage, 12..19 hold a one-based map slot for
// asset reviews, 20..27 hold exposed bed coverage under a shallow film,
// and the high nibble counts light paths.
// Keep object tags, motion vectors and all four ray counters independent.
layout(std430,set=0,binding=29) buffer LayerHits { uint layerHits[]; };

const uint SKY_LAYER=1u, EARTH_LAYER=2u, GRASS_LAYER=3u, LEAVES_LAYER=4u;
const uint GLASS_LAYER=12u, LIGHT_LAYER=13u;
const uint BARK_LAYER=14u, WATER_LAYER=15u;

bool layered() { return (frame.reconstruction.w&1u)!=0u; }
uint layerView() { return frame.reconstruction.w>>1u; }

uint control(uint k) { return frame.layerControls[k/4u][k%4u]; }

uint dominantLayer(uint record) {
    if((record&(1u<<11u))!=0u)return GRASS_LAYER;
    return record&15u;
}

float bedFraction(uint record) { return float((record>>20u)&255u)/255.; }

#ifdef TRACE_LAYERS
// Matches scene/layer_index.rs. Missing catalogues leave unclassified
// materials on Other. Attributes of actual hits still work in every scene.
uint surfaceLayer(uint base) {
    uint first=((base>>4u)*0x9e3779b9u)>>25u;
    for(uint n=0u;n<8u;n++) {
        uint i=(first+n)&127u;
        uint word=frame.materialLayers[i/4u][i%4u];
        if(word==0u)break;
        if((word>>4u)==base+1u)return (word&15u)|((i+1u)<<12u);
    }
    return 0u;
}

uint layerRecord(Hit h,Vertex a,bool glass,float grass,float spec) {
    uint group=0u;
    uvec4 flags=objects[h.objectID].flags;
    if(a.tint.w>.5 || (flags.w>>1u)!=0u)return LIGHT_LAYER;
    if(flags.x!=0u)return a.tex.w>0.?LEAVES_LAYER:BARK_LAYER;
    if(a.tex.z>=0.)group=surfaceLayer(uint(a.tex.z));
    if(isPond(a)) {
        uint bed=uint((1.-openWater(spec))*255.+.5);
        return (group&~15u)|WATER_LAYER|(bed<<20u);
    }
    if(glass)group=(group&~15u)|GLASS_LAYER;
    else if(a.tex.w<0. && a.tex.z>=0.) {
        group=(group&~15u)|EARTH_LAYER;
    } else if(a.tex.z<0. && a.tex.w>0.)group=LEAVES_LAYER;

    return group | (uint(clamp(grass,0.,1.)*255.+.5)<<4u);
}
#endif
