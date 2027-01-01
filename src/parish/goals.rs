//! What waits for him somewhere, and where that is, for the compass: whoever has
//! something to say to him in the story, his work, what he owes, and the way
//! home.
use super::{
    DAY, Job, Lock, PEOPLE, Parish, Place, Rounds, deeds::HIM, money::written, quests::Stage,
    story::Talk,
};
use glam::Vec2;
use serde::Deserialize;
use std::{
    collections::{BTreeMap, VecDeque},
    sync::LazyLock,
};

/// He hears of his work so many hours before it begins, and of a debt so many
/// days before it is due.
const SOON: f64 = 3. * 3600.;
const DUE: f64 = 14. * DAY;
/// So near his bed he needs nobody to show him the way home, in metres.
const AT_HOME: f32 = 25.;
/// From so far he sees that somebody wants to speak with him, by day, in the
/// dark and in a house, in metres.
const SIGHT: [f32; 3] = [60., 12., 6.];

/// What kind of thing it is. Its colour and its letter say so on the compass.
/// None of the letters is one of a point of the compass.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Deserialize)]
#[serde(rename_all = "kebab-case")]
#[repr(u8)]
pub enum Kind {
    /// The story goes on there.
    Story,
    /// Somebody has asked him for something.
    Favour,
    /// The work that he has taken on.
    Work,
    /// Something that he does for the sport of it.
    Activity,
    /// Somebody wants money or an answer from him for what he has done.
    Law,
    /// His bed.
    Home,
}

impl Kind {
    pub const ALL: [Self; 6] = [
        Self::Story,
        Self::Favour,
        Self::Work,
        Self::Activity,
        Self::Law,
        Self::Home,
    ];

    /// What the book and the map call it.
    pub fn name(self) -> &'static str {
        match self {
            Self::Story => "Main quest",
            Self::Favour => "Side quest",
            Self::Work => "Job",
            Self::Activity => "Activity",
            Self::Law => "Debt",
            Self::Home => "Home",
        }
    }

    /// Every quest has one of its own. This stands where there is none, as with
    /// somebody who wants something and has not said yet what.
    pub fn letter(self) -> char {
        match self {
            Self::Story => '!',
            Self::Favour => '?',
            Self::Work => 'J',
            Self::Activity => '+',
            Self::Law => 'L',
            Self::Home => 'H',
        }
    }

    /// The paints of the maps: ochre, blue, green, violet, red, and bare skin.
    pub fn colour(self) -> [f32; 3] {
        match self {
            Self::Story => [0.80, 0.58, 0.20],
            Self::Favour => [0.20, 0.34, 0.60],
            Self::Work => [0.36, 0.51, 0.30],
            Self::Activity => [0.50, 0.30, 0.46],
            Self::Law => [0.78, 0.20, 0.14],
            Self::Home => [0.91, 0.86, 0.75],
        }
    }

    pub fn is_pale(self) -> bool {
        self == Self::Home
    }
}

/// Where it is.
#[derive(Clone, Debug, PartialEq)]
pub enum Aim {
    /// Wherever this one is now.
    Who(String),
    /// Metres east and north.
    At(Vec2),
}

#[derive(Clone, Debug, PartialEq)]
pub struct Goal {
    pub kind: Kind,
    /// A few words, such as the name of the one who waits.
    pub name: String,
    pub place: Place,
    pub aim: Aim,
    /// The talk, the deed, the step or the scene of the story that it is.
    pub id: Option<String>,
    /// The quest to which it belongs, and how far that has gone.
    pub stage: Option<Stage>,
}

/// What stands on the seal for it, on the compass, the map and in the book.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Seal {
    pub kind: Kind,
    pub letter: char,
    /// Which stage of its quest it is.
    pub number: Option<u8>,
    /// He follows it before all others.
    pub focus: bool,
}

impl Seal {
    /// For everything of this kind that has no letter of its own.
    pub fn of(kind: Kind) -> Self {
        Self {
            kind,
            letter: kind.letter(),
            number: None,
            focus: false,
        }
    }
}

/// Something to do in the story at which nobody waits to speak with him
/// (`assets/story/steps.json`).
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Step {
    id: String,
    #[serde(rename = "basis")]
    _basis: super::Basis,
    /// Whom one plays for it.
    by: String,
    kind: Kind,
    name: String,
    /// The talk in which he hears of it, and the one with which it is over.
    after: String,
    #[serde(default)]
    before: Option<String>,
    place: Place,
    /// Where it is: with somebody, or at this point.
    #[serde(default)]
    who: Option<String>,
    #[serde(default)]
    at: Option<[f32; 2]>,
    #[serde(default)]
    job: Option<Load>,
}

/// It is there while there is such work: before he has fetched the load, or
/// from then on.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Load {
    id: String,
    fetched: bool,
}

static STEPS: LazyLock<Vec<Step>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    struct Book {
        steps: Vec<Step>,
    }
    let text = include_str!("../../assets/story/steps.json");
    let book: Book = serde_json::from_str(text).expect("the steps of the story");
    book.steps
});

/// The talk in which he hears of a step.
pub(super) fn step_after(id: &str) -> Option<&'static str> {
    let step = STEPS.iter().find(|it| it.id == id);
    step.map(|it| it.after.as_str())
}

impl Step {
    fn is_open(&self, parish: &Parish) -> bool {
        let had = |talk: &String| parish.story.had.contains_key(talk);
        let work = self.job.as_ref().is_none_or(|load| {
            let open = Job::of(&load.id).is_some_and(|job| parish.hires(job).is_ok());
            open && load.fetched == parish.fetched
        });
        self.by == parish.story.who
            && had(&self.after)
            && !self.before.as_ref().is_some_and(had)
            && work
    }

    fn aim(&self) -> Option<Aim> {
        let who = self.who.clone().map(Aim::Who);
        who.or(self.at.map(|at| Aim::At(at.into())))
    }
}

/// The first road on the shortest way from one place to another.
pub fn road(from: Place, to: Place) -> Option<&'static Lock> {
    let mut seen = vec![from];
    let mut open: VecDeque<_> = Lock::out_of(from).map(|it| (it, it)).collect();
    while let Some((first, last)) = open.pop_front() {
        if last.to == to {
            return Some(first);
        }
        if !seen.contains(&last.to) {
            seen.push(last.to);
            open.extend(Lock::out_of(last.to).map(|it| (first, it)));
        }
    }
    None
}

impl Parish {
    /// All of which he knows. What is worth more comes first.
    pub fn goals(&self) -> Vec<Goal> {
        self.goals_seen_from(None)
    }

    /// The same with those who want to speak with him and whom he only sees, if
    /// he stands at this point.
    fn goals_seen_from(&self, eye: Option<Vec2>) -> Vec<Goal> {
        let mut all: Vec<_> = self.talks_wait(eye).collect();
        all.extend(self.scenes_wait());
        all.extend(self.steps_wait());
        let sees = |who: &str| eye.is_some_and(|eye| self.has_before_him(who, eye));
        all.extend(self.favours_wait(sees));
        all.extend(self.work_waits());
        all.extend(self.law_waits());
        all.extend(self.bed_waits());
        for it in &mut all {
            it.kind = it.stage.as_ref().map_or(it.kind, |it| it.kind);
        }
        all.sort_by_key(|it| it.kind);
        // Somebody may have two things to say. One sign is enough for him.
        let mut seen = vec![];
        all.retain(|it| {
            let new = !seen.contains(&(it.kind, it.aim.clone()));
            seen.push((it.kind, it.aim.clone()));
            new
        });
        all
    }

    /// The same with one sign for each quest and not for all that is open in it:
    /// what is over first, and of several such things the first stage.
    fn led_to(&self, mut all: Vec<Goal>) -> Vec<Goal> {
        all.retain(|it| !it.id.as_ref().is_some_and(|id| self.is_past(id)));
        let unseen = |it: &Stage| self.story.unseen.contains(&it.id);
        all.retain(|it| !it.stage.as_ref().is_some_and(unseen));
        let rank = |it: &Goal| {
            let ends = it.id.as_ref().and_then(|id| self.over_at(id));
            let ends = ends.map_or(i64::MAX, |it| it.day_number());
            (ends, it.stage.as_ref().map_or(0, |it| it.number))
        };
        let quest = |it: &Goal| it.stage.as_ref().map(|it| it.quest.clone());
        let mut first: BTreeMap<String, (usize, _)> = BTreeMap::new();
        for (n, it) in all.iter().enumerate() {
            let Some(quest) = quest(it) else { continue };
            let own = (n, rank(it));
            let best = first.entry(quest).or_insert(own);
            if own.1 < best.1 {
                *best = own;
            }
        }
        let shown = |n: usize, it: &Goal| quest(it).is_none_or(|it| first[&it].0 == n);
        let all = all.into_iter().enumerate();
        all.filter(|(n, it)| shown(*n, it))
            .map(|(_, it)| it)
            .collect()
    }

    /// Whoever has something to say to him now, where that one lives. Nobody
    /// is shown before he can know of it: somebody has told him, or he sees him.
    fn talks_wait(&self, eye: Option<Vec2>) -> impl Iterator<Item = Goal> + '_ {
        let open = self.who_is_due();
        // On the seat of a cart he has the driver beside him.
        let open = open.filter(|_| !self.sits_on_the_way());
        open.filter_map(move |talk| {
            let who = PEOPLE.get(&talk.with)?;
            let lives = |place: &Place| Rounds::at(*place).number(&who.id).is_some();
            // Whoever is at home in two places waits where the story needs him.
            let place = talk.place.or_else(|| Place::ALL.into_iter().find(lives));
            let seen = eye.is_some_and(|eye| self.has_before_him(&who.id, eye));
            let place = match place {
                _ if seen => self.place,
                Some(place) if self.has_heard_of(talk) => place,
                _ => return None,
            };
            // He hears what somebody is called when they speak.
            let begun = self.story.left.contains_key(&talk.id);
            let name = talk.called.clone().filter(|_| !begun);
            Some(Goal {
                kind: talk.kind,
                name: name.unwrap_or_else(|| who.known().into()),
                place,
                aim: Aim::Who(who.id.clone()),
                id: Some(talk.id.clone()),
                stage: Stage::of(&talk.id),
            })
        })
    }

    fn has_heard_of(&self, talk: &Talk) -> bool {
        let by = talk.known.as_ref().map(|it| it.by.as_ref());
        by.is_some_and(|by| by.is_none_or(|by| self.story.had.contains_key(by)))
    }

    /// That one is out of doors before his eyes, or in the same room.
    fn has_before_him(&self, who: &str, eye: Vec2) -> bool {
        self.folk.get(who).is_some_and(|it| {
            let rounds = Rounds::at(self.place);
            let place = rounds.place(&it.place).map(|n| &rounds.places[n]);
            let inside = place.is_some_and(|own| own.house.is_some());
            let sight = match () {
                () if inside => SIGHT[2],
                () if self.is_dark() => SIGHT[1],
                () => SIGHT[0],
            };
            it.awake() && Vec2::from(it.at).distance(eye) < sight
        })
    }

    /// What he has promised, or where somebody waits with more than words.
    fn steps_wait(&self) -> impl Iterator<Item = Goal> + '_ {
        let open = STEPS.iter().filter(|it| it.is_open(self));
        let open = open.filter(|_| !self.sits_on_the_way());
        open.filter_map(|it| {
            Some(Goal {
                kind: it.kind,
                name: it.name.clone(),
                place: it.place,
                aim: it.aim()?,
                id: Some(it.id.clone()),
                stage: Stage::of(&it.id),
            })
        })
    }

    /// The master, from a while before it begins until he has done his day.
    fn work_waits(&self) -> Option<Goal> {
        let calling = self.follows()?;
        let soon = (self.next_duty()).is_some_and(|at| (0. ..SOON).contains(&at.since(self.now)));
        (soon || self.next_task().is_some()).then(|| Goal {
            kind: Kind::Work,
            name: calling.name.clone(),
            place: Place::Wharram,
            aim: Aim::Who(calling.master.clone()),
            id: None,
            stage: Some(Stage::job(calling)),
        })
    }

    /// Those who still have money to get from him. While somebody is after him
    /// already nobody has to show him to them.
    fn law_waits(&self) -> Vec<Goal> {
        let owed = self.owed();
        let due = |it: &super::Debt| it.due.since(self.now) < DUE;
        let mut all: Vec<Goal> = vec![];
        for (_, it) in owed.iter().filter(|(_, it)| due(it)) {
            let aim = Aim::Who(it.to.clone());
            if all.iter().all(|goal| goal.aim != aim) {
                let sum = owed
                    .iter()
                    .filter(|(_, more)| more.to == it.to && due(more));
                let sum = sum.map(|(_, it)| it.sum).sum();
                all.push(Goal {
                    kind: Kind::Law,
                    name: format!("Pay {}", written(sum)),
                    place: Place::Wharram,
                    aim,
                    id: None,
                    stage: None,
                });
            }
        }
        all
    }

    fn bed_waits(&self) -> Option<Goal> {
        let place = (self.story.who == HIM).then_some(Place::Wharram)?;
        let rounds = Rounds::at(place);
        let mother = rounds.number("margaret")?;
        let bed = rounds.spot(mother, rounds.bed(mother)?)[0];
        Some(Goal {
            kind: Kind::Home,
            name: "Home".into(),
            place,
            aim: Aim::At(bed),
            id: None,
            stage: None,
        })
    }

    /// What stands on the seal for it, with the letters that the open quests
    /// have now (`letters`).
    pub fn seal(&self, goal: &Goal, letters: &BTreeMap<String, char>) -> Seal {
        let Some(stage) = &goal.stage else {
            return Seal::of(goal.kind);
        };
        let letter = stage.letter.or_else(|| letters.get(&stage.id).copied());
        Seal {
            kind: goal.kind,
            letter: letter.unwrap_or(goal.kind.letter()),
            number: (stage.all > 1).then_some(stage.number),
            focus: self.story.focus.as_ref() == Some(&stage.id),
        }
    }

    /// All of it for a map, each thing in its own place, with its seal and its name.
    pub fn all_there(&self) -> Vec<(Seal, Place, Vec2, String)> {
        let letters = self.letters();
        let there = |goal: Goal| {
            let (seal, at) = (self.seal(&goal, &letters), self.lies(&goal)?);
            Some((seal, goal.place, at, goal.name))
        };
        let all = self.led_to(self.goals());
        all.into_iter().filter_map(there).collect()
    }

    /// The point in its own place, if anybody can tell.
    fn lies(&self, goal: &Goal) -> Option<Vec2> {
        let who = match &goal.aim {
            Aim::At(at) => return Some(*at),
            Aim::Who(who) if self.is_dead(who) => return None,
            Aim::Who(who) => who,
        };
        let here = goal.place == self.place;
        let seen = self.folk.get(who).filter(|_| here);
        // Nobody has set him down yet, as after a night, but the story has a
        // spot for him.
        let stands = || {
            let mut all = self.who_stands().into_iter().filter(|_| here);
            all.find(|(own, ..)| own == who).map(|(_, [at, _], _)| at)
        };
        let seen = seen.map(|it| Vec2::from(it.at)).or_else(stands);
        seen.or_else(|| {
            let rounds = Rounds::at(goal.place);
            let days = rounds.days(self.now);
            let number = rounds.number(who)?;
            Some(rounds.whereabouts(&days, number, self.now).0)
        })
    }

    /// Where he has to go for it from here: to the thing itself, or to the road
    /// that leads to its place, and whether it is here at all.
    pub fn leads_to(&self, goal: &Goal) -> Option<(Vec2, bool)> {
        if goal.place != self.place {
            return Some((road(self.place, goal.place)?.at(0.), false));
        }
        Some((self.lies(goal)?, true))
    }

    /// The same with how far it is, for somebody who stands at this point.
    pub fn signs(&self, from: Vec2) -> Vec<(Goal, Vec2)> {
        let mut all = vec![];
        for mut goal in self.led_to(self.goals_seen_from(Some(from))) {
            let Some((at, here)) = self.leads_to(&goal) else {
                continue;
            };
            let far = at.distance(from);
            if goal.kind == Kind::Home && here && far < AT_HOME {
                continue;
            }
            // Nobody reads single metres from afar.
            let step = if far < 50. { 5. } else { 10. };
            if let Some(stage) = &goal.stage {
                goal.name = stage.line();
            }
            let far = (far / step).round() * step;
            goal.name = if here && far == 0. {
                // He stands before it.
                goal.name
            } else if here {
                format!("{}   {far} m", goal.name)
            } else {
                format!("{}, {}", goal.name, goal.place.name())
            };
            all.push((goal, at));
        }
        all
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Act, Calling, Date, Kinds, Moment, folk::Person, story::talks};

    fn begun() -> Parish {
        Parish::begin(&Kinds::read().unwrap(), &[])
    }

    #[test]
    fn every_kind_has_a_letter_that_is_no_point_of_the_compass() {
        let mut letters: Vec<_> = Kind::ALL.iter().map(|it| it.letter()).collect();
        letters.sort_unstable();
        letters.dedup();
        assert_eq!(letters.len(), Kind::ALL.len());
        assert!(letters.iter().all(|it| !"NESW".contains(*it)));
        for (i, kind) in Kind::ALL.iter().enumerate() {
            assert_eq!(*kind as usize, i);
        }
    }

    #[test]
    fn the_road_to_york_begins_at_the_edge_of_the_village() {
        let out = road(Place::Wharram, Place::York).unwrap();
        assert_eq!(out.to, Place::Way);
        assert_eq!(road(Place::Way, Place::York).unwrap().to, Place::York);
        assert!(road(Place::Wharram, Place::Wharram).is_none_or(|it| it.from == Place::Wharram));
    }

    #[test]
    fn whoever_has_something_to_say_is_shown_until_it_is_said() {
        let kinds = Kinds::read().unwrap();
        let first = &crate::parish::beginnings()[0];
        let mut it = Parish::begins(&kinds, first).unwrap();
        let waits = |it: &Parish| -> Vec<String> {
            let all = it.goals().into_iter();
            (all.filter(|goal| goal.kind == Kind::Story)
                .map(|goal| goal.name))
            .collect()
        };
        // There is more than one Richard in the village.
        assert_eq!(waits(&it), ["Richard Dobson"]);
        it.has_had("home-richard");
        assert_eq!(waits(&it), ["Margaret"]);
        it.buried.insert("margaret".into());
        assert!(waits(&it).is_empty());
    }

    /// William on this day, who has had these talks.
    fn william(day: &str, hour: f64, had: &[&str]) -> Parish {
        let mut it = begun();
        it.now = Moment::at(Date::read(day), hour);
        for talk in had {
            it.has_had(talk);
        }
        it
    }

    fn stands(it: &mut Parish, who: &str, at: [f32; 2], place: &str) {
        let person = Person {
            at,
            faces: [0., 1.],
            place: place.into(),
            does: Some(Act::Work),
            called: None,
        };
        it.folk.insert(who.into(), person);
    }

    fn named(it: &Parish, from: Vec2) -> Vec<(Kind, String)> {
        let all = it.goals_seen_from(Some(from)).into_iter();
        let asked = all.filter(|goal| [Kind::Story, Kind::Favour].contains(&goal.kind));
        asked.map(|goal| (goal.kind, goal.name)).collect()
    }

    #[test]
    fn every_talk_and_every_step_says_what_it_is_and_how_he_hears_of_it() {
        let find = |id: &str| talks().iter().find(|it| it.id == id);
        for it in talks() {
            assert!([Kind::Story, Kind::Favour].contains(&it.kind), "{}", it.id);
            if let Some(by) = it.known.as_ref().and_then(|it| it.by.as_deref()) {
                let by = find(by).unwrap_or_else(|| panic!("{}: there is no {by}", it.id));
                assert_eq!(by.by, it.by, "{}: somebody else has heard it", it.id);
            }
            // Before somebody has said his name the compass does not know it.
            if let Some(called) = &it.called {
                let name = &PEOPLE[&it.with].name;
                assert!(name.split(' ').all(|own| !called.contains(own)), "{called}");
                assert!(it.known.is_none(), "{}: he has been told of him", it.id);
            }
        }
        for it in STEPS.iter() {
            let from = find(&it.after).expect("a talk that sends him there");
            assert_eq!(from.by, it.by);
            assert!(it.before.as_deref().is_none_or(|id| find(id).is_some()));
            assert!([Kind::Story, Kind::Favour].contains(&it.kind));
            assert!(it.who.is_some() != it.at.is_some(), "{}", it.name);
            assert!(it.job.as_ref().is_none_or(|own| Job::of(&own.id).is_some()));
            if let Some(who) = &it.who {
                let there = Rounds::at(it.place).number(who);
                assert!(there.is_some(), "{who} is never there");
            }
        }
    }

    #[test]
    fn nobody_is_shown_before_he_can_know_of_him() {
        // Nobody has told William of a carter. He stands in the village.
        let mut it = william("1369-11-16", 14., &[]);
        assert!(named(&it, Vec2::ZERO).is_empty());
        it.place = Place::York;
        stands(&mut it, "simon-tait", [-450., 20.], "bootham-cart");
        assert!(named(&it, Vec2::new(-300., 20.)).is_empty(), "too far away");
        let near = named(&it, Vec2::new(-420., 20.));
        assert_eq!(near, [(Kind::Story, "A carter".to_owned())]);
        // They have begun to speak, and he has gone away in the middle of it.
        it.story.left.insert("carrier".into(), "sings".into());
        let near = named(&it, Vec2::new(-420., 20.));
        assert!(near[0].1.starts_with("Simon"), "{near:?}");
        it.story.left.clear();
        // The map only has what somebody has told him.
        assert!(it.goals().iter().all(|goal| goal.kind != Kind::Story));
        // By night the constable is not seen from the other end of the lane.
        let mut it = william("1368-09-05", 21.5, &[]);
        stands(&mut it, "henry-rogerson", [0., 0.], "green");
        let henry = |far| {
            named(&it, Vec2::new(0., far))
                .iter()
                .any(|it| it.1.starts_with("Henry"))
        };
        assert!(henry(9.) && !henry(30.));
    }

    #[test]
    fn neighbours_who_ask_for_something_are_favours() {
        let far = Vec2::new(0., 900.);
        let mut it = william("1368-09-05", 8., &["home-richard", "home-margaret"]);
        assert!(!named(&it, far).iter().any(|it| it.0 == Kind::Favour));
        it.has_had("home-table");
        it.has_had("first-night");
        let favours = |it: &Parish| {
            let all = named(it, far).into_iter();
            all.filter(|it| it.0 == Kind::Favour).collect::<Vec<_>>()
        };
        assert_eq!(favours(&it), [(Kind::Favour, "Alan".to_owned())]);
        // John Carter calls him when he comes by.
        stands(&mut it, "john-carter", [20., -10.], "stable-yard");
        let asked = named(&it, Vec2::new(10., 0.));
        assert!(asked.contains(&(Kind::Favour, "John Carter".to_owned())) || asked.len() > 1);
    }

    #[test]
    fn the_day_with_the_reapers_goes_from_the_house_to_the_oven_and_is_over() {
        let far = Vec2::new(0., 900.);
        let mut it = william(
            "1368-09-05",
            7.,
            &["home-table", "first-night", "first-work"],
        );
        let step = |it: &Parish| {
            let all = it.goals_seen_from(Some(far)).into_iter();
            let mut all = all.filter(|goal| matches!(goal.aim, Aim::At(_)));
            all.find(|goal| goal.kind == Kind::Favour)
        };
        let dough = step(&it).unwrap();
        assert_eq!(dough.name, "Dough for Walter's reapers");
        it.fetched = true;
        let bread = step(&it).unwrap();
        assert_eq!(bread.name, "Bread for Walter's reapers");
        assert_ne!(dough.aim, bread.aim);
        let job = Job::of(crate::parish::REAPERS).unwrap();
        it.earn(job).unwrap();
        assert!(step(&it).is_none(), "he has had his day");
        let mut late = william("1368-09-05", 13., &["first-work"]);
        assert!(step(&late).is_none(), "nobody takes him on after noon");
        late.now = Moment::at(Date::read("1368-10-20"), 7.);
        assert!(step(&late).is_none(), "the harvest is in");
    }

    #[test]
    fn the_cart_waits_for_him_until_he_sits_on_it() {
        let cart = |it: &Parish| {
            let mut all = it.goals().into_iter();
            all.any(|goal| goal.name == "Simon Tait's cart" && goal.place == Place::York)
        };
        let mut it = william("1369-11-17", 9., &[]);
        assert!(!cart(&it));
        it.has_had("carrier");
        assert!(cart(&it));
        it.has_had("on-the-seat");
        assert!(!cart(&it));
    }

    #[test]
    fn home_is_shown_from_afar_and_not_beside_his_bed() {
        let mut it = begun();
        let home = |it: &Parish, from| {
            (it.signs(from).into_iter()).find(|(goal, _)| goal.kind == Kind::Home)
        };
        let (goal, bed) = home(&it, Vec2::splat(400.)).unwrap();
        assert!(goal.name.starts_with("Home   ") && goal.name.ends_with(" m"));
        assert!(home(&it, bed).is_none());
        // From York it is the road that he has to find first.
        it.place = Place::York;
        let (goal, at) = home(&it, bed).unwrap();
        assert_eq!(at, road(Place::York, Place::Wharram).unwrap().at(0.));
        assert!(goal.name.starts_with("Home, "), "{}", goal.name);
    }

    #[test]
    fn his_work_waits_from_the_morning_until_it_is_done() {
        let mut it = begun();
        let waits = |it: &Parish| it.goals().iter().any(|goal| goal.kind == Kind::Work);
        assert!(!waits(&it));
        let smith = Calling::under("nicholas").unwrap();
        it.serve(smith);
        let duty = it.next_duty().unwrap();
        it.now = duty.after(-2. * 3600.);
        assert!(waits(&it));
        it.now = duty.after(-6. * 3600.);
        assert!(!waits(&it));
        it.now = duty.after(60.);
        assert!(waits(&it));
    }

    #[test]
    fn a_debt_is_shown_once_it_is_nearly_due() {
        let mut it = begun();
        let due = it.owed()[0].1.due;
        let waits = |it: &Parish| it.goals().iter().any(|goal| goal.kind == Kind::Law);
        it.now = due.after(-20. * DAY);
        assert!(!waits(&it));
        it.now = due.after(-10. * DAY);
        assert!(waits(&it));
    }
}
