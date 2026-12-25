//! The cloth of a picture is worked out on all cores, and the card waits for
//! it. If a build or a film that is written in the background takes one of
//! them away for a moment, the whole picture is late by as much.

/// Windows lets this program go before whatever runs in the background, and
/// the thread that calls this before the others of the program. While all
/// cores work on the clothes, it would lose its own to one of them for a whole
/// picture. Nothing but speed hangs on it, so it does not matter if that is
/// refused.
#[cfg(windows)]
pub fn goes_first() {
    use std::ffi::c_void;
    const PROGRAM: u32 = 0x8000;
    const THREAD: i32 = 1;
    unsafe extern "system" {
        fn GetCurrentProcess() -> *mut c_void;
        fn GetCurrentThread() -> *mut c_void;
        fn SetPriorityClass(process: *mut c_void, class: u32) -> i32;
        fn SetThreadPriority(thread: *mut c_void, priority: i32) -> i32;
    }
    unsafe {
        SetPriorityClass(GetCurrentProcess(), PROGRAM);
        SetThreadPriority(GetCurrentThread(), THREAD);
    }
}

#[cfg(not(windows))]
pub fn goes_first() {}
