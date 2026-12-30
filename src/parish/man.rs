//! What the player has, wears and holds, and how he feels.
use super::{
    body::Body,
    money::Purse,
    skill::Skills,
    things::{self, Kind, Kinds, Slot, Sort, Thing},
    time::Moment,
    wet::Wet,
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, default)]
pub struct Man {
    pub purse: Purse,
    pub body: Body,
    #[serde(skip_serializing_if = "Skills::is_new")]
    pub skills: Skills,
    pub worn: BTreeMap<Slot, Thing>,
    pub pack: Vec<Thing>,
    /// The sword at his side, and whether it is in his hand. Whatever hangs
    /// there hangs on a girdle.
    pub sword: Option<Thing>,
    pub scabbard: Option<Thing>,
    pub drawn: bool,
    /// He sits or lies, and for so long it lies beside him.
    pub aside: bool,
    /// What burns, or could, in his left hand.
    pub torch: Option<Thing>,
    /// In his free hand: what he eats or drinks, or has just picked up.
    pub held: Option<Thing>,
    /// A load on his shoulder, with his left hand on it. The other is free.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub shoulder: Option<Thing>,
    /// The horses that are his. He has none of them on him.
    pub beasts: Vec<Thing>,
    /// Since when he has the blood of somebody else on him.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub blood: Option<Moment>,
    /// He has been in the water.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub wet: Option<Wet>,
}

/// Where he has a thing.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum At {
    Worn(Slot),
    Sword,
    Scabbard,
    Torch,
    Hand,
    Shoulder,
    Pack(usize),
    /// One of his horses, and one whose rope he holds.
    Beast(usize),
    Rope,
}

impl Man {
    /// Everything on him, and where he has it.
    pub fn things(&self) -> impl Iterator<Item = (At, &Thing)> {
        let side = [
            (At::Sword, &self.sword),
            (At::Scabbard, &self.scabbard),
            (At::Torch, &self.torch),
            (At::Hand, &self.held),
            (At::Shoulder, &self.shoulder),
        ];
        (self
            .worn
            .iter()
            .map(|(slot, thing)| (At::Worn(*slot), thing)))
        .chain(
            side.into_iter()
                .filter_map(|(at, it)| Some((at, it.as_ref()?))),
        )
        .chain((self.pack.iter().enumerate()).map(|(i, thing)| (At::Pack(i), thing)))
    }

    /// What he could give away as he stands there: all but what he wears and
    /// the torch that burns in his hand.
    pub fn loose(&self) -> impl Iterator<Item = (At, &Thing)> {
        let fixed = |at: &At| matches!(at, At::Worn(_) | At::Torch);
        self.things().filter(move |(at, _)| !fixed(at))
    }

    /// The horses that are his.
    pub fn herd(&self) -> impl Iterator<Item = (At, &Thing)> {
        (self.beasts.iter().enumerate()).map(|(i, thing)| (At::Beast(i), thing))
    }

    /// Put something into the pack, on the heap of its like if there is one.
    pub fn carry(&mut self, thing: Thing) {
        things::heap(&mut self.pack, thing);
    }

    /// Somebody takes all of that from him, in his pack or on him.
    pub fn loses(&mut self, gone: impl Fn(&Thing) -> bool) {
        self.pack.retain(|it| !gone(it));
        self.worn.retain(|_, it| !gone(it));
    }

    /// Take one thing out of the pack.
    pub fn unpack(&mut self, at: usize) -> Option<Thing> {
        things::one_of(&mut self.pack, at)
    }

    /// What he gets goes into the pack. Only a scabbard goes round the bare
    /// sword at his side at once, and a horse stands where he stands.
    pub fn receive(&mut self, thing: Thing, kinds: &Kinds) {
        let bare = self.sword.is_some() && self.scabbard.is_none();
        match kinds.of(&thing).map(|kind| kind.sort) {
            Some(Sort::Scabbard) if bare => self.scabbard = Some(thing),
            Some(Sort::Horse) => self.beasts.push(thing),
            _ => self.carry(thing),
        }
    }

    /// A sword or a scabbard hangs at his side, or lies beside him.
    pub fn girt(&self) -> bool {
        self.sword.is_some() || self.scabbard.is_some()
    }

    /// The girdle in his pack.
    fn spare(&self, kinds: &Kinds) -> Option<usize> {
        let girdle = |kind: &Kind| kind.slot == Some(Slot::Girdle);
        (self.pack.iter()).position(|t| kinds.of(t).is_some_and(girdle))
    }

    /// He has a girdle on, or could put one on.
    pub fn has_girdle(&self, kinds: &Kinds) -> bool {
        self.worn.contains_key(&Slot::Girdle) || self.spare(kinds).is_some()
    }

    /// Something has to carry what hangs at his side: the girdle that he has
    /// on, or one from his pack. A file from before there was a rule for it
    /// may know of neither, and then he gets one.
    pub fn put_girdle_on(&mut self, kinds: &Kinds) {
        if self.girt() && !self.worn.contains_key(&Slot::Girdle) {
            let own = self.spare(kinds).and_then(|at| self.unpack(at));
            let girdle = own.unwrap_or_else(|| Thing::new("leather-girdle"));
            self.worn.insert(Slot::Girdle, girdle);
        }
    }

    /// He gives one thing away. The braies stay where they are. What hangs on
    /// his girdle goes into the pack without it.
    pub fn give(&mut self, at: At) -> Option<Thing> {
        if at == At::Worn(Slot::Girdle) && self.worn.contains_key(&Slot::Girdle) {
            self.drawn = false;
            let hung = [self.sword.take(), self.scabbard.take()];
            hung.into_iter().flatten().for_each(|it| self.carry(it));
        }
        match at {
            At::Worn(Slot::Braies) => None,
            At::Worn(slot) => self.worn.remove(&slot),
            At::Sword => {
                self.drawn = false;
                self.sword.take()
            }
            At::Scabbard => self.scabbard.take(),
            At::Torch => self.torch.take(),
            At::Hand => self.held.take(),
            At::Shoulder => self.shoulder.take(),
            At::Pack(i) => self.unpack(i),
            At::Beast(i) => (i < self.beasts.len()).then(|| self.beasts.remove(i)),
            At::Rope => None,
        }
    }

    pub(super) fn thing_mut(&mut self, at: At) -> Option<&mut Thing> {
        match at {
            At::Worn(slot) => self.worn.get_mut(&slot),
            At::Sword => self.sword.as_mut(),
            At::Scabbard => self.scabbard.as_mut(),
            At::Torch => self.torch.as_mut(),
            At::Hand => self.held.as_mut(),
            At::Shoulder => self.shoulder.as_mut(),
            At::Pack(i) => self.pack.get_mut(i),
            At::Beast(i) => self.beasts.get_mut(i),
            At::Rope => None,
        }
    }

    /// Take something in his free hand. What was there goes into the pack.
    /// Everything does while he has his sword out.
    pub fn hold(&mut self, thing: Thing) {
        self.put_away();
        if self.drawn {
            self.carry(thing);
        } else {
            self.held = Some(thing);
        }
    }

    /// Put what he holds into the pack.
    pub fn put_away(&mut self) -> bool {
        let Some(thing) = self.held.take() else {
            return false;
        };
        self.carry(thing);
        true
    }

    /// One bite or one draught of what he holds, at the moment when his mouth
    /// closes. After the last one his hand is empty. False if there is
    /// nothing in it to eat or to drink.
    pub fn bite(&mut self, kinds: &Kinds) -> bool {
        let Some(thing) = &mut self.held else {
            return false;
        };
        let Some(meal) = kinds.of(thing).and_then(|kind| kind.meal) else {
            return false;
        };
        // Whole bites, so that no crumb is left over after the last one.
        let bites = meal.bites as f32;
        let gone = (thing.worn * bites).round() + 1.;
        thing.worn = gone / bites;
        self.body.eat(meal.fill / bites);
        if gone >= bites {
            self.held = None;
        }
        true
    }

    /// What he can do with one piece from this heap.
    pub fn tends(&self, thing: &Thing) -> Option<&'static str> {
        match thing.kind.as_str() {
            "tallow-candle"
                if self
                    .torch
                    .as_ref()
                    .is_some_and(|t| t.kind == "lantern" && !t.lit && t.worn > 0.) =>
            {
                Some("Put a new candle in the lantern")
            }
            "whetstone"
                if !self.drawn
                    && self.sword.as_ref().is_some_and(|t| t.worn > 0.)
                    && thing.worn < 1. =>
            {
                Some("Whet your sword")
            }
            _ => None,
        }
    }

    pub fn tend(&mut self, at: usize) -> bool {
        if self.pack.get(at).and_then(|it| self.tends(it)).is_none() {
            return false;
        }
        let Some(mut one) = self.unpack(at) else {
            return false;
        };
        if one.kind == "tallow-candle" {
            if let Some(lamp) = &mut self.torch {
                lamp.worn = 0.;
            }
        } else {
            if let Some(sword) = &mut self.sword {
                sword.worn = (sword.worn - 0.1).max(0.);
            }
            one.worn = (one.worn + 0.2).min(1.);
            self.carry(one);
        }
        true
    }

    /// Put on, gird on or take in hand what lies in the pack. What was in its
    /// place goes back there. Without a girdle nothing hangs at his side.
    pub fn use_from_pack(&mut self, at: usize, kinds: &Kinds) -> bool {
        let Some(kind) = self.pack.get(at).and_then(|t| kinds.of(t)) else {
            return false;
        };
        let (slot, sort) = (kind.slot, kind.sort);
        if slot.is_none() && !matches!(sort, Sort::Sword | Sort::Scabbard | Sort::Fire) {
            return false;
        }
        let hangs = matches!(sort, Sort::Sword | Sort::Scabbard);
        if hangs && !self.has_girdle(kinds) {
            return false;
        }
        let Some(thing) = self.unpack(at) else {
            return false;
        };
        let before = match (slot, sort) {
            (Some(slot), _) => self.worn.insert(slot, thing),
            (_, Sort::Sword) => {
                self.drawn = false;
                self.sword.replace(thing)
            }
            (_, Sort::Scabbard) => self.scabbard.replace(thing),
            _ => self.torch.replace(thing),
        };
        if let Some(before) = before {
            self.carry(before);
        }
        self.put_girdle_on(kinds);
        true
    }

    /// Put a thing into the pack, from wherever he has it. A load is too large
    /// for that.
    pub fn pack_up(&mut self, at: At) -> bool {
        let there = !matches!(at, At::Pack(_) | At::Shoulder);
        let Some(thing) = there.then(|| self.give(at)).flatten() else {
            return false;
        };
        self.carry(thing);
        true
    }

    /// Take off what he wears there. It goes into the pack.
    pub fn take_off(&mut self, slot: Slot) -> bool {
        self.pack_up(At::Worn(slot))
    }

    /// Everything on him, in kilograms.
    pub fn load(&self, kinds: &Kinds) -> f32 {
        (self.things())
            .filter_map(|(_, thing)| Some(kinds.of(thing)?.weight(thing)))
            .sum()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn dressed() -> (Man, Kinds) {
        let kinds = Kinds::read().unwrap();
        let mut man = Man::default();
        let first = ["braies", "wool-hose", "linen-shirt"];
        for id in first.into_iter().chain(["leather-girdle", "castile"]) {
            man.carry(Thing::new(id));
            assert!(man.use_from_pack(0, &kinds));
        }
        assert!(man.pack.is_empty());
        (man, kinds)
    }

    #[test]
    fn clothes_come_off_and_go_on_again_and_nothing_is_lost() {
        let (mut man, kinds) = dressed();
        let load = man.load(&kinds);
        let shirt = At::Worn(Slot::Shirt);
        assert!(!man.pack_up(At::Worn(Slot::Braies)));
        assert!(man.pack_up(shirt) && !man.pack_up(shirt) && !man.pack_up(At::Pack(0)));
        assert!(!man.worn.contains_key(&Slot::Shirt));
        assert!((man.load(&kinds) - load).abs() < 1e-5);
        assert!(man.use_from_pack(0, &kinds));
        assert_eq!(man.worn[&Slot::Shirt].kind, "linen-shirt");
        // Another pair takes the place of the first.
        man.carry(Thing::new("grey-wool-hose"));
        assert!(man.use_from_pack(0, &kinds));
        assert_eq!(man.worn[&Slot::Hose].kind, "grey-wool-hose");
        assert_eq!(man.pack, [Thing::new("wool-hose")]);
        assert!(man.pack_up(At::Sword) && man.sword.is_none() && !man.pack_up(At::Sword));
        man.scabbard = Some(Thing::new("castile"));
        assert!(man.pack_up(At::Scabbard) && !man.pack_up(At::Scabbard));
        assert_eq!(man.pack.last().unwrap().count, 2);
    }

    #[test]
    fn nothing_hangs_at_his_side_without_a_girdle() {
        let (mut man, kinds) = dressed();
        // One scabbard goes round the bare sword at once.
        for _ in 0..2 {
            man.receive(Thing::new("scabbard"), &kinds);
        }
        assert!(man.scabbard.is_some() && man.pack == [Thing::new("scabbard")]);
        let load = man.load(&kinds);
        let same = |man: &Man| (man.load(&kinds) - load).abs() < 1e-5;
        man.drawn = true;
        assert!(man.take_off(Slot::Girdle) && !man.girt() && !man.drawn);
        assert!(same(&man) && man.pack[0].count == 2);
        // It goes on again together with the sword.
        let at = |man: &Man, id: &str| man.pack.iter().position(|t| t.kind == id);
        let sword = at(&man, "castile").unwrap();
        assert!(man.use_from_pack(sword, &kinds));
        assert!(man.worn.contains_key(&Slot::Girdle) && man.sword.is_some() && same(&man));
        // He gives the girdle away and has nothing to hang the sword on.
        assert!(man.give(At::Worn(Slot::Girdle)).is_some() && !man.has_girdle(&kinds));
        let sword = at(&man, "castile").unwrap();
        assert!(!man.use_from_pack(sword, &kinds) && at(&man, "castile") == Some(sword));
        let scabbard = at(&man, "scabbard").unwrap();
        assert!(!man.use_from_pack(scabbard, &kinds) && man.scabbard.is_none());
    }

    #[test]
    fn bread_gets_smaller_with_every_bite_until_it_is_gone() {
        let (mut man, kinds) = dressed();
        assert!(!man.bite(&kinds));
        for id in ["loaf", "loaf", "ale-cup", "whetstone"] {
            man.carry(Thing::new(id));
        }
        for (at, id) in [(0, "loaf"), (1, "ale-cup")] {
            let kind = kinds.get(id).unwrap();
            let meal = kind.meal.unwrap();
            let bread = man.unpack(at).unwrap();
            man.hold(bread);
            (man.body.hunger, man.body.tired) = (0.99, 0.);
            let before = man.load(&kinds);
            for bite in 1..=meal.bites {
                assert!(man.held.is_some() && man.bite(&kinds));
                let eaten = bite as f32 / meal.bites as f32;
                assert!((man.body.hunger - (0.99 - eaten * meal.fill).max(0.)).abs() < 1e-5);
                assert!((before - man.load(&kinds) - eaten * kind.kilograms).abs() < 1e-5);
            }
            assert!(man.held.is_none() && !man.bite(&kinds));
        }
        // One loaf is left, and nobody bites into a stone.
        assert_eq!(man.pack, [Thing::new("loaf"), Thing::new("whetstone")]);
        let stone = man.unpack(1).unwrap();
        man.hold(stone.clone());
        assert!(!man.bite(&kinds) && man.held == Some(stone));
    }

    #[test]
    fn what_he_holds_goes_back_into_the_pack_and_never_gets_lost() {
        let (mut man, kinds) = dressed();
        let load = man.load(&kinds);
        man.hold(Thing::new("cheese"));
        assert!(man.bite(&kinds));
        let bitten = man.held.clone().unwrap();
        // Something else takes its place.
        man.hold(Thing::new("loaf"));
        assert_eq!(man.pack, std::slice::from_ref(&bitten));
        assert!(man.put_away() && man.held.is_none() && !man.put_away());
        // With his sword out he has no hand for it.
        man.drawn = true;
        let cheese = man.unpack(0).unwrap();
        man.hold(cheese);
        assert!(man.held.is_none() && man.pack.len() == 2);
        // What he has bitten off lies on a heap of its own.
        man.carry(Thing::new("cheese"));
        assert!(man.pack.len() == 3 && man.pack.contains(&bitten));
        let more = [("cheese", 1. + 7. / 8.), ("loaf", 1.)];
        let more: f32 = (more.iter())
            .map(|(id, n)| n * kinds.get(id).unwrap().kilograms)
            .sum();
        assert!((man.load(&kinds) - load - more).abs() < 1e-4);
    }

    #[test]
    fn like_things_make_one_heap() {
        let (mut man, kinds) = dressed();
        for _ in 0..3 {
            man.carry(Thing::new("loaf"));
        }
        let stolen = Thing {
            whose: Some("joan".into()),
            ..Thing::new("loaf")
        };
        man.carry(stolen.clone());
        assert_eq!(man.pack.len(), 2);
        assert_eq!(man.pack[0].count, 3);
        assert_eq!(man.unpack(0).unwrap().count, 1);
        assert_eq!(man.pack[0].count, 2);
        assert_eq!(man.unpack(1), Some(stolen));
        assert!(man.unpack(1).is_none());
        // Nobody wears bread.
        assert!(!man.use_from_pack(0, &kinds) && man.pack[0].count == 2);
    }
}
