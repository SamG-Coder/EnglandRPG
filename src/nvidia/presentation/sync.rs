//! Compatibility contract for one Streamline / DLSS-G pair on Windows.
//! This process adds a private explicit layer just while creating its
//! Vulkan instance. Other applications and system layer settings are untouched.
use anyhow::{Context, Result, ensure};
use ash::{ext, khr};
use std::{
    env,
    ffi::{CStr, OsString},
    os::windows::ffi::OsStrExt,
    path::PathBuf,
};

unsafe extern "C" {
    fn er_sl_sync(library: *const u16, enabled: bool) -> bool;
}

pub(crate) struct Sync {
    directory: PathBuf,
    module: Vec<u16>,
}

impl Sync {
    pub fn for_runtime(versions: [[u16; 4]; 4]) -> Result<Option<Self>> {
        const SL: [u16; 4] = [2, 14, 16, 0];
        if versions != [SL, SL, SL, [310, 9, 16, 0]] {
            return Ok(None);
        }
        let directory = env::current_exe()?.with_file_name("fg-sync");
        let module = directory.join("er_generation_sync.dll");
        ensure!(
            module.is_file() && directory.join("er_generation_sync.json").is_file(),
            "missing Vulkan generation support files in {}",
            directory.display()
        );
        Ok(Some(Self {
            directory,
            module: module.as_os_str().encode_wide().chain(Some(0)).collect(),
        }))
    }

    pub fn enable(&self, active: bool) -> Result<()> {
        ensure!(
            unsafe { er_sl_sync(self.module.as_ptr(), active) },
            "Vulkan generation support layer did not initialize"
        );
        Ok(())
    }

    pub fn register(
        &self,
        layers: &mut Vec<*const i8>,
        extensions: &mut Vec<*const i8>,
    ) -> Result<LayerPath> {
        let guard = LayerPath::prepend(&self.directory)?;
        // Validation must see every command we issue, including the added
        // barriers. The loader places the first enabled layer outermost.
        layers.push(c"VK_LAYER_ENGLANDRPG_generation_sync".as_ptr());
        for ext in [
            ext::debug_utils::NAME,
            khr::get_surface_capabilities2::NAME,
            ext::surface_maintenance1::NAME,
        ] {
            if !extensions
                .iter()
                .any(|&p| unsafe { CStr::from_ptr(p) } == ext)
            {
                extensions.push(ext.as_ptr());
            }
        }
        Ok(guard)
    }
}

pub(crate) struct LayerPath {
    key: &'static str,
    old: Option<OsString>,
}
impl LayerPath {
    fn prepend(path: &std::path::Path) -> Result<Self> {
        // VK_LAYER_PATH, when supplied by a developer, takes precedence.
        let key = if env::var_os("VK_LAYER_PATH").is_some() {
            "VK_LAYER_PATH"
        } else {
            "VK_ADD_LAYER_PATH"
        };
        let old = env::var_os(key);
        let mut dirs = vec![path.to_path_buf()];
        if let Some(previous) = &old {
            dirs.extend(env::split_paths(previous));
        }
        let joined = env::join_paths(dirs).context("Vulkan layer path")?;
        // This module compiles only on Windows, where the process environment
        // APIs are thread-safe. The viewer creates one instance on its UI thread.
        unsafe { env::set_var(key, joined) };
        Ok(Self { key, old })
    }
}
impl Drop for LayerPath {
    fn drop(&mut self) {
        unsafe {
            if let Some(old) = &self.old {
                env::set_var(self.key, old);
            } else {
                env::remove_var(self.key);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn unrelated_driver_or_plugin_versions_do_not_request_the_layer() {
        let sl = [2, 14, 16, 0];
        for i in 0..4 {
            let mut versions = [sl, sl, sl, [310, 9, 16, 0]];
            versions[i][2] += 1;
            assert!(Sync::for_runtime(versions).unwrap().is_none());
        }
    }
}
