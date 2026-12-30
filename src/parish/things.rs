//! What can be owned. The kinds are data in `assets/life/things`. A thing is
//! one of a kind, or several alike, with its wear and its owner.
use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// Each system keeps its kinds in a file of its own.
const FILES: [(&str, &str); 9] = [
    (
        "clothes",
        include_str!("../../assets/life/things/clothes.json"),
    ),
    (
        "armour",
        include_str!("../../assets/life/things/armour.json"),
    ),
    (
        "swords",
        include_str!("../../assets/life/things/swords.json"),
    ),
    ("fire", include_str!("../../assets/life/things/fire.json")),
    ("food", include_str!("../../assets/life/things/food.json")),
    ("goods", include_str!("../../assets/life/things/goods.json")),
    ("wood", include_str!("../../assets/life/things/wood.json")),
    (
        "horses",
        include_str!("../../assets/life/things/horses.json"),
    ),
    ("herbs", include_str!("../../assets/life/things/herbs.json")),
];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Sort {
    Clothes,
    Armour,
    Sword,
    Scabbard,
    Fire,
    Food,
    Drink,
    Tool,
    Goods,
    /// It is burnt, and nobody sells it again.
    Wood,
    Horse,
    Herb,
}

/// Where something is worn, from the skin outwards. One thing in each place.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Slot {
    Braies,
    Hose,
    Shirt,
    Boots,
    Aketon,
    Mail,
    Plates,
    Cote,
    Girdle,
    Hood,
    Helmet,
    Gauntlets,
}

/// Something to eat or drink: how many bites or draughts one piece has, and
/// what share of a full meal all of them are.
#[derive(Clone, Copy, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Meal {
    pub bites: u32,
    pub fill: f32,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Kind {
    pub id: String,
    pub name: String,
    pub sort: Sort,
    /// Farthings for a poor one and for a good one.
    pub price: [u32; 2],
    /// Where the price and the thing itself come from.
    pub basis: String,
    pub kilograms: f32,
    pub slot: Option<Slot>,
    /// The fitted items that show it on a man. For everything else the object
    /// of the same name as the kind does (assets/life/objects.json).
    #[serde(default)]
    pub shown: Vec<String>,
    /// The items that show it instead where a girdle goes round his shirt and
    /// nothing lies over it. The shirt is gathered there.
    #[serde(default)]
    pub belted: Vec<String>,
    /// The object that stands for it where it lies about, if it has none of
    /// its own.
    pub lies: Option<String>,
    pub meal: Option<Meal>,
    /// Hours that it burns, and what kind of thing is left then.
    pub burns: Option<f64>,
    pub leaves: Option<String>,
}

/// Every kind by its name in the files.
pub struct Kinds(BTreeMap<String, Kind>);

/// One thing, or several alike.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Thing {
    pub kind: String,
    pub count: u32,
    /// From nothing to one. For food it is what has been eaten of it, and for
    /// a torch what has burned.
    #[serde(default)]
    pub worn: f32,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub lit: bool,
    /// Whose it is, unless it is his.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub whose: Option<String>,
}

impl Thing {
    pub fn new(kind: &str) -> Self {
        Self {
            kind: kind.into(),
            count: 1,
            worn: 0.,
            lit: false,
            whose: None,
        }
    }

    /// Both could lie on one heap.
    pub fn alike(&self, other: &Self) -> bool {
        self.kind == other.kind
            && self.worn == other.worn
            && self.lit == other.lit
            && self.whose == other.whose
    }

    /// If it is alight, so many seconds of it burn away. Returns whether that
    /// was the end of it.
    pub fn burn(&mut self, seconds: f64, kinds: &Kinds) -> bool {
        let Some(kind) = kinds.of(self).filter(|_| self.lit) else {
            return false;
        };
        let all = 3600. * kind.burns.unwrap_or(1.);
        self.worn = (self.worn + (seconds / all) as f32).min(1.);
        if self.worn < 1. {
            return false;
        }
        self.lit = false;
        if let Some(rest) = &kind.leaves {
            (self.kind, self.worn) = (rest.clone(), 0.);
        }
        true
    }
}

/// Put something among these, on the heap of its like if there is one.
pub fn heap(all: &mut Vec<Thing>, thing: Thing) {
    if thing.count == 0 {
        return;
    }
    match all.iter_mut().find(|t| t.alike(&thing)) {
        Some(heap) => heap.count += thing.count,
        None => all.push(thing),
    }
}

/// Take one thing from a heap.
pub fn one_of(all: &mut Vec<Thing>, at: usize) -> Option<Thing> {
    let heap = all.get_mut(at)?;
    if heap.count == 1 {
        return Some(all.remove(at));
    }
    heap.count -= 1;
    Some(Thing {
        count: 1,
        ..heap.clone()
    })
}

impl Kind {
    /// A stick that burns at one end, or what is left of it.
    pub fn is_torch(&self) -> bool {
        matches!(&*self.id, "torch" | "stump")
    }

    /// Kilograms of this heap. What has been eaten weighs nothing.
    pub fn weight(&self, thing: &Thing) -> f32 {
        let left = if self.meal.is_some() {
            1. - thing.worn
        } else {
            1.
        };
        self.kilograms * left * thing.count as f32
    }
}

impl Kinds {
    pub fn read() -> Result<Self> {
        let mut all = BTreeMap::new();
        for (name, text) in FILES {
            let kinds: Vec<Kind> =
                serde_json::from_str(text).with_context(|| format!("things/{name}.json"))?;
            for kind in kinds {
                ensure!(
                    kind.price[0] <= kind.price[1]
                        && kind.kilograms > 0.
                        && !kind.basis.is_empty()
                        && kind.slot.is_some() == matches!(kind.sort, Sort::Clothes | Sort::Armour)
                        && kind.meal.is_some() == matches!(kind.sort, Sort::Food | Sort::Drink)
                        && kind.meal.is_none_or(|m| m.bites > 0 && m.fill > 0.)
                        && kind.burns.is_some() == (kind.sort == Sort::Fire)
                        && kind.burns.is_none_or(|hours| hours > 0.),
                    "{} in things/{name}.json does not add up",
                    kind.id
                );
                let id = kind.id.clone();
                ensure!(all.insert(id.clone(), kind).is_none(), "two kinds of {id}");
            }
        }
        let mut leaves = all.values().filter_map(|kind| kind.leaves.as_ref());
        ensure!(
            leaves.all(|id| all.contains_key(id)),
            "nobody knows what is left"
        );
        Ok(Self(all))
    }

    pub fn get(&self, id: &str) -> Option<&Kind> {
        self.0.get(id)
    }

    pub fn of(&self, thing: &Thing) -> Option<&Kind> {
        self.get(&thing.kind)
    }

    pub fn iter(&self) -> impl Iterator<Item = &Kind> {
        self.0.values()
    }

    /// What a man has on whose fitted items are these.
    pub fn worn_as<'a>(&'a self, items: &'a [String]) -> impl Iterator<Item = &'a Kind> {
        self.iter().filter(|kind| {
            // Shoes borrow the boot models. The pair he begins in is still boots.
            kind.slot.is_some()
                && kind.id != "shoes"
                && !kind.shown.is_empty()
                && kind.shown.iter().all(|item| items.contains(item))
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kinds_have_a_basis_and_the_prices_of_the_work_page() {
        let kinds = Kinds::read().unwrap();
        let work = include_str!("../../assets/story/work.json");
        let work: serde_json::Value = serde_json::from_str(work).unwrap();
        let mut checked = 0;
        for list in ["goods", "swords"] {
            for goods in work[list].as_array().unwrap() {
                let Some(kind) = kinds.get(goods["id"].as_str().unwrap()) else {
                    continue;
                };
                let price = [0, 1].map(|i| goods["price_farthings"][i].as_u64().unwrap());
                assert_eq!(kind.price.map(u64::from), price, "{}", kind.id);
                checked += 1;
            }
        }
        assert!(checked >= 4);
        for kind in kinds.iter() {
            assert!(!kind.name.is_empty() && kind.name.chars().count() < 34);
        }
    }

    #[test]
    fn a_torch_burns_down_to_a_stump_and_only_while_it_is_alight() {
        let kinds = Kinds::read().unwrap();
        let hour = 3600. * kinds.get("torch").unwrap().burns.unwrap();
        let mut torch = Thing::new("torch");
        assert!(!torch.burn(9. * hour, &kinds) && torch == Thing::new("torch"));
        torch.lit = true;
        // Many short pictures and a wait in the dark use up the same.
        for _ in 0..3000 {
            assert!(!torch.burn(hour / 6000., &kinds));
        }
        assert!((torch.worn - 0.5).abs() < 1e-3 && torch.lit);
        assert!(!torch.alike(&Thing::new("torch")));
        let mut other = torch.clone();
        assert!(torch.burn(0.51 * hour, &kinds) && other.burn(8. * hour, &kinds));
        assert_eq!(torch, Thing::new("stump"));
        assert_eq!(other, torch);
        assert!(!torch.burn(hour, &kinds));
    }

    #[test]
    fn a_man_wears_what_his_fitted_items_show() {
        let kinds = Kinds::read().unwrap();
        let items = [
            "short-linen",
            "wool-hose-right",
            "wool-hose-left",
            "linen-shirt",
            "laced-boot-right",
        ]
        .map(str::to_owned);
        let worn: Vec<_> = kinds.worn_as(&items).map(|k| k.id.as_str()).collect();
        // One boot is no pair.
        assert_eq!(worn, ["braies", "linen-shirt", "wool-hose"]);
    }
}
