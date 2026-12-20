"""Instrument only the disposable research Studio, after studio.py."""
from pathlib import Path
import argparse
import subprocess
import hashlib

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]/"out/reconstruction"
LAB = OUT/"lab"
SH = LAB/"shaders"
LABEL = "[3] Orthographic - adaptive edges - one pass"

def profile(edit):
    """Give the combined SR evaluation a separate native timestamp.

    The engine's 8-slot counter array has 3 free slots in Quality mode.
    Slot 5 replaces the disabled native coverage counter in this executable.
    """
    edit("src/replay.rs",
         ('            let rgba = r.preview_bytes()?;', '''            if std::env::var_os("LAB_RAW").is_some() {
                let c=r.capture()?;
                let mut stream=new_file(dir,&format!("{index:05}.base"))?;
                stream.write_all(bytemuck::cast_slice(&c.rgb))?;
                r.write_analysis(&mut stream)?;
                stream.flush()?;
                rays=Some(c.counts);
            }
            let rgba = r.preview_bytes()?;'''),
         ("if counters.is_some() && play && r.mode() == crate::dlss::Mode::Reference {",
          "if play && r.mode() == crate::dlss::Mode::Quality {"),
         ('            "coverage",\n            "support",\n            "glass_aa"',
          '            "super_resolution",\n            "unused_6",\n            "unused_7"'))
    edit("src/renderer.rs",
         ("            for (i, code) in [", '''            let trace=if let Ok(name)=std::env::var("LAB_TRACE") {
                ensure!(!name.is_empty() && name.bytes().all(|c| c.is_ascii_alphanumeric() || c==b'_'),"invalid module");
                let file=std::env::current_exe()?.parent().unwrap().join("variants").join(format!("{name}.spv"));
                std::fs::read(file)?
            } else {include_bytes!(concat!(env!("OUT_DIR"), "/trace.spv")).to_vec()};
            for (i, code) in ['''),
         ('                include_bytes!(concat!(env!("OUT_DIR"), "/trace.spv")).as_slice(),',
          '                trace.as_slice(),'),
         ("            if !profiling {\n                self.q.stamp();",
          """            if profiling && self.dlss.is_some() {
                self.q.stamp();
                timed[5] = true;
            } else if !profiling {
                self.q.stamp();"""))


def edge(edit, tune):
    edit("src/viewer.rs", ('[3] Orthographic - base only - one pass', LABEL),
         ('3 Orthographic base', '3 Orthographic edges'))
    if tune:
        # Internal benchmark only. The visible Studio always embeds its module.
        edit("src/dlss/driver.rs",
             ("            for (slot, code) in [", '''            let name = std::env::var("LAB_SHADER")?;
            ensure!(!name.is_empty() && name.bytes().all(|c| c.is_ascii_alphanumeric() || c==b'_'),"bad variant");
            let file = std::env::current_exe()?.parent().unwrap().join("variants").join(format!("{name}.spv"));
            let module = std::fs::read(file)?;
            for (slot, code) in ['''),
             ('include_bytes!(concat!(env!("OUT_DIR"), "/fused3.spv")).as_slice(),','module.as_slice(),'))
    else:
        prepare(SH/"fused3.comp", {})
    # Optional synchronous telemetry after the GPU timing interval. One
    # 32x18 grid of scene-linear RGB means, no unbounded HDR image dump.
    edit("src/renderer/presentation_check.rs",
         ('let [r, g, b, _] = pixel.map(from_half);','let [r, g, b, a] = pixel.map(from_half);'),
         ('b.max(0.) * gain, 1.]);','b.max(0.) * gain, a]);'))
    edit("src/replay.rs",
         ('        let mut rays = None;', '''        let mut rays = None;
        let mut metering = None;'''),
         ('            let rgba = r.preview_bytes()?;', '''            if std::env::var_os("LAB_METRICS").is_some() {
                let hdr = r.presented_hdr()?;
                let mut blocks = vec![[0f64;3];32*18];
                let mut maximum = 0f32;
                let mut probes = 0u64;
                let mut active = 0u64;
                for (y,row) in hdr.chunks_exact(o.width as usize).enumerate() {
                    let v = y*18/o.height as usize;
                    for (x,pixel) in row.iter().enumerate() {
                        let block=&mut blocks[32*v+x*32/o.width as usize];
                        for i in 0..3 {
                            block[i]+=f64::from(pixel[i]);
                            maximum=maximum.max(pixel[i]);
                        }
                        if r.studio==3 {
                            let n=pixel[3] as u64;
                            active+=u64::from(n>0);
                            probes+=n;
                        }
                    }
                }
                metering=Some(json!({"peak":maximum,"sum_rgb":blocks,"probes":probes,"active":active}));
            }
            let rgba = r.preview_bytes()?;'''),
         ('                encoder.set_color(png::ColorType::Rgba);',
          '''                encoder.set_compression(png::Compression::Fast);
                encoder.set_color(png::ColorType::Rgba);'''),
         ('        frames.push(frame);','''        if let Some(data)=metering { frame["meter"]=data; }
        frames.push(frame);'''))


def prepare(dest, defines, source=None):
    src = (HERE/"edges.comp").read_text(encoding="utf8") if source is None else source
    original = (SH/"sr_input.comp").read_text()
    body = original.split("    if(!inBounds(p))return;",1)[1].split("    imageStore(radianceImage",1)[0]
    assert body.count("displayRadiance(i,uvec2(p))")==1
    body = body.replace("displayRadiance(i,uvec2(p))","surfaceRadiance(i,uvec2(p),ray)")
    src = src.replace("// NATIVE_INPUT", body)
    header = "".join(f"#define {k} {v}\n" for k,v in defines.items())
    dest.write_text(src.replace("#version 460\n","#version 460\n"+header),encoding="utf8",newline="\n")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variant")
    parser.add_argument("values", nargs="*")
    args = parser.parse_args()
    if not args.variant.replace("_","").isalnum(): parser.error("bad name")
    folder = OUT/"variants"
    folder.mkdir(exist_ok=True)
    src = folder/(args.variant+".comp")
    spv = src.with_suffix(".spv")
    if spv.exists(): parser.error("choose a fresh label")
    defines = dict(v.split("=",1) for v in args.values)
    prepare(src, defines)
    subprocess.run(["glslc","--target-env=vulkan1.2","-O","-I",SH,src,"-o",spv],check=True)
    subprocess.run(["spirv-val","--target-env","vulkan1.2",spv],check=True)
    print(args.variant, spv.stat().st_size, hashlib.sha256(spv.read_bytes()).hexdigest(), defines)
