//! What was done to others, and who knows of it. A deed is a fact, whether
//! anybody knows of it or not. Nobody knows of one without a reason: he saw
//! it, he heard somebody cry out, or he was told. News goes on foot.
use super::{
    Act, At, Cell, Court, DAY, GUARDS, Job, Kinds, Lying, Moment, PEOPLE, Parish, Reason, Rounds,
    SHOUT, Sentence, Somebody, TALK, Thing, death,
    money::Purse,
    rounds::CLOCK,
    things::{Slot, heap, one_of},
};
use crate::footing::Footing;
use glam::{Vec2, Vec3};
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::LazyLock,
};

/// The player, by his name in the story.
pub const HIM: &str = "william";
/// Metres in a second of somebody in a hurry. News goes no faster than he.
pub const HURRY: f32 = 2.;
/// Nobody farther away than this hears two others talk, in metres.
const EARSHOT: f32 = 16.;
/// Metres within which two people talk to each other in hours that nobody has
/// watched, and the steps in which those are counted, in seconds. C
const TOGETHER: f32 = 4.;
const STEP: f64 = 300.;
/// Seconds after which nobody talks about it any more. C
const STALE: f64 = 28. * DAY;
/// Metres within which somebody who is after him is about to find him.
const CLOSE: f32 = 40.;
/// What lies so near to where it was is back in its place, in metres.
const PLACE: f32 = 2.5;

/// What can be done to somebody, the least first.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum What {
    /// He was about at night without a light, or with a sword at his side.
    Roamed,
    /// He went where the lord's men let nobody go.
    Trespassed,
    /// He took what is not his.
    Took,
    /// He had a blade in his hand where people live.
    Drew,
    /// He struck somebody and drew no blood.
    Struck,
    Wounded,
    Killed,
}

/// Why somebody knows of it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum How {
    Saw,
    /// Somebody cried out. He knows that something is wrong there, and nothing
    /// else.
    Heard,
    /// What was taken from him is no longer where it was.
    Missed,
    /// This one told him.
    Told(String),
    /// He saw the dead man lying there.
    Found,
}

/// What somebody has seen or heard that speaks against the player.
pub type Hints = BTreeSet<Reason>;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Known {
    pub how: How,
    pub since: Moment,
    /// Where he was himself when he came to know of it.
    pub at: [f32; 2],
    /// He knows who did it.
    pub who: bool,
    /// Where he would look for him.
    pub there: [f32; 2],
    /// Since when he has given up looking for him.
    #[serde(default)]
    pub lost: Option<Moment>,
    /// Why he thinks that it was the player, if he does not know who has
    /// killed somebody.
    #[serde(default, skip_serializing_if = "BTreeSet::is_empty")]
    pub why: Hints,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Deed {
    pub what: What,
    pub by: String,
    /// To whom, if it was done to somebody.
    pub to: Option<String>,
    /// The kind of thing that he took, or of the blade.
    pub with: Option<String>,
    /// Where he did it, or where the dead man lies.
    pub at: [f32; 3],
    /// How the thing lay there.
    #[serde(default)]
    pub turn: f32,
    pub when: Moment,
    /// Since when it is over: the thing is back, or the blade is put away.
    #[serde(default)]
    pub over: Option<Moment>,
    /// Since when nobody comes to him about it any more. The court can still
    /// ask.
    #[serde(default)]
    pub settled: Option<Moment>,
    /// Who has asked him about it and got a no.
    #[serde(default)]
    pub refused: BTreeSet<String>,
    /// Since when the constable has been asked to see to it.
    #[serde(default)]
    pub complained: Option<Moment>,
    /// Since when they take him by force for it, in York.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub force: Option<Moment>,
    /// He has left the place with it.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub fled: bool,
    /// When whoever keeps watch has told him to go.
    #[serde(default)]
    pub told: Option<Moment>,
    #[serde(default)]
    pub known: BTreeMap<String, Known>,
    /// Since when it is known that somebody is dead, and since when he is
    /// missed.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub found: Option<Moment>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub missed: Option<Moment>,
    /// What people saw then without knowing what it meant.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub hints: BTreeMap<String, Hints>,
    /// When the constable has asked him what he knows of it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub answered: Option<Moment>,
}

/// What somebody wants from him who stands before him.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Wants {
    /// That he says who he is, or what he is about.
    Word,
    /// What he took.
    Back,
    /// So many farthings for it, because he no longer has it.
    Pay(u32),
    /// So many farthings for all that he has done in York.
    Fine(u32),
    /// His sword, until somebody answers for him.
    Sword,
    /// He is to come along.
    Come,
    /// He is to give up to those who are after him.
    Yield,
    /// That he says what he knows of somebody's death.
    Account,
}

/// Somebody waits for his answer.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Asked {
    pub who: String,
    /// The number of the deed.
    pub deed: usize,
    pub wants: Wants,
}

/// They keep him until this moment.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Led {
    pub until: Moment,
    /// Where he is when they let him go, and what he looks at there. Metres
    /// east and north.
    pub at: [[f32; 2]; 2],
    /// What he hears then.
    pub line: String,
    /// What is done to him then, if they do not only let him go.
    #[serde(default)]
    pub then: Option<Sentence>,
}

/// Who keeps the peace.
pub fn constable() -> &'static str {
    #[derive(Deserialize)]
    struct File {
        offices: BTreeMap<String, Office>,
    }
    #[derive(Deserialize)]
    struct Office {
        holders: Vec<Holder>,
    }
    #[derive(Deserialize)]
    struct Holder {
        id: String,
    }
    static ID: LazyLock<String> = LazyLock::new(|| {
        let file = include_str!("../../assets/story/residents.json");
        let file: File = serde_json::from_str(file).expect("the offices of the parish");
        file.offices["constable"].holders[0].id.clone()
    });
    &ID
}

/// He has to come when somebody cries out: every man who is bound to have a
/// weapon. R, after the Statute of Winchester of 1285. The lord's men stay
/// where the lord has put them. C
pub fn has_to_come(who: &str) -> bool {
    let bound = |it: &Somebody| it.is_man() && (15..=60).contains(&it.age);
    !GUARDS.contains(&who) && PEOPLE.get(who).is_some_and(bound)
}

/// They live in one house, or one is the parent or the spouse of the other.
pub fn close(a: &str, b: &str) -> bool {
    let (Some(one), Some(other)) = (PEOPLE.get(a), PEOPLE.get(b)) else {
        return false;
    };
    let kin = |it: &Somebody, id: &str| it.kin.values().any(|kin| kin == id);
    one.house.is_some() && one.house == other.house || kin(one, b) || kin(other, a)
}

impl What {
    /// Whoever sees it cries out, and everybody who hears that has to come.
    pub fn is_loud(self) -> bool {
        self >= Self::Drew
    }

    /// Only those who keep watch mind it, and it lasts until he has gone.
    pub fn is_stay(self) -> bool {
        self < Self::Took
    }
}

impl Known {
    /// He has it from a cry, or only sees that something is gone.
    pub fn is_vague(&self) -> bool {
        matches!(self.how, How::Heard | How::Missed)
    }

    /// Whether he could have walked there with the news by now.
    fn reaches(&self, at: Vec2, now: Moment) -> bool {
        at.distance(self.at.into()) <= HURRY * (now.since(self.since) as f32 / CLOCK)
    }
}

impl Deed {
    /// What he knows of it, if he knows who did it.
    pub fn knows(&self, who: &str) -> Option<&Known> {
        self.known.get(who).filter(|it| it.who)
    }

    pub fn is_open(&self) -> bool {
        self.settled.is_none()
    }

    /// People still tell each other of it, settled or not.
    pub fn is_talked_about(&self, now: Moment) -> bool {
        now.since(self.found.unwrap_or(self.when)) < STALE && !self.known.is_empty()
    }

    /// Whoever knows of it does not ask him for anything any more, but goes at
    /// him.
    pub fn is_grave(&self) -> bool {
        self.is_open() && (self.what == What::Killed || self.force.is_some())
    }

    /// Whether this is what he took, by its kind and its owner.
    pub(super) fn is_it(&self, thing: &Thing) -> bool {
        thing.whose == self.to && Some(&thing.kind) == self.with.as_ref()
    }

    /// Whether this would tell him more than he knows already.
    fn is_news(&self, who: &str, news: &Known) -> bool {
        let more = |old: &Known| {
            news.who && !old.who
                || old.is_vague() && !news.is_vague()
                || !old.who && !news.why.is_subset(&old.why)
        };
        who != self.by && self.known.get(who).is_none_or(more)
    }

    pub(super) fn learn(&mut self, who: &str, mut news: Known) -> bool {
        if !self.is_news(who, &news) {
            return false;
        }
        // Whoever would not give him away tells nobody.
        if self.what == What::Killed && !news.is_vague() && !close(who, &self.by) {
            self.found.get_or_insert(news.since);
        }
        if let Some(old) = self.known.get_mut(who) {
            news.why.append(&mut old.why);
        }
        self.known.insert(who.into(), news);
        true
    }

    /// He tells others about it. Nobody gives away his own household, and a
    /// cry that he only heard himself is no news.
    fn teller(&self, who: &str) -> Option<&Known> {
        (self.known.get(who)).filter(|it| !it.is_vague() && !close(who, &self.by))
    }
}

/// Doing it, and how others learn of it.
impl Parish {
    /// He has done something. It gets a number.
    pub fn did(&mut self, what: What, to: Option<&str>, with: Option<&str>, at: Vec3) -> usize {
        self.deeds.push(Deed {
            what,
            by: HIM.into(),
            to: to.map(Into::into),
            with: with.map(Into::into),
            at: at.to_array(),
            turn: 0.,
            when: self.now,
            over: None,
            settled: None,
            refused: BTreeSet::new(),
            complained: None,
            force: None,
            fled: false,
            told: None,
            known: BTreeMap::new(),
            found: None,
            missed: None,
            hints: BTreeMap::new(),
            answered: None,
        });
        if what == What::Killed {
            self.counts_the_dead();
        }
        self.deeds.len() - 1
    }

    /// He has been killed, in whatever place.
    pub fn is_dead(&self, who: &str) -> bool {
        let killed = |it: &Deed| it.what == What::Killed && it.to.as_deref() == Some(who);
        let mut all = self.deeds.iter().chain(self.cases.values().flatten());
        self.buried.contains(who) || all.any(killed)
    }

    /// He no longer lies where he fell, and nobody meets him again.
    pub fn bury(&mut self, who: &str) {
        self.folk.remove(who);
        self.errands.remove(who);
        self.buried.insert(who.into());
    }

    /// Somebody knows that he has killed, or that he does not let them take him,
    /// and he has not paid for it. Nobody gives away his own household.
    pub fn is_hunted(&self) -> bool {
        let lives = |(who, it): (&String, &Known)| it.who && !self.is_dead(who) && !close(who, HIM);
        let known = |it: &Deed| it.known.iter().any(lives);
        self.deeds.iter().any(|it| it.is_grave() && known(it))
    }

    fn learns(&mut self, deed: usize, who: &str, how: How, knows: bool, there: Vec2) -> bool {
        if self.is_dead(who) {
            return false;
        }
        let (Some(it), Some(his)) = (self.deeds.get_mut(deed), self.folk.get(who)) else {
            return false;
        };
        let news = Known {
            how,
            since: self.now,
            at: his.at,
            who: knows,
            there: there.to_array(),
            lost: None,
            why: Hints::new(),
        };
        it.learn(who, news)
    }

    /// He hears how somebody cries out there and falls.
    pub fn hears_fall(&mut self, deed: usize, who: &str) -> bool {
        let place = self.deeds[deed].place();
        self.learns(deed, who, How::Heard, false, place)
    }

    /// He sees that somebody lies dead there.
    pub fn finds_dead(&mut self, deed: usize, who: &str) -> bool {
        let place = self.deeds[deed].place();
        self.learns(deed, who, How::Found, false, place)
    }

    /// Somebody could see him do it now, while he stands at this point. What
    /// one takes is small, so only those see that who are near enough to know
    /// him. Returns whether it is news to him.
    pub fn witness(
        &mut self,
        deed: usize,
        who: &str,
        floor: &Footing,
        at: Vec2,
        flame: f32,
    ) -> bool {
        let Some(it) = self.deeds.get(deed) else {
            return false;
        };
        let small = it.what == What::Took;
        let Some(seen) = self.sees(who, floor, at, flame) else {
            return false;
        };
        (seen.knows || !small) && self.learns(deed, who, How::Saw, seen.knows, at)
    }

    /// The owner, or whoever looks after it for him, sees that it is no longer
    /// where it was.
    pub fn misses(&mut self, deed: usize, who: &str) -> bool {
        let at = self.deeds.get(deed).map(|it| Vec3::from(it.at));
        at.is_some_and(|at| self.learns(deed, who, How::Missed, false, at.truncate()))
    }

    /// The same one sees it with him, who stands at this point.
    pub fn finds(&mut self, deed: usize, who: &str, at: Vec2) -> bool {
        self.learns(deed, who, How::Saw, true, at)
    }

    /// He cries out. Returns who has heard it and knew nothing until now.
    pub fn cry(&mut self, deed: usize, who: &str, floor: &Footing) -> Vec<String> {
        let Some(from) = self.folk.get(who).map(|it| Vec2::from(it.at)) else {
            return vec![];
        };
        let mut all = self.who_hears(floor, from, SHOUT);
        all.retain(|it| it.who != who && self.learns(deed, &it.who, How::Heard, false, from));
        all.into_iter().map(|it| it.who).collect()
    }

    /// He tells it to those who are near him. He goes over to whoever is
    /// farther off, so that one hears it only after a while. What only the
    /// watch minds is told among those who keep the same one. Returns who has
    /// learnt something.
    pub fn tell(&mut self, deed: usize, who: &str, floor: &Footing) -> Vec<String> {
        let talks = |act: Option<Act>| !matches!(act, Some(Act::Sleep | Act::Away | Act::Pray));
        let Some(it) = self.deeds.get(deed) else {
            return vec![];
        };
        let Some((known, his)) = (it.teller(who).cloned()).zip(self.folk.get(who)) else {
            return vec![];
        };
        if self.is_dead(who) {
            return vec![];
        }
        let from = Vec2::from(his.at);
        let post = self.keeps(who);
        let minds = |other: &str| !it.what.is_stay() || self.keeps(other) == post;
        let mut near: Vec<String> = (self.folk.iter())
            .filter(|(other, person)| {
                let at = Vec2::from(person.at);
                from.distance(at) < EARSHOT
                    && it.is_news(other, &known)
                    && !self.is_dead(other)
                    && minds(other)
                    && talks(person.does)
                    && known.reaches(at, self.now)
            })
            .map(|(other, _)| other.clone())
            .collect();
        if near.is_empty() || !talks(his.does) {
            return vec![];
        }
        let hear = self.who_hears(floor, from, TALK);
        near.retain(|other| {
            let news = Known {
                how: How::Told(who.into()),
                since: self.now,
                at: self.folk[other].at,
                lost: None,
                ..known.clone()
            };
            let hears = other != who && hear.iter().any(|it| it.who == *other);
            hears && self.deeds[deed].learn(other, news)
        });
        near
    }

    /// Hours have gone by at once since then. Whoever was together with
    /// somebody who knew of it has been told.
    pub(super) fn gossip(&mut self, since: Moment) {
        let end = self.now;
        let dead = |who: &str| self.is_dead(who);
        let all = Rounds::at(self.place);
        let dead: Vec<bool> = (all.rounds.iter()).map(|it| dead(&it.who)).collect();
        let officer = self.peace();
        let gone = self.buried.clone();
        let fresh = |it: &&mut Deed| it.is_lost() || it.is_talked_about(end) && !it.what.is_stay();
        let mut told: Vec<&mut Deed> = self.deeds.iter_mut().filter(fresh).collect();
        if told.is_empty() {
            return;
        }
        let (mut now, mut days) = (since, all.days(since));
        while end.since(now) > 1. {
            now = now.after(STEP.min(end.since(now)));
            if !days.hold(now) {
                days = all.days(now);
            }
            let stand = |who: usize| {
                let (at, does) = all.whereabouts(&days, who, now);
                let talks = !matches!(does, Some(Act::Sleep | Act::Away | Act::Pray));
                (talks && !dead[who]).then_some(at)
            };
            let stands: Vec<Option<Vec2>> = (0..all.rounds.len()).map(stand).collect();
            for deed in &mut told {
                let lies = deed.to.as_ref().is_some_and(|who| !gone.contains(who));
                death::goes_by(deed, now, (all, &stands), officer, lies);
                for (teller, from) in all.rounds.iter().zip(&stands) {
                    let Some((known, from)) = (deed.teller(&teller.who).cloned()).zip(*from) else {
                        continue;
                    };
                    for (other, at) in all.rounds.iter().zip(&stands) {
                        let Some(at) = at.filter(|at| at.distance(from) < TOGETHER) else {
                            continue;
                        };
                        if known.reaches(at, now) && deed.is_news(&other.who, &known) {
                            let news = Known {
                                how: How::Told(teller.who.clone()),
                                since: now,
                                at: at.to_array(),
                                lost: None,
                                ..known.clone()
                            };
                            deed.learn(&other.who, news);
                        }
                    }
                }
            }
        }
        self.suspect();
    }
}

/// What comes of it.
impl Parish {
    /// Somebody is after him and not far away, or waits for his answer. While
    /// that is so he cannot sleep, and no hour goes by in the dark. For a
    /// killing they do not give up, wherever he is.
    pub fn sought(&self) -> bool {
        let comes = |(who, known): (&String, &Known)| {
            let near = |at: [f32; 2]| Vec2::from(at).distance(known.there.into()) < CLOSE;
            let after = self.errands.get(who).is_some_and(|it| it.post.is_none());
            after && self.folk.get(who).is_some_and(|it| near(it.at))
        };
        let after = |it: &Deed| it.is_open() && it.known.iter().any(comes);
        let hunted = self.is_accused() || self.is_hunted();
        self.asked.is_some() || hunted || self.deeds.iter().any(after)
    }

    /// Where he has what he took then, if he still has it.
    pub fn loot(&self, deed: usize) -> Option<At> {
        let it = self.deeds.get(deed).filter(|it| it.what == What::Took)?;
        if let Some(horse) = self.has_taken(it) {
            return horse;
        }
        let mut all = self.man.things();
        all.find(|(_, thing)| it.is_it(thing)).map(|(at, _)| at)
    }

    /// Whether it lies where he took it.
    pub fn is_back(&self, deed: usize) -> bool {
        let Some(it) = self.deeds.get(deed) else {
            return false;
        };
        if let Some(stray) = self.strays(it) {
            return stray.is_none();
        }
        let near = |on: &Lying| Vec3::from(on.at).distance(it.at.into()) < PLACE;
        self.lying.iter().any(|on| it.is_it(&on.thing) && near(on))
    }

    /// It goes back to where it was.
    pub fn give_back(&mut self, deed: usize) -> bool {
        if self.hands_over(deed) {
            return true;
        }
        let thing = self.loot(deed).and_then(|at| self.man.give(at));
        let Some(thing) = thing else {
            return false;
        };
        self.puts_back(deed, thing);
        true
    }

    fn puts_back(&mut self, deed: usize, thing: Thing) {
        let (at, turn) = (self.deeds[deed].at, self.deeds[deed].turn);
        self.lay(thing, at, turn);
        self.deeds[deed].over = Some(self.now);
    }

    /// Where he has put it down, if it is not back in its place.
    pub fn stray(&self, deed: usize) -> Option<Vec3> {
        let it = self.deeds.get(deed).filter(|it| it.what == What::Took)?;
        if let Some(stray) = self.strays(it) {
            // Where he took him the ground is not much higher or lower.
            return stray.map(|at| at.extend(it.at[2]));
        }
        let on = self.lying.iter().find(|on| it.is_it(&on.thing))?;
        Some(on.at.into())
    }

    /// Its owner takes it up, and it goes back to where it was.
    pub fn recover(&mut self, deed: usize) -> bool {
        if self.hands_over(deed) {
            return true;
        }
        let Some(it) = self.deeds.get(deed) else {
            return false;
        };
        let Some(i) = self.lying.iter().position(|on| it.is_it(&on.thing)) else {
            return false;
        };
        let Some(one) = self.one_lying(i) else {
            return false;
        };
        self.puts_back(deed, one.thing);
        true
    }

    /// He pays the owner for what he no longer has. If it lies hidden in his
    /// chest or anywhere else it is his from now on.
    pub fn pay_back(&mut self, deed: usize, sum: u32) -> bool {
        let Some(it) = self.deeds.get_mut(deed) else {
            return false;
        };
        let owner = it.to.clone().filter(|_| self.man.purse.pay(sum));
        let Some(owner) = owner else {
            return false;
        };
        it.over = Some(self.now);
        let own = self.chests.entry(HIM.into()).or_default();
        let hidden = own.things.iter().position(|thing| it.is_it(thing));
        let lies = self.lying.iter().position(|on| it.is_it(&on.thing));
        let whose = None;
        if let Some(thing) = hidden.and_then(|i| one_of(&mut own.things, i)) {
            heap(&mut own.things, Thing { whose, ..thing });
        } else if let Some(mut on) = lies.and_then(|i| self.one_lying(i)) {
            on.thing.whose = whose;
            self.lying.push(on);
        }
        let chest = self.chests.entry(owner).or_default();
        chest.purse.add(Purse::of(sum));
        true
    }

    /// Who hears of it here in the end.
    pub(super) fn peace(&self) -> Option<&'static str> {
        let lives = |who: &&str| !self.is_dead(who);
        match Court::of(self.place) {
            Some(court) => court.officers().map(|it| it.id.as_str()).find(lives),
            None => Some(constable()).filter(lives),
        }
    }

    /// Where they keep what they have taken from him.
    fn keepers_chest(&self) -> &'static str {
        Court::of(self.place).map_or(constable(), |court| &court.chest)
    }

    /// His sword goes into the constable's house. It stays his own.
    pub fn hand_over(&mut self) -> bool {
        let Some(sword) = self.man.give(At::Sword) else {
            return false;
        };
        let sword = Thing {
            whose: Some(HIM.into()),
            ..sword
        };
        let chest = self.chests.entry(self.keepers_chest().into()).or_default();
        heap(&mut chest.things, sword);
        true
    }

    /// Where his sword lies in the constable's chest, if he has it.
    fn kept(&self) -> Option<usize> {
        let chest = self.chests.get(self.keepers_chest())?;
        (chest.things.iter()).position(|it| it.whose.as_deref() == Some(HIM))
    }

    pub fn is_kept(&self) -> bool {
        self.kept().is_some()
    }

    /// The constable gives it back.
    pub fn hand_back(&mut self) -> bool {
        let keeps = self.keepers_chest();
        let chest = self.kept().zip(self.chests.get_mut(keeps));
        let Some(sword) = chest.and_then(|(at, chest)| one_of(&mut chest.things, at)) else {
            return false;
        };
        let sword = Thing {
            whose: None,
            ..sword
        };
        if self.man.sword.is_none() && self.man.worn.contains_key(&Slot::Girdle) {
            self.man.sword = Some(sword);
        } else {
            self.man.carry(sword);
        }
        true
    }

    /// Who would answer for him: those for whom he has worked lately, unless
    /// he has done something to them. For the watch it is whoever has his turn,
    /// and nobody knows who that was. C
    pub fn vouches(&self) -> Vec<&'static str> {
        let wronged = |who: &str| (self.deeds.iter()).any(|it| it.to.as_deref() == Some(who));
        let mut all: Vec<_> = (self.worked.keys())
            .filter_map(|id| Some(Job::of(id)?.who.as_str()))
            .filter(|who| PEOPLE.contains_key(*who) && self.worked_for(who))
            .filter(|who| !wronged(who) && !close(who, HIM))
            .collect();
        all.dedup();
        all
    }

    /// Whether what is written about it adds up.
    pub(super) fn law_is_sound(&self, kinds: &Kinds) -> bool {
        let finite = |at: &[f32; 2]| at.iter().all(|x| x.is_finite());
        let sound = |it: &Deed| {
            it.at.iter().all(|x| x.is_finite())
                && it.with.as_ref().is_none_or(|id| kinds.get(id).is_some())
                && (it.known.values()).all(|known| finite(&known.at) && finite(&known.there))
        };
        let asked = |it: &Asked| it.deed < self.deeds.len();
        let cell = |it: &Cell| it.until.is_sound();
        let led = |it: &Led| it.until.is_sound() && it.at.iter().all(finite);
        self.deeds.iter().all(sound)
            && self.asked.as_ref().is_none_or(asked)
            && self.led.as_ref().is_none_or(led)
            && self.cell.as_ref().is_none_or(cell)
            && (self.errands.values()).all(|it| {
                let stands =
                    |it: super::Stand| finite(&it.faces) && it.looks.iter().all(|x| x.is_finite());
                finite(&it.to) && it.near >= 0. && it.pace > 0. && it.post.is_none_or(stands)
            })
    }
}

#[cfg(test)]
mod tests;
