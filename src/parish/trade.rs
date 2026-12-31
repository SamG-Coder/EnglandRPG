//! What people have at home, what they sell and buy, and at which price.
//! Nothing is made out of nothing: what somebody sells leaves his chest, what
//! he earns goes into it, and what comes back comes on a day and is paid for
//! (`assets/life/stock.json`).
use super::{
    At, Basis, Date, Debt, HIM, Kind, Kinds, Lying, Moment, Parish, Place, Plant, Rounds, Sort,
    Thing,
    debt::Terms,
    money::Purse,
    things::{heap, one_of},
    wood::FAGGOT,
};
use glam::Vec3;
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
/// What a debt is for if he has eaten or drunk it.
const TABLE: &str = "food and drink";
/// The hours at which something is brought and at which a day's mending is
/// done.
const BROUGHT: f64 = 9.;
const MENDED: f64 = 17.;
/// The hour from which on there is bread on the table at home. What lies so
/// near to its place, in metres, lies on that table.
const TABLE_LAID: f64 = 4.;
const TABLE_WIDE: f32 = 0.6;
/// He answers for the harness that lies at the lord's barn.
const LORDS_MAN: &str = "gilbert";
/// Steps in which the hours of work are counted, in seconds.
const STEP: f64 = 300.;

/// What somebody has at home and would part with.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, default)]
pub struct Chest {
    pub purse: Purse,
    pub things: Vec<Thing>,
    /// The first day they traded. A new face pays the usual price.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    customer: Option<i64>,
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
    /// Whose it is, if it only lies there.
    whose: Option<String>,
    /// The first day on which he may sell it, such as "1368-09-18". There is
    /// only one of its kind then.
    from: Option<String>,
    /// What he says about it.
    told: Option<String>,
}

impl Ware {
    /// Whether that day has still to come.
    fn waits(&self, now: Moment) -> bool {
        let from = self.from.as_deref().map(Date::read);
        from.is_some_and(|day| now < Moment::at(day, 0.))
    }

    fn thing(&self) -> Thing {
        Thing {
            count: self.count,
            worn: self.worn,
            whose: self.whose.clone(),
            ..Thing::new(&self.kind)
        }
    }
}

/// Up to which sum somebody lets him pay later.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Trust {
    up_to: u32,
    /// Only if he has worked for him lately.
    #[serde(default)]
    worked: bool,
    /// Only for things of these sorts, or for all if there are none.
    #[serde(default)]
    only: Vec<Sort>,
    /// Why he does so, in words that he hears.
    why: String,
    #[serde(rename = "basis")]
    _basis: Basis,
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

/// Something that comes back. He never has more than so many of them. What
/// all of them cost him leaves the parish, or a part of it for fewer.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Supply {
    kind: String,
    on: Weekday,
    up_to: u32,
    costs: u32,
    #[serde(rename = "basis")]
    _basis: Basis,
}

impl Supply {
    fn cost(&self, n: u32) -> u32 {
        (self.costs * n).div_ceil(self.up_to)
    }
}

/// The wood that somebody burns. He takes no more than he has room for.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Fuel {
    room: u32,
    burns: u32,
    on: Vec<Weekday>,
    #[serde(rename = "basis")]
    _basis: Basis,
}

/// The dry herbs that somebody takes to a market outside the parish: on which
/// day, how many of a kind at the most, and what each of them brings him there.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Load {
    on: Weekday,
    up_to: u32,
    brings: u32,
    #[serde(rename = "basis")]
    _basis: Basis,
}

/// Somebody with a chest.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct House {
    pub who: String,
    /// Who stands there and trades for him, if he does not do it himself.
    seller: Option<String>,
    /// A York shop trades only across its own board.
    shop: Option<String>,
    /// What he sells lies in his house, and nobody can buy it elsewhere.
    #[serde(default)]
    at_home: bool,
    trusts: Option<Trust>,
    coins: u32,
    /// What he sells, and what lies in his house and is not for sale.
    #[serde(default)]
    has: Vec<Ware>,
    #[serde(default)]
    keeps: Vec<Ware>,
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
    fuel: Option<Fuel>,
    /// What he takes to the market.
    herbs: Option<Load>,
    #[serde(rename = "basis")]
    _basis: Basis,
}

impl House {
    pub fn seller(&self) -> &str {
        self.seller.as_ref().unwrap_or(&self.who)
    }

    pub fn is_shop(&self) -> bool {
        self.shop.is_some()
    }

    /// A cordwainer takes any boots, a tailor any colour of the clothes he cuts.
    fn handles(&self, kind: &Kind, kinds: &Kinds) -> bool {
        if self.shop.is_none() || matches!(kind.sort, Sort::Sword | Sort::Scabbard) {
            return true;
        }
        self.ware(kind).is_some()
            || kind.slot.is_some_and(|slot| {
                self.has
                    .iter()
                    .any(|it| kinds.get(&it.kind).and_then(|k| k.slot) == Some(slot))
            })
    }

    /// The day changes the asking price and the next lot, never what is in the chest.
    fn lot(&self, kind: &str, now: Moment) -> i64 {
        self.who
            .bytes()
            .chain(kind.bytes())
            .fold(now.day_number(), |n, b| {
                (n * 7 + i64::from(b)).rem_euclid(31)
            })
    }

    /// What the list says of a thing of this kind, if he sells one.
    fn ware(&self, kind: &Kind) -> Option<&Ware> {
        self.has.iter().find(|ware| ware.kind == kind.id)
    }
}

/// Something that lies about on the first morning, or on every one.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Found {
    kind: String,
    whose: Option<String>,
    /// Out of whose stock a new one comes each day.
    daily: Option<String>,
    /// It came into the story later. An older village gets it too, if it is
    /// nowhere in it.
    #[serde(default)]
    later: bool,
    at: [f32; 3],
    degrees: f32,
    #[serde(rename = "basis")]
    _basis: Basis,
}

impl Found {
    fn is_there(&self, it: &Lying) -> bool {
        it.thing.kind == self.kind && Vec3::from(it.at).distance(self.at.into()) < TABLE_WIDE
    }

    fn lies(&self, all: &[Lying]) -> bool {
        all.iter().any(|it| self.is_there(it))
    }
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
    #[serde(rename = "basis")]
    _basis: Basis,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Market {
    #[serde(rename = "about")]
    _about: String,
    houses: Vec<House>,
    /// Where the chest stands in which he keeps his things.
    chest: [f32; 3],
    lying: Vec<Found>,
    seasons: Vec<Season>,
    pub terms: Terms,
}

/// Those who sell in the shops and at the stalls of York, or at Urquhart.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct City {
    #[serde(rename = "about")]
    _about: String,
    houses: Vec<House>,
}

pub(super) static MARKET: LazyLock<Market> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/stock.json");
    let mut all: Market = serde_json::from_str(text).expect("assets/life/stock.json");
    let text = include_str!("../../assets/life/york-stock.json");
    let york: City = serde_json::from_str(text).expect("assets/life/york-stock.json");
    all.houses.extend(york.houses);
    let text = include_str!("../../assets/life/highlands-stock.json");
    let north: City = serde_json::from_str(text).expect("assets/life/highlands-stock.json");
    all.houses.extend(north.houses);
    all
});

/// What lies on the boards of York for everybody to see.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Boards {
    #[serde(rename = "about")]
    _about: String,
    boards: Vec<Found>,
}

static BOARDS: LazyLock<Vec<Found>> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/york-boards.json");
    let all: Boards = serde_json::from_str(text).expect("assets/life/york-boards.json");
    all.boards
});

/// Where the chest stands in which he keeps his things.
pub fn chest() -> Vec3 {
    MARKET.chest.into()
}

/// Where bread and ale lie on the table at home.
pub fn table() -> impl Iterator<Item = Vec3> {
    let daily = MARKET.lying.iter().filter(|it| it.daily.is_some());
    daily.map(|it| it.at.into())
}

/// Everybody who sells, buys or repairs something.
pub fn traders() -> impl Iterator<Item = &'static House> {
    MARKET.houses.iter().filter(|house| {
        !(house.has.is_empty() && house.buys.is_empty() && house.repairs.is_empty())
            || house.fuel.is_some()
    })
}

/// A sum that people say to each other: small ones in farthings, larger ones
/// in halfpence and then in pence.
fn step(price: u32) -> u32 {
    match price {
        ..8 => 1,
        8..48 => 2,
        _ => 4,
    }
}

fn round(price: f32) -> u32 {
    let step = step(price as u32) as f32;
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
    /// He has no room for more of it.
    Enough,
    /// It has to be dry first.
    Fresh,
    /// He has as much of it as he can sell on this day of the week.
    Later(usize),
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
    /// The end of the day until which he can pay, if he takes it on credit.
    pub due: Option<Moment>,
    /// What makes the price another one than usual, or why he can pay later
    /// or cannot.
    pub why: Option<Why>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Why {
    /// It has just come from the other one and goes back for the same money.
    Back,
    /// He has worked for him.
    Friend,
    Customer,
    Saw,
    /// Whoever buys it has to sell it again.
    Again,
    Season(&'static str),
    /// Nothing does, and he says this about the thing.
    Told(&'static str),
    /// It is taken off what he owes.
    Off,
    /// Somebody lets him pay later, for this reason.
    Trust(&'static str),
    /// He would let him pay later if he had worked for him, if it were not
    /// more than this, or if no old debt were left.
    Work,
    Limit(u32),
    Late,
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

    /// The day's price stays inside the range unless the thing is nearly spent.
    /// A witness must have seen him and known him, not just heard the cry.
    fn asks(&self, parish: &Parish, kind: &Kind, range: [u32; 2], full: u32) -> (u32, Option<Why>) {
        let low = range[0].min(full);
        if self.house.shop.is_none() {
            let less = round(full as f32 * FRIEND).max(low);
            return if less < full && parish.worked_for(&self.house.who) {
                (less, Some(Why::Friend))
            } else {
                (full, None)
            };
        }
        let step = step(range[1]);
        let day = self.house.lot(&kind.id, parish.now) % 3;
        let usual = full.saturating_sub(step * day as u32).clamp(low, range[1]);
        let seen = parish.deeds.iter().any(|d| {
            d.by == super::HIM
                && d.is_talked_about(parish.now)
                && d.knows(self.house.seller())
                    .is_some_and(|it| it.how == super::How::Saw)
        });
        let known = self
            .chest(parish)
            .and_then(|c| c.customer)
            .is_some_and(|day| day < parish.now.day_number());
        if seen && usual < range[1] {
            ((usual + step).min(range[1]), Some(Why::Saw))
        } else if !seen && known && usual > low {
            (usual.saturating_sub(step).max(low), Some(Why::Customer))
        } else {
            (usual, None)
        }
    }

    /// What there is to buy. His wood he keeps for the fire.
    pub fn wares<'a>(&self, parish: &'a Parish, kinds: &'a Kinds) -> Vec<Line<'a, usize>> {
        let things = self.chest(parish).into_iter().flat_map(|c| &c.things);
        let purse = parish.man.purse.sum();
        let line = |(at, thing): (usize, &'a Thing)| {
            let kind = kinds.of(thing).filter(|kind| kind.sort != Sort::Wood)?;
            let season = season(kind, parish.now);
            let range = season.map_or(kind.price, |it| it.price);
            let full = worth(range, thing.worn);
            let (asks, why) = self.asks(parish, kind, range, full);
            let back = self.deal(thing, false).map(|i| self.deals[i].1);
            let price = back.unwrap_or(asks).max(1);
            let poor = purse < price;
            let later = parish.credit(self.house, price, kind.sort);
            let later = later.filter(|_| poor);
            let due = later.and_then(Result::ok);
            Some(Line {
                at,
                thing,
                kind,
                price: Some(price),
                no: (poor && due.is_none()).then_some(No::Money(purse)),
                due,
                why: if let Some(later) = later {
                    later.map_or_else(Some, |_| {
                        let trust = self.house.trusts.as_ref()?;
                        Some(Why::Trust(&trust.why))
                    })
                } else if back.is_some() {
                    Some(Why::Back)
                } else if why.is_some() {
                    why
                } else if let Some(season) = season {
                    Some(Why::Season(&season.why))
                } else {
                    let ware = self.house.ware(kind);
                    ware.and_then(|it| it.told.as_deref().map(Why::Told))
                },
            })
        };
        let waits = |kind: &Kind| self.house.ware(kind).is_some_and(|it| it.waits(parish.now));
        (things.enumerate().filter_map(line))
            .filter(|line| !waits(line.kind))
            .collect()
    }

    /// What he could offer, and what he would get for it. Nobody gives more
    /// than the price of a poor one, because he has to sell it again. Only
    /// wood is burnt, and good wood is paid for. What he has on or has lit is
    /// not for sale.
    pub fn offers<'a>(&self, parish: &'a Parish, kinds: &'a Kinds) -> Vec<Line<'a, At>> {
        let owes = parish.owes(&self.house.who);
        let purse = self.chest(parish).map_or(0, |chest| chest.purse.sum());
        let line = |(at, thing): (At, &'a Thing)| {
            let kind = kinds.of(thing)?;
            let season = season(kind, parish.now);
            let range = season.map_or(kind.price, |it| it.price);
            let back = self.deal(thing, true).map(|i| self.deals[i].1);
            let full = worth(range, thing.worn);
            let wood = kind.sort == Sort::Wood;
            let gives = if wood { full } else { full.min(range[0]) };
            let deals = self.house.buys.contains(&kind.sort) && self.house.handles(kind, kinds)
                || wood && self.house.fuel.is_some();
            let price = back.or(Some(gives).filter(|gives| deals && *gives > 0));
            let load = self.house.herbs.as_ref().filter(|_| back.is_none());
            let no = if thing.whose.is_some() {
                Some(No::Theirs)
            } else if kind.meal.is_some() && thing.worn > 0. {
                Some(No::Bitten)
            } else if wood && parish.has_wood(self.house) {
                Some(No::Enough)
            } else if let Some(no) = load.and_then(|it| self.refuses(it, thing, parish)) {
                Some(no)
            } else {
                match price {
                    None => Some(No::Strange),
                    Some(price) => (purse + owes < price).then_some(No::Money(purse)),
                }
            };
            let price = price.filter(|_| matches!(no, None | Some(No::Money(_))));
            let why = if owes > 0 {
                Some(Why::Off)
            } else if back.is_some() {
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
                due: None,
                why: why.filter(|_| price.is_some()),
            })
        };
        let herd = parish.man.herd();
        parish.man.loose().chain(herd).filter_map(line).collect()
    }

    /// Why he does not take these herbs for the market.
    fn refuses(&self, load: &Load, thing: &Thing, parish: &Parish) -> Option<No> {
        let (plant, dry) = Plant::of(thing)?;
        let same = |it: &&Thing| Plant::of(it).is_some_and(|it| it.0.id == plant.id);
        let has = self.chest(parish).into_iter().flat_map(|it| &it.things);
        let has: u32 = has.filter(same).map(|it| it.count).sum();
        if plant.hangs() && !dry {
            Some(No::Fresh)
        } else {
            (has >= load.up_to).then_some(No::Later(load.on as usize))
        }
    }

    /// What he could have repaired. It costs as much as the thing is worth
    /// more afterwards.
    pub fn repairs<'a>(&self, parish: &'a Parish, kinds: &'a Kinds) -> Vec<Line<'a, At>> {
        let purse = parish.man.purse.sum();
        let line = |(at, thing): (At, &'a Thing)| {
            let kind = kinds.of(thing)?;
            if !self.house.repairs.contains(&kind.sort) || !self.house.handles(kind, kinds) {
                return None;
            }
            let mut price = worth(kind.price, 0.) - worth(kind.price, thing.worn);
            if self.house.shop.is_some() && thing.worn > 0. {
                price = price.max(1);
            }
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
                due: None,
                why: None,
            })
        };
        parish.man.things().filter_map(line).collect()
    }

    /// Whoever has a shop only trades at its board.
    fn is_open(&self, parish: &Parish) -> bool {
        self.house.shop.is_none() || parish.trades(self.house)
    }

    /// He pays for one of the things, now or later, and gets it. False if it
    /// cannot be.
    pub fn buy(&mut self, parish: &mut Parish, kinds: &Kinds, i: usize) -> bool {
        if !self.is_open(parish) {
            return false;
        }
        let line = self.wares(parish, kinds).get(i).copied();
        let line = line.filter(|line| line.no.is_none());
        let line = line.and_then(|line| Some((line.at, line.price?, line.due)));
        let Some((at, price, due)) = line else {
            return false;
        };
        let who = &self.house.who;
        let Some(chest) = parish.chests.get_mut(who) else {
            return false;
        };
        if due.is_none() {
            if !parish.man.purse.pay(price) {
                return false;
            }
            chest.purse.add(Purse::of(price));
            if self.house.shop.is_some() {
                chest.customer.get_or_insert(parish.now.day_number());
            }
        }
        if let Some(thing) = one_of(&mut chest.things, at) {
            if let Some(due) = due {
                let food = kinds.of(&thing).is_some_and(|kind| kind.meal.is_some());
                parish.owe(who, price, if food { TABLE } else { &thing.kind }, due);
            }
            self.note(&thing, price, true);
            parish.man.receive(thing, kinds);
        }
        true
    }

    /// He gives one of his own things away and is paid for it.
    pub fn sell(&mut self, parish: &mut Parish, kinds: &Kinds, i: usize) -> bool {
        if !self.is_open(parish) {
            return false;
        }
        let line = self.offers(parish, kinds).get(i).copied();
        let line = line.filter(|line| line.no.is_none());
        let Some((at, Some(price))) = line.map(|line| (line.at, line.price)) else {
            return false;
        };
        let who = &self.house.who;
        if parish.gives(who, price).is_none() {
            return false;
        }
        // What he has on his shoulder is theirs from now on, and he sets it
        // down for them.
        if at == At::Shoulder {
            if let Some(load) = &mut parish.man.shoulder {
                load.whose = Some(who.clone());
            }
        } else if let Some(thing) = parish.man.give(at) {
            self.note(&thing, price, false);
            let chest = parish.chests.entry(who.clone()).or_default();
            if self.house.shop.is_some() {
                chest.customer.get_or_insert(parish.now.day_number());
            }
            heap(&mut chest.things, thing);
        }
        true
    }

    /// He pays for the work, and the thing is as good as new. Returns what it
    /// has cost, for it takes its time.
    pub fn repair(&mut self, parish: &mut Parish, kinds: &Kinds, i: usize) -> Option<u32> {
        if !self.is_open(parish) {
            return None;
        }
        let line = self.repairs(parish, kinds).get(i).copied()?;
        let (at, price) = (line.at, line.price.filter(|_| line.no.is_none())?);
        let chest = parish.chests.get_mut(&self.house.who)?;
        let man = &mut parish.man;
        if !man.purse.pay(price) {
            return None;
        }
        chest.purse.add(Purse::of(price));
        if self.house.shop.is_some() {
            chest.customer.get_or_insert(parish.now.day_number());
        }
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
    /// Until when somebody would let him pay for something, or why not.
    /// Nothing if he never does so.
    fn credit(&self, house: &'static House, price: u32, sort: Sort) -> Option<Result<Moment, Why>> {
        let trusts = |it: &&Trust| it.only.is_empty() || it.only.contains(&sort);
        let trust = house.trusts.as_ref().filter(trusts)?;
        // Whoever has done something for somebody is trusted with more.
        let limit = trust.up_to + self.favours.trust(&house.who);
        Some(if self.overdue().any(Debt::own) {
            Err(Why::Late)
        } else if trust.worked && !self.worked_for(&house.who) {
            Err(Why::Work)
        } else if self.owes(&house.who) + price > limit {
            Err(Why::Limit(limit))
        } else {
            Ok(self.now.term())
        })
    }

    /// Whether somebody has all the wood that he has room for, in the house or
    /// before it.
    fn has_wood(&self, house: &House) -> bool {
        let own = self
            .chests
            .get(&house.who)
            .into_iter()
            .flat_map(|it| &it.things);
        let bought = |it: &&Thing| it.whose.as_ref() == Some(&house.who);
        let lies = (self.lying.iter().map(|it| &it.thing)).filter(bought);
        let all = own.chain(lies).filter(|it| it.kind == FAGGOT);
        let room = house.fuel.as_ref().map_or(u32::MAX, |it| it.room);
        all.map(|it| it.count).sum::<u32>() >= room
    }

    /// Somebody gives him a sum. What he owes him is taken off it first.
    /// Returns how much that was, or nothing if the rest is not there.
    pub(super) fn gives(&mut self, who: &str, sum: u32) -> Option<u32> {
        let rest = sum.saturating_sub(self.owes(who));
        if !self.chests.get_mut(who)?.purse.pay(rest) {
            return None;
        }
        self.man.purse.add(Purse::of(rest));
        Some(self.count_off(who, sum - rest))
    }

    /// What has come for sale since the first morning and is still to be had.
    pub fn new_wares(&self) -> impl Iterator<Item = &'static str> {
        let wares = |house: &'static House| house.has.iter().map(move |ware| (house, ware));
        let new = move |(house, ware): &(&House, &Ware)| {
            let there = |chest: &Chest| chest.things.iter().any(|it| it.kind == ware.kind);
            let chest = self.chests.get(&house.who);
            ware.from.is_some() && !ware.waits(self.now) && chest.is_some_and(there)
        };
        let all = MARKET.houses.iter().flat_map(wares).filter(new);
        all.map(|(_, ware)| ware.kind.as_str())
    }

    /// Everybody in the list has his chest. Whoever is new in it gets his as
    /// it was on the first morning. A village that was saved before a thing of
    /// which there is only one was in the list gets that as well.
    pub(super) fn furnish(&mut self) {
        let first = self.chests.is_empty();
        for house in &MARKET.houses {
            let chest = || Chest {
                purse: Purse::of(house.coins),
                customer: None,
                things: (house.has.iter().chain(&house.keeps))
                    .map(Ware::thing)
                    .collect(),
            };
            (self.chests.entry(house.who.clone())).or_insert_with(chest);
            for ware in house.has.iter().filter(|ware| ware.from.is_some()) {
                if self.things().all(|thing| thing.kind != ware.kind)
                    && let Some(chest) = self.chests.get_mut(&house.who)
                {
                    chest.things.push(ware.thing());
                }
            }
        }
        for it in MARKET.lying.iter().filter(|it| it.daily.is_none()) {
            let thing = Thing {
                whose: it.whose.clone(),
                ..Thing::new(&it.kind)
            };
            let like = |t: &Thing| t.kind == thing.kind && t.whose == thing.whose;
            if !first && (!it.later || self.things().any(like)) {
                continue;
            }
            self.lay(thing, it.at, it.degrees.to_radians());
        }
    }

    /// Whether nobody has laid the table at home since the last morning.
    pub fn table_waits(&self) -> bool {
        let day = |it: Moment| it.after(-3600. * TABLE_LAID).day_number();
        self.laid.is_none_or(|last| day(last) < day(self.now))
    }

    /// His mother puts bread and ale on the table, out of what she has in the
    /// house. Beside what still lies there she puts nothing.
    pub fn lay_table(&mut self) {
        self.laid = Some(self.now);
        for it in &MARKET.lying {
            let chest = it.daily.as_ref().and_then(|who| self.chests.get_mut(who));
            let Some(chest) = chest.filter(|_| !it.lies(&self.lying)) else {
                continue;
            };
            let at = chest.things.iter().position(|thing| thing.kind == it.kind);
            if let Some(thing) = at.and_then(|at| one_of(&mut chest.things, at)) {
                self.lay(thing, it.at, it.degrees.to_radians());
            }
        }
    }

    /// It lies on the board of him to whom it belongs.
    pub fn is_set_out(&self, it: &Lying) -> bool {
        let his = |on: &Found| on.whose == it.thing.whose && on.is_there(it);
        self.place == Place::York && it.thing.whose.is_some() && BOARDS.iter().any(his)
    }

    /// Whether anything lies on the boards.
    pub fn has_set_out(&self) -> bool {
        self.lying.iter().any(|it| self.is_set_out(it))
    }

    /// Each seller of York has one of his wares on the board while he works
    /// there, and takes it in when he goes home. The last one of a kind he
    /// keeps behind it. This is done where nobody can see it, for the hands of
    /// the sellers do not show it.
    pub fn sets_out(&mut self, unseen: impl Fn(Vec3) -> bool) {
        if self.place != Place::York {
            return;
        }
        let (all, days) = (
            Rounds::at(Place::York),
            Rounds::at(Place::York).days(self.now),
        );
        for it in BOARDS.iter().filter(|it| unseen(it.at.into())) {
            let Some(who) = it.whose.as_ref() else {
                continue;
            };
            let number = all.number(who).filter(|_| !self.is_dead(who));
            let works = number.is_some_and(|n| all.works(&days, n, self.now));
            if works == it.lies(&self.lying) {
                continue;
            }
            if works {
                let chest = self.chests.get_mut(who);
                let ware = chest.and_then(|chest| {
                    let more = |thing: &Thing| thing.kind == it.kind && thing.count > 1;
                    let at = chest.things.iter().position(more)?;
                    one_of(&mut chest.things, at)
                });
                if let Some(thing) = ware {
                    let whose = Some(who.clone());
                    self.lay(Thing { whose, ..thing }, it.at, it.degrees.to_radians());
                }
            } else {
                let his = |on: &Lying| on.thing.whose.as_ref() == Some(who) && it.is_there(on);
                let thing = (self.lying.iter().position(his)).and_then(|i| self.one_lying(i));
                let chest = self.chests.get_mut(who);
                if let Some((on, chest)) = thing.zip(chest) {
                    let whose = None;
                    heap(&mut chest.things, Thing { whose, ..on.thing });
                }
            }
        }
    }

    /// What lies in his chest at home.
    pub fn stored(&self) -> &[Thing] {
        self.chests.get(HIM).map_or(&[], |chest| &chest.things)
    }

    /// Armour that was made to fit him belongs to the lord. What nobody has in
    /// this village yet lies in his chest until the men at the barn have it.
    pub fn lend(&mut self, kinds: &Kinds, items: &[String]) {
        for kind in kinds.worn_as(items).filter(|it| it.sort == Sort::Armour) {
            if self.things().all(|thing| thing.kind != kind.id) {
                let chest = self.chests.entry(HIM.into()).or_default();
                chest.things.push(Thing {
                    whose: Some(LORDS_MAN.into()),
                    ..Thing::new(&kind.id)
                });
            }
        }
    }

    /// He puts one of his things into it.
    pub fn store(&mut self, at: At) -> bool {
        let Some(thing) = self.man.give(at) else {
            return false;
        };
        let chest = self.chests.entry(HIM.into()).or_default();
        heap(&mut chest.things, thing);
        true
    }

    /// He takes one thing out and puts it into the pack. It still belongs to
    /// whom it belonged to.
    pub fn fetch(&mut self, i: usize) -> bool {
        let chest = self.chests.get_mut(HIM);
        let Some(thing) = chest.and_then(|chest| one_of(&mut chest.things, i)) else {
            return false;
        };
        self.man.carry(thing);
        true
    }

    /// Whether somebody trades now: at his work, or at home as long as he is
    /// awake.
    pub fn trades(&self, house: &House) -> bool {
        let who = house.seller();
        if let Some(shop) = &house.shop {
            return self.place == Place::York
                && !self.is_dead(who)
                && self.awake(who)
                && self.at_work(who)
                && self.folk[who].place == *shop
                && self.now.rest_day().is_none();
        }
        // Nobody has his goods with him on the road.
        let here = self.awake(who) && !self.is_on_the_road(who);
        here && (self.at_home(who) || !house.at_home && self.at_work(who))
    }

    /// What has been brought to the houses and mended there since this
    /// moment. Returns what came and what was paid for it to somebody from
    /// outside.
    pub(super) fn supply(&mut self, since: Moment) -> (Vec<Thing>, u32) {
        let (mut came, mut paid) = (vec![], 0);
        let day = self.now.date();
        let york = if self.place == Place::York {
            Some(&self.lying)
        } else {
            self.elsewhere.get(&Place::York)
        };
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
                let on = |day: &Weekday| at(BROUGHT).weekday() == *day as usize;
                let fuel = house
                    .fuel
                    .as_ref()
                    .filter(|it| brought && it.on.iter().any(on));
                for _ in 0..fuel.map_or(0, |it| it.burns) {
                    let wood = chest.things.iter().position(|t| t.kind == FAGGOT);
                    wood.and_then(|i| one_of(&mut chest.things, i));
                }
                for it in &house.comes {
                    if !brought || !on(&it.on) {
                        continue;
                    }
                    let there = chest.things.iter().filter(|t| t.kind == it.kind);
                    let there: u32 = there.map(|t| t.count).sum();
                    if there >= it.up_to {
                        continue;
                    }
                    // The board is part of his stock even when the player is away.
                    let out = york
                        .into_iter()
                        .flatten()
                        .filter(|on| {
                            on.thing.kind == it.kind
                                && on.thing.whose.as_ref() == Some(&house.who)
                                && BOARDS
                                    .iter()
                                    .any(|b| b.whose == on.thing.whose && b.is_there(on))
                        })
                        .map(|on| on.thing.count)
                        .sum::<u32>();
                    let lacks = it.up_to.saturating_sub(there + out);
                    // As many as he can pay for.
                    let has = chest.purse.sum();
                    let n = (0..=lacks).rev().find(|n| it.cost(*n) <= has);
                    let n = n.filter(|n| *n > 0 && chest.purse.pay(it.cost(*n)));
                    if let Some(count) = n {
                        paid += it.cost(count);
                        let mut new = Thing {
                            count,
                            ..Thing::new(&it.kind)
                        };
                        if house.shop.is_some()
                            && house.has.iter().any(|w| w.kind == it.kind && w.worn > 0.)
                        {
                            new.worn = (house.lot(&it.kind, at(BROUGHT)) % 6) as f32 / 20.;
                        }
                        heap(&mut came, new.clone());
                        heap(&mut chest.things, new);
                    }
                }
            }
        }
        (came, paid)
    }

    /// The herbs that somebody has bought for the market since this moment
    /// are sold there on its day.
    pub(super) fn carts(&mut self, since: Moment) {
        let (now, today) = (self.now, Moment::at(self.now.date(), BROUGHT));
        for house in &MARKET.houses {
            let (Some(load), Some(chest)) = (&house.herbs, self.chests.get_mut(&house.who)) else {
                continue;
            };
            let goes = (0..=now.day_number() - since.day_number()).any(|back| {
                let then = today.after(-(back as f64) * super::DAY);
                then.weekday() == load.on as usize && since < then && then <= now
            });
            if goes {
                let herbs = chest.things.extract_if(.., |it| Plant::of(it).is_some());
                let sold: u32 = herbs.map(|it| it.count).sum();
                chest.purse.add(Purse::of(sold * load.brings));
            }
        }
    }

    /// Seconds until somebody has worked for so many, by daylight and in his
    /// own hours. Nothing if he cannot finish it today.
    pub fn finishes(&self, who: &str, work: f64) -> Option<f64> {
        if self.now.rest_day().is_some() {
            return None;
        }
        let (all, days) = (
            Rounds::at(self.place),
            Rounds::at(self.place).days(self.now),
        );
        let round = all.number(who);
        let [rise, set] = self.place.daylight(self.now);
        let works = |then: Moment| {
            round.is_none_or(|round| all.works(&days, round, then))
                && (rise..set).contains(&then.hour())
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
mod tests;
