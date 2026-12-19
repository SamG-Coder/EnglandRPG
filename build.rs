use std::{env, path::PathBuf, process::Command};

fn main() {
    for name in [
        "trace",
        "resolve",
        "deform",
        "reproject",
        "atrous",
        "coverage",
        "field_edges",
        "transmission",
        "support",
        "glass_aa",
        "counters",
    ] {
        let src = format!("shaders/{name}.comp");
        println!("cargo:rerun-if-changed={src}");
        let out = PathBuf::from(env::var_os("OUT_DIR").unwrap()).join(format!("{name}.spv"));
        let status = Command::new("glslc")
            .args(["--target-env=vulkan1.2", "-O", &src, "-o"])
            .arg(&out)
            .status()
            .expect("Install the Vulkan SDK with glslc on PATH");
        assert!(status.success(), "compiling {src}");
        let status = Command::new("spirv-val")
            .args(["--target-env", "vulkan1.2"])
            .arg(out)
            .status()
            .expect("Install spirv-val from the Vulkan SDK");
        assert!(status.success(), "invalid module from {src}");
    }
    println!("cargo:rerun-if-changed=shaders/frame.glsl");
    println!("cargo:rerun-if-changed=shaders/daylight.glsl");
    println!("cargo:rerun-if-changed=shaders/hearth.glsl");
    println!("cargo:rerun-if-changed=shaders/apertures.glsl");
    println!("cargo:rerun-if-changed=shaders/probes.glsl");
    println!("cargo:rerun-if-changed=shaders/material.glsl");
    println!("cargo:rerun-if-changed=shaders/sheet.glsl");
    println!("cargo:rerun-if-changed=shaders/glass.glsl");
    println!("cargo:rerun-if-changed=shaders/dielectric.glsl");
    println!("cargo:rerun-if-changed=shaders/lighting.glsl");
    println!("cargo:rerun-if-changed=shaders/visibility.glsl");
    println!("cargo:rerun-if-changed=shaders/reconstruction.glsl");
}
