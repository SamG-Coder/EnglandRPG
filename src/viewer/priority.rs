//! The cloth of a picture is worked out on all cores, and the card waits for
//! it. If a build or a film that is written in the background takes one of
//! them away for a moment, the whole picture is late by as much.

/// Windows lets this program go before whatever runs in the background.
/// Nothing but speed hangs on it, so it does not matter if that is refused.
#[cfg(windows)]
pub fn goes_first() {
    const ABOVE_NORMAL: u32 = 0x8000;
    unsafe extern "system" {
        fn GetCurrentProcess() -> *mut std::ffi::c_void;
        fn SetPriorityClass(process: *mut std::ffi::c_void, class: u32) -> i32;
    }
    unsafe { SetPriorityClass(GetCurrentProcess(), ABOVE_NORMAL) };
}

#[cfg(not(windows))]
pub fn goes_first() {}

/// The thread that calls this works with what the others leave of the cores.
#[cfg(windows)]
pub fn goes_last() {
    const LOWEST: i32 = -2;
    unsafe extern "system" {
        fn GetCurrentThread() -> *mut std::ffi::c_void;
        fn SetThreadPriority(thread: *mut std::ffi::c_void, priority: i32) -> i32;
    }
    unsafe { SetThreadPriority(GetCurrentThread(), LOWEST) };
}

#[cfg(not(windows))]
pub fn goes_last() {}
