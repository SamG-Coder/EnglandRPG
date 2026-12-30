//! Herb lore: the plants that he can pick, those that he knows by name, and
//! the bunches that hang at home until they are dry. assets/life/herbs.json
//! says where each plant grows, who knows it and what people believe of it.
//! A bunch is a thing like any other. Its kind says whether it is dry, and
//! whether he knows what it is.
use super::{Basis, DAY, Moment, Parish, Skill, Thing};
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::LazyLock,
};

/// So many bunches can hang at home.
pub const PEGS: usize = 5;
/// Hours of practice for a plant that he picks, for a bunch that has become
/// dry under his roof, and for a name that he learns.
const PICKS: f32 = 0.1;
const DRIES: f32 = 0.2;
const LEARNS: f32 = 0.5;
/// How much worse than a perfect one a beginner's bunch is, and how much more
/// of it he loses while it dries.
const COARSE: f32 = 0.35;
const WASTES: f32 = 0.45;
/// Bunches of one plant go together if one is not much fresher than the other.
const ALIKE: f32 = 0.2;
/// What the kinds of things have before and behind the name of the plant.
const STRANGE: &str = "strange-";
const DRY: &str = "-dry";

/// One plant, and everything that is written about it.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Plant {
    pub id: String,
    pub name: String,
    /// What somebody sees who does not know it. Everybody knows the others.
    looks: Option<String>,
    /// Its forms in assets/life/objects.json, and a bunch of it.
    pub models: Vec<String>,
    pub bunch: Option<String>,
    /// Where a hand takes it, out along the twig and upwards, in metres, and
    /// how much narrower and longer it becomes in there.
    pub grip: [f32; 2],
    #[serde(default = "same")]
    pub gathers: [f32; 2],
    /// Where the stalk of each broad leaf of a form points and how steeply it
    /// rises, in degrees. His hand gathers them one by one.
    #[serde(default)]
    pub leaves: Vec<Vec<[f32; 2]>>,
    /// How far the wind moves it for each metre of its height.
    pub bends: f32,
    /// Days until a fresh bunch is good for nothing, until one that hangs is
    /// dry, and until something grows again where he has picked it.
    wilts: f64,
    dries: Option<f64>,
    again: f64,
    /// Who knows it, and what he says of it.
    pub told: BTreeMap<String, String>,
    /// East, north, a turn in degrees and a size.
    #[serde(default)]
    pub places: Vec<[f32; 4]>,
    /// Places on twigs, for each kind of bush as it stands without a turn and
    /// a size, and how many of them bear it.
    #[serde(default)]
    pub on: BTreeMap<String, Vec<Twig>>,
    #[serde(default)]
    pub each: usize,
    #[serde(rename = "basis")]
    _basis: Basis,
}

fn same() -> [f32; 2] {
    [1.; 2]
}

/// A place on a twig. Some fruit hangs down from there. Other sits round the
/// twig, which goes that way: its turn, and how steeply it rises, in degrees.
#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(untagged)]
pub enum Twig {
    Below([f32; 3]),
    Round([f32; 5]),
}

impl Twig {
    pub fn at(self) -> [f32; 3] {
        match self {
            Self::Below(at) | Self::Round([at @ .., _, _]) => at,
        }
    }

    pub fn way(self) -> Option<[f32; 2]> {
        match self {
            Self::Below(_) => None,
            Self::Round([.., turn, rise]) => Some([turn, rise]),
        }
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Lore {
    #[serde(rename = "about")]
    _about: String,
    plants: Vec<Plant>,
}

static LORE: LazyLock<Lore> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/herbs.json");
    serde_json::from_str(text).expect("assets/life/herbs.json")
});

impl Plant {
    pub fn all() -> &'static [Self] {
        &LORE.plants
    }

    /// What this is a bunch of, and whether it is dry.
    pub fn of(thing: &Thing) -> Option<(&'static Self, bool)> {
        let kind = thing.kind.strip_prefix(STRANGE).unwrap_or(&thing.kind);
        let own = kind.strip_suffix(DRY);
        let plant = Self::all().iter().find(|it| it.id == own.unwrap_or(kind))?;
        Some((plant, own.is_some()))
    }

    /// The kind of thing that a bunch of it is.
    fn kind(&self, known: bool, dry: bool) -> String {
        let [before, behind] =
            [(!known, STRANGE), (dry, DRY)].map(|(on, x)| if on { x } else { "" });
        format!("{before}{}{behind}", self.id)
    }

    /// It can hang at home until it is dry.
    pub fn hangs(&self) -> bool {
        self.dries.is_some()
    }
}

/// A bunch on its peg, and since when it hangs there.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Hung {
    pub thing: Thing,
    since: Moment,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, default)]
pub struct Herbs {
    /// The plants whose names he has learnt.
    known: BTreeSet<String>,
    /// When he has picked something last, by the place where it grows.
    picked: BTreeMap<String, Moment>,
    /// What hangs at home, by the number of the peg.
    pub hung: BTreeMap<usize, Hung>,
}

impl Herbs {
    pub(super) fn is_sound(&self) -> bool {
        let known = |id: &String| Plant::all().iter().any(|it| it.id == *id);
        self.known.iter().all(known)
            && self.picked.values().all(|it| it.is_sound())
            && (self.hung.iter()).all(|(peg, it)| {
                *peg < PEGS && it.since.is_sound() && Plant::of(&it.thing).is_some()
            })
    }
}

/// Puts a bunch among the others. Heaps of nearly the same become one.
fn gather(all: &mut Vec<Thing>, thing: Thing) {
    let near = |it: &&mut Thing| {
        it.kind == thing.kind && it.whose == thing.whose && (it.worn - thing.worn).abs() < ALIKE
    };
    match all.iter_mut().find(near) {
        Some(heap) => {
            let (old, new) = (heap.count as f32, thing.count as f32);
            heap.worn = (heap.worn * old + thing.worn * new) / (old + new);
            heap.count += thing.count;
        }
        None => all.push(thing),
    }
}

impl Parish {
    /// Whether he knows it by name.
    pub fn knows_plant(&self, plant: &Plant) -> bool {
        plant.looks.is_none() || self.herbs.known.contains(&plant.id)
    }

    /// Its name, or what he sees.
    pub fn calls<'a>(&self, plant: &'a Plant) -> &'a str {
        let looks = plant.looks.as_deref();
        looks
            .filter(|_| !self.knows_plant(plant))
            .unwrap_or(&plant.name)
    }

    /// What he still does wrong with herbs, from one down to nothing. The first
    /// levels help most.
    fn clumsy(&self) -> f32 {
        (1. - self.man.skills.grown(Skill::Herbs)).powi(3)
    }

    /// Whether there is something to pick in this place.
    pub fn grows(&self, plant: &Plant, place: &str) -> bool {
        let last = self.herbs.picked.get(place);
        last.is_none_or(|then| self.now.since(*then) > plant.again * DAY)
    }

    /// He has it in his hand, and it goes into his pack.
    pub fn picks(&mut self, plant: &Plant, place: &str) {
        let kind = plant.kind(self.knows_plant(plant), false);
        self.herbs.picked.insert(place.into(), self.now);
        let bunch = Thing {
            worn: COARSE * self.clumsy(),
            ..Thing::new(&kind)
        };
        gather(&mut self.man.pack, bunch);
        self.practise(Skill::Herbs, PICKS);
    }

    /// Somebody has told him what it is called. From then on he calls all that
    /// he has of it by that name.
    pub fn learns_name(&mut self, plant: &Plant) {
        if self.knows_plant(plant) {
            return;
        }
        self.herbs.known.insert(plant.id.clone());
        for dry in [false, true] {
            let [old, new] = [false, true].map(|known| plant.kind(known, dry));
            let chests = self.chests.values_mut().flat_map(|it| &mut it.things);
            (self.man.pack.iter_mut().chain(chests))
                .chain(self.lying.iter_mut().map(|it| &mut it.thing))
                .chain(self.herbs.hung.values_mut().map(|it| &mut it.thing))
                .filter(|it| it.kind == old)
                .for_each(|it| it.kind.clone_from(&new));
        }
        self.practise(Skill::Herbs, LEARNS);
    }

    /// A plant in his pack that he does not know and that this man does, with
    /// what he says of it.
    pub fn would_learn(&self, who: &str) -> Option<(&'static Plant, &'static str)> {
        let strange = |thing: &Thing| {
            let (plant, _) = Plant::of(thing).filter(|(it, _)| !self.knows_plant(it))?;
            Some((plant, plant.told.get(who)?.as_str()))
        };
        self.man.pack.iter().find_map(strange)
    }

    /// Where in his pack a fresh bunch is that could hang at home.
    pub fn to_dry(&self) -> Option<usize> {
        let green = |it: &Thing| Plant::of(it).is_some_and(|(it, dry)| !dry && it.hangs());
        self.man
            .pack
            .iter()
            .position(|it| green(it) && it.worn < 1.)
    }

    /// He hangs one bunch out of his pack on this peg.
    pub fn hangs_up(&mut self, peg: usize) {
        let bunch = self.to_dry().filter(|_| peg < PEGS);
        if !self.herbs.hung.contains_key(&peg)
            && let Some(thing) = bunch.and_then(|at| self.man.unpack(at))
        {
            let since = self.now;
            self.herbs.hung.insert(peg, Hung { thing, since });
        }
    }

    /// The bunch on this peg goes into his pack. One that is not dry yet has
    /// only wilted.
    pub fn takes_down(&mut self, peg: usize) {
        if let Some(Hung { mut thing, since }) = self.herbs.hung.remove(&peg) {
            if let Some((plant, false)) = Plant::of(&thing) {
                wilt(&mut thing, plant, self.now.since(since));
            }
            gather(&mut self.man.pack, thing);
        }
    }

    /// How far a bunch at home has dried, up to one.
    pub fn dried(&self, peg: usize) -> Option<f32> {
        let it = self.herbs.hung.get(&peg)?;
        let (plant, dry) = Plant::of(&it.thing)?;
        let share = self.now.since(it.since) / (plant.dries? * DAY);
        Some(if dry {
            1.
        } else {
            share.clamp(0., 0.99) as f32
        })
    }

    /// So many seconds have gone by. What is fresh wilts, and what hangs at
    /// home becomes dry.
    pub(super) fn wither(&mut self, seconds: f64) {
        // A close pouch keeps the air off the herbs he carries. Two do no better.
        let pouch = self
            .man
            .pack
            .iter()
            .filter(|t| t.kind == "leather-pouch")
            .map(|t| 1. - t.worn)
            .fold(0., f32::max);
        for thing in &mut self.man.pack {
            if let Some((plant, false)) = Plant::of(thing) {
                wilt(thing, plant, seconds * (1. - 0.5 * f64::from(pouch)));
            }
        }
        let chests = self.chests.values_mut().flat_map(|it| &mut it.things);
        for thing in chests.chain(self.lying.iter_mut().map(|it| &mut it.thing)) {
            if let Some((plant, false)) = Plant::of(thing) {
                wilt(thing, plant, seconds);
            }
        }
        for peg in 0..PEGS {
            let ready = |it: &Hung| {
                let (plant, dry) = Plant::of(&it.thing)?;
                (!dry && self.now.since(it.since) >= plant.dries? * DAY).then_some(plant)
            };
            let Some(plant) = self.herbs.hung.get(&peg).and_then(ready) else {
                continue;
            };
            let (kind, wastes) = (
                plant.kind(self.knows_plant(plant), true),
                WASTES * self.clumsy(),
            );
            if let Some(it) = self.herbs.hung.get_mut(&peg) {
                it.thing.kind = kind;
                it.thing.worn = (it.thing.worn + wastes).min(1.);
            }
            self.practise(Skill::Herbs, DRIES);
        }
    }
}

fn wilt(thing: &mut Thing, plant: &Plant, seconds: f64) {
    let wilts = (seconds / (plant.wilts * DAY)) as f32;
    thing.worn = (thing.worn + wilts).min(1.);
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Kinds, PEOPLE, Sort, folk::tests::parish};

    fn plant(id: &str) -> &'static Plant {
        Plant::all().iter().find(|it| it.id == id).unwrap()
    }

    /// Ten in the morning. He is awake and has nothing on him.
    fn morning() -> Parish {
        let mut it = parish(10., &[]);
        it.man.pack.clear();
        (it.man.body.hunger, it.man.body.tired) = (0., 0.);
        it
    }

    fn packed(it: &Parish) -> Vec<(&str, u32)> {
        let pack = it.man.pack.iter();
        pack.map(|t| (t.kind.as_str(), t.count)).collect()
    }

    #[test]
    fn every_plant_is_a_thing_and_whoever_knows_it_is_somebody() {
        let kinds = Kinds::read().unwrap();
        for it in Plant::all() {
            for known in [true, false] {
                for dry in [false, true] {
                    let can = (known || it.looks.is_some()) && (!dry || it.hangs());
                    let kind = kinds.get(&it.kind(known, dry));
                    assert_eq!(kind.is_some(), can, "{} {known} {dry}", it.id);
                    if let Some(kind) = kind {
                        assert_eq!(kind.sort, Sort::Herb);
                        let own = Plant::of(&Thing::new(&kind.id)).unwrap();
                        assert_eq!((own.0.id.as_str(), own.1), (it.id.as_str(), dry));
                    }
                }
            }
            assert_eq!(it.looks.is_some(), !it.told.is_empty(), "{}", it.id);
            for (who, line) in &it.told {
                assert!(PEOPLE.contains_key(who), "{who}");
                assert!(line.starts_with(&format!("That is {}.", it.name)), "{line}");
                assert!(line.ends_with('.') && line.len() < 90, "{line}");
            }
            assert!(it.places.is_empty() != it.on.is_empty() && !it.models.is_empty());
            assert!(it.on.values().all(|ends| ends.len() >= it.each));
            assert!(it.wilts > 0. && it.again > 0. && it.dries.is_none_or(|days| days > 0.));
        }
        assert!(Plant::of(&Thing::new("loaf")).is_none());
    }

    #[test]
    fn he_picks_a_plant_once_and_it_grows_again_in_its_own_time() {
        let mut it = morning();
        let [yarrow, waybread] = ["yarrow", "waybread"].map(plant);
        assert!(it.grows(yarrow, "bank") && it.grows(waybread, "lane"));
        it.picks(yarrow, "bank");
        it.picks(waybread, "lane");
        assert_eq!(
            packed(&it),
            [("strange-yarrow", 1), ("strange-waybread", 1)]
        );
        assert!(!it.grows(yarrow, "bank") && it.grows(yarrow, "verge"));
        // The leaves come again within some weeks, the flowers next year.
        for (days, there) in [(20., [false; 2]), (2., [false, true]), (249., [true; 2])] {
            it.now = it.now.after(days * DAY);
            let grows = [it.grows(yarrow, "bank"), it.grows(waybread, "lane")];
            assert_eq!(grows, there);
        }
    }

    #[test]
    fn he_has_no_name_for_it_until_somebody_tells_him() {
        let mut it = morning();
        let [yarrow, sloes] = ["yarrow", "sloes"].map(plant);
        assert_eq!(it.calls(yarrow), "plant with flat white heads");
        assert_eq!((it.calls(sloes), it.knows_plant(sloes)), ("sloes", true));
        assert!(it.would_learn("alan").is_none());
        it.picks(yarrow, "bank");
        it.hangs_up(0);
        it.picks(yarrow, "verge");
        it.picks(sloes, "bush");
        // The smith does not know it.
        assert!(it.would_learn("nicholas").is_none());
        let (what, line) = it.would_learn("alan").unwrap();
        assert!(what.id == "yarrow" && line.contains("yarrow"));
        it.learns_name(what);
        assert_eq!(it.calls(yarrow), "yarrow");
        assert_eq!(packed(&it), [("yarrow", 1), ("sloes", 1)]);
        assert_eq!(it.herbs.hung[&0].thing.kind, "yarrow");
        assert!(it.would_learn("alan").is_none());
        it.picks(yarrow, "lane");
        assert_eq!(packed(&it), [("yarrow", 2), ("sloes", 1)]);
        // He has it only once from it.
        let way = it.man.skills.way(Skill::Herbs);
        it.learns_name(what);
        assert_eq!(it.man.skills.way(Skill::Herbs), way);
    }

    #[test]
    fn a_bunch_wilts_in_the_pack_and_dries_under_the_roof() {
        let mut it = morning();
        let yarrow = plant("yarrow");
        it.picks(yarrow, "bank");
        it.picks(yarrow, "verge");
        assert_eq!(it.dried(0), None);
        it.hangs_up(0);
        assert_eq!([0, 1].map(|peg| it.dried(peg)), [Some(0.), None]);
        let fresh = it.man.pack[0].worn;
        for _ in 0..50 {
            it.pass(0.02 * DAY, false);
        }
        let share = it.dried(0).unwrap();
        assert!((share - 0.2).abs() < 1e-3, "{share}");
        let wilted = it.man.pack[0].worn;
        assert!((wilted - fresh - 1. / 3.).abs() < 1e-3, "{wilted}");
        assert_eq!(it.herbs.hung[&0].thing.worn, fresh);
        it.pass(4.1 * DAY, false);
        assert_eq!((it.dried(0), it.man.pack[0].worn), (Some(1.), 1.));
        // Nobody hangs up what has withered.
        assert_eq!(it.to_dry(), None);
        it.hangs_up(1);
        assert_eq!(it.dried(1), None);
        it.takes_down(0);
        assert!(it.dried(0).is_none() && it.herbs.hung.is_empty());
        assert_eq!(
            packed(&it),
            [("strange-yarrow", 1), ("strange-yarrow-dry", 1)]
        );
        // Dry ones keep.
        let dry = it.man.pack[1].worn;
        it.pass(30. * DAY, false);
        assert_eq!(it.man.pack[1].worn, dry);
    }

    #[test]
    fn whoever_takes_it_down_too_early_has_a_limp_bunch() {
        let mut it = morning();
        it.picks(plant("mugwort"), "wall");
        it.hangs_up(4);
        it.pass(DAY, false);
        it.takes_down(4);
        assert_eq!(packed(&it), [("strange-mugwort", 1)]);
        let worn = it.man.pack[0].worn;
        assert!((worn - COARSE - 1. / 3.).abs() < 1e-3, "{worn}");
    }

    #[test]
    fn skill_makes_better_bunches_and_wastes_less() {
        let dry = |hours: f32| {
            let mut it = morning();
            it.practise(Skill::Herbs, hours);
            it.picks(plant("yarrow"), "bank");
            let fresh = it.man.pack[0].worn;
            it.hangs_up(0);
            it.pass(6. * DAY, false);
            [fresh, it.herbs.hung[&0].thing.worn]
        };
        let [first, some, master] = [0., 30., 500.].map(dry);
        assert!((first[0] - COARSE).abs() < 1e-5 && (0.75..0.85).contains(&first[1]));
        assert!(
            some[0] < 0.6 * first[0] && some[1] < 0.6 * first[1],
            "{some:?}"
        );
        assert_eq!(master, [0.; 2]);
    }

    #[test]
    fn what_hangs_at_home_is_saved_and_older_villages_still_open() {
        let kinds = Kinds::read().unwrap();
        let mut it = morning();
        it.picks(plant("waybread"), "lane");
        it.hangs_up(3);
        it.learns_name(plant("yarrow"));
        it.check(&kinds).unwrap();
        let mut text = serde_json::to_value(&it).unwrap();
        assert_eq!(
            serde_json::from_value::<Parish>(text.clone())
                .unwrap()
                .herbs,
            it.herbs
        );
        text.as_object_mut().unwrap().remove("herbs");
        let old: Parish = serde_json::from_value(text).unwrap();
        assert_eq!(old.herbs, Herbs::default());
        it.herbs.hung.get_mut(&3).unwrap().thing.kind = "loaf".into();
        assert!(it.check(&kinds).is_err());
    }
}
