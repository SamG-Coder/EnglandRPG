// A primary-hit chart can reconstruct a display footprint without tracing
// a second camera path. Derivatives are tangent to the actual world plane.
bool samplePigment(uint donor,uint key,vec3 axis,vec3 ray,ivec2 extent,out vec3 rho) {
    uint number=objectNumber(key);
    if(number==0u || frame.view.z>=0.)return false;
    uint triangle=floatBitsToUint(albedo[donor].w)^0x3f800000u;
    if(triangle>=uint(indices.length())/3u)return false;
    int tri=int(triangle);
    Vertex a=loadVertex(corner(tri,0));
    if(a.tex.z<float(omittedWords) || a.tex.w!=0. || a.tint.w>.5)return false;
    Vertex b=loadVertex(corner(tri,1)),c=loadVertex(corner(tri,2));
    mat4 t=objects[number-1u].current;
    vec3 pos=(t*vec4(a.p.xyz,1.)).xyz-frame.eye.xyz;
    vec3 e1=mat3(t)*(b.p.xyz-a.p.xyz),e2=mat3(t)*(c.p.xyz-a.p.xyz);
    vec3 normal=cross(e1,e2);
    float divisor=dot(normal,axis);
    if(abs(divisor)<=1.e-14)return false;
    float distance=dot(normal,pos)/divisor;
    if(abs(distance-guide[donor].w)>.02*distance)return false;
    vec2 bc=vec2(dot(cross(e2,pos),axis),dot(cross(pos,e1),axis))/divisor;
    vec3 baryCoord=bary(bc);
    vec2 st=baryCoord.x*a.tex.xy+baryCoord.y*b.tex.xy+baryCoord.z*c.tex.xy;
    vec3 tint=baryCoord.x*a.tint.xyz+baryCoord.y*b.tint.xyz+baryCoord.z*c.tint.xyz;
    vec3 dx=frame.right.xyz*(2./float(extent.x));
    vec3 dy=-frame.up.xyz*(2./float(extent.y));
    mat2 deriv=mat2(vec2(dot(cross(e2,pos),dx),dot(cross(pos,e1),dx))-bc*dot(normal,dx),
                    vec2(dot(cross(e2,pos),dy),dot(cross(pos,e1),dy))-bc*dot(normal,dy))/
               (divisor*length(ray));
    vec2 band=.65*(abs(deriv[0])+abs(deriv[1]));
    if(any(lessThan(baryCoord,-vec3(band.x+band.y,band))))return false;
    mat2 dst=mat2(b.tex.xy-a.tex.xy,c.tex.xy-a.tex.xy)*deriv;
    rho=vec3(0.);
    for(int j=0;j<FOOT_TAPS;j++) {
        vec4 chart=a.tex;
        chart.xy=st+dst*pointInPixel(j,FOOT_TAPS);
        rho+=min(vec3(1.),max(vec3(0.),tint*samplePlane(footprint(chart),0u,true).rgb));
    }
    rho/=float(FOOT_TAPS);
    return true;
}
