//! What the fights have done to them. It heals with the hours of the village.
//! Whoever cannot walk is not left where he fell. Somebody finds him when
//! nobody looks, and he is at home until his legs carry him again.
use super::*;
use crate::parish::Due;

/// Seconds of the village after which somebody has found him. C
const FOUND: f64 = 2. * 3600.;
/// Whoever is in his bed looks out again after so many seconds.
const RESTS: f64 = 3600.;

impl Village {
    /// The state and the duel tell each other how everybody is.
    pub(super) fn tend(&mut self, leap: bool, now: &mut Now, frames: &mut [Frame]) -> Result<()> {
        for (k, who) in now.cast.iter().enumerate() {
            let at = k.checked_sub(1).and_then(|i| self.stand(i, now));
            let hidden = leap || at.is_some_and(|(at, ..)| is_hidden(at, now));
            let Some(bout) = &mut now.bout else {
                return Ok(());
            };
            let duel = &mut bout.duel;
            if k > 0 && !duel.can_fight(k) {
                continue;
            }
            if k > 0 && (duel.is_dead(k) || now.parish.is_dead(who)) {
                now.parish.hurt.remove(who);
                continue;
            }
            let held = k == 0 && (now.parish.led.is_some() || now.parish.is_held());
            let mut hurt = now.parish.hurt.get(who).copied().unwrap_or_default();
            if held {
                hurt.is_bound();
            }
            duel.tend(k, &mut hurt);
            if k == 0 {
                duel.leans(k, held);
            }
            if !hurt.is_well() {
                match now.parish.hurt.get_mut(who) {
                    Some(it) => *it = hurt,
                    None => drop(now.parish.hurt.insert(who.clone(), hurt)),
                }
                continue;
            }
            now.parish.hurt.remove(who);
            if hidden && (k == 0 || duel.is_calm(k)) {
                duel.is_whole(k);
            }
        }
        for i in 0..self.bodies {
            self.brings_home(i, leap, now, frames)?;
        }
        Ok(())
    }

    /// Whoever lies there and nobody has seen for a while is at home, with all
    /// his wounds.
    fn brings_home(
        &mut self,
        i: usize,
        leap: bool,
        now: &mut Now,
        frames: &mut [Frame],
    ) -> Result<()> {
        let man = &self.all[i];
        let (Some(round), Some((at, ..))) = (man.round, self.stand(i, now)) else {
            return Ok(());
        };
        let lame = now.parish.is_laid_up(&man.who);
        let hidden = is_hidden(at, now);
        let dead = now.parish.is_dead(&man.who);
        let Some(bout) = &mut now.bout else {
            return Ok(());
        };
        let duel = &mut bout.duel;
        duel.leans(i + 1, lame && duel.is_calm(i + 1));
        let lies = duel.lies(i + 1) && !duel.is_dead(i + 1) && !dead;
        let man = &mut self.all[i];
        if man.lame != lame {
            (man.lame, man.left) = (lame, 0.);
        }
        man.lain = if lies && hidden {
            man.lain + now.passed
        } else {
            0.
        };
        if !lies || !leap && man.lain < FOUND {
            return Ok(());
        }
        duel.helps_up(i + 1);
        duel.leans(i + 1, lame);
        (man.goes, man.left, man.lain) = (Goes::Soon, 0., 0.);
        (man.way, man.asked) = (None, None);
        // After a leap everybody is put where he belongs.
        if let (Some(bed), false) = (self.bed(round, now.parish.now), leap) {
            let others = self.people(now).into_iter();
            let others = others.filter(|(who, _)| *who != Some(i));
            let others: Vec<Vec2> = others.map(|(_, at)| at).collect();
            self.all[i].place = bed;
            let spot = self.rounds.spot(round, bed);
            self.set_down(i, spot, &others, now, frames)?;
            // He is not to come back from there, as after a new beginning.
            let at = self.stand(i, now).map(|(at, ..)| at);
            if let (true, Some([_, was]), Some(at)) = (i == self.second, &mut self.stood, at) {
                *was = at;
            }
        }
        Ok(())
    }

    /// Where he sleeps.
    fn bed(&self, round: usize, now: Moment) -> Option<usize> {
        // In some nights he keeps watch.
        let nights = (0..7).map(|n| now.next(1.).after(f64::from(n) * crate::parish::DAY));
        let beds = nights.map(|night| self.rounds.due(round, night, false).place);
        let sleeps = |place: &usize| self.rounds.places[*place].does == Act::Sleep;
        beds.into_iter().find(sleeps)
    }

    /// Where he belongs now. Whoever cannot walk is at home, and whoever drives
    /// his cart is out of the way.
    pub(super) fn due(&self, i: usize, round: usize, wet: bool, now: Moment) -> Due {
        let due = self.rounds.due_in(&self.days, round, now, wet);
        if let Some(away) = self.is_away(i) {
            return Due {
                place: away,
                before: away,
                since: crate::parish::DAY,
                left: RESTS,
                ..due
            };
        }
        let bed = self.all[i].lame.then(|| self.bed(round, now)).flatten();
        bed.map_or(due, |bed| Due {
            place: bed,
            before: bed,
            since: crate::parish::DAY,
            left: RESTS,
            ..due
        })
    }
}

/// Nobody could see him if he stood there.
pub(super) fn is_hidden(at: Vec2, now: &Now) -> bool {
    let feet = at.extend(now.floor.ground_height(at));
    !neighbours::seen(feet, true, &now.lens)
}
