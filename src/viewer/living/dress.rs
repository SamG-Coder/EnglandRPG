//! Clothes and armour that somebody puts on and takes off. The state says
//! what everybody wears, and he is shown in it.
use super::*;
use crate::{
    combat::Burden,
    parish::{Kind, Slot, Sort},
    people::{self, Actor, Walk},
};
use std::sync::Arc;

/// Seconds in which his arms get most of the way back when he has taken off
/// something thick.
const EASE: f32 = 0.18;

/// So many metres away somebody in a crowd gets the form for a closer look, and
/// so many he keeps it, as he looks in a picture 60 degrees wide.
const CLOSE: [f32; 2] = [7., 8.];

/// Somebody with everything that was fitted to him.
struct Fitted {
    who: String,
    items: Vec<Item>,
    walk: Arc<Walk>,
    /// How much farther his arms stand off for the sake of each item, and how
    /// much farther they do now.
    wide: Vec<f32>,
    room: f32,
    /// The items of every piece of his armour, one bit for each, and its
    /// weight.
    armour: Vec<(u32, Burden)>,
}

struct Item {
    /// The things that it shows, with the place where each is worn. No thing
    /// stands for his body, or for what was fitted before it had a name.
    kinds: Vec<(Slot, String)>,
    /// Whether he wears it at the start.
    worn: bool,
    /// The same thing was fitted to him twice. One shows where a girdle goes
    /// round the shirt alone and gathers it, the other everywhere else.
    gathered: Option<bool>,
}

impl Fitted {
    fn new(who: &str, actor: &Actor, kinds: &Kinds) -> Self {
        let items = actor.items.iter().enumerate().map(|(bit, name)| {
            let shows = |kind: &&Kind| kind.shown.contains(name) || kind.belted.contains(name);
            let kinds: Vec<_> = kinds.iter().filter(shows).collect();
            let twice = kinds.iter().find(|kind| !kind.belted.is_empty());
            Item {
                gathered: twice.map(|kind| kind.belted.contains(name)),
                kinds: (kinds.iter())
                    .filter_map(|k| Some((k.slot?, k.id.clone())))
                    .collect(),
                worn: actor.dress >> bit & 1 != 0,
            }
        });
        Self {
            who: who.into(),
            items: items.collect(),
            walk: actor.walk.clone(),
            wide: actor.wide.clone(),
            room: 0.,
            armour: (kinds.iter().filter(|kind| kind.sort == Sort::Armour))
                .map(|kind| (shown(kind, &actor.items), weight(kind)))
                .collect(),
        }
    }

    /// Let his arms make room for what he wears now. They go out at once,
    /// with the coat, and come back slowly when it is off.
    fn make_room(&mut self, dress: u32, dt: f32) {
        let goal = people::room(&self.wide, dress);
        self.room = goal + (self.room - goal).max(0.) * (-dt / EASE).exp();
        self.walk.make_room(self.room);
    }

    /// What the armour weighs that he has on.
    fn burden(&self, dress: u32) -> Burden {
        let on = self.armour.iter().filter(|(items, _)| dress & items != 0);
        on.map(|(_, burden)| *burden).sum()
    }

    /// Whether his girdle goes round the shirt alone, of what he has on.
    fn gathers(&self, on: impl Fn(&Item) -> bool) -> bool {
        let over = |slot: Slot| {
            use Slot::*;
            matches!(slot, Aketon | Mail | Plates | Cote)
        };
        let any = |so: &dyn Fn(Slot) -> bool| {
            let mut worn = self.items.iter().filter(|item| on(item));
            worn.any(|item| item.kinds.iter().any(|(slot, _)| so(*slot)))
        };
        let fitted = self.items.iter().any(|item| item.gathered == Some(true));
        fitted && any(&|slot| slot == Slot::Girdle) && !any(&over)
    }

    /// One bit for each item that he has on.
    fn dress(&self, on: impl Fn(&Item) -> bool) -> u32 {
        (self.items.iter().enumerate())
            .map(|(bit, item)| u32::from(on(item)) << bit)
            .sum()
    }
}

/// The items that show a thing of this kind, one bit for each.
fn shown(kind: &Kind, items: &[String]) -> u32 {
    let names = items.iter().enumerate();
    names
        .map(|(bit, name)| u32::from(kind.shown.contains(name)) << bit)
        .sum()
}

/// Only a helmet weighs on his head.
fn weight(kind: &Kind) -> Burden {
    let (trunk, head) = match kind.slot {
        Some(Slot::Helmet) => (0., kind.kilograms),
        _ => (kind.kilograms, 0.),
    };
    Burden { trunk, head }
}

#[derive(Default)]
pub(super) struct Dress {
    /// The player first.
    men: Vec<Fitted>,
    /// What everybody wears, and what he is seen in.
    worn: Vec<u32>,
    seen: Vec<u32>,
    close: Vec<Close>,
}

/// What shows of somebody in a crowd from near by, and whether it does. The
/// others look the same from everywhere.
#[derive(Default)]
struct Close {
    dress: u32,
    now: bool,
}

impl Close {
    /// What to show of him from so many metres away, if he wears this.
    fn form(&mut self, dress: u32, away: f32) -> u32 {
        if self.dress == 0 || dress == people::GONE {
            return dress;
        }
        self.now = away < CLOSE[usize::from(self.now)];
        if self.now { self.dress } else { dress }
    }
}

impl Dress {
    /// Show whoever is one of a crowd in the form for his distance.
    pub fn look(&mut self, pose: &mut Pose) {
        let film = (0.5 * pose.camera.fov.to_radians()).tan() / 30f32.to_radians().tan();
        let people = pose.actors.iter().zip(&mut pose.dress);
        for (close, (frame, dress)) in self.close.iter_mut().zip(people) {
            *dress = close.form(*dress, frame.root.distance(pose.camera.eye) * film);
        }
    }

    /// He goes on in the place of this one with all that he has on.
    pub fn takes_over(&mut self, from: &mut Self) {
        for (own, his) in self.men.iter_mut().zip(&mut from.men).take(1) {
            std::mem::swap(own, his);
        }
        for (own, his) in [
            (&mut self.worn, &mut from.worn),
            (&mut self.seen, &mut from.seen),
        ] {
            if let Some((own, his)) = own.first_mut().zip(his.first_mut()) {
                std::mem::swap(own, his);
            }
        }
        if let Some((own, his)) = self.close.first_mut().zip(from.close.first()) {
            own.now = his.now;
        }
    }

    pub fn settle(&mut self, scene: &Scene, cast: &[String], kinds: &Kinds, parish: &Parish) {
        self.men = (cast.iter().zip(&scene.actors))
            .map(|(who, actor)| Fitted::new(who, actor, kinds))
            .collect();
        let near = |a: &Actor| Close {
            dress: a.near,
            now: false,
        };
        self.close = scene.men().iter().map(near).collect();
        let all = self.now(parish);
        self.change(all.clone(), 0.);
        self.seen = all;
    }

    /// Let everybody's arms make room for what he wears now, and tell whether
    /// the player's have to go out for it. He is seen in it in the next
    /// picture, for this one has its pose already. A thick coat that begins
    /// on narrow arms gets caught between them and his sides.
    fn change(&mut self, all: Vec<u32>, dt: f32) -> bool {
        let room = |men: &[Fitted]| men.first().map_or(0., |man| man.room);
        let before = room(&self.men);
        for (man, &dress) in self.men.iter_mut().zip(&all) {
            man.make_room(dress, dt);
        }
        self.seen = std::mem::replace(&mut self.worn, all);
        room(&self.men) > before
    }

    /// What everybody wears now.
    fn now(&self, parish: &Parish) -> Vec<u32> {
        let worn = &parish.man.worn;
        let has = |item: &Item| match &item.kinds[..] {
            [] => item.worn,
            kinds => (kinds.iter()).any(|(slot, id)| worn.get(slot).is_some_and(|t| t.kind == *id)),
        };
        let players = |man: &Fitted| {
            let gathers = man.gathers(has);
            man.dress(|item| has(item) && item.gathered.is_none_or(|it| it == gathers))
        };
        let others = |man: &Fitted| {
            if [&parish.buried, &parish.hidden]
                .iter()
                .any(|it| it.contains(&man.who))
            {
                return people::GONE;
            }
            let off = parish.taken_off.get(&man.who);
            let off = |slot: &Slot| off.is_some_and(|off| off.contains(slot));
            man.dress(|item| item.worn && !item.kinds.iter().any(|(slot, _)| off(slot)))
        };
        let player = self.men.iter().take(1).map(players);
        player.chain(self.men.iter().skip(1).map(others)).collect()
    }
}

impl System for Dress {
    fn advance(&mut self, now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        let all = self.now(now.parish);
        if let Some(bout) = &mut now.bout {
            let burdens = self
                .men
                .iter()
                .zip(&all)
                .map(|(man, &dress)| man.burden(dress));
            bout.duel.dress(&all, &burdens.collect::<Vec<_>>());
        }
        // No time passes while he looks through his clothes, and his arms
        // would stay as they were.
        if self.change(all, now.dt)
            && let Some(bout) = &mut now.bout
        {
            bout.anew();
        }
        Ok(())
    }

    fn show(&self, _parish: &Parish, _objects: &mut Objects, pose: &mut Pose) {
        // The horses come after the men.
        pose.dress[..self.seen.len()].copy_from_slice(&self.seen);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Thing;
    use glam::Quat;

    /// A body, seven items as they are fitted and one that he does not wear.
    const ITEMS: [&str; 9] = [
        "resident",
        "short-linen",
        "wool-hose-right",
        "wool-hose-left",
        "linen-shirt",
        "blue-wool-cote",
        "leather-girdle",
        "iron-buckle",
        "grey-wool-cote",
    ];

    /// Everybody of these has all of that and begins in so much of it.
    fn dressed(men: &[&str], items: &[String], dress: u32, kinds: &Kinds) -> Dress {
        let man = Actor {
            walk: Arc::new(people::tests::level(0.)),
            beast: None,
            pieces: vec![],
            rotation: Quat::IDENTITY,
            fights: false,
            flesh: false,
            items: items.to_vec(),
            dress,
            wide: vec![0.; items.len()],
            strands: vec![],
            near: 0,
            bare: None,
        };
        Dress {
            men: (men.iter())
                .map(|who| Fitted::new(who, &man, kinds))
                .collect(),
            ..Dress::default()
        }
    }

    fn men(kinds: &Kinds) -> Dress {
        let men = ["william", "nicholas", "alan"];
        dressed(&men, &ITEMS.map(str::to_owned), 0b0_1111_1111, kinds)
    }

    fn worn(kinds: &Kinds) -> Parish {
        let items = ["short-linen", "wool-hose-right", "wool-hose-left"];
        let more = [
            "linen-shirt",
            "blue-wool-cote",
            "leather-girdle",
            "iron-buckle",
        ];
        let items: Vec<_> = items.iter().chain(&more).map(|s| s.to_string()).collect();
        Parish::begin(kinds, &items)
    }

    #[test]
    fn he_is_shown_in_what_he_wears() {
        let kinds = Kinds::read().unwrap();
        let (dress, mut parish) = (men(&kinds), worn(&kinds));
        let all = 0b0_1111_1111;
        assert_eq!(dress.now(&parish), [all; 3]);
        // Both legs of the hose go together, and so do girdle and buckle.
        assert!(parish.man.take_off(Slot::Hose));
        assert_eq!(dress.now(&parish), [0b0_1111_0011, all, all]);
        assert!(parish.man.take_off(Slot::Girdle));
        assert_eq!(dress.now(&parish)[0], 0b0_0011_0011);
        // Another cote takes the place of the first.
        parish.man.carry(Thing::new("grey-cote"));
        let at = parish.man.pack.len() - 1;
        assert!(parish.man.use_from_pack(at, &kinds));
        assert_eq!(dress.now(&parish)[0], 0b1_0001_0011);
        // One that nobody has fitted to him does not show.
        (parish.man.worn).insert(Slot::Cote, Thing::new("russet-cote"));
        assert_eq!(dress.now(&parish)[0], 0b0_0001_0011);
        assert_eq!(dress.now(&parish)[1..], [all; 2]);
        // Whoever is buried is out of the picture with all that he wears.
        let mut later = parish.clone();
        later.bury("nicholas");
        assert_eq!(dress.now(&later)[1..], [people::GONE, all]);
    }

    #[test]
    fn one_of_a_crowd_changes_his_form_once_on_the_way() {
        let (near, far) = (0b0011, 0b1100);
        let mut him = Close {
            dress: near,
            now: false,
        };
        // He comes and goes, and halfway between nothing flickers.
        let seen = [9., 7.5, 6.9, 7.5, 7.1, 7.9, 8.1, 7.5].map(|away| him.form(far, away));
        assert_eq!(seen, [far, far, near, near, near, near, far, far]);
        assert_eq!(him.form(people::GONE, 1.), people::GONE);
        // A neighbour has one form for all distances.
        assert_eq!(Close::default().form(far, 1.), far);
    }

    #[test]
    fn his_arms_make_room_for_a_thick_coat_and_come_back_slowly() {
        let kinds = Kinds::read().unwrap();
        let mut man = men(&kinds).men.remove(0);
        let (blue, grey) = (1 << 5, 1 << 8);
        man.wide[8] = 0.15;
        man.make_room(blue, 0.01);
        assert_eq!(man.room, 0.);
        man.make_room(grey, 0.01);
        assert_eq!(man.room, 0.15);
        // The same after one long picture and after ten short ones.
        man.make_room(blue, 0.1);
        let once = std::mem::replace(&mut man.room, 0.15);
        (0..10).for_each(|_| man.make_room(blue, 0.01));
        assert!((once - man.room).abs() < 1e-6 && (0.02..0.13).contains(&once));
        (0..20).for_each(|_| man.make_room(blue, 0.1));
        assert!(man.room < 1e-5);
    }

    #[test]
    fn a_thick_coat_is_seen_once_his_arms_have_made_room() {
        let kinds = Kinds::read().unwrap();
        let mut dress = men(&kinds);
        let [shirt, coat] = [vec![0b1; 3], vec![0b1_0000_0001; 3]];
        dress.men[0].wide[8] = 0.15;
        assert!(!dress.change(shirt.clone(), 0.01));
        // Also while no time passes.
        assert!(dress.change(coat.clone(), 0.));
        assert!(dress.men[0].room == 0.15 && dress.seen == shirt);
        assert!(!dress.change(coat.clone(), 0.));
        assert_eq!(dress.seen, coat);
    }

    #[test]
    fn armour_weighs_on_him_while_he_wears_it() {
        let kinds = Kinds::read().unwrap();
        let mut dress = men(&kinds);
        let man = &mut dress.men[0];
        let names = ["blue-wool-cote", "mail-shirt", "mail-strap", "bascinet"].map(str::to_owned);
        man.armour = (kinds.iter().filter(|kind| kind.sort == Sort::Armour))
            .map(|kind| (shown(kind, &names), weight(kind)))
            .collect();
        assert_eq!(man.burden(0b0001), Burden::default());
        let (mail, all) = (man.burden(0b0111), man.burden(0b1111));
        // The strap belongs to the mail and weighs nothing beside it.
        assert_eq!(mail, man.burden(0b0010));
        assert!(mail.trunk > 5. && mail.head == 0.);
        assert!(all.trunk == mail.trunk && all.head > 2.);
    }

    #[test]
    fn a_girdle_gathers_the_shirt_where_nothing_lies_over_it() {
        let kinds = Kinds::read().unwrap();
        let items = [
            "resident",
            "linen-shirt",
            "blue-wool-cote",
            "leather-girdle",
            "iron-buckle",
            "belted-shirt",
            "sword-belt",
            "sword-buckle",
        ]
        .map(str::to_owned);
        let his = |count: usize| dressed(&["william"], &items[..count], 0b11, &kinds);
        let (dress, older) = (his(8), his(3));
        let mut parish = Parish::begin(&kinds, &items[..2]);
        // He begins with a sword at his side, so he has a girdle on.
        assert_eq!(dress.now(&parish), [0b1110_0001]);
        // Whoever has no shirt of this kind wears the loose one.
        assert_eq!(older.now(&parish), [0b0011]);
        (parish.man.worn).insert(Slot::Cote, Thing::new("blue-cote"));
        assert_eq!(dress.now(&parish), [0b0001_1111]);
        // A cote that nobody has fitted to him does not show either.
        (parish.man.worn).insert(Slot::Cote, Thing::new("grey-cote"));
        assert_eq!(dress.now(&parish), [0b1110_0001]);
        assert!(parish.man.take_off(Slot::Girdle));
        assert_eq!(dress.now(&parish), [0b0011]);
    }

    #[test]
    fn the_others_wear_what_they_have_not_taken_off() {
        let kinds = Kinds::read().unwrap();
        let (dress, mut parish) = (men(&kinds), worn(&kinds));
        let off = [Slot::Cote, Slot::Girdle, Slot::Boots].into();
        parish.taken_off.insert("alan".into(), off);
        parish.check(&kinds).unwrap();
        let all = 0b0_1111_1111;
        assert_eq!(dress.now(&parish), [all, all, 0b0_0001_1111]);
        parish.taken_off.clear();
        assert_eq!(dress.now(&parish), [all; 3]);
        parish
            .taken_off
            .insert("alan".into(), [Slot::Braies].into());
        assert!(parish.check(&kinds).is_err());
    }
}
