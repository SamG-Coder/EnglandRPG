"""General path-trace scheduling experiments, with the engine descriptor ABI.

No method, input extent, scene type or material type selects a shader.
These are offline, whole-renderer alternatives for matched native profiling.
"""
import argparse
import hashlib
import subprocess

from edge_build import OUT, SH


def change(src,a,b):
    if src.count(a)!=1: raise ValueError(a)
    return src.replace(a,b)


def prepare(keys):
    code=(SH/"trace.comp").read_text()
    if "alias" in keys:
        # i is always the same primary invocation even along a secondary
        # ray or a reflected guide. Avoid repeating the integer division.
        code=change(code,"vec2 p=vec2(i%frame.film.x,i/frame.film.x);","vec2 p=vec2(gl_GlobalInvocationID.xy);")
        code=change(code,'#include "visibility.glsl"',(SH/"visibility.glsl").read_text())
        code=change(code,'#include "material.glsl"',(SH/"material.glsl").read_text())
        code=change(code,"Surface materialAt(Hit h,Vertex a,vec3 d,bool eyeRay,out bool entering,out float roughness) {\n    Vertex b=loadVertex(corner(h.tri,1)), c=loadVertex(corner(h.tri,2));",
             "Surface materialWithVertices(Hit h,Vertex a,Vertex b,Vertex c,vec3 d,bool eyeRay,out bool entering,out float roughness) {")
        code=change(code,"return materialAt(h,a,d,false,entering,roughness);",
                    "return materialWithVertices(h,a,loadVertex(corner(h.tri,1)),loadVertex(corner(h.tri,2)),d,false,entering,roughness);")
        code=change(code,"Surface s=materialAt(h,a,d,liveCamera && level==0u,entering,roughness);",
               """Vertex vb=loadVertex(corner(h.tri,1)),vc=loadVertex(corner(h.tri,2));
        Surface s=materialWithVertices(h,a,vb,vc,d,liveCamera && level==0u,entering,roughness);""")
        code=change(code,"packHalf2x16(chart(h,a))","packHalf2x16(chart(h,a,vb,vc))")
        code=change(code,"vec2 chart(Hit h,Vertex a)","vec2 chart(Hit h,Vertex a,Vertex b,Vertex c)")
        code=change(code,"vec2 uv=h.b.x*a.tex.xy+h.b.y*loadVertex(corner(h.tri,1)).tex.xy+h.b.z*loadVertex(corner(h.tri,2)).tex.xy;",
                    "vec2 uv=h.b.x*a.tex.xy+h.b.y*b.tex.xy+h.b.z*c.tex.xy;")
    if "back" in keys:
        # Exact null event in evaluate. The opaque diffuse term is zero
        # below the geometric normal and the coat requires positive side.
        code=change(code,"            f=evaluate(s,wo,wi,pdf,glossyTerm);\n            if(cl<=0. || pdf<=0. || r<=4.*EPS)continue;",
            """            if(cl<=0. || r<=4.*EPS || (s.transmit==0. && dot(s.ng,wi)<=0.))continue;
            f=evaluate(s,wo,wi,pdf,glossyTerm);
            if(pdf<=0.)continue;""")
    if "compact" in keys:
        code=change(code,"#version 460","#version 460\n#extension GL_EXT_control_flow_attributes : require")
        for token in ("for(uint k=0;k<trials;k++)", "for(uint level=0;level<frame.config.x;level++)",
                      "for(uint s=0;s<(liveCamera?1u:frame.film.w)*branches;s++)"):
            code=change(code,token,"[[dont_unroll]] "+token)
        for token in ("if(frame.streaming.x!=0u && sampleIndex==0u)","if(frame.climate.y>0.)connectFire"):
            code=change(code,token,"[[branch]] "+token)
    if "anchor" in keys:
        # Quality uses opacity-tested SR. The auxiliary chart word is
        # otherwise read only by the separate native coverage pipeline.
        code=change(code,"albedo[i].w=uintBitsToFloat(packHalf2x16(chart(h,a)));",
                  """albedo[i].w=uintBitsToFloat(frame.view.z<0. ?
                (uint(h.tri)^0x3f800000u) : packHalf2x16(chart(h,a)));""")
    if "lut" in keys:
        if "alias" not in keys:
            code=change(code,'#include "visibility.glsl"',(SH/"visibility.glsl").read_text())
        code=change(code,'vec4 fetchMap(uint i,bool colour) {',"""shared float linearChannel[256];
vec4 fetchMap(uint i,bool colour) {""")
        code=change(code,"if(colour)t.rgb=mix(pow((t.rgb+.055)/1.055,vec3(2.4)),t.rgb/12.92,lessThanEqual(t.rgb,vec3(.04045)));",
             """if(colour) {
        uint packed=texels[i];
        t.rgb=vec3(linearChannel[packed&255u],linearChannel[(packed>>8u)&255u],linearChannel[(packed>>16u)&255u]);
    }""")
        code=change(code,'void main(){',"""void main(){
    uint idx=4u*gl_LocalInvocationIndex;
    vec4 v=unpackUnorm4x8(0x03020100u+idx*0x01010101u);
    vec4 t=mix(pow((v+.055)/1.055,vec4(2.4)),v/12.92,lessThanEqual(v,vec4(.04045)));
    for(uint c=0;c<4;c++)linearChannel[idx+c]=t[c];
    barrier();""")
    return code


def embed(edit):
    # Same binding layout, specialization constants, ray budgets and
    # sampling path for all keys. Keep the engine's native control on disk.
    file=SH/"trace_table.comp"
    file.write_text(prepare(["lut"]),encoding="utf8",newline="\n")
    shader=file.with_suffix(".spv")
    subprocess.run(["glslc","--target-env=vulkan1.2","-O","-I",SH,file,"-o",shader],check=True)
    subprocess.run(["spirv-val","--target-env","vulkan1.2",shader],check=True)
    print("Shared texture conversion",hashlib.sha256(shader.read_bytes()).hexdigest())
    edit("src/renderer.rs",
         ('include_bytes!(concat!(env!("OUT_DIR"), "/trace.spv")).as_slice(),',
          'include_bytes!("../shaders/trace_table.spv").as_slice(),'))


def build(name,keys):
    if not name.isalnum(): raise ValueError(name)
    path=OUT/"variants"/(name+".comp")
    shader=path.with_suffix(".spv")
    if shader.exists(): raise ValueError("use a fresh label")
    path.write_text(prepare(keys),encoding="utf8",newline="\n")
    subprocess.run(["glslc","--target-env=vulkan1.2","-O","-I",SH,path,"-o",shader],check=True)
    subprocess.run(["spirv-val","--target-env","vulkan1.2",shader],check=True)
    print(name,keys,shader.stat().st_size,hashlib.sha256(shader.read_bytes()).hexdigest())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("keys",nargs="+",choices=["alias","compact","lut","back","anchor"])
    a=p.parse_args()
    build(a.name,a.keys)
