//! What he has on him, and the page that shows it (`menu::pack`). The world
//! stands still behind this page as behind every other. Nothing can happen to
//! him while he reads, and a slow reader does not get hungrier than a fast
//! one.
use super::*;
use crate::{
    menu::{Action, Geometry, PACK_ROWS, PackRow, PackView, Page, Panel, Shelf, Stock},
    parish::{Kind, Man, Slot, Sort, Thing, money},
    people::joint,
};
use glam::Vec2;
use legend::kept;
use std::{
    collections::BTreeMap,
    f32::consts::{FRAC_PI_2, TAU},
    sync::LazyLock,
};

/// Radians a second at which a key turns him.
const TURN: f32 = 2.2;
/// Directions in which the lens looks for room, all round him.
const WAYS: usize = 72;
/// The lens stands this far from him, or as far as there is room. All of him
/// fits into the picture from `WHOLE` on. Nearer than `NEAR` it is no use.
const FAR: f32 = 4.2;
const WHOLE: f32 = 2.3;
const NEAR: f32 = 0.9;
/// So much nearer to the lens than he is are his toes and his hands.
const BEFORE: f32 = 0.25;
/// How far its way has to be clear on all sides, in metres.
const RADIUS: f32 = 0.12;
/// Metres that it may come closer for each radian it goes round.
const SLOPE: f32 = 2.2;
/// Radians from the lower to the upper edge of the picture, at the most.
const TALL: f32 = 0.93;

/// Where he has a thing.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum At {
    Worn(Slot),
    Sword,
    Scabbard,
    Torch,
    Pack(usize),
}

struct Item<'a> {
    at: At,
    thing: &'a Thing,
    kind: &'a Kind,
}

/// The shelf of the page on which a thing lies.
fn shelf(sort: Sort) -> Shelf {
    match sort {
        Sort::Clothes => Shelf::Clothes,
        Sort::Armour | Sort::Sword | Sort::Scabbard => Shelf::Arms,
        Sort::Fire | Sort::Food | Sort::Drink | Sort::Tool | Sort::Goods => Shelf::Rest,
    }
}

/// Everything of his on one shelf. Clothes and armour go from the skin
/// outwards. Whether he wears a thing does not change its place.
fn items<'a>(man: &'a Man, kinds: &'a Kinds, on: Shelf) -> Vec<Item<'a>> {
    let worn = (man.worn.iter()).map(|(slot, thing)| (At::Worn(*slot), thing));
    let side = [
        (At::Sword, &man.sword),
        (At::Scabbard, &man.scabbard),
        (At::Torch, &man.torch),
    ]
    .into_iter()
    .filter_map(|(at, thing)| Some((at, thing.as_ref()?)));
    let pack = (man.pack.iter().enumerate()).map(|(i, thing)| (At::Pack(i), thing));
    let mut all: Vec<_> = (worn.chain(side).chain(pack))
        .filter_map(|(at, thing)| {
            let kind = kinds.of(thing)?;
            (shelf(kind.sort) == on).then_some(Item { at, thing, kind })
        })
        .collect();
    let place = |it: &Item<'a>| {
        let kind = it.kind;
        let away = matches!(it.at, At::Pack(_));
        let whose = it.thing.whose.as_deref();
        (kind.slot, kind.sort as u8, kind.name.as_str(), whose, away)
    };
    all.sort_by(|a, b| (place(a).cmp(&place(b))).then(a.thing.worn.total_cmp(&b.thing.worn)));
    all
}

/// "the brown wool hose", inside a sentence.
fn the(name: &str) -> String {
    let name = name.strip_prefix("The ").unwrap_or(name);
    let mut letters = name.chars();
    let first = letters.next().map(|c| c.to_lowercase().to_string());
    format!("the {}{}", first.unwrap_or_default(), letters.as_str())
}

/// What everybody is called, by the short name in the files.
static NAMES: LazyLock<BTreeMap<String, String>> = LazyLock::new(|| {
    #[derive(serde::Deserialize)]
    struct Person {
        id: String,
        name: String,
    }
    #[derive(serde::Deserialize)]
    struct Story {
        people: Vec<Person>,
        outsiders: Vec<Person>,
    }
    let story = include_str!("../../../assets/story/residents.json");
    let story: Story = serde_json::from_str(story).expect("the people of the story");
    let all = story.people.into_iter().chain(story.outsiders);
    all.map(|p| (p.id, p.name)).collect()
});

fn state(it: &Item) -> String {
    // "Worn" would be taken for what he has on.
    let word = match (it.kind.sort, it.thing.worn) {
        (Sort::Food, 0.) => "Whole.",
        (Sort::Food, _) => "Partly eaten.",
        (Sort::Drink, 0.) => "Full.",
        (Sort::Drink, _) => "Partly drunk.",
        (_, ..0.1) => "In good repair.",
        (_, ..0.4) => "In fair repair.",
        (_, ..0.75) => "In poor repair.",
        _ => "In bad repair.",
    };
    let Some(id) = &it.thing.whose else {
        return word.into();
    };
    let owner = NAMES.get(id).map_or("somebody else", String::as_str);
    // The line has no room for the longest names with their village.
    let owner = match owner.split_once(" of ") {
        Some((short, _)) if owner.len() > 30 => short,
        _ => owner,
    };
    format!("{word} It belongs to {owner}.")
}

/// What X does with it. Nothing if there is nothing to do here.
fn act(it: &Item, man: &Man, kinds: &Kinds) -> String {
    let pair = |slot| matches!(slot, Slot::Hose | Slot::Boots | Slot::Gauntlets);
    let them = |slot| if pair(slot) { "them" } else { "it" };
    let instead = |of: Option<&Thing>| {
        of.and_then(|thing| kinds.of(thing))
            .map_or(String::new(), |kind| {
                format!(" instead of {}", the(&kind.name))
            })
    };
    let does = match (it.at, it.kind.slot, it.kind.sort) {
        (At::Worn(Slot::Braies), ..) => return "The braies stay on.".into(),
        (At::Worn(slot), ..) => format!("Take {} off", them(slot)),
        (At::Sword | At::Scabbard, ..) => "Put it into the pack".into(),
        (At::Pack(_), Some(slot), _) => {
            let old = instead(man.worn.get(&slot));
            format!("Put {} on{old}", them(slot))
        }
        (At::Pack(_), _, Sort::Sword) => format!("Gird it on{}", instead(man.sword.as_ref())),
        (At::Pack(_), _, Sort::Scabbard) => {
            let old = instead(man.scabbard.as_ref());
            format!("Hang it at your side{old}")
        }
        _ => return String::new(),
    };
    format!("X   {does}")
}

/// He puts it on, takes it off or girds it, whichever there is to do.
fn handle(man: &mut Man, kinds: &Kinds, on: Shelf, row: usize) -> bool {
    let Some((at, sort)) = items(man, kinds, on)
        .get(row)
        .map(|it| (it.at, it.kind.sort))
    else {
        return false;
    };
    match at {
        At::Worn(slot) => man.pack_up(crate::parish::At::Worn(slot)),
        At::Sword => man.pack_up(crate::parish::At::Sword),
        At::Scabbard => man.pack_up(crate::parish::At::Scabbard),
        // L takes a torch in hand.
        At::Torch => false,
        At::Pack(i) => sort != Sort::Fire && man.use_from_pack(i, kinds),
    }
}

/// The room that somebody takes up, sitting or standing.
struct Figure {
    at: Vec2,
    /// The way his front looks, in radians from east.
    front: f32,
    /// A little below his soles and above his hair.
    low: f32,
    high: f32,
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
        }
    }

    /// Where the lens looks from: the height of his breast.
    fn breast(&self) -> f32 {
        self.low + 0.62 * (self.high - self.low)
    }
}

/// The lens that shows him while the page is open. It goes round him. He
/// himself does not move, nor do the light, his sword and his clothes.
#[derive(Default)]
struct Mirror {
    /// Radians from his front, against the clock as seen from above.
    angle: f32,
    /// Metres of room in each direction.
    room: Option<[f32; WAYS]>,
    /// Width by height of the picture, and where he stands in it, from its
    /// middle to its right edge.
    aspect: f32,
    across: f32,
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
    /// before him, or beside him if there is a wall in front.
    fn look_round(&mut self, him: &Figure, floor: &Footing) {
        let from = him.at.extend(him.breast());
        let room = std::array::from_fn(|i| {
            let to = Vec2::from_angle(him.front + way(i)) * FAR;
            floor.camera_distance(from, from + to.extend(0.), RADIUS)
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
        if far < NEAR {
            return None;
        }
        let out = Vec2::from_angle(him.front + self.angle);
        let eye = (him.at + far * out).extend(him.breast());
        // How far the lens looks aside, so that he stands beside the page,
        // depends on how wide the picture is, and the other way round.
        let (mut aside, mut wide, mut rise) = (0_f32, 0., 0.);
        for _ in 0..3 {
            let depth = far * aside.cos() - BEFORE;
            let [low, high] = [him.low, him.high].map(|z| ((z - eye.z) / depth).atan());
            // Without room for all of him his feet are left out.
            let half = 0.5 * (high - low).min(TALL);
            wide = half.tan() * self.aspect;
            rise = high - half;
            aside = (self.across * wide).atan();
        }
        let ahead = Vec2::from_angle(aside).rotate(-out) * rise.cos();
        let to = eye + ahead.extend(rise.sin());
        scene::Camera::new(eye, to, 2. * wide.atan().to_degrees()).ok()
    }
}

#[derive(Default)]
pub(super) struct Pack {
    /// He wants to see the page.
    asked: bool,
    mirror: Option<Mirror>,
}

impl System for Pack {
    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        if key != K::KeyI {
            return Ok(false);
        }
        let duel = now.bout.as_ref().map(|bout| &bout.duel);
        if duel.is_some_and(|duel| duel.on_guard()) {
            now.say("Not in a fight");
        } else {
            self.asked = duel.is_none_or(|duel| !duel.down());
        }
        Ok(true)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        if let (Some(mirror), Some(him)) = (&mut self.mirror, frames.first()) {
            let him = Figure::of(him);
            if mirror.room.is_none() {
                mirror.look_round(&him, now.floor);
            }
            now.lens = mirror.lens(&him).unwrap_or(now.lens);
        }
        Ok(())
    }
}

impl Living {
    /// He has pressed the key for his pack, once.
    pub(super) fn wants_pack(&mut self) -> bool {
        std::mem::take(&mut self.systems.pack.asked)
    }

    /// What the page shows of his things, and what he could do with them.
    pub fn stock(&self, view: PackView, hands: bool) -> Stock {
        let (man, kinds) = (&self.parish.man, &self.kinds);
        let all = items(man, kinds, view.shelf);
        let mut rows = [None; PACK_ROWS];
        for (row, it) in rows.iter_mut().zip(all.iter().skip(view.first.into())) {
            let act = act(it, man, kinds);
            let act = if hands || act.is_empty() {
                act
            } else {
                "Set the trough down first.".into()
            };
            let name = match it.thing.count {
                1 => it.kind.name.clone(),
                n => format!("{} × {n}", it.kind.name),
            };
            *row = Some(PackRow {
                name: kept(name),
                place: match it.at {
                    At::Worn(_) => "worn",
                    At::Sword if !man.drawn => "at your side",
                    At::Scabbard => "at your side",
                    At::Sword | At::Torch => "in your hand",
                    At::Pack(_) => "",
                },
                weight: kept(format!(
                    "{:.2} kg",
                    it.kind.kilograms * it.thing.count as f32
                )),
                notes: [state(it), act].map(kept),
            });
        }
        Stock {
            rows,
            count: all.len().min(u8::MAX.into()) as u8,
            load: kept(format!("{:.1} kg", man.load(kinds))),
            purse: kept(money::written(man.purse.sum())),
            coins: kept(man.purse.told()),
        }
    }
}

/// The page while it is open.
impl Live {
    fn hands_free(&self) -> bool {
        !self.errand.as_ref().is_some_and(bread::Errand::busy)
    }

    pub(in crate::viewer) fn stock(&self, page: Page) -> Option<Stock> {
        let Page::Pack(view) = page else {
            return None;
        };
        Some(self.living.as_ref()?.stock(view, self.hands_free()))
    }

    /// He chooses a thing on the page.
    pub(in crate::viewer) fn use_thing(&mut self, row: u8) {
        let hands = self.hands_free();
        if let (Some(Page::Pack(view)), Some(living)) = (self.pause.page(), &mut self.living)
            && hands
        {
            let Living { parish, kinds, .. } = &mut **living;
            handle(&mut parish.man, kinds, view.shelf, row.into());
            // Two like things may have become one heap.
            self.scroll_pack(0);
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
        let g = Geometry::new(self.chain.output());
        matches!(self.pause.page(), Some(Page::Pack(_)))
            && (self.pause.cursor.and_then(|at| self.chain.pixel(at)))
                .is_some_and(|[x, _]| x >= g.origin[0] + g.size[0])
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
        let mirror = &mut living.systems.pack.mirror;
        let open = matches!(self.pause.page(), Some(Page::Pack(_)));
        if mirror.is_some() != open {
            self.renderer.cut();
            *mirror = open.then(Mirror::default);
        }
        if let Some(mirror) = mirror {
            let output = self.chain.output();
            let [w, h] = output.map(|n| n as f32);
            // The middle of what the page leaves free.
            let g = Geometry::new(output);
            let beside = (g.origin[0] + g.size[0]) as f32 / w;
            (mirror.aspect, mirror.across) = (w / h, beside.min(0.6));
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
    use crate::{menu::width, people::Rigid};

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
        for on in Shelf::ALL {
            for row in 0..items(&man, kinds, on).len() {
                handle(&mut man, kinds, on, row);
            }
        }
        man
    }

    /// Every single thing he has, wherever it is.
    fn all(man: &Man) -> BTreeMap<(String, u32, Option<String>), u32> {
        let mut sums = BTreeMap::new();
        let things = (man.worn.values())
            .chain(&man.pack)
            .chain(&man.sword)
            .chain(&man.scabbard)
            .chain(&man.torch);
        for it in things {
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
            let on = Shelf::ALL[(seed >> 8) as usize % 3];
            let count = items(&parish.man, &kinds, on).len();
            let was = parish.man.clone();
            let done = handle(&mut parish.man, &kinds, on, (seed >> 16) as usize % count);
            // One of two like shirts can take the place of the other.
            assert!(done || parish.man == was);
            changes += usize::from(done);
            assert_eq!(all(&parish.man), before);
            assert!((parish.man.load(&kinds) - load).abs() < 0.001);
            assert_eq!(parish.man.purse, was.purse);
            parish.check(&kinds).unwrap();
        }
        assert!(changes > 2000);
        // There is no such row.
        assert!(!handle(&mut parish.man, &kinds, Shelf::Arms, 200));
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
            assert!(handle(&mut man, &kinds, Shelf::Clothes, row));
            assert_eq!(names(&man), order);
        }
        assert_eq!(man.worn[&Slot::Hose].kind, "wool-hose");
        assert!(!man.worn.contains_key(&Slot::Shirt));
        // The braies stay on.
        assert!(!handle(&mut man, &kinds, Shelf::Clothes, 0));
    }

    #[test]
    fn the_page_says_what_a_thing_is_and_what_can_be_done_with_it() {
        let mut it = Living::new(vec!["william".into()], &["short-linen".into()], None).unwrap();
        let man = &mut it.parish.man;
        man.sword = Some(Thing::new("castile"));
        man.carry(Thing {
            worn: 0.5,
            ..heap("wool-hose", 1, Some("joan"))
        });
        man.carry(heap("loaf", 3, None));
        let page = |it: &Living, shelf, hands| it.stock(PackView { shelf, first: 0 }, hands);
        let clothes = page(&it, Shelf::Clothes, true);
        let [braies, hose] = [0, 1].map(|i| clothes.rows[i].unwrap());
        assert_eq!(
            (braies.place, braies.notes[1]),
            ("worn", "The braies stay on.")
        );
        assert_eq!((hose.place, hose.weight), ("", "0.42 kg"));
        let theirs = "In poor repair. It belongs to Joan Brewster.";
        assert_eq!(hose.notes, [theirs, "X   Put them on"]);
        assert_eq!((clothes.count, clothes.purse), (2, "9d"));
        assert_eq!(clothes.coins, "two groats and a penny");
        let arms = page(&it, Shelf::Arms, true).rows[0].unwrap();
        assert_eq!(
            (arms.place, arms.notes[1]),
            ("at your side", "X   Put it into the pack")
        );
        let bread = page(&it, Shelf::Rest, true).rows[0].unwrap();
        assert_eq!(
            (bread.name, bread.weight),
            ("Loaf of whole wheat × 3", "2.10 kg")
        );
        // With the trough in his hands he can look, and no more.
        let busy = page(&it, Shelf::Arms, false).rows[0].unwrap();
        assert_eq!(busy.notes[1], "Set the trough down first.");
        it.parish.man.drawn = true;
        assert_eq!(
            page(&it, Shelf::Arms, true).rows[0].unwrap().place,
            "in your hand"
        );
        assert_eq!(the("The sword from Castile"), "the sword from Castile");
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
        let kind = kinds.get("whetstone").unwrap();
        for id in NAMES.keys() {
            let thing = Thing {
                worn: 1.,
                ..heap("whetstone", 1, Some(id))
            };
            let state = state(&Item {
                at: At::Pack(0),
                thing: &thing,
                kind,
            });
            assert!(wide(&state, 17.) < 482., "{state:?} is too long");
        }
    }

    fn standing() -> Figure {
        let frame = Frame {
            time: 0.,
            root: Vec3::new(3., -2., 0.4),
            facing: Some(glam::Quat::from_rotation_z(0.8)),
            joints: [Rigid::ID; crate::people::JOINTS],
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
    fn he_stands_whole_beside_the_page_in_every_window() {
        let him = standing();
        for [w, h] in [
            [1280_u32, 720_u32],
            [1920, 1200],
            [2560, 1440],
            [3440, 1440],
        ] {
            let g = Geometry::new([w, h]);
            let page = (g.origin[0] + g.size[0]) as f32 / w as f32;
            for free in [9., 3., 2.3] {
                for angle in [0., 1., 3., 5.] {
                    let mirror = Mirror {
                        angle,
                        room: Some([free; WAYS]),
                        aspect: w as f32 / h as f32,
                        across: page,
                    };
                    let lens = mirror.lens(&him).unwrap();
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
                    for (z, width, near) in [(1.79, 0.1, 0.1), (1.1, 0.35, 0.), (0., 0.2, 0.22)] {
                        for aside in [-width, width] {
                            let (x, y) = seen(z, aside, near);
                            assert!((page..1.).contains(&x), "{x} beside a page to {page}");
                            assert!((0. ..1.).contains(&y), "{y} for {z} at {free} m");
                        }
                    }
                    let (x, _) = seen(1., 0., 0.);
                    assert!((x - 0.5 * (1. + page)).abs() < 0.02, "{x}");
                }
            }
        }
    }
}
