// Diffuse light travels a short, wavelength-dependent distance in skin.
// Gather the two incident terms separately, retaining the specular response,
// primary coverage and the unfitted path estimate. Use world distances so
// the effect falls below one sample in a wide shot.
void diffuseSkin(uint i,inout vec3 direct,inout vec3 bounce) {
    vec4 g=guide[i];
    float pitch=g.w*2.*length(frame.right.xyz)/float(frame.film.x);
    // Pore walls shade sharply in blue light and almost not at all in red.
    vec3 wall=mix(vec3(1.),vec3(skinDetail(i).relief),vec3(.20,.42,.58));
    if(pitch>=.0024) {
        direct*=wall;
        return;
    }
    uint tag=hitInfo[i].z;
    ivec2 pixel=ivec2(gl_GlobalInvocationID.xy);
    vec3 center=worldRay(vec2(pixel))*g.w;
    vec3 pigment=sqrt(demod(i));
    vec3 sumDirect=direct/pigment, sumBounce=bounce/pigment;
    vec3 count=vec3(1.);
    // Symmetric pairs, two radii. A fixed kernel avoids temporal noise at
    // the lid and beard. Never collect through a silhouette or from hair.
    const vec2 axes[6]=vec2[6](vec2(1.,0.),vec2(.5,.866),vec2(-.5,.866),
                                vec2(.866,.5),vec2(0.,1.),vec2(-.866,.5));
    for(int k=0;k<6;k++) {
        float radius=k<3?.00055:.0018;
        ivec2 offset=ivec2(round(axes[k]*max(1.,radius/pitch)));
        for(int side=-1;side<=1;side+=2) {
            ivec2 p=pixel+offset*side;
            if(!inBounds(p))continue;
            uint j=indexOf(uvec2(p));
            if(hitInfo[j].z!=tag)continue;
            vec4 q=guide[j];
            float facing=smoothstep(.20,.87,dot(q.xyz,g.xyz));
            if(facing==0. || abs(q.w-g.w)>.0036)continue;
            vec3 mm=(worldRay(vec2(p))*q.w-center)*1000.;
            float d2=dot(mm,mm);
            vec3 w=facing*exp2(-d2*vec3(.46,2.65,5.9));
            vec3 root=sqrt(demod(j));
            if(frame.mode.w<=5u && reflection[j].z!=BELOW_PANEL)
                sumDirect+=w*directBase(j)*ping[j].direct.x/root;
            if(frame.mode.w<5u || frame.mode.w==6u)
                sumBounce+=w*root*ping[j].diffuse.rgb;
            count+=w;
        }
    }
    vec3 amount=(1.-smoothstep(.0007,.0024,pitch))*vec3(.80,.52,.36);
    direct=mix(direct,pigment*sumDirect/count,amount)*wall;
    bounce=mix(bounce,pigment*sumBounce/count,amount);
}
