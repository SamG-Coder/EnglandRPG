#include "daylight.glsl"
#include "hearth.glsl"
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
        if(kind!=0u && kind<4u)display+=emberHeat(frame.eye.xyz+guide[i].w*d,kind,int(tag)-1);
        vec4 flame=fireSight(frame.eye.xyz,d,guide[i].w>0.?guide[i].w:10000.);
        display=display*flame.a+flame.rgb;
    }
    return display;
}
vec3 displayRadiance(uint i, uvec2 xy) { return throughAir(displaySample(i,xy),i,xy); }
