//! Work beside a running game. It gets what the pictures leave of the cores,
//! and a pool of its own: the clothes of every picture are worked out in the
//! common one, and would have to wait there behind whatever takes long.
use anyhow::Result;
use std::cell::Cell;

/// So many cores help. The clothes need the others.
const HELP: usize = 6;

thread_local! {
    static BESIDE: Cell<bool> = const { Cell::new(false) };
}

fn begins() {
    goes_last();
    crate::heap::in_pieces();
    BESIDE.set(true);
}

/// Whether this thread works beside a game. A thread that it starts does not
/// know that by itself.
pub fn is_on() -> bool {
    BESIDE.get()
}

/// A thread that was started by one which `was_on` does as that one did.
pub fn goes_along(was_on: bool) {
    if was_on {
        begins();
    }
}

/// Do this in a pool of its own.
pub fn alone<T: Send>(work: impl FnOnce() -> T + Send) -> Result<T> {
    let pool = rayon_core::ThreadPoolBuilder::new().num_threads(HELP);
    Ok(pool.start_handler(|_| begins()).build()?.install(work))
}

/// The thread that calls this works with what the others leave of the cores.
#[cfg(windows)]
fn goes_last() {
    const LOWEST: i32 = -2;
    unsafe extern "system" {
        fn GetCurrentThread() -> *mut std::ffi::c_void;
        fn SetThreadPriority(thread: *mut std::ffi::c_void, priority: i32) -> i32;
    }
    unsafe { SetThreadPriority(GetCurrentThread(), LOWEST) };
}

#[cfg(not(windows))]
fn goes_last() {}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn whatever_takes_long_beside_a_game_leaves_the_common_pool_alone() {
        assert!(!is_on());
        let inside = || (is_on(), rayon_core::current_num_threads());
        assert_eq!(alone(inside).unwrap(), (true, HELP));
        // A thread that is started there has to go along or take a pool as well.
        let other = || std::thread::spawn(is_on).join().unwrap();
        assert!(!alone(other).unwrap());
        let along = || {
            let beside = is_on();
            let work = move || {
                goes_along(beside);
                is_on()
            };
            std::thread::spawn(work).join().unwrap()
        };
        assert!(alone(along).unwrap() && !along());
    }
}
