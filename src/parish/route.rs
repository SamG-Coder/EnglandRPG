//! Carriers with a road of their own (`assets/life/routes.json`). On some days
//! of the week somebody drives his cart from one halt to the next, through one
//! place after the other, and in the end he is where he began. He goes by the
//! clock, whether anybody sees him or not. Whoever pays can sit beside him, and
//! then the cart takes him along through the locks (`super::lock`).
use super::{
    Basis, Horse, Lock, Moment, Parish, Place,
    lock::Course,
    money::{self, written},
    rounds::CLOCK,
};
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3};
use serde::{Deserialize, Serialize};
use std::sync::LazyLock;

const HOUR: f64 = 3600.;
/// So near to the end of a leg he has arrived, in metres.
const THERE: f32 = 0.4;
/// Whoever sleeps on the way wakes up so many metres before its end.
const WAKES: f32 = 70.;
/// Nobody waits for somebody who is so far away, in metres.
const LEAVES: f32 = 45.;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "kebab-case")]
enum Sun {
    Sunrise,
    Sunset,
}

/// So many hours after sunrise or sunset, or before it.
#[derive(Clone, Copy, Debug, Deserialize)]
struct Hour(Sun, f64);

impl Hour {
    fn on(self, day: Moment) -> Moment {
        let [rise, set] = day.daylight();
        let sun = match self.0 {
            Sun::Sunrise => rise,
            Sun::Sunset => set,
        };
        Moment::at(day.date(), 0.).after((sun + self.1) * HOUR)
    }
}

/// The way of the horse in one place.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Stretch {
    place: Place,
    line: Course,
    /// Metres of the leg before its first point.
    #[serde(skip)]
    starts: f32,
}

impl Stretch {
    fn ends(&self) -> f32 {
        self.starts + self.line.long()
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Said {
    after: f32,
    line: String,
}

/// From one halt to the next.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Run {
    /// Where it leads, as he says it.
    pub to: String,
    ready: Hour,
    leaves: Hour,
    /// He goes as soon as somebody sits beside him.
    #[serde(default)]
    early: bool,
    #[serde(default)]
    said: Vec<Said>,
    stretches: Vec<Stretch>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Route {
    pub id: String,
    pub driver: String,
    /// He takes the first of them that he has at home.
    horses: Vec<String>,
    /// What the horse has on before the cart.
    pub wears: Vec<String>,
    days: Vec<String>,
    /// Hours that the horse stands at a halt at the least.
    rests: f64,
    /// In pence, for one leg.
    fare: u32,
    /// Metres a second.
    pub pace: f32,
    legs: Vec<Run>,
    #[serde(rename = "basis")]
    _basis: Basis,
}

pub static ROUTES: LazyLock<Vec<Route>> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/routes.json");
    read(text).expect("assets/life/routes.json")
});

fn read(text: &str) -> Result<Vec<Route>> {
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct File {
        #[serde(rename = "about")]
        _about: String,
        routes: Vec<Route>,
    }
    let mut file: File = serde_json::from_str(text)?;
    for route in &mut file.routes {
        let name = route.id.clone();
        ensure!(!route.legs.is_empty(), "{name} leads nowhere");
        ensure!((0.4..2.).contains(&route.pace), "no cart goes so fast");
        for run in &mut route.legs {
            run.joins()
                .with_context(|| format!("{name} to {}", run.to))?;
        }
    }
    Ok(file.routes)
}

impl Run {
    /// Works out where each stretch begins. Two neighbours have the lock
    /// between them alike.
    fn joins(&mut self) -> Result<()> {
        for i in 1..self.stretches.len() {
            let (before, rest) = self.stretches.split_at_mut(i);
            let (last, next) = (&before[i - 1], &mut rest[0]);
            let lock = Lock::between(last.place, next.place);
            let lock = lock.context("no lock joins two of its places")?;
            let first = next.line.at(0.) - lock.shift().truncate();
            let [along, beside] = last.line.along(first);
            ensure!(beside < 0.5, "two of its lines do not meet");
            next.starts = last.starts + along;
            ensure!(next.starts < last.ends(), "nothing of it lies in the lock");
        }
        Ok(())
    }

    /// All metres of it.
    pub fn long(&self) -> f32 {
        self.stretches.last().map_or(0., Stretch::ends)
    }

    /// The places through which it leads.
    pub fn places(&self) -> impl Iterator<Item = Place> + '_ {
        self.stretches.iter().map(|it| it.place)
    }

    fn stretch(&self, place: Place) -> Option<&Stretch> {
        self.stretches.iter().find(|it| it.place == place)
    }

    /// Between so many metres it is seen in this place. Two neighbours have
    /// some of them in common.
    pub fn within(&self, place: Place) -> Option<[f32; 2]> {
        self.stretch(place).map(|it| [it.starts, it.ends()])
    }

    /// Whoever has gone so far is in this place, and goes over a lock where
    /// everybody does.
    pub fn place(&self, gone: f32) -> Place {
        let mut it = self.stretches.iter();
        let mut here = it.next().expect("a stretch").place;
        for next in it {
            let lock = Lock::between(here, next.place).expect("a lock");
            let [over, _] = next.line.along(lock.over() + lock.shift().truncate());
            if gone < next.starts + over {
                break;
            }
            here = next.place;
        }
        here
    }

    /// Where the way is in that place after so many metres, and where it leads.
    pub fn at(&self, place: Place, gone: f32) -> Option<[Vec2; 2]> {
        let it = self.stretch(place)?;
        let point = |gone: f32| it.line.at(gone - it.starts);
        let way = point(gone + 0.5) - point(gone - 0.5);
        Some([point(gone), way.normalize_or(Vec2::Y)])
    }

    /// How many metres of it lie behind somebody who is there.
    pub fn gone(&self, place: Place, at: Vec2) -> Option<f32> {
        let it = self.stretch(place)?;
        Some(it.starts + it.line.along(at)[0])
    }

    /// What he says between two places on it.
    pub fn says(&self, [from, to]: [f32; 2]) -> Option<&str> {
        let mut all = self.said.iter();
        let now = all.find(|it| (from..to).contains(&it.after))?;
        Some(&now.line)
    }
}

impl Route {
    pub fn of(id: &str) -> Option<&'static Self> {
        ROUTES.iter().find(|it| it.id == id)
    }

    pub fn leg(&self, number: usize) -> &Run {
        &self.legs[number]
    }

    pub fn goes_through(&self, place: Place) -> bool {
        self.legs.iter().any(|it| it.stretch(place).is_some())
    }

    /// He could come to that place with this horse.
    pub fn takes(&self, horse: &str, place: Place) -> bool {
        self.goes_through(place) && self.horses.iter().any(|it| it == horse)
    }

    /// Where whoever is on the road is out of the way in that place: at the end
    /// of it that he sees last.
    pub fn edge(&self, place: Place) -> Option<[Vec2; 2]> {
        let run = self.legs.iter().find(|it| it.stretch(place).is_some())?;
        let it = run.stretch(place)?;
        let first = run.stretches.first().is_some_and(|it| it.place == place);
        run.at(place, if first { it.ends() } else { it.starts })
    }

    /// In farthings.
    pub fn fare(&self) -> u32 {
        self.fare * money::PENNY
    }

    fn drives_on(&self, day: Moment) -> bool {
        let name = day.day_name();
        let own = self.days.iter().any(|it| name.starts_with(it.as_str()));
        own && day.rest_day().is_none()
    }

    /// Seconds of the village in which he goes so many metres.
    fn lasts(&self, metres: f32) -> f64 {
        f64::from(metres.max(0.) / self.pace * CLOCK)
    }
}

/// How far he is today.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Haul {
    pub route: String,
    /// The day on which he has begun, by its number.
    day: i64,
    pub horse: String,
    /// The leg on which he is, or before which he stands, and how many metres of
    /// it are behind him.
    pub leg: usize,
    #[serde(default)]
    pub gone: f32,
    #[serde(default)]
    pub goes: bool,
    /// Since when he has stood there, or until when he has gone on.
    at: Moment,
    /// He is home again.
    #[serde(default)]
    pub over: bool,
}

/// He has paid for a leg, with money or with his hands.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Paid {
    pub route: String,
    pub leg: usize,
    /// He sits up there. Otherwise they wait for him.
    #[serde(default)]
    pub up: bool,
    #[serde(default)]
    pub works: bool,
    /// He has shut his eyes until they are nearly there.
    #[serde(default)]
    pub sleeps: bool,
}

impl Haul {
    pub fn route(&self) -> &'static Route {
        Route::of(&self.route).expect("a route")
    }

    pub fn run(&self) -> &'static Run {
        self.route().leg(self.leg)
    }

    /// The place where he is now.
    #[cfg(test)]
    pub fn place(&self) -> Place {
        self.run().place(self.gone)
    }

    /// When he leaves the halt where he stands.
    fn leaves(&self) -> Moment {
        let (route, run) = (self.route(), self.run());
        let on = run.leaves.on(self.at);
        if self.leg == 0 {
            return on;
        }
        let rested = self.at.after(route.rests * HOUR);
        if rested.since(on) > 0. { rested } else { on }
    }

    /// Time goes by until this moment. `held` says that somebody has him wait,
    /// and `sits` that somebody sits beside him.
    fn goes_on(&mut self, now: Moment, held: bool, sits: bool) {
        let route = self.route();
        while !self.over && !held {
            if !self.goes {
                let leaves = self.leaves();
                let early = sits && self.run().early;
                if !early && now.since(leaves) < 0. {
                    return;
                }
                self.goes = true;
                self.at = if early { now } else { leaves };
            }
            let left = route.lasts(self.run().long() - self.gone);
            let since = now.since(self.at);
            if since < left {
                self.gone += (since / f64::from(CLOCK)) as f32 * route.pace;
                self.at = now;
                return;
            }
            self.at = self.at.after(left);
            self.arrives();
        }
        if self.goes && held {
            self.at = now;
        }
    }

    /// He stands at the next halt.
    fn arrives(&mut self) {
        (self.gone, self.goes) = (0., false);
        self.leg += 1;
        if self.leg == self.route().legs.len() {
            (self.leg, self.over) = (0, true);
        }
    }
}

impl Parish {
    /// The cart of this route, if he has set out or is about to.
    pub fn haul(&self, route: &str) -> Option<&Haul> {
        self.hauls.iter().find(|it| it.route == route && !it.over)
    }

    /// He drives today, and is not back yet.
    pub fn is_on_the_road(&self, who: &str) -> bool {
        self.driven_by(who).is_some()
    }

    fn driven_by(&self, who: &str) -> Option<&Haul> {
        let mut all = self.hauls.iter().filter(|it| !it.over);
        all.find(|it| it.route().driver == who)
    }

    /// This horse is before a cart.
    pub fn is_hitched(&self, horse: &str) -> bool {
        let mut all = self.hauls.iter().filter(|it| !it.over);
        all.any(|it| it.horse == horse)
    }

    /// This one drives a cart that stands until he has climbed up to his place,
    /// or down from it.
    pub(super) fn has_wait(&self, who: &str) -> bool {
        self.driven_by(who).is_some_and(|it| self.holds(it))
    }

    /// That cart goes on, and nobody has it wait.
    pub fn drives(&self, route: &str) -> bool {
        self.haul(route)
            .is_some_and(|it| it.goes && !self.holds(it))
    }

    /// He sits beside a carrier. The cart takes him along.
    pub fn sits_with(&self, route: &str) -> bool {
        (self.paid.as_ref()).is_some_and(|it| it.route == route && it.up)
    }

    /// Whether he has paid for the leg on which that cart is, or for the one
    /// that it has just done.
    fn holds(&self, haul: &Haul) -> bool {
        let own = self.paid.as_ref().filter(|it| it.route == haul.route);
        own.is_some_and(|it| it.leg != haul.leg || !it.up)
    }

    /// He is so near to that cart that they wait for him.
    fn is_beside(&self, haul: &Haul) -> bool {
        // Whoever has just come over a lock has the cart in both places.
        let halt = [(haul.leg, haul.gone)];
        let before = haul.leg.checked_sub(1);
        let before = before.map(|leg| (leg, haul.route().leg(leg).long()));
        let at = self.stood.map(|[eye, _]| Vec3::from(eye).truncate());
        halt.into_iter().chain(before).any(|(leg, gone)| {
            let there = haul.route().leg(leg).at(self.place, gone);
            (there.zip(at)).is_some_and(|([there, _], at)| there.distance(at) < LEAVES)
        })
    }

    /// The horse that he takes: one of his own that stands where it belongs.
    fn has_a_horse(&self, route: &Route) -> Option<String> {
        let free = |it: &&'static Horse| {
            it.keeper == route.driver && !self.owns(it) && !self.left.contains_key(&it.id)
        };
        let all = route.horses.iter().filter_map(|it| Horse::of(it));
        Some(all.into_iter().find(free)?.id.clone())
    }

    /// Whoever drives goes on until now, and whoever drives today begins.
    pub(super) fn hauls_on(&mut self) {
        let mut all = std::mem::take(&mut self.hauls);
        let today = self.now.day_number();
        all.retain(|it| !it.over || it.day == today);
        for route in ROUTES.iter() {
            let mine = |it: &Haul| it.route == route.id;
            if !all.iter().any(mine)
                && route.drives_on(self.now)
                && !self.is_dead(&route.driver)
                && !self.is_laid_up(&route.driver)
            {
                let ready = route.legs[0].ready.on(self.now);
                let horse = (self.now.since(ready) >= 0.).then(|| self.has_a_horse(route));
                if let Some(horse) = horse.flatten() {
                    all.push(Haul {
                        route: route.id.clone(),
                        day: today,
                        horse,
                        leg: 0,
                        gone: 0.,
                        goes: false,
                        at: ready,
                        over: false,
                    });
                }
            }
        }
        // Whoever goes away from them does not mean to come along.
        let mine = |it: &&Haul| self.paid.as_ref().is_some_and(|own| own.route == it.route);
        let left = all.iter().find(mine).is_none_or(|it| !self.is_beside(it));
        self.paid.take_if(|_| left);
        for it in &mut all {
            let sits = self.sits_with(&it.route);
            let speaks = |who: &str| self.folk.get(who).is_some_and(|it| it.called.is_some());
            // Nobody drives off in the middle of a word.
            let held = self.holds(it) || !it.goes && speaks(&it.route().driver);
            it.goes_on(self.now, held, sits);
        }
        // Whoever has died on the way does not come home with the cart.
        all.retain(|it| !self.is_dead(&it.route().driver));
        self.hauls = all;
    }

    /// The cart is so far now, where somebody can see it.
    pub fn hauled(&mut self, route: &str, gone: f32) {
        let now = self.now;
        if let Some(it) = (self.hauls.iter_mut()).find(|it| it.route == route && it.goes) {
            (it.gone, it.at) = (gone, now);
            if gone > it.run().long() - THERE {
                it.arrives();
            }
        }
    }

    /// He takes a seat for the leg before which that cart stands. Returns why
    /// not.
    pub fn pays_for_a_seat(&mut self, route: &'static Route, works: bool) -> Result<(), String> {
        let leg = (self.haul(&route.id)).map(|it| it.leg);
        let leg = leg.ok_or("Nobody takes you along from here")?;
        let fare = route.fare();
        if !works && !self.man.purse.pay(fare) {
            let fare = written(fare);
            return Err(format!("It costs {fare}, and you do not have that"));
        }
        if !works {
            let chest = self.chests.entry(route.driver.clone()).or_default();
            chest.purse.add(money::Purse::of(fare));
        }
        self.paid = Some(Paid {
            route: route.id.clone(),
            leg,
            up: false,
            works,
            sleeps: false,
        });
        Ok(())
    }

    /// He sleeps beside the carrier until they are nearly there. This is the
    /// state in which he wakes up, and the seconds until then. Nothing if they
    /// are nearly there already.
    pub fn sleeps_on_the_way(&self) -> Option<(Self, f64)> {
        let run = self.haul(&self.paid.as_ref()?.route)?.run();
        self.rides_to(run.long() - WAKES, true)
    }

    /// The same for so many metres of the leg on which he is, whether he sleeps
    /// or not.
    pub fn rides_to(&self, to: f32, asleep: bool) -> Option<(Self, f64)> {
        let paid = self.paid.as_ref().filter(|it| it.up)?;
        let haul = self.haul(&paid.route).filter(|it| it.leg == paid.leg)?;
        let (route, run) = (haul.route(), haul.run());
        let left = to - haul.gone;
        if left <= 0. {
            return None;
        }
        let leaves = if haul.goes || run.early {
            0.
        } else {
            haul.leaves().since(self.now).max(0.)
        };
        let seconds = leaves + route.lasts(left);
        let mut then = self.clone();
        then.pass(seconds, asleep);
        let place = run.place(to);
        then.arrives(place);
        then.paid = Some(Paid {
            sleeps: false,
            ..paid.clone()
        });
        let now = then.now;
        for it in then.hauls.iter_mut().filter(|it| it.route == route.id) {
            (it.leg, it.gone, it.goes) = (haul.leg, to, true);
            (it.at, it.over) = (now, false);
        }
        let [at, way] = run.at(place, to)?;
        then.stood = Some([at.extend(0.), way.extend(-0.05)].map(Into::into));
        (then.fell, then.led) = (None, None);
        Some((then, seconds))
    }

    /// Whether what is written about the carriers adds up.
    pub(super) fn hauls_are_sound(&self) -> bool {
        let known = |id: &str, leg: usize| Route::of(id).is_some_and(|it| leg < it.legs.len());
        let paid = |it: &Paid| known(&it.route, it.leg);
        self.paid.as_ref().is_none_or(paid)
            && self.hauls.iter().all(|it| {
                known(&it.route, it.leg)
                    && Horse::of(&it.horse).is_some()
                    && it.at.is_sound()
                    && it.gone.is_finite()
            })
    }
}

#[cfg(test)]
mod tests;
