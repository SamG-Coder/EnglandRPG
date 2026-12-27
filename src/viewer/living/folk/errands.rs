//! Somebody is needed elsewhere. He leaves what he is about and goes there by
//! the same ways as always. If he goes to a person he stops before him and
//! keeps after him. When it is over he goes back to his day.
use super::*;

/// The number of no place: where an errand leads.
pub(super) const ERRAND: usize = usize::MAX;
/// He looks for another way once the other one has moved so many metres, or
/// the point where he has something to do, and sets out again when that one is
/// so much farther off than he wants him.
const MOVED: f32 = 0.6;
const SHIFTED: f32 = 0.25;
const LEAVES: f32 = 0.8;
/// Whoever works somewhere goes back to that point from so far.
const POST: f32 = 0.12;
/// Steps in which he finds the point where he stops, in metres.
const STEP: f32 = 0.1;

impl Villager {
    /// The number of the place to which he goes.
    pub(super) fn aim(&self) -> usize {
        self.errand.map_or(self.place, |_| ERRAND)
    }
}

/// Whether he has him before him from there.
fn sees(floor: &Footing, from: Vec2, to: Vec2) -> bool {
    let high = |p: Vec2| p.extend(floor.ground_height(p) + crate::footing::EYE);
    floor.in_sight(high(from), high(to))
}

/// As much of a way as he goes to come so near.
pub(super) fn up_to(way: &Way, errand: &Errand, floor: &Footing) -> Way {
    let near = |p: Vec2| p.distance(errand.to.into()) < errand.near;
    let mut end = way.length();
    while end > 0. {
        let p = way.at(end - STEP);
        if !near(p) || !sees(floor, p, errand.to.into()) {
            break;
        }
        end -= STEP;
    }
    way.first(end.max(0.))
}

impl Village {
    /// Who has an errand now, and who no longer has one.
    pub(super) fn heed(&mut self, now: &Now) {
        let ends: Vec<Option<Vec2>> = (0..self.all.len())
            .map(|i| self.stand(i, now).map(|(at, ..)| at))
            .collect();
        for (man, at) in self.all.iter_mut().zip(ends) {
            // Whoever cannot walk does not come.
            let errand = now.parish.errands.get(&man.who).copied();
            let errand = errand.filter(|_| !man.lame);
            if errand.is_some() != man.errand.is_some() {
                (man.way, man.asked, man.wait) = (None, None, 0.);
                // Whoever works where he stands anyway only turns to it.
                let post = errand.or(man.errand).is_some_and(|it| it.post.is_some());
                let goal = match (errand, man.round) {
                    (Some(it), _) => Some(it.to.into()),
                    (None, Some(round)) => Some(self.rounds.spot(round, man.place)[0]),
                    _ => None,
                };
                let stays = at
                    .zip(goal)
                    .is_some_and(|(at, goal)| at.distance(goal) < POST);
                let stands = matches!(man.goes, Goes::Nowhere);
                if !(post && stays && stands || matches!(man.goes, Goes::Through(_))) {
                    man.goes = Goes::Soon;
                }
            }
            if man.errand.is_some_and(|it| it.post.is_some())
                && errand.is_none()
                && let Some(round) = man.round
            {
                man.side = self.rounds.spot(round, man.place)[1];
            }
            man.errand = errand;
            if let Some((it, at)) = errand.zip(at) {
                man.side = match it.post {
                    Some(post) => Vec2::from(post.faces).normalize_or(man.side),
                    None => (Vec2::from(it.to) - at).normalize_or(man.side),
                };
            }
        }
    }

    /// Whether he is where he wants to be.
    pub(super) fn is_there(&self, i: usize, at: Vec2, now: &Now) -> bool {
        let man = &self.all[i];
        match (man.errand, man.round) {
            (Some(errand), _) => {
                let to = Vec2::from(errand.to);
                match errand.post {
                    Some(_) => at.distance(to) < POST,
                    None => at.distance(to) < errand.near + LEAVES && sees(now.floor, at, to),
                }
            }
            (None, Some(round)) => at.distance(self.rounds.spot(round, man.place)[0]) <= THERE,
            _ => true,
        }
    }

    /// Whoever he goes to has moved on, and he goes after him without
    /// stopping.
    pub(super) fn follow(&mut self, i: usize, at: Vec2, now: &mut Now) -> Result<()> {
        let man = &mut self.all[i];
        let Some(errand) = man.errand else {
            return Ok(());
        };
        let side = man.side;
        let moved = errand.post.map_or(MOVED, |_| SHIFTED);
        if let Some((_, way)) = man.way.take() {
            let fits = way.at(0.).distance(at) < START;
            let old = self.course(i, now).filter(|_| fits);
            if let Some(course) = old.map(|old| old.onto(way, errand.pace)) {
                self.send(i, course, side, now);
            }
        } else if man.asked.is_none()
            && man.wait <= 0.
            && man.sought.distance(errand.to.into()) > moved
        {
            self.ask(i, ERRAND, None, now)?;
        }
        Ok(())
    }
}
