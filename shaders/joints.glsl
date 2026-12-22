// What a blend of up to three joints does to a point. The transforms are
// unit dual quaternions.
struct Bone { vec4 q; vec4 d; };
layout(std430,binding=1) readonly buffer Palette { Bone joints[]; };

vec3 rotate(vec4 q,vec3 v){
    return v+2.*cross(q.xyz,cross(q.xyz,v)+q.w*v);
}

void blend(uint joint,uint weight,out vec4 q,out vec3 translation){
    vec2 ab=unpackUnorm2x16(weight);
    vec3 w=vec3(ab,max(0.,1.-ab.x-ab.y));
    Bone a=joints[joint&255u];
    q=a.q*w.x;
    vec4 d=a.d*w.x;
    for(uint k=1u;k<3u;++k){
        if(w[k]==0.)continue;
        Bone b=joints[(joint>>(k*8u))&255u];
        float t=dot(a.q,b.q)<0.?-w[k]:w[k];
        q+=b.q*t;
        d+=b.d*t;
    }
    float r=inversesqrt(dot(q,q));
    q*=r;
    d*=r;
    translation=2.*(q.w*d.xyz-d.w*q.xyz+cross(q.xyz,d.xyz));
}
