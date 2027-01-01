//! What stands round the talks of the story: when a scene is, who stands where,
//! what he can do there, what lies there, and what people say of it afterwards.
//! Each scene is a file in `assets/story/scenes` (docs/story/scene-files.md).
//! Talks and acts have their names in common in what he remembers.
use super::{
    Basis, MORNING, Moment, Parish, Place, Purse, Thing,
    goals::{Aim, Goal, Kind},
    money::PENNY,
    quests::Stage,
    story::{Day, meets},
};
use glam::Vec2;
use serde::Deserialize;
use std::{collections::BTreeMap, sync::LazyLock};

/// When something holds. What is left out holds always.
#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct When {
    after: Vec<String>,
    before: Vec<String>,
    #[serde(rename = "if")]
    needs: Vec<String>,
    days: Option<(Day, Day)>,
    hours: Option<[f64; 2]>,
}

/// Fields that nobody knows. There must not be any.
type Rest = BTreeMap<String, serde_json::Value>;

#[derive(Debug, Deserialize)]
pub struct Scene {
    pub id: String,
    #[serde(rename = "arc")]
    _arc: String,
    #[serde(rename = "basis")]
    _basis: Basis,
    #[serde(default = "super::story::william")]
    by: String,
    /// "Until the manor court"
    pub name: String,
    /// The day and the hour at which he should be there.
    #[serde(default)]
    when: Option<(Day, f64)>,
    /// The last day on which he can still come, if it is another one.
    #[serde(default)]
    until: Option<Day>,
    #[serde(default, rename = "where")]
    there: Option<There>,
    #[serde(default)]
    after: Vec<String>,
    #[serde(default, rename = "if")]
    needs: Vec<String>,
    /// One of these ends it.
    #[serde(default)]
    over: Vec<String>,
    #[serde(default)]
    missed: Option<Missed>,
    /// Days that do not go by without him.
    #[serde(default)]
    holds: Vec<Hold>,
    #[serde(default)]
    stands: Vec<Stands>,
    /// What is open to him that is shut otherwise.
    #[serde(default)]
    opens: Vec<Opens>,
    #[serde(default)]
    acts: Vec<Does>,
    #[serde(default)]
    props: Vec<Prop>,
    #[serde(default)]
    news: Vec<Told>,
    #[serde(flatten)]
    rest: Rest,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct There {
    place: Place,
    #[serde(default)]
    who: Option<String>,
    #[serde(default)]
    at: Option<[f32; 2]>,
}

/// A day on which the story cannot go on without him, in the place of its
/// scene. Until he has done something the clock stops there, and he can neither
/// wait nor sleep any longer than that.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Hold {
    day: Day,
    /// The hour at which the day begins for him, and the one at which the clock
    /// stops.
    hours: [f64; 2],
    until: String,
}

impl Hold {
    fn hour(&self, n: usize) -> Moment {
        self.day.starts().after(3600. * self.hours[n])
    }
}

/// What comes of it if the day goes by without him.
#[derive(Debug, Default, Deserialize)]
#[serde(default, deny_unknown_fields)]
struct Missed {
    sets: BTreeMap<String, String>,
    /// Things that somebody has taken from him or for him meanwhile.
    gives: BTreeMap<String, i32>,
    says: String,
}

#[derive(Debug, Deserialize)]
struct Stands {
    place: Place,
    /// Each of them, where he stands, and what he looks at.
    who: BTreeMap<String, [[f32; 2]; 2]>,
    /// Those who sit there. The point is where the feet are before the seat.
    #[serde(default)]
    sits: Vec<String>,
    #[serde(flatten)]
    when: When,
    #[serde(flatten)]
    rest: Rest,
}

#[derive(Debug, Deserialize)]
struct Opens {
    what: Shuts,
    #[serde(flatten)]
    when: When,
    #[serde(flatten)]
    rest: Rest,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "kebab-case")]
enum Shuts {
    /// The lord's barn, which two of his men guard.
    Barn,
}

/// Something that he does with his own hands.
#[derive(Debug, Deserialize)]
pub struct Does {
    pub id: String,
    pub(super) place: Place,
    at: [f32; 2],
    /// Metres above the ground, and how near he has to be.
    #[serde(default = "waist")]
    pub high: f32,
    #[serde(default = "arm")]
    pub reach: f32,
    pub line: String,
    /// With a name the compass leads there.
    #[serde(default)]
    name: Option<String>,
    #[serde(default = "story")]
    kind: Kind,
    #[serde(default)]
    pub says: String,
    #[serde(default)]
    sets: BTreeMap<String, String>,
    #[serde(default)]
    gives: BTreeMap<String, i32>,
    #[serde(default)]
    pence: i32,
    /// Hours that go by with it.
    #[serde(default)]
    pub passes: f64,
    /// Instead of them he sleeps until this hour.
    #[serde(default)]
    pub wakes: Option<f64>,
    /// Where he is when they have gone by, and what he looks at.
    #[serde(default)]
    pub to: Option<[[f32; 2]; 2]>,
    /// With it the story goes on at another beginning (`beginnings.json`).
    #[serde(default)]
    begins: Option<String>,
    #[serde(flatten)]
    when: When,
    #[serde(flatten)]
    rest: Rest,
}

fn waist() -> f32 {
    1.
}

fn arm() -> f32 {
    1.6
}

fn story() -> Kind {
    Kind::Story
}

/// Something that lies there.
#[derive(Debug, Deserialize)]
pub struct Prop {
    pub object: String,
    place: Place,
    /// Metres east, north and above the ground.
    pub at: [f32; 3],
    /// Degrees round the upright, and how far it leans to the east and north.
    #[serde(default)]
    pub turn: f32,
    #[serde(default)]
    pub leans: [f32; 2],
    #[serde(flatten)]
    when: When,
    #[serde(flatten)]
    rest: Rest,
}

/// What somebody says of it, or what one can ask him.
#[derive(Debug, Deserialize)]
pub struct Told {
    pub id: String,
    /// Nobody by name is anybody in the village who is grown up.
    #[serde(default)]
    who: Vec<String>,
    #[serde(default)]
    pub ask: Option<String>,
    pub say: String,
    #[serde(flatten)]
    when: When,
    #[serde(flatten)]
    rest: Rest,
}

macro_rules! scenes {
    ($($name:literal),* $(,)?) => {
        &[$(($name, include_str!(concat!("../../assets/story/scenes/", $name, ".json")))),*]
    };
}

const FILES: &[(&str, &str)] = scenes![
    "asking-agnes",
    "asking-magota",
    "asking-maud",
    "asking-richard",
    "asking-thomas",
    "asking-walter",
    "asking",
    "camp",
    "chosen",
    "evening",
    "home",
    "market",
    "seals",
    "threshing",
    "work"
];
/// Somebody else has a scene of his own for the tests.
#[cfg(test)]
const TRY: &[(&str, &str)] = &[("try", include_str!("scenes/try.json"))];
#[cfg(not(test))]
const TRY: &[(&str, &str)] = &[];

static SCENES: LazyLock<Vec<Scene>> = LazyLock::new(|| {
    let read = |(name, text): &(&str, &str)| {
        let it: Scene =
            serde_json::from_str(text).unwrap_or_else(|why| panic!("the scene {name}: {why}"));
        let strange: Vec<_> = it.strange().collect();
        assert!(strange.is_empty(), "the scene {name}: what is {strange:?}?");
        it
    };
    FILES.iter().chain(TRY).map(read).collect()
});

impl When {
    fn holds(&self, parish: &Parish) -> bool {
        let had = |id: &String| parish.story.had.contains_key(id);
        let now = parish.now;
        let days = (self.days.as_ref())
            .is_none_or(|(first, last)| first.starts() <= now && now < last.ends());
        let hour = now.hour();
        let hours = (self.hours).is_none_or(|[from, until]| {
            if from <= until {
                (from..until).contains(&hour)
            } else {
                hour >= from || hour < until
            }
        });
        days && hours
            && self.after.iter().all(had)
            && !self.before.iter().any(had)
            && meets(&self.needs, &parish.story.flags)
    }
}

impl Does {
    /// The end of its last day.
    pub(super) fn ends(&self) -> Option<Moment> {
        self.when.days.as_ref().map(|(_, last)| last.ends())
    }

    /// What he has to do before it.
    pub(super) fn comes_after(&self) -> impl Iterator<Item = &String> {
        self.when.after.iter()
    }

    /// Something that he has done leads to it.
    pub(super) fn follows(&self, had: &BTreeMap<String, Moment>) -> bool {
        let after = &self.when.after;
        !after.is_empty() && after.iter().all(|it| had.contains_key(it))
    }
}

/// What he does himself in the story, by its name there.
pub(super) fn deed(id: &str) -> Option<&'static Does> {
    SCENES.iter().flat_map(|it| &it.acts).find(|it| it.id == id)
}

pub(super) fn is_scene(id: &str) -> bool {
    SCENES.iter().any(|it| it.id == id)
}

/// Those to which the compass leads.
#[cfg(test)]
pub(super) fn deeds_with_a_name() -> impl Iterator<Item = (&'static str, &'static str)> {
    let all = (SCENES.iter()).flat_map(|it| it.acts.iter().map(|act| (it.by.as_str(), act)));
    let all = all.filter(|(_, it)| it.name.is_some());
    all.map(|(by, it)| (by, it.id.as_str()))
}

impl Scene {
    fn strange(&self) -> impl Iterator<Item = &String> {
        let rest = (self.stands.iter().map(|it| &it.rest))
            .chain(self.opens.iter().map(|it| &it.rest))
            .chain(self.acts.iter().map(|it| &it.rest))
            .chain(self.props.iter().map(|it| &it.rest))
            .chain(self.news.iter().map(|it| &it.rest));
        rest.chain([&self.rest]).flat_map(BTreeMap::keys)
    }

    fn is_over(&self, parish: &Parish) -> bool {
        let story = &parish.story;
        story.missed.contains(&self.id) || self.over.iter().any(|it| story.had.contains_key(it))
    }

    /// He knows that it is to come.
    fn is_told(&self, parish: &Parish) -> bool {
        self.after
            .iter()
            .all(|it| parish.story.had.contains_key(it))
            && meets(&self.needs, &parish.story.flags)
    }

    /// The end of the last day on which it can still be.
    fn ends(&self) -> Option<Moment> {
        let day = self.when.as_ref().map(|(day, _)| day);
        self.until.as_ref().or(day).map(Day::ends)
    }

    fn begins(&self) -> Option<Moment> {
        self.when
            .as_ref()
            .map(|(day, hour)| day.starts().after(3600. * hour))
    }
}

/// Another day on which the story needs him.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Next {
    /// None if he cannot know of it.
    pub name: Option<&'static str>,
    /// The hour at which he should be there, and the morning of that day.
    pub at: Moment,
    pub morning: Moment,
}

impl Parish {
    fn scenes(&self) -> impl Iterator<Item = &'static Scene> + Clone + use<> {
        let who = self.story.who.clone();
        SCENES.iter().filter(move |it| it.by == who)
    }

    /// The days that wait for him in this place.
    fn held(&self) -> impl Iterator<Item = (&'static Scene, &'static Hold)> + '_ {
        let here = |it: &&Scene| it.there.as_ref().is_some_and(|it| it.place == self.place);
        let all = self.scenes().filter(here);
        let all = all.flat_map(|it| it.holds.iter().map(move |hold| (it, hold)));
        all.filter(|(_, hold)| !self.story.had.contains_key(&hold.until))
    }

    /// How many seconds can still go by until the story needs him. Without an
    /// end there are as many as he likes.
    pub fn can_pass(&self) -> f64 {
        let today = self.held().filter(|(_, it)| it.day.starts() <= self.now);
        let left = today.map(|(_, it)| it.hour(1).since(self.now).max(0.));
        left.fold(f64::INFINITY, f64::min)
    }

    /// Such a day has gone by all the same, in a game from before there were
    /// any. It begins again, and he has missed nothing.
    pub(super) fn begins_the_day_again(&mut self) {
        let gone = self.held().find(|(_, it)| it.day.ends() <= self.now);
        let Some((scene, day)) = gone else {
            return;
        };
        self.now = day.hour(0);
        self.story.missed.remove(&scene.id);
        for flag in scene.missed.iter().flat_map(|it| it.sets.keys()) {
            self.story.flags.remove(flag);
        }
        self.folk.clear();
        self.errands.clear();
    }

    /// The next day on which something of the story is, from tomorrow on.
    pub fn next_scene(&self) -> Option<Next> {
        let tomorrow = Moment::at(self.now.date(), 24.);
        let all = self.scenes().filter(|it| !it.is_over(self));
        let all = all.filter_map(|it| {
            let at = it.begins().filter(|at| *at >= tomorrow)?;
            Some(Next {
                name: it.is_told(self).then_some(it.name.as_str()),
                at,
                morning: Moment::at(at.date(), MORNING),
            })
        });
        all.min_by(|a, b| a.at.since(b.at).total_cmp(&0.))
    }

    /// Whom the story needs at a certain spot in this place now.
    pub fn who_stands(&self) -> Vec<(&'static str, [Vec2; 2], bool)> {
        let all = self.scenes().flat_map(|it| &it.stands);
        let all = all.filter(|it| it.place == self.place && it.when.holds(self));
        let all = all.flat_map(|it| it.who.iter().map(move |who| (it, who)));
        all.map(|(it, (who, at))| (who.as_str(), at.map(Vec2::from), it.sits.contains(who)))
            .collect()
    }

    /// The lord's men have been told to let him into the barn.
    pub(super) fn may_enter_the_barn(&self) -> bool {
        let mut all = self.scenes().flat_map(|it| &it.opens);
        all.any(|it| matches!(it.what, Shuts::Barn) && it.when.holds(self))
    }

    /// What he could do of it in this place now.
    pub fn deeds_of_the_story(&self) -> impl Iterator<Item = (&'static Does, Vec2)> + '_ {
        let all = self.scenes().flat_map(|it| &it.acts);
        all.filter(|it| it.place == self.place && self.can_do(it))
            .map(|it| (it, it.at.into()))
    }

    fn can_do(&self, it: &Does) -> bool {
        !self.story.had.contains_key(&it.id) && it.when.holds(self) && self.can_give(&it.gives)
    }

    /// He has all that he would have to hand over.
    pub(super) fn can_give(&self, gives: &BTreeMap<String, i32>) -> bool {
        let less = gives.iter().filter(|(_, n)| **n < 0);
        less.into_iter()
            .all(|(kind, n)| self.has_of(kind) >= n.unsigned_abs())
    }

    /// He gets these things, and hands over those with a minus.
    pub(super) fn exchanges(&mut self, gives: &BTreeMap<String, i32>) {
        for (kind, n) in gives {
            for _ in 0..n.unsigned_abs() {
                if *n > 0 {
                    self.man.carry(Thing::new(kind));
                    continue;
                }
                let own = self.man.loose().find(|(_, it)| it.kind == *kind);
                let own = own.map(|(at, _)| at);
                own.and_then(|at| self.man.give(at));
            }
        }
    }

    pub(super) fn is_paid_or_pays(&mut self, pence: i32) {
        let farthings = pence.unsigned_abs() * PENNY;
        if pence > 0 {
            self.man.purse.add(Purse::of(farthings));
        } else if farthings > 0 && !self.man.purse.pay(farthings) {
            eprintln!("He has not enough for this: {pence}");
        }
    }

    /// What follows from it: a value for a choice, or with a sign so much more
    /// or less of a number.
    pub(super) fn sets(&mut self, sets: &BTreeMap<String, String>) {
        for (flag, value) in sets {
            let flags = &mut self.story.flags;
            let more = value
                .starts_with(['+', '-'])
                .then(|| value.parse::<i64>().ok());
            if let Some(more) = more.flatten() {
                let had = flags.get(flag).and_then(|it| it.parse::<i64>().ok());
                flags.insert(flag.clone(), (had.unwrap_or(0) + more).to_string());
            } else {
                flags.insert(flag.clone(), value.clone());
            }
        }
    }

    pub fn does(&mut self, deed: &'static Does) {
        self.sets(&deed.sets);
        self.is_paid_or_pays(deed.pence);
        self.exchanges(&deed.gives);
        self.has_had(&deed.id);
        self.story.begins.clone_from(&deed.begins);
    }

    /// What lies in this place because of the story.
    pub fn props(&self) -> impl Iterator<Item = &'static Prop> + '_ {
        let all = self.scenes().flat_map(|it| &it.props);
        all.filter(|it| it.place == self.place && it.when.holds(self))
    }

    /// The first thing that somebody has to say about it now. Everything is
    /// said once.
    pub fn news_from(&self, who: &str) -> Option<&'static Told> {
        self.news(who).find(|it| it.ask.is_none())
    }

    /// What one can ask somebody about it.
    pub fn news_for(&self, who: &str) -> Vec<&'static Told> {
        self.news(who).filter(|it| it.ask.is_some()).collect()
    }

    fn news<'a>(&'a self, who: &'a str) -> impl Iterator<Item = &'static Told> + 'a {
        let all = self.scenes().flat_map(|it| &it.news);
        // Whoever has it by name comes before those who say it for all.
        let named = |own: bool| move |it: &&Told| it.who.is_empty() != own;
        let own = all.clone().filter(named(true));
        let own = own.filter(move |it| it.who.iter().any(|it| it == who));
        let all = own.chain(all.filter(named(false)));
        // Nobody says that somebody waits for him who is dead.
        let names = |say: &str| {
            let dead = super::PEOPLE.values().filter(|it| self.is_dead(&it.id));
            dead.into_iter().any(|it| say.contains(it.known()))
        };
        let all = all.filter(move |it| !names(&it.say));
        all.filter(|it| !self.story.told.contains(&it.id) && it.when.holds(self))
    }

    pub fn tells_news(&mut self, it: &Told) {
        self.story.told.insert(it.id.clone());
    }

    /// The scenes to which he should have come and did not. What that brings is
    /// done, and what he hears of it comes back.
    pub fn was_not_there(&mut self) -> Vec<&'static str> {
        let mut says = vec![];
        for it in self.scenes() {
            let gone = it.ends().is_some_and(|end| end <= self.now);
            if !gone || it.over.is_empty() || it.is_over(self) {
                continue;
            }
            self.story.missed.insert(it.id.clone());
            let Some(missed) = &it.missed else {
                continue;
            };
            self.sets(&missed.sets);
            self.exchanges(&missed.gives);
            // Nobody hears that he has missed what he did not know of.
            if it.is_told(self) && !missed.says.is_empty() {
                says.push(missed.says.as_str());
            }
        }
        says
    }

    /// Where the story waits for him today, without somebody who has something
    /// to say already.
    pub(super) fn scenes_wait(&self) -> impl Iterator<Item = Goal> + '_ {
        let today = |it: &&Scene| {
            let day = it.when.as_ref().map(|(day, _)| day.starts());
            let on = day.zip(it.ends());
            on.is_some_and(|(from, to)| from <= self.now && self.now < to)
        };
        let all = self
            .scenes()
            .filter(|it| it.is_told(self) && !it.is_over(self));
        let all = all.filter(today).filter_map(|it| {
            let there = it.there.as_ref()?;
            let who = there.who.clone().map(Aim::Who);
            Some(Goal {
                kind: Kind::Story,
                name: it.name.clone(),
                place: there.place,
                aim: who.or(there.at.map(|at| Aim::At(at.into())))?,
                id: Some(it.id.clone()),
                stage: Stage::of(&it.id),
            })
        });
        let deeds = self.scenes().flat_map(|it| &it.acts);
        let deeds = deeds.filter(|it| self.can_do(it)).filter_map(|it| {
            Some(Goal {
                kind: it.kind,
                name: it.name.clone()?,
                place: it.place,
                aim: Aim::At(it.at.into()),
                id: Some(it.id.clone()),
                stage: Stage::of(&it.id),
            })
        });
        all.chain(deeds)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Kinds, PEOPLE};

    fn ewen(day: i64, hour: f64) -> Parish {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        it.story.who = "ewen".into();
        let (year, month) = (1368, 9);
        it.now = Moment::at(Date { year, month, day }, hour);
        it
    }

    #[test]
    fn he_buys_and_hands_over_and_people_speak_of_it_once() {
        let mut it = ewen(20, 9.);
        let lines = |it: &Parish| {
            it.deeds_of_the_story()
                .map(|(it, _)| &*it.line)
                .collect::<Vec<_>>()
        };
        assert_eq!(it.who_stands().len(), 1);
        assert!(it.scenes_wait().any(|goal| goal.name == "The fair"));
        for line in ["Buy the loaf", "Give it to him"] {
            assert_eq!(lines(&it), [line]);
            let next = it.deeds_of_the_story().next().unwrap().0;
            it.does(next);
        }
        assert!(lines(&it).is_empty() && it.who_stands().is_empty());
        assert_eq!(
            (it.story.flags["loaves"].as_str(), it.has_of("loaf")),
            ("1", 0)
        );
        assert_eq!((it.man.purse.sum(), it.props().count()), (8 * PENNY, 1));
        // What concerns somebody himself comes first.
        for say in ["I saw you at the fair.", "They say there was a fair."] {
            let news = it.news_from("nicholas").unwrap();
            assert_eq!(news.say, say);
            it.tells_news(news);
        }
        assert!(it.news_from("nicholas").is_none());
        assert_eq!(it.news_for("alan").len(), 1);
        it.now = it.now.after(super::super::DAY);
        assert!(it.was_not_there().is_empty());
    }

    #[test]
    fn the_day_comes_without_him_and_only_once() {
        let mut it = ewen(5, 21.);
        let next = it.next_scene().unwrap();
        assert_eq!(
            (next.name, next.morning.hour()),
            (Some("The fair"), MORNING)
        );
        it.now = next.morning;
        assert!(it.next_scene().is_none() && it.was_not_there().is_empty());
        it.now = it.now.after(super::super::DAY);
        assert_eq!(it.was_not_there(), ["The fair is over."]);
        assert_eq!(it.story.flags["fair"], "missed");
        assert!(it.was_not_there().is_empty());
    }

    /// Everybody and everything that a scene names is there, and its names are
    /// its own.
    #[test]
    fn a_scene_names_only_what_there_is() {
        let kinds = Kinds::read().unwrap();
        let mut ids = std::collections::BTreeSet::new();
        for it in SCENES.iter() {
            assert!(it.name.len() <= 28, "{}", it.name);
            let who = (it.stands.iter().flat_map(|it| it.who.keys()))
                .chain(it.news.iter().flat_map(|it| &it.who))
                .chain(it.there.iter().filter_map(|it| it.who.as_ref()));
            for who in who {
                assert!(PEOPLE.contains_key(who), "{}: who is {who}?", it.id);
            }
            for kind in it.acts.iter().flat_map(|it| it.gives.keys()) {
                assert!(kinds.get(kind).is_some(), "{}: what is {kind}?", it.id);
            }
            let own = (it.acts.iter().map(|it| &it.id)).chain(it.news.iter().map(|it| &it.id));
            for id in own {
                assert!(ids.insert(id.clone()), "{id} is there twice");
            }
            for say in it
                .news
                .iter()
                .flat_map(|it| [Some(&it.say), it.ask.as_ref()])
                .flatten()
            {
                assert!(say.is_ascii() && say.len() < 170, "{say}");
            }
        }
    }
}
