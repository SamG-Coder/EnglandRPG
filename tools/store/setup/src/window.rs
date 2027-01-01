//! What Windows has for this: its own window with a bar, a message, the room on a drive.
use anyhow::{Result, ensure};
use std::{ffi::c_void, os::windows::ffi::OsStrExt, path::Path, ptr::null_mut};

type Any = *mut c_void;

#[repr(C)]
struct Guid(u32, u16, u16, [u8; 8]);

const DIALOG: Guid = Guid(
    0xf8383852,
    0xfcd3,
    0x11d1,
    [0xa6, 0xb9, 0, 0x60, 0x97, 0xdf, 0x5b, 0xd4],
);
const PROGRESS: Guid = Guid(
    0xebbc7c04,
    0x315e,
    0x11d2,
    [0xb6, 0x2f, 0, 0x60, 0x97, 0xdf, 0x5b, 0xd4],
);

/// IProgressDialog, in the order of shlobj_core.h.
#[repr(C)]
struct Calls {
    query: usize,
    add: usize,
    release: unsafe extern "system" fn(Any) -> u32,
    start: unsafe extern "system" fn(Any, Any, Any, u32, Any) -> i32,
    stop: unsafe extern "system" fn(Any) -> i32,
    title: unsafe extern "system" fn(Any, *const u16) -> i32,
    animation: usize,
    cancelled: unsafe extern "system" fn(Any) -> i32,
    progress: usize,
    progress64: unsafe extern "system" fn(Any, u64, u64) -> i32,
    line: unsafe extern "system" fn(Any, u32, *const u16, i32, Any) -> i32,
}

#[link(name = "ole32")]
unsafe extern "system" {
    fn CoInitializeEx(reserved: Any, kind: u32) -> i32;
    fn CoCreateInstance(
        class: *const Guid,
        outer: Any,
        context: u32,
        id: *const Guid,
        out: *mut Any,
    ) -> i32;
}
#[link(name = "user32")]
unsafe extern "system" {
    fn MessageBoxW(owner: Any, text: *const u16, title: *const u16, kind: u32) -> i32;
}
#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetDiskFreeSpaceExW(path: *const u16, free: *mut u64, all: *mut u64, left: *mut u64) -> i32;
}

fn wide(text: &str) -> Vec<u16> {
    text.encode_utf16().chain(Some(0)).collect()
}

/// A message of Windows, with the sign for something that went wrong or without.
pub fn say(text: &str, wrong: bool) {
    let (text, title) = (wide(text), wide("EnglandRPG"));
    let kind = if wrong { 0x10 } else { 0x40 };
    unsafe { MessageBoxW(null_mut(), text.as_ptr(), title.as_ptr(), kind) };
}

/// Bytes that somebody may still write into a folder.
pub fn free(folder: &Path) -> Result<u64> {
    let path: Vec<u16> = folder.as_os_str().encode_wide().chain(Some(0)).collect();
    let mut free = 0;
    let told = unsafe { GetDiskFreeSpaceExW(path.as_ptr(), &mut free, null_mut(), null_mut()) };
    ensure!(told != 0, "{} cannot be reached", folder.display());
    Ok(free)
}

/// The window in which Windows shows how far something is, with a button to stop it.
/// It holds nothing if nobody is to see it.
pub struct Progress(Any);

impl Progress {
    pub fn open(title: &str, seen: bool) -> Result<Self> {
        let mut it = null_mut();
        if seen {
            // Apartment threaded, in this process.
            let made = unsafe {
                CoInitializeEx(null_mut(), 2);
                CoCreateInstance(&DIALOG, null_mut(), 1, &PROGRESS, &mut it)
            };
            ensure!(made >= 0 && !it.is_null(), "Windows gives no window");
        }
        let it = Self(it);
        let title = wide(title);
        it.call(|calls, me| unsafe {
            (calls.title)(me, title.as_ptr());
            // 2: it works out the time that is left by itself.
            (calls.start)(me, null_mut(), null_mut(), 2, null_mut())
        });
        Ok(it)
    }

    fn call(&self, what: impl FnOnce(&Calls, Any) -> i32) -> i32 {
        if self.0.is_null() {
            return 0;
        }
        // The first word of a COM object points to its calls.
        what(unsafe { &**self.0.cast::<*const Calls>() }, self.0)
    }

    pub fn line(&self, text: &str) {
        let text = wide(text);
        self.call(|calls, me| unsafe { (calls.line)(me, 1, text.as_ptr(), 1, null_mut()) });
    }

    pub fn show(&self, done: u64, all: u64) {
        self.call(|calls, me| unsafe { (calls.progress64)(me, done, all) });
    }

    pub fn stopped(&self) -> bool {
        self.call(|calls, me| unsafe { (calls.cancelled)(me) }) != 0
    }
}

impl Drop for Progress {
    fn drop(&mut self) {
        self.call(|calls, me| unsafe {
            (calls.stop)(me);
            (calls.release)(me) as i32
        });
    }
}
