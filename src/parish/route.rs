//! Carriers with a road of their own (`assets/life/routes.json` and
//! `north-routes.json`). Somebody drives his cart from one halt to the next,
//! through one place after the other, and in the end he is where he began. One
//! goes by the week and the clock, whether anybody sees him or not. Others stand
//! at the end of their road that is nearer to the player, and set out with him.
//! Whoever pays can sit beside them, and then the cart takes him along through
//! the locks (`super::lock`).
use super::{
    Basis, By, Horse, Lock, Moment, Parish, Place,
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
/// His pony is so far along when the one who leads begins, in metres.
const BEHIND: f32 = 3.4;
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
    fn on(self, day: Moment, place: Place) -> Moment {
        let [rise, set] = place.daylight(day);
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
    #[serde(default)]
    ready: Option<Hour>,
    #[serde(default)]
    leaves: Option<Hour>,
    /// He goes as soon as somebody sits beside him.
    #[serde(default)]
    early: bool,
    /// Whoever does not go by the week sets out between these two hours.
    #[serde(default)]
    between: Option<[Hour; 2]>,
    /// It goes on from where the one before it ends, and whoever has paid for
    /// that one has paid for both.
    #[serde(default)]
    pub on: bool,
    #[serde(default)]
    said: Vec<Said>,
    stretches: Vec<Stretch>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Route {
    pub id: String,
    pub driver: String,
    #[serde(default = "cart")]
    pub by: By,
    /// He takes the first of them that he has at home.
    horses: Vec<String>,
    /// The one that his guest rides.
    #[serde(default)]
    pub his: Option<String>,
    /// What the horse has on before the cart.
    pub wears: Vec<String>,
    /// The days of the week. Without any he waits for a guest.
    days: Vec<String>,
    /// Hours that the horse stands at a halt at the least.
    rests: f64,
    /// In pence, from one end of the road to the other.
    fare: u32,
    /// Metres a second.
    pub pace: f32,
    legs: Vec<Run>,
    #[serde(rename = "basis")]
    _basis: Basis,
}

fn cart() -> By {
    By::Cart
}

pub static ROUTES: LazyLock<Vec<Route>> = LazyLock::new(|| {
    let all = [
        include_str!("../../assets/life/routes.json"),
        include_str!("../../assets/life/north-routes.json"),
    ];
    let all = all.map(|text| read(text).expect("the roads of the carriers"));
    all.into_iter().flatten().collect()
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
        let weekly = !route.days.is_empty();
        let hours = |it: &Run| it.leaves.is_some() == weekly && it.between.is_some() != weekly;
        ensure!(route.legs.iter().all(hours), "when does {name} leave?");
        ensure!(!route.legs[0].on, "{name} has no beginning");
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

    /// The first moment from this one on at which he sets out by daylight.
    fn by_day(&self, from: Moment) -> Moment {
        let place = self.place(0.);
        let Some([first, last]) = self.between else {
            return from;
        };
        let opens = first.on(from, place);
        if from.since(opens) < 0. {
            return opens;
        }
        if from.since(last.on(from, place)) <= 0. {
            return from;
        }
        first.on(from.after(super::DAY), place)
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

    /// He goes on certain days, and not when somebody wants to come along.
    pub fn is_weekly(&self) -> bool {
        !self.days.is_empty()
    }

    /// Where whoever sets out on this leg comes in the end.
    pub fn leads_to(&self, leg: usize) -> &str {
        let on = self.legs[leg + 1..].iter().take_while(|it| it.on);
        &on.last().unwrap_or(&self.legs[leg]).to
    }

    pub fn goes_through(&self, place: Place) -> bool {
        self.legs.iter().any(|it| it.stretch(place).is_some())
    }

    /// All that go with him, and the one for his guest.
    pub fn horses(&self) -> impl Iterator<Item = &String> {
        self.horses.iter().chain(&self.his)
    }

    /// He could come to that place with this horse.
    pub fn takes(&self, horse: &str, place: Place) -> bool {
        self.goes_through(place) && self.horses().any(|it| it == horse)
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
    pub fn place(&self) -> Place {
        self.run().place(self.gone)
    }

    /// He stands at one end of his road.
    fn is_idle(&self) -> bool {
        !self.goes && self.gone == 0. && !self.run().on
    }

    /// When he leaves the halt where he stands, if he does. `sits` says that
    /// somebody sits beside him.
    fn leaves(&self, now: Moment, sits: bool) -> Option<Moment> {
        let (route, run) = (self.route(), self.run());
        let rested = self.at.after(route.rests * HOUR);
        let Some(leaves) = run.leaves else {
            let from = if run.on { rested } else { now };
            return (sits || run.on).then(|| run.by_day(from));
        };
        if sits && run.early {
            return Some(now);
        }
        let on = leaves.on(self.at, run.place(0.));
        let late = self.leg > 0 && rested.since(on) > 0.;
        Some(if late { rested } else { on })
    }

    /// Time goes by until this moment. `held` says that somebody has him wait.
    fn goes_on(&mut self, now: Moment, held: bool, sits: bool) {
        let route = self.route();
        while !self.over && !held {
            if !self.goes {
                let Some(leaves) = self.leaves(now, sits) else {
                    return;
                };
                if now.since(leaves) < 0. {
                    return;
                }
                (self.goes, self.at) = (true, leaves);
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
            // Whoever is there gets down first.
            if sits && !self.run().on {
                return;
            }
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
            (self.leg, self.over) = (0, self.route().is_weekly());
        }
    }
}

impl Parish {
    /// The cart of this route, if he has set out or is about to.
    pub fn haul(&self, route: &str) -> Option<&Haul> {
        self.hauls.iter().find(|it| it.route == route && !it.over)
    }

    /// He drives today and is not back yet, or has somebody with him.
    pub fn is_on_the_road(&self, who: &str) -> bool {
        self.driven_by(who).is_some()
    }

    /// He stands with his cart at the far end of his road and has time for a
    /// word.
    pub fn waits_with_his_cart(&self, who: &str) -> bool {
        let stands =
            |it: &Haul| it.leg > 0 && !it.goes && it.gone == 0. && it.place() == self.place;
        self.driven_by(who).is_some_and(stands)
    }

    fn driven_by(&self, who: &str) -> Option<&Haul> {
        let mut all = self.hauls.iter().filter(|it| self.is_out(it));
        all.find(|it| it.route().driver == who)
    }

    /// He does not go about as he does on any other day.
    pub fn is_out(&self, haul: &Haul) -> bool {
        let paid = self.paid.as_ref().is_some_and(|it| it.route == haul.route);
        !haul.over && (haul.route().is_weekly() || paid || !haul.is_idle())
    }

    /// This start can show every place through which he goes.
    pub fn is_open(&self, route: &Route) -> bool {
        let mut all = route.legs.iter().flat_map(Run::places);
        all.all(|it| it == self.place || self.open.contains(&it))
    }

    /// Whether the road north can be gone from end to end, so that nobody needs
    /// the older journey (`super::journey`).
    pub fn has_the_road_north(&self) -> bool {
        let mut all = ROUTES.iter().filter(|it| !it.is_weekly());
        all.any(|it| self.is_open(it))
    }

    /// He sits up there and waits for the morning.
    pub fn waits_for_light(&self, route: &str) -> bool {
        let haul = self.haul(route).filter(|it| !it.goes && !self.holds(it));
        let leaves = haul.and_then(|it| Some((it, it.leaves(self.now, true)?)));
        self.sits_with(route)
            && leaves.is_some_and(|(it, then)| {
                it.run().between.is_some() && then.since(self.now) > it.route().rests * HOUR + 1.
            })
    }

    /// He goes ahead on his own feet, and the cart comes after him.
    pub fn is_followed(&mut self, route: &str) {
        let now = self.now;
        if let Some(it) = self.hauls.iter_mut().find(|it| it.route == route)
            && !it.goes
            && it
                .leaves(now, true)
                .is_some_and(|then| now.since(then) >= 0.)
        {
            (it.goes, it.at) = (true, now);
        }
    }

    /// The leg at whose beginning somebody without days of his own waits for
    /// whoever is in this place: at the nearer end of his road.
    fn waits_at(&self, route: &Route, stands: usize) -> usize {
        let far = |leg: &usize| {
            let there = route.legs[*leg].place(0.);
            Lock::hops(self.place, there).unwrap_or(usize::MAX)
        };
        let ends = (0..route.legs.len()).filter(|leg| !route.legs[*leg].on);
        let best = ends.min_by_key(far).unwrap_or(stands);
        if far(&best) < far(&stands) {
            best
        } else {
            stands
        }
    }

    /// Whoever has paid for a leg goes on with the next one, if that belongs to
    /// it.
    fn comes_along(&mut self) {
        let Some(paid) = &mut self.paid else {
            return;
        };
        let Some(haul) = self.hauls.iter().find(|it| it.route == paid.route) else {
            return;
        };
        let legs = &haul.route().legs;
        let on = legs[paid.leg + 1..].iter().take_while(|it| it.on).count();
        if (paid.leg + 1..=paid.leg + on).contains(&haul.leg) {
            paid.leg = haul.leg;
        }
    }

    /// This horse is before a cart, or goes with somebody whom he has not paid.
    pub fn is_hitched(&self, horse: &str) -> bool {
        let mut all = self.hauls.iter().filter(|it| !it.over);
        let his = |it: &Haul| it.route().his.as_deref() == Some(horse);
        all.any(|it| it.horse == horse || his(it) && !self.rents(horse))
    }

    /// He has paid for the seat on this one.
    pub fn rents(&self, horse: &str) -> bool {
        let route = self.paid.as_ref().and_then(|it| Route::of(&it.route));
        route.is_some_and(|it| it.his.as_deref() == Some(horse))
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

    /// Somebody who goes by the week gets ready, if this is one of his days.
    fn sets_out_today(&self, route: &Route) -> Option<Haul> {
        let able = !self.is_dead(&route.driver) && !self.is_laid_up(&route.driver);
        let ready = route.legs[0]
            .ready
            .filter(|_| able && route.drives_on(self.now))?;
        let ready = ready.on(self.now, route.legs[0].place(0.));
        let horse = (self.now.since(ready) >= 0.).then(|| self.has_a_horse(route))??;
        Some(Haul {
            route: route.id.clone(),
            day: self.now.day_number(),
            horse,
            leg: 0,
            gone: 0.,
            goes: false,
            at: ready,
            over: false,
        })
    }

    /// Whoever drives goes on until now, and whoever drives today begins.
    pub(super) fn hauls_on(&mut self) {
        let mut all = std::mem::take(&mut self.hauls);
        let today = self.now.day_number();
        all.retain(|it| {
            let route = it.route();
            (!it.over || it.day == today) && (route.is_weekly() || self.is_open(route))
        });
        for route in ROUTES.iter() {
            let mine = |it: &Haul| it.route == route.id;
            if route.is_weekly() {
                if !all.iter().any(mine) {
                    all.extend(self.sets_out_today(route));
                }
            } else if let Some(it) = all.iter_mut().find(|it| mine(it)) {
                // Nobody sees how he has got to the other end.
                if it.is_idle() && !self.is_out(it) && it.place() != self.place {
                    let leg = self.waits_at(route, it.leg);
                    (it.leg, it.at) = (leg, if leg == it.leg { it.at } else { self.now });
                }
            } else if self.is_open(route) && !self.is_dead(&route.driver) {
                all.push(Haul {
                    route: route.id.clone(),
                    day: today,
                    horse: route.horses[0].clone(),
                    leg: self.waits_at(route, 0),
                    gone: 0.,
                    goes: false,
                    at: self.now,
                    over: false,
                });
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
        self.comes_along();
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
        self.comes_along();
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
        let leaves = haul.leaves(self.now, true).filter(|_| !haul.goes);
        let leaves = leaves.map_or(0., |then| then.since(self.now).max(0.));
        let seconds = leaves + route.lasts(left);
        let mut then = self.clone();
        then.pass(seconds, asleep);
        then.paid = Some(Paid {
            sleeps: false,
            ..paid.clone()
        });
        let place = run.place(to);
        // He owes the days between the places through which he has come.
        let all: Vec<_> = run.places().collect();
        let at = |place| all.iter().position(|it| *it == place);
        let ends = at(self.place).zip(at(place));
        for next in ends
            .map_or(&[][..], |(from, to)| &all[from..=to.max(from)])
            .windows(2)
        {
            then.goes_a_stage(next[0], next[1]);
        }
        then.arrives(place);
        if let Some(his) = route.his.as_deref().and_then(Horse::of) {
            // He has slept in the saddle, a few metres behind the one who leads.
            let there = run.at(place, to + BEHIND)?;
            then.leaves(his, there, None, true);
            (then.mounted, then.rope) = (Some(his.id.clone()), Some(his.id.clone()));
        }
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
