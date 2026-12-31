//! When the game stops by a mistake of its own. The reason is written down
//! beside the saved games, and whoever plays hears of it in plain words.
use crate::viewer::preferences;
use anyhow::{Result, anyhow};
use std::{
    cell::Cell,
    fs::{self, OpenOptions},
    io::Write,
    panic::{self, AssertUnwindSafe},
    path::Path,
    sync::atomic::{AtomicBool, Ordering},
    thread,
};

const FILE: &str = "crash.txt";
static ANEW: AtomicBool = AtomicBool::new(true);

thread_local! {
    /// This thread has just written down a mistake of its own. To Windows the
    /// panic that follows is an exception like that of any library.
    static TOLD: Cell<bool> = const { Cell::new(false) };
}

/// Every mistake is written down from now on. It does not have to end the
/// game: a few are expected, and what they spoil is done in another way.
pub fn listen() {
    #[cfg(windows)]
    native::falls();
    let usual = panic::take_hook();
    panic::set_hook(Box::new(move |mistake| {
        crate::pad::stop();
        usual(mistake);
        let who = thread::current();
        let line = format!("{}: {mistake}", who.name().unwrap_or("a thread"));
        let anew = ANEW.swap(false, Ordering::AcqRel);
        if let Ok(folder) = preferences::folder() {
            let _ = write(&folder, &line, anew);
        }
        TOLD.set(true);
    }));
}

/// One mistake often leads to others, so what this run has written stays.
fn write(folder: &Path, line: &str, anew: bool) -> Result<()> {
    fs::create_dir_all(folder)?;
    let mut how = OpenOptions::new();
    how.create(true).write(true).truncate(anew).append(!anew);
    let mut file = how.open(folder.join(FILE))?;
    writeln!(file, "EnglandRPG {}, {line}", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}

/// Runs the game. A mistake that ends it is told like any other reason.
pub fn watch(play: impl FnOnce() -> Result<()>) -> Result<()> {
    panic::catch_unwind(AssertUnwindSafe(play)).unwrap_or_else(|_| Err(anyhow!(stopped())))
}

fn stopped() -> String {
    let place = preferences::folder().map(|it| it.join(FILE).display().to_string());
    let place = place.unwrap_or_else(|_| FILE.into());
    format!(
        "The game had to stop because of a mistake in it. The village is saved every few minutes, so little is lost. What went wrong is written in {place}"
    )
}

#[cfg(windows)]
mod native {
    use super::*;
    use std::{
        ffi::c_void,
        os::windows::ffi::OsStrExt,
        ptr::{null, null_mut},
        sync::{OnceLock, atomic::AtomicU32},
    };

    // Only the first fields of the Windows exception record are needed.
    #[repr(C)]
    struct Fault {
        code: u32,
        flags: u32,
        inner: *const Fault,
        at: *const c_void,
    }
    type Handler = unsafe extern "system" fn(*const *const Fault) -> i32;
    type Handle = *mut c_void;

    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn SetUnhandledExceptionFilter(filter: Handler) -> *mut c_void;
        fn AddVectoredExceptionHandler(first: u32, handler: Handler) -> Handle;
        fn RtlCaptureStackBackTrace(
            skip: u32,
            max: u32,
            into: *mut *const c_void,
            hash: *mut u32,
        ) -> u16;
        fn GetModuleHandleExW(flags: u32, at: *const c_void, module: *mut Handle) -> i32;
        fn GetModuleFileNameW(module: Handle, into: *mut u16, max: u32) -> u32;
        fn CreateFileW(
            path: *const u16,
            access: u32,
            share: u32,
            security: Handle,
            creation: u32,
            flags: u32,
            template: Handle,
        ) -> Handle;
        fn WriteFile(
            file: Handle,
            data: *const u8,
            size: u32,
            written: *mut u32,
            overlap: Handle,
        ) -> i32;
        fn CloseHandle(handle: Handle) -> i32;
        fn GetStdHandle(which: u32) -> Handle;
        fn GetConsoleCP() -> u32;
    }
    #[link(name = "user32")]
    unsafe extern "system" {
        fn MessageBoxW(owner: Handle, text: *const u16, title: *const u16, kind: u32) -> i32;
    }

    static PATH: OnceLock<Vec<u16>> = OnceLock::new();
    static NOTICE: OnceLock<(Vec<u16>, Vec<u16>)> = OnceLock::new();

    fn show(has_args: bool, heard: bool, console: bool) -> bool {
        !has_args && !heard && !console
    }

    // The heap and the locks of the standard streams may be in trouble by then.
    pub(super) fn falls() {
        if cfg!(test) {
            return;
        }
        if let Ok(folder) = preferences::folder() {
            let _ = fs::create_dir_all(&folder);
            let file = folder.join(FILE);
            let _ = PATH.set(file.as_os_str().encode_wide().chain([0]).collect());
        }
        if show(
            std::env::args_os().len() > 1,
            crate::title::screen::is_heard(),
            // A console may still be attached with its error stream closed.
            unsafe { GetConsoleCP() != 0 },
        ) {
            let wide = |s: &str| s.encode_utf16().chain([0]).collect();
            let _ = NOTICE.set((wide(&stopped()), wide("EnglandRPG")));
        }
        unsafe {
            SetUnhandledExceptionFilter(fell);
            AddVectoredExceptionHandler(0, thrown);
        }
    }

    fn library(at: *const c_void, name: &mut [u16]) -> Option<(&[u16], usize)> {
        const FROM_ADDRESS_UNCHANGED: u32 = 4 | 2;
        let mut module = null_mut();
        unsafe {
            if at.is_null() || GetModuleHandleExW(FROM_ADDRESS_UNCHANGED, at, &mut module) == 0 {
                return None;
            }
            let n = GetModuleFileNameW(module, name.as_mut_ptr(), name.len() as u32) as usize;
            if n == 0 || n >= name.len() {
                return None;
            }
            Some((name.get(..n)?, (at as usize).checked_sub(module as usize)?))
        }
    }

    fn place(out: &mut impl Write, at: *const c_void) -> std::io::Result<()> {
        if let Some((path, offset)) = library(at, &mut [0; 512]) {
            let name = path
                .rsplit(|&c| c == b'\\' as u16)
                .next()
                .unwrap_or_default();
            for c in char::decode_utf16(name.iter().copied()) {
                write!(out, "{}", c.unwrap_or(char::REPLACEMENT_CHARACTER))?;
            }
            write!(out, " + {offset:#x}")
        } else {
            write!(out, "{at:p}, outside of every library")
        }
    }

    // A C++ throw may end the process before the last handler gets a turn.
    // Pass over the runtime and what Windows catches for itself.
    fn origin(steps: &[*const c_void]) -> Option<*const c_void> {
        const RUNTIME: [&str; 6] = [
            "ntdll.dll",
            "kernelbase.dll",
            "ucrtbase.dll",
            "msvcrt.dll",
            "msvcp140.dll",
            "vcruntime140.dll",
        ];
        let same = |a: &[u16], b: &str| {
            a.iter()
                .map(|&c| u8::try_from(c).unwrap_or(0).to_ascii_lowercase())
                .eq(b.bytes())
        };
        let mut name = [0; 512];
        for &at in steps {
            let Some((path, _)) = library(at, &mut name) else {
                continue;
            };
            let mut parts = path.rsplit(|&c| c == b'\\' as u16);
            let file = parts.next().unwrap_or_default();
            if !RUNTIME.iter().any(|it| same(file, it)) {
                return (!parts.next().is_some_and(|p| same(p, "system32"))).then_some(at);
            }
        }
        None
    }

    fn record(code: u32, at: *const c_void, fatal: bool) {
        let mut buf = [0; 2048];
        let size = buf.len();
        let mut out = &mut buf[..];
        let what = if fatal {
            "The program fell"
        } else {
            "A library threw an exception"
        };
        let _ = write!(
            out,
            "EnglandRPG {}, {what} with {code:#010x} at ",
            env!("CARGO_PKG_VERSION")
        );
        let _ = place(&mut out, at);
        let _ = writeln!(out);
        let size = (size - out.len()) as u32;
        let send = |file| unsafe { WriteFile(file, buf.as_ptr(), size, &mut 0, null_mut()) };
        unsafe {
            if let Some(path) = PATH.get() {
                // Start afresh once, then append as the panic hook does.
                let (access, create) = if ANEW.swap(false, Ordering::AcqRel) {
                    (0x40000000, 2) // GENERIC_WRITE, CREATE_ALWAYS
                } else {
                    (4, 4) // FILE_APPEND_DATA, OPEN_ALWAYS
                };
                let file = CreateFileW(path.as_ptr(), access, 3, null_mut(), create, 0, null_mut());
                if file as isize != -1 {
                    send(file);
                    CloseHandle(file);
                }
            }
            if fatal {
                send(GetStdHandle(-12i32 as u32));
            }
        }
    }

    unsafe extern "system" fn thrown(what: *const *const Fault) -> i32 {
        const CPP: u32 = 0xe06d_7363;
        static COUNT: AtomicU32 = AtomicU32::new(0);
        static BUSY: AtomicBool = AtomicBool::new(false);
        if unsafe { (**what).code } != CPP
            || TOLD.replace(false)
            || COUNT.load(Ordering::Relaxed) >= 12
            || BUSY.swap(true, Ordering::Acquire)
        {
            return 0;
        }
        let mut steps = [null(); 24];
        let n = unsafe {
            RtlCaptureStackBackTrace(1, steps.len() as u32, steps.as_mut_ptr(), null_mut())
        };
        if let Some(at) = origin(steps.get(..usize::from(n)).unwrap_or_default()) {
            COUNT.fetch_add(1, Ordering::Relaxed);
            record(CPP, at, false);
        }
        BUSY.store(false, Ordering::Release);
        0
    }

    unsafe extern "system" fn fell(what: *const *const Fault) -> i32 {
        static BUSY: AtomicBool = AtomicBool::new(false);
        if !BUSY.swap(true, Ordering::Relaxed) {
            let fault = unsafe { &**what };
            record(fault.code, fault.at, true);
            if let Some((message, title)) = NOTICE.get() {
                unsafe { MessageBoxW(null_mut(), message.as_ptr(), title.as_ptr(), 0x10) };
            }
        }
        1
    }

    #[test]
    fn a_fault_names_the_library_and_offset() -> Result<()> {
        let own = falls as *const c_void;
        let folder = std::env::temp_dir().join(format!("englandrpg-fault-{}", std::process::id()));
        write(&folder, "of the last run", true)?;
        let file = folder.join(FILE);
        PATH.set(file.as_os_str().encode_wide().chain([0]).collect())
            .unwrap();
        record(0xe06d_7363, own, false);
        record(0xe06d_7363, null(), false);
        let text = fs::read_to_string(file)?;
        fs::remove_dir_all(folder)?;
        let exe = std::env::current_exe()?;
        let name = exe.file_name().unwrap().to_string_lossy();
        assert_eq!(text.lines().count(), 2);
        assert!(text.contains(&format!("0xe06d7363 at {name} + 0x")));
        assert!(text.contains("outside"));
        assert_eq!(origin(&[own]), Some(own));
        assert_eq!(origin(&[]), None);
        Ok(())
    }

    #[test]
    fn only_a_game_without_a_console_needs_a_notice() {
        assert!(show(false, false, false));
        assert!(!show(false, false, true));
        assert!(!show(false, true, false));
        assert!(!show(true, false, false));
    }
}

#[test]
fn a_mistake_in_the_game_is_written_down_and_told_in_plain_words() -> Result<()> {
    let told = watch(|| panic!("index out of bounds")).unwrap_err();
    let told = format!("{told:#}");
    assert!(told.contains("saved every few minutes") && told.contains(FILE));
    assert!(!told.contains("bounds"));
    let own = watch(|| Err(anyhow!("no card"))).unwrap_err();
    assert_eq!(own.to_string(), "no card");

    let folder = std::env::temp_dir().join(format!("englandrpg-crash-{}", std::process::id()));
    write(&folder, "of the last run", true)?;
    write(&folder, "the first", true)?;
    write(&folder, "what came of it", false)?;
    let text = fs::read_to_string(folder.join(FILE))?;
    fs::remove_dir_all(&folder)?;
    let ends: Vec<_> = text.lines().map(|line| line.rsplit(", ").next()).collect();
    assert_eq!(ends, [Some("the first"), Some("what came of it")]);
    Ok(())
}
