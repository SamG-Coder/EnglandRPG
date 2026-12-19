// HUD pixels belong to the displayed image only. They never enter the
// film, radiance guides, history, evaluation or reference passes.
layout(std430,set=0,binding=21) readonly buffer Lettering { uint letters[]; };

vec3 legendAt(uvec2 pixel,uint width,vec3 image) {
    uvec4 box=frame.legend;
    if(box.w==0u)return image;
    uvec2 local=pixel-uvec2((width-box.x)/2u,box.z);
    if(any(greaterThanEqual(local,box.xy)))return image;
    vec4 mask=unpackUnorm4x8(letters[local.x+local.y*box.x]);
    vec3 outc=mix(image,vec3(.057,.045,.031),mask.z);
    outc=mix(outc,vec3(.895,.745,.464),mask.y);
    outc=mix(outc,vec3(1.,.957,.864),mask.x);
    return mix(image,outc,float(box.w)/255.);
}
