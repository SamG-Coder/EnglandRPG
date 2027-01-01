//! Optional local neural rendering runtime. Detection is separate from
//! feature creation and never changes the search path used by NGX.
use std::path::{Path, PathBuf};

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum Runtime {
    #[default]
    Missing,
    Unverified,
    Signed([u16; 4]),
}

#[cfg(ngx)]
pub fn inspect(path: &Path) -> Runtime {
    use std::os::windows::ffi::OsStrExt;
    unsafe extern "C" {
        fn er_nvidia_version(path: *const u16, version: *mut u16) -> bool;
    }
    if !path.is_file() {
        return Runtime::Missing;
    }
    let wide = path
        .as_os_str()
        .encode_wide()
        .chain(Some(0))
        .collect::<Vec<_>>();
    let mut version = [0; 4];
    if unsafe { er_nvidia_version(wide.as_ptr(), version.as_mut_ptr()) } {
        Runtime::Signed(version)
    } else {
        Runtime::Unverified
    }
}

#[cfg(not(ngx))]
pub fn inspect(_: &Path) -> Runtime {
    Runtime::Missing
}

/// Where somebody says that it is, or beside the other libraries of a game that
/// has all of them with it, or where it is built.
pub fn neural_file() -> PathBuf {
    let named = std::env::var_os("ENGLANDRPG_DLSSNR").map(PathBuf::from);
    let beside = || {
        let program = std::env::current_exe().ok()?;
        let file = program.with_file_name("dlss").join("nvngx_dlssnr.dll");
        file.is_file().then_some(file)
    };
    let built = || r"C:\DLSS5infy\build\bin\Release\nvngx_dlssnr.dll".into();
    named.or_else(beside).unwrap_or_else(built)
}

pub fn neural_rendering() -> Runtime {
    static STATUS: std::sync::OnceLock<Runtime> = std::sync::OnceLock::new();
    *STATUS.get_or_init(|| {
        let state = inspect(&neural_file());
        println!("NVIDIA Neural Rendering runtime   {state:?}");
        state
    })
}
