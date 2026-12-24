// Foam on the pond, where somebody beats air into it. How much of it there is
// comes in cells of five centimetres behind the slopes of his waves, see
// renderer/ripples.rs. Close up it is a net of bubbles that thins out as it
// fades.
float waterFoam(vec2 p) {
    vec2 at=(p-uintBitsToFloat(frame.ripples.zw))/WATER_CELL-.5;
    ivec2 cell=ivec2(floor(at));
    if(any(lessThan(cell,ivec2(0))) || any(greaterThan(cell,ivec2(WATER_ROW-2))))return 0.;
    vec2 f=at-vec2(cell);
    WaterSlopes water=WaterSlopes(frame.ripples.xy);
    float four[4];
    for(int k=0;k<4;k++) {
        int i=(cell.y+(k>>1))*WATER_ROW+cell.x+(k&1);
        four[k]=float(water.data[WATER_ROW*WATER_ROW+(i>>2)]>>(8*(i&3))&255u)/255.;
    }
    return mix(mix(four[0],four[1],f.x),mix(four[2],four[3],f.x),f.y);
}
// How far a point is from the wall between two of the bubbles that are
// scattered over the plane, one in each square.
float bubbleWall(vec2 p) {
    ivec2 cell=ivec2(floor(p));
    float near=9.,next=9.;
    for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++) {
        ivec2 q=cell+ivec2(x,y);
        uint k=scramble(uint(q.x)*0x9e3779b1u^scramble(uint(q.y)+0x7f4a7c15u));
        vec2 way=vec2(q)+vec2(k&0xffffu,k>>16u)/65535.-p;
        float far=dot(way,way);
        next=min(next,max(near,far));
        near=min(near,far);
    }
    return sqrt(next)-sqrt(near);
}
// Blotches of about ten centimetres, because no foam is even.
float foamBlotch(vec2 p) {
    float a=sin(dot(p,vec2(41.,17.))+1.7*sin(dot(p,vec2(-13.,29.))));
    float b=sin(dot(p,vec2(-31.,53.))+1.3*sin(dot(p,vec2(37.,11.))));
    return .5+.25*(a+b);
}
// The share of this point that is white. `pixel` is its width in metres.
float foamCover(vec2 p,float pixel) {
    float much=waterFoam(p);
    if(much<=.01)return 0.;
    much*=.35+.95*foamBlotch(p);
    // The bubbles have been pushed about.
    vec2 q=p+.006*sin(p.yx*vec2(61.,47.)+vec2(1.,2.))+.012*sin(p.yx*vec2(23.,19.));
    float wide=mix(-.12,.40,much),lace=0.;
    const float size[2]=float[2](.026,.009);
    for(int k=0;k<2;k++) {
        float blur=pixel/size[k];
        float wall=1.-smoothstep(wide,wide+.16+blur,bubbleWall(q/size[k]));
        lace+=.5*mix(wall,smoothstep(.1,1.1,much),smoothstep(.5,1.6,blur));
    }
    return min(.9,lace*smoothstep(.03,.45,much));
}
// What such foam sends back of the sun and the sky, the same to all sides.
vec3 foamLight(vec3 p,Hit source) {
    vec3 above=nextInterface(p,vec3(0.,0.,1.),false);
    vec3 sun=normalize(frame.lightCenter.xyz);
    vec3 falls=vec3(0.);
    if(sun.z>0. && !occluded(above,sun,10000.,source))
        falls=solarRadiance(above)*(SUN_OMEGA*sun.z/PI);
    vec3 sky=daylight(vec3(0.,0.,1.));
    for(int k=0;k<4;k++) {
        float a=1.5707963*float(k)+.6;
        sky+=daylight(vec3(.7071*cos(a),.7071*sin(a),.7071));
    }
    return .72*(falls+.2*sky);
}
