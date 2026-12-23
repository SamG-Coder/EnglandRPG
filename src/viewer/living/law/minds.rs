//! What people do about it. All of it follows from what each of them knows:
//! whoever hears a cry comes, whoever was robbed goes where he would look for
//! the thief, and the constable comes when somebody has complained to him.
//! Nobody knows where the player is without having seen him.
use super::*;
use crate::parish::{Errand, HURRY, How, Known, Witness};
use std::cmp::Reverse;

/// Metres at which somebody stops before the one with whom he talks, and at
/// which those stand who have an eye on a blade, each one a little farther
/// than the one before him. C
const TALKS: f32 = 1.5;
const STANDS: f32 = 3.2;
const NEXT: f32 = 0.4;
/// How fast somebody runs to a cry, and goes to ask, in metres in a second. C
const RUNS: f32 = 3.;
const GOES: f32 = 1.8;
/// He asks from this near. Whoever is farther away than this has left him.
const ASKS: f32 = 2.5;
const LEFT: f32 = 6.;
/// Seconds until he asks again after somebody has left him, and after which he
/// asks once more when he gets no answer.
const AGAIN: f32 = 5.;
const WAITS: f32 = 18.;
/// He sees from this near that nobody is where he looked for him.
const ARRIVED: f32 = 2.7;
/// Seconds of the village for which he looks about there, and after which he
/// looks for him once more. C
const LOOKS: f64 = 120.;
const LATER: f64 = 3. * 3600.;
/// A blade that is out for so many seconds of the village is a matter for the
/// constable, or one that he has seen before within so many. C
const PATIENCE: f64 = 300.;
const FORGETS: f64 = 21. * DAY;
/// What he did can be seen for so many seconds of the village, and so near
/// the owner knows his own thing in the hand of another. C
pub(super) const FRESH: f64 = 15.;
const KNOWN: f32 = 12.;
/// The owner sees from this near that his thing is gone, or that it lies there.
const MISSES: f32 = 3.;
const FETCHES: f32 = 5.;
/// They hear each other when they stand so near together.
const TOGETHER: f32 = 2.5;
/// Those who stand round him speak from this near, and so many seconds apart.
const WARNS: f32 = 12.;
const PAUSE: f32 = 9.;

/// Who sees him now, and how well.
type Sights = BTreeMap<String, Witness>;

/// The middle of the yard of his house, where somebody looks for him who does
/// not find him.
fn home() -> Vec2 {
    let all = Rounds::all();
    let house = neighbour(HIM).map(|it| format!("{}-yard", it.house));
    let place = house.and_then(|id| all.place(&id));
    place.map_or(Vec2::ZERO, |place| all.places[place].at)
}

fn at(now: &Now, who: &str) -> Option<Vec2> {
    now.parish.folk.get(who).map(|it| it.at.into())
}

/// He is about and could go somewhere.
pub(super) fn up(now: &Now, who: &str) -> bool {
    now.parish.awake(who) && !now.parish.is_dead(who)
}

/// The owner has got no answer and wants the constable to see to it. Whoever
/// has no body of his own cannot ask the player and goes there at once.
fn complains(now: &Now, deed: &Deed, owner: &str) -> bool {
    let asks = now.cast.iter().any(|it| it == owner);
    deed.knows(owner).is_some() && (deed.refused.contains(owner) || !asks)
}

/// It is over, but somebody who has only heard the cry cannot know that.
fn is_late(deed: &Deed, now: Moment) -> bool {
    let comes = |it: &Known| it.how == How::Heard && it.lost.is_none_or(|t| now.since(t) < LOOKS);
    now.since(deed.when) < LATER && deed.known.values().any(comes)
}

impl Law {
    /// Who keeps the peace here: the constable. Until he has a body of his own
    /// another neighbour comes in his place, but nobody in his own matter.
    pub(super) fn serves(now: &Now, wronged: Option<&str>) -> String {
        let own = constable();
        let mut others = now.cast.iter().skip(1).map(String::as_str);
        if others.clone().any(|who| who == own) {
            return own.into();
        }
        let other = others.rfind(|who| Some(*who) != wronged && !close(who, HIM));
        other.unwrap_or(own).into()
    }

    /// Everybody sees, tells, goes and asks.
    pub(super) fn think(&mut self, now: &mut Now) {
        let (time, deeds) = (now.parish.now, now.parish.deeds.len());
        let lives = |d: &usize| {
            let deed = &now.parish.deeds[*d];
            deed.is_open() || is_late(deed, time)
        };
        let mut open: Vec<usize> = (0..deeds).filter(lives).collect();
        if !self.busy && !open.is_empty() {
            // Whoever stood before him when he saved the game asks again.
            (self.busy, self.since) = (true, WAITS + 1.);
        }
        let (him, flame) = (now.view.eye.truncate(), flame(now.parish));
        // Only those whom he could see himself.
        let sights: Sights = (now.cast.iter().skip(1))
            .filter(|who| up(now, who))
            .filter_map(|who| {
                let seen = now.parish.sees(who, now.floor, him, flame)?;
                Some((who.clone(), seen))
            })
            .collect();
        for &d in &open {
            self.look(d, &sights, now);
        }
        for d in 0..deeds {
            if now.parish.deeds[d].is_talked_about(time) {
                self.talk(d, now);
            }
        }
        if open.is_empty() {
            // Those who were on their way go back to their day.
            if self.busy {
                now.parish.errands.clear();
                (now.parish.asked, self.busy) = (None, false);
            }
            return;
        }
        self.warn(&open, &sights, now);
        // The gravest first, and of two alike the older one.
        open.sort_by_key(|d| Reverse(now.parish.deeds[*d].what));
        let mut errands = BTreeMap::new();
        for &d in &open {
            for (who, errand) in self.errands(d, &sights, now) {
                errands.entry(who).or_insert(errand);
            }
        }
        now.parish.errands = errands;
        self.ask(&open, &sights, now);
    }

    /// Who sees something of it now.
    fn look(&mut self, d: usize, sights: &Sights, now: &mut Now) {
        let him = now.view.eye.truncate();
        let time = now.parish.now;
        let deed = &now.parish.deeds[d];
        if !deed.is_open() {
            return;
        }
        let (what, owner) = (deed.what, deed.to.clone());
        if what == What::Took && now.parish.loot(d).is_none() && now.parish.is_back(d) {
            // He has put it back himself.
            let deed = &mut now.parish.deeds[d];
            (deed.over, deed.settled) = (Some(time), Some(time));
            return;
        }
        let shown = match what {
            What::Drew => deed.over.is_none(),
            _ => time.since(deed.when) < FRESH,
        };
        let loot = now.parish.loot(d);
        let shows = matches!(loot, Some(At::Hand | At::Sword | At::Worn(_)));
        for (who, seen) in sights {
            let finds = shows && owner.as_ref() == Some(who) && seen.knows && seen.far < KNOWN;
            let new = shown
                && now
                    .parish
                    .witness(d, who, now.floor, him, flame(now.parish))
                || finds && now.parish.finds(d, him);
            if new {
                self.reacts(d, who, seen, now);
            }
            let known = now.parish.deeds[d].known.get_mut(who);
            if let Some(known) = known.filter(|it| it.who && seen.knows) {
                (known.there, known.lost) = (him.to_array(), None);
            }
        }
        let Some(owner) = owner.filter(|it| what == What::Took && up(now, it)) else {
            return;
        };
        let Some(at) = at(now, &owner) else {
            return;
        };
        // He comes to where it was.
        let place = Vec3::from(now.parish.deeds[d].at);
        if at.distance(place.truncate()) < MISSES && now.parish.sees_place(&owner, now.floor, place)
        {
            now.parish.misses(d);
        }
        // He says so once, when the player can hear it.
        let misses = |it: &Known| it.how == How::Missed;
        if now.parish.deeds[d].known.get(&owner).is_some_and(misses)
            && !self.cried.contains(&d)
            && now.parish.hears(now.floor, him, at, TALK)
        {
            self.cried.insert(d);
            let line = words::gone(&now.parish.deeds[d], now.kinds);
            self.say(&owner, None, line, TALK);
        }
        // It lies before him.
        let lies = now.parish.stray(d).filter(|_| loot.is_none());
        let before = |to: &Vec3| {
            to.truncate().distance(at) < FETCHES && now.parish.sees_place(&owner, now.floor, *to)
        };
        if lies.filter(before).is_some() && now.parish.recover(d) {
            now.parish.deeds[d].settled = Some(time);
            let asked = Asked {
                who: owner,
                deed: d,
                wants: Wants::Back,
            };
            let line = words::replies(&asked, &now.parish.deeds[d], true);
            if let Some(line) = line.filter(|_| now.parish.deeds[d].knows(&asked.who).is_some()) {
                self.say(&asked.who, None, line, TALK);
            }
        }
    }

    /// What somebody does who has just seen it.
    fn reacts(&mut self, d: usize, who: &str, seen: &Witness, now: &mut Now) {
        let deed = &now.parish.deeds[d];
        if deed.what.is_loud() {
            // From far away he sees a man with something in his hand.
            if seen.knows && self.cried.insert(d) {
                self.say(who, None, words::cries(deed, who), SHOUT);
                now.parish.cry(d, who, now.floor);
            }
        } else if deed.to.as_deref() != Some(who) && !close(who, HIM) {
            self.say(who, None, words::not_yours(deed, now.kinds), SHOUT);
        }
    }

    /// Whoever knows of it tells others, and the owner complains when he has
    /// not got back what is his.
    fn talk(&mut self, d: usize, now: &mut Now) {
        let deed = &now.parish.deeds[d];
        let (open, owner) = (deed.is_open(), deed.to.clone());
        let known: Vec<String> = deed.known.keys().cloned().collect();
        for who in known {
            let told = now.parish.tell(d, &who, now.floor);
            if !open {
                // Whoever was on his way need not come any more.
                let comes = told.iter().find(|it| now.parish.errands.contains_key(*it));
                let deed = &now.parish.deeds[d];
                if let Some(to) = comes.filter(|_| deed.what.is_loud()) {
                    self.say(&who, Some(to), words::over(deed), TALK);
                }
            } else if let Some(owner) = owner.as_ref().filter(|owner| told.contains(owner)) {
                let line = words::tells(&now.parish.deeds[d], now.kinds);
                self.say(&who, Some(owner), line, TALK);
            }
        }
        let deed = &now.parish.deeds[d];
        if let Some(owner) = owner.filter(|owner| open && complains(now, deed, owner))
            && deed.what == What::Took
            && deed.complained.is_none()
        {
            let constable = Self::serves(now, Some(&owner));
            let ends = at(now, &owner).zip(at(now, &constable));
            let near = ends.is_some_and(|(a, b)| a.distance(b) < TOGETHER);
            if near && deed.knows(&constable).is_some() && up(now, &constable) {
                let line = words::complains(deed, now.kinds);
                now.parish.deeds[d].complained = Some(now.parish.now);
                self.say(&owner, Some(&constable), line, TALK);
            }
        }
    }

    /// While a blade is out those who stand by tell him to put it away.
    fn warn(&mut self, open: &[usize], sights: &Sights, now: &Now) {
        let out = |d: &usize| {
            let deed = &now.parish.deeds[*d];
            deed.what == What::Drew && deed.over.is_none()
        };
        let near = (sights.iter())
            .filter(|(who, it)| it.far < WARNS && !close(who, HIM) && up(now, who))
            .min_by(|a, b| a.1.far.total_cmp(&b.1.far));
        let quiet = self.lines.is_empty() && self.speaks <= 0. && now.parish.asked.is_none();
        if let Some((who, _)) = near.filter(|_| quiet && self.pause <= 0. && !now.fights())
            && open.iter().any(out)
        {
            self.say(who, None, words::warns(self.warned), TALK);
            (self.warned, self.pause) = (self.warned + 1, PAUSE);
        }
    }

    /// Whether he has shown a blade before, or for so long, that the constable
    /// takes it.
    pub(super) fn forfeit(&self, d: usize, now: &Now) -> bool {
        let deeds = &now.parish.deeds;
        let constable = Self::serves(now, deeds[d].to.as_deref());
        let before = |it: &Deed| {
            let late = deeds[d].when.since(it.when) < FORGETS;
            late && it.what == What::Drew && it.knows(&constable).is_some()
        };
        let until = deeds[d].over.unwrap_or(now.parish.now);
        deeds[d].what != What::Drew
            || until.since(deeds[d].when) > PATIENCE
            || deeds[..d].iter().any(before)
    }

    /// Who wants what from him because of it.
    fn claim(&self, d: usize, now: &Now) -> Option<(String, Wants)> {
        let deed = &now.parish.deeds[d];
        let constable = Self::serves(now, deed.to.as_deref());
        let no = deed.refused.contains(&constable);
        if deed.what != What::Took {
            let armed = now.parish.man.sword.is_some() && !no;
            let wants = if armed { Wants::Sword } else { Wants::Come };
            let knows = deed.knows(&constable).is_some() && self.forfeit(d, now);
            return knows.then_some((constable, wants));
        }
        let owner = deed.to.as_ref()?;
        let kind = deed.with.as_ref().and_then(|id| now.kinds.get(id))?;
        let back = match now.parish.loot(d) {
            Some(_) => Wants::Back,
            None => Wants::Pay(kind.price[1].max(1)),
        };
        if deed.knows(owner).is_some() && !complains(now, deed, owner) {
            return Some((owner.clone(), back));
        }
        deed.complained?;
        Some((constable, if no { Wants::Come } else { back }))
    }

    /// Where somebody looks for him: where he last saw him, then at his house.
    /// After that he gives up until he sees him, or tries again some hours
    /// later.
    fn seek(d: usize, who: &str, sights: &Sights, now: &mut Now) -> Option<Vec2> {
        let (time, at, home) = (now.parish.now, at(now, who)?, home());
        let deed = &mut now.parish.deeds[d];
        let sees = deed.is_open() && sights.contains_key(who);
        let known = deed.known.get_mut(who)?;
        if let Some(since) = known.lost {
            if time.since(since) < LOOKS {
                return Some(known.there.into());
            }
            if !known.who || time.since(since) < LATER {
                return None;
            }
            (known.lost, known.there) = (None, home.to_array());
        }
        if !sees && at.distance(known.there.into()) < ARRIVED {
            if !known.who || known.there == home.to_array() {
                known.lost = Some(time);
            } else {
                known.there = home.to_array();
            }
        }
        Some(known.there.into())
    }

    /// Who goes where because of it.
    fn errands(&self, d: usize, sights: &Sights, now: &mut Now) -> Vec<(String, Errand)> {
        let deed = now.parish.deeds[d].clone();
        let open = deed.is_open();
        let constable = Self::serves(now, deed.to.as_deref());
        let go = |to: Vec2, near: f32, pace: f32| Errand {
            to: to.to_array(),
            near,
            pace,
        };
        // Whoever is nearest to somebody goes and tells him.
        let messenger = |to: &str, now: &Now| {
            let there = at(now, to).filter(|_| up(now, to))?;
            let far = |who: &String| at(now, who).map_or(f32::MAX, |at| at.distance(there));
            let knows = |who: &&String| {
                deed.knows(who).is_some() && !close(who, HIM) && *who != to && up(now, who)
            };
            let who = (deed.known.keys().filter(knows)).min_by(|a, b| far(a).total_cmp(&far(b)))?;
            Some((who.clone(), go(there, TALKS, HURRY)))
        };
        let mut all = vec![];
        let claim = self.claim(d, now).filter(|(who, _)| open && up(now, who));
        if let Some((who, _)) = &claim
            && let Some(to) = Self::seek(d, who, sights, now)
        {
            all.push((who.clone(), go(to, TALKS, GOES)));
        }
        if deed.what == What::Took {
            let owner = deed.to.as_deref().unwrap_or_default();
            if !open {
                return all;
            }
            if deed.knows(owner).is_none() {
                all.extend(messenger(owner, now));
            } else if complains(now, &deed, owner)
                && deed.complained.is_none()
                && up(now, owner)
                && let Some(to) = at(now, &constable).filter(|_| up(now, &constable))
            {
                all.push((owner.into(), go(to, TALKS, HURRY)));
            }
            return all;
        }
        if open && !deed.known.contains_key(&constable) {
            all.extend(messenger(&constable, now));
        }
        // All who have heard it come and stand by. Whoever has only heard the
        // cry comes even if it is over by then.
        let comes = |(who, known): &(&String, &Known)| {
            let has_to = neighbour(who).is_some_and(|it| it.has_to_come());
            has_to && (open || known.how == How::Heard) && !close(who, HIM) && up(now, who)
        };
        let come: Vec<String> = (deed.known.iter().filter(comes))
            .map(|(who, _)| who.clone())
            .collect();
        for who in come {
            if let Some(to) = Self::seek(d, &who, sights, now) {
                let row = now.cast.iter().skip(1).position(|it| *it == who);
                let near = match row.filter(|_| sights.contains_key(&who)) {
                    Some(row) => STANDS + NEXT * row as f32,
                    None => TALKS,
                };
                all.push((who, go(to, near, RUNS)));
            }
        }
        all
    }

    /// Whoever wants something from him and stands before him asks for it. One
    /// question at a time.
    fn ask(&mut self, open: &[usize], sights: &Sights, now: &mut Now) {
        if now.fights() || now.passage.is_some() {
            return;
        }
        let him = now.view.eye.truncate();
        let quiet = self.lines.is_empty() && self.speaks <= 0. && self.again <= 0.;
        if let Some(asked) = now.parish.asked.clone() {
            let far = at(now, &asked.who).map_or(f32::MAX, |at| at.distance(him));
            let same = (asked.who.clone(), asked.wants);
            if !now.parish.deeds[asked.deed].is_open() || self.claim(asked.deed, now) != Some(same)
            {
                now.parish.asked = None;
            } else if far > LEFT {
                self.leaves(asked, now);
            } else if quiet && self.since > WAITS {
                self.puts(asked, now);
            }
            return;
        }
        if !quiet {
            return;
        }
        let near = |who: &String| sights.get(who).is_some_and(|it| it.far < ASKS);
        let mut all = open.iter().filter(|d| now.parish.deeds[**d].is_open());
        let asks = all.find_map(|&deed| {
            let (who, wants) = self.claim(deed, now).filter(|(who, _)| near(who))?;
            Some(Asked { who, deed, wants })
        });
        if let Some(asked) = asks {
            self.puts(asked, now);
        }
    }

    /// He asks him.
    fn puts(&mut self, asked: Asked, now: &mut Now) {
        let deed = &now.parish.deeds[asked.deed];
        let serves = deed.to.as_ref() != Some(&asked.who);
        let line = words::asks(&asked, deed, now.kinds);
        self.say_as(
            words::speaker(&asked.who, serves),
            &asked.who,
            None,
            line,
            TALK,
        );
        (now.parish.asked, self.since) = (Some(asked), 0.);
    }

    /// He walks away while somebody waits for his answer. The owner takes that
    /// for a no. The constable comes after him.
    fn leaves(&mut self, asked: Asked, now: &mut Now) {
        (now.parish.asked, self.again) = (None, AGAIN);
        let deed = &mut now.parish.deeds[asked.deed];
        if deed.to.as_ref() == Some(&asked.who) {
            deed.refused.insert(asked.who.clone());
            if let Some(line) = words::replies(&asked, deed, false) {
                self.say(&asked.who, None, line, SHOUT);
            }
        }
    }
}
