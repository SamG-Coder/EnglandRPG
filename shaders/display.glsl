// Map the scene-linear image after all transport and reconstruction.
// The second shoulder reserves headroom for bright openings. Equal input
// channels remain equal. No change to radiance, guides or the history.
vec3 filmic(vec3 v) {
    v=min(max(v,vec3(0.)),vec3(1.e12));
    return .919*v*(v+.216)/(v*(v+.815)+.333)+.081*v/(v+8.);
}
// Eyes that live by a fire take its red for white, as far as they can. In
// little light they lose all colour, and blue lasts longest. Both are shown
// only in part. C
vec3 nightSight(vec3 c) {
    c*=mix(vec3(1.),vec3(.85,1.6,2.6),frame.night.w);
    float y=dot(c,vec3(.2126,.7152,.0722)),rods=dot(c,vec3(.07,.60,.33));
    return mix(c,rods*vec3(.82,.98,1.22),frame.night.z*(1.-smoothstep(.02,.45,y)));
}
vec3 toDisplay(vec3 hdr) {
    vec3 c=max(vec3(0.),hdr*frame.view.x);
    if(byHour())c=nightSight(c);
    if(frame.view.y==2.) c=filmic(c);
    else if(frame.view.y==1.) c=c/(1.+c);
    return mix(1.055*pow(c,vec3(1./2.4))-.055,c*12.92,lessThanEqual(c,vec3(.0031308)));
}
