// What his shoulders and his muscles do to a place on his bare skin beyond what its
// joints do, as it lies in the fitted pose. people/shoulders.rs writes the rows and how
// much there is of everything in this pose, which follows the joints.
const uint PLACE_WORDS=15u,SHAPES=8u;
const float SHAPE_STEP=1.e-5,SHAPE_MOST=.15;

float muchOf(uint from,uint k){
    Bone b=joints[from+k/8u];
    return k%8u<4u?b.q[k%4u]:b.d[k%4u];
}

vec3 beyond(uint row,uint rows,uint from){
    if(row==0u||rows==0u||from==0u)return vec3(0.);
    uint at=rows-1u+PLACE_WORDS*(row-1u);
    uint how=ways[at],far=ways[at+1u];
    float thick=muchOf(from,2u*SHAPES+(how&255u))*float(far&65535u)
        +muchOf(from,2u*SHAPES+((how>>8u)&255u))*float(far>>16u);
    vec3 all=unpackNormal(ways[at+2u])*thick;
    uint side=SHAPES*((how>>16u)&1u);
    for(uint two=0u;two<SHAPES/2u;++two){
        ivec3 word=ivec3(ways[at+3u+3u*two],ways[at+4u+3u*two],ways[at+5u+3u*two]);
        all+=vec3(bitfieldExtract(word,0,16))*muchOf(from,side+2u*two);
        all+=vec3(word>>16)*muchOf(from,side+2u*two+1u);
    }
    all*=SHAPE_STEP;
    return all*min(1.,SHAPE_MOST/max(length(all),1.e-9));
}
