// A flame that somebody carries. The box round it lies along the flame and is
// smaller than that of a hearth. Hot gas leaves the head of the torch, rises
// and stays behind in the air while the hand moves on. The line through the
// middle of it comes from src/renderer/fire.rs.
vec3 turned(vec4 q,vec3 v) { return v+2.*cross(q.xyz,cross(q.xyz,v)+q.w*v); }
vec3 turnedBack(vec4 q,vec3 v) { return v-2.*cross(q.xyz,q.w*v-cross(q.xyz,v)); }

// From the box of a hearth to a place beside this flame, and back.
vec3 fromBox(uint k,vec3 p) { return turned(frame.torches[k].turn,p*frame.torches[k].size.xyz); }
vec3 intoBox(uint k,vec3 v) { return turnedBack(frame.torches[k].turn,v)/frame.torches[k].size.xyz; }
float boxVolume(uint k) {
    vec3 s=frame.torches[k].size.xyz;
    return s.x*s.y*s.z;
}
// Where the gas at a place beside the fire was in the last picture.
vec3 gasBefore(uint k,vec3 p) {
    float near=1.e9;
    vec3 way=vec3(0.);
    for(int i=1;i<8;i++) {
        vec3 a=frame.torches[k].line[i-1].xyz,ab=frame.torches[k].line[i].xyz-a;
        float t=clamp(dot(p-a,ab)/dot(ab,ab),0.,1.);
        vec3 off=p-a-t*ab;
        if(dot(off,off)<near) {
            near=dot(off,off);
            way=mix(frame.torches[k].was[i-1].xyz,frame.torches[k].was[i].xyz,t)-a-t*ab;
        }
    }
    return p+way;
}
bool isLantern(uint k) { return frame.torches[k].was[3].w>0.; }
// It is the fire of a forge, and its coals are so wide, in metres.
float coalBed(uint k) { return frame.torches[k].was[5].w; }
// What a black body of so many kelvin sends out. The red follows Wien's law,
// and the other two the colour of such a body. The strength is chosen, so
// that iron at 1200 degrees is as bright as the flame of a torch.
vec3 incandescent(float kelvin) {
    float over=clamp((kelvin-1000.)/900.,0.,1.);
    return vec3(1.,.009+.224*over,.004*over*over)*(2.*exp(15.754-23206./max(kelvin,300.)));
}
// The middle of its light, near a third of the way up.
vec3 flameMiddle(uint k) { return frame.fires[frame.carried.x+k].xyz+frame.torches[k].line[3].xyz; }
