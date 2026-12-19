// Map the scene-linear image after all transport and reconstruction.
// The second shoulder reserves headroom for bright openings. Equal input
// channels remain equal. No change to radiance, guides or the history.
vec3 filmic(vec3 v) {
    v=min(max(v,vec3(0.)),vec3(1.e12));
    return .919*v*(v+.216)/(v*(v+.815)+.333)+.081*v/(v+8.);
}
vec3 toDisplay(vec3 hdr) {
    vec3 c=max(vec3(0.),hdr*frame.view.x);
    if(frame.view.y==2.) c=filmic(c);
    else if(frame.view.y==1.) c=c/(1.+c);
    return mix(1.055*pow(c,vec3(1./2.4))-.055,c*12.92,lessThanEqual(c,vec3(.0031308)));
}
