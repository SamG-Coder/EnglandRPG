//! What he did, who knows of it, and who comes for him (`parish::deeds`).
//! Whoever sees it says so. A blade or a wound makes people cry out, and those
//! who hear it come. Whoever was robbed asks for his own, and after a no the
//! constable does. At night the watch asks who goes there, and the lord's men
//! let nobody into the barn. The player answers with X, or says no with N.
//! Whoever has killed somebody is asked nothing any more (`hunt`). If nobody
//! saw it they find the dead man (`finds`) and think of who it could have been
//! (`suspects`). No sign on the screen tells him what others know. He sees and
//! hears it from them. York and Castle Urquhart have officers and laws of
//! their own (`town`).
use super::*;
use crate::{
    footing::EYE,
    parish::{
        Asked, At, CALL, Court, Deed, Did, HIM, Led, Moment, News, PEOPLE, Place, Rounds, SHOUT,
        Sentence, TALK, Wants, What, close, constable,
        money::{Purse, written},
        words::Words,
    },
    people::Walk,
};
use glam::Vec2;
use legend::kept;
use std::{
    collections::{BTreeMap, BTreeSet, VecDeque},
    sync::Arc,
};

mod cell;
mod finds;
mod hunt;
mod led;
mod minds;
mod suspects;
mod town;
mod watch;
pub(super) mod words;

/// Seconds between two looks of those who could have seen something.
const THINKS: f32 = 0.4;
/// Seconds after which a drawn blade is more than a hand on the hilt. C
const SHOWN: f32 = 1.2;
/// Seconds until somebody has understood what he sees and says something. C
const NOTICES: f32 = 0.6;
/// The breath after a line.
const BREATH: f32 = 0.3;
/// So many seconds after a question the key that he pressed was meant for it.
const READS: f32 = 0.7;
/// Where people live, metres from the nearest house, and how much of it is
/// his own. C
const LIVES: f32 = 40.;
const OWN: f32 = 9.;
/// Other places where the village meets.
const MEETS: [&str; 4] = ["common-oven", "church", "churchyard", "green"];
/// Seconds of the village until somebody has come who answers for him. C
const VOUCHED: f64 = 4. * 3600.;
/// Whoever is kept for longer than this sleeps meanwhile.
const LONG: f64 = 7. * 3600.;
/// One deed of a kind against somebody within so many seconds of the village
/// is the same one.
const SAME: f64 = 3600.;
/// How loud it is to take something, in decibels a metre away. Whoever hears it
/// looks round for so many seconds of the village. C
const RUSTLE: f32 = 47.;
const ROUND: f64 = 60.;
/// How near he has to be to the constable to ask him something, in metres, and
/// how high above the ground he looks at him.
const ASKING: f32 = 2.2;
const CHEST: f32 = 1.3;
/// The offers: his answer, and that he asks for his sword.
const ANSWER: usize = 0;
const SWORD: usize = 1;

/// Something that is still to be said.
struct Said {
    who: String,
    /// To whom, if not to the player.
    to: Option<String>,
    line: String,
    loud: f32,
}

/// They take him along. Until when they keep him stands in the parish.
#[derive(Clone, Copy)]
enum Kept {
    /// Seconds until it goes dark.
    Soon(f32),
    /// He is where they let him go, and it gets light again.
    Back,
}

#[derive(Default)]
pub(super) struct Law {
    /// Seconds until everybody looks again, how many deeds there were then,
    /// and whether anybody had something to do because of one.
    rest: f32,
    deeds: usize,
    busy: bool,
    /// He is on the road that leads away, where nobody runs after him.
    away: bool,
    /// Seconds for which his blade has been out.
    out: f32,
    /// The deeds about which somebody has cried out, or has said that his
    /// thing is gone.
    cried: BTreeSet<usize>,
    /// Those of which one of the others has told him to put it back. In a
    /// market all of them would say so.
    chidden: BTreeSet<usize>,
    /// How often he was told to put it away, and seconds until the next time.
    warned: usize,
    pause: f32,
    /// Seconds since somebody asked him, how often he has done so by now, and
    /// seconds until somebody asks again.
    since: f32,
    times: usize,
    again: f32,
    lines: VecDeque<Said>,
    /// Seconds until the last line is over.
    speaks: f32,
    led: Option<Kept>,
    escort: led::Escort,
    hunt: hunt::Hunt,
    search: finds::Search,
    suspects: suspects::Suspects,
    watch: watch::Watch,
    town: town::Town,
    /// Officers keep the peace here, and nobody knows his name.
    city: bool,
    place: Place,
    book: Words,
}

/// People live here, and it is not his own house.
fn is_village(at: Vec2, now: &Now) -> bool {
    if town::has_officers(now) {
        town::is_city(at, now)
    } else {
        is_lane(at)
    }
}

fn is_lane(at: Vec2) -> bool {
    let all = &Rounds::all().places;
    let own = PEOPLE.get(HIM).and_then(|it| it.house.as_deref());
    let his = |house: &Option<String>| house.is_some() && house.as_deref() == own;
    let near = |metres: f32| move |to: Vec2| to.distance(at) < metres;
    !(all.iter()).any(|it| his(&it.house) && near(OWN)(it.at))
        && (all.iter())
            .filter(|it| it.house.is_some() || MEETS.contains(&it.id.as_str()))
            .any(|it| near(LIVES)(it.at))
}

/// What the player has done to others, the worst of it to each. Whoever has
/// agreed to a bout with him has asked for the blows.
fn done(news: &[News], agreed: Option<&str>) -> BTreeMap<String, What> {
    let mut all = BTreeMap::new();
    for it in news.iter().filter(|it| it.by == HIM) {
        let what = match it.did {
            Did::Struck if Some(it.to.as_str()) == agreed => continue,
            Did::Struck => What::Struck,
            Did::Wounded => What::Wounded,
            Did::Killed => What::Killed,
            Did::Disarmed | Did::Felled | Did::GaveUp => continue,
        };
        let worst = all.entry(it.to.clone()).or_insert(what);
        *worst = what.max(*worst);
    }
    all
}

impl System for Law {
    fn waits(&self, bound: Bound) -> bool {
        matches!(bound, Bound::Law | Bound::Load)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        let asked = now.parish.asked.as_ref();
        // They call on him to give up while he fights with them.
        let peace = asked.is_some_and(|it| it.wants == Wants::Yield) || !now.fights();
        let ready = self.since > READS && self.led.is_none() && peace;
        let offer = asked.filter(|_| ready).map(|it| Offer {
            // He answers wherever he looks.
            at: now.view.eye + 0.02 * now.view.forward,
            reach: 1.,
            line: kept(words::answers(it, &now.parish.deeds[it.deed])),
            id: ANSWER,
        });
        let sword = self.keeper(now).map(|(_, at)| Offer {
            at,
            reach: ASKING,
            line: "Ask for your sword",
            id: SWORD,
        });
        let cell = self.cell_offers(now);
        offer.into_iter().chain(sword).chain(cell).collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        match id {
            ANSWER => self.answer(true, now),
            SWORD => self.asks_back(now),
            _ => self.goes_out(now),
        }
        Ok(())
    }

    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        let says_no = |it: &Asked| it.wants != Wants::Yield;
        let asked = now.parish.asked.as_ref().is_some_and(says_no);
        if key != K::KeyN || !asked || self.since <= READS || self.led.is_some() {
            return Ok(false);
        }
        self.answer(false, now);
        Ok(true)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        (self.city, self.place) = (town::has_officers(now), now.parish.place);
        self.lead(now);
        self.escort.goes_on(now, frames);
        if now.dt == 0. && now.passed == 0. {
            return Ok(());
        }
        if now.dt == 0. {
            // Hours have gone by at once, and everybody is somewhere else.
            self.lines.clear();
            (self.speaks, self.rest) = (0., 0.);
        }
        for wait in [&mut self.rest, &mut self.pause, &mut self.again] {
            *wait -= now.dt;
        }
        self.since += now.dt;
        self.resists(now);
        self.blade(now);
        self.strikes(now);
        Self::blows(now);
        self.paces(now);
        if !self.city {
            self.stays(now);
        }
        self.sits_there(now);
        self.closes_in(now);
        self.search_goes_on(now);
        self.suspicion_goes_on(now);
        let deeds = now.parish.deeds.len();
        let free = self.led.is_none() && !now.parish.is_held();
        if free && (self.rest <= 0. || deeds != self.deeds) {
            if deeds > self.deeds {
                Self::rustle(now);
                Self::falls(self.deeds, now);
                self.was_with(self.deeds, now);
                self.speaks = self.speaks.max(NOTICES);
            }
            (self.rest, self.deeds) = (THINKS, deeds);
            self.think(now);
        }
        self.speak(now);
        Ok(())
    }

    fn show(&self, _parish: &Parish, objects: &mut Objects, _pose: &mut Pose) {
        self.escort.show(objects);
    }

    fn keeps_him(&self) -> bool {
        self.led.is_some()
    }
}

impl Law {
    pub fn settle(&mut self, walks: Vec<Arc<Walk>>) {
        self.escort.settle(walks);
    }

    /// Nothing of it has happened yet.
    pub fn anew(&mut self) {
        self.escort.anew();
        *self = Self {
            escort: std::mem::take(&mut self.escort),
            ..Self::default()
        };
    }

    /// Where he goes with whoever has taken him.
    pub fn way(&self) -> Option<Way> {
        self.escort.way()
    }

    fn say(&mut self, who: &str, to: Option<&str>, line: String, loud: f32) {
        self.say_as(words::speaker(who, false), who, to, line, loud);
    }

    fn say_as(&mut self, name: String, who: &str, to: Option<&str>, line: String, loud: f32) {
        let line = words::by_place(&line, self.place);
        self.lines.push_back(Said {
            who: who.into(),
            to: to.map(Into::into),
            line: format!("{name}: {line}"),
            loud,
        });
    }

    /// The next line that he can hear, from somebody whom he could see.
    fn speak(&mut self, now: &mut Now) {
        self.speaks -= now.dt;
        if self.speaks > 0. || now.dt == 0. {
            return;
        }
        let him = now.view.eye.truncate();
        while let Some(it) = self.lines.pop_front() {
            let at = |who: &String| minds::at(now, who).filter(|_| minds::up(now, who));
            let Some(from) = at(&it.who).filter(|_| now.cast.contains(&it.who)) else {
                continue;
            };
            if !now.parish.hears(now.floor, him, from, it.loud) {
                continue;
            }
            let lasts = lasts(&it.line);
            let seconds = f64::from(lasts) * hours::PACE;
            let to = it.to.as_ref().and_then(at).unwrap_or(him);
            // Whoever runs at him does not stop for it.
            let foes = &now.parish.fight.foes;
            let stops = |who: &String| !foes.contains(who);
            let (stops, other) = (stops(&it.who), it.to.as_ref().filter(|who| stops(who)));
            if stops {
                now.parish.call(&it.who, to, seconds);
            }
            if let Some(other) = other {
                now.parish.call(other, from, seconds);
            }
            *now.cue = Some((kept(it.line), lasts));
            self.speaks = lasts + BREATH;
            return;
        }
    }

    /// His blade is out where people live, or he has put it away.
    fn blade(&mut self, now: &mut Now) {
        let at = now.view.eye - EYE * Vec3::Z;
        let kind = now.parish.man.sword.as_ref().map(|it| it.kind.clone());
        let out = now.parish.man.drawn && kind.is_some() && is_village(at.truncate(), now);
        let open = |it: &Deed| it.what == What::Drew && it.over.is_none();
        let deed = now.parish.deeds.iter().rposition(open);
        if !out {
            self.out = 0.;
            if let Some(d) = deed {
                self.sheathed(d, now);
            }
        } else if deed.is_none() {
            self.out += now.dt;
            if self.out > SHOWN {
                now.parish.did(What::Drew, None, kind.as_deref(), at);
            }
        }
    }

    /// The first time that is the end of it. If he does it again the constable
    /// comes for the sword.
    fn sheathed(&mut self, d: usize, now: &mut Now) {
        let time = now.parish.now;
        now.parish.deeds[d].over = Some(time);
        let officer = Self::officer(now, d).unwrap_or_default();
        if now.parish.deeds[d].knows(&officer).is_some() && self.forfeit(d, now) {
            return;
        }
        now.parish.deeds[d].settled = Some(time);
        let him = now.view.eye.truncate();
        let far = |who: &&String| {
            let at = now.parish.folk.get(*who).map(|it| Vec2::from(it.at));
            at.map_or(f32::MAX, |at| at.distance(him))
        };
        let knows = |who: &&String| {
            let minds = now.parish.deeds[d].knows(who).is_some() && !close(who, HIM);
            minds && minds::up(now, who) && !hunt::is_after(who, now)
        };
        let near = (now.cast.iter().skip(1))
            .filter(knows)
            .min_by(|a, b| far(a).total_cmp(&far(b)));
        if let Some(who) = near.cloned() {
            self.lines.clear();
            if minds::is_guard(&who) {
                self.says("blade put away", &who, now);
            } else {
                self.say(&who, None, words::AWAY.into(), TALK);
            }
        }
        (self.warned, self.pause) = (0, 0.);
    }

    /// Whoever stands close by hears him take something and looks round.
    fn rustle(now: &mut Now) {
        let time = now.parish.now;
        let new = |it: &Deed| it.what == What::Took && time.since(it.when) < minds::FRESH;
        if !now.parish.deeds.last().is_some_and(new) {
            return;
        }
        let him = now.view.eye.truncate();
        for it in now.parish.who_hears(now.floor, him, RUSTLE) {
            now.parish.call(&it.who, him, ROUND);
        }
    }

    /// Whatever somebody asks him for, with a blow he refuses it. Whoever
    /// wanted to take him along has to get the better of him first.
    fn strikes(&mut self, now: &mut Now) {
        if done(&now.parish.fight.news, now.parish.story.agreed()).is_empty() || self.led.is_some()
        {
            return;
        }
        match now.parish.asked.as_ref().map(|it| &it.wants) {
            None | Some(Wants::Yield) => {}
            Some(Wants::Come) => {
                let Some(asked) = now.parish.asked.take() else {
                    return;
                };
                now.parish.deeds[asked.deed].refused.insert(asked.who);
                if self.city {
                    self.by_force(asked.deed, now);
                }
                self.lines.clear();
                (self.speaks, self.again) = (0., BREATH);
            }
            Some(_) => self.answer(false, now),
        }
    }

    /// He has struck somebody, or worse.
    fn blows(now: &mut Now) {
        let time = now.parish.now;
        for (to, what) in done(&now.parish.fight.news, now.parish.story.agreed()) {
            let same = |it: &Deed| {
                let him = it.what == what && it.to.as_ref() == Some(&to);
                him && it.is_open() && time.since(it.when) < SAME
            };
            // Nothing worse can be done to him who is dead.
            if !now.parish.is_dead(&to) && !now.parish.deeds.iter().any(same) {
                // At his side it has done nothing.
                let man = &now.parish.man;
                let kind = (man.sword.as_ref().filter(|_| man.drawn)).map(|it| it.kind.clone());
                // A killing is where the dead man lies.
                let killed = minds::at(now, &to).filter(|_| what == What::Killed);
                let at = killed.map_or(now.view.eye - EYE * Vec3::Z, |at| {
                    at.extend(now.floor.ground_height(at))
                });
                (now.parish).did(what, Some(&to), kind.as_deref(), at);
                if what >= What::Wounded {
                    now.parish.man.blood = Some(time);
                }
            }
        }
    }

    /// He answers whoever stands before him.
    fn answer(&mut self, yes: bool, now: &mut Now) {
        let Some(asked) = now.parish.asked.take() else {
            return;
        };
        let (d, time) = (asked.deed, now.parish.now);
        if let Wants::Pay(sum) | Wants::Fine(sum) = asked.wants
            && yes
            && now.parish.man.purse.sum() < sum
        {
            now.say("You do not have so much");
            now.parish.asked = Some(asked);
            return;
        }
        let done = yes
            && match asked.wants {
                Wants::Back => now.parish.give_back(d),
                Wants::Pay(sum) => now.parish.pay_back(d, sum),
                Wants::Fine(sum) => now.parish.man.purse.pay(sum),
                Wants::Sword => now.parish.hand_over(),
                Wants::Word | Wants::Come | Wants::Yield | Wants::Account => true,
            };
        self.lines.clear();
        (self.speaks, self.again, self.rest) = (0., BREATH, 0.);
        let doubted = Self::is_doubted(&asked, now);
        let deed = &mut now.parish.deeds[d];
        if let Some(line) = words::replies(&asked, deed, done) {
            self.say(&asked.who, None, line, TALK);
        }
        match asked.wants {
            Wants::Word => self.sends(d, &asked.who, done, now),
            Wants::Account => Self::accounts(&asked, done, now),
            Wants::Come if !done && doubted => self.turn_on_him(d, now),
            Wants::Come if !done && self.city => {
                deed.refused.insert(asked.who);
                self.by_force(d, now);
            }
            Wants::Come => self.arrest(&asked, done, now),
            Wants::Yield => self.yields(now),
            _ if !done => {
                deed.refused.insert(asked.who);
            }
            Wants::Back | Wants::Pay(_) => deed.settled = Some(time),
            // It was for all that they knew of him.
            Wants::Fine(_) => {
                let known = |it: &&mut Deed| it.is_open() && it.known.values().any(|it| it.who);
                for it in now.parish.deeds.iter_mut().filter(known) {
                    (it.over, it.settled) = (it.over.or(Some(time)), Some(time));
                }
            }
            // Without a wound that is all.
            Wants::Sword => {
                for it in &mut now.parish.deeds {
                    if matches!(it.what, What::Drew | What::Struck) && it.is_open() {
                        (it.over, it.settled) = (it.over.or(Some(time)), Some(time));
                    }
                }
            }
        }
    }

    /// Who keeps his sword and wants nothing else from him, and where he
    /// stands.
    fn keeper(&self, now: &Now) -> Option<(String, Vec3)> {
        let who = Self::serves(now, None);
        let peace = self.led.is_none() && now.parish.asked.is_none() && !now.fights();
        let free = |it: &Deed| !it.is_open() || it.knows(&who).is_none();
        let ready =
            !self.city && now.parish.is_kept() && peace && now.parish.deeds.iter().all(free);
        if !ready || !now.cast.contains(&who) || !minds::up(now, &who) {
            return None;
        }
        let at = Vec2::from(now.parish.folk.get(&who)?.at);
        Some((who, at.extend(now.floor.ground_height(at) + CHEST)))
    }

    /// He gets it back once somebody answers for him. C
    fn asks_back(&mut self, now: &mut Now) {
        let Some((who, _)) = self.keeper(now) else {
            return;
        };
        let by = now.parish.vouches().first().copied();
        if by.is_some() {
            now.parish.hand_back();
        }
        self.lines.clear();
        self.speaks = 0.;
        let name = words::speaker(&who, true);
        self.say_as(name, &who, None, words::keeps(by), TALK);
    }

    /// What he pays for when this man takes him along because of a deed: that
    /// one, and all others of which the man knows where he keeps watch. When it
    /// is about a killing everybody says what he knows. With it what the worst
    /// of them costs him.
    fn bill(who: &str, d: usize, now: &Now) -> (Vec<usize>, (Sentence, What)) {
        let deeds = &now.parish.deeds;
        let city = town::has_officers(now);
        let post = watch::post(&deeds[d]).filter(|_| !city);
        let killed = deeds[d].what == What::Killed;
        let counts = |i: &usize| {
            let it = &deeds[*i];
            let his = post.is_none() || watch::post(it) == post;
            let known = if killed || city {
                it.known.values().any(|it| it.who)
            } else {
                his && it.knows(who).is_some()
            };
            *i == d || it.is_open() && known
        };
        let all: Vec<usize> = (0..deeds.len()).filter(counts).collect();
        let cost = |i: &usize| (now.parish.sentence(deeds[*i].what), deeds[*i].what);
        let worst = all.iter().map(cost).max().unwrap_or(cost(&d));
        (all, worst)
    }

    /// They keep him. The constable does so until somebody answers for him, or
    /// until the morning (C). What he knows of is dealt with by that, and the
    /// worst of it says what comes then (`parish::Sentence`). The court can
    /// still ask.
    fn arrest(&mut self, asked: &Asked, willing: bool, now: &mut Now) {
        let (d, time) = (asked.deed, now.parish.now);
        let (all, (sentence, what)) = Self::bill(&asked.who, d, now);
        let own = now.parish.deeds[d].what;
        let then = Some(sentence).filter(|it| *it > Sentence::Kept);
        let bound = !willing || what >= What::Drew || then.is_some() || self.city;
        if bound {
            now.parish.hand_over();
        }
        let court = Court::of(now.parish.place);
        now.parish.led = match then {
            _ if court.is_some() => court.map(|court| Self::locks_up(court, what, then, now)),
            Some(_) => Some(Led {
                until: now.parish.day_of_it(),
                at: doom::before(now.parish.place, sentence).map(Into::into),
                line: String::new(),
                then,
            }),
            None => Self::holds(&asked.who, own, now).or_else(|| {
                let vouched = now.parish.vouches().first().copied();
                Some(Led {
                    until: vouched.map_or(time.next(now.parish.place.daylight(time)[0]), |_| {
                        time.after(VOUCHED)
                    }),
                    at: minds::yard().map(Into::into),
                    line: words::free(vouched),
                    then,
                })
            }),
        };
        now.parish.is_judged(what);
        for i in all {
            now.parish.deeds[i].settled = Some(time);
            now.parish.give_back(i);
        }
        let goal = now.parish.led.as_ref().map_or([0.; 2], |it| it.at[0]);
        let said = self
            .lines
            .iter()
            .map(|it| it.line.chars().count())
            .sum::<usize>();
        let said = LINE + LETTER * said as f32 + BREATH;
        let soon = self
            .escort
            .begins(&asked.who, goal.into(), bound, said, now);
        self.led = Some(Kept::Soon(soon));
        // Whoever else was after him has nothing to do any more.
        now.parish.asked = None;
        now.parish.fight.foes.clear();
        now.parish.fight.wants = None;
    }

    /// It goes dark while they keep him, and when it is light again he can go.
    fn lead(&mut self, now: &mut Now) {
        let Some(&Led {
            until, at, then, ..
        }) = now.parish.led.as_ref()
        else {
            self.led = None;
            self.escort.ends(now);
            return;
        };
        // Whoever was kept when the village was saved still is.
        match self.led.get_or_insert(Kept::Soon(0.)) {
            Kept::Soon(_) if self.escort.waits() => {}
            Kept::Soon(left) if *left > now.dt => *left -= now.dt,
            Kept::Soon(left) => {
                *left = 0.;
                let left = until.since(now.parish.now);
                if left > 1. {
                    now.let_pass(left, left > LONG);
                } else if now.passage.is_none_or(|it| it.dark() >= 1.) {
                    self.led = Some(Kept::Back);
                    self.escort.ends(now);
                    *now.moved = Some(at.map(Into::into));
                    Self::is_out(now);
                    if let Some(sentence) = then {
                        now.parish.bring_to(sentence);
                    }
                }
            }
            Kept::Back if now.passage.is_some() => {}
            Kept::Back => {
                self.led = None;
                let line = now.parish.led.take().map_or(String::new(), |it| it.line);
                if !line.is_empty() {
                    let lasts = lasts(&line);
                    *now.cue = Some((kept(line), lasts));
                }
            }
        }
    }
}

#[cfg(test)]
mod tests;
