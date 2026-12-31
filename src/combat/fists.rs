//! Bare hands. A blow goes from wherever the hand is to where the other man
//! is, and stops at whatever it meets of him. What it does there follows from
//! the speed and the weight behind it (`response::fist`). A click is a quick
//! blow, one hand after the other. Held down it becomes a heavy one, and it
//! comes from the side when the mouse goes to that side. The times, speeds
//! and weights are those that were measured on people who box and on people
//! who do not (`docs/engineering/fists.md`).
use super::{
    Did, Duel, Fighter, Frame, MIGHT,
    anatomy::{CLOTH, CUT},
    armour,
    gird::Gird,
    opponent::Opponent,
    response::{HEAD, Site, region},
    ring::Beside,
    target::Zone,
};
use crate::people::{
    Boxing, Swing,
    joint::{NECK, PELVIS, WAIST},
};
use glam::{Quat, Vec2, Vec3};
use serde_json::json;
use std::iter;

/// Seconds until his fists are up, and until they hang again. When he strikes
/// at once the hand comes up on its way to the other man.
const RISES: f32 = 0.26;
const AT_ONCE: f32 = 0.24;
const SINKS: f32 = 0.60;
/// Seconds in which he draws the hand back for a quick blow, after which a
/// button that is still down means a heavy one, and in which he winds up for
/// that. C
const DRAWS: f32 = 0.06;
const HELD: f32 = 0.13;
const WINDS: f32 = 0.27;
/// Seconds in which the hand would go the whole way, quick and heavy. So a
/// quick blow lands a quarter of a second after the click. Measured from the
/// first movement: 0.21 to 0.40 s (Cheraghi 2014). R
const GOES: [f32; 2] = [0.22, 0.28];
/// Whoever looks at him needs so many seconds to see what he is about. C
const SEES: f32 = 0.35;
/// He means to go so far through his mark, or the hand would be slow by the
/// time that it gets there, and no farther than this, quick and heavy, in
/// metres.
const THROUGH: f32 = 0.07;
const REACHES: [f32; 2] = [0.97, 1.08];
/// It stays where it met something for so long, and is back before him after
/// so many seconds more: people without training take 0.235 s for that
/// (Khasanshin 2021). The other one may be on its way by then.
const STAYS: f32 = 0.05;
const BACK: f32 = 0.24;
/// Whoever strikes on begins with the right hand again after so long.
const ANEW: f32 = 1.4;
/// Counts of the mouse to one side that make a blow come from there, and that
/// make it come all round.
const ASIDE: [f32; 2] = [50., 150.];
/// How far away a man can be so that he still strikes at him, and turns his
/// front to him, in metres and radians.
const MEANS: f32 = 1.9;
const BESIDE: f32 = 1.05;
/// Whoever goes faster than this swings his arms, in metres a second. C
const RUNS: f32 = 2.2;
/// Metres between the two from which a quick and a heavy blow land well, with
/// the elbow nearly straight, and how fast he steps in for that. The hips of a
/// boxer go forward at 1.6 m/s (Cheraghi 2014). R
const LANDS: [f32; 2] = [0.92, 1.02];
/// One from the side lands so much nearer, with the elbow bent. C
const NEARER: f32 = 0.15;
const STEPS: [f32; 2] = [1.6, 2.2];
/// From farther off he steps in first and holds the blow back until so much of
/// that way is left, in metres, or for so many seconds at the most. He goes
/// that far while the hand is on its way. C
const NEARS: f32 = 0.12;
const COMES: f32 = 0.45;
/// Kilograms behind a quick fist, and those that a heavy blow puts on top.
/// Behind the straight blows of Olympic boxers there were 2.9, give or take 2
/// (Walilko 2005). C
const ARM: f32 = 2.4;
const BODY: f32 = 1.4;
/// Whoever has learnt to box strikes so much faster at the most, and feels so
/// much less of what meets him. C
const QUICKER: f32 = 0.12;
const BEARS: f32 = 0.4;
/// How slowly the head takes up a blow, in kg m2, when his neck was not ready
/// for it and when it was, and how it comes back then, in radians a second. So
/// a push turns it a quarter less and less than half as far once he expects it
/// (Homayounpour 2021). R
const HEAD_TAKES: [f32; 2] = [0.14, 0.19];
const HEAD_BACK: [f32; 2] = [8.3, 13.5];
/// The same for his trunk above the hips. C
const TRUNK_TAKES: f32 = 5.5;
const TRUNK_BACK: f32 = 10.;
/// The share of what would stop them at once.
const DAMPS: f32 = 0.6;
/// Neither turns faster than this from a fist, trunk and head. C
const FASTEST: [f32; 2] = [2.6, 14.];
/// A hand that comes slower than this only touches him, in metres a second. C
const TOUCHES: f32 = 1.5;
/// Seconds until his forearms are before his face, or down again. C
const COVERS: f32 = 0.11;
/// Joules in his head or his trunk that make him let go of a blow which he
/// still holds back. One on its way goes on. C
const SHAKES: f32 = 40.;
/// The share of a fist's joules that turns a man who is in the middle of a cut
/// with all his weight behind it. C
const FIRM: f32 = 0.06;

/// What the keys do, told when he goes on guard with his fists.
pub(super) const LESSON: (&str, f32) = (
    "Left mouse to punch, hold it for a heavy blow     /     Right mouse to cover yourself     /     \
     Q   Lock on or off     /     Look away to leave",
    6.,
);

#[derive(Clone, Copy, Debug, PartialEq)]
enum Stage {
    Draws,
    Goes,
    Stays,
    Back,
}

#[derive(Clone, Copy)]
struct Blow {
    swing: Swing,
    stage: Stage,
    /// Seconds since that began, and how he held himself then.
    age: f32,
    from: Boxing,
    /// The share of the time for the whole way that has gone, now and a step
    /// ago.
    gone: [f32; 2],
}

pub(super) struct Fists {
    /// Which of his hands have nothing else to do.
    pub free: [bool; 2],
    /// He means to have his forearms before his face, and how far each of them
    /// is there.
    pub covers: bool,
    cover: [f32; 2],
    /// He wants them before him, how far up they are, and how he holds them.
    pub raised: bool,
    up: f32,
    pose: Boxing,
    blow: Option<Blow>,
    /// Which hand is next, and seconds since the last blow.
    next: usize,
    rested: f32,
    /// The button is down, how long it has been, and how far the mouse has
    /// gone meanwhile. He may have asked for one blow more.
    down: bool,
    since: f32,
    pulled: Vec2,
    again: bool,
    /// Seconds since he let go of it, while he is still too far away.
    waits: f32,
    /// What he strikes at, in the world.
    pub aim: Option<Vec3>,
    /// The last step as the walk alone had him, for a hand that is stopped.
    bare: Option<Box<Frame>>,
    /// By how much blows have turned his trunk and his head, and how fast, and
    /// whether his neck was ready for the last one.
    thrown: [[Vec3; 2]; 2],
    ready: bool,
    /// How many fists have met him, how often one has felled him, and where
    /// one has just met him.
    pub taken: u32,
    pub felled: i32,
    /// How many of them his forearms have stopped.
    pub stopped: u32,
    met: Option<Vec3>,
}

impl Fists {
    pub fn shift(&mut self, by: Vec3) {
        self.aim = self.aim.map(|at| at + by);
        self.met = self.met.map(|at| at + by);
        self.bare.iter_mut().for_each(|frame| frame.shift(by));
    }
}

impl Default for Fists {
    fn default() -> Self {
        Self {
            free: [true; 2],
            covers: false,
            cover: [0.; 2],
            raised: false,
            up: 0.,
            pose: Boxing::GUARD,
            blow: None,
            next: 0,
            rested: ANEW,
            down: false,
            since: 0.,
            pulled: Vec2::ZERO,
            again: false,
            waits: 0.,
            aim: None,
            bare: None,
            thrown: [[Vec3::ZERO; 2]; 2],
            ready: true,
            taken: 0,
            stopped: 0,
            felled: 0,
            met: None,
        }
    }
}

fn ease(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

impl Fists {
    /// How far they are up.
    pub fn up(&self) -> f32 {
        ease(self.up)
    }

    pub fn pressed(&self) -> bool {
        self.down
    }

    /// A blow is on its way, or he holds one back.
    pub fn busy(&self) -> bool {
        self.blow.is_some() || self.down
    }

    /// The hand that strikes has not met anything yet.
    pub fn strikes(&self) -> bool {
        self.draws() || (self.blow).is_some_and(|it| it.stage == Stage::Goes)
    }

    fn draws(&self) -> bool {
        (self.blow).is_some_and(|it| it.stage == Stage::Draws)
    }

    /// The button goes down or up.
    pub fn press(&mut self, down: bool) {
        if down {
            (self.since, self.pulled) = (0., Vec2::ZERO);
            self.again = true;
        }
        self.down = down;
    }

    /// Whether his hands took this movement of the mouse.
    pub fn drag(&mut self, motion: Vec2) -> bool {
        if self.down {
            self.pulled += motion;
        }
        self.down
    }

    /// He lies there. When he stands again his hands hang.
    fn rests(&mut self) {
        *self = Self {
            free: self.free,
            covers: self.covers,
            taken: self.taken,
            felled: self.felled,
            stopped: self.stopped,
            met: self.met,
            ..Self::default()
        };
    }

    /// He lets go of what he meant to do, and the hand comes back from where
    /// it is.
    pub fn cancel(&mut self) {
        (self.down, self.again) = (false, false);
        if let Some(blow) = &mut self.blow {
            (blow.stage, blow.age, blow.from) = (Stage::Back, 0., self.pose);
        }
    }

    /// Which hand the mouse asks for, and how far from the side.
    fn side(&self) -> (Option<usize>, f32) {
        let x = self.pulled.x;
        let far = ((x.abs() - ASIDE[0]) / (ASIDE[1] - ASIDE[0])).clamp(0., 1.);
        let hand = usize::from(x < 0.);
        ((x.abs() > ASIDE[0] && self.free[hand]).then_some(hand), far)
    }

    fn begin(&mut self) {
        (self.again, self.waits) = (false, 0.);
        let hand = if self.rested > ANEW { 0 } else { self.next };
        let swing = Swing {
            hand: if self.free[hand] { hand } else { 1 - hand },
            aside: 0.,
            heavy: 0.,
        };
        self.blow = Some(Blow {
            swing,
            stage: Stage::Draws,
            age: 0.,
            from: self.pose,
            gone: [0.; 2],
        });
    }

    /// Between what holds for a quick blow and for a heavy one, for this one.
    fn of(&self, [quick, full]: [f32; 2]) -> f32 {
        quick + (full - quick) * self.blow.map_or(0., |it| it.swing.heavy)
    }

    /// How near the other man has to be for this blow.
    fn lands(&self) -> f32 {
        self.of(LANDS) - NEARER * self.blow.map_or(0., |it| it.swing.aside)
    }

    /// Both forearms go before his face, or down again. A hand that strikes
    /// leaves the other one there.
    fn covers(&mut self, dt: f32) {
        let strikes = self.blow.filter(|it| it.stage != Stage::Back);
        for i in 0..2 {
            let may = self.covers && self.raised && self.free[i];
            let there = may && strikes.is_none_or(|it| it.swing.hand != i);
            let goal = f32::from(u8::from(there));
            self.cover[i] += (goal - self.cover[i]).clamp(-dt / COVERS, dt / COVERS);
        }
    }

    /// How he holds himself in this step.
    fn pose(&self) -> Boxing {
        self.pose.blocks(self.cover.map(ease))
    }

    /// One step. `to` is what he strikes at as he sees it from the middle
    /// between his shoulders, `far` how far away that is on the ground, and
    /// `able` how quick he is.
    fn advance(&mut self, to: Vec3, far: f32, able: f32, dt: f32) {
        let ready = self.blow.is_none_or(|it| it.stage == Stage::Back);
        if self.again && ready && dt > 0. {
            self.begin();
        }
        self.since += dt;
        self.rested += dt;
        let (time, goal) = match (&self.blow, self.raised) {
            (Some(_), _) => (AT_ONCE, 1.),
            (None, true) => (RISES, 1.),
            (None, false) => (SINKS, 0.),
        };
        self.up += (goal - self.up).clamp(-dt / time, dt / time);
        self.covers(dt);
        let (side, aside) = self.side();
        let (held, late) = (self.down, self.since > HELD);
        let near = far < self.lands() + NEARS;
        let whole = self.of(GOES);
        let Some(it) = &mut self.blow else {
            self.pose = self.pose.towards(Boxing::GUARD, (12. * dt).min(1.));
            return;
        };
        it.age += dt * able;
        match it.stage {
            Stage::Draws => {
                if let Some(hand) = side {
                    if hand != it.swing.hand {
                        (it.from, it.age) = (self.pose, 0.);
                    }
                    (it.swing.hand, it.swing.aside) = (hand, aside);
                }
                if held && late {
                    it.swing.heavy = (it.swing.heavy + dt * able / WINDS).min(1.);
                }
                let drawn = Boxing::drawn(it.swing);
                self.pose = it.from.towards(drawn, ease(it.age / DRAWS));
                self.waits = if held { 0. } else { self.waits + dt };
                if it.age >= DRAWS && !held && (near || self.waits > COMES) {
                    (it.stage, it.age, it.from) = (Stage::Goes, 0., self.pose);
                }
            }
            Stage::Goes => {
                it.gone = [(it.age / whole).min(1.), it.gone[0]];
                self.pose = Boxing::struck(it.from, it.swing, to, it.gone[0]);
                if it.gone[0] >= 1. {
                    (it.stage, it.age) = (Stage::Stays, 0.);
                }
            }
            Stage::Stays => {
                if it.age >= STAYS {
                    (it.stage, it.age, it.from) = (Stage::Back, 0., self.pose);
                    (self.next, self.rested) = (1 - it.swing.hand, 0.);
                }
            }
            Stage::Back => {
                self.pose = it.from.towards(Boxing::GUARD, ease(it.age / BACK));
                if it.age >= BACK {
                    self.blow = None;
                }
            }
        }
    }

    /// What blows have turned swings back.
    fn swing_back(&mut self, dt: f32) {
        let paces = [TRUNK_BACK, HEAD_BACK[usize::from(self.ready)]];
        for ([at, rate], pace) in self.thrown.iter_mut().zip(paces) {
            *rate -= (pace * pace * *at + 2. * DAMPS * pace * *rate) * dt;
            *at += *rate * dt;
        }
    }

    /// By how much his trunk and his head are turned.
    pub fn thrown(&self) -> [Vec3; 2] {
        self.thrown.map(|it| it[0])
    }
}

/// Whether a joint belongs to one of his arms, the fingers too.
fn is_arm(joint: usize) -> bool {
    let site = Site::at(joint);
    matches!(site, Some(Site::Arm(_) | Site::Forearm(_) | Site::Hand(_)))
}

/// Where a fist met somebody.
struct Touch {
    /// How much of the step had passed.
    share: f32,
    joint: usize,
    cover: armour::Cover,
    /// The place, which way is out of him there, and how fast the fist came.
    at: Vec3,
    out: Vec3,
    velocity: Vec3,
}

impl Fighter {
    /// He has both hands for it, and nothing keeps him.
    pub(super) fn boxes(&self) -> bool {
        self.bare
            && self.fists.free != [false; 2]
            && self.hold.is_none()
            && self.captive.is_none()
            && self.plea.is_none()
            && !self.response.down()
    }

    /// What he strikes at, as he sees it from the middle between his
    /// shoulders. Into the air he strikes straight ahead.
    fn mark(&self, frame: &Frame) -> Vec3 {
        let home = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
        self.fists.aim.map_or(Vec3::new(0., -0.80, 0.05), |at| {
            let to = home * (at - frame.root) - self.walk.between_shoulders();
            let most = self.fists.of(REACHES);
            (to + THROUGH * to.normalize_or_zero()).clamp_length_max(most)
        })
    }

    /// One step with bare hands, on top of what the walk does.
    pub(super) fn spar(&mut self, frame: &mut Frame, dt: f32) {
        if !self.boxes() {
            (self.fists.raised, self.fists.blow) = (false, None);
            (self.fists.down, self.fists.again) = (false, false);
            self.fists.covers = false;
        }
        let mark = self.mark(frame);
        let way = |at: Vec3| (at - frame.root).truncate().length();
        let far = self.fists.aim.map_or(0., way);
        let tired = 1. - 0.3 * self.stroke.fatigue;
        let able = (self.response.capacity() * self.vigour * tired).clamp(0., 1.);
        let began = self.fists.strikes();
        let quick = 1. + QUICKER * self.trained.fists;
        (self.fists).advance(mark, far, (0.62 + 0.38 * able) * quick, dt);
        if !began && self.fists.strikes() {
            self.stroke.fatigue = (self.stroke.fatigue + 0.05).min(1.);
        }
        self.fists.swing_back(dt);
        let goes = (self.fists.blow).is_some_and(|it| it.stage == Stage::Goes);
        self.fists.bare = goes.then(|| Box::new(frame.clone()));
        self.square_up(frame, dt);
    }

    fn square_up(&mut self, frame: &mut Frame, dt: f32) {
        let share = self.fists.up();
        let effort = if self.fists.blow.is_some() { 0.8 } else { 0.2 };
        let poise = &mut self.arm.poise;
        (self.walk).box_with(frame, &self.fists.pose(), poise, (share, effort, dt));
        self.walk.throw(frame, self.fists.thrown());
    }

    /// Whether the hand that strikes meets the other man in this step.
    fn touches(&self, frame: &Frame, other: &Self, its: &Frame, dt: f32) -> Option<Touch> {
        let blow = self.fists.blow.filter(|it| it.stage == Stage::Goes)?;
        let (last, before) = (self.last.as_ref()?, other.last.as_ref()?);
        if other.response.down() || frame.root.distance(its.root) > MEANS {
            return None;
        }
        let [from, to] = [last, frame].map(|it| self.walk.knuckles(it, blow.swing.hand));
        let mut first: Option<(f32, usize, usize, Vec3, u8, usize)> = None;
        for bounds in other.anatomy.bounds() {
            let joint = bounds.joint;
            let [old, new] = [before, its].map(|it| it.joint(joint).undo());
            for k in 0..3 {
                let (a, b) = (old.point(from[k]), new.point(to[k]));
                if !bounds.overlap(a.min(b), a.max(b)) {
                    continue;
                }
                let parts = (a.distance(b) / 0.005).ceil().clamp(1., 40.) as usize;
                for n in 0..=parts {
                    let share = n as f32 / parts as f32;
                    if first.as_ref().is_some_and(|it| it.0 <= share) {
                        break;
                    }
                    let p = a.lerp(b, share);
                    let cell = other.anatomy.cell(p, joint);
                    // Cloth gives way to a hand.
                    if let Some((cell, layers)) = cell.filter(|it| it.1 & !(CLOTH | CUT) != 0) {
                        first = Some((share, joint, cell, p, layers, k));
                        break;
                    }
                }
            }
        }
        let (share, joint, cell, p, layers, k) = first?;
        let [old, new] = [before, its].map(|it| it.joint(joint));
        let at = new.point(p);
        let velocity = (to[k] - from[k] - (at - old.point(p))) / dt;
        let out = (other.anatomy.outward(p, layers)).map(|out| new.rotation * out);
        Some(Touch {
            share,
            joint,
            cover: other.anatomy.cover(cell),
            at,
            out: out.unwrap_or(-velocity.normalize_or_zero()),
            velocity,
        })
    }

    /// His hand has met something, and goes no further than that.
    fn holds_back(&mut self, frame: &mut Frame, share: f32) {
        let Some((bare, blow)) = self.fists.bare.take().zip(self.fists.blow.as_mut()) else {
            return;
        };
        let [now, last] = blow.gone;
        blow.gone[0] = last + (now - last) * share;
        (blow.stage, blow.age) = (Stage::Stays, 0.);
        let (from, swing, gone) = (blow.from, blow.swing, blow.gone[0]);
        *frame = *bare;
        self.fists.pose = Boxing::struck(from, swing, self.mark(frame), gone);
        self.square_up(frame, 0.);
    }

    /// A push here turns his head on his neck or his trunk on his hips.
    fn is_thrown(&mut self, frame: &Frame, touch: &Touch, push: Vec3, seen: bool) {
        let home = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
        let head = region(touch.joint) == HEAD || touch.joint == NECK;
        let h = self.walk.stature;
        let (joint, z, takes) = if head {
            let takes = HEAD_TAKES[usize::from(seen)];
            (NECK, 1.443 + 0.956 * h, takes)
        } else {
            (PELVIS, 0.96 + 0.69 * h, TRUNK_TAKES)
        };
        let push = home * push;
        let from = home * (touch.at - frame.joint(joint).point(Vec3::Z * z));
        let mut turn = from.cross(push);
        if matches!(touch.joint, PELVIS | WAIST) {
            // It takes his breath, and he bends over it.
            turn.x += 0.5 * push.length();
        }
        let part = usize::from(head);
        let rate = (turn / takes).clamp_length_max(FASTEST[part]);
        self.fists.thrown[part][1] += rate;
        if head {
            self.fists.ready = seen;
        }
    }
}

impl Fighter {
    /// He wants his fists before him, and strikes at this place.
    fn raises(&mut self, raised: bool, aim: Option<Vec3>) {
        if self.response.down() {
            self.fists.rests();
        }
        // Whoever wants his sword needs his hand for it.
        let draws = self.gird.as_ref().is_some_and(Gird::wanted);
        self.fists.raised = raised && !draws;
        self.fists.aim = aim;
    }

    /// The same for somebody who means to go at the player. His hands sink as
    /// soon as that one lies there, and while he has to run after him.
    pub(super) fn aims(&mut self, mind: &Opponent, player: &Self, eye: Vec3, may: bool) {
        let near = (mind.eye - eye).truncate().length() < MEANS;
        let up = may && !player.response.down();
        let aim = mind.means().place(player).filter(|_| near && up);
        let runs = self.support.velocity().length() > RUNS;
        self.raises(up && mind.boxes() && !runs, aim);
    }
}

impl Duel {
    /// The player can strike with his bare hands.
    pub(crate) fn boxes(&self) -> bool {
        self.merciful() && self.fighters[0].boxes()
    }

    /// Whether this man has a reason to be on guard before the player. Fists
    /// concern only the one whom he faces.
    pub(super) fn threatens(&self, man: usize) -> bool {
        let player = &self.fighters[0];
        let fists = player.fists.aim.is_some() && self.is_meant(man);
        self.alert.on && (!player.bare || !self.merciful() || fists)
    }

    /// Which of his hands have nothing else to do, whatever that would be, the
    /// right one first.
    pub(crate) fn frees(&mut self, free: [bool; 2]) {
        self.fighters[0].fists.free = free;
    }

    /// Where a fist has met somebody since the last time that this was asked.
    pub(crate) fn met(&mut self) -> Option<Vec3> {
        let men = self.led().chain([self.who[0]]).collect::<Vec<_>>();
        let mut met = men
            .into_iter()
            .map(|man| self.man_mut(man)?.fists.met.take());
        met.find_map(|it| it)
    }

    /// The way to the man whom his fist is for. He turns to him for it,
    /// wherever he looks.
    pub(super) fn goes_at(&self) -> Option<Vec3> {
        let man = &self.fighters[0];
        let at = man.fists.aim.filter(|_| man.fists.strikes())?;
        Some((at - man.last.as_ref()?.root).with_z(0.))
    }

    /// He steps in when the other one is a little out of reach, and after him
    /// when he gives ground.
    pub(super) fn steps_in(&self, from: Vec3, dt: f32) -> Vec2 {
        let (other, at) = self.meant();
        let fists = &self.fighters[0].fists;
        // One that he holds back waits for its moment.
        if !fists.strikes() || fists.down || fists.aim.is_none() || dt <= 0. {
            return Vec2::ZERO;
        }
        let way = (at - from).truncate();
        let far = (way.length() - fists.lands()).max(0.);
        let way = way.normalize_or_zero();
        let gives = (other.last.as_ref().zip(other.earlier.as_ref()))
            .map_or(0., |(now, before)| {
                (now.root - before.root).truncate().dot(way) / dt
            });
        let after = gives.max(0.) * (far / 0.03).min(1.);
        way * (9. * far + after).min(fists.of(STEPS))
    }

    /// Who has his fists before him, and what each of them strikes at.
    pub(super) fn squares_up(&mut self, eye: Vec3) {
        let (other, at) = self.meant();
        let far = (at - eye).truncate();
        let look = self.target.look.map_or(far, |look| look.truncate());
        let before = far.length() < MEANS && look.angle_to(far).abs() < BESIDE;
        // The mouse picks a part of him, and a fist goes for the head unless
        // that is a low one.
        let low = matches!(
            self.target.zone,
            Zone::Belly | Zone::SwordLeg | Zone::FreeLeg
        );
        let own = if low { Zone::Belly } else { Zone::Head };
        // Only in the village does anybody fight like this.
        let may = self.merciful();
        let up = may && before && !other.response.down();
        let aim = own.place(other).filter(|_| up);
        let on = self.alert.on;
        let [a, b] = &mut self.fighters;
        a.raises(may && on, aim);
        b.aims(&self.rival, a, eye, may);
    }

    /// A fist on its way stops at what it meets of the other man. That of the
    /// player stops at the first whom it meets.
    pub(super) fn meet(&mut self, frames: &mut [Frame; 2], beside: &mut [Beside], dt: f32) {
        if dt <= 0. {
            return;
        }
        let [player, second] = frames;
        let mut others: Vec<&mut Frame> = iter::once(second)
            .chain(beside.iter_mut().map(|it| &mut it.frame))
            .collect();
        let men: Vec<usize> = self.led().collect();
        let (own, him) = (self.who[0], &self.fighters[0]);
        let meets = |(k, man): (usize, &usize)| {
            let touch = him.touches(player, self.man(*man)?, others[k], dt)?;
            Some((k, touch))
        };
        let first = (men.iter().enumerate().filter_map(meets))
            .min_by(|a, b| a.1.share.total_cmp(&b.1.share));
        if let Some((k, touch)) = first {
            self.fighters[0].holds_back(player, touch.share);
            self.lands(own, men[k], &touch, others[k]);
        }
        for (man, frame) in men.into_iter().zip(&mut others) {
            let it = self
                .man(man)
                .and_then(|it| it.touches(frame, &self.fighters[0], player, dt));
            let Some(touch) = it else { continue };
            if let Some(it) = self.man_mut(man) {
                it.holds_back(frame, touch.share);
            }
            self.lands(man, own, &touch, player);
        }
    }

    /// What the blow does to the man whom it met.
    fn lands(&mut self, by: usize, to: usize, touch: &Touch, frame: &Frame) {
        if touch.velocity.length() <= TOUCHES {
            return;
        }
        let wary = match self.mind(to) {
            Some(mind) => mind.boxes(),
            None => self.alert.on,
        };
        let Some(man) = self.man_mut(by) else { return };
        let heavy = man.fists.blow.map_or(0., |it| it.swing.heavy);
        let mass = (ARM + BODY * heavy) * (1. + MIGHT * man.trained.strength);
        let speed = touch.velocity.length();
        let way = touch.velocity.normalize_or_zero();
        // One that only brushes past him leaves little behind.
        let square = (-way.dot(touch.out)).clamp(0.25, 1.);
        let joules = 0.5 * mass * (speed * square).powi(2);
        let push = touch.velocity * (mass * square);
        man.support.knock(-0.4 * push, man.burden);
        let shown = man.fists.since > SEES;

        let felt = joules * armour::felt(touch.cover, false).max(0.25);
        let ahead = frame.facing.unwrap_or(Quat::IDENTITY) * Vec3::NEG_Y;
        let seen = (wary || shown) && ahead.dot(-way) > 0.35;
        let Some(other) = self.man_mut(to) else {
            return;
        };
        // Whoever is used to it goes with the blow.
        let felt = felt * (1. - BEARS * other.trained.fists);
        other.struck_by = Some(by);
        other.fists.taken += 1;
        other.fists.met = Some(touch.at);
        // With all his weight behind a cut a fist hardly turns him.
        let cuts = !other.bare && (other.stroke.attacking() || other.stroke.aiming());
        let firm = if cuts { FIRM } else { 1. };
        other.response.jolt(touch.velocity, 0.35 * felt * firm);
        other.response.punched(touch.joint, felt, seen);
        other.fists.felled += i32::from(other.response.down());
        other.support.knock(push, other.burden);
        other.is_thrown(frame, touch, push, seen);
        if !other.response.down() {
            let limb = !matches!(region(touch.joint), 0 | HEAD) && touch.joint != NECK;
            other.fists.stopped += u32::from(other.fists.covers && is_arm(touch.joint));
            let shaken = felt > SHAKES && !limb;
            if other.fists.draws() && shaken {
                other.fists.cancel();
            }
            // The same goes for a sword. If every fist stopped his cut a man
            // with three others round him could never bring one to its end.
            if !other.bare && shaken && !other.stroke.attacking() {
                let pose = other.reached.pose;
                other.stop(pose, other.response.stagger + 0.10);
            }
        }
        self.tell(by, to, Did::Struck);
        self.record(json!({"kind":"fist","time":self.time(),"by":by,"target":to,
            "joint":touch.joint,"speed":speed,"square":square,"joules":joules,"felt":felt,
            "heavy":heavy,"seen":seen,"point":touch.at.to_array()}));
        if to == self.who[0] {
            self.cue = ("Struck", 0.7);
        }
    }
}

#[test]
fn hands_and_fingers_belong_to_an_arm_and_legs_do_not() {
    use crate::people::joint::{FOOT, HAND, THIGH, limb};
    for side in [0, 1] {
        assert!(is_arm(limb(side) + HAND) && !is_arm(limb(side) + THIGH));
        assert!(!is_arm(limb(side) + FOOT) && !is_arm(limb(side)));
    }
    assert!((21..51).all(is_arm) && ![0, NECK, 51, 53].map(is_arm).contains(&true));
}
