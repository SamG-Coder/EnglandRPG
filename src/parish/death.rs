//! Somebody has been killed. He lies where he fell until another one finds
//! him, at the latest when he is missed and looked for. Whoever hears of it
//! thinks of all that he knows of the player, and believes that it was he, or
//! he does not.
use super::{
    Act, DAY, Deed, HIM, How, Known, Moment, PEOPLE, Parish, Rounds, Somebody, What, close,
    deeds::Hints, words::Words,
};
use glam::{Vec2, Vec3};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

/// So much is enough to believe it.
const ENOUGH: u32 = 2;
/// A wound within so many seconds before it says who did it, and so long
/// before it a bare blade is remembered. Older wrongs count for so long. C
const LATELY: f64 = DAY;
const SAME_DAY: f64 = 0.5 * DAY;
const GRUDGE: f64 = 28. * DAY;
/// Metres at which somebody who passes him finds him, by day and by night, in
/// hours that nobody has watched. C
const PASSES: [f32; 2] = [8., 2.5];
/// The hour of the morning in which everybody looks for whoever has not come
/// home, and seconds that he must be gone by then. C
const LOOKED: std::ops::Range<f64> = 7.0..8.;
const GONE: f64 = 3. * 3600.;
/// Whoever finds him cries out, and those within so many metres come and see
/// him. C
const CALLS: f32 = 100.;
/// So many seconds after he was found somebody has told the constable, and they
/// have carried him to the church. C
const TOLD: f64 = 1800.;
const CARRIED: f64 = 3600.;
/// For so long they speak of it. C
const SPOKEN: f64 = 14. * DAY;

/// What speaks against the player, and what weighs most first.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Reason {
    /// He had wounded him shortly before.
    Wounded,
    /// There was blood on him.
    Blood,
    /// He has something that belonged to him.
    Things,
    /// He was with him shortly before.
    With,
    /// He was seen near the place at that time.
    Near,
    /// He had his sword out on that day.
    Drew,
    /// He had struck or robbed him.
    Quarrel,
    /// He does not say what he knows.
    Silent,
}

impl Reason {
    fn weighs(self) -> u32 {
        match self {
            Self::Wounded => ENOUGH,
            _ => 1,
        }
    }
}

impl Known {
    /// He has found the dead man there.
    fn found(now: Moment, place: Vec2) -> Self {
        Self {
            how: How::Found,
            since: now,
            at: place.to_array(),
            who: false,
            there: place.to_array(),
            lost: None,
            why: BTreeSet::new(),
        }
    }

    /// He knows that it was the player, or believes it.
    pub fn is_sure(&self) -> bool {
        self.who || self.why.iter().map(|it| it.weighs()).sum::<u32>() >= ENOUGH
    }

    /// He knows it, or has a reason to think so.
    pub fn blames(&self) -> bool {
        self.who || !self.why.is_empty()
    }
}

impl Deed {
    /// Somebody lies dead, and nobody knows of it. Whoever has heard something
    /// does not know what it was.
    pub fn is_lost(&self) -> bool {
        self.what == What::Killed && self.is_open() && self.found.is_none()
    }

    /// Where he lies whom he has killed.
    pub fn place(&self) -> Vec2 {
        Vec3::from(self.at).truncate()
    }

    /// He is found, by nobody in particular if nobody is left who would tell
    /// of it.
    fn is_found(&mut self, by: Option<&str>, now: Moment) {
        match by {
            Some(who) => self.turns_up(who, now),
            None => self.found = Some(now),
        }
    }

    /// Somebody finds him.
    fn turns_up(&mut self, who: &str, now: Moment) {
        let news = Known::found(now, self.place());
        self.learn(who, news);
    }

    /// In the morning everybody looks for him who has not come home.
    fn is_looked_for(&self, now: Moment) -> bool {
        self.is_lost() && LOOKED.contains(&now.hour()) && now.since(self.when) > GONE
    }
}

/// Minutes that nobody has watched. Whoever passes the dead man finds him if
/// he still lies there, and in the morning those who look for him do. `stands`
/// is where everybody of these rounds is who is up. Some time later they have told the
/// constable, if there is one, and have woken him for it.
pub(super) fn goes_by(
    deed: &mut Deed,
    now: Moment,
    (rounds, stands): (&Rounds, &[Option<Vec2>]),
    constable: Option<&str>,
    lies: bool,
) {
    if deed.what != What::Killed || !deed.is_open() {
        return;
    }
    if let Some(found) = deed.found {
        let new = constable.filter(|who| deed.known.get(*who).is_none_or(Known::is_vague));
        if let Some(who) = new.filter(|_| now.since(found) > TOLD) {
            let first = |a: &Known, b: &Known| a.since.since(b.since).total_cmp(&0.);
            let by = deed.known.iter().min_by(|a, b| first(a.1, b.1));
            let how = by.map_or(How::Found, |(by, _)| How::Told(by.clone()));
            let news = Known::found(now, deed.place());
            deed.learn(who, Known { how, ..news });
        }
        return;
    }
    let all = rounds.rounds.iter().zip(stands);
    let up: Vec<(&str, Vec2)> = all
        .filter_map(|(it, at)| Some((it.who.as_str(), (*at)?)))
        .filter(|(who, _)| !close(who, HIM))
        .collect();
    let place = deed.place();
    let reach = PASSES[usize::from(now.heavens().sun.z < 0.)];
    let passes = up.iter().filter(|_| lies);
    let passes = passes.clone().find(|(_, at)| at.distance(place) < reach);
    let looks = deed.is_looked_for(now);
    let own = || {
        let dead = deed.to.as_deref().unwrap_or_default();
        let mut all = up.iter().filter(|_| looks);
        (all.clone().find(|(who, _)| close(who, dead)))
            .or_else(|| all.find(|(who, _)| Some(*who) == constable))
    };
    if let Some((who, _)) = passes.or_else(own) {
        deed.turns_up(who, now);
        for (who, _) in up.iter().filter(|(_, at)| at.distance(place) < CALLS) {
            deed.turns_up(who, now);
        }
    }
}

impl Parish {
    /// Which of the killings somebody holds against him, so that he wants
    /// nothing to do with him. His own household stands by him. Whoever only
    /// had one reason to think so forgets it after some weeks.
    pub fn blames(&self, who: &str) -> Option<usize> {
        let his = |it: &Deed| {
            let late = it.found.is_some_and(|at| self.now.since(at) > GRUDGE);
            let thinks = |it: &Known| it.is_sure() || it.blames() && !late;
            it.what == What::Killed && it.is_open() && it.known.get(who).is_some_and(thinks)
        };
        let all = self.deeds.iter().position(his);
        all.filter(|_| !close(who, HIM))
    }

    /// What this one knows of the player that has to do with it.
    fn reasons(&self, deed: usize, who: &str) -> Hints {
        let dead = &self.deeds[deed];
        let mut all = dead.hints.get(who).cloned().unwrap_or_default();
        for it in self.deeds.iter().filter(|it| it.knows(who).is_some()) {
            let before = dead.when.since(it.when);
            let own = it.to == dead.to;
            all.extend(match it.what {
                _ if before < 0. => None,
                What::Drew => (before < SAME_DAY).then_some(Reason::Drew),
                What::Wounded if own && before < LATELY => Some(Reason::Wounded),
                What::Took | What::Struck | What::Wounded if own => {
                    (before < GRUDGE).then_some(Reason::Quarrel)
                }
                _ => None,
            });
        }
        all
    }

    /// Everybody who knows of a death thinks of all that he has seen and
    /// heard of the player.
    pub fn suspect(&mut self) {
        for d in 0..self.deeds.len() {
            if self.deeds[d].what != What::Killed || !self.deeds[d].is_open() {
                continue;
            }
            let knows = |(who, it): (&String, &Known)| {
                let thinks = !it.who && it.how != How::Heard && !close(who, HIM);
                thinks.then(|| (who.clone(), self.reasons(d, who)))
            };
            let all: Vec<_> = self.deeds[d].known.iter().filter_map(knows).collect();
            for (who, why) in all {
                if let Some(it) = self.deeds[d].known.get_mut(&who) {
                    it.why.extend(why);
                }
            }
        }
    }

    /// Something that speaks against him, for somebody who knows of the death.
    pub fn minds(&mut self, deed: usize, who: &str, why: Reason) {
        if let Some(it) = self.deeds[deed].known.get_mut(who).filter(|it| !it.who) {
            it.why.insert(why);
        }
    }

    /// They would believe that he has killed somebody, and he has not paid for
    /// it.
    pub fn is_accused(&self) -> bool {
        let sure =
            |(who, it): (&String, &Known)| it.is_sure() && !self.is_dead(who) && !close(who, HIM);
        let known = |it: &Deed| it.known.iter().any(sure);
        (self.deeds.iter()).any(|it| it.what == What::Killed && it.is_open() && known(it))
    }

    /// He does not come with them, and that is an answer too. Whoever believed
    /// it is certain now.
    pub fn convicts(&mut self, deed: usize) {
        for it in self.deeds[deed].known.values_mut() {
            it.who |= it.is_sure();
        }
    }

    /// He should be at table or in bed by now and does not come, or it is
    /// morning and he was not at home.
    pub fn is_missed(&self, deed: usize) -> bool {
        let deed = &self.deeds[deed];
        let all = Rounds::at(self.place);
        let does = |n| all.whereabouts(&all.days(self.now), n, self.now).1;
        let does = (deed.to.as_ref()).and_then(|who| does(all.number(who)?));
        let comes = matches!(does, Some(Act::Eat | Act::Sleep));
        deed.is_lost() && (comes || deed.is_looked_for(self.now))
    }

    /// Where he should have been when he was killed.
    pub fn was_expected(&self, deed: usize) -> Option<Vec2> {
        let (deed, all) = (&self.deeds[deed], Rounds::at(self.place));
        let who = all.number(deed.to.as_ref()?)?;
        Some(all.whereabouts(&all.days(deed.when), who, deed.when).0)
    }

    /// Time enough has gone by since he was found.
    pub fn is_carried(&self, who: &str) -> bool {
        let him = |it: &&Deed| it.what == What::Killed && it.to.as_deref() == Some(who);
        let found = self.deeds.iter().find(him).and_then(|it| it.found);
        found.is_some_and(|found| self.now.since(found) > CARRIED)
    }

    /// The last one here whom they have carried to the church, as long as people
    /// still speak of it.
    pub fn lately_buried(&self) -> Option<&'static Somebody> {
        let mut all = (self.deeds.iter().rev()).filter(|it| it.what == What::Killed);
        let it = all.find(|it| {
            let since = it.found.map(|found| self.now.since(found));
            since.is_some_and(|since| (CARRIED..SPOKEN).contains(&since))
        })?;
        PEOPLE.get(it.to.as_deref()?)
    }

    /// He has been dead for days, and nobody has asked for him. In the morning
    /// they do.
    pub fn asks_after(&mut self, deed: usize) {
        let (now, who) = (self.now, self.peace());
        let deed = &mut self.deeds[deed];
        if deed.is_looked_for(now) {
            deed.is_found(who, now);
        }
    }

    /// What somebody says who wants nothing to do with him because of a death.
    pub fn turns_away(&self, who: &str, words: &mut Words) -> Option<String> {
        let deed = &self.deeds[self.blames(who)?];
        let case = match deed.knows(who) {
            Some(_) => "knows that he has killed",
            None => "thinks that he has killed",
        };
        let dead = deed.to.as_deref().and_then(|dead| PEOPLE.get(dead));
        let holes = [("who", dead.map_or("a man", |it| it.known()))];
        words.say(case, who, self.now, &holes)
    }

    /// Somebody has found him, whoever that was. Nobody vanishes in silence.
    pub fn comes_out(&mut self, who: &str) {
        let now = self.now;
        let him = |it: &&mut Deed| it.is_lost() && it.to.as_deref() == Some(who);
        let Some(d) = self.deeds.iter_mut().position(|it| him(&it)) else {
            return;
        };
        let place = self.deeds[d].place();
        let up = |by: &&String| self.awake(by) && !self.is_dead(by) && !close(by, HIM);
        let far = |by: &String| Vec2::from(self.folk[by].at).distance(place);
        let by = (self.folk.keys().filter(up)).min_by(|a, b| far(a).total_cmp(&far(b)));
        let by = by.map(String::as_str).or(self.peace()).map(str::to_owned);
        self.deeds[d].is_found(by.as_deref(), now);
    }
}

#[cfg(test)]
mod tests;
