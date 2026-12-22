// Sunlight through a shirt. The body under it stops most of the light. Where
// a sleeve or a skirt hangs free, the sun crosses the far side of the cloth
// and then the near side. One washed layer passes about a quarter, partly
// between the yarns, and warms it. The far side scatters most of its share
// all round. Only light through its gaps still draws the edge of the body.
const vec3 FLAX_THROUGH=vec3(.30,.235,.155);
const float FLAX_GAPS=.11;
vec3 linenSun(Hit h,Surface s,vec3 p,vec3 wi) {
    float back=-dot(s.ng,wi);
    if(back<=.01)return vec3(0.);
    vec3 at=p-s.ng*EPS;
    vec3 through=FLAX_THROUGH;
    for(int layers=0;layers<2;layers++) {
        Hit other;
        if(!trace(at,wi,10000.,false,other))break;
        // Skin, wool, a strap or anything else in the way ends the path, and
        // so does a third layer of linen.
        if(layers>0 || materialLayer(objects[other.objectID].flags)!=LINEN_LAYER)return vec3(0.);
        through*=FLAX_GAPS;
        at+=(other.t+EPS)*wi;
    }
    return solarRadiance(p)*(SUN_OMEGA/PI)*through*back*(1.-s.spec);
}
