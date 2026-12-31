//! The places that a road joins. Each has a scene of its own, and what lies
//! about in one of them stays there while he is in another.
use super::{Heavens, Moment, Parish};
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
    /// The one road from York to there on foot or on a horse, piece by piece: the
    /// forest and the fields behind York, the Wear, the Tweed, the Tay, the pass
    /// over the Mounth and the hill over Loch Ness.
    Vale,
    Wear,
    Tweed,
    Tay,
    Mounth,
    Ness,
    /// The street in Spain where his company lay in the summer of 1367.
    Camp,
}

impl Place {
    /// There is a pillory, and there are people who judge him before it.
    pub fn has_pillory(self) -> bool {
        matches!(self, Self::Wharram | Self::York)
    }

    /// Degrees north. The pieces of the road north stand for the land between
    /// their ends, so the sun goes a little lower from one to the next.
    pub const fn latitude(self) -> f64 {
        match self {
            Self::Wharram => super::time::HOME,
            Self::York | Self::Way => 53.96,
            Self::Galtres | Self::Vale => 54.1,
            Self::Wear => 54.8,
            Self::Border | Self::Tweed => 55.7,
            Self::Tay => 56.4,
            Self::Drumochter | Self::Mounth => 56.9,
            Self::Ness | Self::Urquhart => 57.32,
            Self::Camp => 41.65,
        }
    }

    /// The hours of sunrise and sunset there on this day.
    pub fn daylight(self, now: Moment) -> [f64; 2] {
        now.daylight_at(self.latitude())
    }

    /// What stands in the sky over it.
    pub fn heavens(self, now: Moment) -> Heavens {
        now.heavens_at(self.latitude())
    }

    /// It is a piece of the road north.
    pub const fn is_on_the_road_north(self) -> bool {
        use Place::*;
        matches!(self, Vale | Wear | Tweed | Tay | Mounth | Ness)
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
fn whoever_he_has_killed_is_dead_in_the_next_place_too() {
    use super::{Kinds, What};
    let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
    it.did(What::Killed, Some("john-carter"), None, glam::Vec3::ZERO);
    assert!(it.is_dead("john-carter") && !it.is_dead("maud"));
    for place in [Place::Way, Place::York, Place::Wharram] {
        it.arrives(place);
        assert!(it.is_dead("john-carter"), "he lives in {place:?}");
    }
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
