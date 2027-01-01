//! What he has decided in the story, and the talks in which he does so. The
//! talks stand in `assets/story/talks`, one file for each, with the names of
//! the choices as `assets/story/arc.json` has them.
use super::{Date, Moment, Parish, Place, favour::Deal, goals::Kind, money::PENNY};
use crate::people::speech::Gesture;
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::LazyLock,
};

/// Whom one plays if nobody has chosen another one.
pub const PLAYER: &str = "william";

/// What he remembers of it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Story {
    /// Whom one plays, by his name in `assets/story/residents.json`.
    pub who: String,
    /// What he has decided, such as "home" = "bed".
    pub flags: BTreeMap<String, String>,
    /// The talks that he has had, and when.
    pub had: BTreeMap<String, Moment>,
    /// One that somebody has left before its end, and the part in which that
    /// was. It goes on there.
    pub left: BTreeMap<String, String>,
    /// The scenes that were without him, and what people have told him of all
    /// that.
    #[serde(skip_serializing_if = "BTreeSet::is_empty")]
    pub missed: BTreeSet<String>,
    #[serde(skip_serializing_if = "BTreeSet::is_empty")]
    pub told: BTreeSet<String>,
    /// The quest that the compass follows before all others, and those that
    /// neither it nor the map shows, as he has chosen in his book.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub focus: Option<String>,
    #[serde(skip_serializing_if = "BTreeSet::is_empty")]
    pub unseen: BTreeSet<String>,
    /// They have agreed to go at each other, and do so now.
    #[serde(skip)]
    pub bout: Option<Bout>,
    /// The story goes on at this beginning, in another place and year.
    #[serde(skip)]
    pub begins: Option<String>,
}

impl Story {
    /// With whom he has agreed on a bout in which nobody is hurt badly.
    pub fn agreed(&self) -> Option<&str> {
        let bout = self.bout.as_ref().filter(|it| it.with != With::Swords);
        bout.map(|it| it.who.as_str())
    }
}

/// Two who have agreed to go at each other, and the choice that keeps how it
/// went: "won", "lost" or "left".
#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Bout {
    pub who: String,
    pub id: String,
    pub with: With,
    /// How hard the other one comes at him, from nothing up to one.
    #[serde(default = "with_all_he_has")]
    pub hard: f32,
}

fn with_all_he_has() -> f32 {
    1.
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum With {
    Fists,
    /// Sticks or blades of wood.
    Wood,
    Swords,
}

impl Default for Story {
    fn default() -> Self {
        Self {
            focus: None,
            unseen: BTreeSet::new(),
            who: PLAYER.into(),
            flags: BTreeMap::new(),
            had: BTreeMap::new(),
            left: BTreeMap::new(),
            missed: BTreeSet::new(),
            told: BTreeSet::new(),
            bout: None,
            begins: None,
        }
    }
}

/// How the picture shows somebody.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Shot {
    /// Beside the shoulder of whoever listens.
    Over,
    /// His face alone.
    Close,
    /// Both of them, from the side.
    Both,
    /// All of them and the place.
    Wide,
    /// Whoever listens, while the other one speaks.
    Heard,
    /// What he has in his hands, or before him.
    Hands,
}

/// One thing after the other.
#[derive(Clone, Debug, Deserialize)]
#[serde(untagged)]
pub enum Turn {
    Says(Says),
    Asks(Asks),
    Waits(Waits),
    Goes(Goes),
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Says {
    pub who: String,
    pub say: String,
    /// To whom, if it is not the one who has spoken before.
    #[serde(default)]
    pub to: Option<String>,
    /// Of whom, if that one stands with them. He is seen then as well.
    #[serde(default)]
    pub about: Option<String>,
    #[serde(default)]
    pub shot: Option<Shot>,
    #[serde(default)]
    pub hand: Option<Gesture>,
    /// Something that he holds out to the other one, by its name in
    /// assets/life/objects.json, for as long as they speak with him.
    #[serde(default)]
    pub holds: Option<String>,
    /// Only if he has decided so before.
    #[serde(default, rename = "if")]
    pub needs: Vec<String>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Asks {
    pub ask: Vec<Choice>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Choice {
    /// What he can say or do. In brackets it is something that he does.
    pub say: String,
    #[serde(default, rename = "if")]
    pub needs: Vec<String>,
    #[serde(default)]
    pub sets: BTreeMap<String, String>,
    /// What it brings him, or costs him if it is less than nothing.
    #[serde(default)]
    pub pence: i32,
    /// Things that he gets, or hands over with a minus.
    #[serde(default)]
    pub gives: BTreeMap<String, i32>,
    /// They go at each other when the talk is over.
    #[serde(default)]
    pub fight: Option<Bout>,
    /// The part of the talk that follows. Without one it is over.
    #[serde(default)]
    pub then: Option<String>,
    /// He can break off with it and begin again another time.
    #[serde(default)]
    pub leaves: bool,
    /// Of whom he says it, as in `Says`.
    #[serde(default)]
    pub about: Option<String>,
    /// What it means for something that somebody has asked him for.
    #[serde(skip)]
    pub deal: Option<Deal>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Waits {
    /// Nobody says anything for so many seconds.
    pub wait: f32,
    #[serde(default)]
    pub shot: Option<Shot>,
    /// Whom the picture shows meanwhile.
    #[serde(default)]
    pub who: Option<String>,
    /// Where that one looks: "away" is past the other one, "down" to the ground.
    #[serde(default)]
    pub looks: Option<Looks>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Looks {
    Away,
    Down,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Goes {
    pub go: String,
    #[serde(default, rename = "if")]
    pub needs: Vec<String>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Talk {
    pub id: String,
    /// The scene of the story to which it belongs.
    #[serde(rename = "arc")]
    _arc: String,
    #[serde(rename = "basis")]
    _basis: super::Basis,
    /// Whom one has to play for it.
    #[serde(default = "william")]
    pub by: String,
    /// With whom he speaks, and who else has to be there.
    pub with: String,
    #[serde(default)]
    pub others: Vec<String>,
    /// Who has a word to say if he is there. Without him his lines are left out.
    #[serde(default)]
    pub may: Vec<String>,
    /// So near to the one with whom he speaks the others have to be, in metres,
    /// if it is a whole crowd.
    #[serde(default)]
    pub near: Option<f32>,
    #[serde(default, rename = "if")]
    pub needs: Vec<String>,
    /// The talk that has to come before it.
    #[serde(default)]
    pub after: Option<String>,
    /// The first and the last day, such as "1368-09-04", and the hours. Without
    /// a last day whoever has something to say waits for him.
    #[serde(default)]
    pub days: Option<(Day, Option<Day>)>,
    #[serde(default)]
    pub hours: Option<[f64; 2]>,
    /// Where they speak, if it goes by the place and not by the day. On a long
    /// road he comes when he comes.
    #[serde(default)]
    pub place: Option<Place>,
    /// What it is on the compass: a step of the story, or a favour.
    pub kind: Kind,
    /// How he knows of it. Without that he has to see whoever waits for him.
    #[serde(default)]
    pub known: Option<Known>,
    /// What the compass calls that one before he has told him his name.
    #[serde(default)]
    pub called: Option<String>,
    /// The one with whom he speaks begins when he comes so near, in metres.
    #[serde(default)]
    pub comes: Option<f32>,
    /// The one with whom he speaks stays where he is and begins from there when
    /// he comes so near, in metres, as over a hearth.
    #[serde(default)]
    pub calls: Option<f32>,
    /// A key that he has not needed yet, and what it does. It shows once, when
    /// they have spoken.
    #[serde(default)]
    pub hint: Option<String>,
    /// Where somebody is who waits for him: the place, and what he looks at.
    #[serde(default)]
    pub stands: BTreeMap<String, [[f32; 2]; 2]>,
    pub parts: BTreeMap<String, Vec<Turn>>,
}

/// Somebody has told him that he is waited for.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Known {
    /// In this talk. Without one he knows it anyway.
    #[serde(default)]
    pub by: Option<String>,
    #[serde(rename = "why")]
    _why: String,
}

pub(super) fn william() -> String {
    PLAYER.into()
}

/// The part with which every talk begins.
pub const START: &str = "start";

#[derive(Clone, Copy, Debug, PartialEq, Deserialize)]
#[serde(from = "String")]
pub struct Day(Date);

impl Day {
    /// The first midnight of it, and the last one.
    pub(super) fn starts(&self) -> Moment {
        Moment::at(self.0, 0.)
    }

    pub(super) fn ends(&self) -> Moment {
        Moment::at(self.0, 24.)
    }
}

impl From<String> for Day {
    fn from(text: String) -> Self {
        Self(Date::read(&text))
    }
}

macro_rules! talks {
    ($($name:literal),* $(,)?) => {
        [$(include_str!(concat!("../../assets/story/talks/", $name, ".json"))),*]
    };
}

static TALKS: LazyLock<Vec<Talk>> = LazyLock::new(|| {
    let read = |file: &str| serde_json::from_str(file).expect("a talk of the story");
    talks![
        "home-richard",
        "home-margaret",
        "home-table",
        "terms",
        "robert",
        "carrier",
        "bench",
        "first-night",
        "first-work",
        "first-sword",
        "first-law",
        "first-horse",
        "first-fight",
        "first-cart",
        "quills",
        "hired",
        "eggs",
        "wax",
        "on-the-seat",
        "first-bout-after",
        "market-agnes",
        "market-home",
        "market-palmer",
        "market-road",
        "market-seat",
        "market-sell",
        "market-sheet",
        "market-wool",
        "sixteen",
        "thresh",
        "ask-agnes",
        "ask-magota",
        "ask-margaret",
        "ask-maud",
        "ask-richard",
        "ask-thomas",
        "ask-walter",
        "court",
        "evening",
        "home-cecily",
        "seals",
        "tallies",
        "tallies-ellen",
        "tallies-late",
        "camp-after",
        "camp-cart",
        "camp-lesson",
        "camp-morning",
        "camp-stephen",
    ]
    .map(read)
    .into()
});

pub fn talks() -> &'static [Talk] {
    &TALKS
}

/// "a=x|y", "a!=x" and "a>=1" all have to hold, as in tools/story/check.py.
pub fn meets(terms: &[String], flags: &BTreeMap<String, String>) -> bool {
    terms.iter().all(|term| {
        let sign = ["!=", ">=", "<", "="]
            .into_iter()
            .find(|it| term.contains(it));
        let Some((flag, want)) = sign.and_then(|sign| term.split_once(sign)) else {
            return false;
        };
        let have = flags.get(flag);
        match sign {
            Some(sign @ (">=" | "<")) => {
                let have = have.and_then(|it| it.parse::<i64>().ok());
                have.zip(want.parse().ok())
                    .is_some_and(|(have, want): (i64, i64)| (have >= want) == (sign == ">="))
            }
            sign => {
                let one = have.is_some_and(|have| want.split('|').any(|it| it == have));
                one == (sign == Some("="))
            }
        }
    })
}

impl Talk {
    /// Whether it could begin at this moment, as far as the story goes.
    fn is_due(&self, parish: &Parish) -> bool {
        let (story, now) = (&parish.story, parish.now);
        let days = self.days.as_ref().is_none_or(|(first, last)| {
            let ends = |last: &Day| now < last.ends();
            first.starts() <= now && last.as_ref().is_none_or(ends)
        });
        let here = self.place.is_none_or(|it| it == parish.place);
        let hour = now.hour();
        let hours = self.hours.is_none_or(|[from, until]| {
            if from <= until {
                (from..until).contains(&hour)
            } else {
                hour >= from || hour < until
            }
        });
        let after = (self.after.as_ref()).is_none_or(|it| story.had.contains_key(it));
        let his = self.by == story.who;
        his && days
            && here
            && hours
            && after
            && !story.had.contains_key(&self.id)
            && meets(&self.needs, &story.flags)
    }

    /// The part in which it begins or goes on.
    pub fn begins_in<'a>(&'a self, story: &'a Story) -> &'a str {
        let left = story.left.get(&self.id).map(String::as_str);
        left.filter(|it| self.parts.contains_key(*it))
            .unwrap_or(START)
    }

    /// One line of a talk.
    pub fn line(who: &str, say: impl Into<String>) -> Turn {
        Turn::Says(Says {
            who: who.to_owned(),
            say: say.into(),
            to: None,
            about: None,
            shot: None,
            hand: None,
            holds: None,
            needs: vec![],
        })
    }

    /// A few words with somebody whom he meets: what that one says first, and
    /// what he answers to each question.
    pub fn small(who: &str, first: String, asks: Vec<[String; 2]>, ends: &str) -> Self {
        let says = |say: String| Self::line(who, say);
        let left = |open: &[usize]| {
            let ask = |k: &usize| Choice {
                say: asks[*k][0].clone(),
                then: Some(part(open, Some(*k))),
                ..Choice::default()
            };
            let end = Choice {
                say: ends.to_owned(),
                leaves: true,
                ..Choice::default()
            };
            Turn::Asks(Asks {
                ask: open.iter().map(ask).chain([end]).collect(),
            })
        };
        // Which questions are still open, and which one he asks now.
        fn part(open: &[usize], now: Option<usize>) -> String {
            let rest = open.iter().filter(|k| Some(**k) != now);
            let rest: Vec<_> = rest.map(ToString::to_string).collect();
            now.map_or(START.into(), |now| format!("{now} of {}", rest.join(" ")))
        }
        let all: Vec<usize> = (0..asks.len()).collect();
        let mut parts = BTreeMap::new();
        let mut first = vec![says(first)];
        if !all.is_empty() {
            first.push(left(&all));
        }
        parts.insert(START.to_owned(), first);
        let mut open = vec![all];
        while let Some(set) = open.pop() {
            for k in &set {
                let rest: Vec<usize> = set.iter().copied().filter(|it| it != k).collect();
                let mut turns = vec![says(asks[*k][1].clone())];
                if !rest.is_empty() {
                    turns.push(left(&rest));
                }
                parts.insert(part(&set, Some(*k)), turns);
                open.push(rest);
            }
        }
        Self::of_parts(who, parts)
    }

    /// A talk that the story does not remember.
    pub fn of_parts(who: &str, parts: BTreeMap<String, Vec<Turn>>) -> Self {
        Self {
            id: "small".into(),
            _arc: String::new(),
            _basis: super::Basis,
            by: String::new(),
            with: who.to_owned(),
            others: vec![],
            may: vec![],
            near: None,
            needs: vec![],
            after: None,
            days: None,
            hours: None,
            place: None,
            kind: Kind::Story,
            known: None,
            called: None,
            comes: None,
            calls: None,
            hint: None,
            stands: BTreeMap::new(),
            parts,
        }
    }

    /// Everybody who has to be there besides the player.
    pub fn cast(&self) -> impl Iterator<Item = &String> {
        std::iter::once(&self.with).chain(&self.others)
    }
}

impl Parish {
    /// What this one has to say in the story now.
    pub fn talk_with(&self, who: &str) -> Option<&'static Talk> {
        self.who_is_due().find(|it| it.with == who)
    }

    /// The talks that could begin now.
    pub fn who_is_due(&self) -> impl Iterator<Item = &'static Talk> + '_ {
        let due = talks().iter().filter(|it| it.is_due(self));
        due.filter(|it| self.all_live(it))
    }

    /// He has said or done this.
    pub fn decides(&mut self, choice: &Choice) {
        if let Some(deal) = &choice.deal {
            self.deals(deal);
        }
        self.sets(&choice.sets);
        self.is_paid_or_pays(choice.pence);
        self.exchanges(&choice.gives);
        if choice.fight.is_some() {
            self.story.bout.clone_from(&choice.fight);
        }
    }

    /// Whether he can do this now: he has decided so before, and has the money.
    pub fn can_choose(&self, choice: &Choice) -> bool {
        let costs = choice.pence.min(0).unsigned_abs() * PENNY;
        meets(&choice.needs, &self.story.flags)
            && self.man.purse.sum() >= costs
            && self.can_give(&choice.gives)
    }

    /// The sword from Spain is a choice of the story. He makes it when he sells
    /// it or has it put right.
    pub(super) fn minds_the_sword(&mut self) {
        const SWORD: &str = "castile";
        /// How worn it is at the most when the smith has seen to it.
        const RIGHT: f32 = 0.3;
        let sold = |it: &Self| {
            let has = |things: &[super::Thing]| things.iter().any(|it| it.kind == SWORD);
            let others = it.chests.iter().filter(|(who, _)| *who != "margaret");
            others.into_iter().any(|(_, chest)| has(&chest.things))
        };
        let own = self.man.things().find(|(_, it)| it.kind == SWORD);
        let own = own.map(|(_, it)| it.worn);
        let now = match own {
            Some(worn) if worn <= RIGHT => Some("kept"),
            Some(_) => None,
            None if sold(self) => Some("sold"),
            // It lies somewhere, or somebody keeps it for him.
            None => return,
        };
        match now {
            Some(now) => self.story.flags.insert("sword".into(), now.into()),
            None => self.story.flags.remove("sword"),
        };
    }

    pub fn has_had(&mut self, talk: &str) {
        self.story.left.remove(talk);
        self.story.had.insert(talk.to_owned(), self.now);
    }
}

#[cfg(test)]
mod tests {
    use super::super::{Kinds, PEOPLE};
    use super::*;

    fn flags(all: &[(&str, &str)]) -> BTreeMap<String, String> {
        (all.iter().map(|(a, b)| ((*a).to_owned(), (*b).to_owned()))).collect()
    }

    #[test]
    fn a_condition_reads_as_in_the_checker() {
        let have = flags(&[("home", "bed"), ("trust", "2")]);
        let meets = |term: &str| meets(&[term.to_owned()], &have);
        assert!(meets("home=bed|sick") && !meets("home=sick") && meets("home!=sick"));
        assert!(meets("trust>=2") && !meets("trust>=3") && meets("trust<3"));
        assert!(!meets("levy=self") && meets("levy!=self") && !meets("levy>=1"));
        assert!(super::meets(&[], &have));
    }

    /// Whoever comes late still finds Simon at his cart, and the talk on the
    /// seat goes by the place, on whatever day he gets there.
    #[test]
    fn the_long_road_waits_for_him() {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        let due = |it: &Parish, id: &str| it.who_is_due().any(|talk| talk.id == id);
        let day = |text: &str| Moment::at(Date::read(text), 12.);
        it.place = Place::York;
        for (text, waits) in [
            ("1369-11-14", false),
            ("1369-11-15", true),
            ("1370-02-01", true),
        ] {
            it.now = day(text);
            assert_eq!(due(&it, "carrier"), waits, "{text}");
        }
        it.story.had.insert("carrier".into(), it.now);
        assert!(!due(&it, "carrier") && !due(&it, "on-the-seat"));
        it.place = Place::Wear;
        assert!(due(&it, "on-the-seat"));
        it.now = day("1370-03-01");
        assert!(due(&it, "on-the-seat"));
    }

    /// Every way through every talk comes to an end, everybody who speaks is
    /// there, and nothing leads to a part that is missing.
    #[test]
    fn every_talk_can_be_talked_to_its_end() {
        for talk in talks() {
            assert!(
                talk.parts.contains_key(START),
                "{} has no beginning",
                talk.id
            );
            let there = |who: &str| {
                let mut all = talk.cast().chain(&talk.may);
                who == talk.by || all.any(|it| it == who)
            };
            let mut reached = vec![START];
            let mut k = 0;
            while let Some(part) = reached.get(k).copied() {
                k += 1;
                let mut goes = |to: &'static str| {
                    assert!(talk.parts.contains_key(to), "{}: there is no {to}", talk.id);
                    if !reached.contains(&to) {
                        reached.push(to);
                    }
                };
                for turn in &talk.parts[part] {
                    match turn {
                        Turn::Says(it) => {
                            assert!(there(&it.who), "{}: {} is not there", talk.id, it.who);
                            assert!(it.to.as_ref().is_none_or(|to| there(to)));
                            assert!(it.say.is_ascii() && it.say.len() < 160, "{}", it.say);
                        }
                        Turn::Asks(it) => {
                            // He always has at least one that costs nothing.
                            // What he hands over he has brought for that.
                            let free = |c: &&Choice| c.needs.is_empty() && c.pence >= 0;
                            assert!(it.ask.iter().any(|c| free(&c)), "{}", talk.id);
                            // Some of them never stand there together.
                            let always = it.ask.iter().filter(|c| c.needs.is_empty());
                            assert!(always.count() <= 5 && (1..=8).contains(&it.ask.len()));
                            for choice in &it.ask {
                                assert!(choice.say.len() < 90, "{}", choice.say);
                                let hard = choice.fight.as_ref().map_or(1., |it| it.hard);
                                assert!((0. ..=1.).contains(&hard), "{}", talk.id);
                                choice.then.as_deref().into_iter().for_each(&mut goes);
                            }
                        }
                        Turn::Waits(it) => {
                            assert!((0.2..8.).contains(&it.wait));
                            assert!(it.who.as_ref().is_none_or(|who| there(who)));
                        }
                        Turn::Goes(it) => goes(&it.go),
                    }
                }
            }
            for part in talk.parts.keys() {
                assert!(
                    reached.contains(&part.as_str()),
                    "{}: {part} is lost",
                    talk.id
                );
            }
            // Those who belong together stand near enough to speak.
            let at = |who: &String| talk.stands.get(who).map(|[at, _]| glam::Vec2::from(*at));
            for who in talk.cast().chain(&talk.may) {
                if let (Some(a), Some(b)) = (at(&talk.with), at(who)) {
                    let most = talk.near.unwrap_or(3.2) - 0.1;
                    assert!(
                        a.distance(b) < most,
                        "{}: {who} stands too far off",
                        talk.id
                    );
                }
            }
            for who in talk.cast().chain(&talk.may) {
                assert!(PEOPLE.contains_key(who), "who is {who}?");
            }
        }
    }
}
