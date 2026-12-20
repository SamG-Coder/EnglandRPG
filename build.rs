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
        "rain_catch",
        "rain_fall",
        "listen",
        "sr_input",
        "rr_input",
        "sr_display",
        "nr_input",
        "nr_output",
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
    println!("cargo:rerun-if-changed=shaders/layers.glsl");
    println!("cargo:rerun-if-changed=shaders/water.glsl");
    println!("cargo:rerun-if-changed=shaders/legend.glsl");
    println!("cargo:rerun-if-changed=shaders/display.glsl");
    println!("cargo:rerun-if-changed=shaders/radiance.glsl");
    println!("cargo:rerun-if-changed=shaders/daylight.glsl");
    println!("cargo:rerun-if-changed=shaders/cloud_layer.glsl");
    println!("cargo:rerun-if-changed=shaders/rain.glsl");
    println!("cargo:rerun-if-changed=shaders/hearth.glsl");
    println!("cargo:rerun-if-changed=shaders/fire_grid.glsl");
    println!("cargo:rerun-if-changed=shaders/apertures.glsl");
    println!("cargo:rerun-if-changed=shaders/probes.glsl");
    println!("cargo:rerun-if-changed=shaders/material.glsl");
    println!("cargo:rerun-if-changed=shaders/ground.glsl");
    println!("cargo:rerun-if-changed=shaders/sheet.glsl");
    println!("cargo:rerun-if-changed=shaders/glass.glsl");
    println!("cargo:rerun-if-changed=shaders/dielectric.glsl");
    println!("cargo:rerun-if-changed=shaders/lighting.glsl");
    println!("cargo:rerun-if-changed=shaders/visibility.glsl");
    println!("cargo:rerun-if-changed=shaders/vertex_pages.glsl");
    println!("cargo:rerun-if-changed=shaders/sky_coverage.glsl");
    println!("cargo:rerun-if-changed=shaders/upscale.glsl");
    println!("cargo:rerun-if-changed=shaders/film.glsl");
    println!("cargo:rerun-if-changed=shaders/finish.glsl");
    println!("cargo:rerun-if-changed=shaders/reconstruction.glsl");
}

fn build_ngx() {
    println!("cargo:rustc-check-cfg=cfg(ngx)");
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
