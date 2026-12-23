//! Somebody lies dead. Whoever is near enough hears him cry out and fall,
//! turns round and comes to look. Whoever sees him lie there calls the others.
//! Where nobody was near he lies until somebody passes, or until he is missed
//! at table. Then his household and the constable look for him, first where he
//! should have been, and then on his way.
use super::*;
use crate::parish::{Errand, How, Known};
use minds::{GOES, TALKS, at, go, up};

/// How loud it is when somebody is struck dead, in decibels a metre away, and
/// metres beyond which nobody makes anything of it. C
const FALLS: f32 = 71.;
const HEARS: f32 = 12.;
/// Seconds of the village for which whoever hears it looks there. C
const TURNS: f64 = 30.;
/// Metres at which somebody who lies on the ground is taken for a man, and how
/// high he lies.
const LIES: f32 = 25.;
const LOW: f32 = 0.2;
/// Seconds of the village after which they look for him on his way, and
/// seconds until one of them calls his name again. C
const ASKED: f64 = 900.;
const AGAIN: f32 = 14.;
/// So many of his household go and look for him.
const GO: usize = 2;

#[derive(Default)]
pub(super) struct Search {
    /// Seconds until they call his name again.
    calls: f32,
}

/// He knows that somebody lies dead there.
fn has_found(deed: &Deed, who: &str) -> bool {
    deed.known.get(who).is_some_and(|it| !it.is_vague())
}

impl Law {
    /// Somebody has just been killed. Whoever is near enough hears it, even
    /// with his back to it, but not what it was.
    pub(super) fn falls(first: usize, now: &mut Now) {
        let time = now.parish.now;
        for d in first..now.parish.deeds.len() {
            let deed = &now.parish.deeds[d];
            if deed.what != What::Killed || time.since(deed.when) > minds::FRESH {
                continue;
            }
            let place = deed.place();
            for it in now.parish.who_hears(now.floor, place, FALLS) {
                if it.far < HEARS && now.parish.hears_fall(d, &it.who) {
                    now.parish.call(&it.who, place, TURNS);
                }
            }
        }
    }

    /// Who sees him lie there now, as long as he does. The first one calls the
    /// others.
    pub(super) fn finds(&mut self, d: usize, now: &mut Now) {
        let deed = &now.parish.deeds[d];
        let Some(dead) = deed.to.clone().filter(|_| hunt::is_killing(deed)) else {
            return;
        };
        let Some(place) = at(now, &dead) else {
            now.parish.asks_after(d);
            return;
        };
        let low = place.extend(now.floor.ground_height(place));
        now.parish.deeds[d].at = low.to_array();
        let him = now.view.eye.truncate();
        let light = (now.parish).firelight_from(place, him.distance(place));
        let finds = |who: &&String| {
            let near = at(now, who).is_some_and(|at| at.distance(place) < LIES);
            let new = !has_found(&now.parish.deeds[d], who) && up(now, who);
            let sees = || {
                let seen = now.parish.sees(who, now.floor, place, light);
                seen.is_some_and(|it| it.knows)
                    && (now.parish).sees_place(who, now.floor, low + LOW * Vec3::Z)
            };
            near && new && sees()
        };
        let all: Vec<String> = now.parish.folk.keys().filter(finds).cloned().collect();
        for who in &all {
            now.parish.finds_dead(d, who);
        }
        // Whoever can be heard by the player says it.
        let calls = (all.iter()).find(|who| now.cast.contains(who));
        let Some(who) = calls.or(all.first()).filter(|who| !close(who, HIM)) else {
            return;
        };
        if self.cried.insert(d) {
            self.lines.clear();
            self.speaks = self.speaks.min(NOTICES);
            if let Some(line) = self.line_of("a dead man", who, d, now) {
                self.say(who, None, line, SHOUT);
            }
            now.parish.cry(d, who, now.floor);
        }
    }

    /// He does not come to table or to bed, and nobody has found him.
    pub(super) fn misses(&mut self, d: usize, now: &mut Now) {
        let time = now.parish.now;
        let deed = &now.parish.deeds[d];
        let lies = deed.to.as_ref().is_some_and(|who| at(now, who).is_some());
        let new = lies && deed.missed.is_none() && time.since(deed.when) > ASKED;
        if new && now.parish.is_missed(d) {
            now.parish.deeds[d].missed = Some(time);
        }
    }

    /// Those who look for him, and where.
    pub(super) fn searches(&mut self, d: usize, now: &Now) -> Vec<(String, Errand)> {
        let deed = &now.parish.deeds[d];
        let Some(missed) = deed.missed.filter(|_| deed.is_lost()) else {
            return vec![];
        };
        let dead = deed.to.as_deref().unwrap_or_default();
        let gone = now.parish.now.since(missed);
        let first = now.parish.was_expected(d).filter(|_| gone < ASKED);
        let to = first.unwrap_or(deed.place());
        let own = (now.parish.folk.keys()).filter(|who| close(who, dead) && !close(who, HIM));
        let own = own.filter(|who| up(now, who)).take(GO).cloned();
        let constable = Some(Self::serves(now, None)).filter(|who| up(now, who));
        let all: BTreeSet<String> = own.chain(constable).collect();
        if self.search.calls <= 0.
            && self.lines.is_empty()
            && self.speaks <= 0.
            && let Some(who) = all.iter().find(|who| now.cast.contains(who))
            && let Some(line) = self.line_of("where is he", who, d, now)
        {
            self.say(who, None, line, CALL);
            self.search.calls = AGAIN;
        }
        all.into_iter()
            .map(|who| (who, go(to, TALKS, GOES)))
            .collect()
    }

    pub(super) fn search_goes_on(&mut self, now: &Now) {
        self.search.calls -= now.dt;
    }
}

/// He stays with the dead man for longer than where he has only looked for
/// somebody.
pub(super) fn stands_by(known: &Known) -> bool {
    known.how == How::Found
}
