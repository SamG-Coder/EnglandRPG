"""Native research overlay for camera-only and general rendering trials."""
import argparse
from pathlib import Path
import hashlib, subprocess
from edge_build import OUT, HERE, LAB, SH, prepare as edge_source
from trace_options import change


def camera(edit,tune):
    src=LAB/"src/renderer.rs"
    code=src.read_text(encoding="utf8")
    if tune:
        # Each override preserves descriptors, specialization constants and pass order.
        if "LAB_TRACE" not in code:
            raise ValueError("camera trials require --profile")
        code=change(code,'            for (i, code) in [','''            let choose=|key:&str,stock:&[u8]| -> anyhow::Result<Vec<u8>> {
                if let Ok(name)=std::env::var(key) {
                    ensure!(!name.is_empty() && name.bytes().all(|c| c.is_ascii_alphanumeric() || c==b'_'),"bad override");
                    let file=std::env::current_exe()?.parent().unwrap().join("variants").join(format!("{name}.spv"));
                    Ok(std::fs::read(file)?)
                } else { Ok(stock.to_vec()) }
            };
            let reproject=choose("LAB_REPROJECT",include_bytes!(concat!(env!("OUT_DIR"),"/reproject.spv")))?;
            let wavelet=choose("LAB_WAVELET",include_bytes!(concat!(env!("OUT_DIR"),"/atrous.spv")))?;
            for (i, code) in [''')
        for file,name,count in (("reproject","reproject",1),("atrous","wavelet",3)):
            text='include_bytes!(concat!(env!("OUT_DIR"), "/'+file+'.spv")).as_slice()'
            if code.count(text)!=count: raise ValueError(text)
            code=code.replace(text,name+".as_slice()")
        src.write_text(code,encoding="utf8",newline="\n")
    else:
        from camera_checkpoint import embed
        if "trace_table.spv" not in code: raise ValueError("add --linear-table")
        embed()
        entry='include_bytes!(concat!(env!("OUT_DIR"), "/atrous.spv")).as_slice()'
        if code.count(entry)!=3: raise ValueError("unexpected filter count")
        code=code.replace(entry,'include_bytes!("../shaders/camera_filter.spv").as_slice()')
        src.write_text(code,encoding="utf8",newline="\n")


def compile_shader(src,dest):
    subprocess.run(["glslc","--target-env=vulkan1.2","-O","-I",SH,src,"-o",dest],check=True)
    subprocess.run(["spirv-val","--target-env","vulkan1.2",dest],check=True)
    print(dest.stem, dest.stat().st_size, hashlib.sha256(dest.read_bytes()).hexdigest(),flush=True)


def compile_one(name,code):
    if not name.replace("_","").isalnum(): raise ValueError(name)
    src=OUT/"variants"/f"{name}.comp"
    dest=src.with_suffix(".spv")
    if dest.exists(): raise ValueError("choose a new variant name")
    src.write_text(code,encoding="utf8",newline="\n")
    compile_shader(src,dest)
