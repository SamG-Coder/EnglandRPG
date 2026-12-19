layout(local_size_x=8, local_size_y=8) in;
layout(std140,set=0,binding=0) uniform Frame {
    vec4 eye, forward, right, up;
    vec4 lightCenter, lightU, lightV, emission;
    uvec4 film;     // width, height, samples so far, new samples
    uvec4 config;   // depth, seed, filter, BGRA
    vec4 view;      // scene-linear multiplier, display curve, unused
} frame;
layout(std430,set=0,binding=5) buffer Accum { vec4 mean[]; };
layout(std430,set=0,binding=6) buffer Geometry { vec4 guide[]; };
layout(std430,set=0,binding=7) buffer RadianceGuide { vec4 albedo[]; };
layout(std430,set=0,binding=8) buffer Rays { uvec2 counts[]; };
layout(std430,set=0,binding=9) buffer Output { uint encoded[]; };
float luma(vec3 x){return dot(x,vec3(.2126,.7152,.0722));}
uint indexOf(uvec2 p){return p.y*frame.film.x+p.x;}
