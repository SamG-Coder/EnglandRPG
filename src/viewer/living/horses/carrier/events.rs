//! What happens on the way: the man who wants his toll, the men of the warden at
//! the border, robbers in the forest and a wheel that comes off. The day says
//! which of them it is, if any (`parish::journey`). Everything stands until it is
//! over, and it is over after a while whatever he does about it.
use super::*;
use crate::{
    parish::{Errand, Event, HIM, Stand},
    people::work::{Grip, Hand, Trunk, part},
};

/// They have come near enough, in metres, or have had time enough, in seconds.
const THERE: f32 = 0.7;
const COMES: f32 = 18.;
/// Whoever says nothing for so long has said no.
const PATIENCE: f32 = 40.;
/// Robbers who do not get at him for so many seconds leave him alone.
const TIRED: f32 = 45.;
/// After so many blows that he has not answered they take what they want.
const ENOUGH: u32 = 10;
/// So far beside the road the wood is thick, in metres, and so much room
/// somebody needs there to each side.
const WOOD: [f32; 4] = [-17., 17., -20., 20.];
const ROOM: f32 = 0.45;
/// Seconds until whoever has not come out of it tries it somewhere else.
const LOOKS: f32 = 2.5;
/// How fast they walk and how fast they run away.
const WALKS: f32 = 1.35;
const RUNS: f32 = 2.6;
/// Seconds in which the cart falls and rises again, and until the driver does it
/// alone.
const FALLS: f32 = 0.4;
const RISES: f32 = 2.6;
const ALONE: f32 = 75.;
/// What the driver gives somebody who has paid and still lifts, in farthings.
const THANKS: u32 = parish::money::PENNY;

enum Part {
    /// They are on their way to the cart.
    Comes,
    /// They wait for his answer.
    Asks,
    /// Somebody still speaks. Then it is over, or he looks into the cart first.
    Speaks,
    Fights,
    /// The wheel lies there.
    Lies,
}

/// He lifts the cart.
struct Lifts {
    approach: Option<Approach>,
    share: f32,
}

pub(super) struct Happens {
    pub what: Event,
    who: &'static [String],
    part: Part,
    age: f32,
    /// Seconds until the line is over.
    line: f32,
    lifts: Option<Lifts>,
    /// The driver takes the prop.
    alone: bool,
    /// Blows of theirs since his last one.
    blows: u32,
    /// Seconds until those who are still in the wood look for another way out.
    looks: f32,
    /// Who has to be where from the next picture on, once.
    brings: Vec<(String, [Vec2; 2])>,
}

/// How somebody stands there.
struct Post {
    to: Vec2,
    faces: Vec2,
    looks: Vec3,
}

impl Happens {
    pub fn new(what: Event, who: &'static [String]) -> Self {
        let part = if what == Event::Wheel {
            Part::Lies
        } else {
            Part::Comes
        };
        Self {
            what,
            who,
            part,
            age: 0.,
            line: 0.,
            lifts: None,
            alone: false,
            blows: 0,
            looks: 0.,
            brings: vec![],
        }
    }

    /// The driver has to get down for that.
    pub fn needs_the_driver(&self) -> bool {
        self.what == Event::Wheel
    }

    /// He has both his hands at the cart.
    pub fn holds_him(&self) -> bool {
        let lifts = self.lifts.as_ref();
        lifts.is_some_and(|it| it.approach.is_none())
    }

    pub fn asks(&self) -> Option<&'static str> {
        if !matches!(self.part, Part::Asks) {
            return None;
        }
        Some(match self.what {
            Event::Search => "Let him look       N   Give him fourpence to look away",
            Event::Toll => "Give him twopence       N   That's Simon's business",
            Event::Robbers => "Give them what they want       N   Get down and fight",
            Event::Wheel => return None,
        })
    }

    fn sends(&self, k: usize, post: &Post, pace: f32, now: &mut Now) {
        let Some(who) = self.who.get(k) else {
            return;
        };
        let errand = Errand {
            to: post.to.into(),
            near: 0.,
            pace,
            post: Some(Stand {
                faces: post.faces.into(),
                looks: post.looks.into(),
                busy: false,
                touches: false,
            }),
        };
        now.parish.errands.insert(who.clone(), errand);
    }

    /// Where the first of them is, if anybody sees him.
    fn far(&self, k: usize, to: Vec2, now: &Now, frames: &[Frame]) -> f32 {
        let who = self
            .who
            .get(k)
            .filter(|who| !now.parish.hidden.contains(*who));
        let man = who.and_then(|who| now.cast.iter().position(|it| it == who));
        man.map_or(f32::MAX, |man| frames[man].root.truncate().distance(to))
    }

    fn says(&mut self, who: usize, line: &str, now: &mut Now) {
        if let Some(who) = self.who.get(who) {
            self.line = now.tell(who, line);
        }
        self.age = 0.;
    }

    fn leaves(&self, now: &mut Now) {
        for who in self.who {
            now.parish.errands.remove(who);
            // They have what they came for, or nothing more to hope for.
            let fought = now.parish.fight.foes.remove(who);
            let man = now.cast.iter().position(|it| it == who);
            if let Some((bout, man)) = now.bout.as_mut().zip(man.filter(|_| fought)) {
                bout.duel.calms(man);
            }
        }
    }
}

impl Carrier {
    /// Where they stand who have something to say: beside him, beside the driver,
    /// behind the cart and before the horse.
    fn posts(&self, horse: Option<&Horse>, floor: &Footing) -> [Post; 4] {
        let [him, driver] = [false, true].map(|guide| {
            let perch = self.perch(guide, floor);
            Post {
                to: perch.from.truncate() - 0.22 * perch.faces,
                faces: perch.faces,
                looks: perch.seat + 0.7 * Vec3::Z,
            }
        });
        let way = self.what.way();
        let middle = self.what.solids()[0].centre;
        let behind = Post {
            to: middle - 2.35 * way,
            faces: way,
            looks: (middle - 0.8 * way).extend(him.looks.z - 0.9),
        };
        let head = horse.map_or(middle + 4. * way, |it| it.at() + 1.75 * way);
        let before = Post {
            to: head + 0.35 * way.perp(),
            faces: -way,
            looks: him.looks,
        };
        [him, driver, behind, before]
    }

    /// Something begins now, or goes on.
    pub(super) fn happens(&mut self, now: &mut Now, frames: &[Frame], all: &[Horse]) {
        if self.happens.is_none() {
            let begins = self
                .due
                .filter(|(after, ..)| self.gone > *after && self.he.sits());
            let Some((_, what, who)) = begins.filter(|_| !self.sleeps()) else {
                return;
            };
            self.due = None;
            self.happens = Some(Happens::new(what, who));
            if what == Event::Wheel {
                let line = "That's the pin gone. Get down and lift her for me, and I'll put the wheel back on.";
                now.tell(&self.leg.guide, line);
            }
        }
        let horse = self.draws().map(|it| &all[it]);
        let posts = self.posts(horse, now.floor);
        let Some(mut it) = self.happens.take() else {
            return;
        };
        it.age += now.dt;
        it.line -= now.dt;
        let over = match it.what {
            Event::Search => self.search(&mut it, &posts, now, frames),
            Event::Toll => self.toll(&mut it, &posts, now, frames),
            Event::Robbers => self.robbers(&mut it, &posts, now, frames),
            Event::Wheel => self.wheel(&mut it, now, frames),
        };
        if over {
            it.leaves(now);
            now.parish.travels.iter_mut().for_each(|it| it.past = 1);
        } else {
            self.happens = Some(it);
        }
    }

    fn search(
        &mut self,
        it: &mut Happens,
        posts: &[Post],
        now: &mut Now,
        frames: &[Frame],
    ) -> bool {
        let [him, _, behind, _] = posts else {
            return true;
        };
        it.sends(0, him, WALKS, now);
        it.sends(1, behind, WALKS, now);
        match it.part {
            Part::Comes => {
                let there = it.far(0, him.to, now, frames) < THERE;
                if there && it.age > 1. || it.age > COMES {
                    let line = "Stop there, please. Have you got any coin with you, or corn, or armour, or bows?";
                    it.says(0, line, now);
                    it.part = Part::Asks;
                }
            }
            Part::Asks if it.age > PATIENCE => self.answers(it, true, now),
            Part::Asks => {}
            _ => return it.line < -0.6,
        }
        false
    }

    fn toll(&mut self, it: &mut Happens, posts: &[Post], now: &mut Now, frames: &[Frame]) -> bool {
        let [_, driver, ..] = posts else {
            return true;
        };
        it.sends(0, driver, WALKS, now);
        match it.part {
            Part::Comes => {
                let there = it.far(0, driver.to, now, frames) < THERE;
                if there && it.age > 1. || it.age > COMES {
                    it.says(
                        0,
                        "It's twopence for the cart, because you're in the king's forest here.",
                        now,
                    );
                    it.part = Part::Asks;
                }
            }
            Part::Asks if it.age > PATIENCE => self.answers(it, false, now),
            Part::Asks => {}
            _ => return it.line < -0.6,
        }
        false
    }

    /// They come out of the wood where he does not look just now. Whoever is out
    /// already goes on.
    fn leaves_the_wood(&self, it: &mut Happens, to: [Vec2; 2], now: &Now) {
        let (middle, way) = (self.what.solids()[0].centre, self.what.way());
        let mut free: Vec<Vec2> = (WOOD.iter())
            .flat_map(|aside| (-5..=5).map(move |k| (*aside, 4. * k as f32)))
            .map(|(aside, on)| middle + on * way + aside * way.perp())
            .filter(|at| {
                let feet = at.extend(now.floor.ground_height(*at));
                let body = Obstacle {
                    centre: *at,
                    along: way,
                    half: Vec2::splat(ROOM),
                };
                now.floor.holds(body) && !neighbours::seen(feet, true, &now.lens)
            })
            .collect();
        for (who, to) in it.who.iter().zip(to) {
            if !now.parish.hidden.contains(who) {
                continue;
            }
            let near = (0..free.len())
                .min_by(|a, b| free[*a].distance(to).total_cmp(&free[*b].distance(to)));
            if let Some(near) = near {
                let at = free.swap_remove(near);
                it.brings
                    .push((who.clone(), [at, (to - at).normalize_or(way)]));
            }
        }
    }

    /// Who has to be where from the next picture on, once.
    pub fn calls_out(&mut self) -> Vec<(String, [Vec2; 2])> {
        let happens = self.happens.as_mut();
        happens.map_or_else(Vec::new, |it| std::mem::take(&mut it.brings))
    }

    fn robbers(
        &mut self,
        it: &mut Happens,
        posts: &[Post],
        now: &mut Now,
        frames: &[Frame],
    ) -> bool {
        let [him, _, _, before] = posts else {
            return true;
        };
        match it.part {
            Part::Comes => {
                it.looks -= now.dt;
                if it.looks <= 0. {
                    it.looks = LOOKS;
                    self.leaves_the_wood(it, [him.to, before.to], now);
                }
                it.sends(0, him, RUNS, now);
                it.sends(1, before, RUNS, now);
                if it.far(0, him.to, now, frames) < THERE {
                    let sum = written(now.parish.ransom());
                    let line = format!("Stay where you are! Give us {sum}, and nobody gets hurt.");
                    it.says(0, &line, now);
                    it.part = Part::Asks;
                }
                // They could not come out of the wood without being seen.
                return it.age > 1.6 * COMES;
            }
            Part::Asks if it.age > PATIENCE => self.answers(it, true, now),
            Part::Asks => {}
            Part::Fights => {
                let Some(duel) = now.bout.as_ref().map(|bout| &bout.duel) else {
                    return true;
                };
                for new in &now.parish.fight.news {
                    if new.by == HIM {
                        it.blows = 0;
                    } else if new.to == HIM && it.who.contains(&new.by) {
                        it.blows += 1;
                    }
                }
                if duel.down() || duel.gives_up(0) || it.blows >= ENOUGH {
                    let sum = written(now.parish.is_robbed());
                    now.say(format!("They have taken {sum} from you"));
                    return true;
                }
                let man = |who: &String| now.cast.iter().position(|it| it == who);
                let beaten = |who: &String| {
                    let gave = now.parish.fight.gave_up.contains(who);
                    gave || man(who).is_some_and(|man| duel.lies(man))
                };
                // The second one has no wish to be alone with him.
                if it.who.iter().any(beaten) {
                    now.tell(
                        &self.leg.guide,
                        "Let them go! Get up here, quick, before they change their minds.",
                    );
                    return true;
                }
                if now.fights() {
                    it.age = 0.;
                } else if it.age > TIRED {
                    let line = "They've gone. Get up here, before they come back with more.";
                    now.tell(&self.leg.guide, line);
                    return true;
                }
                // Until he stands on his own feet nobody can strike him.
                if matches!(self.he, Up::Away) {
                    now.parish.fight.foes.extend(it.who.iter().cloned());
                    it.who.iter().for_each(|who| {
                        now.parish.errands.remove(who);
                    });
                }
            }
            _ => return it.line < -0.6,
        }
        false
    }

    /// He says yes or no to whoever stands there.
    pub(super) fn is_answered(&mut self, yes: bool, now: &mut Now) -> bool {
        let Some(mut it) = self.happens.take() else {
            return false;
        };
        let asks = matches!(it.part, Part::Asks);
        if asks {
            self.answers(&mut it, yes, now);
        }
        self.happens = Some(it);
        asks
    }

    fn answers(&mut self, it: &mut Happens, yes: bool, now: &mut Now) {
        it.part = Part::Speaks;
        match it.what {
            Event::Search if !yes && now.parish.is_waved_on() => {
                it.says(
                    0,
                    "It's only cheese and wax, then. Get on with you, before it rains.",
                    now,
                );
            }
            Event::Search => {
                let found = now.parish.is_searched(now.kinds);
                let line = if !found.armour.is_empty() {
                    "Armour can't go over the Tweed, so that stays here, and so does any money above a noble."
                        .to_owned()
                } else if found.money > 0 {
                    let sum = written(found.money);
                    format!(
                        "You can take a noble over, and that's enough for anybody. I've got to keep {sum} here."
                    )
                } else {
                    "There's nothing here that the king would want to keep, so get on with you."
                        .to_owned()
                };
                it.says(0, &line, now);
            }
            Event::Toll if yes && now.parish.pays_toll() => {
                it.says(
                    0,
                    "The king thanks you, and mind the ford behind those oaks, because it's deep today.",
                    now,
                );
            }
            Event::Toll => {
                it.line = now.tell(
                    &self.leg.guide,
                    "Here's your twopence, then, and I hope that you drop it.",
                );
                it.age = 0.;
            }
            Event::Robbers if yes => {
                let sum = now.parish.is_robbed();
                let line = if sum == 0 {
                    "You've got nothing at all? Then God help you, because you're worse off than we are."
                } else {
                    "That wasn't so hard, was it? Now don't look round until you're out of the wood."
                };
                it.says(0, line, now);
            }
            Event::Robbers => {
                it.part = Part::Fights;
                it.age = 0.;
                self.he = Up::Waits;
                now.parish.travels.iter_mut().for_each(|it| it.up = false);
            }
            Event::Wheel => {}
        }
    }

    /// The wheel lies there until somebody lifts the cart, or the driver has got
    /// it up with the prop.
    fn wheel(&mut self, it: &mut Happens, now: &mut Now, frames: &[Frame]) -> bool {
        let place = self.lifting();
        let What::Cart(cart, _) = &mut self.what else {
            return true;
        };
        if let Some(lifts) = &mut it.lifts {
            if let Some(approach) = &mut lifts.approach {
                let there = approach.step(place[0], place[1], now, &frames[0]);
                match there {
                    Some(true) => lifts.approach = None,
                    Some(false) => it.lifts = None,
                    None => {}
                }
            } else {
                lifts.share = (lifts.share + now.dt / 0.9).min(1.);
            }
        }
        if !it.alone && it.age > ALONE && it.lifts.is_none() {
            it.alone = true;
            now.tell(
                &self.leg.guide,
                "Then I'll do it with the prop. It only takes me longer.",
            );
        }
        let lifted = it.lifts.as_ref().is_some_and(|it| it.share >= 1.);
        // Nobody lifts it before the driver is at the wheel.
        let ready = self.guide_up <= 0. && self.is_at_the_wheel;
        if ready && (lifted || it.alone) {
            let slow = if it.alone { 2.5 } else { 1. };
            cart.off = (cart.off - now.dt / (slow * RISES)).max(0.);
        } else if it.age < 2. {
            cart.off = (cart.off + now.dt / FALLS).min(1.);
        }
        if cart.off > 0. || it.age < 2. {
            return false;
        }
        if lifted {
            let paid = now.parish.travels.is_some_and(|it| !it.works);
            let line = if paid {
                now.parish.man.purse.add(parish::Purse::of(THANKS));
                "That's it, and here's a penny, so that nobody can say I'm mean. Up you get."
            } else {
                "That's it, and it ought to hold until tonight, so up you get."
            };
            now.tell(&self.leg.guide, line);
        }
        true
    }

    /// Where he stands to lift the cart behind the wheel that is off, and what
    /// he has before him there.
    pub(super) fn lifting(&self) -> [Vec2; 2] {
        let What::Cart(cart, _) = &self.what else {
            return [Vec2::ZERO, Vec2::Y];
        };
        let left = self.what.way().perp();
        [cart.side(false, -1.12, 1.02, 0.).truncate(), left]
    }

    /// Where the driver is at the wheel.
    pub(super) fn at_the_wheel(&self) -> Option<Errand> {
        let happens = self.happens.as_ref().filter(|it| it.needs_the_driver());
        let (What::Cart(cart, _), Some(_)) = (&self.what, happens) else {
            return None;
        };
        let left = self.what.way().perp();
        let to = cart.side(false, 0.02, 1.62, 0.).truncate();
        Some(Errand {
            to: to.into(),
            near: 0.,
            pace: WALKS,
            post: Some(Stand {
                faces: left.into(),
                looks: cart.side(false, 0., 0.9, 0.7).into(),
                busy: true,
                touches: false,
            }),
        })
    }

    pub(super) fn event_offers(&self, now: &Now) -> Vec<Offer> {
        let Some(it) = &self.happens else {
            return vec![];
        };
        if let Some(line) = it.asks() {
            return vec![Offer {
                // He answers wherever he looks.
                at: now.view.eye + 0.02 * now.view.forward,
                reach: 1.,
                line,
                id: YES,
            }];
        }
        let What::Cart(cart, _) = &self.what else {
            return vec![];
        };
        let free = matches!(self.he, Up::Away) && it.lifts.is_none();
        let lift = Offer {
            at: cart.side(false, -0.8, 0.6, 0.72),
            reach: NEAR,
            line: "Lift the cart",
            id: LIFT,
        };
        Vec::from_iter((it.needs_the_driver() && free).then_some(lift))
    }

    pub(super) fn begins_to_lift(&mut self, now: &mut Now) {
        let [to, _] = self.lifting();
        let approach = Approach::find(now.floor, now.view.eye, to);
        match (&mut self.happens, approach) {
            (Some(it), Some(approach)) if now.at_peace() => {
                it.lifts = Some(Lifts {
                    approach: Some(approach),
                    share: 0.,
                });
            }
            _ => now.say("You cannot get a hold of it from here"),
        }
    }

    /// He goes there by himself.
    pub(super) fn goes_to_lift(&self) -> Option<Way> {
        let lifts = self.happens.as_ref()?.lifts.as_ref()?;
        let [to, front] = self.lift;
        Some(lifts.approach.as_ref()?.way(to, front))
    }

    /// He lets go of it, for he wants to walk somewhere else.
    pub(super) fn lets_it_lie(&mut self) {
        if let Some(it) = &mut self.happens {
            it.lifts = None;
        }
    }

    /// Their hands at the cart and at the wheel.
    pub(super) fn helps(&self, walks: &[Arc<Walk>], frames: &mut [Frame]) {
        let (Some(it), What::Cart(cart, _)) = (&self.happens, &self.what) else {
            return;
        };
        let way = self.what.way().extend(0.);
        if let Some(lifts) = it.lifts.as_ref().filter(|it| it.approach.is_none()) {
            let share = part(0., 1., lifts.share);
            let hands = [-0.93, -1.31].map(|ahead| {
                let at = cart.side(false, ahead, 0.545, 0.715);
                Some(Hand {
                    at,
                    along: if ahead > -1. { way } else { -way },
                    palm: Vec3::Z,
                    elbow: Vec3::new(-0.35, 0.25, -0.9),
                    grip: Grip::Full,
                    share,
                })
            });
            let trunk = Trunk {
                deep: 0.42 + 0.35 * cart.off,
                most: 1.2,
                ..Trunk::default()
            };
            walks[0].work(&mut frames[0], trunk, hands);
        }
        if self.is_at_the_wheel && self.guide_up <= 0. {
            let [_, wheel] = cart.wheels();
            // On both sides of the rim, as high as his belt.
            let hands = [0.42, -0.42].map(|ahead| {
                let nave = wheel.w_axis.truncate();
                let at = nave + ahead * way + 0.40 * Vec3::Z;
                Some(Hand {
                    at,
                    along: (Vec3::Z - 0.9 * ahead.signum() * way).normalize(),
                    palm: -ahead.signum() * way,
                    elbow: Vec3::new(-0.6, 0.35, -0.7),
                    grip: Grip::Shaft,
                    share: 1.,
                })
            });
            let trunk = Trunk {
                deep: 0.25,
                most: 1.1,
                ..Trunk::default()
            };
            walks[self.guide].work(&mut frames[self.guide], trunk, hands);
        }
    }
}
