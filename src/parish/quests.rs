//! Everything that he has to do, one stage after the other. The compass, the map
//! and the book all count the stages from here (`assets/story/quests.json`), so a
//! number means the same wherever he sees it. What a neighbour has asked him for
//! is counted in the same way, by its own steps.
use super::{
    Calling, Moment, Parish,
    favour::Favour,
    goals::{self, Goal, Kind},
    scenes,
    story::{self, Talk},
};
use serde::Deserialize;
use std::{collections::BTreeMap, sync::LazyLock};

/// The day with his master, among the quests.
const JOB: &str = "job";
/// As many stages as anything has. The seals have one sign for each number.
pub const STAGES: usize = 9;

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Quest {
    id: String,
    /// Whom one plays for it.
    by: String,
    kind: Kind,
    letter: char,
    name: String,
    stages: Vec<Part>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Part {
    /// "Fetch water from the well"
    #[serde(rename = "do")]
    todo: String,
    /// The talks, deeds, steps and scenes that belong to it.
    of: Vec<String>,
    /// With one of these it is over, if not with any of the others.
    #[serde(default)]
    done: Vec<String>,
    /// Or with this work (`assets/life/work.json`).
    #[serde(default)]
    job: Option<String>,
}

static QUESTS: LazyLock<Vec<Quest>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Book {
        #[serde(rename = "about")]
        _about: String,
        #[serde(rename = "basis")]
        _basis: super::Basis,
        quests: Vec<Quest>,
    }
    let text = include_str!("../../assets/story/quests.json");
    let book: Book = serde_json::from_str(text).expect("the quests");
    book.quests
});

/// The stage to which something belongs.
#[derive(Clone, Debug, PartialEq)]
pub struct Stage {
    /// The quest, as the choices of his book call it.
    pub id: String,
    pub kind: Kind,
    /// What stands on the seal before the number. What a neighbour asks for
    /// gets one of those that are free.
    pub letter: Option<char>,
    pub quest: String,
    /// The first one is 1.
    pub number: u8,
    pub all: u8,
    pub todo: String,
}

impl Stage {
    /// The day of work with his master.
    pub(super) fn job(own: &Calling) -> Self {
        Self {
            id: JOB.into(),
            kind: Kind::Work,
            letter: None,
            quest: own.name.clone(),
            number: 1,
            all: 1,
            todo: format!("Go to {} and work", own.at),
        }
    }

    /// Where this talk, deed, step or scene stands.
    pub(super) fn of(id: &str) -> Option<Self> {
        QUESTS.iter().find_map(|quest| {
            let n = quest.stages.iter().position(|it| it.has(id))?;
            Some(Self {
                id: quest.id.clone(),
                kind: quest.kind,
                letter: Some(quest.letter),
                quest: quest.name.clone(),
                number: n as u8 + 1,
                all: quest.stages.len() as u8,
                todo: quest.stages[n].todo.clone(),
            })
        })
    }

    /// "The camp in Spain, stage 3 of 9: Get your pay from the clerk"
    pub fn line(&self) -> String {
        let Self {
            quest,
            number,
            all,
            todo,
            ..
        } = self;
        if *all > 1 {
            format!("{quest}, stage {number} of {all}: {todo}")
        } else {
            format!("{quest}: {todo}")
        }
    }
}

impl Part {
    fn has(&self, id: &str) -> bool {
        self.of.iter().any(|it| it == id)
    }
}

/// How it stands with one stage.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum State {
    Done,
    /// He can go there now.
    Now,
    /// He knows that it is to come.
    Later,
    /// It went by without him, and nobody waits for it any more.
    Gone,
    /// He cannot know of it yet.
    #[default]
    Unknown,
}

/// One quest as the book shows it.
#[derive(Clone, Debug, PartialEq)]
pub struct Told {
    pub id: String,
    pub name: String,
    pub kind: Kind,
    pub letter: char,
    pub stages: Vec<(String, State)>,
    /// When he has done the last thing for it.
    pub last: Option<Moment>,
}

impl Told {
    /// Nothing is left to do.
    pub fn is_over(&self) -> bool {
        let over = |(_, it): &(String, State)| matches!(it, State::Done | State::Gone);
        self.stages.iter().all(over)
    }

    /// The stage at which he is, from 0 on: what he can do now, or else the
    /// first thing that is not done.
    pub fn at(&self) -> Option<usize> {
        let find = |want: &[State]| (self.stages.iter()).position(|(_, it)| want.contains(it));
        find(&[State::Now]).or_else(|| find(&[State::Later, State::Unknown]))
    }
}

/// What the story knows of a talk, a deed, a step or a scene.
enum Piece {
    Talk(&'static Talk),
    Deed(&'static scenes::Does),
    Step(&'static str),
    Scene,
}

fn piece(id: &str) -> Option<Piece> {
    let talk = story::talks().iter().find(|it| it.id == id);
    talk.map(Piece::Talk)
        .or_else(|| scenes::deed(id).map(Piece::Deed))
        .or_else(|| goals::step_after(id).map(Piece::Step))
        .or_else(|| scenes::is_scene(id).then_some(Piece::Scene))
}

impl Piece {
    /// The end of its last day, if it has one.
    fn ends(&self) -> Option<Moment> {
        match self {
            Self::Talk(it) => it.days.as_ref()?.1.as_ref().map(story::Day::ends),
            Self::Deed(it) => it.ends(),
            Self::Step(_) | Self::Scene => None,
        }
    }

    /// It cannot come any more: its days are over, somebody is dead who belongs
    /// to it, or what had to come before it is lost itself.
    fn is_lost(&self, parish: &Parish) -> bool {
        let lost = |id: &String| {
            !parish.story.had.contains_key(id) && piece(id).is_some_and(|it| it.is_lost(parish))
        };
        self.ends().is_some_and(|end| end <= parish.now)
            || match self {
                Self::Talk(it) => !parish.all_live(it) || it.after.as_ref().is_some_and(lost),
                Self::Deed(it) => it.comes_after().any(lost),
                Self::Step(after) => lost(&(*after).to_owned()),
                Self::Scene => false,
            }
    }

    /// Something that he has done leads to it.
    fn follows(&self, had: &BTreeMap<String, Moment>) -> bool {
        match self {
            Self::Talk(it) => {
                let by = it.known.as_ref().and_then(|it| it.by.as_ref());
                it.after.iter().chain(by).any(|it| had.contains_key(it))
            }
            Self::Deed(it) => it.follows(had),
            Self::Step(after) => had.contains_key(*after),
            Self::Scene => false,
        }
    }
}

impl Parish {
    /// He has done what this stage was for.
    fn has_done(&self, part: &Part) -> bool {
        let had = &self.story.had;
        let over = if part.done.is_empty() {
            &part.of
        } else {
            &part.done
        };
        let worked = part.job.as_ref().is_some_and(|it| {
            // Only what he has done since he has heard of it.
            let day = self.worked.get(it);
            let since = part.of.iter().find_map(|id| goals::step_after(id));
            let since = since.and_then(|it| had.get(it));
            (day.zip(since)).is_some_and(|(day, since)| day.day_number() >= since.day_number())
        });
        worked || over.iter().any(|it| had.contains_key(it))
    }

    /// The stage to which this belongs is over, and whatever he could still do
    /// there leads to nothing.
    pub(super) fn is_past(&self, id: &str) -> bool {
        let mut all = QUESTS.iter().flat_map(|it| &it.stages);
        all.any(|it| it.has(id) && self.has_done(it))
    }

    fn state(&self, part: &Part, open: &[Goal]) -> State {
        let had = &self.story.had;
        if self.has_done(part) {
            return State::Done;
        }
        let here = |it: &Goal| it.id.as_ref().is_some_and(|id| part.has(id));
        if open.iter().any(here) {
            return State::Now;
        }
        let all: Vec<_> = part.of.iter().filter_map(|id| piece(id)).collect();
        let all = || all.iter().filter(|it| !matches!(it, Piece::Scene));
        if all().count() > 0 && all().all(|it| it.is_lost(self)) {
            return State::Gone;
        }
        if all().any(|it| it.follows(had)) {
            State::Later
        } else {
            State::Unknown
        }
    }

    /// When this talk, deed or scene is over for good.
    pub(super) fn over_at(&self, id: &str) -> Option<Moment> {
        piece(id)?.ends()
    }

    /// The compass follows this quest before all others, or no longer does.
    pub fn follows_quest(&mut self, id: &str) {
        let story = &mut self.story;
        if story.focus.as_deref() == Some(id) {
            story.focus = None;
        } else {
            story.focus = Some(id.into());
            story.unseen.remove(id);
        }
    }

    /// The compass and the map show this quest again, or no longer.
    pub fn shows_quest(&mut self, id: &str) {
        let story = &mut self.story;
        if !story.unseen.remove(id) {
            story.unseen.insert(id.into());
            story.focus.take_if(|it| it == id);
        }
    }

    /// Whatever he has begun or could begin now, and then what is done, the
    /// last one first.
    pub fn quests(&self) -> Vec<Told> {
        let open = self.goals();
        let had = &self.story.had;
        let own = QUESTS.iter().filter(|it| it.by == self.story.who);
        let all = own.map(|quest| {
            let parts = quest.stages.iter();
            let ids = parts.clone().flat_map(|it| it.of.iter().chain(&it.done));
            let last = ids.filter_map(|id| had.get(id).copied());
            Told {
                id: quest.id.clone(),
                name: quest.name.clone(),
                kind: quest.kind,
                letter: quest.letter,
                stages: parts
                    .map(|it| (it.todo.clone(), self.state(it, &open)))
                    .collect(),
                last: last.max_by(|a, b| a.since(*b).total_cmp(&0.)),
            }
        });
        let begun = |it: &Told| {
            let on = |(_, it): &(String, State)| matches!(it, State::Done | State::Now);
            it.stages.iter().any(on)
        };
        let mut all: Vec<_> = all.filter(begun).collect();
        all.extend(self.asked_of_him());
        all.extend(self.serves_as());
        // Whatever is still open has a letter of its own.
        let letters = self.letters();
        for it in all.iter_mut().filter(|it| !it.is_over()) {
            it.letter = letters.get(&it.id).copied().unwrap_or(it.letter);
        }
        let (mut over, mut left): (Vec<_>, Vec<_>) = all.into_iter().partition(Told::is_over);
        // What he can do now comes before what only goes on later.
        left.sort_by_key(|it| {
            let now = it.stages.iter().any(|(_, it)| *it == State::Now);
            (!now, it.kind)
        });
        let age = |it: &Told| it.last.map_or(f64::INFINITY, |at| self.now.since(at));
        over.sort_by(|a, b| age(a).total_cmp(&age(b)));
        left.extend(over);
        left
    }

    /// The day of work with his master, as long as he serves one.
    fn serves_as(&self) -> Option<Told> {
        let own = self.follows()?;
        let now = self.goals().into_iter().any(|it| it.kind == Kind::Work);
        let state = if now { State::Now } else { State::Later };
        let Stage {
            id,
            kind,
            quest,
            todo,
            ..
        } = Stage::job(own);
        Some(Told {
            id,
            name: quest,
            kind,
            letter: kind.letter(),
            stages: vec![(todo, state)],
            last: None,
        })
    }

    /// Which letter each open quest has, by its name in the story. What people
    /// ask for takes one of the name of whoever asks that no other one has.
    pub fn letters(&self) -> BTreeMap<String, char> {
        let own = QUESTS.iter().filter(|it| it.by == self.story.who);
        // One that he has not heard of yet keeps none from the others.
        let goals = self.goals();
        let here = |it: &Part| {
            goals
                .iter()
                .any(|goal| goal.id.as_ref().is_some_and(|id| it.has(id)))
        };
        let open = own.filter(|it| {
            let begun = it.stages.iter().any(|it| self.has_done(it) || here(it));
            begun && !it.stages.iter().all(|it| self.has_done(it))
        });
        let mut all: BTreeMap<_, _> = open.map(|it| (it.id.clone(), it.letter)).collect();
        for (favour, it) in self.promises() {
            let name = favour.title(&it.who).to_uppercase();
            let name = name.rsplit(' ').next().unwrap_or_default().to_owned();
            let free = |c: &char| {
                let point = "NESW".contains(*c);
                let kind = Kind::ALL.iter().any(|it| it.letter() == *c);
                c.is_ascii_uppercase() && !point && !kind && !all.values().any(|it| it == c)
            };
            let letter = name.chars().chain('A'..='Z').find(free);
            all.insert(favour.id.clone(), letter.unwrap_or(Kind::Favour.letter()));
        }
        all
    }

    /// What people have asked him for, as quests of their own.
    fn asked_of_him(&self) -> Vec<Told> {
        let now = self.promises().map(|(favour, it)| {
            let state = |n: usize| match n.cmp(&it.step) {
                std::cmp::Ordering::Less => State::Done,
                std::cmp::Ordering::Equal => State::Now,
                std::cmp::Ordering::Greater => State::Later,
            };
            (Some(it.since), favour, it.who.as_str(), Box::new(state))
        });
        let now = now.map(|(last, favour, who, state)| Self::favour(favour, who, last, state));
        let mut all: Vec<_> = now.collect();
        all.extend(self.favours.finished().map(|(favour, who, at)| {
            Self::favour(favour, who, Some(at), Box::new(|_| State::Done))
        }));
        all
    }

    fn favour(
        favour: &'static Favour,
        who: &str,
        last: Option<Moment>,
        state: Box<dyn Fn(usize) -> State + '_>,
    ) -> Told {
        let lines = favour.lines(who).into_iter().enumerate();
        Told {
            id: favour.id.clone(),
            name: favour.title(who),
            kind: Kind::Favour,
            letter: Kind::Favour.letter(),
            stages: lines.map(|(n, line)| (line, state(n))).collect(),
            last,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Job, Kinds, Place, favour::Promise};

    fn on(day: &str, hour: f64, had: &[&str]) -> Parish {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        it.now = Moment::at(Date::read(day), hour);
        had.iter().for_each(|id| it.has_had(id));
        it
    }

    #[test]
    fn no_two_open_quests_have_the_same_letter_and_none_is_a_point_of_the_compass() {
        for (n, it) in QUESTS.iter().enumerate() {
            assert!(!"NESWHJL".contains(it.letter), "{}", it.name);
            let same = |other: &&Quest| other.by == it.by && other.letter == it.letter;
            assert!(!QUESTS[..n].iter().any(|other| same(&other)), "{}", it.name);
        }
        let mut it = on("1368-09-06", 9., &["home-richard"]);
        for (id, who) in [
            ("faggots", "maud"),
            ("yard", "alice-hudson"),
            ("ash", "ralph-webster"),
        ] {
            let new = Promise {
                who: who.into(),
                since: it.now,
                step: 0,
                done: 0,
                ways: vec![],
            };
            it.favours.taken.insert(id.into(), new);
        }
        let open = it.quests().into_iter().filter(|it| !it.is_over());
        let letters: Vec<_> = open.map(|it| it.letter).collect();
        let one: std::collections::BTreeSet<_> = letters.iter().collect();
        assert!(
            letters.len() > 3 && one.len() == letters.len(),
            "{letters:?}"
        );
        // The seal on the compass is the one in the book.
        let signs = it.signs(glam::Vec2::new(0., 900.));
        for (goal, _) in signs.iter().filter(|(goal, _)| goal.stage.is_some()) {
            let quest = &goal.stage.as_ref().unwrap().id;
            let told = it.quests().into_iter().find(|it| it.id == *quest).unwrap();
            assert_eq!(it.seal(goal, &it.letters()).letter, told.letter);
        }
    }

    #[test]
    fn he_chooses_what_the_compass_shows() {
        let mut it = on(
            "1368-09-05",
            8.,
            &["home-table", "first-night", "home-richard", "home-margaret"],
        );
        let shown = |it: &Parish| -> Vec<(String, bool)> {
            let all = it.signs(glam::Vec2::new(0., 900.)).into_iter();
            let all = all.filter_map(|(goal, _)| {
                Some((goal.stage.clone()?.id, it.seal(&goal, &it.letters()).focus))
            });
            all.collect()
        };
        let before = shown(&it);
        assert!(before.len() > 1 && before.iter().all(|it| !it.1));
        it.follows_quest("home");
        assert!(shown(&it).contains(&("home".into(), true)));
        it.shows_quest("home");
        assert!(!shown(&it).iter().any(|it| it.0 == "home") && it.story.focus.is_none());
        // Whatever he wants to follow he wants to see.
        it.follows_quest("home");
        assert!(shown(&it).contains(&("home".into(), true)));
        it.follows_quest("home");
        assert_eq!(shown(&it), before);
    }

    #[test]
    fn every_stage_is_made_of_something_and_nothing_of_the_story_is_without_one() {
        let mut seen = vec![];
        for quest in QUESTS.iter() {
            assert!((1..=STAGES).contains(&quest.stages.len()), "{}", quest.name);
            for part in &quest.stages {
                for id in &part.of {
                    assert!(piece(id).is_some(), "{}: what is {id}?", quest.name);
                    assert!(!seen.contains(&id), "{id} belongs to two stages");
                    seen.push(id);
                }
                let job = part.job.as_deref();
                assert!(job.is_none_or(|it| Job::of(it).is_some()), "{job:?}");
            }
        }
        for talk in story::talks() {
            assert!(Stage::of(&talk.id).is_some(), "{} has no stage", talk.id);
        }
        for (by, id) in scenes::deeds_with_a_name() {
            // One scene is only there for the tests.
            let played = QUESTS.iter().any(|it| it.by == by);
            assert!(!played || Stage::of(id).is_some(), "{id} has no stage");
        }
    }

    #[test]
    fn a_quest_goes_from_one_stage_to_the_next_until_it_is_over() {
        let home = |it: &Parish| {
            let all = it.quests().into_iter();
            let mut all = all.filter(|it| it.name == "Back home");
            all.next()
        };
        let mut it = on("1368-09-04", 18., &[]);
        let told = home(&it).unwrap();
        assert_eq!((told.at(), told.is_over()), (Some(0), false));
        // He does not hear of anything that he could not know.
        assert!(told.stages[2..].iter().all(|it| it.1 == State::Unknown));
        it.has_had("home-richard");
        let told = home(&it).unwrap();
        assert_eq!(
            (told.stages[0].1, told.stages[1].1),
            (State::Done, State::Now)
        );
        for id in ["home-margaret", "home-table", "first-night"] {
            it.has_had(id);
        }
        assert_eq!(home(&it).unwrap().at(), Some(4));
        it.has_had("home-cecily");
        assert!(home(&it).unwrap().is_over());
        assert!(
            it.quests().last().unwrap().is_over(),
            "it stands at the end"
        );
    }

    #[test]
    fn what_he_has_missed_is_not_waited_for() {
        let it = on("1368-09-20", 9., &["home-richard", "home-margaret"]);
        let all = it.quests();
        let home = all.iter().find(|it| it.name == "Back home").unwrap();
        assert!(home.is_over() && home.stages[2].1 == State::Gone);
        // Of what he has never heard of nobody tells him that it is gone.
        assert!(all.iter().all(|it| it.name != "Threshing for Sir Thomas"));
    }

    #[test]
    fn a_favour_is_a_quest_with_its_own_steps() {
        let mut it = on("1368-09-06", 9., &[]);
        let new = Promise {
            who: "maud".into(),
            since: it.now,
            step: 0,
            done: 0,
            ways: vec![],
        };
        it.favours.taken.insert("faggots".into(), new);
        let all = it.quests();
        let own = all.iter().find(|it| it.kind == Kind::Favour).unwrap();
        assert_eq!(own.at(), Some(0));
        assert!(own.name.contains("Maud") && !own.stages[0].0.is_empty());
        let goal = it.goals().into_iter().find(|it| it.kind == Kind::Favour);
        let stage = goal.unwrap().stage.unwrap();
        assert_eq!((stage.number, &stage.quest), (1, &own.name));
        assert_eq!(usize::from(stage.all), own.stages.len());
    }

    /// The days in Spain, each thing when it can be done.
    #[test]
    fn in_spain_one_number_follows_the_other_and_no_day_goes_by_without_him() {
        let kinds = Kinds::read().unwrap();
        let (first, place) = crate::parish::beginnings()[0].before().unwrap();
        assert_eq!(place, Place::Camp);
        let mut it = Parish::begins(&kinds, first).unwrap();
        let shown = |it: &Parish| {
            let all = it.signs(glam::Vec2::ZERO).into_iter();
            let all = all.filter(|(goal, _)| goal.kind == Kind::Story);
            let all: Vec<_> = all.map(|(goal, _)| goal.stage.unwrap().number).collect();
            assert!(all.len() <= 1, "one sign for one quest: {all:?}");
            all.first().copied()
        };
        for (number, ids) in [
            (1, vec!["camp-lesson", "adam-bout"]),
            (2, vec!["camp-after"]),
            (3, vec!["take-pay"]),
            (4, vec!["lie-down"]),
        ] {
            assert_eq!(shown(&it), Some(number));
            // He sleeps as long as he likes, and it is still this evening.
            it.pass(20. * 3600., true);
            assert_eq!(it.now.date(), Date::read("1367-07-29"));
            ids.into_iter().for_each(|id| it.has_had(id));
        }
        it.pass(9. * 3600., true);
        assert_eq!(it.now.date(), Date::read("1367-07-30"));
        for (number, ids) in [
            (5, vec!["camp-morning"]),
            (6, vec!["fetch-water"]),
            (7, vec!["lift-adam"]),
            (7, vec!["camp-stephen"]),
            (8, vec!["take-purse"]),
            (8, vec!["camp-cart"]),
            (9, vec!["march"]),
        ] {
            assert_eq!(shown(&it), Some(number));
            it.pass(30. * 3600., true);
            assert_eq!(it.now.date(), Date::read("1367-07-30"));
            assert!(it.was_not_there().is_empty());
            ids.into_iter().for_each(|id| it.has_had(id));
        }
        assert_eq!(shown(&it), None);
        assert!(it.quests()[0].is_over());
    }

    #[test]
    fn a_game_in_which_the_last_day_in_spain_was_slept_away_gets_it_back() {
        let had = [
            "camp-lesson",
            "adam-bout",
            "camp-after",
            "take-pay",
            "lie-down",
            "camp-morning",
            "fetch-water",
        ];
        let mut it = on("1367-07-31", 5.2, &had);
        it.place = Place::Camp;
        it.story.missed.insert("camp".into());
        it.story.flags.insert("cart_said".into(), "coming".into());
        it.begins_the_day_again();
        assert_eq!(it.now.date(), Date::read("1367-07-30"));
        assert!(it.story.missed.is_empty() && !it.story.flags.contains_key("cart_said"));
        let signs = it.signs(glam::Vec2::ZERO);
        let next = signs.iter().find(|(it, _)| it.kind == Kind::Story).unwrap();
        assert_eq!(next.0.stage.as_ref().unwrap().number, 7);
        let same = it.clone();
        it.begins_the_day_again();
        assert!(it.now == same.now, "only once");
    }
}
