// Same chart for eye, reflection and diffuse continuation rays. No screen
// position, time-dependent noise, or postprocess decals. The renderer
// specializes the whole path away for scenes with no weapon encounter.
layout(constant_id=2) const uint contactMarks=0u;

// Bind-space point of a skinned vertex, to 0.3 mm. Matches rest_word.
vec3 motionRest(uint id){
    uint bits=floatBitsToUint(oldPositions[id-frame.streaming.z].w);
    // Two runs of words that are ordinary numbers when read as a float.
    bits-=(bits>=0x80000000u)?0x01800000u:0x00800000u;
    uint row=bits/1365u;
    return vec3(uvec3(bits%1365u,row%1040u,row/1040u))/1625.-vec3(.42,.33,.045);
}

// Unitless irregularities in the wick front, evaluated in mark space.
// Keep the edge soft over one projected pixel, including at grazing angles.
float markMask(vec3 delta,vec4 major,vec4 normal,float lengthA,float pixel,bool cloth){
    vec3 x=major.xyz;
    vec3 y=cross(normal.xyz,x);
    vec2 p=vec2(dot(delta,x)/lengthA,dot(delta,y)/major.w);
    float ht=abs(dot(delta,normal.xyz));
    float penetration=cloth?clamp(lengthA*.77,.030,.085):.039;
    if(ht>penetration || any(greaterThan(abs(p),vec2(1.49))))return 0.;
    float feather=clamp(pixel/max(major.w,.001),.07,.45);
    float detail=1.-smoothstep(.1,.45,feather);
    float rim=dot(p,p)+.11*sin(p.x*7.+p.y*3.)+.16*cos(p.y*10.-p.x*4.);
    rim+=detail*(.075*sin(23.*p.x+7.*p.y)*sin(29.*p.y)+.044*cos(49.*p.x-15.*p.y));
    float shape=1.-smoothstep(.55-feather,1.03+feather,rim);
    float border=1.-smoothstep(.68*penetration,penetration,ht);
    return shape*border;
}

void applyMarks(Hit h,Vertex a,Vertex b,Vertex c,inout vec3 rho,
                inout float roughness,inout float spec,inout float metal){
    uvec4 flags=objects[h.objectID].flags;
    uint group=(flags.w>>11u)&7u;
    if(group>=5u)return;
    vec4 lo=frame.markBounds[group*2u],hi=frame.markBounds[group*2u+1u];
    if(hi.w<=lo.w)return;
    bool body=group==1u || group==2u;
    vec3 p;
    if((flags.w&0x80000000u)!=0u){
        p=h.b.x*motionRest(corner(h.tri,0))
         +h.b.y*motionRest(corner(h.tri,1))
         +h.b.z*motionRest(corner(h.tri,2));
    }else{
        p=h.b.x*a.p.xyz+h.b.y*b.p.xyz+h.b.z*c.p.xyz;
        if(group==0u)p=(objects[h.objectID].current*vec4(p,1.)).xyz;
    }
    if(any(lessThan(p,lo.xyz)) || any(greaterThan(p,hi.xyz)))return;
    float wet=0., coverage=0.;
    float footprint=2.*h.t*length(frame.right.xyz)/float(frame.film.x);
    for(uint i=uint(lo.w);i<uint(hi.w);i++){
        vec4 centre=frame.markRows[3u*i];
        vec3 delta=p-centre.xyz;
        float reach=1.6*centre.w+(body?.07:.035);
        if(dot(delta,delta)>reach*reach)continue;
        vec4 major=frame.markRows[3u*i+1u],normal=frame.markRows[3u*i+2u];
        float coat=markMask(delta,major,normal,centre.w,footprint,body);
        coverage=max(coverage,coat);
        wet=max(wet,coat*normal.w);
    }
    if(coverage<=0.)return;
    float liquid=clamp(wet/coverage,0.,1.);
    uint layer=materialLayer(flags);
    bool absorb=body && (layer==10u || layer==19u || layer==20u);
    vec3 tint=mix(vec3(.051,.008,.004),vec3(.182,.005,.005),liquid);
    // Retain the weave and the underlying stone grain in diffuse return.
    tint*=.62+.88*min(.65,luma(rho));
    rho=mix(rho,tint,coverage*(absorb?.885:.94));
    metal*=1.-coverage;
    roughness=mix(roughness,mix(absorb?.79:.65,absorb?.48:.24,liquid),coverage);
    spec=mix(spec,mix(.028,.044,liquid),coverage);
}
