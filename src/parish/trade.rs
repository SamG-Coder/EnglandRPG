//! What people have at home, what they sell and buy, and at which price.
//! Nothing is made out of nothing: what somebody sells leaves his chest, what
//! he earns goes into it, and what comes back comes on a day and is paid for
//! (`assets/life/stock.json`).
use super::{
    Act, At, Kind, Kinds, Moment, Parish, Rounds, Sort, Thing,
    money::Purse,
    things::{heap, one_of},
};
use serde::{Deserialize, Serialize};
use std::sync::LazyLock;

/// With this wear a thing is a poor one of its kind, and a new one is a good
/// one. The two prices of a kind belong to these two.
const POOR: f32 = 0.6;
/// What is left of the lower price when a thing is good for nothing but what
/// it is made of.
const WRECK: f32 = 0.25;
/// What somebody asks of one who has worked for him lately.
const FRIEND: f32 = 0.875;
/// The hours at which something is brought and at which a day's mending is
/// done.
const BROUGHT: f64 = 9.;
const MENDED: f64 = 17.;
/// Steps in which the hours of work are counted, and the time that it takes
/// somebody to come back to it, in seconds.
const STEP: f64 = 300.;
const WALK: f64 = 800.;

/// What somebody has at home and would part with.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, default)]
pub struct Chest {
    pub purse: Purse,
    pub things: Vec<Thing>,
}

fn one() -> u32 {
    1
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Ware {
    kind: String,
    #[serde(default = "one")]
    count: u32,
    #[serde(default)]
    worn: f32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "lowercase")]
enum Weekday {
    Monday,
    Tuesday,
    Wednesday,
    Thursday,
    Friday,
    Saturday,
    Sunday,
}

/// Something that comes back. He never has more than so many of them, and
/// what one costs him leaves the parish.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Supply {
    kind: String,
    on: Weekday,
    up_to: u32,
    costs: u32,
    basis: String,
}

/// Somebody with a chest.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct House {
    pub who: String,
    coins: u32,
    #[serde(default)]
    has: Vec<Ware>,
    /// The sorts of things that he takes for money.
    #[serde(default)]
    buys: Vec<Sort>,
    /// The sorts of things that he repairs for others.
    #[serde(default)]
    repairs: Vec<Sort>,
    /// Kinds that he brings into order before he sells them again.
    #[serde(default)]
    mends: Vec<String>,
    /// The work in the story for which he takes somebody on.
    pub work: Option<String>,
    #[serde(default)]
    comes: Vec<Supply>,
    basis: String,
}

/// Something that lies about on the first morning.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Found {
    kind: String,
    whose: Option<String>,
    at: [f32; 3],
    degrees: f32,
    basis: String,
}

/// Weeks in which a thing has other prices than in the rest of the year.
/// They lie within those of its kind.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Season {
    kinds: Vec<String>,
    /// Month and day.
    from: [i64; 2],
    to: [i64; 2],
    price: [u32; 2],
    why: String,
    basis: String,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Market {
    #[serde(rename = "about")]
    _about: String,
    houses: Vec<House>,
    lying: Vec<Found>,
    seasons: Vec<Season>,
}

static MARKET: LazyLock<Market> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/stock.json");
    serde_json::from_str(text).expect("assets/life/stock.json")
});

/// Everybody who sells, buys or repairs something.
pub fn traders() -> impl Iterator<Item = &'static House> {
    MARKET.houses.iter().filter(|house| {
        !(house.has.is_empty() && house.buys.is_empty() && house.repairs.is_empty())
    })
}

/// A sum that people say to each other: small ones in farthings, larger ones
/// in halfpence and then in pence.
fn round(price: f32) -> u32 {
    let step = match price {
        ..8. => 1.,
        ..48. => 2.,
        _ => 4.,
    };
    ((price / step).round() * step) as u32
}

/// What a thing is worth with so much wear.
fn worth(price: [u32; 2], worn: f32) -> u32 {
    let [low, high] = price.map(|p| p as f32);
    round(if worn <= POOR {
        high + (low - high) * worn / POOR
    } else {
        low * (1. - (1. - WRECK) * (worn - POOR) / (1. - POOR))
    })
}

fn season(kind: &Kind, now: Moment) -> Option<&'static Season> {
    let date = now.date();
    let day = [date.month as i64, date.day];
    MARKET.seasons.iter().find(|it| {
        let within = if it.from <= it.to {
            it.from <= day && day <= it.to
        } else {
            it.from <= day || day <= it.to
        };
        within && it.kinds.contains(&kind.id)
    })
}

/// Why two people do not come together.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum No {
    /// Whoever has to pay has only this much.
    Money(u32),
    /// He does not deal in such things.
    Strange,
    /// He knows whose it is.
    Theirs,
    /// Somebody has eaten of it.
    Bitten,
    /// Nothing is wrong with it.
    Whole,
}

/// One thing, or a heap, that could change hands.
#[derive(Clone, Copy, Debug)]
pub struct Line<'a, T> {
    pub at: T,
    pub thing: &'a Thing,
    pub kind: &'a Kind,
    /// What one of them costs, and why it does not change hands, if so.
    pub price: Option<u32>,
    pub no: Option<No>,
    /// What makes the price another one than usual.
    pub why: Option<Why<'a>>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Why<'a> {
    /// It has just come from the other one and goes back for the same money.
    Back,
    /// He has worked for him.
    Friend,
    /// Whoever buys it has to sell it again.
    Again,
    Season(&'a str),
}

/// He stands before somebody who trades. What has changed hands since he came
/// can go back for the same money.
#[derive(Debug)]
pub struct Visit {
    pub house: &'static House,
    /// One thing each, its price, and whether it came to him.
    deals: Vec<(Thing, u32, bool)>,
}

impl Visit {
    pub fn new(house: &'static House) -> Self {
        Self {
            house,
            deals: vec![],
        }
    }

    /// For how much this one has changed hands in the other direction.
    fn deal(&self, thing: &Thing, came: bool) -> Option<usize> {
        let same = |(it, _, his): &(Thing, u32, bool)| it.alike(thing) && *his == came;
        self.deals.iter().rposition(same)
    }

    fn chest<'a>(&self, parish: &'a Parish) -> Option<&'a Chest> {
        parish.chests.get(&self.house.who)
    }

    /// What there is to buy.
    pub fn wares<'a>(&self, parish: &'a Parish, kinds: &'a Kinds) -> Vec<Line<'a, usize>> {
        let things = self.chest(parish).into_iter().flat_map(|c| &c.things);
        let purse = parish.man.purse.sum();
        let friend = parish.worked_for(&self.house.who);
        let line = |(at, thing): (usize, &'a Thing)| {
            let kind = kinds.of(thing)?;
            let season = season(kind, parish.now);
            let range = season.map_or(kind.price, |it| it.price);
            let full = worth(range, thing.worn);
            let less = round(full as f32 * FRIEND).max(range[0].min(full));
            let back = self.deal(thing, false).map(|i| self.deals[i].1);
            let asks = if friend { less } else { full };
            let price = back.unwrap_or(asks).max(1);
            Some(Line {
                at,
                thing,
                kind,
                price: Some(price),
                no: (purse < price).then_some(No::Money(purse)),
                why: if back.is_some() {
                    Some(Why::Back)
                } else if asks < full {
                    Some(Why::Friend)
                } else {
                    season.map(|it| Why::Season(&it.why))
                },
            })
        };
        things.enumerate().filter_map(line).collect()
    }

    /// What he could offer, and what he would get for it. Nobody gives more
    /// than the price of a poor one, because he has to sell it again. What he
    /// has on or has lit is not for sale.
    pub fn offers<'a>(&self, parish: &'a Parish, kinds: &'a Kinds) -> Vec<Line<'a, At>> {
        let purse = self.chest(parish).map_or(0, |chest| chest.purse.sum());
        let line = |(at, thing): (At, &'a Thing)| {
            let kind = kinds.of(thing)?;
            let season = season(kind, parish.now);
            let range = season.map_or(kind.price, |it| it.price);
            let back = self.deal(thing, true).map(|i| self.deals[i].1);
            let full = worth(range, thing.worn);
            let gives = full.min(range[0]);
            let deals = self.house.buys.contains(&kind.sort);
            let price = back.or(Some(gives).filter(|gives| deals && *gives > 0));
            let no = if thing.whose.is_some() {
                Some(No::Theirs)
            } else if kind.meal.is_some() && thing.worn > 0. {
                Some(No::Bitten)
            } else {
                match price {
                    None => Some(No::Strange),
                    Some(price) => (purse < price).then_some(No::Money(purse)),
                }
            };
            let price = price.filter(|_| matches!(no, None | Some(No::Money(_))));
            let why = if back.is_some() {
                Some(Why::Back)
            } else if let Some(season) = season {
                Some(Why::Season(&season.why))
            } else {
                (gives < full).then_some(Why::Again)
            };
            Some(Line {
                at,
                thing,
                kind,
                price,
                no,
                why: why.filter(|_| price.is_some()),
            })
        };
        (parish.man.things())
            .filter(|(at, _)| !matches!(at, At::Worn(_) | At::Torch))
            .filter_map(line)
            .collect()
    }

    /// What he could have repaired. It costs as much as the thing is worth
    /// more afterwards.
    pub fn repairs<'a>(&self, parish: &'a Parish, kinds: &'a Kinds) -> Vec<Line<'a, At>> {
        let purse = parish.man.purse.sum();
        let line = |(at, thing): (At, &'a Thing)| {
            let kind = kinds.of(thing)?;
            if !self.house.repairs.contains(&kind.sort) {
                return None;
            }
            let price = worth(kind.price, 0.) - worth(kind.price, thing.worn);
            let no = if price == 0 {
                Some(No::Whole)
            } else {
                (purse < price).then_some(No::Money(purse))
            };
            Some(Line {
                at,
                thing,
                kind,
                price: Some(price).filter(|price| *price > 0),
                no,
                why: None,
            })
        };
        parish.man.things().filter_map(line).collect()
    }

    /// He pays for one of the things and gets it. False if it cannot be.
    pub fn buy(&mut self, parish: &mut Parish, kinds: &Kinds, i: usize) -> bool {
        let line = self.wares(parish, kinds).get(i).copied();
        let line = line.filter(|line| line.no.is_none());
        let Some((at, Some(price))) = line.map(|line| (line.at, line.price)) else {
            return false;
        };
        let Some(chest) = parish.chests.get_mut(&self.house.who) else {
            return false;
        };
        let man = &mut parish.man;
        if !man.purse.pay(price) {
            return false;
        }
        chest.purse.add(Purse::of(price));
        if let Some(thing) = one_of(&mut chest.things, at) {
            self.note(&thing, price, true);
            man.carry(thing);
        }
        true
    }

    /// He gives one of his own things away and is paid for it.
    pub fn sell(&mut self, parish: &mut Parish, kinds: &Kinds, i: usize) -> bool {
        let line = self.offers(parish, kinds).get(i).copied();
        let line = line.filter(|line| line.no.is_none());
        let Some((at, Some(price))) = line.map(|line| (line.at, line.price)) else {
            return false;
        };
        let Some(chest) = parish.chests.get_mut(&self.house.who) else {
            return false;
        };
        if !chest.purse.pay(price) {
            return false;
        }
        parish.man.purse.add(Purse::of(price));
        if let Some(thing) = parish.man.give(at) {
            self.note(&thing, price, false);
            heap(&mut chest.things, thing);
        }
        true
    }

    /// He pays for the work, and the thing is as good as new. Returns what it
    /// has cost, for it takes its time.
    pub fn repair(&mut self, parish: &mut Parish, kinds: &Kinds, i: usize) -> Option<u32> {
        let line = self.repairs(parish, kinds).get(i).copied()?;
        let (at, price) = (line.at, line.price.filter(|_| line.no.is_none())?);
        let chest = parish.chests.get_mut(&self.house.who)?;
        let man = &mut parish.man;
        if !man.purse.pay(price) {
            return None;
        }
        chest.purse.add(Purse::of(price));
        // One of a heap leaves it and may have its like elsewhere in the pack.
        if let At::Pack(i) = at {
            let mut one = man.unpack(i)?;
            one.worn = 0.;
            man.carry(one);
        } else if let Some(thing) = man.thing_mut(at) {
            thing.worn = 0.;
        }
        Some(price)
    }

    /// A thing that goes back takes its deal with it.
    fn note(&mut self, thing: &Thing, price: u32, came: bool) {
        match self.deal(thing, !came) {
            Some(i) => {
                self.deals.remove(i);
            }
            None => self.deals.push((thing.clone(), price, came)),
        }
    }
}

impl Parish {
    /// Everybody in the list has his chest. Whoever is new in it gets his as
    /// it was on the first morning.
    pub(super) fn furnish(&mut self) {
        let first = self.chests.is_empty();
        for house in &MARKET.houses {
            let chest = || Chest {
                purse: Purse::of(house.coins),
                things: (house.has.iter())
                    .map(|ware| Thing {
                        count: ware.count,
                        worn: ware.worn,
                        ..Thing::new(&ware.kind)
                    })
                    .collect(),
            };
            (self.chests.entry(house.who.clone())).or_insert_with(chest);
        }
        for it in MARKET.lying.iter().filter(|_| first) {
            let thing = Thing {
                whose: it.whose.clone(),
                ..Thing::new(&it.kind)
            };
            self.lay(thing, it.at, it.degrees.to_radians());
        }
    }

    /// What has been brought to the houses and mended there since this
    /// moment. Returns what came and what was paid for it to somebody from
    /// outside.
    pub(super) fn supply(&mut self, since: Moment) -> (Vec<Thing>, u32) {
        let (mut came, mut paid) = (vec![], 0);
        let day = self.now.date();
        for back in (0..=self.now.day_number() - since.day_number()).rev() {
            let at = |hour| Moment::at(day, hour).after(-(back as f64) * super::DAY);
            let gone = |hour| since < at(hour) && at(hour) <= self.now;
            let brought = gone(BROUGHT);
            let mended = gone(MENDED) && at(MENDED).rest_day().is_none();
            if !brought && !mended {
                continue;
            }
            for house in &MARKET.houses {
                let Some(chest) = self.chests.get_mut(&house.who) else {
                    continue;
                };
                let broken = |t: &&mut Thing| t.worn > 0. && house.mends.contains(&t.kind);
                if let Some(thing) = chest.things.iter_mut().find(broken).filter(|_| mended) {
                    thing.worn = 0.;
                }
                for it in &house.comes {
                    let there = chest.things.iter().filter(|t| t.kind == it.kind);
                    let there: u32 = there.map(|t| t.count).sum();
                    let due = brought && at(BROUGHT).weekday() == it.on as usize;
                    for _ in there..if due { it.up_to } else { 0 } {
                        if chest.purse.pay(it.costs) {
                            paid += it.costs;
                            heap(&mut came, Thing::new(&it.kind));
                            heap(&mut chest.things, Thing::new(&it.kind));
                        }
                    }
                }
            }
        }
        (came, paid)
    }

    /// Whether somebody is awake and at his trade.
    pub fn trades(&self, who: &str) -> bool {
        (self.folk.get(who)).is_some_and(|it| it.does == Some(Act::Work))
    }

    /// Seconds until somebody has worked for so many, by daylight and in his
    /// own hours. Nothing if he cannot finish it today.
    pub fn finishes(&self, who: &str, work: f64) -> Option<f64> {
        static ROUNDS: LazyLock<Rounds> =
            LazyLock::new(|| Rounds::read().expect("the daily rounds"));
        if self.now.rest_day().is_some() {
            return None;
        }
        let round = ROUNDS.of_whom(who);
        let [rise, set] = self.now.daylight();
        let works = |then: Moment| {
            let at_work = round.is_none_or(|round| {
                let due = round.due(then);
                ROUNDS.places[due.place].does == Act::Work && due.since > WALK
            });
            at_work && (rise..set).contains(&then.hour())
        };
        let (mut gone, mut done) = (0., 0.);
        while done < work {
            let then = self.now.after(gone);
            if then.date() != self.now.date() {
                return None;
            }
            gone += STEP;
            if works(then) {
                done += STEP;
            }
        }
        Some(gone)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{DOUGH, Date, Job, REAPERS, Slot};
    use std::collections::BTreeMap;

    fn parish(day: i64, hour: f64) -> (Parish, Kinds) {
        let kinds = Kinds::read().unwrap();
        let mut it = Parish::begin(&kinds, &[]);
        it.man.pack.clear();
        it.man.sword = None;
        let (year, month) = (1368, 9);
        it.now = Moment::at(Date { year, month, day }, hour);
        (it, kinds)
    }

    fn smith() -> Visit {
        Visit::new(traders().find(|house| house.who == "nicholas").unwrap())
    }

    /// The row of this kind.
    fn row<T: Copy>(all: &[Line<T>], kind: &str) -> usize {
        let row = all.iter().position(|line| line.kind.id == kind);
        row.unwrap_or_else(|| panic!("no {kind}"))
    }

    #[test]
    fn the_prices_are_those_of_the_story() {
        let price = |low, high, worn| worth([low, high], worn);
        // The sword from Castile, the blade from Durham.
        assert_eq!([price(40, 56, 0.), price(40, 56, POOR)], [56, 40]);
        assert_eq!([price(20, 36, 0.), price(20, 36, POOR)], [36, 20]);
        for kind in Kinds::read().unwrap().iter() {
            let mut last = u32::MAX;
            for i in 0..=100 {
                let now = worth(kind.price, i as f32 / 100.);
                assert!(now <= last && now <= kind.price[1], "{} {i}", kind.id);
                assert!(i > 60 || now >= kind.price[0], "{} {i}", kind.id);
                last = now;
            }
            assert!(last <= kind.price[0].div_ceil(2), "{}", kind.id);
        }
    }

    #[test]
    fn everybody_in_the_stock_exists_and_deals_in_what_there_is() {
        let kinds = Kinds::read().unwrap();
        let people = include_str!("../../assets/story/residents.json");
        for house in &MARKET.houses {
            assert!(people.contains(&format!("\"id\": \"{}\"", house.who)));
            let has = house.has.iter().map(|ware| (&ware.kind, ware.worn));
            for (kind, worn) in has.chain(house.mends.iter().map(|kind| (kind, 0.))) {
                assert!(
                    kinds.get(kind).is_some() && (0.0..=1.).contains(&worn),
                    "{kind}"
                );
            }
            for it in &house.comes {
                let price = kinds.get(&it.kind).unwrap().price;
                assert!(it.costs <= price[0] && it.up_to > 0 && !it.basis.is_empty());
            }
            assert!(
                house
                    .work
                    .iter()
                    .all(|id| Job::of(id).unwrap().who == house.who)
            );
            assert!(house.basis.starts_with(['E', 'R', 'C']));
        }
        for it in &MARKET.lying {
            assert!(kinds.get(&it.kind).is_some() && it.basis.starts_with(['E', 'R', 'C']));
        }
        for it in &MARKET.seasons {
            for kind in &it.kinds {
                let [low, high] = kinds.get(kind).unwrap().price;
                assert!(low <= it.price[0] && it.price[0] <= it.price[1] && it.price[1] <= high);
            }
            assert!(it.basis.starts_with(['E', 'R', 'C']) && it.why.ends_with('.'));
        }
    }

    #[test]
    fn a_sword_goes_to_the_smith_and_comes_back_dearer() {
        let (mut it, kinds) = parish(5, 10.);
        let ware = Thing {
            worn: 0.6,
            ..Thing::new("castile")
        };
        it.man.sword = Some(ware.clone());
        let had = it.man.purse.sum();
        let mut visit = smith();
        let i = row(&visit.offers(&it, &kinds), "castile");
        assert!(visit.sell(&mut it, &kinds, i));
        assert_eq!((it.man.purse.sum(), &it.man.sword), (had + 40, &None));
        // While he still stands there it can go back for the same money.
        let wares = visit.wares(&it, &kinds);
        let i = row(&wares, "castile");
        assert_eq!((wares[i].price, wares[i].no), (Some(40), None));
        assert!(visit.buy(&mut it, &kinds, i));
        assert_eq!((it.man.purse.sum(), &it.man.pack), (had, &vec![ware]));
        let i = row(&visit.offers(&it, &kinds), "castile");
        assert!(visit.sell(&mut it, &kinds, i));

        // The next day it has a tight hilt and an edge.
        it.pass(super::super::DAY, false);
        let mut visit = smith();
        let wares = visit.wares(&it, &kinds);
        let i = row(&wares, "castile");
        assert_eq!((wares[i].thing.worn, wares[i].price), (0., Some(56)));
        assert_eq!(wares[row(&wares, "durham")].thing.worn, 0.6);
        assert!(wares[i].no.is_none() && visit.buy(&mut it, &kinds, i));
        assert_eq!(it.man.purse.sum(), had - 16);
    }

    #[test]
    fn he_can_be_refused_and_is_told_why() {
        let (mut it, kinds) = parish(5, 10.);
        let theirs = Thing {
            whose: Some("walter".into()),
            ..Thing::new("sickle")
        };
        for thing in [Thing::new("loaf"), theirs, Thing::new("hatchet")] {
            it.man.carry(thing);
        }
        it.man.worn.insert(Slot::Shirt, Thing::new("linen-shirt"));
        it.man.purse = Purse::of(3);
        let mut visit = smith();
        let no = |all: &[Line<At>], kind| {
            let line = &all[row(all, kind)];
            (line.price, line.no)
        };
        let offers = visit.offers(&it, &kinds);
        assert_eq!(offers.len(), 3);
        assert_eq!(no(&offers, "loaf"), (None, Some(No::Strange)));
        assert_eq!(no(&offers, "sickle"), (None, Some(No::Theirs)));
        assert_eq!(no(&offers, "hatchet"), (Some(24), None));
        assert!(!visit.sell(&mut it, &kinds, 0) && !visit.sell(&mut it, &kinds, 9));
        // Nobody can spend what he has not got.
        it.chests.get_mut("nicholas").unwrap().purse = Purse::of(23);
        let poor = (Some(24), Some(No::Money(23)));
        assert_eq!(no(&visit.offers(&it, &kinds), "hatchet"), poor);
        assert!(!visit.sell(&mut it, &kinds, 2));
        let before = it.clone();
        for (i, line) in visit.wares(&it, &kinds).iter().enumerate() {
            assert_eq!(line.no, Some(No::Money(3)));
            assert!(!smith().buy(&mut it.clone(), &kinds, i));
        }
        assert!(it == before);
    }

    #[test]
    fn work_and_the_season_change_a_price_and_say_so() {
        let (mut it, kinds) = parish(6, 7.);
        let price = |it: &Parish, kind| {
            let visit = smith();
            let wares = visit.wares(it, &kinds);
            let line = &wares[row(&wares, kind)];
            (line.price.unwrap(), line.why.is_some())
        };
        assert_eq!(
            [price(&it, "scabbard"), price(&it, "sickle")],
            [(24, false); 2]
        );
        it.earn(Job::of("smith").unwrap()).unwrap();
        assert_eq!(
            [price(&it, "scabbard"), price(&it, "sickle")],
            [(22, true); 2]
        );
        // It is not less than for a poor one.
        assert_eq!(
            [price(&it, "hatchet"), price(&it, "durham")],
            [(24, false), (20, false)]
        );
        for _ in 0..30 {
            it.pass(super::super::DAY, false);
        }
        assert_eq!(
            [price(&it, "scabbard"), price(&it, "sickle")],
            [(24, false), (20, true)]
        );
    }

    #[test]
    fn he_gives_no_more_than_for_a_poor_one_and_says_why() {
        let (mut it, kinds) = parish(6, 7.);
        for (worn, gives, why) in [(0., 16, Some(Why::Again)), (0.6, 16, None), (1., 4, None)] {
            it.man.pack = vec![Thing {
                worn,
                ..Thing::new("scabbard")
            }];
            let visit = smith();
            let line = visit.offers(&it, &kinds)[0];
            assert_eq!((line.price, line.why), (Some(gives), why));
        }
    }

    #[test]
    fn nobody_gets_rich_by_buying_and_selling_the_same_thing() {
        for friend in [false, true] {
            let (mut it, kinds) = parish(6, 7.);
            if friend {
                it.earn(Job::of("smith").unwrap()).unwrap();
            }
            let poor = |kind: &Kind| kind.meal.is_none() && kind.sort == Sort::Tool;
            let all: Vec<_> = kinds.iter().filter(|kind| poor(kind)).collect();
            for worn in [0., 0.2, 0.5, 0.8, 1.] {
                let thing = |kind: &&Kind| Thing {
                    worn,
                    ..Thing::new(&kind.id)
                };
                it.man.pack = all.iter().map(thing).collect();
                let chest = it.chests.get_mut("nicholas").unwrap();
                chest.things = it.man.pack.clone();
                chest.purse = Purse::of(960);
                for day in [0., 60.] {
                    let mut it = it.clone();
                    it.now = it.now.after(day * super::super::DAY);
                    let visit = smith();
                    let wares = visit.wares(&it, &kinds);
                    for offer in visit.offers(&it, &kinds) {
                        let ware = &wares[row(&wares, &offer.kind.id)];
                        assert!(offer.price <= ware.price, "{} {worn}", offer.kind.id);
                    }
                }
            }
        }
    }

    #[test]
    fn he_trades_at_his_place_and_works_in_his_own_hours() {
        let (mut it, _) = parish(6, 9.);
        assert!(!it.trades("nicholas"));
        for (does, trades) in [
            (Some(Act::Work), true),
            (Some(Act::Eat), false),
            (None, false),
        ] {
            let place = "smith-stand".into();
            let at = [4.5, 6.];
            let man = crate::parish::Person { at, place, does };
            it.folk.insert("nicholas".into(), man);
            assert_eq!(it.trades("nicholas"), trades);
        }
        // He eats at noon and needs a while to come back.
        let hours = |it: &Parish, work: f64| it.finishes("nicholas", 3600. * work);
        assert_eq!(hours(&it, 3.), Some(3. * 3600.));
        assert_eq!(hours(&it, 4.), Some(5.25 * 3600.));
        assert_eq!(hours(&it, 9.), None);
        it.now = it.now.next(20.);
        assert_eq!(hours(&it, 1.), None);
        // On the day after that nobody works.
        it.now = it.now.next(9.).next(9.);
        assert_eq!((hours(&it, 1.), it.now.rest_day().is_some()), (None, true));
        // Somebody without a round works as long as it is light.
        let (it, _) = parish(6, 9.);
        assert_eq!(it.finishes("robert", 4. * 3600.), Some(4. * 3600.));
        assert_eq!(it.finishes("robert", 10. * 3600.), None);
    }

    #[test]
    fn mending_costs_what_the_thing_is_worth_more_afterwards() {
        let (mut it, kinds) = parish(5, 10.);
        let blade = Thing {
            worn: 0.6,
            count: 2,
            ..Thing::new("durham")
        };
        it.man.pack = vec![Thing::new("durham"), blade];
        it.man.sword = Some(Thing::new("castile"));
        let mut visit = smith();
        let repairs = visit.repairs(&it, &kinds);
        let of = |i: usize| (repairs[i].price, repairs[i].no);
        assert_eq!([of(0), of(1)], [(None, Some(No::Whole)); 2]);
        assert_eq!(of(2), (Some(16), None));
        assert_eq!(visit.repair(&mut it, &kinds, 2), Some(16));
        assert_eq!((it.man.pack[0].count, it.man.pack[1].count), (2, 1));
        assert_eq!(it.man.purse.sum(), 20);
        assert_eq!(visit.repair(&mut it, &kinds, 0), None);
    }

    #[test]
    fn what_a_house_has_sold_comes_back_on_its_day_and_is_paid_for() {
        let (mut it, kinds) = parish(5, 10.);
        let mut visit = smith();
        let stones = |it: &Parish| {
            let chest = &it.chests["nicholas"];
            let stones = chest.things.iter().find(|t| t.kind == "whetstone");
            (stones.map_or(0, |t| t.count), chest.purse.sum())
        };
        for _ in 0..2 {
            let i = row(&visit.wares(&it, &kinds), "whetstone");
            assert!(visit.buy(&mut it, &kinds, i));
        }
        let coins = stones(&it).1;
        assert_eq!(stones(&it).0, 0);
        // Until Monday, hour by hour and all at once.
        it.pass(5.9 * super::super::DAY, true);
        assert_eq!(
            (it.now.day_name().as_str(), stones(&it).0),
            ("Monday the 11th of September", 0)
        );
        let mut slow = it.clone();
        for _ in 0..240 {
            slow.pass(60., false);
        }
        it.pass(4. * 3600., false);
        assert_eq!(stones(&it), (2, coins - 8));
        assert_eq!(stones(&slow), stones(&it));
        // He never has more of them, and without money none come.
        it.pass(7. * super::super::DAY, false);
        assert_eq!(stones(&it), (2, coins - 8));
        let chest = it.chests.get_mut("nicholas").unwrap();
        (chest.purse, chest.things) = (Purse::of(7), vec![]);
        it.pass(70. * super::super::DAY, false);
        assert_eq!(stones(&it), (1, 3));
    }

    /// Small whole numbers that look like chance and are the same every time.
    struct Dice(u64);

    impl Dice {
        fn below(&mut self, n: usize) -> usize {
            self.0 = self
                .0
                .wrapping_mul(0x5851_f42d_4c95_7f2d)
                .wrapping_add(0x1405_7b7e_f767_814f);
            ((self.0 >> 33) % n.max(1) as u64) as usize
        }
    }

    fn coins(it: &Parish) -> u32 {
        let chests = it.chests.values().map(|chest| chest.purse.sum());
        it.man.purse.sum() + chests.sum::<u32>()
    }

    fn count<'a>(things: impl Iterator<Item = &'a Thing>) -> BTreeMap<String, u32> {
        let mut all = BTreeMap::new();
        for thing in things {
            *all.entry(thing.kind.clone()).or_default() += thing.count;
        }
        all
    }

    #[test]
    fn in_a_hundred_days_no_coin_and_no_thing_appears_or_is_lost() {
        let kinds = Kinds::read().unwrap();
        let mut done = [0; 9];
        for seed in 1..=12 {
            let mut dice = Dice(seed);
            let items = ["short-linen", "linen-shirt", "wool-hose"].map(str::to_owned);
            let mut it = Parish::begin(&kinds, &items);
            it.man.sword = Some(Thing::new("castile"));
            for id in ["loaf", "cheese", "ale-cup", "grey-wool-hose"] {
                it.man.carry(Thing::new(id));
            }
            let houses: Vec<_> = traders().collect();
            let (mut sum, mut all) = (coins(&it), count(it.things()));
            let last = it.now.after(100. * super::super::DAY);
            while it.now < last {
                let mut visit = Visit::new(houses[dice.below(houses.len())]);
                for _ in 0..1 + dice.below(4) {
                    let what = dice.below(done.len());
                    let i = dice.below(it.man.pack.len().max(4));
                    let held = it.man.held.clone();
                    let did = match what {
                        0 => visit.buy(&mut it, &kinds, i),
                        1 => visit.sell(&mut it, &kinds, i),
                        2 => visit.repair(&mut it, &kinds, i).is_some(),
                        3 => {
                            let job = [DOUGH, REAPERS, "smith"][dice.below(3)];
                            let job = Job::of(job).unwrap();
                            it.hires(job).is_ok() && it.earn(job).is_some()
                        }
                        4 => {
                            let from: Vec<_> = it.man.things().map(|(at, _)| at).collect();
                            let from = from[dice.below(from.len())];
                            let thing = it.man.give(from);
                            let gone = thing.is_some();
                            if let Some(thing) = thing {
                                it.lay(thing, [i as f32, 0., 0.], 1.);
                            }
                            gone
                        }
                        5 => it.take(i).is_some(),
                        6 => it.man.use_from_pack(i, &kinds),
                        7 => it.man.unpack(i).map(|thing| it.man.hold(thing)).is_some(),
                        _ => it.man.bite(&kinds),
                    };
                    // Food goes with its last bite.
                    if let (8, true, None, Some(eaten)) = (what, did, &it.man.held, held) {
                        *all.get_mut(&eaten.kind).unwrap() -= 1;
                    }
                    done[what] += u32::from(did);
                    all.retain(|_, n| *n > 0);
                    assert_eq!(
                        (coins(&it), count(it.things())),
                        (sum, all.clone()),
                        "{what}"
                    );
                    it.check(&kinds).unwrap();
                }
                // Everything he has wears, and food keeps.
                let has: Vec<_> = it.man.things().map(|(at, _)| at).collect();
                for at in has {
                    if let Some(thing) = it.man.thing_mut(at)
                        && kinds.of(thing).is_some_and(|kind| kind.meal.is_none())
                    {
                        thing.worn = 1_f32.min(thing.worn + 0.1);
                    }
                }
                let before = it.now;
                let seconds = 600. + dice.below(20 * 3600) as f64;
                let mut twin = it.clone();
                twin.now = before.after(seconds);
                let (came, paid) = twin.supply(before);
                it.pass(seconds, dice.below(2) == 0);
                assert!(it.chests == twin.chests);
                sum -= paid;
                for thing in came {
                    *all.entry(thing.kind).or_default() += thing.count;
                }
                assert_eq!((coins(&it), count(it.things())), (sum, all.clone()));
            }
        }
        assert!(done.iter().all(|n| *n > 20), "{done:?}");
    }
}
