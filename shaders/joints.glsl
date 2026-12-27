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
        // Against what is there so far and not against the first joint. That is
        // the chest at an elbow and has no share there, but a raised forearm
        // is turned by more than half a circle against it.
        float t=dot(q,b.q)<0.?-w[k]:w[k];
        q+=b.q*t;
        d+=b.d*t;
    }
    float r=inversesqrt(dot(q,q));
    q*=r;
    d*=r;
    translation=2.*(q.w*d.xyz-d.w*q.xyz+cross(q.xyz,d.xyz));
}

// The seat presses flesh and clothes flat. The joints alone would carry his
// buttocks right through the wood. `Press::point` does the same.
void press(inout vec3 p,inout vec3 n,Bone a,Bone b){
    vec2 ahead=a.d.xy;
    float x=dot(p.xy-a.q.xy,ahead);
    float bend=sqrt(x*x+b.d.z);
    float bones=a.q.z+.5*a.d.z*(x+bend);
    float deep=bones-p.z;
    // Beyond the front of the seat and near his knees the flesh is free.
    vec2 wide=vec2(b.q.w,b.d.y-b.d.x);
    vec2 t=clamp(vec2(dot(p.xy,b.q.xy)-b.q.z,x-b.d.x)/wide,0.,1.);
    vec2 held=1.-t*t*(3.-2.*t);
    float share=a.d.w*held.x*held.y;
    if(deep<=0.||share<=0.)return;
    float r=deep/max(bones-a.q.w,b.d.w);
    float r6=r*r*r*r*r*r;
    float less=pow(1.+r6,-1./6.);
    float lift=deep*(1.-less);
    p.z+=share*lift;
    // How the new height changes with the old one and from place to place.
    // The normal follows.
    float keep=less/(1.+r6);
    float up=1.-share*(1.-keep);
    vec2 on=ahead*(share*.5*a.d.z*(1.+x/bend)*(1.-keep*(1.+r*r6)));
    vec2 ends=6.*t*(1.-t)/wide*held.yx;
    on-=a.d.w*lift*(b.q.xy*ends.x+ahead*ends.y);
    n.z/=up;
    n.xy-=on*n.z;
    n=normalize(n);
}
