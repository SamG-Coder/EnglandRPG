//! Whoever has killed somebody has the village against him. Nobody asks him
//! anything any more. Everybody who knows who did it and is able to goes at
//! him with what he has, until he gives up or lies on the ground. Then they
//! hold him, and the constable has him. Whoever has only cut somebody down has
//! those against him who stand near, for as long as his blade is out. Who goes
//! at him stands in `parish::Fight::foes`. An errand leads each of them to
//! where he last saw him, and the fight does the rest.
use super::*;
use crate::parish::{Errand, HURRY, Known, Witness, has_to_come, is_officer};
use minds::{NEXT, RUNS, STANDS, Sights, TALKS, at, go, is_guard, table, yard};

/// How near they mean to come to him, in metres, and from where one of them
/// can lay hands on him. C
pub(super) const CLOSES: f32 = 1.2;
const REACHES: f32 = 2.5;
/// Whoever is within so many metres does not stand by when he cuts somebody
/// down, for so many seconds of the village. C
const NEARBY: f32 = 15.;
const HEATED: f64 = 900.;
/// Seconds by which they are ahead of him when he goes away from them, or else
/// they would slow down behind him, and metres from which nobody loses him who
/// is after him, even if he slips past. C
const LEADS: f32 = 1.2;
const KEEPS: f32 = 6.;
/// Seconds until they have him after he has given up, and when he lies there. C
const TAKEN: f32 = 1.5;
const LIES: f32 = 2.;
/// He has given up for as long as he stays within so many metres of there.
const STAYS: f32 = 3.;
/// Metres from which they call on him to give up, and seconds until the next
/// one does. C
const CALLS: f32 = 8.;
const AGAIN: f32 = 7.;
/// Whoever sees him with a bare blade so near to a dead man knows who did it.
const BESIDE: f32 = 4.;
/// Whoever looks for him so many metres away from him has lost him, and so
/// many seconds go by until somebody calls the others to him again. C
const LOSES: f32 = 20.;
const POINTS: f32 = 12.;
/// Seconds from his death until it begins to be dark, and until it is.
const SEES: f32 = 3.;
const DIMS: f32 = 1.6;

#[derive(Default)]
pub(super) struct Hunt {
    /// The deeds of which somebody has already told another who it was.
    told: BTreeSet<usize>,
    /// Where he has given up to them.
    yields: Option<Vec2>,
    /// Seconds for which somebody could have laid hands on him since then.
    beside: f32,
    /// He lies there and waits until they find him.
    waits: bool,
    /// Seconds until somebody points him out to the others again.
    points: f32,
    /// Seconds since they have killed him.
    dead: Option<f32>,
}

pub(super) fn is_killing(deed: &Deed) -> bool {
    deed.what == What::Killed && deed.is_open()
}

/// He has just cut somebody down and still has the blade in his hand.
fn is_raging(deed: &Deed, now: &Now) -> bool {
    let man = &now.parish.man;
    let late = now.parish.now.since(deed.when) > HEATED;
    let wound = deed.what == What::Wounded && deed.is_open() && !late;
    wound && man.drawn && man.sword.is_some()
}

fn lies(now: &Now) -> bool {
    now.bout.as_ref().is_some_and(|bout| bout.duel.down())
}

/// He knows that he has killed, and has nothing else to ask him.
pub(super) fn is_after(who: &str, now: &Now) -> bool {
    (now.parish.deeds.iter()).any(|it| it.is_grave() && it.knows(who).is_some())
}

/// He could go at him, and would. A cry wakes whoever sleeps. The lord's men
/// leave the barn only for a killer whom they see. Where there are officers they
/// do it alone.
fn can_strike(who: &str, sees: bool, now: &Now) -> bool {
    let i = now.cast.iter().position(|it| it == who);
    let felled = (i.zip(now.bout.as_ref())).is_some_and(|(i, bout)| bout.duel.lies(i));
    let here = now.parish.folk.get(who).is_some_and(|it| it.here());
    let able = if town::has_officers(now) {
        is_officer(who)
    } else {
        has_to_come(who) || is_guard(who) && sees
    };
    able && here && !felled && !close(who, HIM) && !now.parish.is_dead(who)
}

fn in_sight(now: &Now, a: Vec2, b: Vec2) -> bool {
    let eyes = [a, b].map(|p| p.extend(now.floor.ground_height(p) + EYE));
    now.floor.in_sight(eyes[0], eyes[1])
}

/// Whoever is after him turns with him.
pub(super) fn keep(sights: &mut Sights, now: &Now) {
    let him = now.view.eye.truncate();
    for who in &now.parish.fight.foes {
        let far = at(now, who).map(|at| (at.distance(him), in_sight(now, at, him)));
        if let Some((far, true)) = far.filter(|(far, _)| *far < KEEPS) {
            sights.entry(who.clone()).or_insert_with(|| Witness {
                who: who.clone(),
                far,
                well: 1.,
                knows: true,
            });
        }
    }
}

/// He stands with a bare blade beside the man who was killed.
pub(super) fn is_red_handed(deed: &Deed, now: &Now) -> bool {
    let man = &now.parish.man;
    let place = Vec3::from(deed.at).truncate();
    let there = |who: &String| !now.parish.buried.contains(who);
    is_killing(deed)
        && man.drawn
        && man.sword.is_some()
        && deed.to.as_ref().is_some_and(there)
        && place.distance(now.view.eye.truncate()) < BESIDE
}

impl Law {
    /// One of the lines for this case, with the name of whoever was killed.
    pub(super) fn line_of(&mut self, case: &str, who: &str, d: usize, now: &Now) -> Option<String> {
        let dead = now.parish.deeds[d].to.as_deref();
        let holes = [("who", dead.map_or("a man", words::name))];
        self.book.say(case, who, now.parish.now, &holes)
    }

    /// Whoever sees it cries out, even if he does not know who that is there.
    pub(super) fn cries_murder(&mut self, d: usize, who: &str, knows: bool, now: &mut Now) {
        if !self.cried.insert(d) {
            return;
        }
        // Nobody waits until others have said what they have to say.
        self.lines.clear();
        self.speaks = self.speaks.min(NOTICES);
        let case = if knows { "murder" } else { "murder far away" };
        if let Some(line) = self.line_of(case, who, d, now) {
            self.say(who, None, line, SHOUT);
        }
        now.parish.cry(d, who, now.floor);
    }

    /// He tells the first one who comes who it was.
    pub(super) fn names_him(&mut self, d: usize, who: &str, to: &str, now: &Now) {
        if now.parish.deeds[d].knows(to).is_some()
            && self.hunt.told.insert(d)
            && let Some(line) = self.line_of("he has killed", who, d, now)
        {
            self.say(who, Some(to), line, TALK);
        }
    }

    /// Who goes where because of it: at him whoever knows that it was he, and
    /// to the cry or to the dead man whoever has only heard of that. Those who
    /// believe that it was he come with the constable and stand round him.
    /// Somebody who does not see him fetches the constable.
    pub(super) fn chase(&self, d: usize, sights: &Sights, now: &mut Now) -> Vec<(String, Errand)> {
        let deed = &now.parish.deeds[d];
        let constable = Self::serves(now, None);
        let mut all = vec![];
        if let Some(there) = at(now, &constable).filter(|_| !deed.known.contains_key(&constable)) {
            let far = |who: &String| at(now, who).map_or(f32::MAX, |at| at.distance(there));
            let goes = |who: &&String| {
                let free = !sights.contains_key(*who) && !close(who, HIM) && !is_guard(who);
                let tells = deed.known.get(*who).is_some_and(|it| !it.is_vague());
                free && tells && minds::up(now, who)
            };
            let who = (deed.known.keys().filter(goes)).min_by(|a, b| far(a).total_cmp(&far(b)));
            all.extend(who.map(|who| (who.clone(), go(there, TALKS, HURRY))));
        }
        let comes = |(who, known): (&String, &Known)| {
            let seen = sights.contains_key(who);
            let row = now.cast.iter().skip(1).position(|it| it == who);
            let can = can_strike(who, seen, now) && (known.who || !is_guard(who));
            let near = match row.filter(|_| seen && known.is_sure()) {
                _ if known.who => CLOSES,
                Some(row) if *who != constable => STANDS + NEXT * row as f32,
                _ => TALKS,
            };
            let pace = if known.who || known.is_vague() {
                RUNS
            } else {
                HURRY
            };
            can.then(|| (who.clone(), near, pace, known.who))
        };
        let come: Vec<_> = deed.known.iter().filter_map(comes).collect();
        for (who, near, pace, after) in come {
            if let Some(to) = Self::seek(d, &who, sights, now) {
                let seen = sights.get(&who).filter(|_| after);
                let on = seen.map_or(Vec2::ZERO, |_| self.ahead(&who, now));
                all.push((who, go(to + on, near, pace)));
            }
        }
        all
    }

    /// How far beyond him somebody runs who sees him go away.
    pub(super) fn ahead(&self, who: &str, now: &Now) -> Vec2 {
        if self.away {
            return Vec2::ZERO;
        }
        let him = now.view.eye.truncate();
        let way = at(now, who).map_or(Vec2::ZERO, |at| (him - at).normalize_or_zero());
        let on = way * way.dot(self.watch.goes).max(0.) * LEADS;
        if in_sight(now, him, him + on) {
            on
        } else {
            Vec2::ZERO
        }
    }

    /// Who goes at him now, and what they call to him. Returns whether anybody
    /// does.
    pub(super) fn hunts(&mut self, sights: &Sights, now: &mut Now) -> bool {
        let free = self.hunt.yields.is_none() && !lies(now) && !self.away;
        let home = [yard()[0], table()].map(|at| at.to_array());
        let mut foes = BTreeMap::new();
        for (d, deed) in now.parish.deeds.iter().enumerate() {
            let raging = is_raging(deed, now);
            if !raging && !deed.is_grave() {
                continue;
            }
            for (who, known) in &deed.known {
                let sees = sights.get(who).filter(|it| it.knows);
                let seen = sees.is_some();
                // He is still on his way to where he has seen him.
                let after = seen || known.lost.is_none() && !home.contains(&known.there);
                // The wounded one does as he can.
                let near = sees.is_some_and(|it| it.far < NEARBY) && deed.to.as_ref() != Some(who);
                if free
                    && known.who
                    && if raging { near } else { after }
                    && now.cast.contains(who)
                    && can_strike(who, seen, now)
                    && !now.parish.fight.gave_up.contains(who)
                {
                    foes.insert(who.clone(), d);
                }
            }
        }
        let far = |who: &String| sights.get(who).map_or(f32::MAX, |it| it.far);
        if self.away {
            let near = |a: &&String, b: &&String| far(a).total_cmp(&far(b));
            let after = now.parish.fight.foes.iter();
            if let Some(who) = after.filter(|who| far(who) < LOSES).min_by(near) {
                self.lines.clear();
                self.speaks = self.speaks.min(NOTICES);
                self.says("lets him go", who, now);
            }
        }
        // Whoever is not against him any more does not want to fight him.
        let fight = &mut now.parish.fight;
        let before = &fight.foes;
        let stops = |who: &mut String| before.contains(who) && !foes.contains_key(who);
        fight.wants.take_if(stops);
        self.stands_against(&foes, far, now);
        now.parish.fight.foes = foes.keys().cloned().collect();
        let near = (foes.iter().filter(|(who, _)| far(who) < CALLS))
            .min_by(|a, b| far(a.0).total_cmp(&far(b.0)));
        let called = |it: &Asked| it.wants == Wants::Yield;
        let Some((who, &deed)) = near else {
            now.parish.asked.take_if(|it| called(it));
            return !foes.is_empty();
        };
        if !now.parish.asked.as_ref().is_some_and(called) {
            (self.since, self.again) = (0., 0.);
        }
        now.parish.asked = Some(Asked {
            who: who.clone(),
            deed,
            wants: Wants::Yield,
        });
        if self.lines.is_empty() && self.speaks <= 0. && self.again <= 0. {
            self.says("give yourself up", who, now);
            self.again = AGAIN;
        }
        true
    }

    /// Somebody sees him who knows what he has done. If others are after him
    /// and do not know where he is he calls them, and it begins again.
    pub(super) fn points_out(&mut self, sights: &Sights, now: &mut Now) {
        self.hunt.points -= THINKS;
        if self.hunt.points > 0. || self.hunt.yields.is_some() || lies(now) {
            return;
        }
        let him = now.view.eye.truncate();
        let knows = |who: &String| {
            let his = |it: &Deed| it.is_grave() && it.knows(who).is_some();
            (now.parish.deeds.iter())
                .position(his)
                .filter(|_| !close(who, HIM))
        };
        let near = (sights.iter())
            .filter(|(_, it)| it.knows)
            .filter_map(|(who, it)| Some((who.clone(), it.far, knows(who)?)))
            .min_by(|a, b| a.1.total_cmp(&b.1));
        let Some((who, _, d)) = near else {
            return;
        };
        let from = at(now, &who).unwrap_or(him);
        let mut hear = now.parish.who_hears(now.floor, from, SHOUT);
        hear.retain(|it| {
            let far = |known: &Known| him.distance(known.there.into()) > LOSES;
            let gone = |known: &Known| known.lost.is_some() || far(known);
            let known = now.parish.deeds[d].knows(&it.who).filter(|it| gone(it));
            let lives = !now.parish.is_dead(&it.who);
            known.is_some() && lives && !sights.contains_key(&it.who) && !close(&it.who, HIM)
        });
        if hear.is_empty() {
            return;
        }
        self.hunt.points = POINTS;
        let killed = now.parish.deeds[d].what == What::Killed;
        let case = if killed {
            "there he is"
        } else {
            "there he goes"
        };
        if let Some(line) = self.line_of(case, &who, d, now) {
            self.say(&who, None, line, SHOUT);
        }
        for it in hear {
            if let Some(known) = now.parish.deeds[d].known.get_mut(&it.who) {
                (known.there, known.lost) = (him.to_array(), None);
            }
        }
    }

    /// Whoever of them has a sword gets the place against him, and nobody else
    /// has it before he is there.
    fn stands_against(
        &self,
        foes: &BTreeMap<String, usize>,
        far: impl Fn(&String) -> f32,
        now: &mut Now,
    ) {
        let Some(bout) = &now.bout else {
            return;
        };
        let armed = |who: &&String| now.parish.swords.contains_key(*who);
        let second = now.cast.get(bout.duel.second());
        let fights = second.filter(|_| !bout.duel.at_peace());
        if fights.is_some_and(|who| foes.contains_key(who) && armed(&who)) {
            return;
        }
        let near = |a: &&String, b: &&String| far(a).total_cmp(&far(b));
        if let Some(who) = foes.keys().filter(armed).min_by(near).cloned() {
            now.parish.fight.wants = Some(who);
        }
    }

    /// He gives up when they call on him to.
    pub(super) fn yields(&mut self, now: &mut Now) {
        self.hunt.yields = Some(now.view.eye.truncate());
        if let Some(bout) = &mut now.bout {
            bout.duel.give_up();
        }
        now.parish.man.drawn = false;
    }

    /// He has given up or lies there, and as soon as one of them is beside him
    /// they have him.
    pub(super) fn closes_in(&mut self, now: &mut Now) {
        if let Some(bout) = &mut now.bout {
            bout.duel.hunt(!now.parish.fight.foes.is_empty());
        }
        if !now.parish.is_hunted() || self.led.is_some() {
            self.hunt = Hunt::default();
            return;
        }
        let him = now.view.eye.truncate();
        let news = &now.parish.fight.news;
        if (news.iter()).any(|it| it.to == HIM && it.did == Did::Killed) {
            self.hunt.dead.get_or_insert(0.);
        }
        if (news.iter()).any(|it| it.by == HIM && it.did == Did::GaveUp) {
            self.hunt.yields = Some(him);
        }
        if let Some(since) = &mut self.hunt.dead {
            *since += now.dt;
            return;
        }
        let stays = |at: &Vec2| at.distance(him) < STAYS && !now.parish.man.drawn;
        self.hunt.yields = self.hunt.yields.filter(stays);
        let lies = lies(now);
        if !lies && self.hunt.yields.is_none() {
            (self.hunt.beside, self.hunt.waits) = (0., false);
            return;
        }
        let far = |who: &String| at(now, who).map_or(f32::MAX, |at| at.distance(him));
        let near = (now.cast.iter().skip(1))
            .filter(|who| is_after(who, now) && can_strike(who, true, now))
            .filter(|who| far(who) < REACHES)
            .min_by(|a, b| far(a).total_cmp(&far(b)))
            .cloned();
        self.hunt.beside = if near.is_some() {
            self.hunt.beside + now.dt
        } else {
            0.
        };
        if self.hunt.waits || self.hunt.beside > if lies { LIES } else { TAKEN } {
            self.takes(near, now);
        }
    }

    /// They have him. What comes of it is by the worst of all that they know.
    fn takes(&mut self, who: Option<String>, now: &mut Now) {
        self.lines.clear();
        self.speaks = 0.;
        if let Some(who) = who {
            self.says("hold him", &who, now);
        }
        let Some(deed) = now.parish.deeds.iter().position(Deed::is_grave) else {
            return;
        };
        let asked = Asked {
            who: Self::serves(now, None),
            deed,
            wants: Wants::Come,
        };
        self.arrest(&asked, false, now);
        now.parish.asked = None;
        now.parish.fight.foes.clear();
        now.parish.fight.wants = None;
    }

    /// Nobody carries him home any more. They find him where he lies.
    pub fn finds_him(&mut self) {
        self.hunt.waits = true;
    }

    /// He lay there when the village was saved, and they have found him since.
    pub fn has_him(&mut self, lay: Option<Vec2>) {
        (self.hunt.yields, self.hunt.waits) = (lay, true);
    }

    /// They have killed him.
    pub fn is_slain(&self) -> bool {
        self.hunt.dead.is_some()
    }

    /// How dark it is before his eyes then.
    pub fn dark(&self) -> f32 {
        let since = self.hunt.dead.unwrap_or(0.);
        ((since - SEES) / DIMS).clamp(0., 1.)
    }
}
