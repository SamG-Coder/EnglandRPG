// The model tends to even out the light: on a sunlit lane it takes a man's
// shadow from half as bright as the ground beside it to four fifths, even
// with its tone control at nothing. The path tracer has worked that light
// out, so it goes back over the model's picture as far as the tone of the
// material does not allow a change.
float shine(vec3 srgb) { return dot(pow(max(srgb,0.),vec3(2.2)),vec3(.2126,.7152,.0722))+.0015; }

vec3 keepLight(ivec2 p,ivec2 size,vec3 result,float tone) {
    float keep=1.-tone;
    if(keep<=0.)return result;
    ivec2 last=size-1;
    float here=0.;
    for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++)
        here+=shine(imageLoad(nrColour,clamp(p+2*ivec2(x,y),ivec2(0),last)).rgb);
    here=log2(here/9.);
    // Only what is lit alike counts, or a shadow would fade towards its edge.
    float ours=0.,theirs=0.;
    for(int y=-2;y<=2;y++)for(int x=-2;x<=2;x++) {
        ivec2 q=clamp(p+4*ivec2(x,y),ivec2(0),last);
        float light=shine(imageLoad(nrColour,q).rgb);
        float apart=log2(light)-here;
        float w=exp(-2.*apart*apart);
        ours+=w*light;
        theirs+=w*shine(imageLoad(nrResult,q).rgb);
    }
    if(theirs<=0.)return result;
    float back=clamp(ours/theirs,.4,2.5);
    return result*pow(back,keep/2.2);
}
