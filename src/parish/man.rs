//! What the player has, wears and holds, and how he feels.
use super::{
    body::Body,
    money::Purse,
    things::{Kinds, Slot, Sort, Thing},
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, default)]
pub struct Man {
    pub purse: Purse,
    pub body: Body,
    pub worn: BTreeMap<Slot, Thing>,
    pub pack: Vec<Thing>,
    /// The sword at his side, and whether it is in his hand.
    pub sword: Option<Thing>,
    pub scabbard: Option<Thing>,
    pub drawn: bool,
    /// What burns, or could, in his left hand.
    pub torch: Option<Thing>,
}

impl Man {
    /// Put something into the pack, on the heap of its like if there is one.
    pub fn carry(&mut self, thing: Thing) {
        if thing.count == 0 {
            return;
        }
        match self.pack.iter_mut().find(|t| t.alike(&thing)) {
            Some(heap) => heap.count += thing.count,
            None => self.pack.push(thing),
        }
    }

    /// Take one thing out of the pack.
    pub fn unpack(&mut self, at: usize) -> Option<Thing> {
        let heap = self.pack.get_mut(at)?;
        if heap.count > 1 {
            heap.count -= 1;
            Some(Thing {
                count: 1,
                ..heap.clone()
            })
        } else {
            Some(self.pack.remove(at))
        }
    }

    /// Put on, gird on or take in hand what lies in the pack. What was in its
    /// place goes back there.
    pub fn use_from_pack(&mut self, at: usize, kinds: &Kinds) -> bool {
        let Some(kind) = self.pack.get(at).and_then(|t| kinds.of(t)) else {
            return false;
        };
        let (slot, sort) = (kind.slot, kind.sort);
        if slot.is_none() && !matches!(sort, Sort::Sword | Sort::Scabbard | Sort::Fire) {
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
        true
    }

    /// Take something off. The braies stay where they are.
    pub fn take_off(&mut self, slot: Slot) -> bool {
        if slot == Slot::Braies {
            return false;
        }
        let Some(thing) = self.worn.remove(&slot) else {
            return false;
        };
        self.carry(thing);
        true
    }

    /// Put the sword from his side into the pack.
    pub fn ungird(&mut self) -> bool {
        self.drawn = false;
        let Some(sword) = self.sword.take() else {
            return false;
        };
        self.carry(sword);
        true
    }

    /// Put the scabbard from his side into the pack.
    pub fn unhang(&mut self) -> bool {
        let Some(scabbard) = self.scabbard.take() else {
            return false;
        };
        self.carry(scabbard);
        true
    }

    /// Everything on him, in kilograms.
    pub fn load(&self, kinds: &Kinds) -> f32 {
        (self.worn.values())
            .chain(&self.pack)
            .chain(&self.sword)
            .chain(&self.scabbard)
            .chain(&self.torch)
            .filter_map(|t| Some(kinds.of(t)?.kilograms * t.count as f32))
            .sum()
    }

    /// The fitted items that show what he wears.
    pub fn shown<'a>(&'a self, kinds: &'a Kinds) -> impl Iterator<Item = &'a str> {
        (self.worn.values())
            .filter_map(|t| kinds.of(t))
            .flat_map(|kind| kind.shown.iter().map(String::as_str))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn dressed() -> (Man, Kinds) {
        let kinds = Kinds::read().unwrap();
        let mut man = Man::default();
        for id in ["braies", "wool-hose", "linen-shirt", "castile"] {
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
        assert!(!man.take_off(Slot::Braies));
        assert!(man.take_off(Slot::Shirt) && !man.take_off(Slot::Shirt));
        assert!(!man.shown(&kinds).any(|item| item == "linen-shirt"));
        assert_eq!(man.load(&kinds), load);
        assert!(man.use_from_pack(0, &kinds));
        assert!(man.shown(&kinds).any(|item| item == "linen-shirt"));
        // Another pair takes the place of the first.
        man.carry(Thing::new("grey-wool-hose"));
        assert!(man.use_from_pack(0, &kinds));
        assert_eq!(man.worn[&Slot::Hose].kind, "grey-wool-hose");
        assert_eq!(man.pack, [Thing::new("wool-hose")]);
        assert!(man.ungird() && man.sword.is_none() && !man.ungird());
        man.scabbard = Some(Thing::new("castile"));
        assert!(man.unhang() && !man.unhang());
        assert_eq!(man.pack.last().unwrap().count, 2);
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
