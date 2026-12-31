//! What happens on the way: the man who wants his toll, the men of the warden at
//! the border, robbers in the forest and a wheel that comes off. The day says
//! which of them it is, if any (`parish::journey`, `parish::meets`). It happens to
//! whoever comes by, on a cart, on a horse or on his own feet. Everything stands
//! until it is over, and it is over after a while whatever he does about it.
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
/// What the driver says when a wheel comes off.
pub(super) const PIN: &str =
    "That's the pin gone. Get down and lift her for me, and I'll put the wheel back on.";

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
    /// They have asked about his horse by now.
    horse: bool,
    /// He has to get down first, once.
    down: bool,
    /// Who has to be where from the next picture on, once.
    brings: Vec<(String, [Vec2; 2])>,
}

/// How somebody stands there.
pub(super) struct Post {
    pub to: Vec2,
    pub faces: Vec2,
    pub looks: Vec3,
}

/// How whoever comes by is there.
pub(super) struct Scene<'a> {
    /// Where they stand who have something to say: beside him, beside the
    /// driver, behind and before all of it.
    pub posts: [Post; 4],
    /// The middle of it, and where it goes.
    pub middle: Vec2,
    pub way: Vec2,
    /// He is on his own feet.
    pub down: bool,
    pub with: With<'a>,
}

/// Who drives him, and the horse that he has brought himself.
#[derive(Clone, Copy, Default)]
pub(super) struct With<'a> {
    pub guide: Option<&'a str>,
    pub horse: Option<&'static Kept>,
}

/// Whoever drives says it, or else he only sees it.
fn hears(with: With, line: &str, now: &mut Now) -> f32 {
    match with.guide {
        Some(guide) => now.tell(guide, line),
        None => {
            now.say(line.to_owned());
            0.
        }
    }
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
            horse: false,
            down: false,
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

    /// He cannot go on now, for they stand before him and wait for his answer.
    pub fn stops_him(&self) -> bool {
        match self.what {
            Event::Robbers => matches!(self.part, Part::Asks),
            _ => !matches!(self.part, Part::Fights),
        }
    }

    /// He has to get down, once.
    pub fn takes_him_down(&mut self) -> bool {
        std::mem::take(&mut self.down)
    }

    pub fn asks(&self) -> Option<&'static str> {
        if !matches!(self.part, Part::Asks) {
            return None;
        }
        Some(match self.what {
            Event::Search if self.horse => {
                "Swear to bring it back       N   Give him fourpence to forget it"
            }
            Event::Search => "Let him look       N   Give him fourpence to look away",
            Event::Toll => "Give him twopence       N   That's Simon's business",
            Event::Robbers => "Give them what they want       N   Fight",
            Event::Oath | Event::Wheel => return None,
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
                sits: false,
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

    pub fn leaves(&self, now: &mut Now) {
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

/// Where they stand round a cart or a boat. `sees` are the places of him and of the
/// driver on it, and `head` is before the horse.
pub(super) fn posts([him, driver]: [Perch; 2], [middle, way, head]: [Vec2; 3]) -> [Post; 4] {
    let [him, driver] = [him, driver].map(|perch| Post {
        to: perch.from.truncate() - 0.22 * perch.faces,
        faces: perch.faces,
        looks: perch.seat + 0.7 * Vec3::Z,
    });
    let behind = Post {
        to: middle - 2.35 * way,
        faces: way,
        looks: (middle - 0.8 * way).extend(him.looks.z - 0.9),
    };
    let before = Post {
        to: head + 0.35 * way.perp(),
        faces: -way,
        looks: him.looks,
    };
    [him, driver, behind, before]
}

impl Happens {
    /// It goes on by one picture. Returns whether it is over.
    pub fn goes_on(&mut self, scene: &Scene, now: &mut Now, frames: &[Frame]) -> bool {
        self.age += now.dt;
        self.line -= now.dt;
        let over = match self.what {
            Event::Search => self.search(scene, now, frames),
            Event::Oath => self.oath(scene, now, frames),
            Event::Toll => self.toll(scene, now, frames),
            Event::Robbers => self.robbers(scene, now, frames),
            Event::Wheel => true,
        };
        if over {
            self.leaves(now);
        }
        over
    }

    /// The two of them are beside him and behind him, or have had time enough.
    fn has_come(&self, to: Vec2, now: &Now, frames: &[Frame]) -> bool {
        self.far(0, to, now, frames) < THERE && self.age > 1. || self.age > COMES
    }

    fn search(&mut self, scene: &Scene, now: &mut Now, frames: &[Frame]) -> bool {
        let [him, _, behind, _] = &scene.posts;
        self.sends(0, him, WALKS, now);
        self.sends(1, behind, WALKS, now);
        match self.part {
            Part::Comes if self.has_come(him.to, now, frames) => {
                let line = "Stop there, please. Have you got any coin with you, or corn, or armour, or bows?";
                self.says(0, line, now);
                self.part = Part::Asks;
            }
            Part::Comes => {}
            Part::Asks if self.age > PATIENCE => self.answers(true, scene.with, now),
            Part::Asks => {}
            _ if self.line >= -0.6 => {}
            _ if scene.with.horse.is_some() && !self.horse => {
                // No horse goes to the Scots for good.
                self.horse = true;
                self.says(
                    0,
                    "And what about the horse? You can't leave a horse with the Scots.",
                    now,
                );
                self.part = Part::Asks;
            }
            _ => return true,
        }
        false
    }

    /// He comes home, and they remember what he has sworn.
    fn oath(&mut self, scene: &Scene, now: &mut Now, frames: &[Frame]) -> bool {
        let [him, _, behind, _] = &scene.posts;
        self.sends(0, him, WALKS, now);
        self.sends(1, behind, WALKS, now);
        match self.part {
            Part::Comes if self.has_come(him.to, now, frames) => {
                let line = match now.parish.is_held_to_his_word() {
                    Ok(()) => "So you did bring that horse back. Most of the men who swear it never do.".to_owned(),
                    Err(0) => {
                        "You swore that you'd bring that horse home again, and your purse is empty as well? Get out of here, before I think it over."
                            .to_owned()
                    }
                    Err(sum) => format!(
                        "You swore that you'd bring that horse home again, so it's {} for the king now.",
                        written(sum)
                    ),
                };
                self.says(0, &line, now);
                self.part = Part::Speaks;
            }
            Part::Comes => {}
            _ => return self.line < -0.6,
        }
        false
    }

    fn toll(&mut self, scene: &Scene, now: &mut Now, frames: &[Frame]) -> bool {
        let [_, driver, ..] = &scene.posts;
        self.sends(0, driver, WALKS, now);
        match self.part {
            Part::Comes if self.has_come(driver.to, now, frames) => {
                let line = "It's twopence for the cart, because you're in the king's forest here.";
                self.says(0, line, now);
                self.part = Part::Asks;
            }
            Part::Comes => {}
            Part::Asks if self.age > PATIENCE => self.answers(false, scene.with, now),
            Part::Asks => {}
            _ => return self.line < -0.6,
        }
        false
    }

    /// They come out of the wood where he does not look just now. Whoever is out
    /// already goes on.
    fn leaves_the_wood(&mut self, scene: &Scene, now: &Now) {
        let (middle, way) = (scene.middle, scene.way);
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
        let to = [scene.posts[0].to, scene.posts[3].to];
        for (who, to) in self.who.iter().zip(to) {
            if !now.parish.hidden.contains(who) {
                continue;
            }
            let near = (0..free.len())
                .min_by(|a, b| free[*a].distance(to).total_cmp(&free[*b].distance(to)));
            if let Some(near) = near {
                let at = free.swap_remove(near);
                let side = (to - at).normalize_or(way);
                self.brings.push((who.clone(), [at, side]));
            }
        }
    }

    /// Who has to be where from the next picture on, once.
    pub fn calls_out(&mut self) -> Vec<(String, [Vec2; 2])> {
        std::mem::take(&mut self.brings)
    }

    fn robbers(&mut self, scene: &Scene, now: &mut Now, frames: &[Frame]) -> bool {
        let [him, _, _, before] = &scene.posts;
        match self.part {
            Part::Comes => {
                self.looks -= now.dt;
                if self.looks <= 0. {
                    self.looks = LOOKS;
                    self.leaves_the_wood(scene, now);
                }
                self.sends(0, him, RUNS, now);
                self.sends(1, before, RUNS, now);
                if self.far(0, him.to, now, frames) < THERE {
                    let sum = written(now.parish.ransom());
                    let line = format!("Stay where you are! Give us {sum}, and nobody gets hurt.");
                    self.says(0, &line, now);
                    self.part = Part::Asks;
                }
                // They could not come out of the wood without being seen, or he
                // was too fast for them.
                return self.age > 1.6 * COMES;
            }
            Part::Asks if self.age > PATIENCE => self.answers(true, scene.with, now),
            Part::Asks => {}
            Part::Fights => {
                let Some(duel) = now.bout.as_ref().map(|bout| &bout.duel) else {
                    return true;
                };
                for new in &now.parish.fight.news {
                    if new.by == HIM {
                        self.blows = 0;
                    } else if new.to == HIM && self.who.contains(&new.by) {
                        self.blows += 1;
                    }
                }
                if duel.down() || duel.gives_up(0) || self.blows >= ENOUGH {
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
                if self.who.iter().any(beaten) {
                    let line = match scene.with.guide {
                        Some(_) => {
                            "Let them go! Get up here, quick, before they change their minds."
                        }
                        None => "The other one has no wish to be alone with you",
                    };
                    hears(scene.with, line, now);
                    return true;
                }
                if now.fights() {
                    self.age = 0.;
                } else if self.age > TIRED {
                    let line = match scene.with.guide {
                        Some(_) => "They've gone. Get up here, before they come back with more.",
                        None => "They have gone back into the wood",
                    };
                    hears(scene.with, line, now);
                    return true;
                }
                // Until he stands on his own feet nobody can strike him.
                if scene.down {
                    now.parish.fight.foes.extend(self.who.iter().cloned());
                    self.who.iter().for_each(|who| {
                        now.parish.errands.remove(who);
                    });
                }
            }
            _ => return self.line < -0.6,
        }
        false
    }

    /// He says yes or no to whoever stands there. Returns whether anybody has
    /// asked.
    pub fn is_answered(&mut self, yes: bool, with: With, now: &mut Now) -> bool {
        let asks = matches!(self.part, Part::Asks);
        if asks {
            self.answers(yes, with, now);
        }
        asks
    }

    fn answers(&mut self, yes: bool, with: With, now: &mut Now) {
        self.part = Part::Speaks;
        match self.what {
            Event::Search if self.horse => {
                let line = if !yes && now.parish.is_waved_on() {
                    "What horse? I can only see a man on foot, so off you go."
                } else {
                    if let Some(horse) = with.horse {
                        now.parish.swears_to_bring_back(horse);
                    }
                    "Then I've got your word for it, and I'll know your face again. Off you go."
                };
                self.says(0, line, now);
            }
            Event::Search if !yes && now.parish.is_waved_on() => {
                self.says(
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
                self.says(0, &line, now);
            }
            Event::Toll if yes && now.parish.pays_toll() => {
                let line = "Then the king thanks you for it. Mind the ford behind those oaks, because it's deep today.";
                self.says(0, line, now);
            }
            Event::Toll => {
                self.line = hears(
                    with,
                    "Here's your twopence then, and I hope that you drop it.",
                    now,
                );
                self.age = 0.;
            }
            Event::Robbers if yes => {
                let sum = now.parish.is_robbed();
                let line = if sum == 0 {
                    "You've got nothing at all? Then God help you, because you're worse off than we are."
                } else {
                    "That wasn't so hard, was it? Now don't look round until you're out of the wood."
                };
                self.says(0, line, now);
            }
            Event::Robbers => {
                self.part = Part::Fights;
                self.age = 0.;
                self.down = true;
            }
            Event::Oath | Event::Wheel => {}
        }
    }

    /// He answers wherever he looks.
    pub fn answer(&self, id: usize, now: &Now) -> Option<Offer> {
        Some(Offer {
            at: now.view.eye + 0.02 * now.view.forward,
            reach: 1.,
            line: self.asks()?,
            id,
        })
    }
}

/// The wheel that comes off.
impl Happens {
    /// It lies there until somebody lifts the cart, or the driver has got it up
    /// with the prop. `ready` says that he is at the wheel, and `paid` that his
    /// guest need not lift.
    pub fn wheel(
        &mut self,
        cart: &mut Cart,
        (guide, ready, paid): (&str, bool, bool),
        now: &mut Now,
        frames: &[Frame],
    ) -> bool {
        self.age += now.dt;
        self.line -= now.dt;
        let place = lifting(cart);
        if let Some(lifts) = &mut self.lifts {
            if let Some(approach) = &mut lifts.approach {
                let there = approach.step(place[0], place[1], now, &frames[0]);
                match there {
                    Some(true) => lifts.approach = None,
                    Some(false) => self.lifts = None,
                    None => {}
                }
            } else {
                lifts.share = (lifts.share + now.dt / 0.9).min(1.);
            }
        }
        if !self.alone && self.age > ALONE && self.lifts.is_none() {
            self.alone = true;
            now.tell(
                guide,
                "Then I'll do it with the prop. It only takes me longer.",
            );
        }
        let lifted = self.lifts.as_ref().is_some_and(|it| it.share >= 1.);
        // Nobody lifts it before the driver is at the wheel.
        if ready && (lifted || self.alone) {
            let slow = if self.alone { 2.5 } else { 1. };
            cart.off = (cart.off - now.dt / (slow * RISES)).max(0.);
        } else if self.age < 2. {
            cart.off = (cart.off + now.dt / FALLS).min(1.);
        }
        if cart.off > 0. || self.age < 2. {
            return false;
        }
        if lifted {
            let line = if paid {
                now.parish.man.purse.add(parish::Purse::of(THANKS));
                "That's it, and here's a penny, so that nobody can say I'm mean. Up you get."
            } else {
                "That ought to hold until tonight, so up you get."
            };
            now.tell(guide, line);
        }
        self.leaves(now);
        true
    }

    /// What he can do about it, if he stands there.
    pub fn lift(&self, cart: &Cart, down: bool, id: usize) -> Option<Offer> {
        let free = down && self.lifts.is_none() && self.needs_the_driver();
        free.then(|| Offer {
            at: cart.side(false, -0.8, 0.6, 0.72),
            reach: NEAR,
            line: "Lift the cart",
            id,
        })
    }

    pub fn begins_to_lift(&mut self, cart: &Cart, now: &mut Now) {
        let [to, _] = lifting(cart);
        match Approach::find(now.floor, now.view.eye, to) {
            Some(approach) if now.at_peace() => {
                self.lifts = Some(Lifts {
                    approach: Some(approach),
                    share: 0.,
                });
            }
            _ => now.say("You cannot get a hold of it from here"),
        }
    }

    /// He goes there by himself.
    pub fn goes_to_lift(&self, [to, front]: [Vec2; 2]) -> Option<Way> {
        let approach = self.lifts.as_ref()?.approach.as_ref()?;
        Some(approach.way(to, front))
    }

    /// He lets go of it, for he wants to walk somewhere else.
    pub fn lets_it_lie(&mut self) {
        self.lifts = None;
    }

    /// His hands at the cart.
    pub fn helps(&self, cart: &Cart, walk: &Walk, frame: &mut Frame) {
        let Some(lifts) = self.lifts.as_ref().filter(|it| it.approach.is_none()) else {
            return;
        };
        let way = cart.way().extend(0.);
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
        walk.work(frame, trunk, hands);
    }
}

/// Where somebody stands to lift the cart behind the wheel that is off, and what
/// he has before him there.
pub(super) fn lifting(cart: &Cart) -> [Vec2; 2] {
    let left = cart.way().perp();
    [cart.side(false, -1.12, 1.02, 0.).truncate(), left]
}

/// Where the driver is at the wheel.
pub(super) fn at_the_wheel(cart: &Cart) -> Errand {
    let left = cart.way().perp();
    let to = cart.side(false, 0.02, 1.62, 0.).truncate();
    Errand {
        to: to.into(),
        near: 0.,
        pace: WALKS,
        post: Some(Stand {
            faces: left.into(),
            looks: cart.side(false, 0., 0.9, 0.7).into(),
            busy: true,
            touches: false,
            sits: false,
        }),
    }
}

/// The hands of the driver, on both sides of the rim, as high as his belt.
pub(super) fn holds_the_wheel(cart: &Cart, walk: &Walk, frame: &mut Frame) {
    let way = cart.way().extend(0.);
    let [_, wheel] = cart.wheels();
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
    walk.work(frame, trunk, hands);
}

/// The older journey.
impl Carrier {
    fn with(&self) -> With<'static> {
        With {
            guide: Some(&self.leg.guide),
            horse: None,
        }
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
                now.tell(&self.leg.guide, PIN);
            }
        }
        let Some(mut it) = self.happens.take() else {
            return;
        };
        let over = if it.what == Event::Wheel {
            let ready = self.guide_up <= 0. && self.is_at_the_wheel;
            let paid = now.parish.travels.is_some_and(|it| !it.works);
            let guide = &self.leg.guide;
            match &mut self.what {
                What::Cart(cart, _) => it.wheel(cart, (guide, ready, paid), now, frames),
                What::Boat(_) => true,
            }
        } else {
            let (middle, way) = (self.what.solids()[0].centre, self.what.way());
            let head = self.draws().map(|it| all[it].at() + 1.75 * way);
            let perches = [false, true].map(|guide| self.perch(guide, now.floor));
            let scene = Scene {
                posts: posts(perches, [middle, way, head.unwrap_or(middle + 4. * way)]),
                middle,
                way,
                down: matches!(self.he, Up::Away),
                with: self.with(),
            };
            it.goes_on(&scene, now, frames)
        };
        self.gets_down_for(&mut it, now);
        if over {
            now.parish.travels.iter_mut().for_each(|it| it.past = 1);
        } else {
            self.happens = Some(it);
        }
    }

    fn gets_down_for(&mut self, it: &mut Happens, now: &mut Now) {
        if it.takes_him_down() {
            self.he = Up::Waits;
            now.parish.travels.iter_mut().for_each(|it| it.up = false);
        }
    }

    /// Who has to be where from the next picture on, once.
    pub fn calls_out(&mut self) -> Vec<(String, [Vec2; 2])> {
        let happens = self.happens.as_mut();
        happens.map_or_else(Vec::new, Happens::calls_out)
    }

    /// He says yes or no to whoever stands there.
    pub(super) fn is_answered(&mut self, yes: bool, now: &mut Now) -> bool {
        let Some(mut it) = self.happens.take() else {
            return false;
        };
        let asks = it.is_answered(yes, self.with(), now);
        self.gets_down_for(&mut it, now);
        self.happens = Some(it);
        asks
    }

    fn cart(&self) -> Option<&Cart> {
        match &self.what {
            What::Cart(cart, _) => Some(cart),
            What::Boat(_) => None,
        }
    }

    pub(super) fn lifting(&self) -> [Vec2; 2] {
        self.cart().map_or([Vec2::ZERO, Vec2::Y], lifting)
    }

    pub(super) fn at_the_wheel(&self) -> Option<Errand> {
        let happens = self.happens.as_ref()?;
        let cart = self.cart().filter(|_| happens.needs_the_driver());
        cart.map(at_the_wheel)
    }

    pub(super) fn event_offers(&self, now: &Now) -> Vec<Offer> {
        let Some(it) = &self.happens else {
            return vec![];
        };
        let down = matches!(self.he, Up::Away);
        let lift = || it.lift(self.cart()?, down, LIFT);
        Vec::from_iter(it.answer(YES, now).or_else(lift))
    }

    pub(super) fn begins_to_lift(&mut self, now: &mut Now) {
        if let (Some(it), What::Cart(cart, _)) = (&mut self.happens, &self.what) {
            it.begins_to_lift(cart, now);
        }
    }

    pub(super) fn goes_to_lift(&self) -> Option<Way> {
        self.happens.as_ref()?.goes_to_lift(self.lift)
    }

    pub(super) fn lets_it_lie(&mut self) {
        self.happens.iter_mut().for_each(Happens::lets_it_lie);
    }

    /// Their hands at the cart and at the wheel.
    pub(super) fn helps(&self, walks: &[Arc<Walk>], frames: &mut [Frame]) {
        let Some((it, cart)) = self.happens.as_ref().zip(self.cart()) else {
            return;
        };
        it.helps(cart, &walks[0], &mut frames[0]);
        if self.is_at_the_wheel && self.guide_up <= 0. {
            holds_the_wheel(cart, &walks[self.guide], &mut frames[self.guide]);
        }
    }
}
