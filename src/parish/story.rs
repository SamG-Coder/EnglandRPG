//! What he has decided in the story, and the talks in which he does so. The
//! talks stand in `assets/story/talks`, one file for each, with the names of
//! the choices as `assets/story/arc.json` has them.
use super::{Date, Moment, Parish, Purse, money::PENNY};
use crate::people::speech::Gesture;
use glam::Vec2;
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, sync::LazyLock};

/// The name under which the player speaks.
pub const PLAYER: &str = "william";

/// What he remembers of it.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Story {
    /// What he has decided, such as "home" = "bed".
    pub flags: BTreeMap<String, String>,
    /// The talks that he has had, and when.
    pub had: BTreeMap<String, Moment>,
    /// One that somebody has left before its end, and the part in which that
    /// was. It goes on there.
    pub left: BTreeMap<String, String>,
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
    #[serde(default)]
    pub shot: Option<Shot>,
    #[serde(default)]
    pub hand: Option<Gesture>,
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
    /// The part of the talk that follows. Without one it is over.
    #[serde(default)]
    pub then: Option<String>,
    /// He can break off with it and begin again another time.
    #[serde(default)]
    pub leaves: bool,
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
    /// With whom he speaks, and who else has to be there.
    pub with: String,
    #[serde(default)]
    pub others: Vec<String>,
    #[serde(default, rename = "if")]
    pub needs: Vec<String>,
    /// The talk that has to come before it.
    #[serde(default)]
    pub after: Option<String>,
    /// The first and the last day, such as "1368-09-04", and the hours.
    #[serde(default)]
    pub days: Option<[Day; 2]>,
    #[serde(default)]
    pub hours: Option<[f64; 2]>,
    /// The one with whom he speaks begins when he comes so near, in metres.
    #[serde(default)]
    pub comes: Option<f32>,
    /// Where somebody is who waits for him: the place, and what he looks at.
    #[serde(default)]
    pub stands: BTreeMap<String, [[f32; 2]; 2]>,
    pub parts: BTreeMap<String, Vec<Turn>>,
}

/// The part with which every talk begins.
pub const START: &str = "start";

#[derive(Clone, Copy, Debug, PartialEq, Deserialize)]
#[serde(from = "String")]
pub struct Day(Date);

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
    talks!["home-richard", "home-margaret", "home-table"]
        .map(read)
        .into()
});

pub fn talks() -> &'static [Talk] {
    &TALKS
}

/// "a=x|y", "a!=x" and "a>=1" all have to hold, as in tools/story/check.py.
pub fn meets(terms: &[String], flags: &BTreeMap<String, String>) -> bool {
    terms.iter().all(|term| {
        let sign = ["!=", ">=", "<", "="].into_iter().find(|it| term.contains(it));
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
    fn is_due(&self, story: &Story, now: Moment) -> bool {
        let days = self.days.is_none_or(|[first, last]| {
            let [from, until] = [(first.0, 0.), (last.0, 24.)].map(|(day, h)| Moment::at(day, h));
            now.since(from) >= 0. && until.since(now) > 0.
        });
        let hour = now.hour();
        let hours = self.hours.is_none_or(|[from, until]| {
            if from <= until {
                (from..until).contains(&hour)
            } else {
                hour >= from || hour < until
            }
        });
        let after = (self.after.as_ref()).is_none_or(|it| story.had.contains_key(it));
        days && hours && after && !story.had.contains_key(&self.id) && meets(&self.needs, &story.flags)
    }

    /// The part in which it begins or goes on.
    pub fn begins_in<'a>(&'a self, story: &'a Story) -> &'a str {
        let left = story.left.get(&self.id).map(String::as_str);
        left.filter(|it| self.parts.contains_key(*it)).unwrap_or(START)
    }

    /// A few words with somebody whom he meets: what that one says first, and
    /// what he answers to each question.
    pub fn small(who: &str, first: String, asks: Vec<[String; 2]>, ends: &str) -> Self {
        let says = |say: String| {
            Turn::Says(Says {
                who: who.to_owned(),
                say,
                to: None,
                shot: None,
                hand: None,
                needs: vec![],
            })
        };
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
        Self {
            id: "small".into(),
            _arc: String::new(),
            _basis: super::Basis,
            with: who.to_owned(),
            others: vec![],
            needs: vec![],
            after: None,
            days: None,
            hours: None,
            comes: None,
            stands: BTreeMap::new(),
            parts,
        }
    }

    /// Everybody who has to be there besides the player.
    pub fn cast(&self) -> impl Iterator<Item = &String> {
        std::iter::once(&self.with).chain(&self.others)
    }
}

/// The evening on which he comes home, on the road below the houses, and what
/// he has before him there. C
const EVENING: (Day, f64) = (
    Day(Date {
        year: 1368,
        month: 9,
        day: 4,
    }),
    18.2,
);
const ROAD: [[f32; 2]; 2] = [[-1.4, -52.], [-2.0, -40.]];

impl Parish {
    /// Whether everybody is here with whom he speaks on that evening.
    pub fn can_come_home(&self, cast: &[String]) -> bool {
        let mut first = talks().iter().filter(|it| it._arc == "home");
        first.all(|talk| talk.cast().all(|who| cast.contains(who)))
    }

    /// He comes up the road in the evening, and nobody at home knows it yet.
    pub fn comes_home(&mut self) {
        self.now = Moment::at(EVENING.0.0, EVENING.1);
        let [at, to] = ROAD.map(|p| Vec2::from(p).extend(0.));
        self.stood = Some([at, to - at].map(Into::into));
    }

    /// What this one has to say in the story now.
    pub fn talk_with(&self, who: &str) -> Option<&'static Talk> {
        self.who_is_due().find(|it| it.with == who)
    }

    /// The talks that could begin now.
    pub fn who_is_due(&self) -> impl Iterator<Item = &'static Talk> + '_ {
        talks().iter().filter(|it| it.is_due(&self.story, self.now))
    }

    /// He has said or done this.
    pub fn decides(&mut self, choice: &Choice) {
        for (flag, value) in &choice.sets {
            self.story.flags.insert(flag.clone(), value.clone());
        }
        let farthings = choice.pence.unsigned_abs() * PENNY;
        if choice.pence > 0 {
            self.man.purse.add(Purse::of(farthings));
        } else if farthings > 0 && !self.man.purse.pay(farthings) {
            eprintln!("He has not enough for this: {}", choice.say);
        }
    }

    /// Whether he can do this now: he has decided so before, and has the money.
    pub fn can_choose(&self, choice: &Choice) -> bool {
        let costs = choice.pence.min(0).unsigned_abs() * PENNY;
        meets(&choice.needs, &self.story.flags) && self.man.purse.sum() >= costs
    }

    pub fn has_had(&mut self, talk: &str) {
        self.story.left.remove(talk);
        self.story.had.insert(talk.to_owned(), self.now);
    }
}

#[cfg(test)]
mod tests {
    use super::super::PEOPLE;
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

    #[test]
    fn he_comes_home_on_the_evening_before_the_first_morning() {
        let kinds = super::super::Kinds::read().unwrap();
        let mut it = Parish::begin(&kinds, &[]);
        let first = it.now;
        it.comes_home();
        assert!((6.0..12.).contains(&(first.since(it.now) / 3600.)));
        assert_eq!(it.now.day_name(), "Monday");
        // Richard is the first with something to say, and nobody else before.
        let due: Vec<_> = it.who_is_due().map(|talk| talk.id.as_str()).collect();
        assert_eq!(due, ["home-richard"]);
        it.has_had("home-richard");
        it.has_had("home-margaret");
        assert_eq!(it.talk_with("margaret").unwrap().id, "home-table");
        it.check(&kinds).unwrap();
    }

    /// Every way through every talk comes to an end, everybody who speaks is
    /// there, and nothing leads to a part that is missing.
    #[test]
    fn every_talk_can_be_talked_to_its_end() {
        for talk in talks() {
            assert!(talk.parts.contains_key(START), "{} has no beginning", talk.id);
            let there = |who: &str| who == PLAYER || talk.cast().any(|it| it == who);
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
                            let plain = it.say.is_ascii() && !it.say.contains('!');
                            assert!(plain && it.say.len() < 160, "{}", it.say);
                        }
                        Turn::Asks(it) => {
                            // He always has at least one that costs nothing.
                            let free = |c: &&Choice| c.needs.is_empty() && c.pence >= 0;
                            assert!(it.ask.iter().any(|c| free(&c)), "{}", talk.id);
                            assert!((2..=5).contains(&it.ask.len()));
                            for choice in &it.ask {
                                assert!(choice.say.len() < 90, "{}", choice.say);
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
                assert!(reached.contains(&part.as_str()), "{}: {part} is lost", talk.id);
            }
            for who in talk.cast() {
                assert!(PEOPLE.contains_key(who), "who is {who}?");
            }
        }
    }
}
