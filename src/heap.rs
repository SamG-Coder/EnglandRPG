//! Windows takes memory back from a program under a lock that all its other
//! threads want as soon as they touch new memory. A gigabyte in one go holds
//! them up for many milliseconds, and the picture is late. A thread that works
//! beside the game gives large blocks back in pieces, with rests in between.
use std::{
    alloc::{GlobalAlloc, Layout, System},
    cell::Cell,
    time::Duration,
};

/// Smaller ones go at once.
const LARGE: usize = 32 << 20;
const PIECE: usize = 8 << 20;
const REST: Duration = Duration::from_micros(500);

thread_local! {
    static RESTS: Cell<bool> = const { Cell::new(false) };
}

/// The thread that calls this works beside a game.
pub fn in_pieces() {
    RESTS.set(true);
}

fn rests() -> bool {
    // A thread that ends has nothing left to ask.
    RESTS.try_with(Cell::get).unwrap_or(false)
}

/// Whatever lay in this block is lost, and Windows has the memory of it. The
/// addresses stay, and touching them would bring new memory there.
#[cfg(windows)]
unsafe fn empty(block: *mut u8, bytes: usize) {
    const PAGE: usize = 4096;
    unsafe extern "system" {
        fn DiscardVirtualMemory(at: *mut std::ffi::c_void, bytes: usize) -> u32;
    }
    let first = block as usize;
    let end = (first + bytes) & !(PAGE - 1);
    let mut at = first.next_multiple_of(PAGE);
    while at < end {
        let piece = PIECE.min(end - at);
        // It only prepares what comes next, so nothing hangs on it.
        unsafe { DiscardVirtualMemory(at as *mut _, piece) };
        at += piece;
        std::thread::sleep(REST);
    }
}

#[cfg(not(windows))]
unsafe fn empty(_: *mut u8, _: usize) {}

pub struct Heap;

unsafe impl GlobalAlloc for Heap {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        unsafe { System.alloc(layout) }
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        unsafe { System.alloc_zeroed(layout) }
    }

    unsafe fn realloc(&self, block: *mut u8, old: Layout, bytes: usize) -> *mut u8 {
        if old.size() < LARGE || !rests() {
            return unsafe { System.realloc(block, old, bytes) };
        }
        // It stays where it is, and only the memory of what is cut off goes.
        if (old.size() / 2..=old.size()).contains(&bytes) {
            unsafe { empty(block.add(bytes), old.size() - bytes) };
            return block;
        }
        // Windows would copy it as well, and give the old one back in one go.
        unsafe {
            let new = System.alloc(Layout::from_size_align_unchecked(bytes, old.align()));
            if !new.is_null() {
                new.copy_from_nonoverlapping(block, bytes.min(old.size()));
                self.dealloc(block, old);
            }
            new
        }
    }

    unsafe fn dealloc(&self, block: *mut u8, layout: Layout) {
        unsafe {
            if layout.size() >= LARGE && rests() {
                empty(block, layout.size());
            }
            System.dealloc(block, layout);
        }
    }
}

#[test]
fn large_blocks_of_a_thread_beside_the_game_go_in_pieces() {
    let words = LARGE / 4;
    let work = std::thread::spawn(move || {
        in_pieces();
        let mut all: Vec<u32> = (0..words as u32).collect();
        // It grows, moves to a larger block and keeps what is in it.
        all.reserve_exact(3 * words);
        all.extend(0..words as u32);
        all.shrink_to_fit();
        let kept = all.iter().zip((0..words as u32).cycle());
        assert!(kept.clone().count() == 2 * words && kept.into_iter().all(|(a, b)| *a == b));
        let given = std::time::Instant::now();
        drop(all);
        given.elapsed()
    });
    // At least one rest for each piece.
    let pieces = (2 * LARGE / PIECE) as u32;
    assert!(work.join().unwrap() >= REST * pieces);
}
