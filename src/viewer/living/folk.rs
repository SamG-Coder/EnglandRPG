//! The people of the village and their daily rounds. The clock says where each
//! of them belongs, and he walks there on his own feet. Where hours go by in
//! one picture he is already there, or on his way.
use super::*;
use crate::{
    parish::{Moment, Person, Rounds},
    people::Walk,
    viewer::neighbours::Neighbours,
    ways::{Body, Course, Ways},
};
use glam::Vec2;
use std::{iter, sync::Arc};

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
    /// The number of his round.
    round: Option<usize>,
    /// The place where he is, or to which he goes. Nobody knows it of a man
    /// without a round. He stays where he is.
    place: Option<usize>,
    /// Seconds until he looks for a way again.
    wait: f32,
}

struct Village {
    rounds: &'static Rounds,
    ways: Ways,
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
        self.0 = Some(Village::new(Rounds::all(), walks, cast, floor)?);
        Ok(())
    }
}

impl Village {
    fn new(
        rounds: &'static Rounds,
        walks: Vec<Arc<Walk>>,
        cast: &[String],
        floor: &mut Footing,
    ) -> Result<Self> {
        let ways = Ways::new(floor, &rounds.lanes);
        let men: Vec<_> = (cast[1..].iter())
            .map(|who| Villager {
                who: who.clone(),
                round: rounds.number(who),
                place: None,
                wait: 0.,
            })
            .collect();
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
            men,
            others: Neighbours::new(player, others, floor)?,
            stood: None,
        })
    }

    /// Where he is by the clock, and what is left of his way there.
    fn by_the_clock(&self, round: usize, now: Moment) -> (usize, Option<Course>) {
        let due = self.rounds.due(round, now, false);
        let [from, to] = [due.before, due.place].map(|place| self.rounds.spot(round, place)[0]);
        let pace = self.rounds.rounds[round].pace;
        let gone = pace * (due.since / hours::PACE) as f32;
        let way = (gone < 2. * from.distance(to)).then(|| self.ways.find(from, to));
        let course = (way.flatten())
            .filter(|way| gone < way.length())
            .map(|way| Course::new(Arc::new(way), gone, pace));
        (due.place, course)
    }

    /// Where he was when the village was saved.
    fn as_saved(&self, round: usize, saved: &Person) -> Option<(Vec2, usize, Option<Course>)> {
        let place = self.rounds.place(&saved.place)?;
        let at = Vec2::from(saved.at);
        if saved.does.is_some() {
            return Some((at, place, None));
        }
        let way = self.ways.find(at, self.rounds.spot(round, place)[0])?;
        let course = Course::new(Arc::new(way), 0., self.rounds.rounds[round].pace);
        Some((at, place, Some(course)))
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
            if man.round.is_none() || Self::fights(i, now) {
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
        let Some(round) = self.men[i].round else {
            return Ok(());
        };
        let saved = now.parish.folk.get(&self.men[i].who);
        let saved = saved.and_then(|person| self.as_saved(round, person));
        let (at, place, course) = saved.unwrap_or_else(|| {
            let (place, course) = self.by_the_clock(round, now.parish.now);
            let at = self.rounds.spot(round, place)[0];
            (course.as_ref().map_or(at, |c| c.place()[0]), place, course)
        });
        let at = room(now.floor, at, taken).filter(|_| !Self::fights(i, now));
        let Some(at) = at else {
            // Later he comes on his own feet from where he is.
            self.men[i].place = None;
            return Ok(());
        };
        let side = self.rounds.spot(round, place)[1];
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
        let (Some(round), Some((at, course))) = (self.men[i].round, self.whereabouts(i, now))
        else {
            return;
        };
        let place = self.rounds.due(round, now.parish.now, false).place;
        let [spot, side] = self.rounds.spot(round, place);
        let lost = course.map_or(at.distance(spot) > THERE, |course| course.lost(at));
        let stays = self.men[i].place == Some(place) && !lost;
        if stays || self.men[i].wait > 0. || Self::fights(i, now) {
            self.men[i].wait -= now.dt;
            return;
        }
        let found = self.ways.find(at, spot);
        let man = &mut self.men[i];
        man.place = Some(place);
        let Some(way) = found else {
            man.wait = AGAIN;
            return;
        };
        let course = Course::new(Arc::new(way), 0., self.rounds.rounds[round].pace);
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
                    let person = Person {
                        at,
                        faces: [0.; 2],
                        place: place.id.clone(),
                        does,
                        called: None,
                    };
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
