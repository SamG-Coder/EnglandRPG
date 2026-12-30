//! He sits in prison. In the kidcote of York he can go about among others, talk
//! to them, or wait in the dark until he is let out. Where the prison cannot be
//! seen all of it goes by in the dark.
use super::*;
use crate::parish::{Cell, Court, Sentence};
use minds::{at, up};

/// Seconds of the village until they are there with him, and until he is out
/// again. C
const BROUGHT: f64 = 1200.;
const GOES_OUT: f64 = 300.;
/// He means somebody whom he has so near to the middle of his view, as a
/// cosine.
const MEANS: f32 = 0.8;
/// The offer to wait.
pub(super) const WAIT: usize = 2;

impl Law {
    /// They lock him in for what the worst of his deeds costs him.
    pub(super) fn locks_up(
        court: &'static Court,
        what: What,
        then: Option<Sentence>,
        now: &mut Now,
    ) -> Led {
        let until = match then {
            Some(_) => now.parish.day_of_it(),
            None => now.parish.term(what),
        };
        if what == What::Killed && then.is_none() {
            // The kin of the dead man get it.
            now.parish.man.purse = Purse::default();
        }
        let within = court.cell.as_ref();
        now.parish.cell = Some(Cell {
            until,
            then,
            out: within.is_none(),
        });
        let at = now.parish.spot_of(within.unwrap_or(&court.out));
        let (until, line) = if within.is_some() {
            let line = words::locked(court, until, then);
            (now.parish.now.after(BROUGHT), line)
        } else {
            (until, words::was_locked(court, now.parish.is_kept()))
        };
        Led {
            until,
            at: at.unwrap_or([Vec2::ZERO, Vec2::X]).map(Into::into),
            line,
            then: None,
        }
    }

    /// He is in there and nothing else is under way.
    pub(super) fn sits(&self, now: &Now) -> bool {
        self.led.is_none() && now.parish.cell.as_ref().is_some_and(|it| !it.out)
    }

    /// Somebody who sits there too is before him, and he can talk to him.
    fn means_somebody(now: &Now) -> bool {
        now.cast.iter().skip(1).any(|who| {
            let Some(at) = at(now, who).filter(|_| up(now, who)) else {
                return false;
            };
            let way = at - now.view.eye.truncate();
            let ahead = now.view.forward.truncate().normalize_or_zero();
            way.length() < ASKING && way.normalize_or_zero().dot(ahead) > MEANS
        })
    }

    pub(super) fn cell_offers(&self, now: &Now) -> Vec<Offer> {
        if !self.sits(now) || Self::means_somebody(now) {
            return vec![];
        }
        vec![Offer {
            at: now.view.eye + 0.02 * now.view.forward,
            reach: 1.,
            line: "Wait until they let you out",
            id: WAIT,
        }]
    }

    /// The time that he has to sit there goes by.
    pub(super) fn sits_there(&mut self, now: &mut Now) {
        let ends = |it: &Cell| now.parish.now.since(it.until) >= 0.;
        if self.sits(now) && now.parish.cell.as_ref().is_some_and(ends) && now.passage.is_none() {
            self.goes_out(now);
        }
    }

    /// They let him out, or lead him before everybody.
    pub(super) fn goes_out(&mut self, now: &mut Now) {
        let soon = now.parish.now.after(GOES_OUT);
        let Some(cell) = &mut now.parish.cell else {
            return;
        };
        cell.out = true;
        let then = cell.then;
        let left = cell.until.since(now.parish.now);
        let until = if left > GOES_OUT { cell.until } else { soon };
        let out = || {
            let door = Court::of(now.parish.place).and_then(|it| now.parish.spot_of(&it.out));
            door.unwrap_or([Vec2::ZERO, Vec2::X])
        };
        let at = then.map_or_else(out, |then| doom::before(now.parish.place, then));
        self.lines.clear();
        now.parish.led = Some(Led {
            until,
            at: at.map(Into::into),
            line: if then.is_some() {
                String::new()
            } else {
                words::let_out(now.parish.is_kept())
            },
            then,
        });
        self.led = Some(Kept::Soon(0.));
    }

    /// He stands outside again, with all that is his.
    pub(super) fn is_out(now: &mut Now) {
        if let Some(cell) = now.parish.cell.take_if(|it| it.out) {
            now.parish.fed();
            if cell.then.is_none() {
                now.parish.hand_back();
            }
        }
    }
}
