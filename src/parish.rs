//! The state of the living village: the hour, what the player has and wears,
//! and what is going on around him. It knows nothing of pictures. The systems
//! in `viewer::living` change it and make the scene follow, and one file
//! keeps all of it.
mod beat;
mod begin;
mod body;
mod bounty;
mod calendar;
mod calling;
mod cast;
mod court;
mod death;
mod debt;
mod deeds;
pub mod favour;
mod fight;
mod folk;
pub mod goals;
mod healing;
mod herbs;
mod horses;
mod journey;
mod keep;
mod lock;
mod loss;
mod lying;
mod man;
pub mod meets;
pub mod money;
mod people;
mod place;
pub mod quests;
mod road;
mod rounds;
pub mod route;
mod scenes;
mod sentence;
mod skill;
mod spend;
mod stages;
pub mod story;
mod things;
mod time;
mod trade;
mod watch;
mod wet;
mod witness;
pub mod wood;
pub mod words;
mod work;
mod yard;
pub use beat::{Beat, Met};
pub use begin::{Beginning, beginnings, between};
pub use bounty::Cell;
pub use calling::{Calling, Never, Service, Task};
pub use cast::{Cast, Role};
pub use court::{Court, is_officer};
pub use death::Reason;
pub use debt::Debt;
pub use deeds::{
    Asked, Deed, HIM, HURRY, How, Known, Led, Wants, What, close, constable, has_to_come,
};
pub use favour::Step;
pub use fight::{Did, Fight, News};
pub use folk::{Act, Errand, Folk, Person, Stand};
pub use healing::{Hurt, LIMBS, Limb};
pub use herbs::{Herbs, PEGS, Plant};
pub use horses::{Horse, Left, Stands};
pub use journey::{By, Change, Event, JOURNEY, Leg, Travels};
pub use keep::{hold, let_go};
pub use lock::{Course, Lock, Stage};
pub use lying::Lying;
pub use man::{At, Man};
pub use people::{PEOPLE, Somebody};
pub use place::Place;
pub use road::{Edge, Road};
pub use rounds::{Days, Due, Rounds, local};
pub use scenes::Prop;
pub use sentence::{Doom, Judged, Sentence};
pub use skill::{About, Skill};
pub use story::With;
pub use things::{Kind, Kinds, Slot, Sort, Thing};
pub use time::{DAY, Date, Heavens, MORNING, Moment};
pub use trade::{Chest, House, Line, No, Visit, Why, chest, table, traders};
pub use watch::{GUARDS, LEAVES, LORD, Post, from_barn};
pub use wet::FIRE;
pub use witness::{CALL, SHOUT, TALK, Witness};
pub use work::{DOUGH, Job, REAPERS, Shut, Wage};
pub use yard::{Place as Ground, ties};

use anyhow::{Result, ensure};
pub use money::Purse;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

/// The work, the prices and the feasts of the story.
const WORK: &str = include_str!("../assets/story/work.json");
/// Before the second he did not have his sword yet.
const VERSION: u32 = 2;
/// The morning on which it begins, and what is in his purse and his pack.
const START: (Date, f64) = (
    Date {
        year: 1368,
        month: 9,
        day: 5,
    },
    5.,
);
const PACK: [&str; 1] = ["torch"];
const PURSE: u32 = 9 * money::PENNY;
/// Seconds at once after which nobody knows where the others are.
const UNSEEN: f64 = 180.;

/// What something in the data rests on: evidence, reconstruction or the
/// author's choice. Whoever writes it there has to say so.
#[derive(Clone, Debug, Deserialize)]
#[serde(try_from = "String")]
struct Basis;

impl TryFrom<String> for Basis {
    type Error = String;

    fn try_from(said: String) -> Result<Self, String> {
        let known = said.starts_with(['E', 'R', 'C']);
        known.then_some(Self).ok_or(said)
    }
}

/// The one that he brought home two years ago. By now its hilt has worked
/// loose and its edge has nicks.
fn sword() -> Thing {
    Thing {
        worn: 0.6,
        ..Thing::new("castile")
    }
}

/// How he lies there when he does not get up by himself any more.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Fell {
    Struck,
    Dead,
}

/// A field that comes later needs a default, so that older files still open.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Parish {
    version: u32,
    pub now: Moment,
    pub man: Man,
    /// Where his eyes last were while he was on his feet, and where they
    /// looked. Without it he begins at home.
    #[serde(default)]
    pub stood: Option<[[f32; 3]; 2]>,
    /// He lay on the ground when this was saved. Whoever goes on from here goes
    /// on from what comes of it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub fell: Option<Fell>,
    /// Everybody else, and where he is.
    #[serde(default)]
    pub folk: Folk,
    /// When it began to rain, and when it rained last.
    #[serde(default)]
    pub rain: Option<[Moment; 2]>,
    /// What everybody has at home, by the short name in the story.
    #[serde(default)]
    pub chests: BTreeMap<String, Chest>,
    #[serde(default)]
    pub lying: Vec<Lying>,
    /// What he has cut of the hazel, by the name of the stool.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub stools: BTreeMap<String, wood::Stool>,
    #[serde(default)]
    pub herbs: Herbs,
    /// When he has last done each work and was paid for it.
    #[serde(default)]
    pub worked: BTreeMap<String, Moment>,
    /// The trade that he follows, and one whose master has just told him what
    /// he offers.
    #[serde(default)]
    pub service: Service,
    #[serde(default)]
    pub beat: Beat,
    #[serde(skip)]
    pub offered: Option<(String, Moment)>,
    /// The levels that he has reached and that nobody has told him yet.
    #[serde(skip)]
    pub grown: Vec<(Skill, u32)>,
    /// The day on which his master has told him last what comes first.
    #[serde(skip)]
    pub greeted: Option<i64>,
    /// What he has promised people, and what they think of him for it.
    #[serde(default, skip_serializing_if = "favour::Favours::is_new")]
    pub favours: favour::Favours,
    /// What somebody has just given him, for him to read.
    #[serde(skip)]
    pub gained: Option<String>,
    /// He is in a talk now.
    #[serde(skip)]
    pub speaks: bool,
    /// Both his hands are full, and with what.
    #[serde(skip)]
    pub laden: Option<&'static str>,
    /// The dough of today has left the house.
    #[serde(skip)]
    pub fetched: bool,
    /// The horses that somebody has left where they do not belong, the one
    /// whose rope he holds, and the one on whose back he sits.
    #[serde(default)]
    pub left: BTreeMap<String, Left>,
    #[serde(skip)]
    pub rope: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub mounted: Option<String>,
    /// He is on his way to the north or home again.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub travels: Option<Travels>,
    /// The days of the road north that lie behind him and have not gone by yet,
    /// by the stage to which they led.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub owed: BTreeMap<usize, u32>,
    /// Those of them on which his horse has come along.
    #[serde(default, skip_serializing_if = "BTreeSet::is_empty")]
    pub fodder: BTreeSet<usize>,
    /// The carriers who are on the road today, and the seat on one of their
    /// carts for which he has paid.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub hauls: Vec<route::Haul>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub paid: Option<route::Paid>,
    /// What has happened on the road today, and the horse for which he has given
    /// his word at the border.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub met: Vec<meets::Met>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub sworn: Option<String>,
    /// The places that this start can show.
    #[serde(skip)]
    pub open: BTreeSet<Place>,
    #[serde(default = "debt::first")]
    pub debts: Vec<Debt>,
    /// When there was last put bread and ale on the table at home.
    #[serde(default)]
    laid: Option<Moment>,
    /// What the others have taken off for now, by who they are.
    #[serde(default)]
    pub taken_off: BTreeMap<String, BTreeSet<Slot>>,
    /// What the others see by, in their left hands, by who they are.
    #[serde(default)]
    pub lights: BTreeMap<String, Thing>,
    /// The swords that the others have at their sides, by who they are.
    #[serde(default = "fight::swords")]
    pub swords: BTreeMap<String, Thing>,
    #[serde(default)]
    pub fight: Fight,
    /// Who is out of sight, in a house that nobody enters or outside of the
    /// scene.
    #[serde(skip)]
    pub hidden: BTreeSet<String>,
    /// Whom the fights have hurt, and what is left of it.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub hurt: BTreeMap<String, Hurt>,
    /// What he has done to others and who knows of it, the first one first.
    #[serde(default)]
    pub deeds: Vec<Deed>,
    /// Those of the dead who are in the churchyard by now.
    #[serde(default)]
    pub buried: BTreeSet<String>,
    /// Somebody stands before him and waits for an answer.
    #[serde(default)]
    pub asked: Option<Asked>,
    /// Who goes somewhere else than his day would lead him.
    #[serde(default)]
    pub errands: BTreeMap<String, Errand>,
    /// They keep him until they let him go.
    #[serde(default)]
    pub led: Option<Led>,
    /// What the law has done to him so far, the first time first, and what it
    /// does to him now.
    #[serde(default)]
    pub judged: Vec<Judged>,
    #[serde(default)]
    pub doom: Option<Doom>,
    /// He sits in the prison of that place, such as the kidcote of York.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cell: Option<Cell>,
    /// Where he is, and what lies about in the places where he is not.
    #[serde(default)]
    pub place: Place,
    /// What he has decided in the story, and with whom he has spoken of it.
    #[serde(default)]
    pub story: story::Story,
    #[serde(default)]
    pub elsewhere: BTreeMap<Place, Vec<Lying>>,
    /// What he has done in the places where he is not.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub cases: BTreeMap<Place, Vec<Deed>>,
    /// The last morning from which he could go on, for whoever loses his head.
    /// It has none of its own.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub morning: Option<Box<Parish>>,
}

impl Parish {
    /// The first morning. He wears what his fitted items show, and has his
    /// sword.
    pub fn begin(kinds: &Kinds, items: &[String]) -> Self {
        let mut man = Man {
            purse: Purse::of(PURSE),
            pack: PACK.map(Thing::new).into(),
            sword: Some(sword()),
            ..Man::default()
        };
        for kind in kinds.worn_as(items) {
            if let Some(slot) = kind.slot {
                man.worn.insert(slot, Thing::new(&kind.id));
            }
        }
        man.put_girdle_on(kinds);
        let mut it = Self {
            version: VERSION,
            now: Moment::at(START.0, START.1),
            man,
            stood: None,
            fell: None,
            folk: Folk::new(),
            rain: None,
            chests: BTreeMap::new(),
            lying: vec![],
            stools: BTreeMap::new(),
            herbs: Herbs::default(),
            worked: BTreeMap::new(),
            service: Service::default(),
            beat: Beat::default(),
            offered: None,
            grown: vec![],
            greeted: None,
            favours: favour::Favours::default(),
            gained: None,
            speaks: false,
            laden: None,
            fetched: false,
            left: BTreeMap::new(),
            rope: None,
            mounted: None,
            travels: None,
            owed: BTreeMap::new(),
            fodder: BTreeSet::new(),
            hauls: vec![],
            paid: None,
            met: vec![],
            sworn: None,
            open: BTreeSet::new(),
            debts: debt::first(),
            laid: None,
            taken_off: BTreeMap::new(),
            lights: BTreeMap::new(),
            swords: fight::swords(),
            fight: Fight::default(),
            hidden: BTreeSet::new(),
            hurt: BTreeMap::new(),
            deeds: vec![],
            buried: BTreeSet::new(),
            asked: None,
            errands: BTreeMap::new(),
            led: None,
            judged: vec![],
            doom: None,
            cell: None,
            place: Place::default(),
            story: story::Story::default(),
            elsewhere: BTreeMap::new(),
            cases: BTreeMap::new(),
            morning: None,
        };
        it.furnish();
        it.lay_table();
        it
    }

    /// So many seconds of the village go by. After more than a few minutes at
    /// once nobody knows any more where the others are. By then they have
    /// talked to each other, and whoever stood before him has gone.
    pub fn pass(&mut self, seconds: f64, asleep: bool) {
        let before = self.now;
        let seconds = seconds.min(self.can_pass());
        self.now = before.after(seconds);
        self.man.body.pass(seconds, asleep);
        self.man.dries(seconds);
        self.heals(before, seconds > UNSEEN, asleep);
        self.supply(before);
        self.carts(before);
        self.wither(seconds);
        self.serves_on();
        self.minds_the_sword();
        self.hauls_on();
        if seconds > UNSEEN {
            // He has washed.
            self.man.blood = None;
            self.gossip(before);
            self.folk.clear();
            self.errands.clear();
            self.asked = None;
        }
    }

    /// Everything there is, wherever it is.
    fn things(&self) -> impl Iterator<Item = &Thing> {
        let chests = self.chests.values().flat_map(|chest| &chest.things);
        let man = self.man.things().map(|(_, thing)| thing);
        man.chain(chests)
            .chain(self.lying.iter().map(|it| &it.thing))
            .chain(self.elsewhere.values().flatten().map(|it| &it.thing))
            .chain(self.herbs.hung.values().map(|it| &it.thing))
            .chain(self.lights.values())
            .chain(&self.man.beasts)
            .chain(self.swords.values())
            .chain(self.doom.iter().flat_map(|it| it.bared.values()))
    }

    pub fn check(&self, kinds: &Kinds) -> Result<()> {
        ensure!(self.version == VERSION, "saved by another version");
        ensure!(self.things().all(|t| kinds.of(t).is_some()), keep::NEWER);
        let man = &self.man;
        let within = |x: &f32| (0.0..=1.).contains(x);
        let lies = |it: &Lying| it.at.iter().chain([&it.turn]).all(|x| x.is_finite());
        let fits =
            |(slot, it): (&Slot, &Thing)| kinds.of(it).is_some_and(|kind| kind.slot == Some(*slot));
        let folk = self
            .folk
            .values()
            .flat_map(|p| p.at.into_iter().chain(p.faces));
        let bare = |off: &BTreeSet<Slot>| off.contains(&Slot::Braies);
        let parts = [
            ("the time", self.now.is_sound()),
            (
                "a thing",
                self.things().all(|it| it.count > 0 && within(&it.worn)),
            ),
            ("what lies about", self.lying.iter().all(lies)),
            (
                "what lies elsewhere",
                self.elsewhere.values().flatten().all(lies),
            ),
            ("his clothes", man.worn.iter().all(fits)),
            (
                "the clothes of the others",
                !self.taken_off.values().any(bare),
            ),
            (
                "his body",
                [man.body.hunger, man.body.tired].iter().all(within),
            ),
            (
                "a debt",
                self.debts.iter().all(|it| it.sum > 0 && it.due.is_sound()),
            ),
            (
                "where he stood",
                self.stood.iter().flatten().flatten().all(|x| x.is_finite()),
            ),
            ("where the others are", folk.into_iter().all(f32::is_finite)),
            ("what he has learnt", man.skills.is_sound()),
            ("the herbs", self.herbs.is_sound()),
            ("the horses", self.horses_are_sound(kinds)),
            ("the carts", self.hauls_are_sound()),
            ("what he has promised", self.favours.is_sound()),
            ("the journey", self.travels.is_none_or(Travels::is_sound)),
            ("the wood", self.wood_is_sound()),
            ("the wounds", self.wounds_are_sound()),
            ("the law", self.law_is_sound(kinds)),
        ];
        for (what, sound) in parts {
            ensure!(sound, "the saved village does not add up: {what}");
        }
        Ok(())
    }

    /// It is morning. Whoever loses his head later comes back to it, unless it
    /// is too late for him already.
    pub fn dawns(&mut self) {
        if self.has_hope() {
            let morning = Self {
                morning: None,
                ..self.clone()
            };
            self.morning = Some(Box::new(morning));
        }
    }

    /// Nothing of all that has happened since then. Everybody is where he
    /// belongs at that hour.
    pub fn goes_back(&mut self) {
        let Some(morning) = self.morning.take() else {
            return;
        };
        *self = Self {
            morning: Some(morning.clone()),
            folk: Folk::new(),
            errands: BTreeMap::new(),
            fight: Fight::default(),
            ..*morning
        };
        self.man.drawn = false;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn it_begins_before_sunrise_and_comes_back_as_it_was_left() {
        let kinds = Kinds::read().unwrap();
        let items = ["short-linen", "linen-shirt"].map(str::to_owned);
        let mut it = Parish::begin(&kinds, &items);
        assert_eq!(it.now.day_name(), "Tuesday the 5th of September");
        assert!(it.now.heavens().sun.z < 0.);
        assert_eq!(it.man.purse.sum(), 36);
        // Something has to carry his sword.
        assert_eq!(it.man.worn.len(), 3);

        let folder = std::env::temp_dir().join(format!("englandrpg-parish-{}", std::process::id()));
        let path = folder.join("parish.json");
        assert!(Parish::load(&path, &kinds).unwrap().is_none());
        it.pass(7. * 3600., false);
        assert!(it.man.pack_up(At::Worn(Slot::Shirt)) && it.man.purse.pay(1));
        it.save(&path).unwrap();
        it.save(&path).unwrap();
        assert_eq!(Parish::load(&path, &kinds).unwrap(), Some(it.clone()));
        // A thing that no longer exists, or braies worn as a shirt.
        for (from, to) in [("linen-shirt", "wool-shirt"), ("\"braies\":", "\"shirt\":")] {
            let text = serde_json::to_string(&it).unwrap().replace(from, to);
            fs::write(&path, text).unwrap();
            assert!(Parish::load(&path, &kinds).is_err(), "{to}");
        }
        // Whoever has no chest yet gets his, and nothing lies there twice. Nor
        // does the player go without his sword, or carry it on nothing.
        let mut older = it.clone();
        older.version = 1;
        older.man.sword = None;
        older.man.worn.remove(&Slot::Girdle);
        older.chests.remove("nicholas");
        let carter = older.chests.get_mut("john-carter").unwrap();
        carter.things.retain(|thing| thing.kind != "long");
        older.lying.clear();
        older.save(&path).unwrap();
        let newer = Parish::load(&path, &kinds).unwrap().unwrap();
        // Only his mother's hatchet, which came into the story later, is new.
        let found = newer.lying.iter().map(|it| it.thing.kind.as_str());
        assert_eq!(found.collect::<Vec<_>>(), ["hatchet"]);
        assert_eq!(newer.chests, it.chests);
        assert_eq!(newer.man.sword, it.man.sword);
        assert_eq!(newer.man.worn, it.man.worn);
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn a_leg_that_this_build_does_not_have_is_no_sound_village() {
        let kinds = Kinds::read().unwrap();
        let mut it = Parish::begin(&kinds, &[]);
        for (leg, sound) in [
            (0, true),
            (JOURNEY.legs.len() - 1, true),
            (JOURNEY.legs.len(), false),
        ] {
            it.travels = Some(Travels {
                leg,
                ..Default::default()
            });
            assert_eq!(it.check(&kinds).is_ok(), sound, "leg {leg}");
        }
    }
}
