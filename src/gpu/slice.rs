//! The next place comes to the card while this one is played. A thread beside
//! the game records the work for that in slices, and the thread with the window
//! hands them to the card between two pictures. A queue takes work from one
//! thread at a time.
use super::{Gpu, vk};
use anyhow::{Context, Result};
use std::sync::mpsc::{Receiver, Sender, channel};

/// So many milliseconds of the card each of them should take.
pub const SLICE: f64 = 2.5;

/// Whoever drops it without sending it says that nobody wants it any more.
pub struct Slice {
    cmd: vk::CommandBuffer,
    fence: vk::Fence,
    taken: Sender<()>,
}

impl Slice {
    /// Only for the thread that gives the card its pictures.
    pub fn send(self, g: &Gpu) -> Result<()> {
        let one = [self.cmd];
        let info = [vk::SubmitInfo::default().command_buffers(&one)];
        unsafe { g.dev.queue_submit(g.queue, &info, self.fence)? };
        // Whoever waits for it does so until the card is done.
        let _ = self.taken.send(());
        Ok(())
    }
}

/// Where the slices go in.
pub struct Hatch(Sender<Slice>);

/// Where they come out.
pub struct Slices(Receiver<Slice>);

pub fn hatch() -> (Hatch, Slices) {
    let (to, from) = channel();
    (Hatch(to), Slices(from))
}

impl Slices {
    /// The next one, if it is ready.
    pub fn next(&self) -> Option<Slice> {
        self.0.try_recv().ok()
    }
}

impl Hatch {
    /// Returns once the card has got it.
    pub(super) fn hand(&self, cmd: vk::CommandBuffer, fence: vk::Fence) -> Result<()> {
        const GONE: &str = "the game no longer waits for the other place";
        let (taken, is_taken) = channel();
        let slice = Slice { cmd, fence, taken };
        self.0.send(slice).ok().context(GONE)?;
        is_taken.recv().context(GONE)
    }
}

/// How much fits into a slice, by how long the last one took.
#[derive(Clone, Copy, Debug)]
pub struct Portion {
    /// Bytes, or triangles.
    pub now: u64,
    least: u64,
    most: u64,
}

impl Portion {
    pub fn new(first: u64, least: u64, most: u64) -> Self {
        let now = first.clamp(least, most);
        Self { now, least, most }
    }

    /// All that there is at once, for whoever has the card to himself.
    pub fn whole(most: u64) -> Self {
        Self::new(most, most, most)
    }

    pub fn took(&mut self, amount: u64, ms: f64) {
        // A small rest says little about the speed.
        if 4 * amount < self.now {
            return;
        }
        let fits = amount as f64 * SLICE / ms.max(1e-3);
        // It grows by steps, for the first ones can be faster than the rest.
        let fits = (fits as u64).min(2 * self.now);
        self.now = fits.clamp(self.least, self.most);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_portion_settles_at_what_the_card_does_in_its_time() {
        for per_ms in [3., 40., 900.] {
            let mut portion = Portion::new(8, 4, 1 << 20);
            for _ in 0..16 {
                portion.took(portion.now, portion.now as f64 / per_ms);
            }
            let takes = portion.now as f64 / per_ms;
            assert!((0.8 * SLICE..=SLICE).contains(&takes), "{per_ms} {takes}");
            let settled = portion.now;
            portion.took(1, 9.);
            assert_eq!(portion.now, settled);
        }
        let mut whole = Portion::whole(100);
        whole.took(100, 60.);
        assert_eq!(whole.now, 100);
    }

    #[test]
    fn nobody_waits_for_a_game_that_is_gone() {
        let (hatch, slices) = hatch();
        let hand = || hatch.hand(vk::CommandBuffer::null(), vk::Fence::null());
        std::thread::scope(|scope| {
            let waits = scope.spawn(hand);
            while slices.next().is_none() {
                std::thread::yield_now();
            }
            assert!(waits.join().unwrap().is_err());
        });
        drop(slices);
        assert!(hand().is_err());
    }
}
