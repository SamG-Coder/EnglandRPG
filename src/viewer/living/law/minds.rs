//! What people do about it. All of it follows from what each of them knows:
//! whoever hears a cry comes, whoever was robbed goes where he would look for
//! the thief, and the constable comes when somebody has complained to him.
//! Nobody knows where the player is without having seen him.
use super::*;
use crate::parish::{
    DAY, Errand, GUARDS, HURRY, How, Known, LORD, Lock, Post, Sort, Witness, has_to_come,
};
use hunt::is_after;
use std::cmp::Reverse;
use watch::{HAILS, SILENT};

/// Metres at which somebody stops before the one with whom he talks, and at
/// which those stand who have an eye on a blade, each one a little farther
/// than the one before him. C
pub(super) const TALKS: f32 = 1.5;
pub(super) const STANDS: f32 = 3.2;
pub(super) const NEXT: f32 = 0.4;
/// How fast somebody runs to a cry, and goes to ask, in metres in a second. C
pub(super) const RUNS: f32 = 3.;
pub(super) const GOES: f32 = 1.8;
/// He asks from this near. Whoever is farther away than this has left him.
const ASKS: f32 = 2.5;
const LEFT: f32 = 6.;
/// Seconds until he asks again after somebody has left him, and after which he
/// asks once more when he gets no answer. After so many times none is one too.
/// C
const AGAIN: f32 = 5.;
const WAITS: f32 = 18.;
const TIMES: usize = 3;
/// He sees from this near that nobody is where he looked for him.
pub(super) const ARRIVED: f32 = 2.7;
/// Seconds of the village for which he looks about there, or stands by a dead
/// man, and after which he looks for him once more. C
pub(super) const LOOKS: f64 = 120.;
const STANDS_BY: f64 = 900.;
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
/// Somebody who goes on his way hears from this near that he is called. C
const CALLS: f32 = 8.;
/// Those who stand round him speak from this near, and so many seconds apart.
const WARNS: f32 = 12.;
const PAUSE: f32 = 9.;

/// Somebody goes to another one and tells him something. Whoever is called
/// turns back and comes, or nobody would ever catch up with one who walks.
pub(super) fn brings(now: &Now, who: &str, to: &str, pace: f32) -> Vec<(String, Errand)> {
    let Some((from, there)) = at(now, who).zip(at(now, to)) else {
        return vec![];
    };
    let mut both = vec![(who.into(), go(there, TALKS, pace))];
    if from.distance(there) < CALLS {
        both.push((to.into(), go(from, TALKS, GOES)));
    }
    both
}

/// Who sees him now, and how well.
pub(super) type Sights = BTreeMap<String, Witness>;

/// The middle of the yard of his house, where somebody looks for him who does
/// not find him, and what he looks at there.
pub(super) fn yard() -> [Vec2; 2] {
    let all = Rounds::all();
    let house = PEOPLE.get(HIM).and_then(|it| it.house.as_ref());
    let place = house.and_then(|house| all.place(&format!("{house}-yard")));
    place.map_or([Vec2::ZERO, Vec2::X], |place| {
        let [at, front] = all.places[place].spot(0);
        [at, at + front]
    })
}

/// The table in his house. Whoever wants him for a killing goes in there too.
pub(super) fn table() -> Vec2 {
    let all = Rounds::all();
    let house = PEOPLE.get(HIM).and_then(|it| it.house.as_ref());
    let place = house.and_then(|house| all.place(&format!("{house}-table")));
    place.map_or(yard()[0], |place| all.places[place].spot(0)[0])
}

pub(super) fn at(now: &Now, who: &str) -> Option<Vec2> {
    now.parish.folk.get(who).map(|it| it.at.into())
}

/// Somebody goes there.
pub(super) fn go(to: Vec2, near: f32, pace: f32) -> Errand {
    Errand {
        to: to.to_array(),
        near,
        pace,
        post: None,
    }
}

/// He is about and could go somewhere.
pub(super) fn up(now: &Now, who: &str) -> bool {
    now.parish.awake(who) && !now.parish.is_dead(who)
}

/// One of the lord's men at the barn.
pub(super) fn is_guard(who: &str) -> bool {
    GUARDS.contains(&who)
}

/// He has got a no from him. The lord's men know that of each other.
fn refused(deed: &Deed, who: &str) -> bool {
    let no = |who: &str| deed.refused.contains(who);
    no(who) || is_guard(who) && GUARDS.into_iter().any(no)
}

/// The owner has got no answer and wants the constable to see to it. Whoever
/// has no body of his own cannot ask the player and goes there at once.
fn complains(now: &Now, deed: &Deed, owner: &str) -> bool {
    let asks = now.cast.iter().any(|it| it == owner);
    deed.knows(owner).is_some() && (refused(deed, owner) || !asks)
}

/// It is over, but somebody who has only heard the cry cannot know that.
fn is_late(deed: &Deed, now: Moment) -> bool {
    let comes = |it: &Known| it.how == How::Heard && it.lost.is_none_or(|t| now.since(t) < LOOKS);
    now.since(deed.when) < LATER && deed.known.values().any(comes)
}

impl Law {
    /// Who keeps the peace here: the constable. Until he has a body of his own,
    /// and after his death, another neighbour comes in his place, but nobody in
    /// his own matter.
    pub(in crate::viewer::living) fn serves(now: &Now, wronged: Option<&str>) -> String {
        if town::has_officers(now) {
            return Self::serjeant(now, None);
        }
        let own = constable();
        let lives = |who: &&str| !now.parish.is_dead(who);
        let mut others = (now.cast.iter().skip(1).map(String::as_str)).filter(lives);
        if others.clone().any(|who| who == own) {
            return own.into();
        }
        let serves = |who: &&str| Some(*who) != wronged && !close(who, HIM) && !is_guard(who);
        let other = others.rfind(serves);
        other.unwrap_or(own).into()
    }

    /// Who sees to it: one of those who keep watch there, and everywhere else
    /// the constable.
    pub(super) fn officer(now: &Now, d: usize) -> Option<String> {
        if town::has_officers(now) {
            return Some(Self::serjeant(now, Some(d)));
        }
        let deed = &now.parish.deeds[d];
        let keeper = watch::post(deed).and_then(|post| Self::keeper_of(now, post, d));
        let only = deed.what.is_stay() || deed.to.as_deref() == Some(LORD);
        keeper.or_else(|| (!only).then(|| Self::serves(now, deed.to.as_deref())))
    }

    /// Who wants it back: its owner, or one of those who look after it for the
    /// lord.
    fn owner(now: &Now, d: usize) -> Option<String> {
        let to = now.parish.deeds[d].to.clone()?;
        if to != LORD {
            return Some(to);
        }
        let any = || watch::keepers(now, Post::Barn).next().cloned();
        Self::keeper_of(now, Post::Barn, d).or_else(any)
    }

    /// All who would miss it.
    fn owners(now: &Now, deed: &Deed) -> Vec<String> {
        match deed.to.as_deref() {
            Some(LORD) => watch::keepers(now, Post::Barn).cloned().collect(),
            to => to.map(Into::into).into_iter().collect(),
        }
    }

    /// Everybody sees, tells, goes and asks.
    pub(super) fn think(&mut self, now: &mut Now) {
        let (time, deeds) = (now.parish.now, now.parish.deeds.len());
        self.away = Lock::is_away(now.parish.place, now.view.eye.truncate());
        let lives = |d: &usize| {
            let deed = &now.parish.deeds[*d];
            deed.is_open() || is_late(deed, time)
        };
        let mut open: Vec<usize> = (0..deeds).filter(lives).collect();
        if !self.busy && !open.is_empty() {
            // Whoever stood before him when he saved the game asks again.
            (self.busy, self.since) = (true, WAITS + 1.);
        }
        let him = now.view.eye.truncate();
        let flame = now.parish.firelight(him);
        // Only those whom he could see himself.
        let mut sights: Sights = (now.cast.iter().skip(1))
            .filter(|who| up(now, who))
            .filter_map(|who| {
                let seen = now.parish.sees(who, now.floor, him, flame)?;
                Some((who.clone(), seen))
            })
            .collect();
        hunt::keep(&mut sights, now);
        self.steps(&sights, now);
        self.remembers(&sights, now);
        for &d in &open {
            self.look(d, &sights, flame, now);
            self.finds(d, now);
            if !self.city {
                self.misses(d, now);
            }
        }
        now.parish.suspect();
        for d in 0..deeds {
            if now.parish.deeds[d].is_talked_about(time) {
                self.talk(d, now);
            }
        }
        self.points_out(&sights, now);
        if self.city {
            self.city_breaks_up(&sights, now);
        }
        let hunted = self.hunts(&sights, now);
        if !hunted {
            self.greets(&sights, now);
        }
        if open.is_empty() {
            // Those who were on their way go back to their day.
            if self.busy {
                now.parish.errands.clear();
                (now.parish.asked, self.busy) = (None, false);
            }
            return;
        }
        if !hunted {
            self.warn(&open, &sights, now);
        }
        // The gravest first, and of two alike the older one.
        open.sort_by_key(|d| Reverse(now.parish.deeds[*d].what));
        let mut errands = BTreeMap::new();
        for &d in &open {
            for (who, errand) in self.errands(d, &sights, now) {
                errands.entry(who).or_insert(errand);
            }
        }
        if self.city {
            self.city_flees(&sights, &mut errands, now);
        }
        if self.away {
            // They stand and look after him.
            for (who, errand) in &mut errands {
                let far = at(now, who).map_or(0., |at| at.distance(errand.to.into()));
                if sights.contains_key(who) && him.distance(errand.to.into()) < TALKS {
                    errand.near = errand.near.max(far);
                }
            }
        }
        now.parish.errands = errands;
        if !hunted {
            self.ask(&open, &sights, now);
            self.orders(&open, &sights, now);
            self.shuns(&sights, now);
        }
    }

    /// Who sees something of it now.
    fn look(&mut self, d: usize, sights: &Sights, flame: f32, now: &mut Now) {
        let him = now.view.eye.truncate();
        let time = now.parish.now;
        let deed = &now.parish.deeds[d];
        if !deed.is_open() {
            return;
        }
        let what = deed.what;
        if what == What::Took && now.parish.loot(d).is_none() && now.parish.is_back(d) {
            // He has put it back himself.
            let deed = &mut now.parish.deeds[d];
            (deed.over, deed.settled) = (Some(time), Some(time));
            return;
        }
        let shown = match what {
            What::Roamed | What::Trespassed | What::Drew => deed.over.is_none(),
            _ => time.since(deed.when) < FRESH || hunt::is_red_handed(deed, now),
        };
        // Only the watch minds where he is, and then it is enough for them that
        // somebody is there.
        let post = watch::post(deed).filter(|_| what.is_stay());
        let owners = Self::owners(now, deed);
        let loot = now.parish.loot(d);
        let shows = matches!(loot, Some(At::Hand | At::Sword | At::Rope | At::Worn(_)));
        let asks = Self::doubts(d, now).filter(|_| what == What::Killed);
        let asks = |who: &str| asks.as_ref().is_some_and(|(by, _)| by == who);
        for (who, seen) in sights {
            if post.is_some() && now.parish.keeps(who) != post {
                continue;
            }
            let finds = shows && owners.contains(who) && seen.knows && seen.far < KNOWN;
            let new = shown && now.parish.witness(d, who, now.floor, him, flame)
                || finds && now.parish.finds(d, who, him);
            if new {
                self.reacts(d, who, seen, now);
            }
            let known = now.parish.deeds[d].known.get_mut(who);
            let follows = |it: &Known| it.is_sure() || asks(who);
            let same = |it: &&mut Known| follows(it) && seen.knows || post.is_some() && shown;
            if let Some(known) = known.filter(same) {
                known.there = him.to_array();
                // Whoever sees him leave gives up.
                known.lost = known.lost.or(Some(time)).filter(|_| self.away);
            }
        }
        for owner in owners.iter().filter(|_| what == What::Took) {
            self.looks_after(d, owner, now);
        }
    }

    /// Its owner comes to where it was, or sees it lie somewhere else.
    fn looks_after(&mut self, d: usize, owner: &str, now: &mut Now) {
        let (him, time) = (now.view.eye.truncate(), now.parish.now);
        let Some(at) = at(now, owner).filter(|_| up(now, owner)) else {
            return;
        };
        let loot = now.parish.loot(d);
        let place = Vec3::from(now.parish.deeds[d].at);
        if at.distance(place.truncate()) < MISSES && now.parish.sees_place(owner, now.floor, place)
        {
            now.parish.misses(d, owner);
        }
        // He says so once, when the player can hear it.
        let misses = |it: &Known| it.how == How::Missed;
        if now.parish.deeds[d].known.get(owner).is_some_and(misses)
            && !self.cried.contains(&d)
            && now.parish.hears(now.floor, him, at, TALK)
        {
            self.cried.insert(d);
            let line = words::gone(&now.parish.deeds[d], owner, now.kinds);
            self.say(owner, None, line, TALK);
        }
        // It lies before him.
        let lies = now.parish.stray(d).filter(|_| loot.is_none());
        let before = |to: &Vec3| {
            to.truncate().distance(at) < FETCHES && now.parish.sees_place(owner, now.floor, *to)
        };
        if lies.filter(before).is_some() && now.parish.recover(d) {
            now.parish.deeds[d].settled = Some(time);
            let asked = Asked {
                who: owner.into(),
                deed: d,
                wants: Wants::Back,
            };
            let line = words::replies(&asked, &now.parish.deeds[d], true);
            if let Some(line) = line.filter(|_| now.parish.deeds[d].knows(owner).is_some()) {
                self.say(owner, None, line, TALK);
            }
        }
    }

    /// What somebody does who has just seen it.
    fn reacts(&mut self, d: usize, who: &str, seen: &Witness, now: &mut Now) {
        let deed = &now.parish.deeds[d];
        if deed.what.is_stay() {
            return;
        }
        if deed.what == What::Drew && is_guard(who) && watch::post(deed).is_some() {
            // They are paid to see to such things themselves.
            if self.cried.insert(d) {
                self.says("blade at the barn", who, now);
                (self.warned, self.pause) = (1, PAUSE);
            }
        } else if deed.what == What::Killed {
            self.cries_murder(d, who, seen.knows, now);
        } else if deed.what.is_loud() {
            // From far away he sees a man with something in his hand.
            if seen.knows && self.cried.insert(d) {
                self.say(who, None, words::cries(deed, who), SHOUT);
                now.parish.cry(d, who, now.floor);
            }
        } else if !Self::owners(now, deed).iter().any(|it| it == who)
            && !close(who, HIM)
            && self.chidden.insert(d)
        {
            self.say(who, None, words::not_yours(deed, now.kinds), SHOUT);
        }
    }

    /// Whoever knows of it tells others, and the owner complains when he has
    /// not got back what is his.
    fn talk(&mut self, d: usize, now: &mut Now) {
        let deed = &now.parish.deeds[d];
        let (open, owner) = (deed.is_open(), Self::owner(now, d));
        let known: Vec<String> = deed.known.keys().cloned().collect();
        for who in known {
            let told = now.parish.tell(d, &who, now.floor);
            if now.parish.deeds[d].what.is_stay() {
                continue;
            }
            if !open {
                // Whoever was on his way need not come any more.
                let comes = told.iter().find(|it| now.parish.errands.contains_key(*it));
                let deed = &now.parish.deeds[d];
                if let Some(to) = comes.filter(|_| deed.what.is_loud()) {
                    self.say(&who, Some(to), words::over(deed), TALK);
                }
            } else if now.parish.deeds[d].what == What::Killed {
                if let Some(to) = told.iter().find(|to| has_to_come(to)) {
                    self.names_him(d, &who, to, now);
                    self.tells_why(d, &who, to, now);
                }
            } else if let Some(owner) = owner.as_ref().filter(|owner| told.contains(owner)) {
                let line = words::tells(&now.parish.deeds[d], owner, now.kinds);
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
                let line = words::complains(deed, &owner, now.kinds);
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
            .filter(|(who, _)| !is_after(who, now))
            .min_by(|a, b| a.1.far.total_cmp(&b.1.far));
        let quiet = self.lines.is_empty() && self.speaks <= 0. && now.parish.asked.is_none();
        if let Some((who, _)) = near.filter(|_| quiet && self.pause <= 0. && !now.fights())
            && open.iter().any(out)
        {
            if is_guard(who) {
                self.says("blade at the barn", who, now);
            } else {
                self.say(who, None, words::warns(self.warned), TALK);
            }
            (self.warned, self.pause) = (self.warned + 1, PAUSE);
        }
    }

    /// Whether he has shown a blade before, or for so long, that the constable
    /// takes it, or whoever keeps watch there.
    pub(super) fn forfeit(&self, d: usize, now: &Now) -> bool {
        let deeds = &now.parish.deeds;
        let officer = Self::officer(now, d).unwrap_or_default();
        let before = |it: &Deed| {
            let late = deeds[d].when.since(it.when) < FORGETS;
            late && it.what == What::Drew && it.knows(&officer).is_some()
        };
        let until = deeds[d].over.unwrap_or(now.parish.now);
        deeds[d].what != What::Drew
            || until.since(deeds[d].when) > PATIENCE
            || deeds[..d].iter().any(before)
    }

    /// Who wants what from him because of it. Nobody asks him for anything who
    /// knows that he has killed.
    pub(super) fn claim(&self, d: usize, now: &Now) -> Option<(String, Wants)> {
        let claim = self.wants(d, now);
        claim.filter(|(who, _)| !is_after(who, now))
    }

    fn wants(&self, d: usize, now: &Now) -> Option<(String, Wants)> {
        let deed = &now.parish.deeds[d];
        if deed.what == What::Killed {
            return Self::doubts(d, now);
        }
        if deed.what.is_stay() {
            return Self::minds(d, now);
        }
        if deed.what != What::Took && self.city {
            return self.city_wants(d, now);
        }
        if deed.what != What::Took {
            let officer = Self::officer(now, d)?;
            let armed = now.parish.man.sword.is_some() && !refused(deed, &officer);
            let wants = if armed { Wants::Sword } else { Wants::Come };
            let knows = deed.knows(&officer).is_some() && self.forfeit(d, now);
            return knows.then_some((officer, wants));
        }
        let owner = Self::owner(now, d)?;
        let kind = deed.with.as_ref().and_then(|id| now.kinds.get(id))?;
        let back = match now.parish.loot(d) {
            // A horse does not vanish.
            _ if kind.sort == Sort::Horse => Wants::Back,
            Some(_) => Wants::Back,
            None => Wants::Pay(kind.price[1].max(1)),
        };
        if deed.knows(&owner).is_some() && !complains(now, deed, &owner) {
            return Some((owner, back));
        }
        // The lord's men do not ask twice, as long as he is near the barn.
        if is_guard(&owner) && refused(deed, &owner) && Self::reaches(deed, &owner) {
            return Some((owner, Wants::Come));
        }
        deed.complained?;
        let constable = Self::serves(now, deed.to.as_deref());
        let no = deed.refused.contains(&constable);
        Some((constable, if no { Wants::Come } else { back }))
    }

    /// Where somebody looks for him: where he last saw him, then at his house,
    /// and for a killing in there too. After that he gives up until he sees
    /// him, or tries again some hours later. Whoever keeps watch does not leave
    /// it for that.
    pub(super) fn seek(d: usize, who: &str, sights: &Sights, now: &mut Now) -> Option<Vec2> {
        if town::has_officers(now) {
            return Self::city_seek(d, who, sights.contains_key(who), now);
        }
        let (time, at, home) = (now.parish.now, at(now, who)?, yard()[0]);
        let asks = Self::doubts(d, now).is_some_and(|(by, _)| by == who);
        let there = self::at(now, now.parish.deeds[d].to.as_deref().unwrap_or_default());
        let deed = &mut now.parish.deeds[d];
        let (killed, place) = (deed.what == What::Killed, deed.place());
        let gone = killed && there.is_none() && time.since(deed.when) > LATER;
        let sees = deed.is_open() && sights.contains_key(who);
        let kills = deed.what == What::Killed && sees;
        if is_guard(who) && !kills && !Self::reaches(deed, who) {
            return None;
        }
        let stays = deed.what.is_stay() || is_guard(who);
        let known = deed.known.get_mut(who)?;
        let ends = !(known.is_sure() || asks) || stays;
        let last = if killed { table() } else { home };
        if gone && !ends && !sees && known.there == place.to_array() {
            // Nobody lies there any more.
            known.there = home.to_array();
        }
        let looks = if ends && finds::stands_by(known) {
            STANDS_BY
        } else {
            LOOKS
        };
        if let Some(since) = known.lost {
            if time.since(since) < looks {
                return Some(known.there.into());
            }
            if ends || time.since(since) < LATER {
                return None;
            }
            (known.lost, known.there) = (None, home.to_array());
        }
        if !sees && at.distance(known.there.into()) < ARRIVED {
            if ends || known.there == last.to_array() {
                known.lost = Some(time);
            } else if known.there == home.to_array() {
                known.there = last.to_array();
            } else {
                known.there = home.to_array();
            }
        }
        Some(known.there.into())
    }

    /// Who goes where because of it.
    fn errands(&mut self, d: usize, sights: &Sights, now: &mut Now) -> Vec<(String, Errand)> {
        let deed = now.parish.deeds[d].clone();
        let open = deed.is_open();
        if self.city && deed.what != What::Took {
            return self.city_errands(d, sights, now);
        }
        if deed.what == What::Killed && open {
            let mut all = self.searches(d, now);
            all.extend(self.chase(d, sights, now));
            return all;
        }
        let constable = Self::serves(now, deed.to.as_deref());
        // Whoever is nearest to somebody goes and tells him.
        let messenger = |to: &str, now: &Now| {
            let there = at(now, to).filter(|_| up(now, to))?;
            let far = |who: &String| at(now, who).map_or(f32::MAX, |at| at.distance(there));
            let knows = |who: &&String| {
                deed.knows(who).is_some() && !close(who, HIM) && *who != to && up(now, who)
            };
            let who = (deed.known.keys().filter(knows)).min_by(|a, b| far(a).total_cmp(&far(b)))?;
            Some(brings(now, who, to, HURRY))
        };
        let mut all = vec![];
        let claim = self.claim(d, now).filter(|(who, _)| open && up(now, who));
        if let Some((who, _)) = &claim
            && let Some(to) = Self::seek(d, who, sights, now)
        {
            all.push((who.clone(), go(to, TALKS, GOES)));
        }
        if deed.what != What::Took {
            let first = claim.as_ref().map(|(who, _)| who.as_str());
            all.extend(self.beside(d, first, now));
        }
        if deed.what.is_stay() {
            return all;
        }
        if deed.what == What::Took {
            let Some(owner) = Self::owner(now, d).filter(|_| open) else {
                return all;
            };
            if deed.knows(&owner).is_none() {
                all.extend(messenger(&owner, now).into_iter().flatten());
            } else if complains(now, &deed, &owner)
                && deed.complained.is_none()
                && up(now, &owner)
                && Self::can_leave(now, &owner)
                && up(now, &constable)
            {
                all.extend(brings(now, &owner, &constable, HURRY));
            }
            return all;
        }
        let officer = Self::officer(now, d).unwrap_or(constable);
        if open && !deed.known.contains_key(&officer) {
            all.extend(messenger(&officer, now).into_iter().flatten());
        }
        // All who have heard it come and stand by. Whoever has only heard the
        // cry comes even if it is over by then.
        let comes = |(who, known): &(&String, &Known)| {
            let comes = open || known.how == How::Heard;
            comes && has_to_come(who) && !close(who, HIM) && up(now, who)
        };
        let come: Vec<String> = (deed.known.iter().filter(comes))
            .map(|(who, _)| who.clone())
            .collect();
        for who in come {
            if let Some(to) = Self::seek(d, &who, sights, now) {
                let row = now.cast.iter().skip(1).position(|it| *it == who);
                let near = match row.filter(|_| sights.contains_key(&who)) {
                    _ if now.parish.fight.foes.contains(&who) => hunt::CLOSES,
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
            } else if asked.wants == Wants::Word {
                if far > HAILS + LEFT {
                    self.leaves(asked, now);
                } else if quiet && self.since > SILENT {
                    self.urges(asked, now);
                }
            } else if far > LEFT {
                self.leaves(asked, now);
            } else if quiet && self.since > WAITS {
                if self.times < TIMES {
                    self.puts(asked, now);
                } else {
                    self.hears_nothing(&asked, now);
                }
            }
            return;
        }
        if !quiet {
            return;
        }
        // They call to somebody in the dark from where they are.
        let near = |(who, wants): &(String, Wants)| {
            let reach = if *wants == Wants::Word { HAILS } else { ASKS };
            sights.get(who).is_some_and(|it| it.far < reach)
        };
        let mut all = open.iter().filter(|d| now.parish.deeds[**d].is_open());
        let asks = all.find_map(|&deed| {
            let (who, wants) = self.claim(deed, now).filter(near)?;
            Some(Asked { who, deed, wants })
        });
        if let Some(asked) = asks {
            (self.watch.urged, self.times) = (false, 0);
            self.puts(asked, now);
        }
    }

    /// He only stands there and says nothing. Whoever wants to take him along
    /// does so, as if he had agreed. Everything else he has refused.
    fn hears_nothing(&mut self, asked: &Asked, now: &mut Now) {
        let comes = asked.wants == Wants::Come;
        self.answer(comes, now);
        if comes {
            self.lines.clear();
            self.say(&asked.who, None, words::ALONG.into(), TALK);
        }
    }

    /// He asks him.
    pub(super) fn puts(&mut self, asked: Asked, now: &mut Now) {
        if let Some((line, loud)) = self.question(&asked, now) {
            self.say(&asked.who, None, line, loud);
        } else {
            let deed = &now.parish.deeds[asked.deed];
            let serves = deed.to.as_ref() != Some(&asked.who);
            let name = words::speaker(&asked.who, serves);
            let costs = Self::bill(&asked.who, asked.deed, now).1;
            let line = words::asks(&asked, deed, costs, now.kinds);
            self.say_as(name, &asked.who, None, line, TALK);
        }
        (now.parish.asked, self.since) = (Some(asked), 0.);
        self.times += 1;
    }

    /// He walks away while somebody waits for his answer. The owner takes that
    /// for a no, and so does the watch. The constable comes after him.
    fn leaves(&mut self, asked: Asked, now: &mut Now) {
        (now.parish.asked, self.again) = (None, AGAIN);
        if asked.wants == Wants::Account {
            return Self::accounts(&asked, false, now);
        }
        if Self::is_doubted(&asked, now) {
            if let Some(line) = words::replies(&asked, &now.parish.deeds[asked.deed], false) {
                self.say(&asked.who, None, line, SHOUT);
            }
            return self.turn_on_him(asked.deed, now);
        }
        if self.city && matches!(asked.wants, Wants::Fine(_) | Wants::Come) {
            if asked.wants == Wants::Come {
                self.by_force(asked.deed, now);
                self.says("hold him", &asked.who, now);
            }
            now.parish.deeds[asked.deed].refused.insert(asked.who);
            return;
        }
        let deed = &mut now.parish.deeds[asked.deed];
        if asked.wants == Wants::Word {
            deed.refused.insert(asked.who.clone());
            self.says("stand still", &asked.who, now);
        } else if deed.to.as_ref() == Some(&asked.who) {
            deed.refused.insert(asked.who.clone());
            if let Some(line) = words::replies(&asked, deed, false) {
                self.say(&asked.who, None, line, SHOUT);
            }
        }
    }
}
