"""General full-film filter schedules. No changes to source samples or transport."""
import argparse
from camera_build import SH, compile_one, change


def wavelet(taps,side=.85):
    # Smaller stencils must not strand one of the three phases of the
    # following dilated stage. Use a partition of unity for 3x3 support.
    if len(taps)!=3 or set(taps)-{9,13,21,25}:
        raise ValueError(taps)
    code=(SH/"atrous.comp").read_text()
    old="""    for(int y=-2;y<=2;y++)for(int x=-2;x<=2;x++) {
        if(x==0 && y==0)continue;"""
    decl=f"""    const int count=waveletLevel==0u?{taps[0]}:waveletLevel==1u?{taps[1]}:{taps[2]};
    const int radius=count==9?1:2;
    for(int y=-radius;y<=radius;y++)for(int x=-radius;x<=radius;x++) {{
        int dist=x*x+y*y;
        if(dist==0 || (count==13 && dist>4) || (count==21 && dist>5))continue;"""
    code=change(code,old,decl)
    code=change(code,"""        float tap=weight[abs(x)]*weight[abs(y)];
        if(room && waveletLevel<2u)tap=wide[abs(x)]*wide[abs(y)];""",
        f"""        float fine=count==9?(x*y==0?{side}:{side}*{side}):weight[abs(x)]*weight[abs(y)];
        float tap=fine;
        if(room && waveletLevel<2u) {{
            // A 13-tap diamond has one centre, two samples for each
            // axial phase, and one diagonal per diagonal phase.
            tap=count==9?1.:count==13?(dist==2?1.:dist==4?.333333333:.666666667):wide[abs(x)]*wide[abs(y)];
        }}""")
    code=change(code,"float ax=weight[abs(x)]*weight[abs(y)]*","float ax=fine*")
    return code


def schedule(taps,side=.85,dilation=(3,9),direct=1.,fixed=False):
    code=wavelet(taps,side)
    if dilation!=(3,9):
        code=change(code,"if(room && waveletLevel>0u)stepSize=waveletLevel==1u?3.:9.;",
                    f"if(room && waveletLevel>0u)stepSize=waveletLevel==1u?{dilation[0]}.:{dilation[1]}.;")
        if dilation==(2,4):
            code=change(code,"if(room && waveletLevel<2u) {","if(false) {")
    if direct!=1.:
        code=change(code,"if(waveletLevel==1u)ax*=mix(1.-.86*dense,1.,fresh);",
                    f"if(!glass && !bark && !leaf)ax*={direct};\n"
                    "        if(waveletLevel==1u)ax*=mix(1.-.86*dense,1.,fresh);")
    if fixed:
        if taps!=[9]*3: raise ValueError(taps)
        code=change(code,"    const int count=waveletLevel==0u?9:waveletLevel==1u?9:9;","    const int count=9;")
        code=change(code,"""    const int radius=count==9?1:2;
    for(int y=-radius;y<=radius;y++)for(int x=-radius;x<=radius;x++) {
        int dist=x*x+y*y;
        if(dist==0 || (count==13 && dist>4) || (count==21 && dist>5))continue;""",
            """    const ivec2 offsets[8]=ivec2[8](ivec2(-1,-1),ivec2(0,-1),ivec2(1,-1),
        ivec2(-1,0),ivec2(1,0),ivec2(-1,1),ivec2(0,1),ivec2(1,1));
    for(int tapIndex=0;tapIndex<8;tapIndex++) {
        int x=offsets[tapIndex].x,y=offsets[tapIndex].y;
        int dist=x*x+y*y;""")
    return code


def staged(common):
    code=(SH/"reproject.comp").read_text()
    # Each invocation writes one or two distinct slots. All lanes, including
    # partial workgroups, arrive at the barrier before the regular early exits.
    intro="""shared vec4 sourceD[100],sourceS[100];
shared vec2 sourceX[100];
"""
    extra=load=""
    if common:
        intro+="shared vec4 sourceG[100];\nshared uint sourceKey[100];\n"
        extra="sourceG[j]=guide[t]; sourceKey[j]=hitInfo[t].z;"
        load="    vec4 g=sourceG[centre];"
    code=change(code,"""void main() {
    uvec2 pixel=gl_GlobalInvocationID.xy;""",intro+"""void main() {
    uvec2 pixel=gl_GlobalInvocationID.xy;
    ivec2 first=ivec2(gl_WorkGroupID.xy)*8-1;
    for(uint j=gl_LocalInvocationIndex;j<100u;j+=64u) {
        ivec2 pos=clamp(first+ivec2(j%10u,j/10u),ivec2(0),ivec2(frame.film.xy)-1);
        uint t=indexOf(uvec2(pos));
        """+extra+"""
        if(!passthrough(hitInfo[t].z)) {
            vec4 d,s;
            vec2 x;
            separate(t,d,s,x);
            sourceD[j]=d;
            sourceS[j]=s;
            sourceX[j]=x;
        }
    }
    barrier();
    int centre=11+int(gl_LocalInvocationID.x)+10*int(gl_LocalInvocationID.y);""")
    code=change(code,"""    vec4 spec,diff;
    vec2 direct;
    separate(i,diff,spec,direct);""","""    vec4 diff=sourceD[centre],spec=sourceS[centre];
    vec2 direct=sourceX[centre];""")
    code=change(code,"""        vec4 sd,ss;
        vec2 sx;
        separate(j,sd,ss,sx);""","""        int localIndex=centre+x+y*10;
        vec4 sd=sourceD[localIndex],ss=sourceS[localIndex];
        vec2 sx=sourceX[localIndex];""")
    if common:
        code=change(code,"    vec4 g=guide[i];",load)
        code=change(code,"""        vec4 q=guide[j];
        if(hitInfo[j].z!=hit.z""","""        vec4 q=sourceG[centre+x+y*10];
        if(sourceKey[centre+x+y*10]!=hit.z""")
    return code


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("--taps",type=int,nargs=3)
    p.add_argument("--side",type=float,default=.85)
    p.add_argument("--common",action="store_true")
    a=p.parse_args()
    compile_one(a.name,wavelet(a.taps,a.side) if a.taps else staged(a.common))