// Sunlight through a shirt. The body under it stops most of the light. Where
// a sleeve or a skirt hangs free, the sun crosses the far side of the cloth
// and then the near side. One washed layer passes about a quarter, partly
// between the yarns, and warms it. The far side scatters most of its share
// all round. Only light through its gaps still draws the edge of the body.
const float FLAX_GAPS=.11;
// A sleeve stands off his arm by no more than this, in metres.
const float LOOSE=.05;
// His skin deep under his clothes is left out (people/under.rs), and there the
// sun would cross his breast. Below such a place there is always more of him,
// and below the free part of a skirt only the ground.
bool throughHim(Hit h,vec3 at) {
    Hit below;
    if(!trace(at,vec3(0.,0.,-1.),1.1,false,below))return false;
    vec3 apart=objects[below.objectID].current[3].xyz-objects[h.objectID].current[3].xyz;
    return dot(apart,apart)<1.e-6;
}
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
        if(other.t>LOOSE && throughHim(h,at+.5*other.t*wi))return vec3(0.);
        through*=FLAX_GAPS;
        at+=(other.t+EPS)*wi;
    }
    return solarRadiance(p)*(SUN_OMEGA/PI)*through*back*(1.-s.spec);
}
