use std::{env, path::PathBuf, process::Command};

fn main() {
    build_ngx();
    for name in [
        "trace",
        "burn",
        "fire_distribution",
        "fire_samples",
        "cloud_noise",
        "air",
        "clouds",
        "cloud_shadow",
        "breeze",
        "sr_input",
        "sr_display",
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
        compile(name, name, None);
    }
    compile("reconstruction/perspective", "perspective", None);
    compile("reconstruction/orthographic", "orthographic", None);
    compile(
        "reconstruction/orthographic",
        "adaptive",
        Some("ADAPTIVE_EDGES"),
    );
    compile(
        "reconstruction/orthographic",
        "camera_reconstruction",
        Some("CAMERA_RECONSTRUCTION"),
    );
    compile("trace", "camera_trace", Some("CAMERA_RECONSTRUCTION"));
    compile("atrous", "camera_atrous", Some("CAMERA_RECONSTRUCTION"));
    // Includes are shared by several entries. Track additions as well as edits.
    println!("cargo:rerun-if-changed=shaders");
}

fn compile(source: &str, name: &str, variant: Option<&str>) {
    let src = format!("shaders/{source}.comp");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap()).join(format!("{name}.spv"));
    let mut compiler = Command::new("glslc");
    if let Some(flag) = variant {
        compiler.arg(format!("-D{flag}=1"));
    }
    let status = compiler
        .args(["--target-env=vulkan1.2", "-O", "-Ishaders", &src, "-o"])
        .arg(&out)
        .status()
        .expect("Install the Vulkan SDK with glslc on PATH");
    assert!(status.success(), "compiling {src} for {name}");
    let status = Command::new("spirv-val")
        .args(["--target-env", "vulkan1.2"])
        .arg(out)
        .status()
        .expect("Install spirv-val from the Vulkan SDK");
    assert!(status.success(), "invalid {name} module from {src}");
}

fn build_ngx() {
    println!("cargo:rustc-check-cfg=cfg(ngx)");
    println!("cargo:rerun-if-env-changed=DLSS_SDK");
    println!("cargo:rerun-if-env-changed=VULKAN_SDK");
    println!("cargo:rerun-if-changed=native/dlss_bridge.cpp");
    let Some(root) = env::var_os("DLSS_SDK").map(PathBuf::from) else {
        return;
    };
    if env::var("TARGET").as_deref() != Ok("x86_64-pc-windows-msvc") {
        return;
    }
    let include = root.join("include");
    let lib = root.join("lib/Windows_x86_64/x64");
    assert!(
        include.join("nvsdk_ngx_helpers_vk.h").is_file() && lib.join("nvsdk_ngx_d.lib").is_file(),
        "DLSS_SDK must contain NVIDIA's Vulkan headers and Windows x64 NGX development library"
    );
    println!("cargo:rerun-if-changed={}", include.display());
    println!(
        "cargo:rerun-if-changed={}",
        lib.join("nvsdk_ngx_d.lib").display()
    );
    let vulkan = PathBuf::from(env::var_os("VULKAN_SDK").expect("Vulkan SDK required for NGX"));
    cc::Build::new()
        .cpp(true)
        .file("native/dlss_bridge.cpp")
        .include(include)
        .include(vulkan.join("Include"))
        .flag("/std:c++17")
        .warnings(false)
        .compile("england_ngx");
    println!("cargo:rustc-link-search=native={}", lib.display());
    println!("cargo:rustc-link-lib=static=nvsdk_ngx_d");
    println!("cargo:rustc-cfg=ngx");
}
