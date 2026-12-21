//! Build a private Vulkan explicit layer beside the Streamline-enabled
//! executable. There is no system registration, installer or driver change.
use std::{
    env, fs,
    path::{Path, PathBuf},
};

pub fn build(vulkan: &Path) {
    println!("cargo:rerun-if-changed=native/generation_sync");
    let source =
        PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap()).join("native/generation_sync");
    let obj = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    // Cargo supplies <profile>/build/<package-id>/out for build products.
    let dir = obj.ancestors().nth(3).unwrap().join("fg-sync");
    fs::create_dir_all(&dir).expect("create local generation support directory");
    let mut compiler = cc::Build::new().cpp(true).get_compiler().to_command();
    let status = compiler
        .current_dir(&obj)
        .args([
            "/nologo",
            "/std:c++17",
            "/EHsc",
            "/O2",
            "/MD",
            "/LD",
            "/W4",
            "/I",
        ])
        .arg(vulkan)
        .arg(source.join("layer.cpp"))
        .arg("/link")
        .arg("/EXPORT:vkNegotiateLoaderLayerInterfaceVersion")
        .arg(format!(
            "/OUT:{}",
            dir.join("er_generation_sync.dll").display()
        ))
        .arg("/IMPLIB:er_generation_sync.lib")
        .status()
        .expect("MSVC is required for generation synchronization");
    assert!(
        status.success(),
        "failed to build generation synchronization"
    );
    fs::copy(
        source.join("layer.json"),
        dir.join("er_generation_sync.json"),
    )
    .expect("stage the explicit Vulkan layer manifest");
}
