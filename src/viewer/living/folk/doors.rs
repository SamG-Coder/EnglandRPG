//! Nobody sees the inside of a house in York, and the scene ends in its
//! streets. Whoever has come home there or has left that part of the city is
//! out of sight until his hour comes, in nobody's way. He goes and comes back
//! while nobody looks at that doorstep.
use super::*;

/// Seconds after which he looks out again if somebody is there.
const LOOKS_OUT: f32 = 1.;
/// How far to each side of him a wall has to hide him, in metres.
const BESIDE: f32 = 0.5;

/// Whether somebody who stands there is out of the picture, or behind a wall
/// from side to side.
fn unseen(at: Vec2, now: &Now) -> bool {
    let eye = now.lens.eye;
    let aside = (at - eye.truncate()).normalize_or(Vec2::X).perp() * BESIDE;
    let high = |p: Vec2| p.extend(now.floor.ground_height(p) + 1.5);
    wounds::is_hidden(at, now)
        || [at, at + aside, at - aside]
            .into_iter()
            .all(|p| !now.floor.in_sight(eye, high(p)))
}

impl Village {
    /// Whoever has arrived behind one of those doors is out of sight. After a
    /// leap everybody already is where he belongs. The one who has the place
    /// against the player stays on the doorstep.
    pub(super) fn go_in(&mut self, leap: bool, now: &mut Now) {
        if now.parish.place == Place::Wharram {
            return;
        }
        for i in 0..self.bodies {
            let man = &self.all[i];
            let Feet::Neighbour(n) = man.feet else {
                now.parish.hidden.remove(&man.who);
                continue;
            };
            if leap && now.parish.hidden.remove(&man.who) {
                self.others.rise(n, now.floor);
            }
            let does = self.rounds.places[man.place].does;
            let home = matches!(man.goes, Goes::Nowhere) && man.round.is_some();
            let inside = home && matches!(does, Act::Sleep | Act::Away);
            if !inside || now.parish.hidden.contains(&man.who) || self.fights(i, now) {
                continue;
            }
            let Some((at, ..)) = self.stand(i, now) else {
                continue;
            };
            if leap || unseen(at, now) {
                self.others.bury(n, now.floor);
                now.parish.hidden.insert(man.who.clone());
            }
        }
    }

    /// He stands on the doorstep again, if nobody sees him come out and there
    /// is room for him.
    pub(super) fn comes_out(&mut self, i: usize, now: &mut Now) -> bool {
        let at = self.stand(i, now).map(|(at, ..)| at);
        let man = &mut self.all[i];
        let free = at.is_some_and(|at| self.fresh < FRESH || unseen(at, now));
        let out = match man.feet {
            Feet::Neighbour(n) => free && self.others.rise(n, now.floor),
            _ => true,
        };
        if out {
            now.parish.hidden.remove(&man.who);
        } else {
            man.wait = LOOKS_OUT;
        }
        out
    }
}
