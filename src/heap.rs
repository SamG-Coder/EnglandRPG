//! Windows takes memory back from a program under a lock that all its other
//! threads want as soon as they touch new memory. A gigabyte in one go holds
//! them up for many milliseconds, and the picture is late. A thread that works
//! beside the game gives large blocks back in pieces, with rests in between.
//! Windows also promises no more memory than there is, on the disk included.
//! Then a block has to wait until there is more of it.
use std::{
    alloc::{GlobalAlloc, Layout, System},
    cell::Cell,
    time::Duration,
};

/// Smaller ones go at once.
const LARGE: usize = 32 << 20;
const PIECE: usize = 8 << 20;
const REST: Duration = Duration::from_micros(500);
/// A refused block is asked for again after so long, and so often.
const WAITS: Duration = Duration::from_millis(50);
const TRIES: u32 = 400;
const MOST: usize = 16 << 30;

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

/// Bytes that Windows can promise now without a larger file on the disk. What
/// lies on the card counts as well. Without an answer there is nothing to go by.
#[cfg(windows)]
pub fn left() -> Option<u64> {
    #[repr(C)]
    #[derive(Default)]
    struct Status {
        bytes: u32,
        load: u32,
        /// Of the memory, of all that can be promised and of the addresses:
        /// how much there is, and how much of it is left.
        memory: [u64; 2],
        promises: [u64; 2],
        addresses: [u64; 3],
    }
    unsafe extern "system" {
        fn GlobalMemoryStatusEx(status: *mut Status) -> i32;
    }
    let mut status = Status {
        bytes: size_of::<Status>() as u32,
        ..Default::default()
    };
    // SAFETY: it has the form and the size that Windows wants.
    let known = unsafe { GlobalMemoryStatusEx(&mut status) } != 0;
    known.then_some(status.promises[1])
}

#[cfg(not(windows))]
pub fn left() -> Option<u64> {
    None
}

/// Windows makes its file on the disk larger when it has promised all that
/// there is, and refuses everything meanwhile. So it is asked again for a
/// while. The game is gone without the block.
fn again(bytes: usize, ask: impl Fn() -> *mut u8) -> *mut u8 {
    let mut block = ask();
    // Nothing in the game is as large as that.
    if bytes > MOST {
        return block;
    }
    for _ in 0..TRIES {
        if !block.is_null() {
            break;
        }
        std::thread::sleep(WAITS);
        block = ask();
    }
    block
}

pub struct Heap;

unsafe impl GlobalAlloc for Heap {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        again(layout.size(), || unsafe { System.alloc(layout) })
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        again(layout.size(), || unsafe { System.alloc_zeroed(layout) })
    }

    unsafe fn realloc(&self, block: *mut u8, old: Layout, bytes: usize) -> *mut u8 {
        if old.size() < LARGE || !rests() {
            return again(bytes, || unsafe { System.realloc(block, old, bytes) });
        }
        // It stays where it is, and only the memory of what is cut off goes.
        if (old.size() / 2..=old.size()).contains(&bytes) {
            unsafe { empty(block.add(bytes), old.size() - bytes) };
            return block;
        }
        // Windows would copy it as well, and give the old one back in one go.
        unsafe {
            let new = self.alloc(Layout::from_size_align_unchecked(bytes, old.align()));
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
fn a_refused_block_is_asked_for_again() {
    let asks = Cell::new(0);
    let mut there = 7_u8;
    let there = &raw mut there;
    let ask = || {
        asks.set(asks.get() + 1);
        if asks.get() > 3 {
            there
        } else {
            std::ptr::null_mut()
        }
    };
    assert_eq!(again(1, ask), there);
    assert_eq!(asks.replace(0), 4);
    // Nonsense is refused at once.
    assert!(again(MOST + 1, ask).is_null() && asks.get() == 1);
}

#[test]
#[cfg(windows)]
fn windows_says_how_much_it_can_promise() {
    let left = left().unwrap();
    assert!((1 << 20..1 << 44).contains(&left), "{left}");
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
