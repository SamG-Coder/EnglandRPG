//! The places that a road joins. Each has a scene of its own, and what lies
//! about in one of them stays there while he is in another.
use super::Parish;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Place {
    #[default]
    Wharram,
    York,
    /// The road between them.
    Way,
    /// The king's castle on Loch Ness, and its land.
    Urquhart,
    /// Stretches of the way from York to there: the forest behind York, the
    /// hill before Berwick and the pass into the Highlands.
    Galtres,
    Border,
    Drumochter,
}

impl Place {
    /// There is a pillory, and there are people who judge him before it.
    pub fn has_pillory(self) -> bool {
        matches!(self, Self::Wharram | Self::York)
    }
}

impl Parish {
    /// He is there now. Somewhere else than before he begins where the scene
    /// begins. Whoever was after him has lost him, where the people of that
    /// place are nobody knows yet, and they have not heard of what he has done
    /// in the other one.
    pub fn arrives(&mut self, place: Place) {
        if self.place == place {
            return self.arms_the_watch();
        }
        self.gets_away();
        let there = self.elsewhere.remove(&place).unwrap_or_default();
        let here = std::mem::replace(&mut self.lying, there);
        self.elsewhere.insert(self.place, here);
        let there = self.cases.remove(&place).unwrap_or_default();
        let here = std::mem::replace(&mut self.deeds, there);
        if !here.is_empty() {
            self.cases.insert(self.place, here);
        }
        self.folk.clear();
        self.errands.clear();
        self.hidden.clear();
        (self.asked, self.led) = (None, None);
        (self.place, self.stood, self.cell) = (place, None, None);
        self.arms_the_watch();
        self.is_named(self.now);
    }
}

#[test]
fn what_lies_about_in_the_village_waits_there_for_him() {
    use super::{Kinds, Thing};
    let kinds = Kinds::read().unwrap();
    let mut it = Parish::begin(&kinds, &[]);
    let village = it.lying.clone();
    assert!(!village.is_empty());
    let all = it.things().count();
    it.stood = Some([[1.; 3]; 2]);
    it.arrives(Place::Wharram);
    assert!(it.stood.is_some());
    it.arrives(Place::York);
    assert!(it.lying.is_empty() && it.stood.is_none());
    // The officers there have swords of their own.
    let keep = super::Court::of(Place::York).unwrap().officers().count();
    assert_eq!(it.things().count(), all + keep);
    it.lay(Thing::new("torch"), [2.; 3], 0.);
    let text = serde_json::to_string(&it).unwrap();
    let mut it: Parish = serde_json::from_str(&text).unwrap();
    assert_eq!((it.place, it.lying.len()), (Place::York, 1));
    it.arrives(Place::Wharram);
    assert_eq!(it.lying, village);
    it.arrives(Place::York);
    assert_eq!(it.lying.len(), 1);
}

#[test]
fn a_game_that_names_no_place_is_in_the_village() {
    let kinds = super::Kinds::read().unwrap();
    let it = Parish::begin(&kinds, &[]);
    let mut old = serde_json::to_value(&it).unwrap();
    let fields = old.as_object_mut().unwrap();
    assert!(fields.remove("place").is_some() && fields.remove("elsewhere").is_some());
    let it: Parish = serde_json::from_value(old).unwrap();
    assert!(it.place == Place::Wharram && it.elsewhere.is_empty());
}
