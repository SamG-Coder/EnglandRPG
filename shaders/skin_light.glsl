// Thin tissue can transmit sunlight. Follow the light through one
// contiguous thickness of the same closed part, then test the entire
// remaining shadow segment. Never connect through hair, a second fold,
// an open mesh or a different object.
vec3 skinSun(Hit h, Surface s,vec3 p,vec3 wi) {
    float back=-dot(s.ng,wi);
    if(back<=0.)return vec3(0.);
    Hit farSide;
    if(!trace(p-s.ng*EPS,wi,.012,false,farSide) ||
       farSide.objectID!=h.objectID || farSide.tri==h.tri)return vec3(0.);
    vec3 a=loadVertex(corner(farSide.tri,0)).p.xyz;
    vec3 b=loadVertex(corner(farSide.tri,1)).p.xyz;
    vec3 c=loadVertex(corner(farSide.tri,2)).p.xyz;
    vec3 outward=normalize(mat3(objects[h.objectID].current)*cross(b-a,c-a));
    float front=dot(outward,wi);
    if(front<=0.)return vec3(0.);
    vec3 exitPoint=p-s.ng*EPS+wi*farSide.t;
    if(occluded(exitPoint+outward*EPS,wi,10000.,farSide))return vec3(0.);
    float mm=farSide.t*1000.;
    vec3 tint=min(s.rho,1.-s.rho);
    vec3 transmission=vec3(.67,.32,.22)*exp2(-mm*vec3(.38,1.13,1.85));
    float coverage=sqrt(back*front)*(1.-smoothstep(8.,12.,mm));
    return solarRadiance(exitPoint)*(SUN_OMEGA/PI)*tint*transmission*((1.-s.spec)*coverage);
}

// Rough brightness of the surroundings along a reflected ray. Only its
// contrast between a pore wall and the smooth skin beside it is used, or
// between tears and the bare globe. The globe leans down and mirrors the
// cheek. The upper lid hides the high sky.
float skinSurround(float z,bool eye) {
    float low=mix(eye?.12:.30,1.,smoothstep(-.22,.30,z));
    return low*(eye?1.-.8*smoothstep(.60,.88,z):1.);
}

// Light of one lamp that the normal x sends to the eye. A lamp of this size
// widens the lobe and has a soft horizon. Its shadows are left out.
float lampSheen(Surface s,vec3 x,vec3 wo,vec3 span,vec3 u,vec3 v,vec3 emission) {
    float power=luma(emission);
    if(power<=0.)return 0.;
    float r2=dot(span,span),size=(dot(u,u)+dot(v,v))/r2,edge=.7*sqrt(size);
    vec3 l=span*inversesqrt(r2),h=normalize(wo+l);
    float co=max(dot(x,wo),.05),ci=dot(x,l);
    if(ci<edge)ci=sq(max(0.,ci+edge))/(4.*edge);
    float f=1.-clamp(dot(wo,h),0.,1.);
    f=s.film.z+(1.-s.film.z)*f*sq(sq(f));
    vec2 a2=vec2(sq(s.alpha),sq(s.film.x))+size/12.;
    vec2 k=1.+(a2-1.)*sq(max(0.,dot(x,h)));
    vec2 lobe=a2*ci/(k*k*(ci*sqrt(a2+(1.-a2)*co*co)+co*sqrt(a2+(1.-a2)*ci*ci)));
    return 2./PI*power*abs(dot(cross(u,v),l))/r2*f*mix(lobe.x,lobe.y,s.film.y);
}
// The whole room on the same scale: both lamps and what the walls return.
float roomSheen(Surface s,vec3 x,vec3 wo,vec3 pos) {
    vec3 key=frame.lightCenter.xyz-pos,fill=frame.fillCenter.xyz-pos;
    float f=1.-clamp(dot(x,wo),0.,1.);
    f=s.film.z+(1.-s.film.z)*f*sq(sq(f));
    return .04*f*(luma(frame.emission.rgb)+luma(frame.fillEmission.rgb))+
           lampSheen(s,x,wo,key,frame.lightU.xyz,frame.lightV.xyz,frame.emission.rgb)+
           lampSheen(s,x,wo,fill,frame.fillU.xyz,frame.fillV.xyz,frame.fillEmission.rgb);
}

// The analytic part of the primary response that the filters must not see.
// See skin_guide.glsl.
uint skinGuide(Surface s,vec3 wo,vec3 pos) {
    bool outdoors=frame.daylight.w>0.,eye=s.film.w>1.;
    vec3 l=normalize(frame.lightCenter.xyz-(outdoors?vec3(0.):pos));
    float cn=max(0.,dot(s.n,l)),cm=max(0.,dot(s.m,l));
    SkinDetail skin=SkinDetail(0.,clamp((cm+.10)/(cn+.10),.35,1.7),1.);
    vec2 seen;
    if(outdoors) {
        float unused;
        vec3 gloss,f=evaluate(s,wo,l,unused,gloss);
        // Close to the edge of the light both parts vanish and their ratio is
        // unbounded. The remainder then stays in the measured reflection.
        skin.sun=gloss.g/max((f.g-gloss.g)/max(s.rho.g,1.e-4),.05);
        vec2 grazing=1.-clamp(vec2(dot(s.m,wo),dot(s.n,wo)),0.,1.);
        vec2 g5=grazing*grazing;
        g5=s.film.z+(1.-s.film.z)*grazing*g5*g5;
        seen=g5*vec2(skinSurround(reflect(-wo,s.m).z,eye),skinSurround(reflect(-wo,s.n).z,eye));
    } else seen=vec2(roomSheen(s,s.m,wo,pos),roomSheen(s,s.n,wo,pos));
    skin.sheen=clamp(seen.x/max(1.e-4,seen.y),.35,eye?8.:1.9);
    return packSkin(skin);
}
