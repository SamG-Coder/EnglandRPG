use std::{env, path::PathBuf, process::Command};

#[path = "native/generation_sync/build.rs"]
mod generation_sync;

fn main() {
    build_ngx();
    // Track includes as a directory so a new shared GLSL file cannot
    // silently go stale. Only the production entry points are compiled.
    println!("cargo:rerun-if-changed=shaders");
    let out_dir = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    for name in [
        "trace",
        "burn",
        "fire_distribution",
        "fire_samples",
        "fire_reach",
        "cloud_noise",
        "air",
        "clouds",
        "cloud_shadow",
        "breeze",
        "rain_catch",
        "rain_fall",
        "listen",
        "sr_input",
        "rr_input",
        "sr_display",
        "nr_input",
        "nr_output",
        "nr_early",
        "nr_merge",
        "nr_display",
        "resolve",
        "deform",
        "articulate",
        "strands",
        "reproject",
        "atrous",
        "coverage",
        "field_edges",
        "transmission",
        "support",
        "glass_aa",
        "counters",
        "trace_rays",
    ] {
        // The same path tracer as a ray generation shader, for cards that
        // can regroup its rays.
        let (file, options): (_, &[&str]) = if name == "trace_rays" {
            ("trace", &["-fshader-stage=rgen", "-DRAYGEN"])
        } else {
            (name, &[])
        };
        let src = format!("shaders/{file}.comp");
        let plain = out_dir.join(format!("{name}.plain.spv"));
        let out = out_dir.join(format!("{name}.spv"));
        let status = Command::new("glslc")
            .arg("--target-env=vulkan1.2")
            .args(options)
            .args([&src, "-o"])
            .arg(&plain)
            .status()
            .expect("Install the Vulkan SDK with glslc on PATH");
        assert!(status.success(), "compiling {src}");
        // The passes of glslc -O. On the way the largest module takes more
        // numbers than a module may have. In the end it needs few again.
        let status = Command::new("spirv-opt")
            .args(["--target-env=vulkan1.2", "--max-id-bound=16777215"])
            .args(["--strip-debug", "-O", "--compact-ids"])
            .arg(&plain)
            .arg("-o")
            .arg(&out)
            .status()
            .expect("Install spirv-opt from the Vulkan SDK");
        assert!(status.success(), "optimising {src}");
        let status = Command::new("spirv-val")
            .args(["--target-env", "vulkan1.2"])
            .arg(out)
            .status()
            .expect("Install spirv-val from the Vulkan SDK");
        assert!(status.success(), "invalid module from {src}");
    }
}

fn build_ngx() {
    println!("cargo:rustc-check-cfg=cfg(ngx)");
    println!("cargo:rustc-check-cfg=cfg(streamline)");
    println!("cargo:rerun-if-env-changed=DLSS_SDK");
    println!("cargo:rerun-if-env-changed=VULKAN_SDK");
    println!("cargo:rerun-if-changed=native/dlss_bridge.cpp");
    println!("cargo:rerun-if-changed=native/runtime.cpp");
    println!("cargo:rerun-if-changed=native/ngx_image.h");
    println!("cargo:rerun-if-changed=native/neural.cpp");
    println!("cargo:rerun-if-env-changed=STREAMLINE_SDK");
    let Some(root) = env::var_os("DLSS_SDK").map(PathBuf::from).or_else(|| {
        env::var_os("STREAMLINE_SDK").map(|p| PathBuf::from(p).join("external/ngx-sdk"))
    }) else {
        return;
    };
    if env::var("TARGET").as_deref() != Ok("x86_64-pc-windows-msvc") {
        return;
    }
    let include = root.join("include");
    // Standalone NGX and the SDK bundled with Streamline use different layouts.
    let lib = root.join("lib/Windows_x86_64");
    let lib = if lib.join("x64/nvsdk_ngx_d.lib").is_file() {
        lib.join("x64")
    } else {
        lib
    };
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
    if let Some(root) = env::var_os("STREAMLINE_SDK") {
        generation_sync::build(&vulkan.join("Include"));
        // Optional at build time and runtime. No import library is linked,
        // so removing the presentation DLLs leaves reconstruction usable.
        let headers = PathBuf::from(root).join("include");
        println!("cargo:rerun-if-changed={}", headers.display());
        println!("cargo:rerun-if-changed=native/presentation.cpp");
        cc::Build::new()
            .cpp(true)
            .file("native/presentation.cpp")
            .include(headers)
            .include(vulkan.join("Include"))
            .flag("/std:c++17")
            .warnings(false)
            .compile("england_presentation");
        println!("cargo:rustc-cfg=streamline");
    }
    cc::Build::new()
        .cpp(true)
        .file("native/dlss_bridge.cpp")
        .file("native/runtime.cpp")
        .file("native/neural.cpp")
        .include(include)
        .include(vulkan.join("Include"))
        .flag("/std:c++17")
        .warnings(false)
        .compile("england_ngx");
    println!("cargo:rustc-link-search=native={}", lib.display());
    println!("cargo:rustc-link-lib=static=nvsdk_ngx_d");
    for lib in ["wintrust", "crypt32", "version"] {
        println!("cargo:rustc-link-lib={lib}");
    }
    println!("cargo:rustc-cfg=ngx");
}
