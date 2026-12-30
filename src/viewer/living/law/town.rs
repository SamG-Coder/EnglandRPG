//! The law where officers keep the peace (`parish::Court`), in York and at Castle
//! Urquhart. They are paid for it, and only they lay hands on him. Whoever sees a blade or a blow cries out, runs away from it or stops
//! and stares, and somebody runs for the nearest officer. That one takes money,
//! or he takes him along to prison (`cell`). Whoever goes on fighting
//! before his eyes, or does not come with him, is taken by force (`hunt`).
use super::*;
use crate::parish::{Act, Court, Errand, HURRY, is_officer, local};
use hunt::CLOSES;
use minds::{ARRIVED, GOES, LOOKS, NEXT, RUNS, STANDS, Sights, TALKS, at, brings, go, up};

/// Who is so near to it runs away, in metres, but no more than so many at once,
/// to a place so far from there, and stays away for so many seconds. C
const FLEES: f32 = 8.;
const MANY: usize = 12;
const SAFE: f32 = 22.;
const HIDES: f32 = 25.;
/// Whoever is within so many metres stops and looks there, for so many seconds
/// of the village after each look. C
const STARES: f32 = 22.;
const MINDS: f64 = 14.;
/// Seconds of the village for which a deed still frightens people. C
const FRIGHT: f64 = 300.;
/// So many officers go there, and the others keep to their places. C
const COME: usize = 4;
/// An officer sees him fight from this near, and lets him do so for as many
/// seconds after he has told him to stop. C
const SEES: f32 = 12.;
const STOPS: f32 = 4.;
/// So many seconds after that the other man has stopped too. C
const PARTS: f32 = 1.;
/// Metres from the nearest of its places that still belong to it.
const CITY: f32 = 40.;

#[derive(Default)]
pub(super) struct Town {
    /// Who runs away, where to, and for how many more seconds.
    flees: BTreeMap<String, (Vec2, f32)>,
    /// Seconds since an officer has told him to stop fighting.
    told: Option<f32>,
}

/// Officers keep the peace here.
pub(super) fn has_officers(now: &Now) -> bool {
    Court::of(now.parish.place).is_some()
}

/// He is among the houses of such a place or right outside of them.
pub(super) fn is_city(at: Vec2, now: &Now) -> bool {
    let all = &Rounds::at(now.parish.place).places;
    all.iter().any(|it| it.at.distance(at) < CITY)
}

/// He stands on his own feet, and nobody has got the better of him.
fn able(now: &Now, who: &str) -> bool {
    let i = now.cast.iter().position(|it| it == who);
    let lies = (i.zip(now.bout.as_ref())).is_some_and(|(i, bout)| bout.duel.lies(i));
    up(now, who) && !lies && !now.parish.fight.gave_up.contains(who)
}

/// He goes at him, or defends himself. Whoever only stands before him does not.
fn fights(now: &Now, who: &str) -> bool {
    let fight = &now.parish.fight;
    let with = fight.with.as_deref() == Some(who) && now.fights();
    with || fight.wants.as_deref() == Some(who) || fight.foes.contains(who)
}

fn watch<'a>(now: &'a Now) -> impl Iterator<Item = &'a String> {
    let own = |who: &&String| is_officer(who) && able(now, who);
    now.cast.iter().skip(1).filter(own)
}

impl Law {
    /// Which officer sees to it: whoever is asking him already, and otherwise
    /// the nearest one, first of all those who know of this deed.
    pub(super) fn serjeant(now: &Now, d: Option<usize>) -> String {
        let asks = now.parish.asked.as_ref().map(|it| &it.who);
        if let Some(who) = asks.filter(|who| is_officer(who) && able(now, who)) {
            return who.clone();
        }
        let him = now.view.eye.truncate();
        let knows = |who: &str| d.is_some_and(|d| now.parish.deeds[d].knows(who).is_some());
        let far = |who: &str| at(now, who).map_or(f32::MAX, |at| at.distance(him));
        let first = |a: &&String, b: &&String| {
            let less = far(a).total_cmp(&far(b));
            knows(b).cmp(&knows(a)).then(less)
        };
        watch(now).min_by(first).cloned().unwrap_or_default()
    }

    /// He pays for everything at once, or he comes along.
    pub(super) fn city_wants(&self, d: usize, now: &Now) -> Option<(String, Wants)> {
        let deed = &now.parish.deeds[d];
        let who = Self::serjeant(now, Some(d));
        deed.knows(&who).filter(|_| self.forfeit(d, now))?;
        let sum = now.parish.bounty();
        let pays = deed.refused.is_empty() && now.parish.man.purse.sum() >= sum;
        Some((who, if pays { Wants::Fine(sum) } else { Wants::Come }))
    }

    /// Where an officer looks for him: where he last saw him, or was told that
    /// he is. If he does not find him there he goes back to his place.
    pub(super) fn city_seek(d: usize, who: &str, sees: bool, now: &mut Now) -> Option<Vec2> {
        let (time, at) = (now.parish.now, at(now, who)?);
        let known = now.parish.deeds[d].known.get_mut(who)?;
        let there = Vec2::from(known.there);
        if let Some(since) = known.lost {
            return (time.since(since) < LOOKS).then_some(there);
        }
        if !sees && at.distance(there) < ARRIVED {
            known.lost = Some(time);
        }
        Some(there)
    }

    /// Who goes where because of it.
    pub(super) fn city_errands(
        &mut self,
        d: usize,
        sights: &Sights,
        now: &mut Now,
    ) -> Vec<(String, Errand)> {
        let mut all = vec![];
        let deed = now.parish.deeds[d].clone();
        if !deed.is_open() {
            return all;
        }
        let him = now.view.eye.truncate();
        let far =
            |who: &String, to: Vec2, now: &Now| at(now, who).map_or(f32::MAX, |at| at.distance(to));
        let first = self.claim(d, now).map(|(who, _)| who);
        let mut come: Vec<String> = (watch(now))
            .filter(|who| deed.known.contains_key(*who))
            .cloned()
            .collect();
        come.sort_by(|a, b| {
            let asks = |who: &String| first.as_ref() == Some(who);
            let near = far(a, him, now).total_cmp(&far(b, him, now));
            asks(b).cmp(&asks(a)).then(near)
        });
        let grave = deed.is_grave();
        // Nobody runs because of a sword that has only been shown.
        let runs = grave || deed.what >= What::Struck;
        for (row, who) in come.into_iter().take(COME).enumerate() {
            let known = &deed.known[&who];
            if !grave && row > 0 && known.who && !sights.contains_key(&who) {
                continue;
            }
            let sees = sights.contains_key(&who);
            let Some(to) = Self::city_seek(d, &who, sees, now) else {
                continue;
            };
            let near = match row {
                _ if grave && known.who => CLOSES,
                0 => TALKS,
                _ => STANDS + NEXT * row as f32,
            };
            let on = if grave && known.who && sees {
                self.ahead(&who, now)
            } else {
                Vec2::ZERO
            };
            all.push((who, go(to + on, near, if runs { RUNS } else { GOES })));
        }
        // Somebody fetches one of them.
        let heard = watch(now).any(|who| deed.known.contains_key(who));
        let officer = Self::serjeant(now, None);
        if let Some(there) = at(now, &officer).filter(|_| !heard && deed.what.is_loud()) {
            let goes = |who: &&String| {
                let free = !self.town.flees.contains_key(*who) && !fights(now, who);
                free && deed.knows(who).is_some() && !close(who, HIM) && able(now, who)
            };
            let who = (deed.known.keys().filter(goes))
                .min_by(|a, b| far(a, there, now).total_cmp(&far(b, there, now)));
            let tells = |who: &String| brings(now, who, &officer, RUNS.max(HURRY));
            all.extend(who.map(tells).into_iter().flatten());
        }
        all
    }

    /// Those who are near run away from it, and the others stop and stare.
    pub(super) fn city_flees(
        &mut self,
        sights: &Sights,
        errands: &mut BTreeMap<String, Errand>,
        now: &mut Now,
    ) {
        let (him, time) = (now.view.eye.truncate(), now.parish.now);
        for (_, left) in self.town.flees.values_mut() {
            *left -= THINKS;
        }
        let there = |who: &String, to: Vec2| at(now, who).is_none_or(|at| at.distance(to) < 1.5);
        (self.town.flees)
            .retain(|who, (to, left)| *left > 0. && able(now, who) && !there(who, *to));
        let new = |it: &Deed| {
            let fresh = time.since(it.when) < FRIGHT || it.over.is_none() && it.what == What::Drew;
            it.is_open() && it.what.is_loud() && fresh
        };
        let afraid = now.fights() || now.parish.deeds.iter().any(new);
        let mut stare = vec![];
        for (who, seen) in sights.iter().filter(|_| afraid) {
            let person = &now.parish.folk[who];
            // Whoever sells has his board before him, and a prisoner has nowhere
            // to go.
            let shut = ["sells-", "cell-", "inn-"]
                .iter()
                .any(|it| local(&person.place).starts_with(it));
            let busy = fights(now, who) || errands.contains_key(who) || is_officer(who);
            if shut || busy || !able(now, who) || self.town.flees.contains_key(who) {
                continue;
            }
            if seen.far < FLEES && self.town.flees.len() < MANY {
                let from = Vec2::from(person.at);
                let away = (from - him).normalize_or(Vec2::X);
                let safe = |to: &Vec2| to.distance(him) > SAFE && (*to - from).dot(away) > 0.;
                let all = Rounds::at(now.parish.place).places.iter();
                let open = all.filter(|it| it.does != Act::Away && !it.id.starts_with("cell-"));
                let to = (open.map(|it| it.at).filter(safe))
                    .min_by(|a, b| a.distance(from).total_cmp(&b.distance(from)));
                if let Some(to) = to {
                    self.town.flees.insert(who.clone(), (to, HIDES));
                    continue;
                }
            }
            if seen.far < STARES {
                stare.push(who.clone());
            }
        }
        for who in stare {
            now.parish.call(&who, him, MINDS);
        }
        for (who, (to, _)) in &self.town.flees {
            errands.entry(who.clone()).or_insert(go(*to, 0.8, RUNS));
        }
    }

    /// He fights before the eyes of an officer, who tells him to stop. If he
    /// does not they take him by force.
    pub(super) fn city_breaks_up(&mut self, sights: &Sights, now: &mut Now) {
        let minds =
            |it: &Deed, who: &str| it.is_open() && it.what.is_loud() && it.knows(who).is_some();
        let near = (sights.iter())
            .filter(|(who, it)| is_officer(who) && it.far < SEES && able(now, who))
            .min_by(|a, b| a.1.far.total_cmp(&b.1.far))
            .and_then(|(who, _)| {
                let d = now.parish.deeds.iter().rposition(|it| minds(it, who))?;
                Some((who.clone(), d))
            });
        let asks = |it: &crate::parish::Asked| is_officer(&it.who);
        let heard = self.town.told.is_some_and(|since| since > PARTS);
        if near.is_some() && (heard || now.parish.asked.as_ref().is_some_and(asks)) {
            Self::parts(now);
        }
        let Some((who, d)) = near.filter(|_| now.fights()) else {
            self.town.told = None;
            return;
        };
        if now.parish.deeds[d].is_grave() {
            return;
        }
        let Some(since) = &mut self.town.told else {
            self.town.told = Some(0.);
            self.lines.clear();
            self.speaks = self.speaks.min(NOTICES);
            self.says("stop fighting", &who, now);
            return;
        };
        *since += THINKS;
        if *since > STOPS {
            self.town.told = None;
            self.by_force(d, now);
        }
    }

    /// Whoever was fighting with him leaves it to the officers. Otherwise he
    /// would have to defend himself while they talk to him, and they would take
    /// that for a refusal.
    fn parts(now: &mut Now) {
        let men = 1..now.cast.len();
        let others: Vec<usize> = men.filter(|i| !is_officer(&now.cast[*i])).collect();
        if let Some(bout) = &mut now.bout {
            for man in others {
                bout.duel.calms(man);
            }
        }
    }

    /// He does not let them take him, and now they do not ask any more.
    pub(super) fn by_force(&mut self, d: usize, now: &mut Now) {
        now.parish.asked = None;
        now.parish.deeds[d].force = Some(now.parish.now);
        self.rest = 0.;
    }
}
