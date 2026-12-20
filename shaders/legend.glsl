// HUD pixels belong to the displayed image only. They never enter the
// film, radiance guides, history, evaluation or reference passes.
layout(std430,set=0,binding=21) readonly buffer Lettering { uint letters[]; };

vec3 legendAt(uvec2 pixel,uint width,vec3 image) {
    uvec4 box=frame.legend;
    if(box.w==0u)return image;
    // Menu artwork is cached in premultiplied display space. The left
    // scrim stays outside every temporal history and scales with the text.
    if((box.w&0x80000000u)!=0u) {
        uvec2 origin=uvec2(box.z&65535u,box.z>>16u);
        vec2 pt=vec2(pixel)-vec2(origin);
        vec2 uv=pt/vec2(box.xy);
        float side=smoothstep(.5,1.9,uv.x);
        float edge=smoothstep(.24,.84,abs(uv.y-.5));
        vec3 base=mix(vec3(.051,.074,.070),vec3(.024,.033,.035),edge);
        vec3 scene=mix(base,image,mix(.073,.86,side)*(1.-.4*edge));
        uvec2 location=pixel-origin;
        if(any(greaterThanEqual(location,box.xy)))return scene;
        vec4 ui=unpackUnorm4x8(letters[location.x+location.y*box.x]);
        return ui.rgb+scene*(1.-ui.a);
    }
    uvec2 local=pixel-uvec2((width-box.x)/2u,box.z);
    if(any(greaterThanEqual(local,box.xy)))return image;
    vec4 mask=unpackUnorm4x8(letters[local.x+local.y*box.x]);
    vec3 outc=mix(image,vec3(.057,.045,.031),mask.z);
    outc=mix(outc,vec3(.895,.745,.464),mask.y);
    outc=mix(outc,vec3(1.,.957,.864),mask.x);
    return mix(image,outc,float(box.w)/255.);
}
