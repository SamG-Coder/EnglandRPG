//! The people of the village and their daily rounds. The clock says where each
//! of them belongs, and he walks there on his own feet. Where hours go by in
//! one picture he is already there, or on his way.
use super::*;
use crate::{
    parish::{Due, Moment, Person, Rounds},
    people::Walk,
    viewer::neighbours::Neighbours,
    ways::{Body, Course, Way, Ways},
};
use glam::Vec2;
use std::{collections::HashMap, iter, sync::Arc};

/// Nobody is put nearer to somebody else, in metres.
const APART: f32 = 0.9;
/// So far from his place he is still there, for somebody may stand in it.
const THERE: f32 = 2.;
/// Seconds after which he looks for a way again if there was none.
const AGAIN: f32 = 20.;
/// Nobody runs faster, in metres in a second. More is a change of place.
const FAST: f32 = 6.;

/// Somebody with a body. The first is the one who can fight the player, and
/// the duel moves him. The others are neighbours.
struct Villager {
    who: String,
    /// The place where he is, or to which he goes. Nobody knows it of a man
    /// without a round. He stays where he is.
    place: Option<usize>,
    /// Seconds until he looks for a way again.
    wait: f32,
}

struct Village {
    rounds: Rounds,
    ways: Ways,
    /// The ways that somebody goes on every day.
    known: HashMap<[usize; 2], Arc<Way>>,
    men: Vec<Villager>,
    others: Neighbours,
    /// Where the player and the second man were in the last picture.
    stood: Option<[Vec2; 2]>,
}

#[derive(Default)]
pub(super) struct Folk(Option<Village>);

/// Where somebody can stand near this point without touching anybody.
fn room(floor: &Footing, at: Vec2, taken: &[Vec2]) -> Option<Vec2> {
    let ring = (0..24).map(|i| {
        let way = Vec2::from_angle(i as f32 * std::f32::consts::FRAC_PI_4);
        at + way * (0.6 + 0.4 * (i / 8) as f32)
    });
    let fits = |p: &Vec2| {
        // Not behind a wall either.
        let reached = || {
            let eye = floor.step(p.extend(0.), Vec3::ZERO);
            floor.step(eye, (at - *p).extend(0.)).truncate()
        };
        floor.clear(*p)
            && taken.iter().all(|q| q.distance(*p) > APART)
            && reached().distance(at) < 0.5
    };
    iter::once(at).chain(ring).find(fits)
}

impl Folk {
    /// `walks` are the gaits of all actors in the order of the cast.
    pub fn settle(
        &mut self,
        walks: Vec<Arc<Walk>>,
        cast: &[String],
        floor: &mut Footing,
    ) -> Result<()> {
        self.0 = Some(Village::new(Rounds::read()?, walks, cast, floor)?);
        Ok(())
    }
}

impl Village {
    fn new(
        rounds: Rounds,
        walks: Vec<Arc<Walk>>,
        cast: &[String],
        floor: &mut Footing,
    ) -> Result<Self> {
        let ways = Ways::new(floor, &rounds.lanes);
        let mut known = HashMap::new();
        let mut men = vec![];
        for who in &cast[1..] {
            for [from, to] in rounds.of_whom(who).iter().flat_map(|round| round.legs()) {
                let [a, b] = [from, to].map(|i| &rounds.places[i]);
                let way = ways.find(a.at.into(), b.at.into());
                let way = way.with_context(|| format!("no way from {} to {}", a.id, b.id))?;
                known.insert([from, to], Arc::new(way));
            }
            men.push(Villager {
                who: who.clone(),
                place: None,
                wait: 0.,
            });
        }
        let mut walks = walks.into_iter();
        let player = walks.next().context("nobody lives here")?;
        let others: Vec<_> = (walks.skip(1))
            .zip(work::PLACES.map(|days| days[0]))
            .collect();
        ensure!(
            others.len() + 1 == men.len(),
            "a cast has {} men at the most",
            2 + work::PLACES.len()
        );
        Ok(Self {
            rounds,
            ways,
            known,
            men,
            others: Neighbours::new(player, others, floor)?,
            stood: None,
        })
    }

    /// Where he is by the clock, if he has a round, and what is left of his
    /// way there.
    fn by_the_clock(&self, who: &str, now: Moment) -> Option<(usize, Option<Course>)> {
        let round = self.rounds.of_whom(who)?;
        let Due {
            place,
            before,
            since,
        } = round.due(now);
        let way = &self.known[&[before, place]];
        let gone = round.pace * (since / hours::PACE) as f32;
        let course = Course::new(way.clone(), gone, round.pace);
        Some((place, (gone < way.length()).then_some(course)))
    }

    /// Where he was when the village was saved.
    fn as_saved(&self, who: &str, saved: &Person) -> Option<(Vec2, usize, Option<Course>)> {
        let round = self.rounds.of_whom(who)?;
        let place = self.rounds.number(&saved.place)?;
        let at = Vec2::from(saved.at);
        if saved.does.is_some() {
            return Some((at, place, None));
        }
        let way = self.ways.find(at, self.rounds.places[place].at.into())?;
        Some((at, place, Some(Course::new(Arc::new(way), 0., round.pace))))
    }

    /// Where he is, and the way that he goes.
    fn whereabouts<'a>(&'a self, i: usize, now: &'a Now) -> Option<(Vec2, Option<&'a Course>)> {
        if i > 0 {
            return Some(self.others.whereabouts(i - 1));
        }
        let duel = &now.bout.as_ref()?.duel;
        Some((duel.other().0.truncate(), duel.led()))
    }

    /// Everybody is at once where he belongs.
    fn put_all(&mut self, now: &mut Now, frames: &mut [Frame]) -> Result<()> {
        self.others.take_room(now.floor, false);
        let mut taken = vec![now.view.eye.truncate()];
        for (i, man) in self.men.iter().enumerate() {
            // Whoever has no round or no time for it stays where he is.
            if self.rounds.of_whom(&man.who).is_none() || Self::fights(i, now) {
                taken.extend(self.whereabouts(i, now).map(|(at, _)| at));
            }
        }
        for i in 0..self.men.len() {
            self.put(i, now, &mut taken, frames)?;
        }
        self.others.take_room(now.floor, true);
        Ok(())
    }

    fn put(
        &mut self,
        i: usize,
        now: &mut Now,
        taken: &mut Vec<Vec2>,
        frames: &mut [Frame],
    ) -> Result<()> {
        let who = &self.men[i].who;
        let saved = (now.parish.folk.get(who)).and_then(|person| self.as_saved(who, person));
        let clock = || {
            let (place, course) = self.by_the_clock(who, now.parish.now)?;
            let at = Vec2::from(self.rounds.places[place].at);
            Some((course.as_ref().map_or(at, |c| c.place()[0]), place, course))
        };
        let Some((at, place, course)) = saved.or_else(clock) else {
            return Ok(());
        };
        let at = room(now.floor, at, taken).filter(|_| !Self::fights(i, now));
        let Some(at) = at else {
            // Later he comes on his own feet from where he is.
            self.men[i].place = None;
            return Ok(());
        };
        let side = Vec2::from(self.rounds.places[place].faces);
        let front = course.as_ref().map_or(side, |c| c.place()[1]);
        taken.push(at);
        (self.men[i].place, self.men[i].wait) = (Some(place), 0.);
        if i > 0 {
            self.others.put(i - 1, [at, front], now.floor)?;
            if let Some(course) = course {
                self.others.send(i - 1, course, side);
            }
        } else if let Some(bout) = &mut now.bout {
            let eye = now.floor.step(at.extend(0.), Vec3::ZERO);
            frames[1] = bout.set_down(eye, front, now.floor);
            bout.duel.lead(course, side);
        }
        Ok(())
    }

    /// The duel has him, or he lies on the ground.
    fn fights(i: usize, now: &Now) -> bool {
        i == 0 && (now.bout.as_ref()).is_some_and(|bout| !bout.duel.at_peace())
    }

    /// He sets out when his hour has come, or when something has taken him
    /// away from where he belongs.
    fn set_out(&mut self, i: usize, now: &mut Now) {
        let who = &self.men[i].who;
        let (Some(round), Some((at, course))) =
            (self.rounds.of_whom(who), self.whereabouts(i, now))
        else {
            return;
        };
        let place = round.due(now.parish.now).place;
        let there = |place: usize| at.distance(self.rounds.places[place].at.into());
        let lost = course.map_or(there(place) > THERE, |course| course.lost(at));
        let before = self.men[i].place;
        let stays = before == Some(place) && !lost;
        if stays || self.men[i].wait > 0. || Self::fights(i, now) {
            self.men[i].wait -= now.dt;
            return;
        }
        // He may still be on his way from somewhere else.
        let known = before.filter(|b| course.is_none() && there(*b) < 0.3);
        let known = known.and_then(|before| self.known.get(&[before, place]).cloned());
        let found = known.or_else(|| {
            let to = self.rounds.places[place].at;
            self.ways.find(at, to.into()).map(Arc::new)
        });
        let pace = round.pace;
        let man = &mut self.men[i];
        man.place = Some(place);
        let Some(way) = found else {
            man.wait = AGAIN;
            return;
        };
        let course = Course::new(way, 0., pace);
        let side = Vec2::from(self.rounds.places[place].faces);
        match &mut now.bout {
            Some(bout) if i == 0 => bout.duel.lead(Some(course), side),
            _ => self.others.send(i - 1, course, side),
        }
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        let leap = self.stood.is_none() || now.parish.folk.is_empty();
        if leap {
            self.put_all(now, frames)?;
        } else {
            for i in 0..self.men.len() {
                self.set_out(i, now);
            }
        }
        let player = now.view.eye.truncate();
        let second = self.whereabouts(0, now).map_or(player, |(at, _)| at);
        let places = [player, second];
        let stood = self.stood.replace(places).filter(|_| !leap && now.dt > 0.);
        let bodies: [Body; 2] = std::array::from_fn(|i| Body {
            at: places[i],
            velocity: stood.map_or(Vec2::ZERO, |stood| {
                ((places[i] - stood[i]) / now.dt).clamp_length_max(FAST)
            }),
        });
        self.others.travel(&bodies, now.floor, now.dt);
        if let Some(bout) = &mut now.bout {
            bout.duel.mind(self.others.bodies().collect());
        }
        let theirs = (self.others).advance(&frames[0], &now.lens, now.floor, now.dt);
        frames.extend(theirs);
        self.note(now);
        Ok(())
    }

    /// What everybody else can know of them.
    fn note(&self, now: &mut Now) {
        for (i, man) in self.men.iter().enumerate() {
            let Some((place, (at, course))) = man.place.zip(self.whereabouts(i, now)) else {
                continue;
            };
            let place = &self.rounds.places[place];
            let (at, does) = (at.to_array(), course.is_none().then_some(place.does));
            match now.parish.folk.get_mut(&man.who) {
                Some(it) if it.place == place.id => (it.at, it.does) = (at, does),
                _ => {
                    let place = place.id.clone();
                    let person = Person { at, place, does };
                    now.parish.folk.insert(man.who.clone(), person);
                }
            }
        }
    }
}

impl System for Folk {
    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        match &mut self.0 {
            Some(village) => village.advance(now, frames),
            None => Ok(()),
        }
    }
}

#[cfg(test)]
mod tests;
