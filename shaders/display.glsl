// Map the scene-linear image after all transport and reconstruction.
// The second shoulder reserves headroom for bright openings. Equal input
// channels remain equal. No change to radiance, guides or the history.
vec3 filmic(vec3 v) {
    v=min(max(v,vec3(0.)),vec3(1.e12));
    return .919*v*(v+.216)/(v*(v+.815)+.333)+.081*v/(v+8.);
}
// Eyes that live by a fire take its red for white, as far as they can. Each
// of the three kinds of cones gets used to its own share of the light. They
// lose all colour in little light, and blue lasts longest. Both are shown
// only in part. What the sky lights looks the same with or without a fire. C
const mat3 CONES=mat3(.3140,.1554,.0178, .6395,.7579,.1094, .0465,.0867,.8726);
const mat3 FROM_CONES=mat3(5.4722,-1.1252,.0298, -4.6420,2.2932,-.1932, .1696,-.1679,1.1636);
vec3 nightSight(vec3 c) {
    float night=1.;
    if(frame.cones.w>0.) {
        vec3 cones=CONES*c;
        float sky=smoothstep(.15,.8,cones.z/max(cones.x,1.e-9));
        vec3 used=max(FROM_CONES*(frame.cones.xyz*cones),vec3(0.));
        // The red of a flame is far too bright for the screen, and without it
        // the flame would turn green and blue. It is yellow, and nearly white
        // only where it is brightest.
        float y=dot(c,vec3(.2126,.7152,.0722));
        vec3 white=mix(vec3(1.4,.93,.22),vec3(1.36,.95,.26),smoothstep(6.,18.,y));
        float flame=smoothstep(1.5,5.,y);
        used=mix(used,y*white,flame*frame.cones.w);
        c=mix(used,c,sky);
        night=mix(1.,sky,frame.cones.w)*(1.-flame);
    }
    c*=mix(vec3(1.),vec3(.85,1.6,2.6),frame.night.w*night);
    float y=dot(c,vec3(.2126,.7152,.0722)),rods=dot(c,vec3(.07,.60,.33));
    return mix(c,rods*vec3(.82,.98,1.22),frame.night.z*night*(1.-smoothstep(.02,.45,y)));
}
// To eyes that have opened in a house or by a fire, light that is far too
// bright for them looks less bright than it is, by a power as in the law of
// Stevens. So a window, a flame and a face beside it keep their drawing. C
vec3 dazzled(vec3 c) {
    float opened=max(frame.cones.w,min(1.,.5*frame.climate.z));
    float over=2.5*dot(c,vec3(.2126,.7152,.0722));
    return c*mix(1.,pow(1.+over*over,-.3),opened);
}
// The curve and the encoding of the screen.
vec3 onScreen(vec3 c) {
    if(frame.view.y==2.) c=filmic(c);
    else if(frame.view.y==1.) c=c/(1.+c);
    return mix(1.055*pow(c,vec3(1./2.4))-.055,c*12.92,lessThanEqual(c,vec3(.0031308)));
}
vec3 toDisplay(vec3 hdr) {
    vec3 c=max(vec3(0.),hdr*frame.view.x);
    if(byHour())c=dazzled(nightSight(c));
    return onScreen(c);
}
