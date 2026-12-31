//! What people ask him for, and what comes of it. Whoever needs something says
//! so when he stands before him, and he promises it or not. Then he brings it,
//! does it, or tells somebody something, and there is often more than one way
//! to say it. In the end he is thanked and paid, and they remember how he has
//! done it. All of it is data (`assets/life/favours.json`).
use super::{
    Basis, Kinds, Moment, PEOPLE, Parish, Place, Purse, Rounds, Thing,
    goals::{Aim, Goal, Kind},
    money::{PENNY, written},
    rounds::{chance, seed},
    story::{Asks, Choice, PLAYER, START, Talk, Turn},
};
use glam::Vec2;
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, sync::LazyLock};

/// So many of those who ask only once in the story do so at a time. The next
/// one begins when he has done with one of them.
const ONCE: usize = 4;
/// Farthings more that somebody trusts him with for every step that he thinks
/// better of him, up to so many of them.
const TRUST: u32 = 4;
const MOST: i32 = 8;
/// Water is fetched at the nearer one of these. (`assets/life/places.json`)
const WATER: [&str; 2] = ["pond", "ford"];
/// So many places in a yard would do for work.
const YARD: usize = 5;
/// The part of a talk in which he is thanked.
const THANKS: &str = "thanks";

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Favour {
    pub id: String,
    #[serde(rename = "basis")]
    _basis: Basis,
    who: Vec<String>,
    /// By month and day, the first one and the one after the last.
    days: Option<[String; 2]>,
    every: Option<u32>,
    /// What he hears from over the lane.
    pub calls: String,
    asks: Vec<String>,
    yes: String,
    no: String,
    pub steps: Vec<Step>,
    waits: String,
    /// One for each way, or the last one for all that follow.
    thanks: Vec<String>,
    #[serde(default)]
    farthings: u32,
    #[serde(default)]
    gets: String,
    good: i32,
}

#[derive(Debug, Deserialize)]
#[serde(untagged)]
pub enum Step {
    Bring(Bring),
    Work(Toil),
    /// So many pails from where the water is to the yard.
    Water {
        water: u32,
    },
    Tell(Tell),
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Bring {
    /// The kind of a thing in `assets/life/things`.
    pub bring: String,
    pub count: u32,
}

/// Work with a tool in the yard of whoever has asked.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Toil {
    /// The movement in `assets/life/crafts.json`, and how often it takes.
    pub work: String,
    pub rounds: u32,
    pub line: String,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Tell {
    pub tell: String,
    /// What that one says before he has said anything.
    #[serde(default)]
    opens: Option<String>,
    ways: Vec<Way>,
}

/// What he could say, and what comes of it.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Way {
    say: String,
    answer: String,
    #[serde(default)]
    pence: u32,
    #[serde(default)]
    good: BTreeMap<String, i32>,
    /// Other thanks and another pay than for the favour itself.
    #[serde(default)]
    thanks: Option<String>,
    #[serde(default)]
    farthings: Option<u32>,
    #[serde(default)]
    gets: Option<String>,
}

/// What he has promised, and how far he is with it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Promise {
    pub who: String,
    pub since: Moment,
    #[serde(default)]
    pub step: usize,
    /// Of the things of this step. A pail counts once when it is full and once
    /// when it stands where it belongs.
    #[serde(default)]
    pub done: u32,
    /// Which way he has taken in the steps with a choice, the last one last.
    #[serde(default)]
    pub ways: Vec<[usize; 2]>,
}

/// One line about something that he has promised.
#[derive(Clone, Debug, PartialEq)]
pub struct Promised {
    pub what: String,
    /// To whom, and what that one says when he comes without it.
    pub who: String,
    pub says: String,
    pub farthings: u32,
    /// The kind of thing, the work or the sign that goes with it.
    pub picture: String,
}

/// All of it that lasts.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Favours {
    pub taken: BTreeMap<String, Promise>,
    done: BTreeMap<String, Moment>,
    /// On which day he has said no.
    refused: BTreeMap<String, i64>,
    /// How much better somebody thinks of him than on the first day.
    pub good: BTreeMap<String, i32>,
}

impl Favours {
    pub fn is_new(&self) -> bool {
        *self == Self::default()
    }

    /// So many farthings more somebody lets him owe for what he has done.
    pub(super) fn trust(&self, who: &str) -> u32 {
        let good = self.good.get(who).copied().unwrap_or(0);
        TRUST * good.clamp(0, MOST) as u32
    }
}

/// What he says about a favour in a talk.
#[derive(Clone, Debug, PartialEq)]
pub enum Deal {
    Takes(String, String),
    Refuses(String),
    Tells(String, usize),
    /// He hands over what he has of it, or says that it is done.
    Gives(String),
}

static ALL: LazyLock<Vec<Favour>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct File {
        #[serde(rename = "about")]
        _about: String,
        favours: Vec<Favour>,
    }
    let text = include_str!("../../assets/life/favours.json");
    let file: File = serde_json::from_str(text).expect("what the village asks him for");
    file.favours
});

impl Favour {
    pub fn of(id: &str) -> Option<&'static Self> {
        ALL.iter().find(|it| it.id == id)
    }

    fn is_time(&self, now: Moment) -> bool {
        let date = now.date();
        let name = format!("{:02}-{:02}", date.month, date.day);
        (self.days.as_ref()).is_none_or(|[from, until]| *from <= name && name < *until)
    }

    /// Who asks for it now, and since which day. The same people take turns.
    fn turn(&self, now: Moment) -> (&'static str, i64) {
        let own = Self::of(&self.id).expect("one of them");
        let Some(every) = self.every.map(i64::from) else {
            return (&own.who[0], 0);
        };
        let seed = seed(&self.id);
        let apart = (seed % every as u64) as i64;
        let turn = (now.day_number() + apart).div_euclid(every);
        let who = (chance(seed, turn, 1) * own.who.len() as f64) as usize;
        (&own.who[who], turn * every - apart)
    }
}

impl Parish {
    /// Whoever would ask him for something now, and for what.
    pub fn asks(&self) -> Vec<(&'static Favour, &'static str)> {
        if self.story.who != PLAYER || self.place != Place::Wharram {
            return vec![];
        }
        let own = &self.favours;
        let mut all: Vec<(&'static Favour, &'static str)> = vec![];
        let taken = own.taken.keys().filter_map(|id| Favour::of(id));
        let mut once = taken.filter(|it| it.every.is_none()).count();
        for favour in ALL.iter().filter(|it| it.is_time(self.now)) {
            let (who, since) = favour.turn(self.now);
            let had = (own.done.get(&favour.id))
                .is_some_and(|at| favour.every.is_none() || at.day_number() >= since);
            if had || own.taken.contains_key(&favour.id) {
                continue;
            }
            if favour.every.is_none() {
                once += 1;
                if once > ONCE {
                    continue;
                }
            }
            let refused = own.refused.get(&favour.id) == Some(&self.now.day_number());
            let busy = all.iter().any(|(_, other)| *other == who)
                || own.taken.values().any(|it| it.who == who);
            if !refused && !busy && !self.is_dead(who) {
                all.push((favour, who));
            }
        }
        all
    }

    /// What he has promised and what comes next of it.
    pub fn promises(&self) -> impl Iterator<Item = (&'static Favour, &Promise)> {
        let all = self.favours.taken.iter();
        all.filter_map(|(id, it)| Some((Favour::of(id)?, it)))
    }

    /// Whether something comes of it if he speaks with this one about a favour
    /// now. Whoever only waits for him sells him things meanwhile.
    pub fn speaks_of_favour(&self, who: &str) -> bool {
        let only_waits = |talk: &Talk| !matches!(talk.parts[START].last(), Some(Turn::Asks(_)));
        self.favour_talk(who).is_some_and(|talk| !only_waits(&talk))
    }

    /// How many of these he has on him and could hand over.
    pub fn has_of(&self, kind: &str) -> u32 {
        let own = self.man.loose().filter(|(_, it)| it.kind == kind);
        own.map(|(_, it)| it.count).sum()
    }

    /// The way that counts for the end of it, if there was a choice.
    fn way(favour: &'static Favour, it: &Promise) -> Option<(usize, &'static Way)> {
        let [step, way] = *it.ways.last()?;
        let Some(Step::Tell(tell)) = favour.steps.get(step) else {
            return None;
        };
        Some((way, tell.ways.get(way)?))
    }

    fn thanks(favour: &'static Favour, it: &Promise) -> String {
        let way = Self::way(favour, it);
        let own = way.and_then(|(_, way)| way.thanks.clone());
        own.unwrap_or_else(|| {
            let n = way.map_or(0, |(n, _)| n).min(favour.thanks.len() - 1);
            favour.thanks[n].clone()
        })
    }

    /// What they say to each other about it, whoever of the two begins.
    pub fn favour_talk(&self, who: &str) -> Option<Talk> {
        let name = |who: &str| PEOPLE.get(who).map_or("them", |it| it.known());
        let part = |name: &str, turns| (name.to_owned(), turns);
        let line = |say: &str| Talk::line(who, say);
        for (favour, it) in self.promises() {
            let step = favour.steps.get(it.step);
            // The one to whom he has something to say.
            if let Some(Step::Tell(tell)) = step
                && tell.tell == who
            {
                let ask = tell.ways.iter().enumerate().map(|(n, way)| Choice {
                    say: way.say.clone(),
                    then: Some(format!("way {n}")),
                    deal: Some(Deal::Tells(favour.id.clone(), n)),
                    ..Choice::default()
                });
                let ask = Turn::Asks(Asks { ask: ask.collect() });
                let first = tell.opens.iter().map(|it| line(it)).chain([ask]);
                let ends = it.who == who && it.step + 1 == favour.steps.len();
                let ways = tell.ways.iter().enumerate().map(|(n, way)| {
                    let thanks = way.thanks.iter().filter(|_| ends).map(|it| line(it));
                    let said = [line(&way.answer)].into_iter().chain(thanks);
                    part(&format!("way {n}"), said.collect())
                });
                let parts = ways.chain([part(START, first.collect())]).collect();
                return Some(Talk::of_parts(who, parts));
            }
            if it.who != who {
                continue;
            }
            let him = PEOPLE.get(who).map_or("them", |it| it.him());
            let (say, whole) = match step {
                Some(Step::Bring(bring)) => {
                    let has = self.has_of(&bring.bring).min(bring.count - it.done);
                    let whole = has + it.done >= bring.count;
                    let what = if has > 1 { "them" } else { "it" };
                    ((has > 0).then(|| format!("(Give {what} to {him}.)")), whole)
                }
                Some(_) => (None, false),
                None => {
                    let last = favour.steps.last();
                    let say = match last {
                        Some(Step::Tell(tell)) => format!("I've spoken to {}.", name(&tell.tell)),
                        _ => "It's done.".into(),
                    };
                    (Some(say), true)
                }
            };
            let Some(say) = say else {
                let parts = [part(START, vec![line(&favour.waits)])];
                return Some(Talk::of_parts(who, parts.into()));
            };
            let end = if whole {
                Self::thanks(favour, it)
            } else {
                favour.waits.clone()
            };
            let ask = Choice {
                say,
                then: Some(THANKS.into()),
                deal: Some(Deal::Gives(favour.id.clone())),
                ..Choice::default()
            };
            let parts = [
                part(START, vec![Turn::Asks(Asks { ask: vec![ask] })]),
                part(THANKS, vec![line(&end)]),
            ];
            return Some(Talk::of_parts(who, parts.into()));
        }
        let (favour, _) = self.asks().into_iter().find(|(_, it)| *it == who)?;
        let answer = |say: &str, deal| Choice {
            say: say.into(),
            deal: Some(deal),
            ..Choice::default()
        };
        let ask = Turn::Asks(Asks {
            ask: vec![
                answer(&favour.yes, Deal::Takes(favour.id.clone(), who.into())),
                answer(&favour.no, Deal::Refuses(favour.id.clone())),
            ],
        });
        let first = favour.asks.iter().map(|it| line(it)).chain([ask]);
        Some(Talk::of_parts(who, [part(START, first.collect())].into()))
    }

    fn thinks(&mut self, who: &str, more: i32) {
        *self.favours.good.entry(who.to_owned()).or_default() += more;
    }

    /// He has promised something, said no, or done a part of it.
    pub(super) fn deals(&mut self, deal: &Deal) {
        match deal {
            Deal::Takes(id, who) => {
                let new = Promise {
                    who: who.clone(),
                    since: self.now,
                    step: 0,
                    done: 0,
                    ways: vec![],
                };
                self.favours.taken.insert(id.clone(), new);
            }
            Deal::Refuses(id) => {
                let day = self.now.day_number();
                self.favours.refused.insert(id.clone(), day);
            }
            Deal::Tells(id, n) => {
                let Some(favour) = Favour::of(id) else { return };
                let Some(it) = self.favours.taken.get_mut(id) else {
                    return;
                };
                let step = it.step;
                it.ways.push([step, *n]);
                it.step += 1;
                let ends = it.step == favour.steps.len();
                let Step::Tell(tell) = &favour.steps[step] else {
                    return;
                };
                let own = ends && it.who == tell.tell;
                for (who, more) in &tell.ways[*n].good {
                    self.thinks(who, *more);
                }
                let pence = tell.ways[*n].pence;
                if pence > 0 {
                    self.man.purse.add(Purse::of(pence * PENNY));
                    self.gained = Some(gained(&tell.tell, pence * PENNY, None));
                }
                // Whoever has asked has heard the end of it.
                if own {
                    self.ends(id);
                }
            }
            Deal::Gives(id) => {
                let Some(favour) = Favour::of(id) else { return };
                let Some(it) = self.favours.taken.get(id) else {
                    return;
                };
                let (step, mut done) = (it.step, it.done);
                if let Some(Step::Bring(bring)) = favour.steps.get(step) {
                    while done < bring.count {
                        let own = self.man.loose().find(|(_, it)| it.kind == bring.bring);
                        let Some((at, _)) = own else { break };
                        if self.man.give(at).is_none() {
                            break;
                        }
                        done += 1;
                    }
                    if let Some(it) = self.favours.taken.get_mut(id) {
                        it.done = done;
                    }
                    if done < bring.count {
                        return;
                    }
                    self.favour_goes_on(id);
                }
                let last = |it: &Promise| it.step == favour.steps.len();
                if self.favours.taken.get(id).is_some_and(last) {
                    self.ends(id);
                }
            }
        }
    }

    /// He has filled a pail, or set a full one down.
    pub fn moves_pail(&mut self, id: &str) {
        let Some(it) = self.favours.taken.get_mut(id) else {
            return;
        };
        it.done += 1;
        let step = Favour::of(id).and_then(|favour| favour.steps.get(it.step));
        if matches!(step, Some(Step::Water { water }) if it.done >= 2 * water) {
            self.favour_goes_on(id);
        }
    }

    /// This step of it is done.
    pub fn favour_goes_on(&mut self, id: &str) {
        if let Some(it) = self.favours.taken.get_mut(id) {
            (it.step, it.done) = (it.step + 1, 0);
        }
    }

    /// He has kept his promise, and gets what there is for it.
    fn ends(&mut self, id: &str) {
        let (Some(favour), Some(it)) = (Favour::of(id), self.favours.taken.remove(id)) else {
            return;
        };
        let way = Self::way(favour, &it).map(|(_, way)| way);
        let farthings = way.and_then(|way| way.farthings);
        let farthings = farthings.unwrap_or(favour.farthings);
        let gets = way.and_then(|way| way.gets.as_ref());
        let gets = gets.unwrap_or(&favour.gets);
        self.man.purse.add(Purse::of(farthings));
        if !gets.is_empty() {
            self.man.carry(Thing::new(gets));
        }
        self.thinks(&it.who, favour.good);
        self.favours.done.insert(id.to_owned(), self.now);
        let gets = Some(gets.as_str()).filter(|it| !it.is_empty());
        if farthings > 0 || gets.is_some() {
            self.gained = Some(gained(&it.who, farthings, gets));
        }
    }

    /// What he has promised, as he would tell it himself.
    pub fn promised(&self) -> Vec<Promised> {
        let known = |who: &str| PEOPLE.get(who).map_or("them", |it| it.known()).to_owned();
        let tell = |(favour, it): (&'static Favour, &Promise)| {
            let who = known(&it.who);
            let (what, picture) = match favour.steps.get(it.step) {
                Some(Step::Bring(bring)) => {
                    let left = bring.count - it.done;
                    let name = bring.bring.replace('-', " ");
                    let what = match left {
                        1 => format!("Bring {who} a {name}"),
                        n => format!("Bring {who} {n} {name}s"),
                    };
                    (what.replace("loafs", "loaves"), bring.bring.clone())
                }
                Some(Step::Work(work)) => (work.line.clone(), work.work.clone()),
                Some(Step::Water { .. }) => (format!("Water for {who}"), "pail".into()),
                Some(Step::Tell(tell)) => {
                    let line = format!("Speak with {}", known(&tell.tell));
                    (line, "word".into())
                }
                None => (format!("Go back to {who}"), "word".into()),
            };
            Promised {
                what,
                who,
                says: favour.waits.clone(),
                farthings: favour.farthings,
                picture,
            }
        };
        self.promises().map(tell).collect()
    }

    /// Where the water is for somebody, and where he wants it, each with the
    /// side that one has before him there.
    pub fn water_for(&self, who: &str) -> Option<[[Vec2; 2]; 2]> {
        let yard = self.yard_of(who)?;
        let all = Rounds::all();
        let near = WATER.iter().filter_map(|id| all.place(id));
        // Beside the first of those who fetch theirs, where the way comes down.
        let near = near.map(|it| {
            let [[at, front], [next, _]] = [0, 1].map(|n| all.places[it].spot(n));
            [2. * at - next, front]
        });
        let far = |at: &[Vec2; 2]| at[0].distance(yard[0]);
        let near = near.min_by(|a, b| far(a).total_cmp(&far(b)))?;
        Some([near, yard])
    }

    /// Where there is work in the yard of somebody, and what lies before him.
    pub fn yard_of(&self, who: &str) -> Option<[Vec2; 2]> {
        let all = Rounds::all();
        let home = &all.rounds[all.number(who)?].home;
        let yard = all.place(&format!("{home}-yard"))?;
        Some(all.places[yard].spot(1))
    }

    /// The same with other places there, for whoever finds that one taken.
    pub fn yards_of(&self, who: &str) -> Vec<[Vec2; 2]> {
        let all = Rounds::all();
        let home = all.number(who).map(|it| &all.rounds[it].home);
        let yard = home.and_then(|home| all.place(&format!("{home}-yard")));
        let spots = yard.map(|yard| (0..YARD).map(move |n| all.places[yard].spot(n)));
        spots.into_iter().flatten().collect()
    }

    /// Where he has to go for what he has promised, and whoever he sees who
    /// wants to ask him for something.
    pub(super) fn favours_wait(&self, sees: impl Fn(&str) -> bool) -> Vec<Goal> {
        let lives = |who: &str| {
            let has = |place: &Place| Rounds::at(*place).number(who).is_some();
            Place::ALL.into_iter().find(has).unwrap_or(Place::Wharram)
        };
        let goal = |name: String, aim: Aim| Goal {
            kind: Kind::Favour,
            name,
            place: match &aim {
                Aim::Who(who) => lives(who),
                Aim::At(_) => Place::Wharram,
            },
            aim,
        };
        let known = |who: &str| {
            PEOPLE
                .get(who)
                .map_or("Somebody", |it| it.known())
                .to_owned()
        };
        let mut all = vec![];
        for (favour, it) in self.promises() {
            let back = Aim::Who(it.who.clone());
            let aim = match favour.steps.get(it.step) {
                Some(Step::Tell(tell)) => Some((known(&tell.tell), Aim::Who(tell.tell.clone()))),
                Some(Step::Work(work)) => {
                    let yard = self.yard_of(&it.who);
                    yard.map(|[at, _]| (work.line.clone(), Aim::At(at)))
                }
                Some(Step::Water { .. }) => self.water_for(&it.who).map(|[from, to]| {
                    if it.done % 2 == 0 {
                        ("Water".to_owned(), Aim::At(from[0]))
                    } else {
                        (format!("Water for {}", known(&it.who)), Aim::At(to[0]))
                    }
                }),
                Some(Step::Bring(_)) | None => Some((known(&it.who), back)),
            };
            all.extend(aim.map(|(name, aim)| goal(name, aim)));
        }
        let open = self.asks().into_iter().filter(|(_, who)| sees(who));
        all.extend(open.map(|(_, who)| goal(known(who), Aim::Who(who.into()))));
        all
    }
}

/// As he reads it afterwards.
fn gained(who: &str, farthings: u32, thing: Option<&str>) -> String {
    let who = PEOPLE.get(who).map_or("Somebody", |it| it.known());
    let named = |kind: &str| {
        let kinds = Kinds::read().ok();
        let name = kinds.and_then(|all| Some(all.of(&Thing::new(kind))?.name.to_lowercase()));
        name.unwrap_or_else(|| kind.replace('-', " "))
    };
    let money = (farthings > 0).then(|| written(farthings));
    let all: Vec<String> = money.into_iter().chain(thing.map(named)).collect();
    format!("From {who}: {}", all.join(", "))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Kinds};

    fn begin() -> Parish {
        Parish::begin(&Kinds::read().unwrap(), &[])
    }

    fn choices(talk: &Talk, part: &str) -> Vec<Choice> {
        let last = talk.parts[part].last();
        match last {
            Some(Turn::Asks(it)) => it.ask.clone(),
            _ => vec![],
        }
    }

    #[test]
    fn whoever_asks_is_there_and_every_line_can_be_said() {
        let kinds = Kinds::read().unwrap();
        for it in ALL.iter() {
            let id = &it.id;
            assert!(!it.who.is_empty() && !it.asks.is_empty() && !it.thanks.is_empty());
            let known = |who: &String| PEOPLE.contains_key(who);
            assert!(it.who.iter().all(known), "{id}");
            assert!(it.every.is_some() || it.who.len() == 1, "{id}");
            let thing = |kind: &str| kind.is_empty() || kinds.of(&Thing::new(kind)).is_some();
            assert!(thing(&it.gets), "{id}");
            for step in &it.steps {
                match step {
                    Step::Bring(it) => assert!(thing(&it.bring) && it.count > 0, "{id}"),
                    Step::Work(it) => assert!(it.rounds > 0, "{id}"),
                    Step::Water { water } => assert!((1..=3).contains(water), "{id}"),
                    Step::Tell(it) => {
                        assert!(known(&it.tell) && !it.ways.is_empty(), "{id}");
                        let good = it.ways.iter().flat_map(|way| way.good.keys());
                        assert!(good.into_iter().all(known), "{id}");
                    }
                }
            }
        }
    }

    #[test]
    fn some_ask_on_every_day_and_not_always_the_same() {
        let mut it = begin();
        let mut seen = std::collections::BTreeSet::new();
        for day in 5..29 {
            it.now = Moment::at(Date::read(&format!("1368-09-{day:02}")), 10.);
            let all = it.asks();
            assert!(
                (6..=14).contains(&all.len()),
                "{} on the {day}th",
                all.len()
            );
            seen.extend(all.iter().map(|(_, who)| *who));
        }
        assert!(seen.len() > 12, "{seen:?}");
    }

    /// All the way through one with a choice: he takes the thing, says one or
    /// the other, and hears two different ends of it.
    #[test]
    fn what_he_says_changes_what_he_gets() {
        for (n, farthings, good) in [(0, 4, 2), (1, 0, 2)] {
            let mut it = begin();
            let before = it.man.purse.sum();
            let first = choices(&it.favour_talk("avice").unwrap(), START);
            it.decides(&first[0]);
            assert!(it.asks().iter().all(|(_, who)| *who != "avice"));
            let ways = choices(&it.favour_talk("laurence").unwrap(), START);
            assert_eq!(ways.len(), 2);
            it.decides(&ways[n]);
            assert!(it.favour_talk("laurence").is_none());
            let talk = it.favour_talk("avice").unwrap();
            let end = choices(&talk, START);
            it.decides(&end[0]);
            assert_eq!(it.man.purse.sum() - before, farthings);
            assert_eq!(it.favours.good["avice"], good);
            assert!(it.favours.taken.is_empty() && it.favours.done.contains_key("mantle"));
        }
    }

    #[test]
    fn what_they_want_goes_from_his_pack_to_them() {
        let mut it = begin();
        let who = "robert-nelson";
        it.deals(&Deal::Takes("trap".into(), who.into()));
        assert!(choices(&it.favour_talk(who).unwrap(), START).is_empty());
        assert!(!it.speaks_of_favour(who));
        it.man.shoulder = Some(Thing::new("faggot"));
        let hand = choices(&it.favour_talk(who).unwrap(), START);
        assert_eq!(hand[0].say, "(Give it to him.)");
        it.decides(&hand[0]);
        assert!(it.man.shoulder.is_none() && it.has_of("elderberries") == 1);
        assert!(it.gained.take().unwrap().ends_with("elderberries"));
        // Half of it is not the whole.
        it.deals(&Deal::Takes("faggots".into(), "maud".into()));
        it.man.shoulder = Some(Thing::new("faggot"));
        it.deals(&Deal::Gives("faggots".into()));
        assert_eq!(it.favours.taken["faggots"].done, 1);
        it.man.shoulder = Some(Thing::new("faggot"));
        it.deals(&Deal::Gives("faggots".into()));
        assert!(it.favours.taken.is_empty());
    }

    #[test]
    fn an_errand_can_lead_to_york() {
        let mut it = begin();
        it.deals(&Deal::Takes("york-cloth".into(), "thomas-sisson".into()));
        let goals = it.favours_wait(|_| false);
        assert_eq!(goals[0].place, Place::York);
        it.place = Place::York;
        let ways = choices(&it.favour_talk("york-roger-newsham").unwrap(), START);
        it.decides(&ways[1]);
        assert_eq!(it.favours_wait(|_| false)[0].place, Place::Wharram);
    }

    #[test]
    fn a_question_that_comes_back_to_whoever_asked_ends_there() {
        let mut it = begin();
        it.deals(&Deal::Takes("barley".into(), "joan-nikson".into()));
        it.deals(&Deal::Tells("barley".into(), 0));
        let ways = choices(&it.favour_talk("joan-nikson").unwrap(), START);
        it.decides(&ways[0]);
        assert!(it.favours.taken.is_empty());
        assert_eq!(it.favours.good["margaret"], 1);
    }

    #[test]
    fn water_and_work_have_a_place_for_everybody_who_asks() {
        let it = begin();
        for favour in ALL.iter() {
            for (who, step) in
                (favour.who.iter()).flat_map(|w| favour.steps.iter().map(move |s| (w, s)))
            {
                match step {
                    Step::Work(_) => assert!(it.yard_of(who).is_some(), "{who}"),
                    Step::Water { .. } => {
                        let [[from, _], [to, _]] = it.water_for(who).unwrap();
                        assert!((40.0..420.).contains(&from.distance(to)), "{who}");
                    }
                    _ => {}
                }
            }
        }
    }
}
