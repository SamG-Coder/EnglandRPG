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
        for man in self.all.iter().filter(|man| man.nowhere) {
            if !now.parish.hidden.contains(&man.who) {
                now.parish.hidden.insert(man.who.clone());
            }
        }
        if now.parish.place == Place::Wharram {
            return;
        }
        for i in 0..self.bodies {
            let man = &self.all[i];
            if man.nowhere {
                continue;
            }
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

    /// The place to which he walks in order to get to that one. Behind the
    /// board of a shop it is the door of the house.
    pub(super) fn by_way_of(&self, i: usize, place: usize, at: Vec2) -> usize {
        let man = &self.all[i];
        let shop = place != ERRAND && self.rounds.places[place].sells.is_some();
        let door = man.round.filter(|_| shop && !self.rounds.inside(at));
        door.and_then(|round| self.rounds.bed(round))
            .unwrap_or(place)
    }

    /// Whoever sells behind the board of a shop lives in that house. He comes
    /// to the board from inside and goes back the same way, while nobody sees
    /// that place. If he goes anywhere else he comes out of a door first. Says
    /// whether he has done one of these or waits for it.
    pub(super) fn comes_from_inside(
        &mut self,
        i: usize,
        round: usize,
        now: &mut Now,
        frames: &mut [Frame],
    ) -> Result<bool> {
        let Some((at, ..)) = self.stand(i, now) else {
            return Ok(false);
        };
        let man = &self.all[i];
        let sells = man.errand.is_none() && self.rounds.places[man.place].sells.is_some();
        let to = match (sells, self.rounds.inside(at)) {
            // From farther away he walks to his door first.
            (true, false) => {
                let door = self
                    .rounds
                    .bed(round)
                    .map(|bed| self.rounds.spot(round, bed)[0]);
                let near = door.is_none_or(|door| at.distance(door) < THERE);
                near.then_some(man.place)
            }
            (false, true) => self.rounds.bed(round),
            _ => None,
        };
        let Some(to) = to else {
            return Ok(false);
        };
        let spot = self.rounds.spot(round, to);
        let hidden = i >= self.bodies || now.parish.hidden.contains(&man.who);
        let free = self.fresh < FRESH || (hidden || unseen(at, now)) && unseen(spot[0], now);
        if !free || !self.set_down(i, spot, &[], now, frames)? {
            self.all[i].wait = LOOKS_OUT;
            return Ok(true);
        }
        let man = &mut self.all[i];
        now.parish.hidden.remove(&man.who);
        (man.side, man.way, man.asked) = (spot[1], None, None);
        if to == man.place && man.errand.is_none() {
            man.goes = Goes::Nowhere;
        }
        Ok(true)
    }

    /// There was no room for him where he belonged. He is there as soon as he
    /// belongs to a place with room, while nobody looks at it.
    pub(super) fn turns_up(
        &mut self,
        i: usize,
        round: usize,
        now: &mut Now,
        frames: &mut [Frame],
    ) -> Result<()> {
        let spot = self.rounds.spot(round, self.all[i].place);
        let free = self.fresh < FRESH || unseen(spot[0], now);
        if !free || !self.set_down(i, spot, &[], now, frames)? {
            self.all[i].wait = LOOKS_OUT;
            return Ok(());
        }
        let man = &mut self.all[i];
        (man.nowhere, man.side) = (false, spot[1]);
        now.parish.hidden.remove(&man.who);
        Ok(())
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
