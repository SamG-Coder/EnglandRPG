//! Nobody has seen who killed him, but some of them know something of the
//! player that has to do with it (`parish::Reason`). Whoever has one reason
//! looks after him, wants nothing to do with him and says why. The constable
//! asks him what he knows of it. With two reasons they believe it, and the
//! constable comes for him with all who do. If he does not go with them they
//! go at him (`hunt`).
use super::*;
use crate::parish::{Reason, Thing};
use minds::{Sights, at};

/// Whoever was with him, or so near to the place, so many seconds of the
/// village before or after it, has to do with it, metres. C
const THEN: f64 = 1800.;
const WITH: f32 = 4.;
const NEAR: f32 = 25.;
/// Metres at which somebody sees blood on him, and whose things he has.
const SHOWS: f32 = 8.;
/// Whoever suspects him looks after him from this near, for so many seconds of
/// the village, and seconds until the next one does. C
const SHUNS: f32 = 7.;
const LOOKS: f64 = 40.;
const PAUSE: f32 = 9.;

#[derive(Default)]
pub(super) struct Suspects {
    /// When somebody has last seen him together with another one.
    with: BTreeMap<[String; 2], Moment>,
    /// Who has told him why he wants nothing to do with him.
    said: BTreeSet<(usize, String)>,
    /// What one of them has already told another of whom he suspects.
    told: BTreeSet<(usize, Option<Reason>)>,
    /// Seconds until the next one looks after him.
    pause: f32,
    /// His blade was out when they asked him to come with them.
    bare: bool,
}

/// The constable would take him along, but does not know that it was he.
fn is_doubted(deed: &Deed, asked: &Asked) -> bool {
    let come = deed.what == What::Killed && asked.wants == Wants::Come;
    come && deed.knows(&asked.who).is_none()
}

impl Law {
    /// What those who see him now would remember if somebody were found dead.
    pub(super) fn remembers(&mut self, sights: &Sights, now: &mut Now) {
        let (him, time) = (now.view.eye.truncate(), now.parish.now);
        let knows = |it: &&String| sights[*it].knows && !close(it, HIM);
        let seen: Vec<String> = sights.keys().filter(knows).cloned().collect();
        for who in &seen {
            for other in now.cast.iter().skip(1).filter(|other| *other != who) {
                if at(now, other).is_some_and(|at| at.distance(him) < WITH) {
                    self.suspects
                        .with
                        .insert([who.clone(), other.clone()], time);
                }
            }
        }
        for d in 0..now.parish.deeds.len() {
            let deed = &now.parish.deeds[d];
            if !hunt::is_killing(deed) {
                continue;
            }
            let near = him.distance(deed.place()) < NEAR;
            let near = near && time.since(deed.when) < THEN && at(now, dead(deed)).is_some();
            let blood = now.parish.man.blood.is_some();
            let own = |(at, it): (At, &Thing)| {
                let shows = matches!(at, At::Hand | At::Sword | At::Worn(_));
                shows && it.whose == deed.to && it.whose.is_some()
            };
            let things = now.parish.man.things().any(own);
            for who in &seen {
                let shows = sights[who].far < SHOWS;
                let all = [
                    (near, Reason::Near),
                    (shows && blood, Reason::Blood),
                    (shows && things, Reason::Things),
                ];
                for (_, why) in all.into_iter().filter(|(is, _)| *is) {
                    let hints = &mut now.parish.deeds[d].hints;
                    hints.entry(who.clone()).or_default().insert(why);
                }
            }
        }
    }

    /// Somebody has just been killed. Whoever has seen the player with him
    /// shortly before will think of it.
    pub(super) fn was_with(&mut self, first: usize, now: &mut Now) {
        let time = now.parish.now;
        for deed in &mut now.parish.deeds[first..] {
            if deed.what != What::Killed || time.since(deed.when) > minds::FRESH {
                continue;
            }
            for ([who, other], when) in &self.suspects.with {
                if deed.to.as_ref() == Some(other) && time.since(*when) < THEN {
                    let hints = deed.hints.entry(who.clone()).or_default();
                    hints.insert(Reason::With);
                }
            }
        }
        (self.suspects.with).retain(|_, when| time.since(*when) < THEN);
    }

    /// The constable wants to hear once what he knows of it, and takes him
    /// along as soon as he believes that it was he.
    pub(super) fn doubts(d: usize, now: &Now) -> Option<(String, Wants)> {
        let deed = &now.parish.deeds[d];
        let who = Self::serves(now, None);
        let known = deed.known.get(&who).filter(|it| !it.who)?;
        if known.is_sure() {
            return Some((who, Wants::Come));
        }
        (known.blames() && deed.answered.is_none()).then_some((who, Wants::Account))
    }

    /// He has said what he knows, or nothing.
    pub(super) fn accounts(asked: &Asked, says: bool, now: &mut Now) {
        now.parish.deeds[asked.deed].answered = Some(now.parish.now);
        if !says {
            now.parish.minds(asked.deed, &asked.who, Reason::Silent);
        }
    }

    /// Whether they only believe it for whom he does not come along.
    pub(super) fn is_doubted(asked: &Asked, now: &Now) -> bool {
        let deed = now.parish.deeds.get(asked.deed);
        deed.is_some_and(|deed| is_doubted(deed, asked))
    }

    /// He does not come with them. That is an answer too, and they go at him.
    pub(super) fn turn_on_him(&mut self, d: usize, now: &mut Now) {
        now.parish.asked = None;
        now.parish.convicts(d);
        self.rest = 0.;
    }

    /// They have asked him to come with them, and he draws or strikes.
    pub(super) fn resists(&mut self, now: &mut Now) {
        let asked = now.parish.asked.clone();
        let Some(asked) = asked.filter(|it| Self::is_doubted(it, now)) else {
            self.suspects.bare = now.parish.man.drawn;
            return;
        };
        let draws = now.parish.man.drawn && !self.suspects.bare;
        let strikes = !done(&now.parish.fight.news, now.parish.story.agreed()).is_empty();
        self.suspects.bare &= now.parish.man.drawn;
        if draws || strikes || now.fights() {
            self.lines.clear();
            self.speaks = 0.;
            if let Some(line) = words::replies(&asked, &now.parish.deeds[asked.deed], false) {
                self.say(&asked.who, None, line, SHOUT);
            }
            self.turn_on_him(asked.deed, now);
        }
    }

    /// He tells another why he thinks that it was he, or that somebody lies
    /// dead there.
    pub(super) fn tells_why(&mut self, d: usize, who: &str, to: &str, now: &Now) {
        let deed = &now.parish.deeds[d];
        let Some(known) = deed.known.get(who).filter(|it| !it.who) else {
            return;
        };
        let why = known.why.first().copied();
        if !self.suspects.told.insert((d, why)) {
            return;
        }
        let line = match why {
            Some(why) => Some(words::against(deed, why)),
            None => self.line_of("he lies there", who, d, now),
        };
        if let Some(line) = line {
            self.say(who, Some(to), line, TALK);
        }
    }

    /// Whoever suspects him stops when he passes and looks after him, and
    /// tells him once why.
    pub(super) fn shuns(&mut self, sights: &Sights, now: &mut Now) {
        let quiet = self.lines.is_empty() && self.speaks <= 0. && now.parish.asked.is_none();
        if self.suspects.pause > 0. || !quiet || now.fights() {
            return;
        }
        // The constable asks him instead, and whoever is sure comes with him and
        // leaves it to him.
        let comes = |who: &String, d: usize| {
            let sure = now.parish.deeds[d].known[who].is_sure();
            Self::doubts(d, now).is_some_and(|(by, _)| by == *who)
                || sure && now.parish.errands.contains_key(who)
        };
        let near = (sights.iter())
            .filter(|(who, it)| it.far < SHUNS && it.knows && !minds::is_guard(who))
            .filter_map(|(who, it)| Some((who, it.far, now.parish.blames(who)?)))
            .filter(|(who, _, d)| !comes(who, *d))
            .min_by(|a, b| a.1.total_cmp(&b.1));
        let Some((who, _, d)) = near else {
            return;
        };
        self.suspects.pause = PAUSE;
        let deed = &now.parish.deeds[d];
        let why = deed.known.get(who).and_then(|it| it.why.first());
        let line = why.map(|why| words::shuns(deed, *why));
        if let Some(line) = line.filter(|_| self.suspects.said.insert((d, who.clone()))) {
            self.say(who, None, line, TALK);
        } else {
            now.parish.call(who, now.view.eye.truncate(), LOOKS);
        }
    }

    pub(super) fn suspicion_goes_on(&mut self, now: &Now) {
        self.suspects.pause -= now.dt;
    }
}

fn dead(deed: &Deed) -> &str {
    deed.to.as_deref().unwrap_or_default()
}
