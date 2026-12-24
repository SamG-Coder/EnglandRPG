//! A long staff in the right hand of a man. While it bears him its foot stands
//! still on the ground, and it goes on together with his left foot, so once in
//! two steps. When he has turned or stopped he sets it down beside him again.
//! At a run he carries it at his side.
use super::*;
use crate::people::joint::{ARM, CHEST, limb};
use std::f32::consts::PI;

/// How long it is below and above the middle of the model, and how thick, in
/// metres. At a run his hand is at its balance.
pub(super) const HIGH: f32 = 1.10;
pub(super) const ABOVE: f32 = 0.75;
pub(super) const THICK: f32 = 0.016;
const BALANCE: f32 = -0.175;
/// He holds it so far below his shoulder, where a wrist stays straight.
const BELOW: f32 = 0.16;
/// Where its foot and his hand are while he stands: to the right of his
/// shoulder and ahead of it.
const HOME: Vec2 = Vec2::new(0.165, 0.30);
const HAND: Vec2 = Vec2::new(0.155, 0.38);
/// From the middle of him to his shoulder.
const BROAD: f32 = 0.185;
/// His hand goes along with so much of what its foot does, to the side and
/// ahead.
const ALONG: Vec2 = Vec2::new(0.3, 0.20);
/// As long as its foot is between these places his wrist bends by less than 35
/// degrees, and his leg does not go through it. It bends by 50 if the foot is
/// 0.7 m ahead.
const REACH: [Vec2; 2] = [Vec2::new(-0.03, -0.42), Vec2::new(0.38, 0.47)];
/// He sets it down where he will be so many seconds later.
const LEAD: f32 = 0.10;
/// Seconds that this takes at a walk and while he stands, and how high the foot
/// goes.
const GOES: f32 = 0.42;
const MOVES: f32 = 0.36;
const LIFT: f32 = 0.075;
/// Metres a second at which his left foot rests, at which it has left the
/// ground, at which he walks, and at which he runs and walks again.
const RESTS: f32 = 0.35;
const RISES: f32 = 0.75;
const WALKS: f32 = 0.3;
const RUNS: [f32; 2] = [2.6, 2.2];
/// It is so far from its place that it has to go on: while he stands, and
/// after he has stood for a while.
const OFF: f32 = 0.22;
const BESIDE: f32 = 0.10;
const WHILE: f32 = 0.5;
/// When he turns, the place that counts is the one in so many seconds.
const SOON: f32 = 0.10;
/// The part of its way after which it is settled where it lands.
const FIXED: f32 = 0.7;
/// It goes round him and not through his legs.
const ROUND: f32 = 0.34;
/// Seconds until he has it at his side for a run.
const CHANGES: f32 = 0.35;
/// His hand at a run, as his shoulder sees it, how far it goes to and fro, and
/// which way the staff points.
const HANGS: Vec3 = Vec3::new(-0.135, -0.24, -0.44);
const SWAYS: f32 = 0.09;
const LEVEL: Vec3 = Vec3::new(0.05, -0.96, 0.27);
/// Where his forearm comes from, beside his shoulder and behind it, and where
/// his elbow wants to be, as his chest sees it.
const FOREARM: Vec2 = Vec2::new(0.085, -0.05);
const ELBOW: Vec3 = Vec3::new(-0.35, 0.45, -0.85);
/// Seconds of a step, and those in which half of a change of his pace counts.
const TICK: f32 = 1. / RATE;
const EVENS: f32 = 0.08;

fn smooth(t: f32) -> f32 {
    t * t * (3. - 2. * t)
}

/// The right shoulder of a man, as he sees it, the way before it, and how far
/// above the middle of the staff he holds that.
#[derive(Clone, Copy, Debug)]
pub(super) struct Shoulder {
    at: Vec3,
    front: Vec2,
    pub grip: f32,
}

impl Shoulder {
    pub fn of(walk: &Walk, frame: &Frame) -> Self {
        let own = walk.right_arm()[0];
        let front = frame.joints[CHEST].rotation * Vec3::NEG_Y;
        Self {
            at: frame.joints[limb(0) + ARM].point(own),
            front: front.truncate().normalize_or(Vec2::NEG_Y),
            grip: own.z - BELOW - HIGH,
        }
    }

    /// A place so far to the right of it and ahead.
    pub fn beside(&self, place: Vec2) -> Vec2 {
        self.at.truncate() - self.front.perp() * place.x + self.front * place.y
    }

    fn place(&self, at: Vec2) -> Vec2 {
        let way = at - self.at.truncate();
        Vec2::new(-way.dot(self.front.perp()), way.dot(self.front))
    }

    /// His hand on a staff whose foot is there, as he sees it.
    fn holds(&self, foot: Vec3) -> Held {
        let place = self.place(foot.truncate()).clamp(REACH[0], REACH[1]);
        let hand = self.beside(HAND + ALONG * (place - HOME));
        let long = HIGH + self.grip;
        let up = long * long - hand.distance_squared(foot.truncate());
        let up = foot.z + up.max(0.5 * long * long).sqrt();
        self.grasp(foot, hand.extend(up))
    }

    /// His hand on a staff whose foot is there, as he sees it, and which leads
    /// up through this point.
    pub fn grasp(&self, foot: Vec3, through: Vec3) -> Held {
        let along = (through - foot).normalize();
        let hand = foot + along * (HIGH + self.grip);
        let palm = Vec3::Z.cross((hand.truncate() - self.beside(FOREARM)).extend(0.));
        Held {
            thing: Rigid {
                rotation: facing(along, palm),
                offset: foot + along * HIGH,
            },
            at: self.grip,
            round: 0.,
            elbow: ELBOW,
            share: 1.,
        }
    }
}

/// From one hold to another.
pub(super) fn between(from: Held, to: Held, share: f32) -> Held {
    let hand = |it: Held| it.thing.point(Vec3::Z * it.at);
    let rotation = from.thing.rotation.slerp(to.thing.rotation, share);
    let at = from.at + (to.at - from.at) * share;
    Held {
        thing: Rigid {
            rotation,
            offset: hand(from).lerp(hand(to), share) - rotation * Vec3::Z * at,
        },
        at,
        round: 0.,
        elbow: from.elbow.lerp(to.elbow, share),
        share: from.share + (to.share - from.share) * share,
    }
}

#[derive(Clone, Copy, Debug)]
enum Foot {
    Stands(Vec2),
    /// It has been on its way for so many seconds, of so many: from where he saw
    /// it when he took it up to there on the ground.
    Goes([Vec2; 2], f32, f32),
}

/// What the staff needs to know of him: where he is, where he looks, and
/// where his feet are, the left one first.
#[derive(Clone, Copy, Debug)]
struct Man {
    at: Vec2,
    front: Vec2,
    feet: [Vec2; 2],
}

impl Man {
    fn of(frame: &Frame) -> Self {
        let front = frame.facing.unwrap_or(Quat::IDENTITY) * Vec3::NEG_Y;
        Self {
            at: frame.root.truncate(),
            front: front.truncate().normalize_or(Vec2::NEG_Y),
            feet: frame.foot_centres().map(Vec3::truncate),
        }
    }

    fn towards(self, to: Self, t: f32) -> Self {
        Self {
            at: self.at.lerp(to.at, t),
            front: self.front.lerp(to.front, t).normalize_or(to.front),
            feet: [0, 1].map(|i| self.feet[i].lerp(to.feet[i], t)),
        }
    }

    /// The same man after he has turned by so many radians.
    fn turned(self, by: f32) -> Self {
        let front = Vec2::from_angle(by).rotate(self.front);
        Self { front, ..self }
    }

    /// The place of the staff beside him.
    fn home(self) -> Vec2 {
        self.at - self.front.perp() * (HOME.x + BROAD) + self.front * HOME.y
    }

    /// Where he sees that place: radians from his front to his right, and how
    /// far away.
    fn sees(self, at: Vec2) -> Vec2 {
        let way = at - self.at;
        let right = -way.dot(self.front.perp());
        Vec2::new(right.atan2(way.dot(self.front)), way.length())
    }

    /// The place that he sees there.
    fn finds(self, seen: Vec2) -> Vec2 {
        self.at + Vec2::from_angle(-seen.x).rotate(self.front) * seen.y
    }

    /// He can hold it well while its foot is there.
    fn reaches(self, at: Vec2) -> bool {
        let way = at - self.at;
        let place = Vec2::new(-way.dot(self.front.perp()) - BROAD, way.dot(self.front));
        place == place.clamp(REACH[0], REACH[1])
    }
}

#[derive(Clone, Debug)]
pub(super) struct Staff {
    foot: Foot,
    last: Man,
    /// The part of a step that is done already.
    ahead: f32,
    velocity: Vec2,
    /// Radians a second that he turns, and the same more evenly.
    turns: f32,
    round: f32,
    /// His left foot is on the ground.
    rests: bool,
    /// So many seconds he has stood away from it.
    waits: f32,
    runs: bool,
    /// How far he has it at his side, up to one.
    carried: f32,
    /// It has just been set down.
    pub set: bool,
}

impl Staff {
    /// He stands there and has it beside him.
    pub fn beside(frame: &Frame) -> Self {
        let man = Man::of(frame);
        Self {
            foot: Foot::Stands(man.home()),
            last: man,
            ahead: 0.,
            velocity: Vec2::ZERO,
            turns: 0.,
            round: 0.,
            rests: true,
            waits: 0.,
            runs: false,
            carried: 0.,
            set: false,
        }
    }

    /// How he has it who only stands there.
    pub fn at_rest(walk: &Walk, frame: &Frame, ground: impl Fn(Vec2) -> f32) -> Held {
        Self::beside(frame).step(walk, frame, 0., ground)
    }

    /// Where it is set down, if that is so many seconds from now.
    fn lands(&self, man: Man, left: f32) -> Vec2 {
        let round = self.round * left.min(SOON);
        man.turned(round).home() + self.velocity * (LEAD + left)
    }

    fn tick(&mut self, man: Man, velocity: Vec2, left: f32) {
        let evens = 1. - (-TICK / EVENS).exp();
        self.velocity += (velocity - self.velocity) * evens;
        self.round += (self.turns - self.round) * evens;
        let speed = self.velocity.length();
        let [starts, stops] = RUNS;
        self.runs = speed > if self.runs { stops } else { starts };
        let way = if self.runs { TICK } else { -TICK };
        self.carried = (self.carried + way / CHANGES).clamp(0., 1.);
        if self.runs && self.carried >= 1. {
            // It comes down from his side later.
            self.foot = Foot::Goes([man.sees(man.home()), self.lands(man, GOES)], 0., GOES);
        }
        let steps = self.rests && left > RISES;
        self.rests = left < if self.rests { RISES } else { RESTS };
        self.foot = match self.foot {
            Foot::Stands(at) => {
                // He takes it along before a quick turn bends his wrist.
                let soon = man.turned(self.turns * SOON);
                let off = at.distance(soon.home());
                let walks = speed > WALKS;
                self.waits = if walks || off < BESIDE {
                    0.
                } else {
                    self.waits + TICK
                };
                if walks && (steps || !man.reaches(at) || !soon.reaches(at)) {
                    Foot::Goes([man.sees(at), self.lands(man, GOES)], 0., GOES)
                } else if !walks && (off > OFF || self.waits > WHILE) {
                    self.waits = 0.;
                    Foot::Goes([man.sees(at), self.lands(man, MOVES)], 0., MOVES)
                } else {
                    self.foot
                }
            }
            Foot::Goes([from, to], t, lasts) if t + TICK < lasts => {
                let t = t + TICK;
                // Shortly before the end the place is fixed.
                let to = if t < FIXED * lasts {
                    self.lands(man, lasts - t)
                } else {
                    to
                };
                Foot::Goes([from, to], t, lasts)
            }
            Foot::Goes([_, to], ..) => {
                self.set |= self.carried < 0.5;
                Foot::Stands(to)
            }
        };
    }

    /// Where its foot is over the ground, how high, and how free of it, up to
    /// one.
    fn foot(&self, man: Man) -> (Vec2, f32, f32) {
        match self.foot {
            Foot::Stands(at) => (at, 0., 0.),
            Foot::Goes([from, to], t, lasts) => {
                let part = ((t + self.ahead * TICK) / lasts).min(1.);
                let to = man.sees(to);
                let mut at = from.lerp(to, smooth(part));
                // Where it lands it may be nearer to him.
                at.y = at.y.max(ROUND.min(from.y).min(to.y));
                let free = smooth((6. * part).min(4. * (1. - part)).min(1.));
                (man.finds(at), LIFT * (PI * part).sin(), free)
            }
        }
    }

    /// The time of one picture passes. Returns the staff and his hand on it as
    /// he sees them. The frame stays as it is.
    pub fn step(
        &mut self,
        walk: &Walk,
        frame: &Frame,
        dt: f32,
        ground: impl Fn(Vec2) -> f32,
    ) -> Held {
        let (from, to) = (self.last, Man::of(frame));
        self.set = false;
        if from.at.distance(to.at) > dt * 8. + 0.3 {
            *self = Self::beside(frame);
        } else if dt > 0. {
            let velocity = (to.at - from.at) / dt;
            self.turns = from.front.angle_to(to.front) / dt;
            let left = to.feet[0].distance(from.feet[0]) / dt;
            let (start, reached) = (self.ahead, self.ahead + dt / TICK);
            let whole = (reached + 1e-3).floor();
            for k in 1..=whole as u32 {
                let t = ((k as f32 - start) / (reached - start)).min(1.);
                self.tick(from.towards(to, t), velocity, left);
            }
            self.ahead = (reached - whole).max(0.);
        }
        self.last = to;

        let (at, high, free) = self.foot(to);
        let mut foot = seen(frame, Rigid::moved(at.extend(ground(at) + high))).offset;
        let shoulder = Shoulder::of(walk, frame);
        // In the air it stays where his wrist is easy.
        let place = shoulder.place(foot.truncate());
        let easy = shoulder.beside(place.clamp(REACH[0], REACH[1]));
        foot = foot.lerp(easy.extend(foot.z), free);
        let held = shoulder.holds(foot);
        // At a run it hangs at his side and goes to and fro with his left foot.
        let apart = (to.feet[0] - to.feet[1]).dot(to.front) / 0.7;
        let hand = shoulder.at + HANGS - Vec3::Y * SWAYS * apart.clamp(-1., 1.);
        let along = LEVEL.normalize();
        let runs = Held {
            thing: Rigid {
                rotation: facing(along, Vec3::X),
                offset: hand - along * BALANCE,
            },
            at: BALANCE,
            ..held
        };
        between(held, runs, smooth(self.carried))
    }
}
