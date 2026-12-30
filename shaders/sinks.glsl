// Between two joints the skin goes round on an arc. In the pit of a raised arm
// that would hang out like a sail. There it goes straight across instead.
vec3 sinks(uint joint,uint share,vec3 rest,vec3 p,uint how){
    if(how==0u)return p;
    vec2 ab=unpackUnorm2x16(share);
    vec3 w=vec3(ab,max(1.-ab.x-ab.y,0.));
    vec3 straight=vec3(0.);
    for(uint k=0u;k<3u;++k){
        if(w[k]==0.)continue;
        vec4 q;
        vec3 at;
        blend((joint>>(8u*k))&255u,65535u,q,at);
        straight+=w[k]*(at+rotate(q,rest));
    }
    return mix(p,straight,float(how)/255.);
}
