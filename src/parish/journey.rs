//! The journey to the north and back (`assets/life/highlands-legs.json`). He
//! sees a stretch of each leg from the cart, from the back of a pony or from a
//! boat, and days lie between two of them. They cost him what they cost. What
//! happens on the way goes by the day on which he is there.
use super::{Basis, Horse, Kinds, Parish, Place, Sort, lock::Course, money, rounds::chance};
use crate::weather::Weather;
use anyhow::{Result, ensure};
use glam::{Vec2, Vec3};
use serde::{Deserialize, Serialize};
use std::sync::LazyLock;

/// How hungry and how tired somebody comes in who could pay for that, somebody
/// who could not, and somebody who has worked for his seat. C
const FED: [f32; 2] = [0.35, 0.30];
const POOR: [f32; 2] = [0.86, 0.70];
const WORKED: [f32; 2] = [0.45, 0.62];
/// The last metres of the way, on which nobody begins to talk any more.
const LAST: f32 = 4.;
/// Kilometres that a cart does in an hour.
const CART: f64 = 5.;
/// So much money nobody asks about at the border, and so much gives the man
/// there for looking away. C
const PLENTY: u32 = 80 * money::PENNY;
const LOOKS_AWAY: u32 = 4 * money::PENNY;
/// What the forester takes for a cart, and what the men in the wood are content
/// with if somebody has more than that. R, C
const TOLL: u32 = 2 * money::PENNY;
const RANSOM: u32 = 24 * money::PENNY;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum By {
    Cart,
    Pony,
    Boat,
}

/// Something that is said on the way, once so many metres are gone.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Said {
    pub after: f32,
    /// On the way north, and on the way home. One of them can be missing.
    #[serde(default)]
    pub north: Option<String>,
    #[serde(default)]
    pub home: Option<String>,
}

/// What can happen on a leg.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Event {
    /// A wheel comes off its axle, and somebody has to lift the cart.
    Wheel,
    /// Men come out of the wood and want money.
    Robbers,
    /// The forester wants his due for the cart.
    Toll,
    /// The men of the warden look for what may not leave the kingdom.
    Search,
    /// They ask whether he has brought the horse home for which he gave his word.
    Oath,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Chance {
    pub what: Event,
    /// Metres of the leg on the way north and on the way home. Without one it
    /// does not happen on that way.
    after: [Option<f32>; 2],
    /// On so many of all days.
    odds: f64,
    /// Those who come for it, as the cast has them.
    #[serde(default)]
    pub who: Vec<String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Leg {
    pub place: Place,
    pub by: By,
    /// Who drives, leads or rows, and whose horse goes with him.
    pub guide: String,
    #[serde(default)]
    pub horse: Option<String>,
    /// The one that he rides himself.
    #[serde(default)]
    pub his: Option<String>,
    /// What he asks for it, in pence, for all legs that he does.
    fare: u32,
    /// The way that he is taken, northward, and how high the ground lies at its
    /// two ends.
    line: Course,
    levels: [f32; 2],
    /// How he gets here from the leg before: days, kilometres, and the hour at
    /// which he sees it, on the way north and on the way home.
    days: f64,
    pub kilometres: f64,
    hours: [f64; 2],
    #[serde(default)]
    pub weather: Option<Weather>,
    #[serde(default)]
    pub said: Vec<Said>,
    #[serde(default)]
    pub events: Vec<Chance>,
    /// Metres a second.
    pub pace: f32,
    #[serde(rename = "basis")]
    _basis: Basis,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Journey {
    #[serde(rename = "about")]
    _about: String,
    pub legs: Vec<Leg>,
}

pub static JOURNEY: LazyLock<Journey> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/highlands-legs.json");
    Journey::read(text).expect("assets/life/highlands-legs.json")
});

/// He is on his way, on this leg of it.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Travels {
    pub leg: usize,
    /// He goes home.
    pub home: bool,
    /// Metres of this leg that lie behind him.
    #[serde(default)]
    pub gone: f32,
    /// He pays with his hands.
    #[serde(default)]
    pub works: bool,
    /// He sits up there. Otherwise they wait for him.
    #[serde(default)]
    pub up: bool,
    /// He has shut his eyes until the next leg begins.
    #[serde(default)]
    pub sleeps: bool,
    /// So much of what happens on this leg is over.
    #[serde(default)]
    pub past: usize,
}

/// The end of a leg, where the next one takes its place.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Change {
    pub from: Place,
    pub to: Place,
    /// What has to be added to where he is, and how far he turns, in radians.
    pub shift: Vec3,
    pub turn: f32,
}

/// What the men at the border have found.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Found {
    /// More money than somebody needs on the road, in farthings.
    pub money: u32,
    /// Armour, by the names of its kinds.
    pub armour: Vec<String>,
}

impl Found {
    #[cfg(test)]
    pub fn is_empty(&self) -> bool {
        self.money == 0 && self.armour.is_empty()
    }
}

impl Journey {
    fn read(text: &str) -> Result<Self> {
        let it: Self = serde_json::from_str(text)?;
        ensure!(it.legs.len() > 1, "a journey has two ends");
        for leg in &it.legs {
            let (name, long) = (leg.place.name(), leg.long());
            ensure!(long > 60., "the leg in {name} is too short");
            ensure!(
                (0.4..4.).contains(&leg.pace),
                "nobody goes so fast in {name}"
            );
            ensure!(leg.days >= 0. && leg.kilometres >= 0., "a way back in time");
            for way in [0, 1] {
                let all = leg.events.iter().filter_map(|it| it.after[way]);
                let all: Vec<f32> = all.collect();
                let sound = all.iter().all(|at| (12. ..long - 12.).contains(at));
                ensure!(sound, "something happens nowhere in {name}");
            }
        }
        Ok(it)
    }

    /// The leg that is shown in this place.
    pub fn leg(&self, place: Place) -> Option<usize> {
        self.legs.iter().position(|leg| leg.place == place)
    }

    /// Whether he can only come to this place on the journey.
    pub fn is_only_seen(&self, place: Place) -> bool {
        let inner = 1..self.legs.len() - 1;
        self.leg(place).is_some_and(|leg| inner.contains(&leg))
    }

    /// He could set out here, and this way he would go home.
    pub fn begins(&self, place: Place) -> Option<Travels> {
        let leg = self.leg(place)?;
        let home = leg + 1 == self.legs.len();
        (home || leg == 0).then(|| Travels {
            leg,
            home,
            ..Travels::default()
        })
    }
}

impl Leg {
    pub fn long(&self) -> f32 {
        self.line.long()
    }

    /// Where the way is after so many metres, and where it leads there.
    pub fn at(&self, gone: f32, home: bool) -> [Vec2; 2] {
        let point = |gone: f32| {
            let along = if home { self.long() - gone } else { gone };
            self.line.at(along)
        };
        let way = point(gone + 0.5) - point(gone - 0.5);
        [point(gone), way.normalize_or(Vec2::Y)]
    }

    /// How many metres of it lie behind somebody who is there, and how far
    /// beside it he is.
    pub fn gone(&self, at: Vec2, home: bool) -> [f32; 2] {
        let [along, beside] = self.line.along(at);
        [if home { self.long() - along } else { along }, beside]
    }

    fn end(&self, last: bool, home: bool) -> (Vec3, Vec2) {
        let [at, way] = self.at(if last { self.long() } else { 0. }, home);
        (at.extend(self.levels[usize::from(last != home)]), way)
    }

    pub fn hour(&self, home: bool) -> f64 {
        self.hours[usize::from(home)]
    }

    /// In pence of the purse.
    pub fn fare(&self) -> u32 {
        self.fare * money::PENNY
    }

    /// What is said between two places on it.
    pub fn says(&self, [from, to]: [f32; 2], home: bool) -> Option<&str> {
        let all = self.said.iter();
        let mut now = all.filter(|it| (from..to).contains(&it.after));
        now.find_map(|it| if home { &it.home } else { &it.north }.as_deref())
    }

    /// What happens on it on that day, and after how many metres, the first one
    /// first. More than one thing at the most does nobody any good.
    pub fn happens(&self, home: bool, day: i64) -> Option<(f32, &Chance)> {
        let way = usize::from(home);
        let all = self.events.iter().enumerate();
        let all = all.filter_map(|(i, it)| {
            let seed = 8191 * (self.place as u64 + 1) + it.what as u64;
            let comes = chance(seed, day, 2 * i + way) < it.odds;
            Some((it.after[way].filter(|_| comes)?, it))
        });
        all.min_by(|a, b| a.0.total_cmp(&b.0))
    }
}

impl Travels {
    pub fn here(self) -> &'static Leg {
        &JOURNEY.legs[self.leg]
    }

    /// The leg after this one, if this is not the last.
    pub fn next(self) -> Option<Self> {
        let leg = if self.home {
            self.leg.checked_sub(1)?
        } else {
            self.leg + 1
        };
        (leg < JOURNEY.legs.len()).then_some(Self {
            leg,
            home: self.home,
            works: self.works,
            up: true,
            ..Self::default()
        })
    }

    /// The days and the kilometres before this leg. If he goes home they are
    /// those of the one behind it.
    fn before(self) -> [f64; 2] {
        let from = if self.home { self.leg + 1 } else { self.leg };
        let leg = JOURNEY.legs.get(from);
        leg.map_or([0.; 2], |leg| [leg.days, leg.kilometres])
    }

    pub fn change(self) -> Option<Change> {
        let next = self.next()?;
        let (here, there) = (self.here(), next.here());
        let ((end, way), (start, leads)) = (here.end(true, self.home), there.end(false, self.home));
        Some(Change {
            from: here.place,
            to: there.place,
            shift: start - end,
            turn: way.angle_to(leads),
        })
    }

    /// Somebody else takes him on from here.
    fn changes_hands(self) -> bool {
        let next = self.next().map(|it| &it.here().guide);
        next.is_some_and(|guide| *guide != self.here().guide)
    }
}

impl Parish {
    /// He sits on the cart or whatever else takes him along.
    pub fn sits_on_the_way(&self) -> bool {
        let leg = (self.travels).is_some_and(|it| it.up && it.here().place == self.place);
        leg || self.paid.as_ref().is_some_and(|it| it.up)
    }

    /// This one sits up there and waits until he has climbed up again, or got
    /// down where the way ends. They talk while they are on it.
    pub fn is_waited_for_by(&self, who: &str) -> bool {
        let ends = |it: &Travels| it.next().is_none() && it.gone > it.here().long() - LAST;
        let own = self.travels.filter(|it| !it.up || ends(it));
        let own = own.map(Travels::here);
        if self.has_wait(who) {
            return true;
        }
        own.is_some_and(|leg| leg.by != By::Pony && leg.guide == who)
    }

    /// The one who takes him on from this place, and what he wants for it. None
    /// if nobody does, or he has taken him already.
    pub fn may_set_out(&self) -> Option<(&'static str, u32)> {
        let begins = JOURNEY
            .begins(self.place)
            .filter(|_| !self.has_the_road_north())?;
        let leg = begins.here();
        (self.travels.is_none()).then_some((leg.guide.as_str(), leg.fare()))
    }

    /// He goes with them from here, for money or for work. Returns why not.
    pub fn rides_along(&mut self, works: bool) -> Result<(), String> {
        let Some((begins, (_, fare))) = JOURNEY.begins(self.place).zip(self.may_set_out()) else {
            return Err("Nobody takes you along from here".into());
        };
        if !works && !self.man.purse.pay(fare) {
            let fare = money::written(fare);
            return Err(format!("It costs {fare}, and you do not have that"));
        }
        self.travels = Some(Travels { works, ..begins });
        Ok(())
    }

    /// The days until the next leg go by. He eats and sleeps on the way as long
    /// as he can pay for it, or gets it for his work. Whoever takes him on from
    /// there wants to be paid too, or gets his work.
    pub fn goes_on_to(&mut self, next: Travels) {
        let [days, kilometres] = next.before();
        let hour = next.here().hour(next.home);
        // It is so many nights later, at the hour of the next leg.
        let nights = days.round();
        let mut then = self.now;
        for _ in 0..nights as u32 {
            then = then.next(hour);
        }
        if nights < 1. {
            // On the same day he is there at that hour, or later if the cart
            // could not have done it by then.
            then = self.now.after(3600. * kilometres / CART);
            let same = then.next(hour);
            then = if same.since(then) < 43_200. {
                same
            } else {
                then
            };
        }
        let works = next.works;
        self.pass(then.since(self.now).max(0.), false);
        self.lives_on_the_road(vec![super::stages::day(); nights as usize], works);
        let before = self.travels.filter(|it| it.changes_hands());
        let pays = |purse: &mut money::Purse| purse.pay(next.here().fare());
        let works = works || before.is_some() && !pays(&mut self.man.purse);
        self.travels = Some(Travels { works, ..next });
    }

    /// Nights on the road are behind him, and each of them has cost so much. He
    /// has eaten and slept there as long as he could pay for it, or got it for his
    /// work.
    pub(super) fn lives_on_the_road(&mut self, costs: Vec<u32>, works: bool) {
        let nights = costs.len();
        let paid = { costs.into_iter() }.take_while(|it| works || self.man.purse.pay(*it));
        let paid = paid.count();
        let [hunger, tired] = match paid == nights {
            true if works => WORKED,
            true => FED,
            false => POOR,
        };
        if nights > 0 {
            (self.man.body.hunger, self.man.body.tired) = (hunger, tired);
        }
    }

    /// The same state on the next leg, for the people who wait for him there.
    pub fn waits_on(&self, next: Travels) -> Self {
        let mut there = self.clone();
        there.goes_on_to(next);
        there.arrives(next.here().place);
        there.stands_at(next);
        (there.fell, there.led) = (None, None);
        there
    }

    /// He is on that leg, after so many metres of it, and on the back of the pony
    /// that he gets for it. Those of the leg before have stayed behind.
    pub fn stands_at(&mut self, travels: Travels) {
        let [at, way] = travels.here().at(travels.gone, travels.home);
        self.stood = Some([at.extend(0.), way.extend(-0.05)].map(Into::into));
        self.left
            .retain(|id, _| !Horse::of(id).is_some_and(Horse::is_on_the_road));
        (self.mounted, self.rope) = (None, None);
        let his = travels.here().his.as_deref().and_then(Horse::of);
        if let Some(his) = his {
            self.leaves(his, [at, way], None, true);
            self.mounted = Some(his.id.clone());
            self.rope = Some(his.id.clone());
        }
    }

    /// What of his things may not leave the kingdom.
    pub fn carries_out(&self, kinds: &Kinds) -> Found {
        let armour = self.man.things().map(|(_, thing)| thing);
        let armour = armour.filter(|it| kinds.of(it).is_some_and(|kind| kind.sort == Sort::Armour));
        Found {
            money: self.man.purse.sum().saturating_sub(PLENTY),
            armour: armour.map(|it| it.kind.clone()).collect(),
        }
    }

    /// The men of the warden have what they were looking for. He keeps the
    /// rest.
    pub fn is_searched(&mut self, kinds: &Kinds) -> Found {
        let found = self.carries_out(kinds);
        let paid = self.man.purse.pay(found.money);
        debug_assert!(paid);
        self.man.loses(|thing| found.armour.contains(&thing.kind));
        found
    }

    /// He gives the man at the border something for looking the other way.
    pub fn is_waved_on(&mut self) -> bool {
        self.man.purse.pay(LOOKS_AWAY)
    }

    /// The due of the forester for one cart. True if he had it.
    pub fn pays_toll(&mut self) -> bool {
        self.man.purse.pay(TOLL)
    }

    /// What the men in the wood want of him: half of what he has, and no less
    /// than they came for.
    pub fn ransom(&self) -> u32 {
        let has = self.man.purse.sum();
        has.min(RANSOM.max(has / 2))
    }

    pub fn is_robbed(&mut self) -> u32 {
        let sum = self.ransom();
        let paid = self.man.purse.pay(sum);
        debug_assert!(paid);
        sum
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use money::{PENNY, Purse};

    fn in_york(pence: u32) -> (Parish, Kinds) {
        let kinds = Kinds::read().unwrap();
        let mut it = Parish::begin(&kinds, &[]);
        it.arrives(Place::York);
        it.man.purse = Purse::of(pence * PENNY);
        (it, kinds)
    }

    #[test]
    fn it_goes_from_york_to_the_loch_and_back_the_same_way() {
        let legs = &JOURNEY.legs;
        let ends = [legs.first(), legs.last()].map(|leg| leg.unwrap().place);
        assert_eq!(ends, [Place::York, Place::Urquhart]);
        for (home, from) in [false, true].into_iter().zip(ends) {
            let mut it = JOURNEY.begins(from).unwrap();
            assert_eq!(it.home, home);
            let mut seen = vec![it.here().place];
            while let Some(next) = it.next() {
                let change = it.change().unwrap();
                let places = [it, next].map(|it| it.here().place);
                assert_eq!([change.from, change.to], places);
                // The end of the one lies on the beginning of the other.
                let ([end, way], [start, leads]) = (
                    it.here().at(it.here().long(), home),
                    next.here().at(0., home),
                );
                assert!((end + change.shift.truncate()).distance(start) < 1e-3);
                assert!(Vec2::from_angle(change.turn).rotate(way).distance(leads) < 1e-3);
                it = next;
                seen.push(it.here().place);
            }
            assert_eq!(seen.len(), legs.len());
            assert!(it.change().is_none());
        }
        assert!(JOURNEY.is_only_seen(Place::Border) && !JOURNEY.is_only_seen(Place::York));
        assert!(JOURNEY.begins(Place::Border).is_none());
        assert!(JOURNEY.begins(Place::Wharram).is_none());
    }

    #[test]
    fn it_takes_the_days_and_the_pence_that_it_takes() {
        let (mut it, _) = in_york(0);
        assert!(it.rides_along(false).is_err() && it.travels.is_none());
        it.man.purse = Purse::of(200 * PENNY);
        it.rides_along(false).unwrap();
        assert!(it.may_set_out().is_none());
        assert_eq!(it.man.purse.sum(), 164 * PENNY);
        let begun = it.now;
        while let Some(next) = it.travels.unwrap().next() {
            it.goes_on_to(next);
            let hour = next.here().hour(false);
            assert!((it.now.hour() - hour).abs() < 0.01, "{}", it.now.hour());
            let slept = next.before()[0] >= 1.;
            assert!(!slept || it.man.body.hunger < 0.5);
            assert!(!it.travels.unwrap().works);
        }
        let days = it.now.since(begun) / 86_400.;
        let all: f64 = JOURNEY.legs.iter().map(|leg| leg.days).sum();
        assert!((days - all).abs() < 2., "{days} and not {all}");
        assert!((22. ..32.).contains(&days), "{days}");
        let far: f64 = JOURNEY.legs.iter().map(|leg| leg.kilometres).sum();
        assert!((600. ..660.).contains(&far), "{far}");
        let left = it.man.purse.sum() / PENNY;
        assert!((40..100).contains(&left), "{left}");
    }

    #[test]
    fn the_last_stretch_home_ends_in_the_afternoon() {
        let galtres = Travels {
            leg: JOURNEY.leg(Place::Galtres).unwrap(),
            home: true,
            ..Travels::default()
        };
        let own = JOURNEY.legs[0].hour(true);
        // The ride through the forest takes half an hour. If he has been slow
        // there, the cart still needs its time.
        for (late, there) in [(0.6, own), (4., 9.6 + 4. + 3.6)] {
            let (mut it, _) = in_york(100);
            it.now = it.now.next(JOURNEY.legs[galtres.leg].hour(true) + late);
            let day = it.now.day_number();
            it.travels = Some(galtres);
            it.goes_on_to(galtres.next().unwrap());
            let hour = it.now.hour();
            assert!((hour - there).abs() < 0.05, "{hour} and not {there}");
            assert_eq!(it.now.day_number(), day);
        }
    }

    #[test]
    fn whoever_has_no_money_works_and_whoever_runs_out_of_it_goes_hungry() {
        let (mut it, _) = in_york(0);
        it.rides_along(true).unwrap();
        while let Some(next) = it.travels.unwrap().next() {
            it.goes_on_to(next);
            let slept = next.before()[0] >= 1.;
            assert!(!slept || it.man.body.hunger < 0.6);
            assert!(it.travels.unwrap().works);
        }
        // He pays for the cart, and has nothing left for bread and for a pony.
        let (mut it, _) = in_york(40);
        it.rides_along(false).unwrap();
        for _ in 0..2 {
            it.goes_on_to(it.travels.unwrap().next().unwrap());
        }
        assert!(it.man.body.hunger > 0.7 && !it.travels.unwrap().works);
        it.goes_on_to(it.travels.unwrap().next().unwrap());
        assert!(it.travels.unwrap().works);
    }

    #[test]
    fn what_happens_goes_by_the_day_and_not_every_time() {
        let days = 0..400;
        for leg in &JOURNEY.legs {
            for home in [false, true] {
                let met = days.clone().filter(|day| leg.happens(home, *day).is_some());
                let share = met.count() as f64 / 400.;
                let way = usize::from(home);
                let odds = leg.events.iter().filter(|it| it.after[way].is_some());
                let none = odds.fold(1., |none, it| none * (1. - it.odds));
                assert!((share - (1. - none)).abs() < 0.08, "{share} {}", 1. - none);
            }
        }
        let border = &JOURNEY.legs[JOURNEY.leg(Place::Border).unwrap()];
        let search = |home| border.happens(home, 7).map(|(_, it)| it.what);
        assert_eq!(search(false), Some(Event::Search));
        assert_ne!(search(true), Some(Event::Search));
    }

    #[test]
    fn at_the_border_they_take_what_may_not_leave_the_kingdom() {
        let (mut it, kinds) = in_york(70);
        assert!(it.carries_out(&kinds).is_empty());
        it.man.purse = Purse::of(200 * PENNY);
        it.man.carry(crate::parish::Thing::new("bascinet"));
        let pack = it.man.pack.len();
        assert!(it.man.sword.is_some());
        let found = it.is_searched(&kinds);
        assert_eq!((found.money, found.armour.len()), (120 * PENNY, 1));
        assert_eq!(it.man.purse.sum(), PLENTY);
        assert!(it.man.pack.len() + 1 == pack && it.man.sword.is_some());
        assert!(it.carries_out(&kinds).is_empty());
        it.check(&kinds).unwrap();
        assert!(it.is_waved_on() && it.man.purse.sum() == PLENTY - LOOKS_AWAY);
        // Nobody is asked for more than he has.
        for pence in [0, 3, 24, 100] {
            it.man.purse = Purse::of(pence * PENNY);
            let wants = it.ransom();
            assert_eq!(it.is_robbed(), wants);
            assert_eq!(it.man.purse.sum(), pence * PENNY - wants);
            assert!(wants <= pence * PENNY && (pence < 24 || wants >= RANSOM));
        }
    }
}
