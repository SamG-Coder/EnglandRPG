//! He has been in the pond. His clothes hold the water as far up as he was in
//! it, and it goes out of them with time, sooner by a hearth.
use super::{Kinds, Man, Slot, Sort};
use serde::{Deserialize, Serialize};

/// Seconds until his clothes are dry in the open air (R, a woollen coat on a
/// mild day in September), and how many times sooner that is by a fire.
const DRIES: f64 = 5. * 3600.;
pub const FIRE: f64 = 5.;
/// Water carries so much of what a thing weighs. Cloth floats at first and
/// holds air, and iron is nearly eight times as heavy as water.
const CLOTH: f32 = 0.75;
const IRON: f32 = 0.13;
/// Metres in a second, twice over.
const GRAVITY: f32 = 9.81;

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Wet {
    /// So far up from his soles, in metres, and what is left of the water, up
    /// to one.
    pub to: f32,
    pub share: f32,
}

impl super::Thing {
    /// Whole loaves that fit under a sound lid.
    pub fn room_for_bread(&self) -> u32 {
        if self.worn >= 1. {
            return 0;
        }
        match self.kind.as_str() {
            "ash-bowl" | "clay-pot" => 1,
            "ash-box" | "clay-jar" => 2,
            _ => 0,
        }
    }
}

impl Man {
    /// Water comes up to there on him.
    pub fn soaks(&mut self, to: f32) {
        let old = self.wet.unwrap_or_default();
        // What was dry above it stays so.
        let to = if old.share > 0.3 { old.to.max(to) } else { to };
        self.wet = Some(Wet { to, share: 1. });
    }

    pub fn dries(&mut self, seconds: f64) {
        self.wet = self.wet.and_then(|wet| {
            let share = wet.share - (seconds / DRIES) as f32;
            (share > 0.).then_some(Wet { share, ..wet })
        });
    }

    /// Newtons with which all that he has on him pulls him down in water.
    pub fn sinks(&self, kinds: &Kinds) -> f32 {
        let weighs = self.things().filter_map(|(_, thing)| {
            let kind = kinds.of(thing)?;
            let floats = match (kind.sort, kind.slot) {
                (Sort::Armour, Some(Slot::Aketon)) => CLOTH,
                (Sort::Armour | Sort::Sword | Sort::Tool, _) => IRON,
                (Sort::Wood, _) => 1.,
                _ => CLOTH,
            };
            Some((1. - floats) * kind.kilograms * thing.count as f32)
        });
        GRAVITY * weighs.sum::<f32>()
    }

    /// How much more the water holds him in his clothes than without them.
    pub fn drags(&self) -> f32 {
        let each = |slot: &Slot| match slot {
            Slot::Cote | Slot::Aketon => 0.35,
            Slot::Shirt | Slot::Hose | Slot::Boots | Slot::Mail => 0.14,
            Slot::Hood | Slot::Plates => 0.08,
            _ => 0.02,
        };
        self.worn.keys().map(each).sum()
    }

    /// The water gets into what he has with him. Returns how many loaves it
    /// has spoiled.
    pub fn spoils(&mut self) -> u32 {
        // Bread in his hand is out of its pot. Pack the rest under the lids first.
        let loaf = |thing: &super::Thing| matches!(thing.kind.as_str(), "loaf" | "white-loaf");
        let mut room = self
            .pack
            .iter()
            .map(|it| it.room_for_bread() * it.count)
            .sum::<u32>();
        let mut lost = self.held.take_if(|it| loaf(it)).map_or(0, |it| it.count);
        self.pack.retain_mut(|it| {
            if loaf(it) {
                let kept = it.count.min(room);
                lost += it.count - kept;
                room -= kept;
                it.count = kept;
            }
            it.count > 0
        });
        lost
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Parish, Thing};

    #[test]
    fn he_is_dry_again_after_some_hours_and_sooner_by_a_fire() {
        let mut man = Man::default();
        man.dries(1.);
        assert_eq!(man.wet, None);
        man.soaks(0.4);
        man.soaks(1.5);
        man.soaks(0.4);
        assert_eq!(man.wet, Some(Wet { to: 1.5, share: 1. }));
        man.dries(4. * 3600.);
        let left = man.wet.unwrap();
        assert!((0.1..0.3).contains(&left.share));
        // He has only been in it to his knees since.
        man.soaks(0.4);
        assert_eq!(man.wet, Some(Wet { to: 0.4, share: 1. }));
        man.dries(6. * 3600.);
        assert_eq!(man.wet, None);
    }

    #[test]
    fn iron_pulls_him_down_and_wool_hardly_does() {
        let kinds = Kinds::read().unwrap();
        let parish = Parish::begin(&kinds, &[]);
        let mut man = Man {
            worn: parish.man.worn.clone(),
            ..Man::default()
        };
        man.worn.remove(&Slot::Mail);
        let light = man.sinks(&kinds);
        assert!((0.2..16.).contains(&light), "{light}");
        man.worn.insert(Slot::Mail, Thing::new("mail-shirt"));
        let heavy = man.sinks(&kinds) - light;
        assert!((75.0..95.).contains(&heavy), "{heavy}");
        assert!((0.05..1.4).contains(&man.drags()));
    }

    #[test]
    fn bread_is_spoiled_and_a_whetstone_is_not() {
        let mut man = Man {
            pack: ["loaf", "whetstone"].map(Thing::new).to_vec(),
            held: Some(Thing::new("loaf")),
            ..Default::default()
        };
        assert_eq!(man.spoils(), 2);
        assert_eq!(man.pack, [Thing::new("whetstone")]);
        assert_eq!((man.held.clone(), man.spoils()), (None, 0));
    }
}
