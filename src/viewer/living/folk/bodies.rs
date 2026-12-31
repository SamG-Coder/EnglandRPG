//! A city has more people than bodies. Those who look alike and live far from
//! each other share one, and it is with whoever of them is nearest to the
//! player. It goes from one to the other while nobody sees either of them. All
//! the others go on with their day as a point, as everybody does who has no
//! body.
use super::*;

/// Farther away somebody is so small that nobody sees him come, in metres.
const SMALL: f32 = 130.;
/// Nobody needs a body beyond this distance, and the next one has to be nearer
/// by so much.
const REACH: f32 = 190.;
const NEARER: f32 = 20.;

impl Village {
    /// Everybody in this list looks like the actor with the same number. The
    /// player is the first of them.
    pub(super) fn look_alike(&mut self, doubles: &[Vec<String>]) -> Result<()> {
        for (i, names) in doubles.iter().enumerate() {
            let Some(body) = i.checked_sub(1).filter(|_| !names.is_empty()) else {
                continue;
            };
            let whose = self.all.get_mut(body).context("somebody without a body")?;
            whose.body = Some(body);
            for who in names {
                let man = self.all[self.bodies..].iter_mut().find(|it| it.who == *who);
                let man = man.with_context(|| format!("{who} has no round"))?;
                man.body = Some(body);
            }
        }
        Ok(())
    }

    /// How far he is from the player, if he is anywhere to be seen.
    fn far(&self, i: usize, player: Vec2, now: &Now) -> Option<f32> {
        let man = &self.all[i];
        let does = self.rounds.places.get(man.place)?.does;
        let inside = matches!(man.goes, Goes::Nowhere) && matches!(does, Act::Sleep | Act::Away);
        let parish = &now.parish;
        if inside || parish.hidden.contains(&man.who) || parish.is_dead(&man.who) {
            return None;
        }
        let (at, ..) = self.stand(i, now)?;
        Some(at.distance(player))
    }

    /// He can do without his body, for nobody wants anything of him.
    fn spares(&self, i: usize, now: &Now) -> bool {
        let man = &self.all[i];
        let (who, parish) = (&man.who, &now.parish);
        let calm = (now.bout.as_ref()).is_none_or(|bout| bout.duel.is_calm(i + 1));
        matches!(man.feet, Feet::Neighbour(_))
            && !self.needed.contains(who)
            && !matches!(man.goes, Goes::Through(_) | Goes::Aside)
            && calm
            && !self.fights(i, now)
            && self.idles(man)
            && !parish.is_dead(who)
            && !parish.hurt.contains_key(who)
            && !parish.fight.foes.contains(who)
            && parish.fight.with.as_ref() != Some(who)
    }

    fn idles(&self, man: &Villager) -> bool {
        man.round.is_some() && !man.lame && man.errand.is_none() && man.called.is_none()
    }

    /// Looks up from time to time whom the story needs. Those have their bodies
    /// before all others, for without one nobody comes to a scene.
    fn looks_up(&mut self, now: &Now) {
        const OFTEN: f32 = 0.5;
        self.asked += now.dt;
        if self.asked < OFTEN && now.passed < 60. {
            return;
        }
        self.asked = 0.;
        let stand = now.parish.who_stands().into_iter().map(|(who, ..)| who);
        let speak = now
            .parish
            .who_is_due()
            .flat_map(|talk| talk.cast().chain(&talk.may));
        self.needed = stand.map(str::to_owned).chain(speak.cloned()).collect();
    }

    /// The bodies go to those who are near. After a leap nobody has seen yet
    /// where they are.
    pub(super) fn share(&mut self, now: &mut Now) -> Result<()> {
        self.looks_up(now);
        let player = now.view.eye.truncate();
        let mut next: Vec<Option<(f32, usize)>> = vec![None; self.bodies];
        for j in self.bodies..self.all.len() {
            let man = &self.all[j];
            let needed = self.needed.contains(&man.who);
            let Some(body) = man.body.filter(|_| needed || self.idles(man)) else {
                continue;
            };
            let far = self.far(j, player, now).filter(|far| *far < REACH);
            // As if he stood beside the player.
            let far = far.map(|far| if needed { far - 2. * REACH } else { far });
            let free = far.filter(|_| !now.parish.hurt.contains_key(&man.who));
            if let Some(far) = free
                && next[body].is_none_or(|(best, _)| far < best)
            {
                next[body] = Some((far, j));
            }
        }
        let fresh = self.fresh < FRESH;
        let mut wants: Vec<_> = (next.iter().enumerate())
            .filter_map(|(i, best)| {
                let (far, j) = (*best)?;
                let now_far = self.far(i, player, now).unwrap_or(f32::MAX);
                (far + NEARER < now_far).then_some((far, i, j))
            })
            .collect();
        wants.sort_by(|a, b| a.0.total_cmp(&b.0));
        for (_, i, j) in wants {
            let unseen = |k: usize| {
                let hides = now.parish.hidden.contains(&self.all[k].who);
                hides
                    || self.stand(k, now).is_none_or(|(at, ..)| {
                        at.distance(player) > SMALL || doors::unseen(at, now)
                    })
            };
            let free = fresh || unseen(i) && unseen(j);
            // One of them in a picture is enough.
            if self.spares(i, now) && free && self.change(i, j, now)? && !fresh {
                break;
            }
        }
        Ok(())
    }

    /// The body with this number is now the one of somebody who had none. Says
    /// whether there was room for it.
    pub(super) fn change(&mut self, i: usize, j: usize, now: &mut Now) -> Result<bool> {
        let Feet::Neighbour(n) = self.all[i].feet else {
            return Ok(false);
        };
        let (Some((from, side, _)), Some((at, front, _))) =
            (self.stand(i, now), self.stand(j, now))
        else {
            return Ok(false);
        };
        self.others.take_room(now.floor, false);
        let taken = self.others(i, now);
        let at = room(now.floor, at, &taken);
        if let Some(at) = at {
            self.others.put(n, [at, front], now.floor)?;
        }
        self.others.take_room(now.floor, true);
        if at.is_none() {
            return Ok(false);
        }
        let [him, other] = self.all.get_disjoint_mut([i, j])?;
        now.parish.hidden.remove(&him.who);
        std::mem::swap(him, other);
        std::mem::swap(&mut him.eyes, &mut other.eyes);
        let on = match std::mem::replace(&mut him.feet, Feet::Neighbour(n)) {
            Feet::Point(_, on) => on,
            _ => None,
        };
        other.feet = Feet::Point([from, side], None);
        for man in [&mut *him, &mut *other] {
            (man.asked, man.way, man.rail, man.grip) = (None, None, None, 0.);
            (man.halts, man.lain) = (None, 0.);
        }
        if matches!(other.goes, Goes::There) {
            other.goes = Goes::Soon;
        }
        match on {
            Some(course) => self.others.send(n, course, him.side),
            None if matches!(him.goes, Goes::There) => him.goes = Goes::Soon,
            None => {}
        }
        self.names.push((i + 1, self.all[i].who.clone()));
        Ok(true)
    }
}
