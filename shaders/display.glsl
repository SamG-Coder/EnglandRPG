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
// How much flame or embers drawnFire in radiance.glsl has put into a pixel.
// fireHere says whether there is any at all, as only there it is looked for.
// What a fire lights has a sixth as much green as red, and the sky by night has
// more blue than green.
float fireHere=0.;
float fireIn(vec3 c) {
    if(fireHere<=0. || frame.cones.w<=0. || !byHour())return 0.;
    float fire=min(min((c.g-.17*c.r)/.53,(c.g-.8*c.b)/.7),c.r);
    // What is lit so strongly that it has lost its colour has some blue again.
    return max(0.,fire)*(1.-smoothstep(.05,.12,c.b/max(c.r,1.e-9))*smoothstep(4.,10.,c.r));
}
// The colour of a flame on film that is exposed for the face beside it: a deep
// orange where little of it lies behind the pixel, then golden, and a warm white
// only where it is thickest and hottest. After photographs of torches at night.
const int FLAMES=8;
const vec3 FLAME[FLAMES]=vec3[](vec3(.09,.028,.006),vec3(.42,.090,.010),vec3(.80,.175,.013),
    vec3(.95,.270,.030),vec3(.99,.420,.060),vec3(1.,.600,.155),vec3(1.,.760,.330),vec3(1.,.905,.670));
const float AMOUNT[FLAMES]=float[](1.,3.,7.,14.,22.,36.,48.,62.);
vec3 flameFilm(float fire) {
    vec3 c=FLAME[0];
    for(int i=1;i<FLAMES;i++)
        c=mix(c,FLAME[i],clamp(log2(max(fire,1.e-3)/AMOUNT[i-1])/log2(AMOUNT[i]/AMOUNT[i-1]),0.,1.));
    return c;
}
vec3 nightSight(vec3 c) {
    float night=1.;
    if(frame.cones.w>0.) {
        vec3 cones=CONES*c;
        float sky=smoothstep(.15,.8,cones.z/max(cones.x,1.e-9));
        vec3 used=max(FROM_CONES*(frame.cones.xyz*cones),vec3(0.));
        c=mix(used,c,sky);
        night=mix(1.,sky,frame.cones.w);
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
vec3 toDisplay(vec3 hdr) {
    vec3 c=max(vec3(0.),hdr*frame.view.x);
    float fire=fireIn(c);
    c=max(c-fire*FIRE_MARK,vec3(0.));
    // Beside a flame nothing is greener than its light, unless the sky lights it.
    if(fireHere>0.)c.gb=min(c.gb,vec2(min(1.5*c.r,max(.3*c.r,1.3*c.b)),2.2*c.r));
    if(byHour())c=dazzled(nightSight(c));
    if(frame.view.y==2.) c=filmic(c);
    else if(frame.view.y==1.) c=c/(1.+c);
    c=mix(c,flameFilm(fire),smoothstep(0.,4.,fire)*smoothstep(0.,.1,frame.cones.w));
    return mix(1.055*pow(c,vec3(1./2.4))-.055,c*12.92,lessThanEqual(c,vec3(.0031308)));
}
