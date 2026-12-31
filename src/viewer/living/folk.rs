//! The people of the village and their daily rounds. The clock says where each
//! of them belongs. Whoever has a body walks there on his own feet. Of all the
//! others only a point goes on, which nobody sees. Where hours go by in one
//! picture everybody is already there, or on his way.
use super::*;
use crate::{
    parish::{Act, Days, Errand, Moment, Person, Rounds, route::Haul, words::Words},
    people::{
        Walk,
        work::{Grip, Hand, Trunk, part},
    },
    viewer::neighbours::{self, Neighbours},
    ways::{Body, Closed, Course, Finder, Way, Ways},
};
use errands::ERRAND;
use eyes::Eyes;
use glam::Vec2;
use manners::Swing;
use std::{collections::BTreeSet, iter, sync::Arc};

mod bodies;
mod doors;
mod errands;
mod eyes;
mod manners;
mod seats;
mod talk;
mod wounds;

/// Nobody is put nearer to somebody else, in metres.
const APART: f32 = 0.9;
/// Whoever is buried is so far from the corner of all that anybody can walk
/// on, in metres.
const BURIED: f32 = 1.;
/// So far from his place he is still there, for somebody may stand in it. So
/// far from the start of a way it is still his.
const THERE: f32 = 2.;
const START: f32 = 0.7;
/// How much longer a way is than the straight line, more or less, and how many
/// metres it can lead round a house besides.
const WINDING: f32 = 1.3;
const ROUND: f32 = 40.;
/// Seconds after which he looks for a way again if there was none.
const AGAIN: f32 = 20.;
/// Nobody runs faster, in metres in a second. More is a change of place.
const FAST: f32 = 6.;
/// So many seconds after a night has gone by in one picture nobody has seen
/// yet where the others are.
const FRESH: f32 = 0.3;
/// Farther than anybody goes between two pictures, in metres: the player has been
/// put somewhere else, and nobody has seen yet who is there.
const LEAP: f32 = 20.;
/// In one picture so many people ask at the most where they have to be, and
/// so many ways are looked for at once for those whom nobody sees.
const LOOKS: usize = 6;
const ASKS: usize = 2;
/// Seconds of the village before he sets out in which he makes up his mind
/// about the way.
const AHEAD: f64 = 1800.;
/// It rains when more falls than in a drizzle. So many seconds later the
/// ground is still wet, and so many seconds one takes longer than another to
/// go in. C
const RAIN: f32 = 0.25;
const WET: f64 = 2. * 3600.;
const SLOW: f64 = 200.;

/// What moves somebody.
enum Feet {
    /// He stands against the player, or round him with others, and the duel
    /// moves him.
    Duel,
    Neighbour(usize),
    /// Nobody sees him. What goes on is a point, and the side before it.
    Point([Vec2; 2], Option<Course>),
}

/// What he is about.
enum Goes {
    /// He is at his place.
    Nowhere,
    /// He has to go there, and has no way yet or waits a little.
    Soon,
    /// He is on his way.
    There,
    /// He makes room for somebody first.
    Aside,
    /// He opens the gate and shuts it behind him.
    Through(Swing),
}

struct Villager {
    who: String,
    feet: Feet,
    /// The number of his round. Whoever has none stays where he is.
    round: Option<usize>,
    /// The number of the body that he shares with others.
    body: Option<usize>,
    goes: Goes,
    /// The place where he is, or to which he goes, and the one after it.
    place: usize,
    next: Option<usize>,
    /// Seconds of the village until he goes on to that one, and whether he
    /// lives by the rules for wet ground.
    left: f64,
    wet: bool,
    /// He cannot walk, and for how long he has lain somewhere without being
    /// seen.
    lame: bool,
    lain: f64,
    /// What he has before him where he stands.
    side: Vec2,
    /// A question for a way that is still open, by its number, and a way that
    /// is found, with the places to which they lead.
    asked: Option<(u64, usize)>,
    way: Option<(usize, Arc<Way>)>,
    /// When he set out, while nobody knows yet how far he has come since.
    since: Option<Moment>,
    /// Somebody needs him elsewhere, and where that was when he last asked for
    /// the way.
    errand: Option<Errand>,
    sought: Vec2,
    /// Seconds until he goes on, or asks for a way again.
    wait: f32,
    /// Where somebody is who speaks to him, and the side that he turns to
    /// where he has to stop on his way.
    called: Option<Vec2>,
    halts: Option<Vec2>,
    /// Which hand he has on a leaf, where that is and which way the rail runs
    /// there, as he sees it, and how far the hand has gone to it, up to one.
    rail: Option<(usize, [Vec3; 2])>,
    grip: f32,
    eyes: Eyes,
    /// The bed or the bench that he uses, and how far he is with that.
    seat: Option<usize>,
    body_rests: rest::Body,
    /// How often the player has spoken to him at this place, and when he last
    /// asked the player to let him pass.
    said: [usize; 2],
    asks: Option<Moment>,
}

struct Village {
    rounds: &'static Rounds,
    days: Days,
    finder: Finder<(usize, u64)>,
    questions: u64,
    /// First those with a body, and then all others.
    all: Vec<Villager>,
    bodies: usize,
    /// Who of them has the place against the player.
    second: usize,
    walks: Vec<Arc<Walk>>,
    others: Neighbours,
    /// Places among those whose people are with the duel just now.
    left: Vec<usize>,
    /// Seconds of the village in one second of a walk.
    clock: f64,
    /// Seconds since everybody was put where he belongs.
    fresh: f32,
    /// How many can still ask in this picture where they have to be.
    looks: usize,
    /// Where the player and the second man were in the last picture.
    stood: Option<[Vec2; 2]>,
    /// Whose body each of those is that have changed in this picture, by the
    /// number of the actor.
    names: Vec<(usize, String)>,
    /// Whom a review has just put somewhere, and what he has before him.
    /// The last one says that he has to be there.
    brought: Vec<(String, [Vec2; 2], bool)>,
    /// Who sits on something that takes him along, and who has done so until
    /// now.
    riders: Vec<(String, [Vec2; 2])>,
    carried: Vec<usize>,
    /// Who drives a cart today, and the place where he is out of the way. Some
    /// of them have just left this place with it.
    roads: Vec<(String, usize)>,
    gone: Vec<String>,
    /// The beds and benches that this place has for them.
    seats: Vec<crate::people::Seat>,
    words: Words,
    /// Whom the story needs here now, and seconds since that was looked up.
    needed: BTreeSet<String>,
    asked: f32,
}

#[derive(Default)]
pub(super) struct Folk(Option<Village>);

/// So many rings of eight points round a place are tried. On some doorsteps
/// of a city five people belong at night.
const RINGS: usize = 8;

/// Where somebody can stand near this point without touching anybody.
fn room(floor: &Footing, at: Vec2, taken: &[Vec2]) -> Option<Vec2> {
    let ring = (0..RINGS * 8).map(|i| {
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

/// One of those whom the duel moves has been put somewhere else and stands
/// there like this. Their poses come after that of the player.
fn shows(frames: &mut [Frame], pose: Option<(usize, Frame)>) {
    if let Some((k, frame)) = pose
        && let Some(his) = frames.get_mut(k + 1)
    {
        *his = frame;
    }
}

/// The village remembers when it rained.
fn rain(now: &mut Now, leap: bool) {
    if now.weather.rate < RAIN {
        return;
    }
    let time = now.parish.now;
    let began = now
        .parish
        .rain
        .filter(|[_, until]| time.since(*until) < WET);
    // After a leap nobody has seen it begin.
    let before = time.after(if leap { -WET } else { 0. });
    now.parish.rain = Some([began.map_or(before, |[from, _]| from), time]);
}

impl Folk {
    /// `walks` are the gaits of all actors in the order of the cast, and
    /// `place` is where they live.
    pub fn settle(
        &mut self,
        place: Place,
        walks: Vec<Arc<Walk>>,
        cast: &[String],
        doubles: &[Vec<String>],
        now: Moment,
        floor: &mut Footing,
    ) -> Result<()> {
        let mut village = Village::new(Rounds::at(place), walks, cast, now, floor)?;
        village.look_alike(doubles)?;
        self.0 = Some(village);
        Ok(())
    }

    /// Who each actor is from the next picture on, if it is somebody else.
    pub fn names(&mut self) -> Vec<(usize, String)> {
        let village = self.0.as_mut();
        village.map_or(vec![], |it| std::mem::take(&mut it.names))
    }

    /// What they can sit and lie on there.
    pub fn has_seats(&mut self, seats: &[crate::people::Seat]) {
        if let Some(village) = &mut self.0 {
            village.has_seats(seats);
        }
    }

    /// These sit on something that goes about, or climb up to it, and have that
    /// side before them. Everybody else goes his own ways.
    pub fn ridden(&mut self, who: Vec<(String, [Vec2; 2])>) {
        if let Some(village) = &mut self.0 {
            village.riders = who;
        }
    }

    /// This one goes on here in the same step, out of the place of the others,
    /// whose measures lie so far from these.
    pub fn takes_over(&mut self, from: &mut Self, who: &str, by: Vec3, floor: &mut Footing) {
        let Some((own, his)) = self.0.as_mut().zip(from.0.as_mut()) else {
            return;
        };
        let number = |all: &Village| all.all.iter().position(|man| man.who == who);
        let Some((i, k)) = number(own).zip(number(his)) else {
            return;
        };
        let (Feet::Neighbour(n), Feet::Neighbour(m)) = (&own.all[i].feet, &his.all[k].feet) else {
            return;
        };
        let Some(mut stand) = his.others.leave(*m) else {
            return;
        };
        stand.shift(by);
        // Nobody sets him down any more where he was put until now.
        own.carried.retain(|it| *it != i);
        own.brought.retain(|(it, ..)| it != who);
        let walks = stand.course.is_some();
        own.others.come(*n, stand, floor);
        let far = by.truncate();
        let (man, was) = (&mut own.all[i], &his.all[k]);
        (man.way, man.asked, man.since) = (None, None, None);
        (man.side, man.wait) = (was.side, 0.);
        man.errand = was.errand.map(|it| it.shifted(by));
        man.sought = was.sought + far;
        man.goes = if walks { Goes::There } else { Goes::Soon };
    }

    /// From the next picture on he is not in this place any more.
    pub fn sends_away(&mut self, who: &str) {
        if let Some(village) = &mut self.0 {
            village.gone.push(who.into());
        }
    }

    /// From the next picture on he is there and has this side before him.
    pub fn bring(&mut self, who: &str, place: [Vec2; 2]) {
        if let Some(village) = &mut self.0 {
            village.brought.push((who.into(), place, true));
        }
    }

    /// The same if there is room for him. Otherwise he comes on his own feet.
    pub fn bring_if_free(&mut self, who: &str, place: [Vec2; 2]) {
        if let Some(village) = &mut self.0 {
            village.brought.push((who.into(), place, false));
        }
    }
}

impl Village {
    fn new(
        rounds: &'static Rounds,
        walks: Vec<Arc<Walk>>,
        cast: &[String],
        now: Moment,
        floor: &mut Footing,
    ) -> Result<Self> {
        ensure!(walks.len() == cast.len(), "somebody in the cast is missing");
        let mut all = vec![];
        let mut add = |who: &String, feet: Feet| {
            let round = rounds.number(who);
            all.push(Villager {
                who: who.clone(),
                feet,
                round,
                body: None,
                goes: Goes::Soon,
                place: 0,
                next: None,
                left: 0.,
                wet: false,
                lame: false,
                lain: 0.,
                side: Vec2::NEG_Y,
                asked: None,
                way: None,
                since: None,
                errand: None,
                sought: Vec2::ZERO,
                wait: 0.,
                called: None,
                halts: None,
                rail: None,
                grip: 0.,
                eyes: Eyes::new(all.len()),
                seat: None,
                body_rests: rest::Body::default(),
                said: [0; 2],
                asks: None,
            });
        };
        for (i, who) in cast.iter().skip(1).enumerate() {
            add(who, i.checked_sub(1).map_or(Feet::Duel, Feet::Neighbour));
        }
        for round in &rounds.rounds {
            if !cast.contains(&round.who) {
                add(&round.who, Feet::Point([Vec2::ZERO; 2], None));
            }
        }
        let (player, walks) = walks.split_first().context("nobody lives here")?;
        // They stand anywhere until the clock puts them in their places.
        let (mut others, mut taken) = (vec![], vec![]);
        for (n, walk) in walks.iter().skip(1).enumerate() {
            let man = &all[n + 1];
            let place = match man.round {
                Some(round) => rounds.spot(round, rounds.due(round, now, false).place),
                None => (work::PLACES.get(n))
                    .with_context(|| format!("nobody knows where {} belongs", man.who))?[0],
            };
            let at = room(floor, place[0], &taken)
                .with_context(|| format!("there is no room for {}", man.who))?;
            taken.push(at);
            others.push((walk.clone(), [at, place[1]]));
        }
        Ok(Self {
            rounds,
            days: rounds.days(now),
            finder: Finder::new(Ways::new(floor, &rounds.lanes))?,
            questions: 0,
            bodies: cast.len() - 1,
            second: 0,
            walks: walks.to_vec(),
            all,
            others: Neighbours::new(player.clone(), others, floor)?,
            left: vec![],
            clock: hours::PACE,
            fresh: 0.,
            looks: 0,
            stood: None,
            names: vec![],
            brought: vec![],
            riders: vec![],
            carried: vec![],
            roads: vec![],
            gone: vec![],
            seats: vec![],
            words: Words::default(),
            needed: BTreeSet::new(),
            asked: f32::MAX,
        })
    }

    /// Where he is, what his body faces, and the way that he goes. Nothing for
    /// somebody who is buried.
    fn stand<'a>(&'a self, i: usize, now: &'a Now) -> Option<(Vec2, Vec2, Option<&'a Course>)> {
        if now.parish.buried.contains(&self.all[i].who) {
            return None;
        }
        match &self.all[i].feet {
            Feet::Duel => {
                let duel = &now.bout.as_ref()?.duel;
                let (eye, front) = duel.stands(i + 1)?;
                Some((eye.truncate(), front, duel.way_of(i + 1)))
            }
            Feet::Neighbour(n) => Some(self.others.whereabouts(*n)),
            Feet::Point([at, front], course) => Some((*at, *front, course.as_ref())),
        }
    }

    fn course<'a>(&'a mut self, i: usize, now: &'a mut Now) -> Option<&'a mut Course> {
        match &mut self.all[i].feet {
            Feet::Duel => now.bout.as_mut()?.duel.way_of_mut(i + 1),
            Feet::Neighbour(n) => self.others.course(*n),
            Feet::Point(_, course) => course.as_mut(),
        }
    }

    /// He goes this way from where he is, and has that side before him at its
    /// end.
    fn send(&mut self, i: usize, course: Course, side: Vec2, now: &mut Now) {
        let man = &mut self.all[i];
        man.side = side;
        let post = man.errand.and_then(|errand| errand.post);
        let course = course.touching(post.is_some_and(|post| post.touches));
        match &mut man.feet {
            Feet::Duel => {
                if let Some(bout) = &mut now.bout {
                    bout.duel.leads(i + 1, Some(course), side);
                }
            }
            Feet::Neighbour(n) => self.others.send(*n, course, side),
            Feet::Point(_, own) => *own = Some(course),
        }
    }

    /// He is here at once and looks that way. Not if there is no room for
    /// him.
    fn set_down(
        &mut self,
        i: usize,
        [at, side]: [Vec2; 2],
        taken: &[Vec2],
        now: &mut Now,
        frames: &mut [Frame],
    ) -> Result<bool> {
        if let Feet::Point(point, course) = &mut self.all[i].feet {
            (*point, *course) = ([at, side], None);
            return Ok(true);
        }
        let Some(at) = room(now.floor, at, taken) else {
            return Ok(false);
        };
        match (&self.all[i].feet, &mut now.bout) {
            (Feet::Neighbour(n), _) => self.others.put(*n, [at, side], now.floor)?,
            (_, Some(bout)) => {
                let eye = now.floor.step(at.extend(0.), Vec3::ZERO);
                shows(frames, bout.puts(i + 1, eye, side, now.floor));
            }
            _ => return Ok(false),
        }
        Ok(true)
    }

    /// Whoever has been killed lies where he fell until somebody has found him
    /// and they carry him to the church, when nobody looks. When hours have
    /// gone by, or all wounds are healed because the duel has begun anew, he is
    /// there no more, and somebody has found him meanwhile. What the duel still
    /// has of him is out of everybody's way.
    fn bury(&mut self, leap: bool, now: &mut Now, frames: &mut [Frame]) {
        for (i, man) in self.all.iter().enumerate() {
            let lies = |bout: &&mut Bout| i < self.bodies && bout.duel.lies(i + 1);
            let lies = now.bout.as_ref().is_some_and(lies);
            if !now.parish.is_dead(&man.who) {
                continue;
            }
            let carried = || {
                let at = now.parish.folk.get(&man.who).map(|it| Vec2::from(it.at));
                let feet = at.map(|at| at.extend(now.floor.ground_height(at)));
                let hidden = feet.is_none_or(|at| !neighbours::seen(at, true, &now.lens));
                hidden && now.parish.is_carried(&man.who)
            };
            if lies && !leap && !carried() {
                continue;
            }
            // One who was killed in another place is found there and not here.
            now.parish.comes_out(&man.who);
            now.parish.bury(&man.who);
            match (&man.feet, &mut now.bout) {
                (Feet::Neighbour(n), _) => self.others.bury(*n, now.floor),
                (Feet::Duel, Some(bout)) => {
                    let corner = now.floor.bounds()[0] + BURIED;
                    let far = |(eye, _): (Vec3, Vec2)| eye.truncate().distance(corner) > START;
                    if bout.duel.stands(i + 1).is_some_and(far) {
                        let eye = now.floor.step(corner.extend(0.), Vec3::ZERO);
                        shows(frames, bout.puts(i + 1, eye, Vec2::Y, now.floor));
                    }
                }
                _ => {}
            }
        }
    }

    /// The duel has him, or he lies on the ground.
    fn fights(&self, i: usize, now: &Now) -> bool {
        now.bout
            .as_ref()
            .is_some_and(|bout| match self.all[i].feet {
                Feet::Duel => !bout.duel.is_calm(i + 1),
                Feet::Neighbour(_) => bout.duel.lies(i + 1),
                Feet::Point(..) => false,
            })
    }

    /// Whether he goes in, or stays there, because of the rain.
    fn wet(&self, i: usize, now: &Now) -> bool {
        let slow = SLOW * (0.618034 * i as f64).fract();
        now.parish.rain.is_some_and(|[from, until]| {
            now.parish.now.since(from) > slow && now.parish.now.since(until) < WET + 4. * slow
        })
    }

    /// Everybody is at once where he belongs, or where he was when the
    /// village was saved.
    fn put_all(&mut self, now: &mut Now, frames: &mut [Frame]) -> Result<()> {
        let time = now.parish.now;
        (self.days, self.fresh) = (self.rounds.days(time), 0.);
        manners::let_go(now, Some(1.));
        self.others.take_room(now.floor, false);
        let mut taken = vec![now.view.eye.truncate()];
        for i in 0..self.bodies {
            // Whoever has no round or no time for it stays where he is.
            if self.all[i].round.is_none() || self.fights(i, now) {
                taken.extend(self.stand(i, now).map(|(at, ..)| at));
            }
        }
        for i in 0..self.all.len() {
            let Some(round) = self.all[i].round else {
                continue;
            };
            if now.parish.buried.contains(&self.all[i].who) {
                continue;
            }
            let wet = self.wet(i, now);
            let due = self.due(i, round, wet, time);
            let man = &mut self.all[i];
            (man.asked, man.way, man.next, man.since) = (None, None, None, None);
            (man.left, man.wet, man.wait) = (0., wet, 0.);
            (man.grip, man.errand) = (0., None);
            let known = |it: &Person| Some((self.rounds.place(&it.place)?, it.clone()));
            let was = now.parish.folk.get(&man.who).filter(|_| !man.lame);
            let place = match was.and_then(known) {
                Some((place, it)) => {
                    let at = [it.at.into(), Vec2::from(it.faces).normalize_or(man.side)];
                    (man.place, man.goes) = (place, Goes::Soon);
                    if it.does.is_some() {
                        man.goes = Goes::Nowhere;
                    }
                    at
                }
                None => {
                    let ends = [due.before, due.place].map(|place| self.rounds.spot(round, place));
                    let gone = self.rounds.rounds[round].pace * (due.since / self.clock) as f32;
                    (man.place, man.left, man.goes) = (due.place, due.left, Goes::Nowhere);
                    let walks = self.rounds.places[due.place].sells.is_none();
                    if walks && gone < WINDING * ends[0][0].distance(ends[1][0]) + ROUND {
                        man.goes = Goes::Soon;
                        man.since = Some(time.after(-due.since));
                        ends[0]
                    } else {
                        ends[1]
                    }
                }
            };
            man.side = place[1];
            if self.fights(i, now) || !self.set_down(i, place, &taken, now, frames)? {
                // Later he comes on his own feet from where he is.
                self.all[i].goes = Goes::Soon;
            } else if i < self.bodies {
                taken.extend(self.stand(i, now).map(|(at, ..)| at));
            }
        }
        self.others.take_room(now.floor, true);
        Ok(())
    }

    /// It is time to go on, or it begins to rain.
    fn look_up(&mut self, i: usize, now: &Now) {
        let wet = self.wet(i, now);
        let man = &mut self.all[i];
        let Some(round) = man.round else {
            return;
        };
        man.left -= now.passed;
        man.wait -= now.dt;
        if man.left > 0. && man.wet == wet || self.looks == 0 {
            return;
        }
        self.looks -= 1;
        let due = self.due(i, round, wet, now.parish.now);
        let man = &mut self.all[i];
        (man.left, man.wet, man.next) = (due.left, wet, None);
        if due.place != man.place {
            man.place = due.place;
            if man.errand.is_none() {
                man.wait = 0.;
                if !matches!(man.goes, Goes::Through(_)) {
                    man.goes = Goes::Soon;
                }
            }
        }
    }

    /// Looks for a way for him from where he is, which does not go through
    /// whoever stands before him.
    fn ask(&mut self, i: usize, place: usize, before: Option<Vec2>, now: &Now) -> Result<()> {
        let hidden = i >= self.bodies;
        let ends = self.stand(i, now).map(|(at, ..)| at);
        let place = ends.map_or(place, |at| self.by_way_of(i, place, at));
        let man = &self.all[i];
        let ends = ends.zip(match place {
            ERRAND => man.errand.map(|errand| errand.to.into()),
            _ => man.round.map(|round| self.rounds.spot(round, place)[0]),
        });
        let Some((at, spot)) = ends.filter(|_| !hidden || self.finder.open() < ASKS) else {
            return Ok(());
        };
        let man = &mut self.all[i];
        man.sought = spot;
        // Nothing is in his way behind the board of a shop, but no street
        // leads out of there.
        let inside = [at, spot].map(|p| self.rounds.inside(p));
        if inside[0] != inside[1] {
            man.wait = AGAIN;
            return Ok(());
        }
        if at.distance(spot) < 0.3 || inside[0] {
            man.way = Some((place, Arc::new(Way::through(vec![at, spot]))));
            return Ok(());
        }
        self.questions += 1;
        man.asked = Some((self.questions, place));
        let mut closed = manners::half_shut(now);
        closed.extend(before.map(Closed::person));
        closed.extend(now.stands.iter().copied());
        self.finder.ask((i, self.questions), [at, spot], closed)
    }

    fn answer(&mut self, (i, question): (usize, u64), way: Option<Way>, floor: &Footing) {
        let man = &mut self.all[i];
        if let Some((_, place)) = man.asked.take_if(|(open, _)| *open == question) {
            if way.is_none() {
                man.wait = AGAIN;
            }
            let short = |way: Way| match man.errand.filter(|_| place == ERRAND) {
                Some(errand) => errands::up_to(&way, &errand, floor),
                None => way,
            };
            man.way = way.map(|way| (place, Arc::new(short(way))));
        }
    }

    /// He does what he is about.
    fn go_on(&mut self, i: usize, now: &mut Now, frames: &mut [Frame]) -> Result<()> {
        let Some(round) = self.all[i].round else {
            return Ok(());
        };
        if self.fights(i, now) {
            if matches!(self.all[i].goes, Goes::Through(_)) {
                manners::let_go(now, None);
                self.all[i].goes = Goes::Soon;
            }
            return Ok(());
        }
        let Some((at, _, course)) = self.stand(i, now) else {
            return Ok(());
        };
        let (walks, lost) = (course.is_some(), course.is_some_and(|c| c.lost(at)));
        let there = self.is_there(i, at, now);
        let man = &mut self.all[i];
        match man.goes {
            Goes::Nowhere if !there => man.goes = Goes::Soon,
            Goes::Nowhere if man.errand.is_none() => self.look_ahead(i, round, now)?,
            Goes::Nowhere => {}
            Goes::There if lost => man.goes = Goes::Soon,
            Goes::There if walks => {
                self.follow(i, at, now)?;
                self.mind_the_way(i, now)?;
            }
            Goes::There => man.goes = Goes::Nowhere,
            Goes::Aside if !walks => man.goes = Goes::Soon,
            Goes::Through(swing) => self.go_through(i, swing, now),
            Goes::Aside | Goes::Soon => {}
        }
        let man = &mut self.all[i];
        if !matches!(man.goes, Goes::Soon) || man.wait > 0. || man.called.is_some() {
            return Ok(());
        }
        if self.comes_from_inside(i, round, now, frames)? {
            return Ok(());
        }
        let man = &mut self.all[i];
        if now.parish.hidden.contains(&man.who) && !self.comes_out(i, now) {
            return Ok(());
        }
        let man = &mut self.all[i];
        let (aim, waits) = (man.aim(), man.asked.is_some());
        let place = self.by_way_of(i, aim, at);
        let man = &mut self.all[i];
        let way = man.way.take();
        match way.filter(|(to, way)| *to == place && way.at(0.).distance(at) < START) {
            Some((_, way)) => self.set_out(i, round, way, now, frames),
            None if waits => Ok(()),
            None => self.ask(i, place, None, now),
        }
    }

    /// He knows where he goes next, and the way there before his hour comes.
    fn look_ahead(&mut self, i: usize, round: usize, now: &Now) -> Result<()> {
        let man = &mut self.all[i];
        if man.left > AHEAD || man.wait > 0. || man.way.is_some() || man.asked.is_some() {
            return Ok(());
        }
        let next = match man.next {
            Some(next) => next,
            None if self.looks == 0 => return Ok(()),
            None => {
                self.looks -= 1;
                let then = now.parish.now.after(man.left + 1.);
                self.rounds.due(round, then, man.wet).place
            }
        };
        man.next = Some(next);
        self.ask(i, next, None, now)
    }

    /// He sets out on this way. If he should have done so while nobody looked
    /// he has already come as far as he would have by now.
    fn set_out(
        &mut self,
        i: usize,
        round: usize,
        way: Arc<Way>,
        now: &mut Now,
        frames: &mut [Frame],
    ) -> Result<()> {
        let man = &mut self.all[i];
        let (pace, side) = match man.errand {
            Some(errand) => (errand.pace, man.side),
            None => {
                let [_, side] = self.rounds.spot(round, man.place);
                (self.rounds.rounds[round].pace, side)
            }
        };
        let since = man
            .since
            .take()
            .map_or(0., |then| now.parish.now.since(then));
        let gone = (pace * (since / self.clock) as f32).min(way.length() - 0.02);
        man.goes = Goes::There;
        let mut course = match self.course(i, now) {
            Some(old) => old.onto(way.clone(), pace),
            None => Course::new(way.clone(), 0., pace),
        };
        if gone > 0. {
            let late = Course::new(way, gone, pace);
            let there = late.place();
            let seen = |p: Vec2| {
                let feet = p.extend(now.floor.ground_height(p));
                neighbours::seen(feet, true, &now.lens)
            };
            let hidden = i >= self.bodies
                || self.fresh < FRESH
                || ![course.ahead(0.), there[0]].into_iter().any(seen);
            if hidden {
                self.others.take_room(now.floor, false);
                let taken = self.others(i, now);
                if self.set_down(i, there, &taken, now, frames)? {
                    course = late;
                }
                self.others.take_room(now.floor, true);
            }
        }
        self.send(i, course, side, now);
        Ok(())
    }

    /// The player, and everybody who has a body.
    fn people(&self, now: &Now) -> Vec<(Option<usize>, Vec2)> {
        let bodies = (0..self.bodies).filter_map(|i| Some((Some(i), self.stand(i, now)?.0)));
        iter::once((None, now.view.eye.truncate()))
            .chain(bodies)
            .collect()
    }

    /// Where all of them are but for this one.
    fn others(&self, i: usize, now: &Now) -> Vec<Vec2> {
        let all = self.people(now).into_iter();
        let all = all.filter(|(who, _)| *who != Some(i));
        all.map(|(_, at)| at).collect()
    }

    /// Whom somebody speaks to, and where that one is.
    fn hear(&mut self, now: &mut Now) {
        let time = now.parish.now;
        for man in &mut self.all {
            (man.called, man.halts) = (None, None);
        }
        for (who, it) in &mut now.parish.folk {
            it.called = it.called.filter(|(_, until)| *until > time);
            if let Some((from, _)) = it.called
                && let Some(man) = self.all.iter_mut().find(|man| man.who == *who)
            {
                man.called = Some(from.into());
            }
        }
    }

    /// Where everybody turns to, and whom he looks at.
    fn turn(&mut self, now: &mut Now, player: Vec3) {
        let mut heads = vec![player.truncate()];
        heads.extend((0..self.bodies).map(|i| {
            let there = self.stand(i, now).map(|(at, ..)| at);
            there.unwrap_or(Vec2::splat(f32::MAX))
        }));
        let floor = &*now.floor;
        let head = |k: usize| {
            let high = |p: Vec2| p.extend(floor.ground_height(p) + crate::footing::EYE);
            if k == 0 { player } else { high(heads[k]) }
        };
        for i in 0..self.bodies {
            // Whoever has no round is left alone.
            let stands = self.stand(i, now).filter(|_| self.all[i].round.is_some());
            let Some((at, front, course)) = stands else {
                continue;
            };
            let walks = course.is_some();
            let busy = self.fights(i, now);
            let man = &mut self.all[i];
            let does = (matches!(man.goes, Goes::Nowhere) && man.errand.is_none())
                .then(|| self.rounds.places[man.place].does);
            let mut eyes = (man.eyes)
                .advance(i + 1, front, walks, &heads, now.dt)
                .filter(|_| !matches!(does, Some(Act::Sleep | Act::Pray)))
                .map(head);
            let mut side = man.side;
            let post = man.errand.filter(|_| !walks).and_then(|it| it.post);
            let works = post.is_some_and(|it| it.busy);
            let goal = man.errand.filter(|it| it.post.is_none());
            if let Some(from) = man.called.or(goal.map(|it| it.to.into())) {
                if !works {
                    side = (from - at).normalize_or(side);
                }
                let near = |k: &usize| heads[*k].distance(from) < 1.;
                let whom = (0..heads.len()).filter(|k| *k != i + 1).find(near);
                eyes = whom
                    .map(head)
                    .or(Some(from.extend(floor.ground_height(from) + 1.5)));
            } else if let Some(post) = post {
                eyes = Some(post.looks.into());
            }
            match (&self.all[i].feet, &mut now.bout) {
                (Feet::Duel, Some(bout)) => {
                    bout.duel.turns(i + 1, side, eyes.filter(|_| !busy));
                }
                (Feet::Neighbour(n), _) => self.others.turn(*n, side, eyes),
                _ => {}
            }
        }
    }

    /// Where the duel has begun anew it has put the second man somewhere else.
    /// He goes on from where he was.
    fn come_back(&mut self, now: &mut Now, frames: &mut [Frame]) -> Result<()> {
        let i = self.second;
        let second = self.stand(i, now).filter(|_| self.bodies > 0);
        let Some(([_, was], (at, ..))) = self.stood.zip(second) else {
            return Ok(());
        };
        if at.distance(was) < START || self.all[i].round.is_none() || self.fights(i, now) {
            return Ok(());
        }
        let known = now.parish.folk.get(&self.all[i].who);
        let faces = known.map_or(self.all[i].side, |it| it.faces.into());
        let others = self.others(i, now);
        self.set_down(i, [was, faces], &others, now, frames)?;
        if matches!(self.all[i].goes, Goes::Through(_)) {
            manners::let_go(now, None);
        }
        if !matches!(self.all[i].goes, Goes::Nowhere) {
            self.all[i].goes = Goes::Soon;
        }
        Ok(())
    }

    /// Somebody else is to stand against the player. The two of them change
    /// over, and each goes on with what he was about.
    fn change_over(&mut self, now: &mut Now) {
        let with = now.parish.fight.with.as_ref();
        let named = |man: &Villager| Some(&man.who) == with;
        let next = self.all[..self.bodies].iter().position(named);
        let (Some(next), Some(bout)) = (next, &mut now.bout) else {
            return;
        };
        let Feet::Neighbour(n) = self.all[next].feet else {
            return;
        };
        if !bout.duel.idle() {
            return;
        }
        let Some(last) = (self.others.leave(n)).and_then(|stand| bout.face(next + 1, stand)) else {
            return;
        };
        self.others.come(n, last, now.floor);
        self.all[self.second].feet = Feet::Neighbour(n);
        self.all[next].feet = Feet::Duel;
        self.has_place(now);
    }

    /// Who has the place against the player, whoever has given it to him, and
    /// where he is.
    fn has_place(&mut self, now: &Now) {
        let Some(duel) = now.bout.as_ref().map(|bout| &bout.duel) else {
            return;
        };
        if self.second + 1 != duel.second() {
            self.second = duel.second() - 1;
            let place = duel.other().0.truncate();
            self.stood = self.stood.map(|[player, _]| [player, place]);
        }
    }

    /// Whoever goes at the player is moved by the duel from now on, and whoever
    /// has done with it goes on by himself with what he was about.
    fn gather(&mut self, now: &mut Now) {
        let Some(bout) = &mut now.bout else {
            return;
        };
        for man in bout.duel.spare() {
            let Some(stand) = bout.leaves(man) else {
                continue;
            };
            let n = self.left.pop().expect("he has left a place there");
            self.others.come(n, stand, now.floor);
            self.all[man - 1].feet = Feet::Neighbour(n);
        }
        for man in bout.duel.missing() {
            let Feet::Neighbour(n) = self.all[man - 1].feet else {
                continue;
            };
            // Not as long as nobody has seen him walk.
            let Some(stand) = self.others.leave(n) else {
                continue;
            };
            self.others.bury(n, now.floor);
            bout.joins(man, stand);
            self.all[man - 1].feet = Feet::Duel;
            self.left.push(n);
        }
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        self.has_place(now);
        let leap = self.stood.is_none() || now.parish.folk.is_empty();
        rain(now, leap);
        self.bury(leap, now, frames);
        self.tend(leap, now, frames)?;
        self.hear(now);
        self.looks = LOOKS;
        self.takes_to_the_road(now);
        if leap {
            self.put_all(now, frames)?;
        } else {
            self.come_back(now, frames)?;
            let here = now.view.eye.truncate();
            let leapt = |[was, _]: [Vec2; 2]| was.distance(here) > LEAP;
            self.fresh = if self.stood.is_some_and(leapt) {
                0.
            } else {
                self.fresh + now.dt
            };
            if now.dt > 0. && now.passed > 0. {
                self.clock = now.passed / f64::from(now.dt);
            }
            if !self.days.hold(now.parish.now) {
                self.days = self.rounds.days(now.parish.now);
            }
        }
        for (who, place, must) in std::mem::take(&mut self.brought) {
            let i = self.all.iter().position(|man| man.who == who);
            if i.is_none() && !must {
                continue;
            }
            let mut i = i.with_context(|| format!("who is {who}?"))?;
            if let Some(body) = self.all[i].body.filter(|_| i >= self.bodies)
                && self.change(body, i, now)?
            {
                i = body;
            }
            let there = self.set_down(i, place, &[], now, frames)?;
            ensure!(there || !must, "there is no room for {who}");
            if !there {
                continue;
            }
            // Whoever has been out of sight until now is there as well.
            now.parish.hidden.remove(&who);
        }
        self.are_carried(now, frames)?;
        self.are_gone(now)?;
        self.heed(now);
        for (whose, way) in self.finder.found() {
            self.answer(whose, way, now.floor);
        }
        self.go_in(leap, now);
        for i in 0..self.all.len() {
            if self.carried.contains(&i) {
                continue;
            }
            self.look_up(i, now);
            if !self.sits(i) || self.has_seat(i) {
                self.go_on(i, now, frames)?;
            }
        }
        self.sit(leap, now);
        for i in 0..self.bodies {
            let man = &self.all[i];
            let from = self.stand(i, now).zip(man.called);
            let turns = from.map(|((at, ..), from)| from - at);
            let turns = turns.filter(|_| !matches!(man.goes, Goes::Through(_)));
            let side = man.halts.or(turns);
            if let Some(course) = self.course(i, now) {
                course.wait(side);
            }
        }
        for man in &mut self.all {
            if let Feet::Point(stands, course) = &mut man.feet
                && man.called.is_none()
                && let Some(on) = course
            {
                let goes = on.slide(now.dt);
                *stands = on.place();
                if !goes {
                    (stands[1], *course) = (man.side, None);
                }
            }
        }
        let player = now.view.eye.truncate();
        let second = self.stand(self.second, now).filter(|_| self.bodies > 0);
        let second = second.map_or(player, |(at, ..)| at);
        let places = [player, second];
        let stood = self.stood.replace(places).filter(|_| !leap && now.dt > 0.);
        let mut bodies: Vec<Body> = (0..2)
            .map(|i| Body {
                at: places[i],
                velocity: stood.map_or(Vec2::ZERO, |stood| {
                    ((places[i] - stood[i]) / now.dt).clamp_length_max(FAST)
                }),
            })
            .collect();
        if let Some(duel) = now.bout.as_ref().map(|bout| &bout.duel) {
            bodies.extend(duel.led().skip(1).filter_map(|man| duel.body(man)));
        }
        bodies.extend(now.led.iter());
        self.others.travel(&bodies, now.floor, now.dt);
        if let Some(bout) = &mut now.bout {
            let others = self.others.bodies().chain(now.led.iter().copied());
            bout.duel.pass_by(&others.collect::<Vec<_>>());
        }
        self.turn(now, self.others.eyes(&frames[0]));
        self.pose(now, frames);
        for i in 0..self.bodies {
            self.hold(i, now, &mut frames[i + 1]);
        }
        self.note(now);
        self.change_over(now);
        self.gather(now);
        self.share(now)
    }

    /// Who drives today.
    fn takes_to_the_road(&mut self, now: &Now) {
        // Who waits here for a guest goes about as on any other day.
        let here =
            |it: &Haul| it.place() == now.parish.place && self.rounds.lives(&it.route().driver);
        let hauls = now.parish.hauls.iter().filter(|it| !it.over);
        let hauls = hauls.filter(|it| now.parish.is_out(it) || !here(it));
        let roads: Vec<_> = hauls
            .filter_map(|it| Some((it.route().driver.clone(), self.rounds.away(&it.route)?)))
            .collect();
        if roads != self.roads {
            let old = std::mem::replace(&mut self.roads, roads);
            for man in &mut self.all {
                let named = |(who, _): &(String, usize)| *who == man.who;
                if old.iter().chain(&self.roads).any(named) {
                    // His day is another one from now on.
                    man.left = 0.;
                }
            }
        }
    }

    /// Where he is out of the way while he drives.
    fn is_away(&self, i: usize) -> Option<usize> {
        let mut roads = self.roads.iter();
        roads.find_map(|(who, away)| (*who == self.all[i].who).then_some(*away))
    }

    /// Whoever has left with his cart is out of sight at once.
    fn are_gone(&mut self, now: &mut Now) -> Result<()> {
        for who in std::mem::take(&mut self.gone) {
            let Some(i) = self.all.iter().position(|man| man.who == who) else {
                continue;
            };
            let spot = self.is_away(i).zip(self.all[i].round);
            let spot = spot.map(|(place, round)| (place, self.rounds.spot(round, place)));
            let man = &mut self.all[i];
            (man.way, man.asked, man.errand) = (None, None, None);
            man.goes = Goes::Nowhere;
            if let Some((place, _)) = spot {
                man.place = place;
            }
            if let Feet::Neighbour(n) = man.feet {
                // Where he is out of the way there is room for him.
                if let Some((_, spot)) = spot.filter(|(_, spot)| now.floor.clear(spot[0])) {
                    self.others.put(n, spot, now.floor)?;
                }
                self.others.bury(n, now.floor);
                now.parish.hidden.insert(who);
            }
        }
        Ok(())
    }

    /// Whoever sits on a cart is where that has him. Once he has got down he is
    /// beside it, and goes on with his day from there.
    fn are_carried(&mut self, now: &mut Now, frames: &mut [Frame]) -> Result<()> {
        let mut carried = vec![];
        for (who, place) in &self.riders {
            let Some(i) = self.all.iter().position(|man| man.who == *who) else {
                continue;
            };
            let man = &mut self.all[i];
            (man.way, man.asked, man.errand) = (None, None, None);
            (man.goes, man.side) = (Goes::Nowhere, place[1]);
            now.parish.hidden.remove(&man.who);
            match (&man.feet, &mut now.bout) {
                (Feet::Neighbour(n), _) => self.others.carries(*n, *place, now.floor),
                (Feet::Duel, Some(bout)) => {
                    let eye = now.floor.step(place[0].extend(0.), Vec3::ZERO);
                    shows(frames, bout.puts(i + 1, eye, place[1], now.floor));
                }
                _ => {}
            }
            carried.push(i);
        }
        for i in std::mem::replace(&mut self.carried, carried) {
            if self.carried.contains(&i) {
                continue;
            }
            if let Feet::Neighbour(n) = self.all[i].feet {
                self.others.gets_down(n, now.floor)?;
            }
            self.all[i].goes = Goes::Soon;
        }
        Ok(())
    }

    /// The duel has a pose for the player and for everybody whom it moves. Here
    /// come all others, and then they are in the order of the cast.
    fn pose(&mut self, now: &mut Now, frames: &mut Vec<Frame>) {
        for (i, man) in self.all[..self.bodies].iter().enumerate() {
            if let (Feet::Neighbour(n), Some(bout)) = (&man.feet, &now.bout) {
                self.others.lies(*n, bout.duel.lies(i + 1));
            }
        }
        let mut theirs = (self.others).advance(&frames[0], &now.lens, now.floor, now.dt);
        let led = frames.split_off(1);
        for (i, man) in self.all[..self.bodies].iter().enumerate() {
            let Feet::Neighbour(n) = man.feet else {
                let bout = now.bout.as_ref();
                let k = bout.and_then(|bout| bout.duel.led().position(|it| it == i + 1));
                let his = k.and_then(|k| led.get(k)).or(led.first());
                frames.extend(his.cloned());
                continue;
            };
            if let Some(bout) = &mut now.bout {
                bout.duel.rest(i + 1, &mut theirs[n]);
            }
            let mut frame = theirs[n].clone();
            self.rests(i, &mut frame, now.floor);
            frames.push(frame);
        }
    }

    /// What everybody else can know of them.
    fn note(&self, now: &mut Now) {
        for (i, man) in self.all.iter().enumerate() {
            let Some((at, front, _)) = self.stand(i, now).filter(|_| man.round.is_some()) else {
                continue;
            };
            let place = &self.rounds.places[man.place];
            // At a post he does what he came for.
            let day = man.errand.is_none_or(|it| it.post.is_some());
            let does = match place.does {
                // He has got up for it.
                Act::Sleep if man.errand.is_some() => Act::Work,
                // He drives, or waits beside his cart.
                Act::Away if man.errand.is_some() || self.carried.contains(&i) => Act::Work,
                does => does,
            };
            let does = (matches!(man.goes, Goes::Nowhere) && day).then_some(does);
            let (at, faces) = (at.to_array(), front.to_array());
            if let Some(it) = now.parish.folk.get_mut(&man.who) {
                (it.at, it.faces, it.does) = (at, faces, does);
                if it.place != place.id {
                    it.place.clone_from(&place.id);
                }
                continue;
            }
            let person = Person {
                at,
                faces,
                place: place.id.clone(),
                does,
                called: None,
            };
            now.parish.folk.insert(man.who.clone(), person);
        }
    }
}

impl System for Folk {
    fn waits(&self, bound: Bound) -> bool {
        matches!(bound, Bound::Law | Bound::Load)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        (self.0.as_ref()).map_or(vec![], |village| village.offers(now))
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        if let Some(village) = &mut self.0 {
            village.talk(id, now);
        }
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        match &mut self.0 {
            Some(village) => village.advance(now, frames),
            None => Ok(()),
        }
    }
}

#[cfg(test)]
pub(super) mod tests;
