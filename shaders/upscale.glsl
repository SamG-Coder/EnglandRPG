#include "frame.glsl"
#include "radiance.glsl"

#include "layers.glsl"
#ifdef NEURAL_INPUT
#include "display.glsl"
#include "nr_controls.glsl"
#endif

layout(set=1,binding=0,rgba16f) writeonly uniform image2D radianceImage;
layout(set=1,binding=1,r32f) writeonly uniform image2D depthImage;
layout(set=1,binding=2,rg16f) writeonly uniform image2D motionImage;

#ifdef RAY_RECONSTRUCTION
layout(set=1,binding=4,rgba16f) writeonly uniform image2D diffuseAlbedo;
layout(set=1,binding=5,rgba16f) writeonly uniform image2D specularAlbedo;
layout(set=1,binding=6,rgba16f) writeonly uniform image2D normalRoughness;
layout(set=1,binding=7,rg16f) writeonly uniform image2D reflectedMotion;

void rayGuides(ivec2 p,uint i,uvec4 hit,vec3 ray,vec3 normal,vec2 motion) {
    vec3 diffuse=vec3(0.), specular=vec3(0.);
    vec2 virtualMotion=motion;
    float roughness=1.;
    if(hit.z!=0u && (hit.z&LAMP)==0u) {
        vec2 material=unpackHalf2x16(hit.w);
        roughness=clamp(material.x,0.,1.);
        float coat=clamp(material.y,0.,1.);
        vec3 base=clamp(albedo[i].rgb,0.,1.);
        // Match the mixture in material.glsl. Conductors use their
        // pigment as F0. The diffuse component carries the remaining mass.
        float metal=clamp(albedo[i].w,0.,1.);
        float grazing=pow(1.-clamp(abs(dot(normal,ray)),0.,1.),5.)*(1.-roughness);
        diffuse=(1.-coat)*base;
        specular=coat*mix(vec3(1.),mix(base,vec3(1.),grazing),metal);
        if((hit.z&GLASS)!=0u)specular=vec3(mix(.04,1.,grazing));
        if((hit.z&(GLASS|LEAF))==0u && unpackHalf2x16(reflection[i].y).x>0.)
            virtualMotion=unpackHalf2x16(reflection[i].x)+frame.jitter.zw-frame.jitter.xy;
    }
    // The reconstruction divides by the colour of the surface. Burnt cloth is
    // nearly black, and what glows on it would come out with holes and jagged
    // edges, so light of its own counts as white.
    diffuse=mix(diffuse,vec3(1.),drawn);
    specular*=1.-drawn;
    imageStore(diffuseAlbedo,p,vec4(diffuse,1.));
    imageStore(specularAlbedo,p,vec4(specular,1.));
    imageStore(normalRoughness,p,vec4(hit.z==0u?-ray:normal,roughness));
    imageStore(reflectedMotion,p,vec4(clamp(virtualMotion,-16000.,16000.),0.,0.));
}
#endif

void main(){
    ivec2 p=ivec2(gl_GlobalInvocationID.xy);
    if(!inBounds(p))return;
    uint i=indexOf(uvec2(p));
    vec2 pixel=vec2(p)+frame.jitter.xy;
    vec2 size=vec2(frame.film.xy);
    vec2 uv=pixel*2./size-1.;
    vec3 ray=normalize(frame.forward.xyz+frame.right.xyz*uv.x-frame.up.xyz*uv.y);
    uvec4 hit=hitInfo[i];
    vec4 g=guide[i];
    bool sky=hit.z==0u;
    vec3 hdr=drawnFire(displayRadiance(i,uvec2(p)));
    vec2 motion;
    if(sky) {
        // At infinity the camera can rotate but has no parallax.
        float z=max(1.e-6,dot(frame.oldForward.xyz,ray));
        vec2 prior=vec2(dot(ray,frame.oldRight.xyz)/dot(frame.oldRight.xyz,frame.oldRight.xyz),
                       -dot(ray,frame.oldUp.xyz)/dot(frame.oldUp.xyz,frame.oldUp.xyz))/z;
        motion=(prior-uv)*size*.5;
    } else {
        // The native reprojector addresses the previous jittered grid.
        // NGX expects previous minus current in unjittered render pixels.
        uint previous=hit.x;
#ifndef RAY_RECONSTRUCTION
        vec2 material=unpackHalf2x16(hit.w);
        // A pure polished mirror carries the motion of its virtual hit.
        // Keep the physical receiver for layered or transmitted signals.
        if((hit.z&(GLASS|LEAF|LAMP|RIGID))==0u && material.x<=.22 &&
           material.y>=.999 && unpackHalf2x16(reflection[i].y).x>0.)
            previous=reflection[i].x;
#endif
        motion=unpackHalf2x16(previous)+frame.jitter.zw-frame.jitter.xy;
    }
    // A flame that is carried is drawn over whatever is behind it. Where it is
    // the brighter of the two, the picture before is looked up where its gas
    // was then.
    if(movingFire>=0 && burning*moving.x>.4*flames.x) {
        vec3 fire=frame.fires[movingFire].xyz;
        vec3 gas=frame.eye.xyz+moving.y/moving.x*ray-fire;
        vec3 old=fire+gasBefore(uint(movingFire)-frame.carried.x,gas)-frame.oldEye.xyz;
        float z=max(1.e-6,dot(frame.oldForward.xyz,old));
        vec2 prior=vec2(dot(old,frame.oldRight.xyz)/dot(frame.oldRight.xyz,frame.oldRight.xyz),
                       -dot(old,frame.oldUp.xyz)/dot(frame.oldUp.xyz,frame.oldUp.xyz))/z;
        motion=(prior-uv)*size*.5;
    }
#ifdef RAY_RECONSTRUCTION
    rayGuides(p,i,hit,ray,g.xyz,motion);
#endif
    // Where a flame is the brighter of the two it is the flame that lies there,
    // and not the wall behind it. The neural renderer leaves it alone like any
    // other light, and the glowing cloth or wood in it as well. An open lens
    // goes by how far away it is: soft_field.glsl reads that, and nothing in
    // between needs it.
    bool flame=burning>.4,fire=max(drawn,burning+glowing)>.4;
    // The display looks for fire only where some has been drawn.
    if(byHour())albedo[i].w=drawn;
    if(fire && layered())layerHits[i]=layerHits[i]&(7u<<29u)|LIGHT_LAYER;
    if(frame.lens.y>0.)counts[i].w=floatBitsToUint(flame?flames.y/flames.x:0.);
    // Infinite far projection. The first hit's recorded range is along
    // the ray. Use camera Z for hardware depth and reserve zero for sky.
    float z=max(.015,g.w*dot(frame.forward.xyz,ray));
    float depth=sky?0.:.015/z;
    // To eyes that are open for the night a flame is ten thousand times as
    // bright as the ground. The network would set itself to the flame and draw
    // the ground in coarse steps. The screen shows no more than this. What is
    // brighter loses its colour as on film, the more the brighter it is. C
    float most=(fire?90.:40.)/max(frame.view.x,1.e-6),top=max(hdr.r,max(hdr.g,hdr.b));
    if(byHour() && top>most)hdr=most*pow(max(hdr/top,vec3(1.e-4)),vec3(1./(1.+.25*log2(top/most))));
    hdr=clamp(hdr,vec3(0.),vec3(64000.));
    imageStore(radianceImage,p,vec4(hdr,1.));
    imageStore(depthImage,p,vec4(depth));
    imageStore(motionImage,p,vec4(clamp(motion,-16000.,16000.),0.,0.));
#ifdef NEURAL_INPUT
    // The guides and neural controls refer to the same jittered sample.
    // Write them together to avoid a second dispatch and HDR readback.
    fireHere=drawn;
    writeNeural(p,toDisplay(hdr),controlsAt(p));
#endif
}
