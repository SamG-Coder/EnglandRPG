// HUD pixels belong to the displayed image only. They never enter the
// film, radiance guides, history, evaluation or reference passes.
layout(std430,set=0,binding=21) readonly buffer Lettering { uint letters[]; };

// The last picture before a journey went on somewhere else, as it was shown. It
// lies over the new ones and fades away (renderer/held.rs).
#extension GL_EXT_buffer_reference : require
#extension GL_EXT_buffer_reference_uvec2 : require
layout(buffer_reference,std430,buffer_reference_align=4) readonly buffer Held { uint shown[]; };
vec3 overlaid(uint i,vec3 scene) {
    float left=uintBitsToFloat(frame.held.z);
    if(left<=0.)return scene;
    vec3 last=unpackUnorm4x8(Held(frame.held.xy).shown[i]).rgb;
    return mix(scene,frame.config.w!=0u?last.bgr:last,left);
}

// Share of a pixel that lies within a shape, from the distance to its edge.
float inkAt(float beyond) { return clamp(.5-beyond,0.,1.); }

// Every mark lies over the picture as paint does. The fourth number of the
// picture is how much of the scene below is covered in the end.
vec4 painted(vec4 image,vec3 ink,float share) { return mix(image,vec4(ink,1.),share); }

// How much light the scene keeps while it goes dark between two days.
float lightLeft() { return 1.-float((frame.legend.w>>8u)&255u)/255.; }

// The place he aims at. Four arcs while he is locked on, otherwise one thin
// ring, and an arrow for the way that his drawn blade will go.
vec4 sightAt(vec2 p,vec4 image) {
    vec4 at=frame.sight[0], cut=frame.sight[1];
    vec2 d=p-at.xy;
    float R=at.z;
    if(at.w<=0. || any(greaterThan(abs(d),vec2(3.2*R))))return image;
    float r=length(d);
    // Only a dot on the thing he can use.
    if(cut.w<0.) {
        image=painted(image,vec3(0.),.42*at.w*inkAt((r-1.7*R)*.5));
        return painted(image,vec3(1.),.94*at.w*inkAt(r-R));
    }
    bool locked=cut.w>.5;
    float w=max(.9,R*(locked?.050:.034));
    float apart=locked?max(0.,abs(atan(abs(d.y),abs(d.x))-.7854)-.44)*R:0.;
    float ring=min(length(vec2(r-R,apart)),r)-w;
    float arrow=1e9;
    if(dot(cut.xy,cut.xy)>.5) {
        vec2 way=vec2(cut.x,-cut.y);
        float end=R*(1.75+1.05*cut.z);
        float along=dot(d,way), across=abs(dot(d,vec2(-way.y,way.x)));
        float head=(end-along)*.52;
        float wide=along>end-.62*R?head:w*(.9+.7*cut.z);
        arrow=max(max(across-wide,abs(along)-end),.62*R-r);
    }
    // A dark edge keeps it legible on linen and on the sky.
    float shade=inkAt((min(ring,arrow)-2.4)*.45);
    image=painted(image,vec3(.057,.045,.031),.50*at.w*shade);
    image=painted(image,vec3(1.,.957,.864),at.w*inkAt(ring));
    return painted(image,vec3(.895,.745,.464),min(1.,at.w*1.1)*inkAt(arrow));
}

// Artwork of the compass, with its colour already multiplied by its share.
vec4 artAt(uint word) { return unpackUnorm4x8(letters[word]); }
vec4 laidOver(vec4 image,vec4 art) { return art+image*(1.-art.a); }

// A strip at the top turns with him. The signs of what waits for him hang below
// its line, and the one before him has a name.
vec4 compassAt(uvec2 pixel,uint width,vec4 image) {
    uvec4 ring=frame.ring;
    if(ring.y==0u || pixel.y<ring.w)return image;
    uint side=uint(frame.turned.z), row=pixel.y-ring.w;
    if(row>=ring.z+side+frame.named.z)return image;
    float away=float(pixel.x)+.5-.5*float(width), seen=frame.turned.y;
    float share=frame.turned.w*lightLeft();
    if(row<ring.z && abs(away)<seen) {
        float x=mod(frame.turned.x+away-.5,float(ring.y));
        uint left=min(uint(x),ring.y-1u), first=ring.x+row*ring.y;
        vec4 art=mix(artAt(first+left),artAt(first+(left+1u)%ring.y),fract(x));
        image=laidOver(image,art*share*(1.-smoothstep(.62*seen,seen,abs(away))));
        // The way he looks.
        float point=float(ring.z)*.18-float(row);
        float edge=abs(away)-.62*point;
        if(point>0.)
            image=painted(image,vec3(.895,.745,.464),share*inkAt(edge));
    }
    uint seals=ring.x+ring.y*ring.z;
    float high=float(side);
    if(row>=ring.z-side/8u && row<ring.z-side/8u+side) {
        uint line=row-(ring.z-side/8u);
        for(int i=7;i>=0;i--) {
            vec4 it=frame.signs[i];
            float x=away-it.x+.5*high-.5;
            if(it.w<=0. || x<0. || x>=high-1.)continue;
            uint first=seals+(uint(it.y)*side+line)*side+uint(x);
            image=laidOver(image,mix(artAt(first),artAt(first+1u),fract(x))*share*it.w);
        }
    }
    uvec4 name=frame.named;
    if(name.z>0u) {
        uvec2 local=pixel-uvec2((width-name.y)/2u,name.w-side/8u);
        if(all(lessThan(local,name.yz)))
            image=laidOver(image,artAt(name.x+local.y*name.y+local.x)*share);
    }
    return image;
}

vec4 legendAt(uvec2 pixel,uint width,vec3 scene) {
    vec4 image=sightAt(vec2(pixel)+.5,vec4(scene,0.));
    image=compassAt(pixel,width,image);
    uvec4 box=frame.legend;
    if(box.w==0u)return image;
    // The picture goes dark between two days. The text above it does not.
    float light=lightLeft();
    image.rgb*=light;
    // Menu artwork is cached in premultiplied display space. The left
    // scrim stays outside every temporal history and scales with the text.
    if((box.w&0x80000000u)!=0u) {
        uvec2 origin=uvec2(box.z&65535u,box.z>>16u);
        vec2 pt=vec2(pixel)-vec2(origin);
        vec2 uv=pt/vec2(box.xy);
        float side=smoothstep(.5,1.9,uv.x);
        float edge=smoothstep(.24,.84,abs(uv.y-.5));
        vec3 base=mix(vec3(.051,.074,.070),vec3(.024,.033,.035),edge);
        // The map lies in the middle, and all round it the picture is dark. A
        // leaf of the book lies beside him, and nothing covers him.
        if((box.w&0x20000000u)!=0u)image=mix(vec4(.020,.017,.014,1.),image,.30);
        else if((box.w&0x10000000u)==0u)image=mix(vec4(base,1.),image,mix(.073,.86,side)*(1.-.4*edge));
        uvec2 location=pixel-origin;
        if(any(greaterThanEqual(location,box.xy)))return image;
        vec4 ui=unpackUnorm4x8(letters[location.x+location.y*box.x]);
        return ui+image*(1.-ui.a);
    }
    uvec2 local=pixel-uvec2((width-box.x)/2u,box.z);
    if(any(greaterThanEqual(local,box.xy)))return image;
    vec4 mask=unpackUnorm4x8(letters[local.x+local.y*box.x]);
    vec4 outc=painted(image,vec3(.057,.045,.031),mask.z*light);
    outc=painted(outc,vec3(.895,.745,.464),mask.y);
    outc=painted(outc,vec3(1.,.957,.864),mask.x);
    return mix(image,outc,float(box.w&255u)/255.);
}
