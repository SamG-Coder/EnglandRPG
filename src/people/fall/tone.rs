//! What the muscles still do while a man goes down. Each joint has slack
//! tissue that never stops, and a firm hold that fades by group and by
//! cause. A man with his senses also reaches for the ground.
use super::super::{Frame, Locomotion, Rigid, Walk, ramp, skeleton::*, stride::side};
use super::body::{PARTS, Remnant, State, hand_side};
use super::contact::{Ground, clearance};
use super::dynamics::{Drive, Motion, STEP};
use super::limits::{self, Slack};
use super::pose::Skin;
use super::score::{Key, Score, Shape, attitude};
use glam::{Mat3, Quat, Vec2, Vec3};
use std::sync::Arc;

/// Why he goes down. It decides which joints fail first, whether the
/// hands come out and whether he can get up again.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) enum Cause {
    /// A blow that ends the fight. He folds around it.
    Blow,
    /// Struck senseless. Everything lets go at once.
    Head,
    /// One leg no longer carries: 0 for the wearer's right, 1 for the left.
    Leg(usize),
    /// Slow weakening. He sinks to his knees, then lies down.
    Weakness,
    /// Balance lost with the senses whole. The hands go out first.
    Stumble,
}

/// Moving and dry resistance of the tissue, then the pull of a slack
/// joint towards ease.
const TISSUE: [[f32; 3]; 13] = [
    [0., 0., 0.],
    [10., 2.4, 90.],
    [9., 2.4, 95.],
    [1.0, 0.35, 7.],
    [0.8, 0.28, 5.],
    [2.2, 0.6, 35.],
    [1.2, 0.5, 4.],
    [0.42, 0.2, 2.2],
    [0.07, 0.03, 0.5],
    [2.8, 1.0, 12.],
    [1.1, 0.45, 7.],
    [0.4, 0.18, 7.],
    [0.12, 0.05, 2.],
];

/// Spring and greatest torque of a braced joint.
const FIRM: [[f32; 2]; 13] = [
    [0., 0.],
    [420., 210.],
    [360., 180.],
    [60., 30.],
    [45., 22.],
    [120., 60.],
    [70., 50.],
    [50., 45.],
    [9., 9.],
    [500., 230.],
    [450., 230.],
    [300., 140.],
    [30., 20.],
];

pub(super) fn kind(part: usize) -> usize {
    if part < 5 { part } else { 5 + (part - 5) % 8 }
}

/// A turn of a ball joint: swing forward, swing outward, twist outward.
pub(super) fn ball(part: usize, forward: f32, out: f32, twist: f32) -> Quat {
    let s = hand_side(part);
    let up = if part < 5 { 1. } else { -1. };
    Quat::from_scaled_axis(Vec3::new(up * forward, up * s * out, 0.))
        * Quat::from_rotation_z(s * twist)
}

/// Joints of a body with no effort in it. The leg that gave first falls
/// open, so a limp man does not balance on his two knees.
pub(super) fn ease(first: &State, lead: usize) -> State {
    let mut s = first.clone();
    for i in 1..PARTS {
        match kind(i) {
            WAIST => s.turn[i] = ball(i, 0.05, 0., 0.),
            CHEST => s.turn[i] = ball(i, 0.06, 0., 0.),
            NECK => s.turn[i] = ball(i, 0.08, 0., 0.),
            HEAD => s.turn[i] = ball(i, 0.02, 0., 0.),
            k => match k - 5 {
                ARM => s.turn[i] = ball(i, 0.15, 0.32, -0.25),
                THIGH if i / 13 == lead => s.turn[i] = ball(i, 0.26, 0.26, 0.45),
                THIGH => s.turn[i] = ball(i, 0.18, 0.06, 0.18),
                CLAVICLE => s.angle[i] = [0., 0.02],
                FOREARM => s.angle[i] = [0.42, 0.35],
                HAND => s.angle[i] = [0.18, 0.],
                SHIN => s.angle[i] = [0.28, 0.],
                FOOT => s.angle[i] = [0.42, 0.10],
                _ => s.angle[i] = [0., 0.],
            },
        }
    }
    s
}

pub(super) fn mix(a: &State, b: &State, t: f32) -> State {
    State {
        at: std::array::from_fn(|i| a.at[i].lerp(b.at[i], t)),
        turn: std::array::from_fn(|i| a.turn[i].slerp(b.turn[i], t)),
        angle: std::array::from_fn(|i| {
            std::array::from_fn(|k| a.angle[i][k] + (b.angle[i][k] - a.angle[i][k]) * t)
        }),
    }
}

/// How much of the hands and the senses shows in the drawn body.
#[derive(Clone, Copy, Debug)]
pub(super) struct Show {
    pub grasp: [f32; 2],
    pub open: [f32; 2],
    pub awake: f32,
}

#[derive(Debug)]
enum Stage {
    Down,
    Rise(Box<Rise>),
}

/// A man getting up.
#[derive(Debug)]
struct Rise {
    from: f32,
    score: Score,
    /// Latest aim of the movement.
    goal: State,
    /// Heading he takes, and the ground under him once he stands.
    yaw: f32,
    centre: Vec3,
    /// Origin of the actor and share of his turn, at the last two ticks.
    track: [(Vec3, f32); 2],
    /// Origin at the start and the end of the last key.
    close: Option<[Vec3; 2]>,
    /// What the solid joints cannot express of the gait's stance.
    rest: Option<Remnant>,
    /// How deep the soles of that stance are in the ground.
    sunk: f32,
}

pub(super) struct Plan {
    pub cause: Cause,
    first: State,
    ease: State,
    /// His gait, once he has been told to get up as soon as he can.
    pub rise: Option<Arc<Walk>>,
    /// Way of the fall along the ground, and the man's own front.
    way: Vec3,
    front: Vec3,
    /// The knee that goes first.
    lead: usize,
    /// Time of the first landing of the trunk.
    landed: Option<f32>,
    /// Time since then without much movement or effort.
    slowed: f32,
    /// The firmest hold any joint still has.
    effort: f32,
    stage: Stage,
    /// The rise is over, and the last frame of it has been drawn.
    up: bool,
    held: bool,
    /// He is free to move his legs past each other.
    pub untangle: bool,
    /// He was senseless and opens his eyes.
    pub wakes: bool,
    /// Share of the usual time in which he gets up.
    pub haste: f32,
    /// This hand does not let go of what it has.
    pub holds: Option<usize>,
    kneel: Option<Score>,
    fit: Slack,
    /// A loose limb has no muscle to hold it.
    slack: bool,
    pub show: Show,
}

impl Plan {
    pub fn new(cause: Cause, motion: &Motion, way: Vec3) -> Self {
        let place = &motion.work.place;
        let front = (place[PELVIS].rotation * Vec3::NEG_Y)
            .with_z(0.)
            .normalize_or(Vec3::NEG_Y);
        let way = way.with_z(0.).normalize_or(front);
        let right = front.cross(Vec3::Z);
        let lead = match cause {
            Cause::Leg(i) => i.min(1),
            // The leg on the far side of the blow takes the weight.
            _ => usize::from(way.dot(right) < 0.),
        };
        let ease = ease(&motion.state, lead);
        let kneel = (cause == Cause::Weakness).then(|| kneel(motion, &ease, front, lead));
        Self {
            cause,
            ease,
            rise: None,
            first: motion.state.clone(),
            way,
            front,
            lead,
            landed: None,
            slowed: 0.,
            effort: 0.,
            stage: Stage::Down,
            up: false,
            held: false,
            untangle: false,
            wakes: false,
            haste: 1.,
            holds: None,
            kneel,
            fit: Slack::none(),
            slack: false,
            show: Show {
                grasp: [1.; 2],
                open: [0.; 2],
                awake: 1.,
            },
        }
    }

    /// The same joints without any effort, for a limb cut from the body.
    pub fn limp(&self, motion: &Motion) -> Self {
        Self {
            cause: Cause::Head,
            first: motion.state.clone(),
            ease: self.ease.clone(),
            rise: None,
            landed: None,
            slowed: 0.,
            effort: 0.,
            stage: Stage::Down,
            up: false,
            held: false,
            untangle: false,
            wakes: false,
            haste: 1.,
            holds: None,
            kneel: None,
            fit: Slack::none(),
            slack: true,
            ..*self
        }
    }

    /// Back on his feet, with nothing left for the solver to do.
    pub fn up(&self) -> bool {
        self.up
    }

    /// A man about to get up does not go to sleep first, nor one who still
    /// holds up his head.
    pub fn may_rest(&self) -> bool {
        self.rise.is_none() && self.effort < 0.05
    }

    /// Share of the pose that the deliberate movement has taken over, and
    /// the joints it wants. The last key is the ready stance itself, so
    /// the gait can carry on from it without a jump.
    pub fn finish(&self, t: f32) -> Option<(f32, &State)> {
        match &self.stage {
            Stage::Rise(r) => Some((
                ramp(r.score.end() - 0.60, r.score.end(), t - r.from),
                &r.goal,
            )),
            Stage::Down => None,
        }
    }

    /// How deep his soles are when he stands again.
    pub fn sunk(&self) -> f32 {
        match &self.stage {
            Stage::Rise(r) => r.sunk,
            Stage::Down => 0.,
        }
    }

    /// The actor's origin while he gets up, his heading once he stands
    /// and how much of that turn is done. `t` runs through the last tick.
    pub fn home(&self, t: f32) -> Option<(Vec3, f32, f32)> {
        match &self.stage {
            Stage::Rise(r) => {
                let [(a, x), (b, y)] = r.track;
                if t == 1. {
                    return Some((b, r.yaw, y));
                }
                Some((a.lerp(b, t), r.yaw, x + (y - x) * t))
            }
            Stage::Down => None,
        }
    }

    /// The odd offsets of the last key, handed over once.
    pub fn odd(&mut self) -> Option<Remnant> {
        match &mut self.stage {
            Stage::Rise(r) => r.rest.take(),
            Stage::Down => None,
        }
    }

    /// Nothing moves on from here.
    pub fn hold(&mut self) {
        if let Stage::Rise(r) = &mut self.stage {
            r.track[0] = r.track[1];
            self.held = true;
        }
    }

    /// He has come down and hardly moves any more.
    pub fn settled(&self, t: f32, m: &Motion) -> bool {
        self.landed.is_some_and(|landed| t - landed > 0.30) && slow(m, 0.9)
    }

    /// He lies on the ground already and begins to get up at once.
    pub fn lies(&mut self) {
        self.landed = Some(-1.);
    }

    /// Seconds until he stands, once he has begun to get up.
    pub fn left(&self, t: f32) -> Option<f32> {
        match &self.stage {
            Stage::Rise(r) => Some((r.from + r.score.end() - t).max(0.)),
            Stage::Down => None,
        }
    }

    /// Ground under a man who stands again, and his heading.
    pub fn standing(&self) -> Option<(Vec3, f32)> {
        match &self.stage {
            Stage::Rise(r) if self.held => Some((r.centre, r.yaw)),
            _ => None,
        }
    }

    pub fn drive(&mut self, t: f32, m: &Motion, skin: &Skin, ground: &impl Ground) -> Drive {
        let fade = |a: f32, b: f32| 1. - ramp(a, b, t);
        let mut tone = [0.; PARTS];
        let mut target = self.first.clone();
        let mut lift = [[0.; 2]; 2];
        let (lead, other) = (limb(self.lead), limb(1 - self.lead));
        // A man on his hands and knees gives in after a moment as well. One
        // with a dead leg lets himself down once his hands carry him.
        let kneels = self.cause != Cause::Weakness && t > 1.5;
        let caught = matches!(self.cause, Cause::Leg(_)) && on_hands(m) > 150.;
        if self.landed.is_none() && (kneels || caught || trunk_down(m)) {
            self.landed = Some(t);
        }
        let since = self.landed.map_or(0., |l| t - l);
        // A tumbling body stays loose. One that slows down comes to rest,
        // but his joints have time to give way first.
        let tumble = m.work.drift[CHEST].length() + 0.3 * m.work.spin[CHEST].length();
        let lull = ramp(1.6, 0.5, tumble);
        if self.landed.is_some() {
            self.slowed += lull * (1. - self.effort).max(0.) * STEP;
        }
        let slowed = self.slowed;
        let mut calm = ramp(0.15, 1.0, slowed) * lull;
        let mut cling = ramp(0.5, 2.2, since) + 1.2 * (since - 2.2).max(0.);
        let opens = fade(0.02, 0.30);
        self.show.grasp = [0, 1].map(|n| if self.holds == Some(n) { 1. } else { opens });
        if self.slack {
            self.show.awake = 0.;
            let mut d = self.blend(m, &target, &tone, ramp(0.3, 1.5, t));
            d.cling = ramp(0.5, 2.2, t);
            return d;
        }
        match self.cause {
            Cause::Head => {
                self.show.awake = fade(0., 0.12);
                // His legs buckle at once. One knee gives before the other
                // and bends further, and his spine sags to that side. So he
                // turns as he drops and topples clear of his own feet, his
                // trunk leading the way he goes.
                let hip = 0.25 + 0.15 * self.way.dot(self.front);
                for (k, late, long, more) in [(lead, 0., 0.14, 1.5), (other, 0.10, 0.24, 0.5)] {
                    let bend = more * ramp(late, late + 0.12, t);
                    let thigh = &mut target.turn[k + THIGH];
                    *thigh = (ball(k + THIGH, hip * bend, 0., 0.) * *thigh).normalize();
                    target.angle[k + SHIN][0] += 0.35 * bend;
                    tone[k + SHIN] = fade(late, late + long);
                    tone[k + THIGH] = fade(late + 0.03, late + long + 0.06);
                    tone[k + FOOT] = fade(late + 0.06, late + long + 0.10);
                }
                let lean = 0.15 * side(self.lead) * ramp(0., 0.15, t);
                for i in [WAIST, CHEST] {
                    target.turn[i] = (ball(i, 0., lean, 0.) * target.turn[i]).normalize();
                }
                tone[WAIST] = fade(0.04, 0.34);
                tone[CHEST] = fade(0.04, 0.38);
                tone[NECK] = fade(0., 0.08);
                tone[HEAD] = fade(0., 0.08);
                for k in [limb(0), limb(1)] {
                    tone[k + CLAVICLE] = fade(0., 0.3);
                    tone[k + ARM] = fade(0., 0.18);
                    tone[k + FOREARM] = fade(0., 0.16);
                    tone[k + HAND] = fade(0., 0.12);
                }
            }
            Cause::Blow => {
                self.show.awake = fade(0.6, 1.3);
                for (k, late) in [(lead, 0.), (other, 0.10)] {
                    let bend = ramp(0.06 + late, 0.34 + late, t);
                    target.turn[k + THIGH] =
                        target.turn[k + THIGH].slerp(ball(k + THIGH, 0.75, 0.16, 0.2), bend);
                    target.angle[k + SHIN][0] += (1.75 - target.angle[k + SHIN][0]) * bend;
                    tone[k + SHIN] = 0.16 * fade(0.9, 1.5) + 0.84 * fade(0.10 + late, 0.34 + late);
                    tone[k + THIGH] = 0.10 * fade(0.9, 1.5) + 0.90 * fade(0.12 + late, 0.45 + late);
                    tone[k + FOOT] = fade(0.10 + late, 0.42 + late);
                }
                // He folds around the wound and holds it, and leans to the
                // side he goes down on. A limp man bent straight ahead
                // would stay on his knees and his forehead.
                let (fold, lean) = (ramp(0.03, 0.22, t), 0.15 * side(self.lead));
                for i in [WAIST, CHEST] {
                    target.turn[i] = self.first.turn[i].slerp(ball(i, 0.34, lean, 0.), fold);
                }
                target.turn[NECK] = self.first.turn[NECK].slerp(ball(NECK, 0.35, 0., 0.), fold);
                tone[WAIST] = 0.8 * fade(0.45, 1.1);
                tone[CHEST] = 0.8 * fade(0.45, 1.1);
                tone[NECK] = 0.8 * fade(0.4, 1.0);
                tone[HEAD] = 0.6 * fade(0.4, 1.0);
                for n in 0..2 {
                    let k = limb(n);
                    let hold = Vec3::new(0.07 * side(n), -0.19, 1.13);
                    let goal = m.work.place[WAIST].point(hold);
                    let out = m.work.place[CHEST].rotation * Vec3::new(side(n), 0.35, 0.);
                    let (turn, bend) = reach(m, n, goal, out);
                    let on = ramp(0.06, 0.30, t);
                    target.turn[k + ARM] = target.turn[k + ARM].slerp(turn, on);
                    for (a, b) in target.angle[k + FOREARM].iter_mut().zip([bend, 0.2]) {
                        *a += (b - *a) * on;
                    }
                    tone[k + CLAVICLE] = 0.7 * fade(0.5, 1.2);
                    tone[k + ARM] = 0.75 * fade(0.55, 1.2);
                    tone[k + FOREARM] = 0.8 * fade(0.55, 1.2);
                    tone[k + HAND] = 0.7 * fade(0.5, 1.2);
                }
            }
            Cause::Leg(_) => {
                self.show.awake = 1.;
                // The hurt leg gives at once. The sound one holds for a
                // moment, so he turns over it before it folds as well.
                let spent = 1. - ramp(0.05, 0.60, since);
                tone[lead + SHIN] = fade(0., 0.09);
                tone[lead + THIGH] = 0.80 * fade(0.02, 0.16) + 0.20 * fade(0.3, 1.0) * spent;
                tone[lead + FOOT] = fade(0.02, 0.16);
                let bend = ramp(0.26, 0.62, t);
                target.turn[other + THIGH] =
                    self.first.turn[other + THIGH].slerp(ball(other + THIGH, 0.85, 0.2, 0.2), bend);
                target.angle[other + SHIN][0] += (1.05 - target.angle[other + SHIN][0]) * bend;
                tone[other + SHIN] = (0.22 + 0.78 * fade(0.26, 0.60)) * spent;
                tone[other + THIGH] = (0.25 + 0.75 * fade(0.26, 0.64)) * spent;
                tone[other + FOOT] = (0.25 + 0.75 * fade(0.24, 0.6)) * spent;
                let late = 1. - ramp(0.40, 1.5, since);
                self.arms_out(t, late, m, ground, &mut target, &mut tone);
                for (i, a) in [(WAIST, 0.16), (CHEST, 0.12), (NECK, 0.16), (HEAD, 0.10)] {
                    target.turn[i] = target.turn[i].slerp(ball(i, a, 0., 0.), ramp(0.05, 0.4, t));
                    tone[i] = 0.75 * late;
                }
            }
            Cause::Weakness => {
                self.show.awake = fade(1.2, 3.0);
                if let Some(score) = &mut self.kneel {
                    target = score.at(t, &m.body, &m.work.place, ground);
                }
                let legs = 0.25 * fade(2.6, 3.4) + 0.65 * fade(1.8, 2.8);
                let trunk = 0.18 * fade(2.6, 3.4) + 0.42 * fade(1.35, 2.35);
                for k in [limb(0), limb(1)] {
                    tone[k + SHIN] = legs;
                    tone[k + THIGH] = legs;
                    tone[k + FOOT] = legs;
                    tone[k + TOE] = legs;
                    tone[k + CLAVICLE] = trunk;
                    tone[k + ARM] = 0.6 * trunk;
                    tone[k + FOREARM] = 0.6 * trunk;
                    tone[k + HAND] = 0.5 * trunk;
                }
                tone[WAIST] = trunk;
                tone[CHEST] = trunk;
                tone[NECK] = 0.6 * trunk;
                tone[HEAD] = 0.6 * trunk;
                // The last of his strength lets him down on his side.
                let hold = fade(2.0, 2.8);
                let tip = fade(2.2, 3.0);
                lift = [[9000. * hold, 900. * hold], [700. * tip, 170. * tip]];
            }
            Cause::Stumble => {
                if self.wakes {
                    self.show.awake = ramp(0.05, 0.45, t);
                }
                if self.rise.is_some() && matches!(self.stage, Stage::Down) {
                    let settled = self.landed.is_some() && since > 0.35 && slow(m, 0.9);
                    if settled || t > 2.2 {
                        self.untangle = true;
                        let (mut score, yaw) = rise(m, &self.ease, self.lead, self.holds);
                        score.hurry(self.haste);
                        if let Some(walk) = &self.rise {
                            // Would he stand up into a wall or somebody? Then
                            // he moves away on his hands and knees.
                            let to = score.play(&m.body, &m.work.place, ground);
                            let foot = foot(&to, self.lead);
                            let stand = stance(walk, skin, m, yaw, foot, ground);
                            let aside = stand.aside(m, ground);
                            if aside != Vec2::ZERO || m.contacts.walled() {
                                score.aside(aside);
                            }
                        }
                        self.stage = Stage::Rise(Box::new(Rise {
                            from: t,
                            score,
                            goal: m.state.clone(),
                            yaw,
                            centre: Vec3::ZERO,
                            track: [(Vec3::ZERO, 0.); 2],
                            close: None,
                            rest: None,
                            sunk: 0.,
                        }));
                    }
                }
                match &mut self.stage {
                    Stage::Down => {
                        let along = self.way.dot(self.front);
                        let on = ramp(0.08, 0.40, t);
                        // Left on the ground, he lies easy after a moment.
                        let late = if self.rise.is_some() {
                            calm = 0.;
                            cling = 0.;
                            1.
                        } else {
                            1. - ramp(0.5, 1.5, since)
                        };
                        let back = (-along).max(0.);
                        for k in [lead, other] {
                            let hip = 0.75 + 0.55 * back;
                            target.turn[k + THIGH] =
                                target.turn[k + THIGH].slerp(ball(k + THIGH, hip, 0.22, 0.20), on);
                            target.angle[k + SHIN][0] += (1.30 - target.angle[k + SHIN][0]) * on;
                            tone[k + THIGH] = (0.35 + 0.65 * fade(0.10, 0.40)) * late;
                            tone[k + SHIN] = (0.30 + 0.70 * fade(0.08, 0.36)) * late;
                            tone[k + FOOT] = (0.35 + 0.65 * fade(0.10, 0.40)) * late;
                            tone[k + TOE] = 0.5 * late;
                        }
                        for (i, a) in [
                            (WAIST, 0.10 + 0.30 * back),
                            (CHEST, 0.08 + 0.26 * back),
                            (NECK, -0.22 + 0.67 * back),
                            (HEAD, -0.15 + 0.45 * back),
                        ] {
                            target.turn[i] = target.turn[i].slerp(ball(i, a, 0., 0.), on);
                            tone[i] = 0.9 * late;
                        }
                        self.arms_out(t, late, m, ground, &mut target, &mut tone);
                    }
                    Stage::Rise(r) => {
                        let now = t - r.from;
                        if let Some(walk) = &self.rise {
                            r.follow(now, m, skin, walk, self.lead, ground);
                        }
                        target = r.score.at(now, &m.body, &m.work.place, ground);
                        r.goal = target.clone();
                        tone = [1.; PARTS];
                        // The back lifts the trunk, the arms and the head.
                        (tone[WAIST], tone[CHEST]) = (2.4, 2.4);
                        let on = ramp(0., 0.5, now);
                        lift = [[16000. * on, 1500. * on], [2600. * on, 420. * on]];
                        for n in 0..2 {
                            self.show.open[n] *= 1. - ramp(0.9, 1.5, now);
                        }
                        self.up = now >= r.score.end();
                    }
                }
            }
        }
        // A man with his senses does not stay folded over his knees.
        if matches!(self.cause, Cause::Leg(_) | Cause::Stumble) && self.rise.is_none() {
            let [chest, hips] = [CHEST, PELVIS].map(|i| height(m, i, ground));
            let low = ramp(0.28, 0.44, chest) * ramp(0.80, 0.62, chest) * ramp(0.68, 0.54, hips);
            let on = low * ramp(0.5, 1.1, since) * ramp(2.8, 2.2, since);
            for (i, hold) in [
                (WAIST, 0.8),
                (CHEST, 0.8),
                (lead + THIGH, 0.45),
                (lead + SHIN, 0.4),
                (other + THIGH, 0.45),
                (other + SHIN, 0.4),
            ] {
                target.turn[i] = target.turn[i].slerp(self.ease.turn[i], on);
                target.angle[i][0] += (self.ease.angle[i][0] - target.angle[i][0]) * on;
                tone[i] = tone[i].max(hold * on);
            }
            calm *= 1. - on;
        }
        if matches!(self.stage, Stage::Rise(_)) {
            (calm, cling) = (0., 0.);
        }
        self.effort = tone.iter().fold(0., |a, b| a.max(*b));
        let mut d = self.blend(m, &target, &tone, calm);
        // Whatever still creeps after a while is brought to a stop.
        let set = 1. + 1.5 * (slowed - 1.2).clamp(0., 4.) * calm;
        for (_, drag) in d.drag.iter_mut().enumerate().filter(|x| !hangs(x.0)) {
            *drag *= set;
        }
        d.lift = lift[0];
        d.level = lift[1];
        d.cling = cling;
        d
    }

    /// Both hands go for the ground he is falling to.
    fn arms_out(
        &mut self,
        t: f32,
        late: f32,
        m: &Motion,
        ground: &impl Ground,
        target: &mut State,
        tone: &mut [f32; PARTS],
    ) {
        let on = ramp(0.09, 0.30, t);
        let chest = m.work.place[CHEST];
        // Where he is heading, from the speed and lean of the trunk.
        let drift = m.work.drift[CHEST].with_z(0.) * 0.30;
        let lean = (chest.rotation * Vec3::Z).with_z(0.) * 0.35;
        let way = (drift + lean + self.way * 0.12).clamp_length_max(0.42);
        let forward = way.normalize_or(self.way).dot(self.front);
        for n in 0..2 {
            let k = limb(n);
            let out = chest.rotation * Vec3::X * side(n);
            let shoulder = m.work.pivot[k + ARM];
            let wide = 0.09 + 0.24 * (-forward).max(0.);
            let mut goal = shoulder + way + out.with_z(0.) * wide;
            goal.z = ground.height(goal.truncate()) + 0.015;
            let elbow = out + Vec3::Z * 0.35 - self.front * (0.5 * forward);
            let (turn, bend) = reach(m, n, goal, elbow);
            target.turn[k + ARM] = target.turn[k + ARM].slerp(turn, on);
            let wrist = wrist(self.holds == Some(n)) * on;
            for (a, b) in target.angle[k + FOREARM]
                .iter_mut()
                .zip([bend.max(0.12), 1.05])
            {
                *a += (b - *a) * on;
            }
            target.angle[k + HAND][0] += (wrist - target.angle[k + HAND][0]) * on;
            tone[k + CLAVICLE] = late;
            tone[k + ARM] = (0.4 + 0.8 * on) * late;
            tone[k + FOREARM] = (0.4 + 0.8 * on) * late;
            tone[k + HAND] = late;
            self.show.open[n] = on * late;
        }
    }

    /// Firm hold on the target, slack pull towards ease.
    fn blend(&self, m: &Motion, target: &State, tone: &[f32; PARTS], calm: f32) -> Drive {
        let mut target = target.clone();
        limits::clamp(&m.body, &mut target, &self.fit, 0.);
        for n in 0..2 {
            let i = limb(n) + ARM;
            target.turn[i] = around(m.state.turn[i], target.turn[i], side(n));
        }
        let mut d = Drive {
            target: target.clone(),
            stiff: [0.; PARTS],
            strength: [0.; PARTS],
            damp: [0.; PARTS],
            drag: [0.; PARTS],
            creep: 0.12 - 0.10 * calm,
            cling: 0.,
            lift: [0.; 2],
            level: [0.; 2],
        };
        for i in 1..PARTS {
            let [damp, drag, pull] = TISSUE[kind(i)];
            // Once he lies there, a slack joint stays where it is.
            let pull = pull * (1. - 0.95 * calm);
            let [k, most] = FIRM[kind(i)];
            let k = k * tone[i];
            let share = pull / (k + pull);
            d.target.turn[i] = target.turn[i].slerp(self.ease.turn[i], share);
            for n in 0..2 {
                d.target.angle[i][n] += (self.ease.angle[i][n] - target.angle[i][n]) * share;
            }
            d.stiff[i] = k + pull;
            d.strength[i] = most * tone[i] + pull * 1.2;
            let calm = if hangs(i) { 0. } else { calm };
            d.damp[i] = damp * (1. + 3. * calm) + 0.055 * k;
            d.drag[i] = drag * (1. + 2. * calm);
        }
        d
    }
}

/// The heavy head sinks on a limp neck until something carries it. These
/// joints do not get stiff as the body comes to rest.
fn hangs(part: usize) -> bool {
    matches!(part, NECK | HEAD)
}

/// An arm swings round the trunk, never through it. When the short way
/// crosses the ribs, the first aim is out to the side.
fn around(now: Quat, goal: Quat, s: f32) -> Quat {
    let (a, b) = (now * Vec3::NEG_Z, goal * Vec3::NEG_Z);
    let far = 0.5 - 0.5 * a.dot(b);
    let close = ramp(0.55, 0.15, (a + b).x * s * 0.5);
    let across = ramp(0.02, 0.10, -a.y * b.y);
    let push = 1.6 * far * close * across;
    let want = (b + Vec3::X * s * push).normalize_or(b);
    Quat::from_rotation_arc(b, want) * goal
}

fn trunk_down(m: &Motion) -> bool {
    m.contacts
        .grounded()
        .any(|(ball, load)| m.body.balls[ball].part < 5 && load > 60.)
}

/// Middle of a segment over the ground.
fn height(m: &Motion, i: usize, ground: &impl Ground) -> f32 {
    let p = m.work.centre[i];
    p.z - ground.height(p.truncate())
}

/// Load on both forearms and hands, in newtons.
fn on_hands(m: &Motion) -> f32 {
    let press = &m.contacts.press;
    let arm = |n: usize| press[limb(n) + FOREARM] + press[limb(n) + HAND];
    arm(0) + arm(1)
}

fn slow(m: &Motion, limit: f32) -> bool {
    [PELVIS, CHEST, HEAD]
        .into_iter()
        .all(|i| m.work.drift[i].length() < limit)
}

/// Shoulder turn and elbow bend that bring the heel of a hand to a point,
/// with the elbow towards `out`. All in ground axes.
fn reach(m: &Motion, n: usize, goal: Vec3, out: Vec3) -> (Quat, f32) {
    let b = &m.body;
    let k = limb(n);
    let base = m.work.place[k + CLAVICLE];
    let shoulder = b.pivot[k + ARM];
    let upper = b.pivot[k + FOREARM] - shoulder;
    let fore = b.pivot[k + HAND] - b.pivot[k + FOREARM];
    let back = base.rotation.conjugate();
    let d = back * (goal - base.point(shoulder));
    let far = d
        .length()
        .clamp(0.2, (upper.length() + fore.length()) * 0.99);
    let hand = |bend: f32| upper + Quat::from_axis_angle(b.axis[k + FOREARM][0], bend) * fore;
    let (mut lo, mut hi) = (0., 2.45);
    for _ in 0..12 {
        let mid = 0.5 * (lo + hi);
        if hand(mid).length() > far {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    let bend = 0.5 * (lo + hi);
    let u = hand(bend);
    let basis = |along: Vec3, pole: Vec3| {
        let x = along.normalize_or(Vec3::NEG_Z);
        let y = pole
            .reject_from_normalized(x)
            .normalize_or(x.any_orthonormal_vector());
        Mat3::from_cols(x, y, x.cross(y))
    };
    let turn = basis(d, back * out) * basis(u, upper).transpose();
    (Quat::from_mat3(&turn).normalize(), bend)
}

fn yaw(front: Vec3) -> f32 {
    front.x.atan2(-front.y)
}

/// Bind points under the ball of a foot, the knee and the heel of a hand.
fn sole(n: usize) -> (usize, Vec3) {
    (limb(n) + FOOT, Vec3::new(0.087 * side(n), -0.125, -0.02))
}

fn knee(m: &Motion, n: usize) -> (usize, Vec3) {
    let k = limb(n) + SHIN;
    (k, m.body.pivot[k] + Vec3::NEG_Y * 0.05)
}

/// Sag, drop to the knees, sit back on the heels and go down on one side.
fn kneel(m: &Motion, ease: &State, front: Vec3, lead: usize) -> Score {
    let yaw = yaw(front);
    let other = 1 - lead;
    let both = vec![sole(0), sole(1)];
    let key = |time, pose: Shape, lean, roll, plant| Key {
        time,
        pose: pose.0,
        turn: attitude(yaw, lean, roll),
        plant,
        at: None,
        high: None,
    };
    // He goes over on the side whose knee gave first.
    let tip = side(lead);
    let start = Shape(m.state.clone());
    let sag = Shape(m.state.clone())
        .spine(0.20, 0.24, 0.36, 0.26)
        .leg(lead, [0.62, 0.10, 0.1], 0.95, -0.28, -0.1)
        .leg(other, [0.48, 0.10, 0.1], 0.80, -0.30, -0.1)
        .arm(0, [0.16, 0.18, -0.2], 0.45, 0.3, 0.2)
        .arm(1, [0.16, 0.18, -0.2], 0.45, 0.3, 0.2);
    let down = Shape(ease.clone())
        .spine(0.28, 0.30, 0.46, 0.34)
        .leg(lead, [0.42, 0.12, 0.1], 1.75, -0.10, -0.6)
        .leg(other, [0.55, 0.12, 0.1], 1.80, -0.10, -0.6)
        .arm(0, [0.30, 0.16, -0.2], 0.40, 0.4, 0.2)
        .arm(1, [0.30, 0.16, -0.2], 0.40, 0.4, 0.2);
    let sit = Shape(ease.clone())
        .spine(0.48, 0.42, 0.48, 0.36)
        .leg(0, [1.25, 0.16, 0.2], 2.32, 0.55, 0.)
        .leg(1, [1.25, 0.16, 0.2], 2.32, 0.55, 0.)
        .arm(0, [0.55, 0.16, -0.3], 0.30, 0.6, -0.1)
        .arm(1, [0.55, 0.16, -0.3], 0.30, 0.6, -0.1);
    // On his side he straightens a little, as effort goes out of him.
    let end = Shape(ease.clone())
        .spine(0.26, 0.24, 0.30, 0.20)
        .leg(lead, [0.95, 0.10, 0.1], 1.25, 0.45, 0.)
        .leg(other, [0.62, 0.02, 0.0], 0.85, 0.45, 0.)
        .arm(lead, [1.35, 0.20, -0.3], 0.55, 0.6, -0.1)
        .arm(other, [0.70, 0.05, -0.3], 0.80, 0.6, -0.1);
    Score::new(
        vec![
            Key {
                turn: m.state.turn[PELVIS],
                ..key(0., start, 0., 0., both.clone())
            },
            key(0.62, sag, 0.14, 0., both),
            key(1.18, down, 0.26, 0.05 * tip, vec![knee(m, 0), knee(m, 1)]),
            key(1.70, sit, 0.40, 0.30 * tip, vec![knee(m, 0), knee(m, 1)]),
            key(2.50, end, 0.55, 1.40 * tip, vec![]),
        ],
        m.state.at[0],
    )
}

/// The gait's ready stance: the ground under him, the origin of the pose
/// and its solid segments.
struct Stand {
    centre: Vec3,
    root: Vec3,
    state: State,
    odd: Remnant,
}

impl Stand {
    /// Way from there to a place clear of walls and fences, and of whoever
    /// stands there.
    fn aside(&self, m: &Motion, ground: &impl Ground) -> Vec2 {
        let place = self.state.place(&m.body, Some((&self.odd, 1.)));
        let home = m.work.pivot[PELVIS].truncate();
        let centre = Some(self.centre.truncate());
        let at = self.centre.truncate() + m.contacts.aside(&m.body, &place, centre, home);
        ground.stands(at) - self.centre.truncate()
    }
}

/// Place of the sole of one foot of a posed body.
fn foot(place: &[Rigid; PARTS], lead: usize) -> (usize, Vec2) {
    let (part, point) = sole(lead);
    (lead, place[part].point(point).truncate())
}

/// The ready stance with the sole of one foot over this point.
fn stance(
    walk: &Walk,
    skin: &Skin,
    m: &Motion,
    yaw: f32,
    foot: (usize, Vec2),
    ground: &impl Ground,
) -> Stand {
    let pose = |centre: Vec3, ground: &dyn Fn(Vec2) -> f32| {
        let mut gait = Locomotion::new(centre, yaw);
        gait.face(Vec2::from_angle(yaw).rotate(Vec2::NEG_Y));
        let mut frame: Frame = gait.step(walk, centre, 0., ground).frame;
        let root = frame.root;
        frame.root += skin.root();
        let (state, odd) = State::read(&m.body, &skin.solids(&frame));
        Stand {
            centre,
            root,
            state,
            odd,
        }
    };
    let (part, point) = sole(foot.0);
    let level = pose(Vec3::ZERO, &|_| 0.);
    let level = level.state.place(&m.body, Some((&level.odd, 1.)));
    let centre = foot.1 - level[part].point(point).truncate();
    pose(centre.extend(ground.height(centre)), &|p| ground.height(p))
}

impl Rise {
    /// Move the actor's origin along under him, smoothly. Once the forward
    /// foot is down for good, the gait's own stance over it is the end.
    fn follow(
        &mut self,
        now: f32,
        m: &Motion,
        skin: &Skin,
        walk: &Walk,
        lead: usize,
        ground: &impl Ground,
    ) {
        let (last, end) = (self.score.last(), self.score.end());
        let origin = self.track[1].0;
        if now >= last && self.close.is_none() {
            let mut foot = foot(&m.work.place, lead);
            let mut stand = stance(walk, skin, m, self.yaw, foot, ground);
            let aside = stand.aside(m, ground);
            if aside != Vec2::ZERO {
                foot.1 += aside;
                stand = stance(walk, skin, m, self.yaw, foot, ground);
            }
            let place = stand.state.place(&m.body, Some((&stand.odd, 1.)));
            self.sunk = -clearance(&m.body, &place, ground);
            self.score.close(stand.state);
            self.rest = Some(stand.odd);
            self.centre = stand.centre;
            self.close = Some([origin, stand.root]);
        }
        let origin = if let Some([from, to]) = self.close {
            from.lerp(to, ramp(last, end, now))
        } else {
            let hip = m.work.pivot[PELVIS].truncate();
            let over = ground.height(hip) - ground.height(Vec2::ZERO);
            origin + (hip.extend(over) - origin) * (3. * ramp(0., 1.2, now) * STEP)
        };
        self.track = [self.track[1], (origin, ramp(0., end, now))];
    }
}

/// How far his hand is bent back on the ground. A fist stands on its
/// knuckles.
fn wrist(fist: bool) -> f32 {
    if fist { -0.15 } else { -0.95 }
}

/// Turn over if need be, push up to hands and knees, bring one foot
/// forward and stand.
fn rise(m: &Motion, ease: &State, lead: usize, holds: Option<usize>) -> (Score, f32) {
    let palm = [0, 1].map(|n| wrist(holds == Some(n)));
    let place = &m.work.place;
    let pelvis = place[PELVIS].rotation;
    let belly = pelvis * Vec3::NEG_Y;
    let head = pelvis * Vec3::Z;
    // He gets up facing the way his head lies.
    let front = (head + belly * 0.3 * head.z.max(0.))
        .with_z(0.)
        .normalize_or(Vec3::NEG_Y);
    let yaw = yaw(front);
    let other = 1 - lead;
    let key = |time, pose: State, lean, plant| Key {
        time,
        pose,
        turn: attitude(yaw, lean, 0.),
        plant,
        at: None,
        high: None,
    };
    let hands = Shape(ease.clone())
        .spine(-0.04, 0.02, -0.36, -0.26)
        .leg(0, [1.32, 0.10, 0.05], 1.50, 0.35, -0.3)
        .leg(1, [1.32, 0.10, 0.05], 1.50, 0.35, -0.3)
        .arm(0, [1.32, 0.10, -0.35], 0.24, 1.10, palm[0])
        .arm(1, [1.32, 0.10, -0.35], 0.24, 1.10, palm[1])
        .0;
    let step = Shape(ease.clone())
        .spine(0.16, 0.10, -0.12, -0.10)
        .leg(lead, [1.92, 0.16, 0.05], 2.05, 0.05, 0.)
        .leg(other, [0.72, 0.06, 0.05], 1.50, -0.05, -0.55)
        .arm(lead, [1.05, 0.14, -0.3], 0.55, 0.9, -0.5)
        .arm(other, [0.95, 0.14, -0.3], 0.35, 0.9, -0.6)
        .0;
    let half = Shape(ease.clone())
        .spine(0.14, 0.10, 0.02, 0.0)
        .leg(lead, [1.78, 0.12, 0.05], 1.62, -0.18, 0.)
        .leg(other, [0.22, 0.05, 0.05], 1.45, -0.18, -0.65)
        .arm(lead, [0.85, 0.16, -0.3], 0.95, 0.7, 0.1)
        .arm(other, [0.35, 0.16, -0.2], 0.55, 0.4, 0.1)
        .0;
    let push = Shape(ease.clone())
        .spine(0.20, 0.14, -0.05, -0.05)
        .leg(lead, [1.42, 0.08, 0.05], 1.25, -0.30, 0.)
        .leg(other, [0.42, 0.06, 0.05], 0.85, -0.25, -0.55)
        .arm(lead, [0.70, 0.18, -0.3], 0.85, 0.6, 0.1)
        .arm(other, [0.30, 0.18, -0.2], 0.60, 0.4, 0.1)
        .0;
    let supine = belly.z.max(0.);
    let turn = 0.55 + 0.55 * supine;
    let keys = vec![
        // The first key is the body as it lies. The last one gives way to
        // the gait's stance as soon as that is known.
        Key {
            turn: pelvis,
            ..key(0., m.state.clone(), 0., vec![])
        },
        key(turn, hands, 1.36, vec![knee(m, 0), knee(m, 1)]),
        key(turn + 0.50, step, 0.95, vec![knee(m, other)]),
        key(turn + 0.80, half, 0.38, vec![sole(lead)]),
        key(turn + 1.25, push, 0.62, vec![sole(lead)]),
        key(turn + 2.35, ease.clone(), 0., vec![sole(lead)]),
    ];
    (Score::new(keys, m.state.at[0]), yaw)
}
