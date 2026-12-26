layout(set=1,binding=8,rgba16f) writeonly uniform image2D nrColour;
layout(set=1,binding=10,rgba8) writeonly uniform image2D nrControl;

// Reconstruct coverage at unjittered output centres. Interpolate tone
// and structure premultiplied by neural intensity, so a protected neighbour
// softens the boundary once. Colour trims use the same material footprint.
struct Response { vec3 mask; vec4 colour; };

Response response(uint layer) {
    vec3 w=unpackUnorm4x8(control(layer)).rgb;
    uint trim=frame.layerColours[layer/4u][layer%4u];
    vec4 colour=unpackSnorm4x8(trim)*127.;
    return Response(w*vec3(1.,w.rr),w.r>0.?colour:vec4(0.));
}

Response blend(Response a,Response b,float f) {
    return Response(mix(a.mask,b.mask,f),mix(a.colour,b.colour,f));
}
Response controlsAt(ivec2 p) {
    uint i=indexOf(uvec2(clamp(p,ivec2(0),ivec2(frame.film.xy)-1)));
    if(frame.reconstruction.z!=0u) {
        uint tag=hitInfo[i].z;
        uint blocked=LAMP | (frame.reconstruction.z==2u?LEAF|GLASS:0u);
        if(tag==0u || (tag&blocked)!=0u)return Response(vec3(0.),vec4(0.));
    }
    if(!layered())return Response(vec3(1.),vec4(0.));
    uint word=layerHits[i];
    Response result=response(word&31u);
    float bed=bedFraction(word);
    if(bed>0.)return blend(result,response(EARTH_LAYER),bed);
    float grass=float((word>>5u)&255u)/255.;
    if(grass>0.)return blend(result,response(GRASS_LAYER),grass);
    return result;
}

// A twig thinner than a pixel is hit only now and then. Where the balance of
// wood and sky differs much, that would leave a row of beads. Read the colour
// trims alone from a wider footprint, and leave intensity and tone sharp.
vec4 wideColours(vec2 pixel) {
    ivec2 centre=ivec2(round(pixel));
    vec4 sum=vec4(0.);
    float weight=0.;
    for(int y=-2;y<=2;y++)for(int x=-2;x<=2;x++) {
        ivec2 q=centre+ivec2(x,y);
        vec2 d=vec2(q)-pixel;
        float w=exp(-.42*dot(d,d));
        sum+=w*controlsAt(q).colour;
        weight+=w;
    }
    return sum/weight;
}

// Apply the artist's colour balance once in the display transform.
// The shoulder vanishes at black and white. Light transport, motion,
// albedo guides and the ungraded film stay in scene-linear units.
vec3 balance(vec3 rgb,vec4 trim) {
    float y=dot(rgb,vec3(.2126,.7152,.0722));
    vec3 bias=.015*trim.x+vec3(.005,.0003,-.010)*trim.y;
    // Pivot contrast on mid-grey with a bounded S-curve. No neighbour
    // samples, so grass never sharpens the road or the edge of a reflection.
    vec3 colour=clamp(rgb+rgb*(1.-rgb)*bias+(rgb-y)*(.01*trim.z),0.,1.);
    float middle=dot(colour,vec3(.2126,.7152,.0722))-.5;
    return colour+colour*(1.-colour)*(.04*middle*trim.w);
}
void writeNeural(ivec2 p,vec3 srgb,Response value) {
    if(layered() || frame.reconstruction.z!=0u) {
        value.mask.gb/=max(value.mask.r,1.e-6);
        imageStore(nrControl,p,vec4(value.mask,1.));
        if(frame.mode.w==0u)srgb=balance(srgb,value.colour);
    }
    imageStore(nrColour,p,vec4(clamp(srgb,0.,1.),1.));
}
