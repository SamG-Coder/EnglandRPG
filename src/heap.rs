//! Windows takes memory back from a program under a lock that all its other
//! threads want as soon as they touch new memory. A gigabyte in one go holds
//! them up for many milliseconds, and the picture is late. A thread that works
//! beside the game gives large blocks back in pieces, with rests in between.
//! Windows also promises no more memory than there is, on the disk included.
//! Then a block has to wait until there is more of it. A large block lies in
//! pages of its own, so its end can go while the rest of it stays in place.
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
/// Windows puts the pages of a block at a multiple of this.
const APART: usize = 64 << 10;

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

/// Pages that Windows gives and takes back without a list of its own.
#[cfg(windows)]
mod pages {
    use super::{PIECE, REST};
    use std::ffi::c_void;

    const PAGE: usize = 4096;
    const COMMIT_AND_RESERVE: u32 = 0x3000;
    const DECOMMIT: u32 = 0x4000;
    const RELEASE: u32 = 0x8000;
    const READ_AND_WRITE: u32 = 4;

    unsafe extern "system" {
        fn VirtualAlloc(at: *mut c_void, bytes: usize, kind: u32, may: u32) -> *mut c_void;
        fn VirtualFree(at: *mut c_void, bytes: usize, kind: u32) -> i32;
    }

    /// All of it is zero.
    pub fn take(bytes: usize) -> *mut u8 {
        let at = std::ptr::null_mut();
        unsafe { VirtualAlloc(at, bytes, COMMIT_AND_RESERVE, READ_AND_WRITE) }.cast()
    }

    /// Whatever lies in the whole pages between two places of a block is lost,
    /// and Windows can promise them to somebody else. Nobody may touch them
    /// again.
    pub unsafe fn empty(block: *mut u8, bytes: usize, rests: bool) {
        let first = block as usize;
        // The last page of a block belongs to it as a whole.
        let end = (first + bytes).next_multiple_of(PAGE);
        let mut at = first.next_multiple_of(PAGE);
        while at < end {
            let piece = if rests { PIECE.min(end - at) } else { end - at };
            unsafe { VirtualFree(at as *mut _, piece, DECOMMIT) };
            at += piece;
            if rests {
                std::thread::sleep(REST);
            }
        }
    }

    pub unsafe fn give(block: *mut u8) {
        unsafe { VirtualFree(block.cast(), 0, RELEASE) };
    }
}

#[cfg(not(windows))]
mod pages {
    pub fn take(_: usize) -> *mut u8 {
        unreachable!()
    }
    pub unsafe fn empty(_: *mut u8, _: usize, _: bool) {}
    pub unsafe fn give(_: *mut u8) {}
}

/// Whether a block of this form lies in pages of its own. Only its form says
/// so, for one thread can take it and another one give it back.
fn alone(layout: Layout) -> bool {
    cfg!(windows) && layout.size() >= LARGE && layout.align() <= APART
}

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
        if alone(layout) {
            return again(layout.size(), || pages::take(layout.size()));
        }
        again(layout.size(), || unsafe { System.alloc(layout) })
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        if alone(layout) {
            return unsafe { self.alloc(layout) };
        }
        again(layout.size(), || unsafe { System.alloc_zeroed(layout) })
    }

    unsafe fn realloc(&self, block: *mut u8, old: Layout, bytes: usize) -> *mut u8 {
        let new = unsafe { Layout::from_size_align_unchecked(bytes, old.align()) };
        match [old, new].map(alone) {
            [false, false] => again(bytes, || unsafe { System.realloc(block, old, bytes) }),
            // It stays where it is, and only what is cut off goes.
            [true, true] if bytes <= old.size() => {
                unsafe { pages::empty(block.add(bytes), old.size() - bytes, rests()) };
                block
            }
            _ => unsafe {
                let to = self.alloc(new);
                if !to.is_null() {
                    to.copy_from_nonoverlapping(block, bytes.min(old.size()));
                    self.dealloc(block, old);
                }
                to
            },
        }
    }

    unsafe fn dealloc(&self, block: *mut u8, layout: Layout) {
        if !alone(layout) {
            return unsafe { System.dealloc(block, layout) };
        }
        if rests() {
            unsafe { pages::empty(block, layout.size(), true) };
        }
        unsafe { pages::give(block) };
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

#[test]
#[cfg(windows)]
fn the_end_of_a_large_block_goes_while_the_rest_stays_in_place() {
    /// What Windows knows of a page.
    #[repr(C)]
    #[derive(Default)]
    struct Page {
        first: [usize; 2],
        guard: [u32; 2],
        bytes: usize,
        state: u32,
        others: [u32; 3],
    }
    unsafe extern "system" {
        fn VirtualQuery(at: *const u32, page: *mut Page, bytes: usize) -> usize;
    }
    const PROMISED: u32 = 0x1000;
    const ONLY_ADDRESSES: u32 = 0x2000;
    let state = |at: *const u32| {
        let mut page = Page::default();
        assert!(unsafe { VirtualQuery(at, &mut page, size_of::<Page>()) } > 0);
        page.state
    };
    let words = LARGE;
    let mut all: Vec<u32> = (0..words as u32).collect();
    all.shrink_to_fit();
    let place = all.as_ptr();
    let last = place.wrapping_add(words - 1);
    assert_eq!(state(last), PROMISED);
    // A length that ends within a page.
    let keeps = words / 3 + 1000;
    all.truncate(keeps);
    all.shrink_to_fit();
    let kept = |all: &[u32]| (all.iter().zip(0..)).all(|(&it, i)| it == i);
    assert!(all.as_ptr() == place && all.len() == keeps && kept(&all));
    assert_eq!(state(place.wrapping_add(keeps - 1)), PROMISED);
    assert_eq!(state(place.wrapping_add(keeps + 1024)), ONLY_ADDRESSES);
    assert_eq!(state(last), ONLY_ADDRESSES);
    // It can become small and large again.
    all.truncate(1000);
    all.shrink_to_fit();
    all.extend(1000..words as u32);
    assert!(kept(&all) && all.len() == words);
}
