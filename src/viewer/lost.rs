//! Streamline can fail while he plays, as when the card is full. Then the
//! pictures go on without those that it makes in between. After a while it is
//! tried again, so that one bad moment does not last until the game is closed.
use crate::nvidia::Presentation;
use std::time::{Duration, Instant};

/// How long the first try waits, how long the last ones do, and for how long it
/// has to work until all of it is forgotten.
const SOON: Duration = Duration::from_secs(5);
const LATE: Duration = Duration::from_secs(80);
const HOLDS: Duration = Duration::from_secs(60);
/// What Streamline wants of the card for itself is less than this.
pub(super) const ROOM: u64 = 1 << 30;

#[derive(Clone, Copy, Debug)]
pub(super) struct Lost {
    /// What he had, and what was left of it.
    had: Presentation,
    left: Presentation,
    waits: Duration,
    then: Instant,
}

impl Lost {
    /// It has failed, again if there was something before.
    pub fn after(
        before: Option<Self>,
        had: Presentation,
        left: Presentation,
        now: Instant,
    ) -> Self {
        let waits = before.map_or(SOON, |it| (2 * it.waits).min(LATE));
        Self {
            had,
            left,
            waits,
            then: now + waits,
        }
    }

    /// He has chosen something else since, or it has worked for so long that
    /// nobody has to think of it any more.
    pub fn is_over(&self, active: Presentation, now: Instant) -> bool {
        (active != self.left && active != self.had) || (active == self.had && now >= self.then)
    }

    /// He still has to do without some of it.
    pub fn is_lost(&self, active: Presentation) -> bool {
        active == self.left && self.left != self.had
    }

    /// What it is to do again now, if it is time and the card has room.
    pub fn tries(
        &mut self,
        active: Presentation,
        now: Instant,
        room: impl FnOnce() -> bool,
    ) -> Option<Presentation> {
        if active != self.left || now < self.then {
            return None;
        }
        if !room() {
            self.then = now + SOON;
            return None;
        }
        self.then = now + HOLDS;
        Some(self.had)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nvidia::{Generation, Reflex};

    fn six() -> Presentation {
        Presentation {
            reflex: Reflex::On,
            generation: Generation::X6,
            ..Default::default()
        }
    }

    #[test]
    fn it_is_tried_again_and_waits_longer_each_time() {
        let (had, left) = (six(), Presentation::default());
        let mut now = Instant::now();
        let mut lost = Lost::after(None, had, left, now);
        let mut waits = vec![];
        for _ in 0..7 {
            let failed = now;
            assert!(lost.tries(left, now, || true).is_none() && !lost.is_over(left, now));
            while lost.tries(left, now, || true).is_none() {
                now += Duration::from_secs(1);
            }
            waits.push((now - failed).as_secs());
            now += Duration::from_secs(1);
            assert!(!lost.is_over(had, now));
            lost = Lost::after(Some(lost), had, left, now);
        }
        assert_eq!(waits, [5, 10, 20, 40, 80, 80, 80]);
    }

    #[test]
    fn once_it_works_or_he_wants_something_else_it_is_over() {
        let (had, left) = (six(), Presentation::default());
        let start = Instant::now();
        let mut lost = Lost::after(None, had, left, start);
        let then = start + SOON;
        // The card is still full, and it waits as long again.
        assert!(lost.tries(left, then, || false).is_none());
        assert!(lost.tries(left, then + SOON / 2, || true).is_none());
        let then = then + SOON;
        assert_eq!(lost.tries(left, then, || true), Some(had));
        assert!(!lost.is_over(had, then + HOLDS / 2) && lost.is_over(had, then + HOLDS));
        let own = Presentation {
            reflex: Reflex::Boost,
            ..left
        };
        assert!(lost.is_over(own, then) && lost.tries(own, then, || true).is_none());
    }
}
