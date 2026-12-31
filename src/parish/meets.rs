//! What can happen on the road north to whoever comes by, on a cart, on a horse
//! or on his own feet (`assets/life/road-events.json`). The day says whether it
//! does, as on the older journey (`super::journey`), and on one day nothing
//! happens twice.
use super::{Basis, Event, Horse, Parish, Place, money::PENNY, rounds::chance};
use anyhow::{Result, ensure};
use glam::Vec2;
use serde::{Deserialize, Serialize};
use std::sync::LazyLock;

/// So far beside the road he still comes by, in metres.
const BESIDE: f32 = 14.;
/// What a horse costs him that stays with the Scots, in farthings. C
const FORFEIT: u32 = 60 * PENNY;

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Meeting {
    pub what: Event,
    pub place: Place,
    /// Where it begins, and which way the road goes north there.
    at: [f32; 2],
    north: [f32; 2],
    /// It happens to whoever goes home, and not to whoever goes north.
    #[serde(default)]
    pub home: bool,
    /// It only happens to a cart.
    #[serde(default)]
    pub cart: bool,
    /// On so many of all days.
    odds: f64,
    /// Those who come for it.
    #[serde(default)]
    pub who: Vec<String>,
    #[serde(rename = "basis")]
    _basis: Basis,
}

pub static MEETINGS: LazyLock<Vec<Meeting>> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/road-events.json");
    read(text).expect("assets/life/road-events.json")
});

fn read(text: &str) -> Result<Vec<Meeting>> {
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct File {
        #[serde(rename = "about")]
        _about: String,
        events: Vec<Meeting>,
    }
    let file: File = serde_json::from_str(text)?;
    for it in &file.events {
        let sound = (0. ..=1.).contains(&it.odds) && Vec2::from(it.north).is_normalized();
        ensure!(sound, "{:?} does not add up", it.what);
    }
    Ok(file.events)
}

/// He has met them, or would have on another day.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Met {
    what: Event,
    home: bool,
    day: i64,
}

impl Meeting {
    /// Where it begins, and which way somebody goes there to whom it happens.
    pub fn begins(&self) -> [Vec2; 2] {
        let north = Vec2::from(self.north);
        [self.at.into(), if self.home { -north } else { north }]
    }

    /// Somebody goes past it between two places.
    fn is_passed(&self, ends: [Vec2; 2]) -> bool {
        let [at, way] = self.begins();
        let [before, behind] = ends.map(|it| it - at);
        let beside = behind.perp_dot(way).abs() < BESIDE;
        beside && before.dot(way) < 0. && behind.dot(way) >= 0.
    }

    /// Whether they are there on this day.
    pub fn is_on(&self, day: i64) -> bool {
        let seed = 8191 * (self.place as u64 + 1) + self.what as u64;
        chance(seed, day, usize::from(self.home)) < self.odds
    }
}

impl Parish {
    /// Whom he meets, if he goes from the one point to the other now. Nobody
    /// comes for the same thing twice on one day. `cart` says that he sits on one.
    pub fn meets(&mut self, ends: [Vec2; 2], cart: bool) -> Option<&'static Meeting> {
        let day = self.now.day_number();
        self.met.retain(|it| it.day == day);
        let place = self.place;
        let it = MEETINGS.iter().find(|it| {
            let known = |met: &Met| (met.what, met.home) == (it.what, it.home);
            let new = !self.met.iter().any(known);
            it.place == place && (cart || !it.cart) && new && it.is_passed(ends)
        })?;
        let (what, home) = (it.what, it.home);
        self.met.push(Met { what, home, day });
        // They only remember whoever has given his word.
        let known = what != Event::Oath || self.sworn.is_some();
        (known && it.is_on(day)).then_some(it)
    }

    /// He takes this horse over the border and swears to bring it home.
    pub fn swears_to_bring_back(&mut self, horse: &Horse) {
        self.sworn = Some(horse.id.clone());
    }

    /// He comes home. If he has not brought the horse back for which he gave his
    /// word, he pays. Returns how much, if so.
    pub fn is_held_to_his_word(&mut self) -> Result<(), u32> {
        let Some(horse) = self.sworn.take() else {
            return Ok(());
        };
        let with = [&self.mounted, &self.rope];
        if with.iter().any(|it| it.as_ref() == Some(&horse)) {
            return Ok(());
        }
        let sum = FORFEIT.min(self.man.purse.sum());
        let paid = self.man.purse.pay(sum);
        debug_assert!(paid);
        Err(sum)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Kinds, money::Purse};

    fn he() -> Parish {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        it.man.purse = Purse::of(4000);
        it
    }

    fn of(what: Event, home: bool) -> &'static Meeting {
        let mut all = MEETINGS.iter();
        all.find(|it| (it.what, it.home) == (what, home)).unwrap()
    }

    /// He goes by there, northward or home.
    fn goes_by(it: &mut Parish, meeting: &Meeting, north: bool, cart: bool) -> Option<Event> {
        it.place = meeting.place;
        let way = Vec2::from(meeting.north) * if north { 1. } else { -1. };
        let at = Vec2::from(meeting.at) + 2. * way.perp();
        Some(it.meets([at - way, at + way], cart)?.what)
    }

    #[test]
    fn what_happens_goes_by_the_day_and_only_once() {
        for (what, home, odds) in [
            (Event::Toll, false, 0.34),
            (Event::Robbers, false, 0.22),
            (Event::Robbers, true, 0.22),
            (Event::Wheel, false, 0.25),
        ] {
            let meeting = of(what, home);
            let mut it = he();
            let mut met = 0;
            for _ in 0..400 {
                it.now = it.now.after(86_400.);
                let first = goes_by(&mut it, meeting, !home, true);
                met += u32::from(first == Some(what));
                assert_eq!(goes_by(&mut it, meeting, !home, true), None);
            }
            let share = f64::from(met) / 400.;
            assert!((share - odds).abs() < 0.07, "{what:?} {share}");
        }
    }

    #[test]
    fn the_men_of_the_warden_look_at_whoever_goes_north_and_at_nobody_else() {
        let bar = of(Event::Search, false);
        for cart in [true, false] {
            let mut it = he();
            assert_eq!(goes_by(&mut it, bar, true, cart), Some(Event::Search));
            assert_eq!(goes_by(&mut it, bar, false, cart), None);
        }
        // A toll is for wheels.
        let toll = of(Event::Toll, false);
        for day in 0..60 {
            let mut it = he();
            it.now = it.now.after(f64::from(day) * 86_400.);
            assert_eq!(goes_by(&mut it, toll, true, false), None);
        }
    }

    #[test]
    fn whoever_comes_home_without_the_horse_pays_for_it() {
        let home = of(Event::Oath, true);
        let brown = Horse::of("brown").unwrap();
        let mut it = he();
        assert_eq!(goes_by(&mut it, home, false, false), None);
        it.met.clear();
        it.swears_to_bring_back(brown);
        assert_eq!(goes_by(&mut it, home, false, false), Some(Event::Oath));
        it.rope = Some("brown".into());
        assert_eq!(it.is_held_to_his_word(), Ok(()));
        assert!(it.sworn.is_none());
        it.swears_to_bring_back(brown);
        it.rope = None;
        let before = it.man.purse.sum();
        assert_eq!(it.is_held_to_his_word(), Err(FORFEIT));
        assert_eq!(it.man.purse.sum(), before - FORFEIT);
        // Nobody can pay more than he has, and nobody pays twice.
        it.swears_to_bring_back(brown);
        it.man.purse = Purse::of(5);
        assert_eq!(it.is_held_to_his_word(), Err(5));
        assert_eq!(it.is_held_to_his_word(), Ok(()));
    }
}
