#include "hearth.glsl"
#include "daylight.glsl"
#include "smoke.glsl"

// Resolve changes only what reaches the display. Reference mode optionally
// uses the original short spatial preview on the accumulating mean.
vec3 displaySample(uint i,uvec2 xy) {
    if(live()) {
#ifdef RAY_RECONSTRUCTION
        // The network estimates illumination. Never supply the native
        // temporal result as another noisy sample.
        if(frame.mode.w==0u)return signalNow[i].rgb;
#endif
        if(frame.mode.w==0u && frame.film.z>=768u)return mean[i].rgb;
        if(frame.mode.w==0u||frame.mode.w==2u||frame.mode.w>=5u)return finalImage[i].rgb;
        if(frame.mode.w==1u)return signalNow[i].rgb;
        if(frame.mode.w==3u){
            float t=finalImage[i].w/32.;
            return mix(vec3(.85,.05,.018),vec3(.05,.5,.8),sqrt(clamp(t,0.,1.)));
        }
        if(frame.mode.w==4u){
            vec2 motion=unpackHalf2x16(hitInfo[i].x)-frame.jitter.xy+frame.jitter.zw;
            return vec3(.2+.04*motion,.02);
        }
    }
    vec3 c=mean[i].rgb;
    if((!live() && frame.config.z==0u) || guide[i].w<=0. || albedo[i].w>.5)return c;
    vec3 sum=c;
    float total=1.;
    for(int dy=-2;dy<=2;dy++)for(int dx=-2;dx<=2;dx++){
        if(dx==0 && dy==0)continue;
        ivec2 p=ivec2(xy)+ivec2(dx,dy);
        if(any(lessThan(p,ivec2(0)))||any(greaterThanEqual(p,ivec2(frame.film.xy))))continue;
        uint j=indexOf(uvec2(p));
        if(albedo[j].w>.5 || guide[j].w<=0.) continue;
        vec3 dc=albedo[i].rgb-albedo[j].rgb;
        float w=exp(-.22*float(dx*dx+dy*dy)-80.*dot(dc,dc)
                    -80.*abs(guide[j].w-guide[i].w)/guide[i].w)
              *pow(clamp(dot(guide[i].xyz,guide[j].xyz),0.,1.),32.);
        sum+=w*mean[j].xyz;
        total+=w;
    }
    float n=float(frame.film.z+frame.film.w);
    return mix(sum/total,c,smoothstep(48.,1024.,n));
}
// How much of the light of the last look came from a flame, and how much from
// what glows in the fire, such as embers.
float burning=0.,glowing=0.;
vec3 fireLight=vec3(0.); // both together
// The share of it that drawnFire has drawn as fire.
float drawn=0.;
// To eyes that are open for the night a flame is up to ten thousand times too
// bright for the screen, and how far they are open changes with every look. So
// it is drawn by its own strength, which is one for the body of a good flame, a
// quarter for its tongues and three where it is hottest. Embers are far
// brighter and come nearer to the rest. All of it gets FIRE_MARK for its
// colour, far more green than anything has that a fire lights, and no blue. By
// that display.glsl knows it and gives it its own colours. C
vec3 drawnFire(vec3 c) {
    float view=frame.view.x,seen=c.r*view,own=c.r/max(frame.town.y,1.e-9);
    drawn=0.;
    if(!byHour() || frame.cones.w<=0. || seen<=0.)return c;
    // Cloth and wood in the middle of a flame are lit as strongly as they glow,
    // and one cannot tell the two apart.
    float fiery=max(inFlame,c.b<.12*c.r?1.:smoothstep(.5,1.,own));
    float lit=max(inFlame,fiery*smoothstep(mix(.12,.004,inFlame),mix(.5,.03,inFlame),own));
    float coal=max(glowing,(1.-burning)*lit);
    if(burning+coal<=0.)return c;
    // What is weaker than this is smoke in the light of the flame. It has the
    // colour of what the flame lights and never outshines it.
    float gas=burning*smoothstep(.0008,.004,own*burning);
    vec3 smoke=c.r*(burning-gas)*vec3(1.,.21,.018),behind=max(c-fireLight,vec3(0.))*(1.-lit);
    smoke/=1.+smoke.r*view/.4;
    float share=min(1.,gas+coal);
    behind/=1.+smoothstep(0.,.3,share)*behind.r*view/2.;
    vec3 all=smoke+behind;
    if(share>0.) {
        own*=share;
        // The fire on a hearth is wide and thin. Horn with a candle behind it
        // has a hundredth of the strength of a flame, and glowing cloth up to a
        // million times as much.
        float body=36.*sqrt(own*mix(2.5,1.,min(1.,moving.x/max(flames.x,1.e-9))));
        float still=isHorn>0.?36.*sqrt(110.*own):own<1.?14.*sqrt(sqrt(own)):14.+1.4*log2(own);
        // Burnt cloth in the middle of it is a deep red at least.
        still=max(still,3.*inFlame);
        all+=min(mix(body,still,coal/(gas+coal)),2.*seen*share)/view*FIRE_MARK;
    }
    drawn=share;
    float used=smoothstep(0.,.1,frame.cones.w);
    return used<1.?mix(c*min(1.,40./seen),all,used):all;
}
// What the air and the flames on the way make of the light from a pixel.
vec3 throughAir(vec3 display, uint i, uvec2 xy) {
    if(live() && (frame.daylight.w>0. || frame.climate.y>0.) && frame.mode.w<=2u) {
        vec2 uv=2.*(vec2(xy)+frame.jitter.xy)/vec2(frame.film.xy)-1.;
        vec3 d=normalize(frame.forward.xyz+uv.x*frame.right.xyz-uv.y*frame.up.xyz);
        uint tag=objectNumber(hitInfo[i].z);
        uint kind=tag==0u?0u:thermalKind(objects[tag-1u].flags);
        if(kind>3u)display+=lamplight(frame.eye.xyz+guide[i].w*d,kind,tag-1u);
        if(guide[i].w>18. && (hitInfo[i].z&LAMP)==0u)
            display=airlight(display,d,guide[i].w);
        if(frame.town.x>0.) {
            vec4 smoke=plumeSight(frame.eye.xyz,d,guide[i].w>0.?guide[i].w:10000.);
            display=display*smoke.a+smoke.rgb;
        }
        if(frame.climate.y<=0.)return display;
        vec3 embers=kind!=0u && kind<4u?emberHeat(frame.eye.xyz+guide[i].w*d,kind,int(tag)-1):vec3(0.);
        display+=embers;
        vec4 flame=fireSight(frame.eye.xyz,d,guide[i].w>0.?guide[i].w:10000.);
        display=display*flame.a+flame.rgb;
        fireLight=embers*flame.a+flame.rgb;
        float all=max(display.r,1.e-9);
        glowing=min(embers.r*flame.a/all,1.);
        burning=min(flames.x/all,1.-glowing);
    }
    return display;
}
vec3 displayRadiance(uint i, uvec2 xy) { return throughAir(displaySample(i,xy),i,xy); }
