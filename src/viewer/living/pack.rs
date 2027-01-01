//! What he has on him, and the page that shows it (`menu::pack`). The world
//! stands still behind this page as behind every other. Nothing can happen to
//! him while he reads, and a slow reader does not get hungrier than a fast
//! one.
//!
//! What he eats or has picked up is in his free hand. X takes a bite of it.
use super::*;
pub(super) use crate::parish::{PEOPLE, Somebody as Person};
use crate::{
    combat::Make,
    menu::{
        Action, COINS, Geometry, PACK_ROWS, PackRow, PackView, Page, Panel, Picture, Shelf, Sign,
        Stock, Wears, book,
    },
    parish::{At, Horse, Kind, Man, Slot, Sort, Thing, Visit, money, traders},
    people::{Walk, joint},
};
use glam::Vec2;
use legend::kept;
use std::{
    f32::consts::{FRAC_PI_2, TAU},
    sync::Arc,
};

/// Radians a second at which a key turns him.
const TURN: f32 = 2.2;
/// Directions in which the lens looks for room, all round him.
const WAYS: usize = 72;
/// Above his own page.
const ME: &str = "William Wedowson";
/// The lens stands this far from him, or as far as there is room. All of him
/// fits into the picture from `WHOLE` on. Nearer than `NEAR` it is no use.
const FAR: f32 = 4.2;
const WHOLE: f32 = 2.3;
const NEAR: f32 = 0.9;
/// So much nearer to the lens than he is are his toes and his hands, and so
/// far to the side of him his feet can stand.
const BEFORE: f32 = 0.25;
const STANCE: f32 = 0.2;
/// Half the room that somebody takes up who stands in the way.
const BODY: f32 = 0.45;
/// How far its way has to be clear on all sides, in metres.
const RADIUS: f32 = 0.12;
/// Metres that it may come closer for each radian it goes round.
const SLOPE: f32 = 2.2;
/// Radians from the lower to the upper edge of the picture, at the most.
const TALL: f32 = 1.;
/// So high above his hair burns the torch in his hand.
const FLAME: f32 = 0.3;
/// Whoever has his head less than this above his feet lies.
const LIES: f32 = 0.8;
/// Why he can do nothing with his things.
const LADEN: &str = "Set the trough down first.";
const FULL: &str = "Set the basket down first.";
const SHOULDER: &str = "Set the faggot down first.";
const LOST: &str = "Pick up your sword first.";

/// What he has to set down before he can do anything else with his hands.
pub(super) fn full(parish: &Parish) -> Option<&'static str> {
    let shoulder = parish.man.shoulder.is_some();
    (parish.laden.map(|_| FULL)).or(shoulder.then_some(SHOULDER))
}

pub(super) struct Item<'a> {
    pub at: At,
    pub thing: &'a Thing,
    pub kind: &'a Kind,
}

/// What a choice on the page has done.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Done {
    Nothing,
    Changed,
    /// He has something to eat or to drink in his hand and is ready for it.
    Eats,
}

/// The shelf of the page on which a thing lies.
fn shelf(sort: Sort) -> Shelf {
    match sort {
        Sort::Clothes => Shelf::Clothes,
        Sort::Armour | Sort::Sword | Sort::Scabbard => Shelf::Arms,
        _ => Shelf::Rest,
    }
}

/// Everything of his on one shelf. Clothes and armour go from the skin
/// outwards. Whether he wears a thing does not change its place.
fn items<'a>(man: &'a Man, kinds: &'a Kinds, on: Shelf) -> Vec<Item<'a>> {
    let mut all: Vec<_> = (man.things().chain(man.herd()))
        .filter_map(|(at, thing)| {
            let kind = kinds.of(thing)?;
            (shelf(kind.sort) == on).then_some(Item { at, thing, kind })
        })
        .collect();
    let place = |it: &Item<'a>| {
        let kind = it.kind;
        let away = matches!(it.at, At::Pack(_) | At::Beast(_));
        let whose = it.thing.whose.as_deref();
        (kind.slot, kind.sort as u8, kind.name.as_str(), whose, away)
    };
    all.sort_by(|a, b| (place(a).cmp(&place(b))).then(a.thing.worn.total_cmp(&b.thing.worn)));
    all
}

/// How a thing looks in the book, with its holes, its rust or what is left of
/// it. For a kind that nobody has drawn stands one of the same sort.
pub(super) fn picture(thing: &Thing, kind: &Kind) -> Picture {
    let like = match (kind.sort, kind.slot) {
        (Sort::Clothes, Some(Slot::Braies)) => "braies",
        (Sort::Clothes, Some(Slot::Hose)) => "wool-hose",
        (Sort::Clothes, Some(Slot::Shirt)) => "linen-shirt",
        (Sort::Clothes, Some(Slot::Boots)) => "laced-boots",
        (Sort::Clothes, Some(Slot::Hood)) => "russet-hood",
        (Sort::Clothes, Some(Slot::Girdle)) => "leather-girdle",
        (Sort::Clothes, _) => "russet-cote",
        (Sort::Armour, _) => "mail-shirt",
        (Sort::Sword, _) => "castile",
        (Sort::Scabbard, _) => "scabbard",
        (Sort::Fire, _) => "torch",
        (Sort::Food, _) => "pie",
        (Sort::Drink, _) => "jug",
        (Sort::Tool, _) => "hammer",
        (Sort::Goods, _) => "sack",
        (Sort::Wood, _) => "faggot",
        (Sort::Horse, _) => "brown",
        (Sort::Herb, _) => "mugwort-dry",
    };
    let wears = match kind.sort {
        Sort::Clothes => Wears::Cloth,
        Sort::Armour if kind.slot == Some(Slot::Aketon) => Wears::Cloth,
        Sort::Armour | Sort::Sword | Sort::Tool => Wears::Iron,
        Sort::Food | Sort::Drink => Wears::Eaten,
        _ => Wears::Never,
    };
    let sign = Sign::of(&kind.id).or_else(|| Sign::of(like));
    Picture::plain(sign.unwrap_or_else(Sign::sack)).worn(wears, thing.worn)
}

/// Which head stands for somebody: by his age and by what he has on it.
pub(super) fn face_name(id: &str) -> &'static str {
    let Some(it) = PEOPLE.get(id) else {
        return "man-hood";
    };
    let which: usize = id.bytes().map(usize::from).sum();
    match (it.is_man(), it.age) {
        (false, ..48) => "woman",
        (false, _) => "old-woman",
        _ if it.name.starts_with("Sir ") => "priest",
        (true, 60..) => "old-man",
        (true, _) => ["man-hood", "man-coif", "man-hat", "man-bare", "man-beard"][which % 5],
    }
}

pub(super) fn face(id: &str) -> Picture {
    Picture::named(face_name(id))
}

/// The name of a kind inside a sentence, such as "brown wool hose".
pub(super) fn low(name: &str) -> String {
    let name = name.strip_prefix("The ").unwrap_or(name);
    let mut letters = name.chars();
    let first = letters.next().map(|c| c.to_lowercase().to_string());
    format!("{}{}", first.unwrap_or_default(), letters.as_str())
}

/// "the brown wool hose"
pub(super) fn the(name: &str) -> String {
    format!("the {}", low(name))
}

/// A name that is short enough for a line with something else in it. The
/// longest ones lose their village.
pub(super) fn owner(id: &str) -> &'static str {
    let name = PEOPLE
        .get(id)
        .map_or("somebody else", |it| it.name.as_str());
    match name.split_once(" of ") {
        Some((short, _)) if name.len() > 30 => short,
        _ => name,
    }
}

/// Whose this is, if it is not his: "the hatchet", "Joan Brewster's hatchet".
pub(super) fn whose(thing: &Thing, kind: &Kind) -> String {
    match &thing.whose {
        Some(id) => format!("{}'s {}", owner(id), low(&kind.name)),
        None => the(&kind.name),
    }
}

pub(super) fn heap(thing: &Thing, kind: &Kind) -> String {
    match thing.count {
        1 => kind.name.clone(),
        n => format!("{} × {n}", kind.name),
    }
}

pub(super) fn state(thing: &Thing, kind: &Kind) -> &'static str {
    // "Worn" would be taken for what he has on.
    match (kind.sort, thing.worn) {
        (Sort::Food, 0.) => "Whole.",
        (Sort::Food, _) => "Partly eaten.",
        (Sort::Drink, 0.) => "Full.",
        (Sort::Drink, _) => "Partly drunk.",
        (Sort::Fire, 0.) => "New.",
        (Sort::Fire, ..0.6) => "Partly used up.",
        (Sort::Fire, _) => "Nearly used up.",
        (Sort::Wood, ..0.2) => "Tightly bound.",
        (Sort::Wood, ..0.45) => "Fairly bound.",
        (Sort::Wood, _) => "Loosely bound.",
        (Sort::Horse, _) => Horse::of(&kind.id).map_or("", |it| &it.told),
        (Sort::Herb, worn) => herbs::state(thing, worn),
        _ if kind.price[1] == 0 => "Worthless.",
        (_, ..0.1) => "In good repair.",
        (_, ..0.4) => "In fair repair.",
        (_, ..0.75) => "In poor repair.",
        _ => "In bad repair.",
    }
}

/// What has to be known of a sword before he girds it on.
pub(super) fn both_hands(kind: &Kind) -> &'static str {
    let left = Make::of(&kind.id).and_then(|make| make.left);
    left.map_or("", |_| " It wants both hands.")
}

/// What he gets for his money, on the board and in his pack.
pub(super) fn use_of(thing: &Thing) -> &'static str {
    match thing.kind.as_str() {
        "tallow-candle" => " Fits a horn lantern.",
        "whetstone" if thing.worn < 1. => " Whet your sword with it.",
        "stirrups" | "bit" if thing.worn < 1. => " You tire less riding.",
        "leather-pouch" if thing.worn < 1. => " Herbs wilt more slowly.",
        _ => match thing.room_for_bread() {
            1 => " Keeps one loaf dry.",
            2 => " Keeps two loaves dry.",
            _ => "",
        },
    }
}

/// Its state and whose it is. A line has no room for more than that.
pub(super) fn note(thing: &Thing, kind: &Kind) -> String {
    let state = state(thing, kind);
    match &thing.whose {
        Some(id) => format!("{state} It belongs to {}.", owner(id)),
        None => format!("{state}{}{}", both_hands(kind), use_of(thing)),
    }
}

/// "Them" for a pair, "it" for a single thing.
pub(super) fn them(kind: &Kind) -> &'static str {
    let pair = matches!(kind.slot, Some(Slot::Hose | Slot::Boots | Slot::Gauntlets));
    if pair { "them" } else { "it" }
}

/// What he would have to carry. Nobody carries a horse.
pub(super) fn kilograms(thing: &Thing, kind: &Kind) -> &'static str {
    if kind.sort == Sort::Horse {
        return "";
    }
    kept(format!("{:.2} kg", kind.weight(thing)))
}

/// What X does with it. Nothing if there is nothing to do here.
fn act(it: &Item, man: &Man, kinds: &Kinds) -> String {
    let them = them(it.kind);
    let instead = |of: Option<&Thing>| {
        of.and_then(|thing| kinds.of(thing))
            .map_or(String::new(), |kind| {
                format!(" instead of {}", the(&kind.name))
            })
    };
    if matches!(it.at, At::Pack(_)) {
        if let Some(action) = man.tends(it.thing) {
            return format!("X   {action}");
        }
        match it.thing.kind.as_str() {
            "tallow-candle" => return "Hold an unlit, used lantern first.".into(),
            "whetstone" if it.thing.worn < 1. => {
                return "You need a dull sword at your side.".into();
            }
            _ => {}
        }
    }
    let does = match (it.at, it.kind.slot, it.kind.sort) {
        (At::Worn(Slot::Braies), ..) => return "The braies stay on.".into(),
        (At::Worn(Slot::Girdle), ..) if man.sword.is_some() => {
            format!("Take {them} off, and the sword with it")
        }
        (At::Worn(Slot::Girdle), ..) if man.scabbard.is_some() => {
            format!("Take {them} off, and the scabbard with it")
        }
        (At::Worn(_), ..) => format!("Take {them} off"),
        (At::Sword | At::Scabbard | At::Torch | At::Hand, ..) => {
            format!("Put {them} into the pack")
        }
        (At::Pack(_), _, Sort::Food | Sort::Drink) if man.drawn => {
            return "Put your sword away first.".into();
        }
        (At::Pack(_), _, Sort::Food) => "Eat it".into(),
        (At::Pack(_), _, Sort::Drink) => "Drink it".into(),
        (At::Pack(_), Some(slot), _) => {
            let old = instead(man.worn.get(&slot));
            format!("Put {them} on{old}")
        }
        (At::Pack(_), _, Sort::Sword | Sort::Scabbard) if !man.has_girdle(kinds) => {
            return "You need a girdle to hang it on.".into();
        }
        (At::Pack(_), _, Sort::Sword) => format!("Gird it on{}", instead(man.sword.as_ref())),
        (At::Pack(_), _, Sort::Scabbard) => {
            let old = instead(man.scabbard.as_ref());
            format!("Hang it at your side{old}")
        }
        (At::Pack(_), _, Sort::Fire) => {
            format!("Take it in hand{}", instead(man.torch.as_ref()))
        }
        _ => return String::new(),
    };
    format!("X   {does}")
}

/// He puts it on, takes it off, girds it or eats it, whichever there is to
/// do.
fn handle(man: &mut Man, kinds: &Kinds, on: Shelf, row: usize) -> Done {
    let all = items(man, kinds, on);
    let Some((at, sort)) = all.get(row).map(|it| (it.at, it.kind.sort)) else {
        return Done::Nothing;
    };
    let done = match (at, sort) {
        (At::Pack(_), Sort::Food | Sort::Drink) if man.drawn => false,
        (At::Pack(i), Sort::Food | Sort::Drink) => {
            let food = man.unpack(i);
            food.into_iter().for_each(|food| man.hold(food));
            return Done::Eats;
        }
        (At::Pack(i), _) => man.tend(i) || man.use_from_pack(i, kinds),
        _ => man.pack_up(at),
    };
    if done { Done::Changed } else { Done::Nothing }
}

/// The room that somebody takes up, sitting or standing.
struct Figure {
    at: Vec2,
    /// The way his front looks, in radians from east.
    front: f32,
    /// A little below his soles and above his hair.
    low: f32,
    high: f32,
    lies: bool,
}

impl Figure {
    fn of(frame: &Frame) -> Self {
        let turn = frame.facing.unwrap_or(glam::Quat::IDENTITY);
        let front = (turn * Vec3::NEG_Y).truncate();
        let hips = frame.joint(joint::PELVIS).point(Vec3::Z * 0.95);
        let crown = frame.joint(joint::HEAD).point(Vec3::Z * 1.74);
        let [a, b] = frame.foot_centres();
        let high = a.z.max(b.z).max(hips.z).max(crown.z) + 0.08;
        let low = a.z.min(b.z).min(hips.z).min(crown.z) - 0.08;
        Self {
            at: hips.truncate(),
            front: front.y.atan2(front.x),
            low: low.min(high - 1.4),
            high,
            lies: crown.z - a.z.min(b.z) < LIES,
        }
    }

    /// Where the lens looks from: the height of his breast.
    fn breast(&self) -> f32 {
        self.low + 0.62 * (self.high - self.low)
    }
}

/// The lens that shows him, or whoever he trades with, while the page is
/// open. It goes round him. He himself does not move, nor do the light, his
/// sword and his clothes.
#[derive(Default)]
struct Mirror {
    /// Which man of the picture.
    of: usize,
    /// Radians from his front, against the clock as seen from above.
    angle: f32,
    /// Metres of room in each direction.
    room: Option<[f32; WAYS]>,
    /// Width by height of the picture, and where he stands in it, from its
    /// middle to its right edge.
    aspect: f32,
    across: f32,
    /// Metres above him that belong into the picture as well.
    over: f32,
}

fn way(i: usize) -> f32 {
    TAU * i as f32 / WAYS as f32
}

/// The angle between two directions, half a turn at the most.
fn apart(a: f32, b: f32) -> f32 {
    let d = (a - b).rem_euclid(TAU);
    d.min(TAU - d)
}

impl Mirror {
    /// He stands still while the page is open, so once is enough. It begins
    /// before him, or beside him if there is a wall or somebody else in front.
    fn look_round(&mut self, him: &Figure, others: &[Vec2], floor: &Footing) {
        let from = him.at.extend(him.breast());
        let room = std::array::from_fn(|i| {
            let ahead = Vec2::from_angle(him.front + way(i));
            let free = floor.camera_distance(from, from + (ahead * FAR).extend(0.), RADIUS);
            let before = |man: &Vec2| {
                let to = *man - him.at;
                let hides = to.dot(ahead) > 0. && to.perp_dot(ahead).abs() < BODY;
                hides.then_some(to.dot(ahead) - BODY)
            };
            others.iter().filter_map(before).fold(free, f32::min)
        });
        self.begin(room);
    }

    fn begin(&mut self, room: [f32; WAYS]) {
        self.room = Some(room);
        let worth = |&angle: &f32| {
            let far = self.reach(angle);
            3. * (far - WHOLE).min(0.) + 0.3 * (far - WHOLE).max(0.) - apart(angle, 0.) / FRAC_PI_2
        };
        let best = (0..WAYS)
            .map(way)
            .max_by(|a, b| worth(a).total_cmp(&worth(b)));
        self.angle = best.unwrap_or(0.);
    }

    /// How far away the lens can stand there. It comes closer before it gets
    /// to a post and goes back slowly behind it.
    fn reach(&self, angle: f32) -> f32 {
        (self.room.iter().flatten().enumerate())
            .map(|(i, free)| free + SLOPE * apart(angle, way(i)))
            .fold(FAR, f32::min)
    }

    fn lens(&self, him: &Figure) -> Option<scene::Camera> {
        let far = self.reach(self.angle);
        if far < NEAR || him.lies {
            return None;
        }
        let out = Vec2::from_angle(him.front + self.angle);
        let eye = (him.at + far * out).extend(him.breast());
        // How far the lens looks aside, so that he stands beside the page,
        // depends on how wide the picture is, and the other way round.
        let (mut aside, mut wide, mut rise) = (0_f32, 0., 0.);
        for _ in 0..3 {
            let depth = far * aside.cos() - BEFORE - STANCE * aside.sin();
            let [low, high, over] =
                [him.low, him.high, him.high + self.over].map(|z| ((z - eye.z) / depth).atan());
            // Without room for all of him his feet are left out, and what is
            // above him before that.
            let high = over.min(low + TALL).max(high);
            let half = 0.5 * (high - low).min(TALL);
            wide = half.tan() * self.aspect;
            rise = high - half;
            aside = (self.across * wide).atan();
        }
        let ahead = Vec2::from_angle(aside).rotate(-out) * rise.cos();
        let to = eye + ahead.extend(rise.sin());
        scene::Camera::new(eye, to, 2. * wide.atan().to_degrees()).ok()
    }

    /// The lens as it was, with the middle of its picture beside the page.
    fn beside(&self, lens: scene::Camera) -> scene::Camera {
        let right = lens.vectors(1, 1)[2].truncate();
        let forward = (lens.forward - self.across * right).normalize();
        scene::Camera { forward, ..lens }
    }
}

#[derive(Default)]
pub(super) struct Pack {
    /// He wants to see the page.
    asked: Option<PackView>,
    mirror: Option<Mirror>,
    /// His eyes, and the way his front looks, in radians from east.
    pub stands: Option<(Vec3, f32)>,
    /// Everybody in the picture.
    pub walks: Vec<Arc<Walk>>,
    /// Who gives what for each of his things, as long as he has these.
    worth: Worth,
    /// The size of the picture for which the book has been unpacked.
    warm: Option<[u32; 2]>,
}

/// What his things are worth to those who live here. It is asked once for the
/// page and again when something has changed.
#[derive(Default)]
struct Worth {
    of: Vec<(At, Thing)>,
    lines: Vec<(At, [&'static str; 2])>,
}

impl Worth {
    /// Whoever pays the most, and whoever would mend it, in a line each.
    fn ask(&mut self, parish: &Parish, kinds: &Kinds) {
        let own = parish.man.things().chain(parish.man.herd());
        let now: Vec<_> = own.map(|(at, thing)| (at, thing.clone())).collect();
        if now == self.of {
            return;
        }
        type Best<'a> = Option<(u32, &'a str)>;
        let mut best: Vec<(At, Best, Best)> = now.iter().map(|(at, _)| (*at, None, None)).collect();
        let near = |house: &&parish::House| {
            let who = house.seller();
            parish.folk.contains_key(who) && !parish.is_dead(who)
        };
        for house in traders().filter(near) {
            let visit = Visit::new(house);
            for it in visit.offers(parish, kinds) {
                let slot = best.iter_mut().find(|(at, ..)| *at == it.at);
                if let (Some((_, best, _)), Some(price), None) = (slot, it.price, it.no)
                    && best.is_none_or(|(most, _)| most < price)
                {
                    *best = Some((price, house.seller()));
                }
            }
            for it in visit.repairs(parish, kinds) {
                let slot = best.iter_mut().find(|(at, ..)| *at == it.at);
                if let (Some((.., best)), Some(price)) = (slot, it.price)
                    && best.is_none_or(|(least, _)| least > price)
                {
                    *best = Some((price, house.seller()));
                }
            }
        }
        let line = |it: Option<(u32, &str)>, does: &str| {
            it.map_or("", |(price, who)| {
                let who = PEOPLE.get(who).map_or("Somebody", |it| it.known());
                kept(format!("{who} {does} for {}.", money::written(price)))
            })
        };
        self.lines = (best.into_iter())
            .map(|(at, buys, mends)| (at, [line(buys, "buys it"), line(mends, "mends it")]))
            .collect();
        self.of = now;
    }

    fn line(&self, at: At) -> [&'static str; 2] {
        let own = self.lines.iter().find(|(own, _)| *own == at);
        own.map_or([""; 2], |(_, lines)| *lines)
    }
}

impl Pack {
    /// The breast of the man on the page, if one is open.
    pub fn looks_at(&self, pose: &Pose) -> Option<Vec3> {
        let him = Figure::of(pose.actors.get(self.mirror.as_ref()?.of)?);
        Some(him.at.extend(him.breast()))
    }
}

impl System for Pack {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        let held = now.parish.man.held.as_ref();
        let Some((thing, kind)) = held.and_then(|it| Some((it, now.kinds.of(it)?))) else {
            return vec![];
        };
        // Food he eats, as eat.rs has it.
        if now.fights() || eat::full(&now.parish.man) {
            return vec![];
        }
        vec![Offer {
            at: now.view.eye,
            reach: 1.,
            line: kept(format!("Put {} into the pack", whose(thing, kind))),
            id: 0,
        }]
    }

    fn take(&mut self, _id: usize, now: &mut Now) -> Result<()> {
        now.parish.man.put_away();
        Ok(())
    }

    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        let view = match key {
            K::KeyI => PackView::START,
            K::KeyJ => PackView::QUESTS,
            _ => return Ok(false),
        };
        let duel = now.bout.as_ref().map(|bout| &bout.duel);
        if duel.is_some_and(|duel| duel.on_guard()) {
            now.say("Not in a fight");
        } else {
            self.asked = (duel.is_none_or(|duel| !duel.down())).then_some(view);
        }
        Ok(true)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        // His hand is wanted for something else. Food goes down before.
        if (now.parish.man.drawn || now.loaded()) && !eat::full(&now.parish.man) {
            now.parish.man.put_away();
        }
        let him = frames.first().map(Figure::of);
        self.stands = him.map(|him| (now.view.eye, him.front));
        if let Some(mirror) = &mut self.mirror
            && let Some(him) = frames.get(mirror.of).map(Figure::of)
        {
            if mirror.room.is_none() {
                let others = frames.iter().enumerate().filter(|(i, _)| *i != mirror.of);
                let others: Vec<_> = others.map(|(_, man)| Figure::of(man).at).collect();
                mirror.look_round(&him, &others, now.floor);
            }
            let torch = now.parish.man.torch.as_ref();
            let torch = mirror.of == 0 && torch.is_some_and(|torch| torch.lit);
            mirror.over = if torch { FLAME } else { 0. };
            now.lens = (mirror.lens(&him)).unwrap_or_else(|| mirror.beside(now.lens));
            // He is looked at for as long as the page is open, and it may
            // open in the middle of a blink. Only a new time moves his face.
            if let Some(walk) = self.walks.get(mirror.of) {
                let his = &mut frames[mirror.of];
                walk.open_eyes(his);
                his.time = his.time.next_up();
            }
        }
        Ok(())
    }
}

/// Where he has it, for the page.
pub(super) fn place(at: At, man: &Man) -> &'static str {
    match at {
        At::Worn(_) => "worn",
        At::Sword | At::Scabbard if man.aside => "beside you",
        At::Sword if !man.drawn => "at your side",
        At::Scabbard => "at your side",
        At::Sword | At::Torch | At::Hand => "in your hand",
        At::Shoulder => "on your shoulder",
        At::Rope => "on the rope",
        At::Pack(_) | At::Beast(_) => "",
    }
}

/// How many of each coin are in a purse, from the farthing on.
fn counts(purse: money::Purse) -> [u16; COINS] {
    let all = serde_json::to_value(purse).and_then(serde_json::from_value::<Vec<u32>>);
    let mut counts = [0; COINS];
    for (n, own) in counts.iter_mut().zip(all.unwrap_or_default()) {
        *n = own.min(u16::MAX.into()) as u16;
    }
    counts
}

impl Living {
    /// The page that he has asked for, once.
    pub(super) fn wants_page(&mut self) -> Option<PackView> {
        let Systems {
            pack, trade, home, ..
        } = &mut self.systems;
        let others = [
            (&mut trade.asked, PackView::TRADE),
            (&mut home.asked, PackView::CHEST),
        ]
        .into_iter()
        .find_map(|(asked, view)| std::mem::take(asked).then_some(view));
        others.or_else(|| pack.asked.take())
    }

    /// What the page shows of one shelf.
    pub fn stock(&self, view: PackView, wait: Option<&'static str>) -> Stock {
        let man = &self.parish.man;
        let today = if view.shelf.has_days() {
            self.today()
        } else {
            Default::default()
        };
        let (who, all) = match view.shelf {
            Shelf::Today => (ME, today.rows()),
            Shelf::Quests => (ME, self.quests(false)),
            Shelf::Done => (ME, self.quests(true)),
            Shelf::Debts => (ME, self.debts()),
            Shelf::Service => (ME, self.trades()),
            Shelf::Skills => (ME, self.skills()),
            shelf if shelf.trades() => self.deals(shelf),
            shelf if shelf.stores() => (ME, self.chest(shelf, wait)),
            shelf => (ME, self.things(shelf, wait)),
        };
        let mut rows = [None; PACK_ROWS];
        let count = all.len().min(u8::MAX.into()) as u8;
        let shown = all.into_iter().skip(view.first.into()).take(view.rows());
        for (row, it) in rows.iter_mut().zip(shown) {
            *row = Some(it);
        }
        Stock {
            who,
            rows,
            count,
            ways: self.ways(view),
            load: kept(format!("{:.1} kg", man.load(&self.kinds))),
            purse: kept(money::written(man.purse.sum())),
            coins: kept(man.purse.told()),
            counts: counts(man.purse),
            day: view.shelf.has_days().then(|| today.heading()),
        }
    }

    /// His own things, and what he could do with them or why he has to wait.
    fn things(&self, shelf: Shelf, wait: Option<&'static str>) -> Vec<PackRow> {
        let (man, kinds) = (&self.parish.man, &self.kinds);
        let row = |it: Item| {
            let act = act(&it, man, kinds);
            let drop = !matches!(it.at, At::Worn(Slot::Braies) | At::Beast(_));
            let (act, drop) = match (wait, drop) {
                (Some(why), _) => (why.into(), String::new()),
                (None, true) => {
                    let them = them(it.kind);
                    (act, format!("Q or right click   Put {them} on the ground"))
                }
                (None, false) => (act, String::new()),
            };
            // Without a use the other line moves up.
            let [first, second] = if act.is_empty() {
                [drop, act]
            } else {
                [act, drop]
            };
            PackRow {
                name: kept(heap(it.thing, it.kind)),
                place: if it.at == At::Sword && wait == Some(LOST) {
                    "on the ground"
                } else if let Some(horse) = Horse::of(&it.kind.id) {
                    self.parish.whereabouts(horse)
                } else {
                    place(it.at, man)
                },
                amount: kilograms(it.thing, it.kind),
                notes: [note(it.thing, it.kind), first, second].map(kept),
                picture: picture(it.thing, it.kind),
                worth: self.systems.pack.worth.line(it.at),
                ..PackRow::default()
            }
        };
        items(man, kinds, shelf).into_iter().map(row).collect()
    }
}

/// The page while it is open.
impl Live {
    /// Both his hands are at the trough, or his sword was struck from them
    /// and lies there still.
    fn waits(&self) -> Option<&'static str> {
        if self.errand.as_ref().is_some_and(bread::Errand::busy) {
            Some(LADEN)
        } else if let Some(why) = (self.living.as_ref()).and_then(|it| full(&it.parish)) {
            Some(why)
        } else {
            let lost = (self.bout.as_ref()).is_some_and(|bout| bout.duel.lost().is_some());
            lost.then_some(LOST)
        }
    }

    pub(in crate::viewer) fn stock(&self, page: Page) -> Option<Stock> {
        let Page::Pack(view) = page else {
            return None;
        };
        Some(self.living.as_ref()?.stock(view, self.waits()))
    }

    /// He chooses a thing on the page.
    pub(in crate::viewer) fn use_thing(&mut self, row: u8) {
        let waits = self.waits();
        if let (Some(Page::Pack(view)), Some(living)) = (self.pause.page(), &mut self.living)
            // He can sell what he has on his shoulder.
            && waits.is_none_or(|why| why == SHOULDER && view.shelf.trades())
        {
            let ready = if view.shelf == Shelf::Service {
                living.choose_trade(row.into())
            } else if view.shelf == Shelf::Quests {
                living.marks_quest(row.into(), true);
                false
            } else if view.shelf.is_told() {
                false
            } else if view.shelf.trades() {
                living.deal(view.shelf, row.into())
            } else if view.shelf.stores() {
                living.store(view.shelf, row.into())
            } else {
                let Living { parish, kinds, .. } = &mut **living;
                handle(&mut parish.man, kinds, view.shelf, row.into()) == Done::Eats
            };
            if ready {
                self.menu_back();
            }
            // Two like things may have become one heap.
            self.scroll_pack(0);
        }
    }

    /// He ticks one of the boxes of a quest.
    pub(in crate::viewer) fn mark_quest(&mut self, row: u8, follows: bool) {
        if let Some(living) = &mut self.living {
            living.marks_quest(row.into(), follows);
        }
    }

    /// He puts one of his things down before his feet.
    pub(in crate::viewer) fn drop_thing(&mut self, row: u8) {
        let free = self.waits().is_none();
        if let (Some(Page::Pack(view)), Some(living), Some(floor)) =
            (self.pause.page(), &mut self.living, &self.footing)
            && free
            && Shelf::THINGS.contains(&view.shelf)
        {
            let man = &mut living.parish.man;
            let at = items(man, &living.kinds, view.shelf)
                .get(usize::from(row))
                .map(|it| it.at)
                .filter(|at| !matches!(at, At::Beast(_)));
            if let (Some(at), Some((eye, front))) = (at, living.systems.pack.stands)
                && let Some(thing) = man.give(at)
            {
                if at == At::Hand {
                    living.systems.eat.meal.let_go();
                }
                living.put_down(thing, floor, eye, front);
            }
            self.scroll_pack(0);
        }
    }

    /// The thing under the pointer goes to the ground with the other button.
    pub(in crate::viewer) fn drop_pointed(&mut self) {
        let over = self.pause_panel().and_then(|panel| panel.hover);
        if self.pause.ready()
            && let Some(Action::Use(row)) = over
        {
            self.drop_thing(row);
        }
    }

    pub(in crate::viewer) fn scroll_pack(&mut self, rows: i8) {
        if let Some(page @ Page::Pack(view)) = self.pause.page()
            && let Some(stock) = self.stock(page)
        {
            self.pause
                .set_page(Page::Pack(view.scroll(rows, stock.count)));
        }
    }

    /// Keys that do more on this page than on the others. True if it was one
    /// of them.
    pub(in crate::viewer) fn pack_key(
        &mut self,
        key: K,
        repeat: bool,
        panel: Panel,
        from: Option<Action>,
        o: &Options,
    ) -> bool {
        let (Page::Pack(view), Some(stock)) = (panel.page, panel.scene.stock) else {
            return false;
        };
        let next = match key {
            // The line below the list says what this does with the thing
            // under the pointer.
            K::Enter if !repeat && self.pause.focus.is_none() => {
                let Some(action) = from else {
                    return false;
                };
                self.activate(action, o);
                return true;
            }
            K::KeyI => {
                if !repeat {
                    self.menu_back();
                }
                return true;
            }
            K::KeyQ => {
                match from.filter(|_| !repeat) {
                    Some(Action::Use(row) | Action::Mark(row, _))
                        if view.shelf == Shelf::Quests =>
                    {
                        self.mark_quest(row, false);
                    }
                    Some(Action::Use(row)) => self.drop_thing(row),
                    _ => {}
                }
                return true;
            }
            K::ArrowLeft | K::ArrowRight => {
                Some((view.beside(key == K::ArrowRight), Action::Use(0)))
            }
            K::ArrowUp | K::ArrowDown => {
                from.and_then(|from| view.step(stock, from, key == K::ArrowDown))
            }
            _ => None,
        };
        if let Some((view, focus)) = next {
            self.pause.set_page(Page::Pack(view));
            self.pause.focus = Some(focus);
        }
        next.is_some()
    }

    /// Whether the pointer is on the picture of him, beside the page.
    pub(in crate::viewer) fn over_him(&self) -> bool {
        self.pause.page().is_some_and(|page| {
            let g = Geometry::of(page, self.chain.output());
            matches!(page, Page::Pack(_))
                && (self.pause.cursor.and_then(|at| self.chain.pixel(at)))
                    .is_some_and(|[x, _]| x >= g.origin[0] + g.size[0])
        })
    }

    /// He turns with the mouse that has hold of him, half a turn for half the
    /// width of the picture.
    pub(in crate::viewer) fn drag_him(&mut self, x: f64) {
        if let (Some(from), Some(living)) = (&mut self.pause.grip, &mut self.living)
            && let Some(mirror) = &mut living.systems.pack.mirror
        {
            let by = x - std::mem::replace(from, x);
            mirror.angle -= TAU * (by / f64::from(self.chain.extent.width)) as f32;
        }
    }

    /// The lens stands before him as long as the page is open. The world does
    /// not go on, so a key turns him in the time of the pictures.
    pub(in crate::viewer) fn show_him(&mut self, o: &Options) {
        let Some(living) = &mut self.living else {
            return;
        };
        let output = self.chain.output();
        let Living {
            parish,
            kinds,
            systems,
            ..
        } = &mut **living;
        let Systems { pack, trade, .. } = systems;
        // The first page opens without a wait, for the book lies ready then.
        if pack.warm != Some(output) {
            pack.warm = Some(output);
            std::thread::spawn(move || book::warm(output));
        }
        if let Some(Page::Pack(view)) = self.pause.page()
            && Shelf::THINGS.contains(&view.shelf)
        {
            pack.worth.ask(parish, kinds);
        }
        let mirror = &mut pack.mirror;
        let page = match self.pause.page() {
            Some(Page::Pack(view)) => Some(view.shelf.trades()),
            _ => None,
        };
        if mirror.is_some() != page.is_some() {
            self.renderer.cut();
            let seller = trade.with.as_ref().filter(|_| page == Some(true));
            *mirror = page.map(|_| Mirror {
                of: seller.map_or(0, |it| it.frame),
                ..Mirror::default()
            });
        }
        if page.is_none() {
            trade.with = None;
        }
        if let Some(mirror) = mirror {
            let [w, h] = output.map(|n| n as f32);
            // The middle of what the page leaves free.
            let ([x, _], [wide, _], _) = book::place(output);
            let beside = (x + wide) as f32 / w;
            (mirror.aspect, mirror.across) = (w / h, beside.min(0.62));
            let seconds = if o.smoke > 0 {
                1. / self.replay_hz
            } else {
                self.clock.elapsed().as_secs_f32().min(0.1)
            };
            mirror.angle += self.pause.turning() * TURN * seconds;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        menu::width,
        people::{Posture, Rigid, seats},
    };
    use std::collections::BTreeMap;

    fn heap(kind: &str, count: u32, whose: Option<&str>) -> Thing {
        Thing {
            count,
            whose: whose.map(str::to_owned),
            ..Thing::new(kind)
        }
    }

    /// One of everything there is, two shirts, and somebody else's hose.
    fn rich(kinds: &Kinds) -> Man {
        let mut man = Man {
            purse: money::Purse::of(163),
            ..Man::default()
        };
        for kind in kinds.iter() {
            man.carry(Thing::new(&kind.id));
        }
        man.carry(heap("linen-shirt", 1, None));
        man.carry(heap("wool-hose", 1, Some("richard")));
        for &on in Shelf::PACK {
            for row in 0..items(&man, kinds, on).len() {
                handle(&mut man, kinds, on, row);
            }
        }
        man
    }

    /// Every single thing he has, wherever it is.
    fn all(man: &Man) -> BTreeMap<(String, u32, Option<String>), u32> {
        let mut sums = BTreeMap::new();
        for (_, it) in man.things() {
            let like = (it.kind.clone(), it.worn.to_bits(), it.whose.clone());
            *sums.entry(like).or_default() += it.count;
        }
        sums
    }

    #[test]
    fn choosing_things_in_any_order_loses_none_of_them() {
        let kinds = Kinds::read().unwrap();
        let mut parish = Parish::begin(&kinds, &[]);
        parish.man = rich(&kinds);
        let (before, load) = (all(&parish.man), parish.man.load(&kinds));
        assert!(before.len() > 14 && !parish.man.worn.is_empty() && parish.man.sword.is_some());
        let (mut seed, mut changes) = (7_u32, 0);
        for _ in 0..5000 {
            seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            let on = Shelf::PACK[(seed >> 8) as usize % 3];
            let count = items(&parish.man, &kinds, on).len();
            let was = parish.man.clone();
            let done = handle(&mut parish.man, &kinds, on, (seed >> 16) as usize % count);
            // One of two like shirts can take the place of the other.
            assert!(done != Done::Nothing || parish.man == was);
            changes += usize::from(done != Done::Nothing);
            let held = parish.man.held.as_ref().and_then(|it| kinds.of(it));
            assert!(done != Done::Eats || held.is_some_and(|kind| kind.meal.is_some()));
            assert_eq!(all(&parish.man), before);
            assert!((parish.man.load(&kinds) - load).abs() < 0.001);
            assert_eq!(parish.man.purse, was.purse);
            parish.check(&kinds).unwrap();
        }
        assert!(changes > 2000);
        // There is no such row.
        let none = handle(&mut parish.man, &kinds, Shelf::Arms, 200);
        assert_eq!(none, Done::Nothing);
    }

    #[test]
    fn a_thing_keeps_its_place_in_the_list_when_he_puts_it_on() {
        let kinds = Kinds::read().unwrap();
        let mut man = Man::default();
        for id in [
            "russet-cote",
            "braies",
            "wool-hose",
            "grey-wool-hose",
            "linen-shirt",
        ] {
            man.carry(Thing::new(id));
        }
        let names = |man: &Man| {
            let all = items(man, &kinds, Shelf::Clothes);
            all.iter().map(|it| it.kind.id.clone()).collect::<Vec<_>>()
        };
        // From the skin outwards.
        let order = [
            "braies",
            "wool-hose",
            "grey-wool-hose",
            "linen-shirt",
            "russet-cote",
        ];
        assert_eq!(names(&man), order);
        for row in [0, 1, 2, 4, 2, 3, 3, 1] {
            assert_eq!(handle(&mut man, &kinds, Shelf::Clothes, row), Done::Changed);
            assert_eq!(names(&man), order);
        }
        assert_eq!(man.worn[&Slot::Hose].kind, "wool-hose");
        assert!(!man.worn.contains_key(&Slot::Shirt));
        // The braies stay on.
        assert_eq!(handle(&mut man, &kinds, Shelf::Clothes, 0), Done::Nothing);
    }

    #[test]
    fn the_page_says_what_a_thing_is_and_what_can_be_done_with_it() {
        let mut it = Living::new(vec!["william".into()], &["short-linen".into()], None).unwrap();
        let man = &mut it.parish.man;
        man.pack.clear();
        man.sword = Some(Thing::new("castile"));
        man.carry(Thing {
            worn: 0.5,
            ..heap("wool-hose", 1, Some("joan"))
        });
        man.carry(heap("loaf", 3, None));
        let page = |it: &Living, shelf, wait| it.stock(PackView { shelf, first: 0 }, wait);
        let clothes = page(&it, Shelf::Clothes, None);
        let [braies, hose] = [0, 1].map(|i| clothes.rows[i].unwrap());
        assert_eq!(
            (braies.place, braies.notes),
            ("worn", ["In good repair.", "The braies stay on.", ""])
        );
        assert_eq!((hose.place, hose.amount), ("", "0.42 kg"));
        let theirs = "In poor repair. It belongs to Joan Brewster.";
        let [down, both] =
            ["it", "them"].map(|it| format!("Q or right click   Put {it} on the ground"));
        assert_eq!(hose.notes, [theirs, "X   Put them on", both.as_str()]);
        assert_eq!((clothes.count, clothes.purse), (3, "9d"));
        assert_eq!(clothes.coins, "two groats and a penny");
        let arms = page(&it, Shelf::Arms, None).rows[0].unwrap();
        assert_eq!(
            (arms.place, arms.notes[1]),
            ("at your side", "X   Put it into the pack")
        );
        let bread = page(&it, Shelf::Rest, None).rows[0].unwrap();
        assert_eq!(
            (bread.name, bread.amount, bread.notes[1]),
            ("Loaf of whole wheat × 3", "2.10 kg", "X   Eat it")
        );
        // With the trough in his hands he can look, and no more. Nor before
        // he has his sword again.
        for (why, at) in [(LADEN, "at your side"), (LOST, "on the ground")] {
            let busy = page(&it, Shelf::Arms, Some(why)).rows[0].unwrap();
            assert_eq!((busy.place, &busy.notes[1..]), (at, &[why, ""][..]));
        }
        // One loaf of the three comes into his hand and gets smaller.
        let Living { parish, kinds, .. } = &mut it;
        let done = handle(&mut parish.man, kinds, Shelf::Rest, 0);
        assert!(done == Done::Eats && parish.man.bite(kinds));
        let rest = page(&it, Shelf::Rest, None);
        let held = rest.rows.iter().flatten().find(|row| !row.place.is_empty());
        let held = held.unwrap();
        assert_eq!(
            (rest.count, held.place, held.amount),
            (2, "in your hand", "0.66 kg")
        );
        assert_eq!(
            held.notes,
            ["Partly eaten.", "X   Put it into the pack", down.as_str()]
        );
        it.parish.man.drawn = true;
        assert_eq!(
            page(&it, Shelf::Arms, None).rows[0].unwrap().place,
            "in your hand"
        );
        let bread = page(&it, Shelf::Rest, None).rows[1].unwrap();
        assert_eq!(bread.notes[1], "Put your sword away first.");
        // A torch goes into his other hand.
        it.parish.man.pack = vec![Thing::new("torch")];
        for does in ["X   Take it in hand", "X   Put it into the pack"] {
            assert_eq!(page(&it, Shelf::Rest, None).rows[0].unwrap().notes[1], does);
            let Living { parish, kinds, .. } = &mut it;
            handle(&mut parish.man, kinds, Shelf::Rest, 0);
        }
        assert_eq!(it.parish.man.pack, [Thing::new("torch")]);
        assert_eq!(the("The sword from Castile"), "the sword from Castile");
    }

    #[test]
    fn a_thing_that_is_used_up_does_not_need_repair() {
        let kinds = Kinds::read().unwrap();
        for (id, worn, says) in [
            ("torch", 0., "New."),
            ("torch", 0.5, "Partly used up."),
            ("stump", 0., "Worthless."),
            ("loaf", 0.5, "Partly eaten."),
            ("sickle", 0.5, "In poor repair."),
        ] {
            let thing = Thing {
                worn,
                ..Thing::new(id)
            };
            assert_eq!(state(&thing, kinds.get(id).unwrap()), says, "{id}");
        }
    }

    #[test]
    fn no_line_about_a_thing_is_too_long_for_the_page() {
        let kinds = Kinds::read().unwrap();
        let Some(_) = width("", 17.) else {
            return;
        };
        let wide = |text: &str, size| width(text, size).unwrap();
        for kind in kinds.iter() {
            let places: &[&str] = match kind.sort {
                Sort::Clothes | Sort::Armour => &["worn"],
                Sort::Sword | Sort::Scabbard | Sort::Fire => &["at your side", "in your hand"],
                Sort::Wood => &["on your shoulder"],
                _ => &[""],
            };
            let name = format!("{} × 9", kind.name);
            for place in places {
                let line = wide(&name, 18.) + wide(place, 16.);
                assert!(line < 385., "{name:?} runs into {place:?}");
            }
            // Whatever he has in its place.
            for old in kinds.iter().filter(|old| old.sort == kind.sort) {
                let mut man = Man::default();
                man.carry(Thing::new(&old.id));
                man.use_from_pack(0, &kinds);
                let thing = Thing::new(&kind.id);
                let at = At::Pack(0);
                let act = act(
                    &Item {
                        at,
                        thing: &thing,
                        kind,
                    },
                    &man,
                    &kinds,
                );
                assert!(wide(&act, 17.) < 482., "{act:?} is too long");
            }
        }
        // A horse belongs to whoever has it. Everything else can be anybody's.
        let owns =
            |kind: &Kind, id: &str| Horse::of(&kind.id).is_none_or(|horse| horse.whose == id);
        for (kind, id) in kinds
            .iter()
            .flat_map(|kind| PEOPLE.keys().map(move |id| (kind, id)))
            .filter(|(kind, id)| owns(kind, id))
        {
            for worn in [0., 0.3, 0.7, 1.] {
                let thing = Thing {
                    worn,
                    ..heap(&kind.id, 1, Some(id))
                };
                let state = note(&thing, kind);
                assert!(wide(&state, 17.) < 482., "{state:?} is too long");
            }
        }
    }

    fn standing() -> Figure {
        let frame = Frame {
            time: 0.,
            root: Vec3::new(3., -2., 0.4),
            facing: Some(glam::Quat::from_rotation_z(0.8)),
            joints: [Rigid::ID; crate::people::JOINTS],
            press: None,
            bath: None,
            again: false,
        };
        Figure::of(&frame)
    }

    #[test]
    fn the_lens_keeps_to_the_room_there_is_and_never_jumps() {
        let open = [9.; WAYS];
        let mut mirror = Mirror::default();
        mirror.begin(open);
        assert_eq!((mirror.angle, mirror.reach(1.)), (0., FAR));
        // A wall close in front of him, and a post at his left.
        let room = std::array::from_fn(|i| match apart(way(i), 0.) {
            ..0.6 => 0.5,
            _ if apart(way(i), 1.8) < 0.1 => 1.1,
            _ => 3.,
        });
        mirror.begin(room);
        assert!((0.6..1.9).contains(&apart(mirror.angle, 0.)));
        assert!(mirror.reach(mirror.angle) > WHOLE);
        let step = 0.01;
        for k in 0..=700 {
            let angle = k as f32 * step;
            let here = mirror.reach(angle);
            assert!((mirror.reach(angle + step) - here).abs() < SLOPE * step + 1e-4);
            assert!((mirror.reach(angle + TAU) - here).abs() < 1e-3);
        }
        for (i, free) in room.into_iter().enumerate() {
            assert!(mirror.reach(way(i)) <= free + 1e-5);
        }
        mirror.angle = 0.;
        assert!(mirror.lens(&standing()).is_none());
    }

    #[test]
    fn whoever_lies_is_seen_as_before_but_beside_the_page() {
        let mirror = Mirror {
            room: Some([9.; WAYS]),
            aspect: 16. / 9.,
            across: 0.5,
            ..Mirror::default()
        };
        let walk = crate::people::tests::level(0.);
        let bed = seats().iter().find(|seat| seat.bed.is_some()).unwrap();
        for (laid, lies) in [(0., false), (1., true)] {
            let mut frame = walk.sample(0.);
            let posture = Posture {
                down: 1.,
                laid,
                rises: 0.,
                asleep: 0.,
            };
            walk.rest(&mut frame, bed, posture);
            assert_eq!(mirror.lens(&Figure::of(&frame)).is_none(), lies);
        }
        let before = scene::Camera::new(Vec3::new(2., 2., 2.), Vec3::ZERO, 70.).unwrap();
        let lens = mirror.beside(before);
        let [_, ahead, right, _] = lens.vectors(1920, 1080);
        let on = |axis: glam::Vec4| before.forward.dot(axis.truncate());
        let x = on(right) / (on(ahead) * right.length_squared());
        assert!((x - 0.5).abs() < 0.03 && lens.eye == before.eye, "{x}");
    }

    #[test]
    fn he_stands_whole_beside_the_page_in_every_window() {
        let him = standing();
        for [w, h] in [
            [1280_u32, 720_u32],
            [1920, 1200],
            [2560, 1440],
            [3440, 1440],
        ] {
            let ([x, _], [wide, _], _) = book::place([w, h]);
            let page = (x + wide) as f32 / w as f32;
            for free in [9., 3., 2.3] {
                for angle in [0., 1., 3., 5.] {
                    let mut mirror = Mirror {
                        of: 0,
                        angle,
                        room: Some([free; WAYS]),
                        aspect: w as f32 / h as f32,
                        across: page,
                        over: 0.,
                    };
                    let without = mirror.lens(&him).unwrap();
                    mirror.over = FLAME;
                    let with = mirror.lens(&him).unwrap();
                    for (lens, torch) in [(without, false), (with, true)] {
                        let [eye, ahead, right, up] = lens.vectors(w, h);
                        // Metres above the ground, to his side, and to the lens.
                        let seen = |z: f32, aside: f32, near: f32| {
                            let out = Vec2::from_angle(him.front + angle);
                            let at = him.at + out * near + out.perp() * aside;
                            let to = at.extend(0.4 + z).extend(1.) - eye;
                            let on = |axis: glam::Vec4| {
                                to.dot(axis) / (to.dot(ahead) * axis.length_squared())
                            };
                            (0.5 + 0.5 * on(right), 0.5 - 0.5 * on(up))
                        };
                        // A helmet, elbows and toes.
                        for (z, width, near) in [(1.79, 0.1, 0.1), (1.1, 0.35, 0.), (0., 0.2, 0.22)]
                        {
                            for aside in [-width, width] {
                                let (x, y) = seen(z, aside, near);
                                assert!((page..1.).contains(&x), "{x} beside a page to {page}");
                                assert!((0. ..1.).contains(&y), "{y} for {z} at {free} m");
                            }
                        }
                        let (x, _) = seen(1., 0., 0.);
                        assert!((x - 0.5 * (1. + page)).abs() < 0.02, "{x}");
                        let (_, y) = seen(1.98, 0.3, 0.35);
                        assert!((0. ..1.).contains(&y) == (torch && free > 2.5), "{y}");
                    }
                }
            }
        }
    }

    /// How the book looks with what is his at the start, and with much more.
    #[test]
    #[ignore = "draws every page into out/book/pages, to look at them"]
    fn draw_the_book() -> Result<()> {
        let folder = std::path::Path::new("out/book/pages");
        std::fs::create_dir_all(folder)?;
        let men = ["william", "nicholas"].map(str::to_owned);
        let items = [
            "short-linen",
            "linen-shirt",
            "wool-hose-right",
            "wool-hose-left",
        ];
        let items: Vec<_> = items
            .into_iter()
            .chain(["laced-boot-right", "laced-boot-left"])
            .map(str::to_owned)
            .collect();
        let mut it = Living::new(men.to_vec(), &items, None)?;
        it.parish.now = parish::Moment::at(
            parish::Date {
                year: 1368,
                month: 9,
                day: 6,
            },
            9.5,
        );
        let man = &mut it.parish.man;
        for (kind, worn, count) in [
            ("blue-cote", 0.5, 1),
            ("grey-hood", 0.8, 1),
            ("loaf", 0., 3),
            ("cheese", 0.5, 1),
            ("sickle", 0.65, 1),
            ("hatchet", 0.2, 1),
            ("mail-shirt", 0.7, 1),
            ("forfeit", 0.9, 1),
            ("long", 0., 1),
            ("yarrow", 0., 2),
            ("strange-yarrow-dry", 0., 1),
            ("clay-pot", 0., 1),
            ("lantern", 0., 1),
            ("shoes", 0.9, 1),
        ] {
            man.carry(Thing {
                worn,
                count,
                ..Thing::new(kind)
            });
        }
        man.purse = money::Purse::of(163);
        // He has done all that there was to do in Spain and a part at home.
        for id in "adam-bout camp-after take-pay lie-down camp-morning fetch-water camp-stephen \
                   camp-cart march home-richard home-margaret home-table first-night first-work"
            .split_whitespace()
        {
            it.parish.has_had(id);
        }
        let new = parish::favour::Promise {
            who: "maud".into(),
            since: it.parish.now,
            step: 0,
            done: 0,
            ways: vec![],
        };
        it.parish.favours.taken.insert("faggots".into(), new);
        it.parish.folk.insert(
            "nicholas".into(),
            parish::Person {
                at: [0.; 2],
                faces: [1., 0.],
                place: "smithy".into(),
                does: Some(parish::Act::Work),
                called: None,
            },
        );
        it.systems.pack.worth.ask(&it.parish, &it.kinds);
        trade::tests::visits(&mut it, "nicholas");
        // The smallest window and the largest, and the usual one last.
        for output in [[1280, 720], [3840, 2160], [2560, 1440]] {
            let begun = std::time::Instant::now();
            book::warm(output);
            println!("{output:?} unpacked in {:?}", begun.elapsed());
            for &shelf in [Shelf::PACK, Shelf::TRADE, Shelf::CHEST].concat().iter() {
                for row in [None, Some(0), Some(3)] {
                    let view = PackView { shelf, first: 0 };
                    let begun = std::time::Instant::now();
                    let stock = it.stock(view, None);
                    let asked = begun.elapsed();
                    let (pixels, rect) =
                        book::raster(view, Some(stock), row.map(Action::Use), output)?;
                    let name = format!(
                        "{}-{shelf:?}-{}",
                        output[1],
                        row.map_or("plain".into(), |row| row.to_string())
                    );
                    println!(
                        "{name}: asked in {asked:?}, drawn in {:?}",
                        begun.elapsed() - asked
                    );
                    let file = std::fs::File::create(folder.join(name + ".png"))?;
                    let mut png = png::Encoder::new(file, rect.x, rect.y);
                    png.set_color(png::ColorType::Rgba);
                    png.set_compression(png::Compression::Fast);
                    png.write_header()?
                        .write_image_data(bytemuck::cast_slice(&pixels))?;
                }
            }
        }
        Ok(())
    }
}
