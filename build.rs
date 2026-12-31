use std::{
    env,
    fs::{self, File},
    hash::{DefaultHasher, Hash, Hasher},
    path::{Path, PathBuf},
    process::Command,
    sync::atomic::{AtomicUsize, Ordering},
    time::{Duration, SystemTime},
};

#[path = "native/generation_sync/build.rs"]
mod generation_sync;

fn main() {
    // Windows gives the first thread one megabyte, and Live::create with the
    // whole renderer below it takes nearly all of that.
    if std::env::var("CARGO_CFG_TARGET_ENV").is_ok_and(|env| env == "msvc") {
        println!("cargo:rustc-link-arg-bins=/STACK:8388608");
    }
    build_ngx();
    build_shaders();
}

/// The entry points of the game. The first ones take the compiler longest.
const SHADERS: [&str; 41] = [
    "support",
    "field_edges",
    "trace",
    "trace_rays",
    "coverage",
    "transmission",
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
    "meter",
    "sr_input",
    "rr_input",
    "sr_display",
    "sr_soft",
    "soft_gather",
    "nr_input",
    "nr_output",
    "nr_soft",
    "nr_early",
    "nr_merge",
    "nr_display",
    "resolve",
    "deform",
    "articulate",
    "strands",
    "reproject",
    "atrous",
    "glass_aa",
    "counters",
    "stars",
    "stars_ink",
    "stars_air",
];

/// Every shader is a job of its own, and each core takes the next one.
fn build_shaders() {
    // Track includes as a directory so a new shared GLSL file cannot
    // silently go stale. Only the production entry points are compiled.
    println!("cargo:rerun-if-changed=shaders");
    println!("cargo:rerun-if-env-changed={STORE}");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    // Several checkouts can share what they have translated.
    let store = env::var_os(STORE).map_or_else(|| out.join("shaders"), PathBuf::from);
    fs::create_dir_all(&store).expect("a folder for compiled shaders");
    let version = Command::new("glslc")
        .arg("--version")
        .output()
        .expect("Install the Vulkan SDK with glslc on PATH");
    let jobs = env::var("NUM_JOBS").map_or(1, |n| n.parse().unwrap_or(1));
    let next = AtomicUsize::new(0);
    std::thread::scope(|s| {
        for _ in 0..jobs {
            s.spawn(|| {
                while let Some(name) = SHADERS.get(next.fetch_add(1, Ordering::Relaxed)) {
                    build_shader(name, &version.stdout, &store, &out);
                }
            });
        }
    });
    // Nobody misses what no build has asked for since the day before.
    for file in fs::read_dir(&store).into_iter().flatten().flatten() {
        let used = file.metadata().and_then(|m| m.modified());
        let age = used.ok().and_then(|t| t.elapsed().ok());
        if age.is_some_and(|age| age > Duration::from_hours(24)) {
            let _ = fs::remove_file(file.path());
        }
    }
}

const STORE: &str = "ENGLANDRPG_SHADER_STORE";

/// The passes of glslc -O. On the way the largest module takes more numbers
/// than a module may have. In the end it needs few again.
const OPTIMISER: [&str; 5] = [
    "--target-env=vulkan1.2",
    "--max-id-bound=16777215",
    "--strip-debug",
    "-O",
    "--compact-ids",
];

fn build_shader(name: &str, version: &[u8], store: &Path, out: &Path) {
    // The same path tracer as a ray generation shader, for cards that can
    // regroup its rays.
    let (file, options): (_, &[&str]) = if name == "trace_rays" {
        ("trace", &["-fshader-stage=rgen", "-DRAYGEN"])
    } else {
        (name, &[])
    };
    let options = [&["--target-env=vulkan1.2"], options].concat();
    let file = format!("{file}.comp");
    // Whatever the compiler reads decides whether an earlier module will do.
    let mut hash = DefaultHasher::new();
    (version, &options, OPTIMISER).hash(&mut hash);
    let mut read = vec![file.clone()];
    let mut next = 0;
    while let Some(file) = read.get(next) {
        let text = fs::read_to_string(Path::new("shaders").join(file))
            .unwrap_or_else(|e| panic!("reading {file}: {e}"));
        for line in text.lines() {
            line.hash(&mut hash);
            let Some(rest) = line.trim_start().strip_prefix("#include") else {
                continue;
            };
            let other = rest.split('"').nth(1).expect("a quoted include").to_owned();
            if !read.contains(&other) {
                read.push(other);
            }
        }
        next += 1;
    }
    let kept = store.join(format!("{name}-{:016x}.spv", hash.finish()));
    if !kept.is_file() {
        // Another build may be doing the same. The last one to finish wins.
        let fresh = store.join(format!("{name}-{}.new", std::process::id()));
        let plain = fresh.with_extension("plain");
        let source = Path::new("shaders").join(&file);
        let status = Command::new("glslc")
            .args(&options)
            .arg(&source)
            .arg("-o")
            .arg(&plain)
            .status()
            .expect("Install the Vulkan SDK with glslc on PATH");
        assert!(status.success(), "compiling {name}");
        let status = Command::new("spirv-opt")
            .args(OPTIMISER)
            .arg(&plain)
            .arg("-o")
            .arg(&fresh)
            .status()
            .expect("Install spirv-opt from the Vulkan SDK");
        assert!(status.success(), "optimising {name}");
        fs::remove_file(plain).expect("removing a plain shader");
        let status = Command::new("spirv-val")
            .args(["--target-env", "vulkan1.2"])
            .arg(&fresh)
            .status()
            .expect("Install spirv-val from the Vulkan SDK");
        assert!(status.success(), "invalid module from {name}");
        fs::rename(&fresh, &kept).expect("keeping a compiled shader");
    } else if let Ok(kept) = File::options().write(true).open(&kept) {
        let _ = kept.set_modified(SystemTime::now());
    }
    fs::copy(&kept, out.join(format!("{name}.spv"))).expect("copying a compiled shader");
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
