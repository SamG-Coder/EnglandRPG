"""Shader experiments for the single-dispatch orthographic camera pass."""
from camera_build import HERE, OUT, change, edge_source, compile_shader


def kernel(**options):
    src=(HERE/"edges.comp").read_text(encoding="utf8")
    taps=options.pop("static",4)
    src=change(src,"leaf?LEAF_COUNT:4",f"leaf?LEAF_COUNT:{taps}")
    if options.pop("stable",False):
        # Accumulate radiance at the previous output pixel's continuous
        # location. Carry motion from the moving silhouette only if visible.
        src=change(src,"vec2 prevPos=vec2(p)+motion/ratio;", """vec2 prevPos=vec2(p)+motion/ratio;
    if(frame.weather.w==0. && (flags&(LEAF|RIGID|GLASS))==0u) {
        vec3 ray=frame.forward.xyz+uv.x*frame.right.xyz-uv.y*frame.up.xyz;
        float z=edge?front:center;
        vec3 world=ray+(frame.eye.xyz-frame.oldEye.xyz)*(z/.015);
        vec2 prevUV=vec2(dot(world,frame.oldRight.xyz)/dot(frame.oldRight.xyz,frame.oldRight.xyz),
                         -dot(world,frame.oldUp.xyz)/dot(frame.oldUp.xyz,frame.oldUp.xyz))/
                         max(1.e-6,dot(world,frame.oldForward.xyz));
        vec2 corrected=(prevUV+1.)*(.5*vec2(extent))-.5;
        // Keep virtual, wind and articulated paths on their own vectors.
        if(length(corrected-prevPos)<.25)prevPos=corrected;
    }""")
    if options.pop("flat",False):
        src=change(src,"if(spread>.42)cap=min(cap,edge?1.35:.85);",
                   "if(spread>.42)cap=min(cap,edge?1.35:.85);\n    else mass=clamp(mass,.125,.45);")
    if options.pop("clip",False):
        src=change(src,"if(confidence<.02)now=wide;",
                   """now=mix(wide,now,smoothstep(.01,.5,confidence));""")
    if options.pop("feedback",False):
        # Reconstruct the old image where the jittered sensor actually sampled
        # it. Back-project the innovation at the sensor, retaining output detail.
        src=change(src,"    if(frame.mode.y!=0u && travel>.015) {",
                   "    if(frame.mode.y!=0u) {")
        src=change(src,"        priorFilm[gl_LocalInvocationIndex]=prior(clamp(ivec2(round(oldXY)),ivec2(0),extent-1)).rgb;", """        ivec2 ij=ivec2(floor(oldXY));
        vec2 t=fract(oldXY);
        ivec4 side=clamp(ij.xyxy+ivec4(0,0,1,1),ivec4(0),extent.xyxy-1);
        vec3 a=mix(prior(side.xy).rgb,prior(side.zy).rgb,t.x);
        vec3 b=mix(prior(side.xw).rgb,prior(side.zw).rgb,t.x);
        priorFilm[gl_LocalInvocationIndex]=mix(a,b,t.y);""")
        src=change(src,"    float mass=0.,total=0.,spread=0.;",
                   "    float mass=0.,total=0.,spread=0.;\n    vec3 predicted=vec3(0.);")
        src=change(src,"        sum+=color*w; mass+=w;", """        sum+=color*w; mass+=w;
        if(frame.mode.y!=0u)predicted+=priorFilm[slot]*w;""")
        src=change(src,"    int fired=0;", """    if(confidence>.02 && travel<.1 && (flags&(GLASS|LEAF|RIGID))==0u) {
        vec3 errorNow=now-predicted/max(mass,.00001);
        vec3 estimate=clamp(old.rgb+errorNow,lo,hi);
        float amount=FEEDBACK*(1.-smoothstep(.1,.6,spread))*
                     smoothstep(.02,.5,confidence)*min(1.,mass/(mass+confidence));
        rgb+=amount*(estimate-now);
    }
    int fired=0;""")
    if options.pop("layers",False):
        src=change(src,"vec4 cubic(float t) {",(HERE/"camera_layers.glsl").read_text()+"\nvec4 cubic(float t) {")
        src=change(src,"float d=uintBitsToFloat(previous(p).x);","float d=unpackHalf2x16(previous(p).x).x;")
        src=change(src,"    int fired=0;", """    int fired=0;
    vec3 layer0=rgb;
    vec3 layer1=vec3(0.);
    float depth1=-1.;
    uint tag1=0u;""")
        src=change(src,"        vec3 resolved=(c0*float(a)", """        if(outline && !mobile && !leaf && (flags&GLASS)==0u) {
            float reuse=HOLD*(1.-smoothstep(.0,.15,travel));
            int alt=locationOf(otherCoord);
            depth1=tile[alt].w;
            tag1=otherKey;
            layer0=c0=layerSample(c0,vec2(p)+mv/ratio,extent,center,key,reuse);
            layer1=c1=layerSample(c1,vec2(p)+velocities[alt]/ratio,extent,depth1,tag1,reuse);
        }
        vec3 resolved=(c0*float(a)""")
        src=change(src,"uvec4 tag=uvec4(floatBitsToUint(center),0u,0u,0u);","uvec4 tag=layerRecord(center,key,layer0,depth1,tag1,layer1);")
    active=options.pop("shade",0)
    if active:
        # Select the hit that actually covered the centre of a boundary
        # footprint. Its demodulated bounce is reused within the same layer.
        src=change(src,"if((selected&RIGID)!=0u && dot(offset,offset)<best) {",
            """if(((selected&RIGID)!=0u || (!mobile && !leaf && selected!=0u &&
               (selected&(LAMP|GLASS))==0u)) && dot(offset,offset)<best) {""")
        src=change(src,"        if(best<1. && frame.daylight.w==0.) {","        if(mobile && best<1. && frame.daylight.w==0.) {")
        src=change(src,"            float reuse=HOLD*(1.-smoothstep(.0,.15,travel));",f"""            float reuse=HOLD*(1.-smoothstep(.0,.15,travel));
            if(best<1. && frame.daylight.w==0.) {{
                uint donor=indexOf(uvec2(own?q:otherCoord));
                vec3 backup=own?c0:c1;
                vec3 estimate=shadeMotion(sampleHit,sampleDir,donor,backup,at);
                if(own)c0=mix(c0,estimate,{float(active)});
                else c1=mix(c1,estimate,{float(active)});
            }}""")
    if options.pop("triple",False):
        src=change(src,"        if(outline && !mobile && !leaf && (flags&GLASS)==0u) {","""        if(outline && !mobile && !leaf && (flags&GLASS)==0u) {
            // Mixed footprints may contain more than two surfaces. Keep
            // the alternate donor on the nearest identified part.
            vec4 matched=vec4(0.);
            for(int dy=-1;dy<=1;dy++)for(int dx=-1;dx<=1;dx++) {
                ivec2 v=clamp(q+ivec2(dx,dy),ivec2(0),last);
                int ii=locationOf(v);
                if(surfaceID[ii]!=otherKey)continue;
                vec2 o=vec2(v)-at;
                matched+=vec4(tile[ii].rgb,1.)*exp2(-3.7*dot(o,o));
            }
            c1=matched.rgb/max(matched.a,.000001);""")
    if options.pop("surface",False):
        src=change(src,"shared vec4 tile[64];",(HERE/"camera_surface.glsl").read_text()+"\nshared vec4 tile[64];")
        first=src.index("    if(moving && frame.mode.w==0u && key!=0u")
        last=src.index("\n#endif",first)
        src=src[:first]+"""    float contrast=luma(rich-pale)/(.015+luma(rich));
    if(frame.mode.w==0u && key!=0u && (flags&(GLASS|RIGID|LEAF|LAMP))==0u &&
       otherR2>=1.6 && contrast>CONTRAST && frame.film.z<64u) {
        uint donor=indexOf(uvec2(q));
        vec2 path=unpackHalf2x16(hitInfo[donor].w);
        vec3 rho;
        vec3 ray=frame.forward.xyz+uv.x*frame.right.xyz-uv.y*frame.up.xyz;
        if(path.y<.45 && samplePigment(donor,key,axis,ray,extent,rho)) {
            vec3 chroma=clamp((rho+.009)/(dye/total+.009),vec3(.20),vec3(5.));
            vec3 tint=max(vec3(0.),wide-ping[donor].specular.rgb);
            vec3 recovered=clamp(wide+(chroma-1.)*tint,lo*.70,hi*1.32);
            float weight=INK*smoothstep(.20,.40,path.x)*smoothstep(CONTRAST,CONTRAST+.12,contrast);
            rgb=mix(rgb,recovered,weight);
        }
    }"""+src[last:]
    if options.pop("smooth_surface",False):
        src=change(src,"            rgb=mix(rgb,recovered,weight);","""            float historyStrength=confidence/(confidence+FRESH);
            rgb=mix(rgb,mix(recovered,old.rgb,historyStrength),weight);""")
    if options.pop("table",False):
        src=change(src,'#include "visibility.glsl"',"""#include "visibility.glsl"
shared float linearMap[256];
vec3 readRGB(uint i) {
    uint packed=texels[i];
    return vec3(linearMap[packed&255u],linearMap[(packed>>8u)&255u],linearMap[(packed>>16u)&255u]);
}
vec3 samplePigmentRGB(Footprint fp) {
    return mix(mix(readRGB(fp.taps.x),readRGB(fp.taps.y),fp.f.x),
               mix(readRGB(fp.taps.z),readRGB(fp.taps.w),fp.f.x),fp.f.y);
}""")
        src=change(src,"samplePlane(footprint(chart),0u,true).rgb","samplePigmentRGB(footprint(chart))")
        src=change(src,"    barrier();","""    uint idx=4u*gl_LocalInvocationIndex;
    vec4 v=unpackUnorm4x8(0x03020100u+idx*0x01010101u);
    vec4 t=mix(pow((v+.055)/1.055,vec4(2.4)),v/12.92,lessThanEqual(v,vec4(.04045)));
    for(uint c=0;c<4;c++)linearMap[idx+c]=t[c];
    barrier();""")
    if options.pop("rooks",False):
        from coverage_pattern import pattern
        # Orthographic visibility is evaluated on stratified low-discrepancy
        # display footprints. Keep the transport's NEE pattern separate.
        patterns=[]
        for size in sorted({8,12,16,taps}):
            pairs=pattern(size)
            decl=",".join("vec2(%d,%d)"%xy for xy in pairs)
            patterns.append(f"    if(n=={size}){{const vec2 p[{size}]=vec2[{size}]({decl}); return (p[i]+.5)/float(n)-.5;}}")
        src=change(src,"#if LIGHTS > 0\n#include",
                   "vec2 footprintLocation(int i,int n) {\n"+"\n".join(patterns)+"\n    return pointInPixel(i,n);\n}\n#if LIGHTS > 0\n#include")
        src=change(src,"vec2 offset=pointInPixel(i,n);","vec2 offset=footprintLocation(i,n);")
    if options.pop("taper",False):
        src=change(src,"if(outline)rgb=mix(rgb,resolved,leaf?LEAF_MIX:(mobile?1.:STATIC_MIX));","""if(outline) {
            float full=a==n?1.-smoothstep(.65,1.6,otherR2):1.;
            rgb=mix(rgb,resolved,leaf?LEAF_MIX:(mobile?1.:STATIC_MIX*mix(.30,1.,full)));
        }""")
    if options.pop("dual",False):
        src=change(src,"        Hit sampleHit;", """        Hit sampleHit,hit0,hit1;
        vec3 dir0=axis,dir1=axis;
        vec2 nearest=vec2(10.);""")
        src=change(src,"            if(((selected&RIGID)!=0u || (!mobile && !leaf && selected!=0u &&\n               (selected&(LAMP|GLASS))==0u)) && dot(offset,offset)<best) {",
            """            float r2=dot(offset,offset);
            if(!mobile && !leaf && selected!=0u && (selected&(LAMP|GLASS))==0u) {
                if(selected==key && r2<nearest.x){nearest.x=r2;hit0=hit;dir0=dir;}
                if(selected==otherKey && r2<nearest.y){nearest.y=r2;hit1=hit;dir1=dir;}
            }
            if((selected&RIGID)!=0u && r2<best) {""")
        start=src.index("            if(best<1. && frame.daylight.w==0.) {")
        end=src.index("            int alt=locationOf",start)
        src=src[:start]+"""            [[dont_unroll]] for(int layer=0;layer<2;layer++) {
                if(nearest[layer]>=1. || frame.daylight.w!=0.)continue;
                bool first=layer==0;
                uint donor=indexOf(uvec2(first?q:otherCoord));
                vec3 backup=first?c0:c1;
                vec3 estimate=shadeMotion(first?hit0:hit1,first?dir0:dir1,donor,backup,at);
                if(first)c0=estimate;else c1=estimate;
            }
"""+src[end:]
    if options: raise ValueError(options)
    return src


def test(name,params="",**options):
    if not name.isalnum(): raise ValueError(name)
    src=OUT/"variants"/f"{name}.comp"
    dest=src.with_suffix(".spv")
    if dest.exists(): raise ValueError(name)
    edge_source(src,dict(v.split("=",1) for v in params.split()),kernel(**options))
    compile_shader(src,dest)


if __name__=="__main__":
    test("camA","STATIC_MIX=1.",static=8)
    test("camB","STATIC_MIX=.0",static=4)
    test("camC","STATIC_MIX=.87 CAMASS=3.4 TENSION=.94 WIDTH=11.",static=8,stable=True,clip=True)
    test("camD","STATIC_MIX=.90 CAMASS=1.5 TENSION=.92 WIDTH=8.5 BOOST=.15",static=8,stable=True)
    test("camE","STATIC_MIX=.95 CAMASS=4.5 TENSION=.93 WIDTH=17. BOOST=.20",static=8,stable=True,clip=True)
    test("camF","STATIC_MIX=.95 CAMASS=3.5 TENSION=1.03 WIDTH=13.",static=8,stable=True,flat=True,clip=True)