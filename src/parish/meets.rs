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
