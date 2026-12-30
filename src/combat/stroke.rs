//! Mouse intent is continuous. No nearest compass point, scripted target
//! contact, or minimum damage on a click. While the button is held the sword
//! follows the mouse, and it cuts back the other way once he lets go or the
//! hand itself whips back. How far the mouse goes only says from which side.
//! Holding the button winds up his whole body. A plain click is a quick cut
//! the way that comes easiest. Angles use screen right and up.
mod form;
mod holds;

use super::{Make, sword::make::BOTH};
use crate::people::Guard;
pub(super) use form::FARTHER;
use form::{Form, Glide, Line, Motion, about, form, meets, mix, room, settle, toward, way, wound};
use glam::{Vec2, Vec3};
pub(super) use holds::CARRY;
use holds::Holds;

pub(super) type Angles = [f32; 7];

pub(super) fn ease(x: f32) -> f32 {
    let t = x.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

/// An arm with a sword in its hand goes by a clock that is so much faster than
/// that of his feet. Every cut and every guard keeps the shape, the way of the
/// blade and the force that it was tuned for, and takes less time. All seconds
/// from here on are those of that clock, unless they are his own. A blade that
/// is twice as hard to turn as a light one is slower, and at peace nobody
/// hurries.
pub(super) fn pace(make: &Make) -> f32 {
    mix(1.6, 1.3, ((make.transverse - 0.032) / 0.028).clamp(0., 1.))
}
/// The farthest that the mouse draws the sword to a side, in counts. More
/// changes nothing, so that the way back is never long.
const DRAWN: f32 = 133.;
/// The hand whips back once it goes so far against the pull within so many
/// seconds. Then the drawn blade goes along with it at once.
const WHIPS: f32 = 60.;
const WITHIN: f32 = 0.07;
const SLOW: f32 = 20.;
/// After a whip a button that is still down means nothing until he has rested
/// for so long and moves the mouse again.
const SPENT: f32 = 0.15;
/// A shorter pull than this does not say which way he means to strike. Then
/// he draws the sword over his right shoulder, to his left and over his head,
/// one stroke after the other, and begins again after a rest of some seconds.
const SLIGHT: f32 = 16.;
/// What the mouse did just before the button went down says it too, if it
/// went this fast, in counts within the same time as a whip.
const BEFORE: f32 = 60.;
const EASY: [Vec2; 3] = [
    Vec2::new(0.77, 0.64),
    Vec2::new(-0.95, 0.31),
    Vec2::new(0., 1.),
];
const REST: f32 = 1.6;
/// He winds up while he holds the button from the first of these times to the
/// second.
const HELD: [f32; 2] = [0.17, 0.55];
/// Seconds for which he keeps a stroke in mind that was asked for too early.
const MINDS: f32 = 0.55;
/// Seconds that he walks on with his arm drawn when the man he means stands
/// too far away for the blade.
const COMES: f32 = 0.85;
/// Seconds that he takes to bring the sword home after a cut that nothing
/// stopped, and how much more after one with all his strength.
const HOME: [f32; 2] = [0.42, 0.14];
/// What he spends in a full swing beyond the effort of a quick cut.
pub(super) const ALL: f32 = 0.25;
/// The share of his whole body that even a quick cut comes out of.
const BODY: f32 = 0.7;
/// How long a cut takes against the times that the search for its form began
/// with. Any shorter, and the blade no longer keeps to the way of the arm.
const TIME: f32 = 0.9;
/// So much longer a full swing from his left takes.
const NARROW: f32 = 0.16;
/// How much of that he winds up each second with the first sword, how much
/// faster he may do it after another second, and how he comes to rest.
const WINDING: f32 = 3.;
const GAINS: f32 = 20.;
const ENDS: f32 = 9.;
/// Share of a full wind-up that he needs before his body goes along.
const EARLY: f32 = 0.3;

/// The sword shoulder of a man who stands upright, in the frame of a guard.
pub(super) const SHOULDER: Vec3 = Vec3::new(-0.204, 0.019, 1.409);

/// How far he has drawn his arm back, and for how many seconds, before a cut
/// sets off. His hips go first, while the hand still goes back. The first of
/// two values like these is for a light sword out of his guard, with somebody
/// close before him. The other one is for a cut out of a ward or from far off,
/// and for heavier swords: there the point has a longer way round, and in haste
/// it goes through him or through the other man.
const DRAWS: [f32; 2] = [0.55, 0.62];
const READS: f32 = 0.02;
/// Radians that no joint may still be away from the drawn arm then.
const NEARLY: [f32; 2] = [0.50, 0.20];
/// How far to the right a cut goes that has to be drawn with care, from the
/// first of these to the second.
const LEFT: [f32; 2] = [-0.2, 0.2];
/// Seconds after which he strikes with an arm that something held up.
const WAITS: f32 = 0.60;
/// Seconds that the arm takes for a way of one radian as he draws it back,
/// and as he brings it home. Four times as far takes twice as long.
const SWIFT: [f32; 2] = [0.20, 0.30];
/// He never draws it back in less than this.
const LEAST: [f32; 2] = [0.12, 0.18];
const CALM: f32 = 0.50;
/// Radians a second by which the drawn arm may turn with the mouse before he
/// sets out for it anew.
const TURNS: f32 = 3.6;
/// Radians that a joint may be late before he waits for it, and over which he
/// comes to wait.
const LATE: [f32; 2] = [0.10, 0.60];
/// How much of the way out of his hand the handle has turned before he eases
/// off, and over how much more he comes to stop.
const TWISTS: [f32; 2] = [0.60, 0.25];
/// From this part of a stroke on the next one may begin.
const RUNS_OUT: f32 = 0.80;
/// Metres that he sets his right foot farther ahead with a quick cut and
/// with a full swing, what is left of that while he draws the next one, and
/// for how many seconds the foot stays there afterwards.
const LUNGE: [f32; 2] = [0.22, 0.32];
const GATHERS: f32 = 0.35;
const STAYS: f32 = 0.16;
/// His guard never moves farther than this within a step, in radians, unless
/// it is another one.
const LEAPS: f32 = 0.15;
/// How far each joint draws the hand in behind a blade that has met somebody,
/// and in how many seconds.
const SLICE: Angles = [-0.30, 0., 0., 0.55, 0., 0., 0.];
const SLICES: f32 = 0.12;
/// From this part of a stroke on the blade goes the way he means.
const BRUSHES: f32 = 0.2;
/// With both hands on the sword his chest turns this much of the way to a
/// mark that lies to one side.
const ROUND: f32 = 0.8;

#[derive(Debug, Default)]
pub(super) struct Stroke {
    /// How many times longer the same force takes to bring this blade back
    /// than that of the first sword.
    slow: f32,
    /// He strikes and guards with both hands.
    both: bool,
    /// The button is down, and this is where the mouse has pulled since. He
    /// may still have been busy, or something stopped him.
    asked: Option<Vec2>,
    /// The mouse in the last moment, in counts, and where it had pulled the
    /// sword before it began to go back.
    hand: Vec2,
    pulled: Vec2,
    /// A whip has struck already, and the button is only still down. For how
    /// long he has done nothing since.
    spent: Option<f32>,
    /// Where the mouse has pulled the sword since he began to draw it.
    drag: Option<Vec2>,
    /// How careful he has to be with this stroke, from nought to one, and
    /// whether his sword is one that always asks for it.
    care: f32,
    heavy: bool,
    queued: Option<Vec2>,
    /// A stroke that he does as soon as he can, and how long he thinks of it.
    minds: Option<(Vec2, f32)>,
    held: f32,
    /// He has to come nearer first, or his other hand has. How long he has
    /// waited for that.
    far: bool,
    comes: f32,
    /// Which of the easy ways is next, and seconds since his last stroke.
    easy: usize,
    rested: f32,
    guard: bool,
    cover: f32,
    /// Where the other man's cut comes from, as an angle from his left
    /// through overhead, and how far the guard has turned to meet it.
    side: f32,
    sure: f32,
    /// How far the arm is drawn back, and how far it had to go for that.
    load: f32,
    draw: Option<f32>,
    /// How far he has wound up from a quick cut to a full swing, and how fast
    /// that goes.
    wind: f32,
    winds: f32,
    last_angle: f32,
    /// One when the other man stands within reach.
    close: f32,
    /// He only carries the sword, and how far it has sunk since.
    peace: bool,
    sunk: f32,
    /// How far he bends his elbow to keep the point off rising ground.
    climb: f32,
    /// What he means to hit, in the frame of a guard.
    aim: Option<Vec3>,
    action: Option<Cut>,
    recovery: Option<Recovery>,
    /// What his arm is about, and what is left of the way to it.
    does: Does,
    glide: Option<Glide>,
    /// How much farther ahead his right foot is meant to be.
    lunge: f32,
    /// The goal of the last step, and how his arm was meant to move then.
    /// Nothing if something else moved it.
    goal: Angles,
    place: Option<Motion>,
    pub fatigue: f32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Does {
    #[default]
    Rests,
    Covers,
    Strikes,
}

/// Where his arm stands and how fast it moves.
#[derive(Clone, Copy)]
pub(super) struct Reached {
    pub pose: Guard,
    pub angle: [f32; 7],
    /// How fast its joints move, in rad/s.
    pub rate: [f32; 7],
    /// How much of the way out of his hand the handle has turned or slipped.
    pub slips: f32,
    /// He uses both hands for this sword, and the second one has yet to come
    /// to the handle.
    pub both: bool,
    pub waits: bool,
}

impl Default for Reached {
    fn default() -> Self {
        Self {
            pose: Guard::READY,
            angle: [0.; 7],
            rate: [0.; 7],
            slips: 0.,
            both: false,
            waits: false,
        }
    }
}

/// Back to the ready guard, first drawing the blade out of anything it is in.
#[derive(Debug)]
struct Recovery {
    from: Guard,
    out: Vec3,
    elapsed: f32,
    duration: f32,
    /// Nothing stopped him. He has only come to the end of his cut.
    own: bool,
}

impl Recovery {
    /// Share of it in which he frees the blade.
    fn frees(&self) -> f32 {
        if self.out == Vec3::ZERO { 0. } else { 0.38 }
    }

    /// The hand draws the blade out.
    fn freeing(&self) -> Option<Guard> {
        let t = self.elapsed / self.duration;
        (t < self.frees()).then(|| Guard {
            grip: self.from.grip + self.out * ease(t / self.frees()),
            joints: None,
            ..self.from
        })
    }
}

#[derive(Debug)]
struct Cut {
    /// Seconds since he let go, and since the blade set off.
    waited: f32,
    elapsed: f32,
    duration: f32,
    effort: f32,
    direction: Vec2,
    wind: f32,
    /// How he carries it out.
    form: Form,
    /// The arm is drawn back and the blade on its way.
    goes: bool,
    /// What he aimed at in that moment.
    aim: Option<Vec3>,
    /// Seconds since the blade has met somebody.
    bitten: Option<f32>,
}

/// How much longer a weaker man takes over the same arc. A quarter of the
/// force sets the blade off and stops it in twice the time, but its weight
/// takes a fixed share first.
fn longer(able: f32) -> f32 {
    const WEIGHT: f32 = 0.18;
    let left = (able - WEIGHT) / (1. - WEIGHT);
    left.clamp(0.07, 1.5).sqrt().recip()
}

impl Cut {
    fn phase(&self) -> f32 {
        self.elapsed / self.duration
    }
}

#[derive(Clone, Copy)]
pub(super) struct Sample {
    pub pose: Guard,
    pub effort: f32,
    pub started: bool,
    pub covering: bool,
}

/// One guard goes over into another joint by joint.
fn between(low: Guard, high: Guard, t: f32) -> Guard {
    Guard {
        joints: (low.joints.zip(high.joints)).map(|(a, b)| turns(a, b, t)),
        ..low.blend(high, t)
    }
}

fn turns(a: Angles, b: Angles, t: f32) -> Angles {
    std::array::from_fn(|k| mix(a[k], b[k], t))
}

/// How fast he raises his guard before a cut, each second.
const COVERS: f32 = 7.;
/// How fast it sinks to that and comes up again, each second.
const SINK: f32 = 1.9;
const RAISE: f32 = 4.5;

fn ward(holds: &Holds, side: f32) -> Guard {
    let turns = side.rem_euclid(std::f32::consts::TAU) / std::f32::consts::FRAC_PI_4;
    let i = turns as usize;
    let [a, b] = [i, i + 1].map(|i| holds.wards[i % 8]);
    let apart = (0..7).map(|k| (a[k] - b[k]).powi(2)).sum::<f32>();
    // Knuckles up and knuckles down are two ways to hold the same line, with
    // nothing useful between them. Then it is the nearer one.
    let t = turns.fract();
    let t = if apart > 1.6 * 1.6 { t.round() } else { t };
    let v: [f32; 8] = std::array::from_fn(|k| mix(a[k], b[k], t));
    Guard {
        joints: Some(std::array::from_fn(|k| v[k])),
        turn: v[7],
        ..holds.cover
    }
}

impl Stroke {
    /// He lets his sword hang, and is as tired as he was.
    pub fn lowered(fatigue: f32) -> Self {
        Self {
            peace: true,
            sunk: 1.,
            fatigue,
            ..Self::default()
        }
    }

    pub fn ready(&self) -> bool {
        !self.busy() && !self.guard && self.fatigue <= 0.92
    }

    pub fn begin(&mut self) -> bool {
        if !self.ready() {
            return false;
        }
        let pull = self.asked.unwrap_or_default();
        (self.drag, self.pulled) = (Some(pull), pull);
        self.held = 0.;
        self.care = match self.does {
            _ if self.heavy => 1.,
            Does::Covers => 1.,
            Does::Rests => 1. - ease(self.close),
            Does::Strikes => 0.,
        };
        true
    }

    /// The button goes down or up. While it is down he draws as soon as he
    /// can, and again after something has stopped him. If he could not even
    /// begin before it went up he does it a little later.
    pub fn press(&mut self, down: bool) {
        if down {
            let flick = Some(self.hand).filter(|hand| hand.length() > BEFORE);
            self.asked = Some(flick.unwrap_or_default().clamp_length_max(DRAWN));
            (self.hand, self.spent) = (Vec2::ZERO, None);
            self.begin();
        } else if let Some(pull) = self.asked.take() {
            if self.spent.is_some() {
                self.drag = None;
            } else if self.drag.is_some() {
                self.release();
            } else {
                self.minds = Some((pull, MINDS));
            }
        }
    }

    /// Where he draws the sword to for this pull of the mouse.
    fn meant(&self, pull: Vec2) -> Vec2 {
        if pull.length() < SLIGHT {
            EASY[self.easy % EASY.len()] * DRAWN
        } else {
            pull
        }
    }

    pub fn pressed(&self) -> bool {
        self.asked.is_some()
    }

    pub fn drag(&mut self, movement: Vec2) -> bool {
        let taken = self.asked.is_some() || self.drag.is_some();
        if movement.is_finite() {
            let side = self.asked.filter(|_| self.spent.is_some());
            self.hand += movement;
            for pull in [&mut self.asked, &mut self.drag].into_iter().flatten() {
                *pull = (*pull + movement).clamp_length_max(DRAWN);
            }
            // Whoever slashes back again means the next stroke as well.
            if let Some(side) = side
                && self.hand.dot(-side.normalize_or_zero()) > WHIPS
            {
                self.minds = Some((side, MINDS));
                self.asked = Some(-side.normalize() * DRAWN);
                self.hand = Vec2::ZERO;
            }
            self.whips();
        }
        taken
    }

    /// Aim every later cut at this place, given in the frame of a guard.
    pub fn aim_at(&mut self, at: Option<Vec3>) {
        self.aim = at;
    }

    /// The way that the blade will go, on his own screen, and how far he has
    /// wound up. Nothing while he does not strike.
    pub fn drawn_for(&self) -> (Vec2, f32) {
        if let Some(cut) = &self.action {
            return (cut.direction, cut.wind);
        }
        if self.drag.is_some() {
            (Vec2::from_angle(self.last_angle), self.wind)
        } else {
            (Vec2::ZERO, 0.)
        }
    }

    pub fn release(&mut self) {
        self.queued = self.drag.take().map(|pull| self.meant(pull));
        self.comes = 0.;
    }

    /// The hand whips back and takes the blade along as soon as the arm is
    /// drawn. The button may stay down. Then he goes on from the other side.
    fn whips(&mut self) {
        let Some(pull) = self.drag.filter(|_| self.asked.is_some()) else {
            return;
        };
        // A hand that goes slowly only leads the sword to another side.
        if self.hand.length() < SLOW || self.hand.dot(self.pulled) >= 0. {
            self.pulled = pull;
        }
        let back = -self.pulled.normalize_or_zero();
        if self.pulled.length() >= SLIGHT && self.hand.dot(back) > WHIPS {
            let way = self.hand.normalize();
            self.drag = Some(-way * DRAWN);
            self.release();
            (self.asked, self.spent) = (Some(way * DRAWN), Some(0.));
            self.hand = Vec2::ZERO;
        }
    }

    /// He cannot reach the man he means from here.
    pub fn too_far(&mut self, far: bool) {
        self.far = far;
    }

    pub fn cover(&mut self, active: bool) {
        self.guard = active;
        if active {
            (self.drag, self.queued, self.minds) = (None, None, None);
            // The button that is still down means nothing any more.
            self.asked = None;
            self.hand = Vec2::ZERO;
        }
    }

    /// The way his blade will travel, on his own screen, once the other man
    /// can read it from the drawn arm.
    pub fn line(&self) -> Option<Vec2> {
        if let Some(cut) = &self.action {
            return (cut.phase() < 0.85).then_some(cut.direction);
        }
        let drawn = self.meant(self.drag.or(self.queued)?);
        (self.load > 0.25).then(|| -drawn.normalize())
    }

    /// Turn the guard to meet a cut along `line`. A cut starts opposite to
    /// where it goes, and his right is this man's left.
    pub fn watch(&mut self, line: Option<Vec2>, dt: f32) {
        let Some(line) = line else {
            self.sure = (self.sure - 1.8 * dt).max(0.);
            return;
        };
        let goal = (-line.y).atan2(-line.x);
        if self.sure <= 0. || self.cover <= 0. {
            self.side = goal;
        }
        // A cut from elsewhere needs another guard, not all those between.
        let delta = Vec2::from_angle(self.side).angle_to(Vec2::from_angle(goal));
        self.side += if delta.abs() > 0.5 {
            delta
        } else {
            delta.clamp(-11. * dt, 11. * dt)
        };
        self.sure = (self.sure + 6. * dt).min(1.);
    }

    pub fn cancel_input(&mut self) {
        self.guard = false;
        self.asked = None;
        (self.drag, self.queued, self.minds) = (None, None, None);
    }

    /// Raise the point as the other man comes within `gap` metres.
    pub fn measure(&mut self, gap: f32, dt: f32) {
        let goal = 1. - ease((gap - 1.34) / 0.42);
        self.close += (goal - self.close).clamp(-2.6 * dt, 2.6 * dt);
    }

    /// At peace he lets the sword sink. He takes his guard up again before
    /// he does anything with it.
    pub fn lower(&mut self, peace: bool, dt: f32) {
        self.peace = peace && !self.in_use();
        let goal = f32::from(u8::from(self.peace));
        let step = if self.peace { SINK } else { RAISE } * dt;
        self.sunk = if dt == 0. {
            goal
        } else {
            self.sunk + (goal - self.sunk).clamp(-step, step)
        };
    }

    /// He neither strikes nor covers himself, and nobody threatens him.
    pub fn at_peace(&self) -> bool {
        self.peace
    }

    /// How far he has it up, from nothing at peace to one.
    pub fn alert(&self) -> f32 {
        1. - self.sunk
    }

    /// The sword hangs as at peace.
    pub fn sunk(&self) -> bool {
        self.sunk >= 1.
    }

    /// The ground under the point is so much higher than under his feet. He
    /// bends his elbow to carry it clear, and at `dt` zero has done so.
    pub fn climb(&mut self, rise: f32, dt: f32) {
        let goal = (1.3 * rise - 0.04).clamp(0., 0.8);
        let step = if dt == 0. { 1. } else { 2.4 * dt };
        self.climb += (goal - self.climb).clamp(-step, step);
    }

    fn holds(&self) -> &'static Holds {
        if self.both { &holds::BOTH } else { &holds::ONE }
    }

    fn rest(&self) -> Guard {
        let holds = self.holds();
        let mut guard = between(holds.open, holds.close, ease(self.close));
        if self.sunk > 0. {
            guard = between(guard, holds.carry, ease(self.sunk));
        }
        if let Some(arm) = &mut guard.joints {
            arm[3] += self.climb * ease(self.sunk);
        }
        guard
    }

    /// He means to put the sword away. Once his cut has run out he does not
    /// take up his guard again before he does.
    pub fn leaves_off(&mut self) {
        if self.recovery.as_ref().is_some_and(|home| home.own) {
            self.recovery = None;
        }
    }

    /// He strikes, covers himself or means to.
    pub fn in_use(&self) -> bool {
        self.guard || self.asked.is_some() || self.drag.is_some() || self.busy()
    }

    pub fn aiming(&self) -> bool {
        self.drag.is_some()
    }
    pub fn busy(&self) -> bool {
        self.action.is_some() || self.recovery.is_some() || self.queued.is_some()
    }
    /// In a full swing he puts his whole body into it. Otherwise he only
    /// hurries to strike and to cover himself.
    pub fn haste(&self) -> f32 {
        let strikes = self.action.is_some() || self.drag.is_some() || self.queued.is_some();
        let body = BODY * if strikes { 1. - self.care } else { 1. };
        if strikes || self.guard {
            1. + ALL * self.action.as_ref().map_or(body, |cut| cut.wind.max(body))
        } else {
            0.65
        }
    }
    pub fn attacking(&self) -> bool {
        self.action.is_some()
    }
    /// Share of a cut that is over, once the blade is on its way.
    pub fn phase(&self) -> Option<f32> {
        self.action.as_ref().filter(|cut| cut.goes).map(Cut::phase)
    }
    /// He has let go, and the blade has not yet passed what it is meant for.
    pub fn goes_in(&self) -> bool {
        self.queued.is_some() || self.attacking() && self.phase().is_none_or(|t| t < 0.6)
    }

    /// How many metres farther ahead than on guard he sets his right foot.
    pub fn lunges(&self) -> f32 {
        self.lunge
    }

    /// He holds his guard against a cut.
    #[cfg(test)]
    pub fn covers(&self) -> bool {
        self.cover > 0.
    }

    /// The arm is drawn back and the blade on its way.
    #[cfg(test)]
    pub fn swinging(&self) -> bool {
        self.phase().is_some()
    }
    pub fn interrupt(&mut self, from: Guard, seconds: f32) {
        self.give_up(from, Vec3::ZERO, seconds);
    }

    /// His blade has met somebody. He draws the hand in as the stroke goes on,
    /// and the edge slices on through and out at the side. A blade that still
    /// goes back has only brushed him.
    pub fn slices(&mut self) {
        if let Some(cut) = &mut self.action
            && cut.phase() > BRUSHES
        {
            cut.bitten.get_or_insert(0.);
        }
    }

    /// Give up the stroke and move the grip along `out` before recovering.
    pub fn withdraw(&mut self, from: Guard, out: Vec3, seconds: f32) {
        self.give_up(from, out, seconds);
    }

    fn give_up(&mut self, from: Guard, out: Vec3, seconds: f32) {
        self.home(from, out, seconds, false);
        // The arm is not where he meant it to be.
        (self.place, self.glide, self.does) = (None, None, Does::Strikes);
        self.cover = 0.;
        self.drag = None;
        self.queued = None;
        self.easy = 0;
    }

    /// This stroke is over, and he brings the sword home.
    fn home(&mut self, from: Guard, out: Vec3, duration: f32, own: bool) {
        self.action = None;
        self.recovery = Some(Recovery {
            from,
            out,
            elapsed: 0.,
            duration,
            own,
        });
        self.load = 0.;
        self.wind = 0.;
        self.draw = None;
    }

    /// He does not run ahead of his own arm. This share of the time counts
    /// while it is behind where it was meant to be, and none while the sword
    /// is about to twist out of his hand, because something holds the blade.
    fn waits_for(&self, arm: Reached) -> f32 {
        let late = self
            .place
            .map_or(0., |own| way(own.place, arm.angle).min(1.));
        let twists = ((arm.slips - TWISTS[0]) / TWISTS[1]).clamp(0., 1.);
        (1. - (late - LATE[0]).max(0.) / LATE[1]).max(0.25) * (1. - twists)
    }

    /// A value between the one for haste and the one for care. For a cut from
    /// his left the blade goes back across the other man and his own chest.
    /// In haste it would hit both of them on its way.
    fn careful(&self, [hasty, careful]: [f32; 2]) -> f32 {
        let left = (self.last_angle.cos() - LEFT[0]) / (LEFT[1] - LEFT[0]);
        mix(hasty, careful, self.care.max(left.clamp(0., 1.)))
    }

    /// Where the arm goes on from, and how it moves.
    fn at(&self, arm: Reached) -> Motion {
        (self.place.filter(|own| way(own.place, arm.angle) < 0.4)).unwrap_or(Motion {
            place: arm.angle,
            pace: arm.rate.map(|v| v.clamp(-6., 6.)),
            gain: [0.; 7],
        })
    }

    /// The pose to reach for next. `able` is the share of his strength that he
    /// has, and `make` the sword in his hand.
    pub fn advance(&mut self, dt: f32, able: f32, make: &Make, arm: Reached) -> Sample {
        // A stroke that he has begun he ends as he began it.
        if self.drag.is_none() && !self.busy() {
            self.both = arm.both;
        }
        self.slow = make.slow(self.both);
        self.heavy = make.heft() > 0.;
        // One stroke ends where the next begins. Nobody brings the sword home
        // between them, or before he covers himself.
        if self.asked.is_some() || self.minds.is_some() || self.guard {
            if self.recovery.as_ref().is_some_and(|home| home.own) {
                self.recovery = None;
            }
            if (self.action.as_ref()).is_some_and(|cut| cut.phase() >= RUNS_OUT) {
                self.action = None;
                (self.load, self.wind, self.draw) = (0., 0., None);
                // Even the same stroke once more begins with a way back.
                self.does = Does::Rests;
            }
        }
        let idle = !self.busy() && self.minds.is_none();
        if let Some(rests) = self.spent.as_mut().filter(|_| idle) {
            *rests += dt;
            // He still holds it, and means to strike once more.
            if *rests > SPENT && self.hand.length() > SLOW {
                self.spent = None;
            }
        }
        if self.drag.is_none() && self.asked.is_some() && self.spent.is_none() {
            self.begin();
        }
        self.whips();
        // The mouse goes by his own time.
        self.hand *= (-dt / (WITHIN * pace(make))).exp();
        self.rested += dt;
        if self.rested > REST {
            self.easy = 0;
        }
        if let Some((pull, left)) = self.minds {
            self.minds = (left > dt).then_some((pull, left - dt));
            if (self.asked.is_none() || self.spent.is_some()) && self.begin() {
                (self.drag, self.minds) = (Some(pull), None);
                self.release();
            }
        }
        self.fatigue = (self.fatigue - dt * if self.busy() { 0.095 } else { 0.27 }).max(0.);
        let rest = self.rest();
        self.lunge = self.steps_out();
        if self.recovery.is_some() {
            return self.recover(dt, rest, arm);
        }
        self.means(dt, make);
        self.let_go(dt, able, make, arm);
        let strikes = self.drag.is_some() || self.queued.is_some() || self.action.is_some();
        if !strikes {
            self.draw = None;
            self.load = (self.load - dt * 4.2).max(0.);
            self.wind = 0.;
        }
        self.cover =
            (self.cover + dt * if self.guard && !strikes { COVERS } else { -4.6 }).clamp(0., 1.);
        let holds = self.holds();
        let ward = if self.sure > 0. {
            between(holds.cover, ward(holds, self.side), ease(self.sure))
        } else {
            holds.cover
        };
        let hands = if self.guard { ward } else { rest };
        let mut sample = Sample {
            pose: hands.on(rest.blend(ward, ease(self.cover))),
            effort: 0.,
            started: false,
            covering: self.cover >= 0.75,
        };
        if !strikes {
            if self.load > 0. {
                let line = self.present(make);
                let body = sample.pose.blend(form(line).body(line, 0.), self.load);
                sample.pose = sample.pose.on(body);
            }
            let does = if self.guard {
                Does::Covers
            } else {
                Does::Rests
            };
            sample.pose.joints = Some(self.go(does, sample.pose.joints.unwrap(), None, dt, arm));
            sample.pose.grip = arm.pose.grip;
            return sample;
        }
        let line = self.present(make);
        let form = self
            .action
            .as_ref()
            .map_or_else(|| form(line), |cut| cut.form);
        self.set_off(dt, &form, arm);
        let share = self.waits_for(arm);
        let mut phase = 0.;
        let mut by = Vec2::ZERO;
        if let Some(cut) = self.action.as_mut().filter(|cut| cut.goes) {
            let old = cut.phase();
            cut.elapsed += dt * share;
            phase = cut.phase().clamp(0., 1.);
            sample.started = old < 0.10 && phase >= 0.10;
            if (0.15..0.98).contains(&phase) {
                sample.effort = cut.effort;
            }
            by = toward(cut.aim, line.both) * meets(phase);
        }
        let mut trunk = sample.pose.blend(form.body(line, phase), self.load);
        if line.both {
            // Both arms go along with his chest.
            trunk.turn += ROUND * by.x;
            by.x *= 1. - ROUND;
        }
        // He bends down to a low mark.
        let low = (-by.y).max(0.);
        trunk.lean += 0.35 * low;
        trunk.hips.z -= 0.08 * low;
        // The shoulder rises with the hand.
        trunk.grip = arm.pose.grip;
        let turn = Some((form.arm(phase), by, trunk.turn));
        let mut joints = self.go(Does::Strikes, form.drawn, turn, dt, arm);
        let slices = (self.action.as_mut()).and_then(|cut| cut.bitten.as_mut());
        if let Some(t) = slices {
            *t += dt;
            let far = ease(*t / SLICES);
            for (joint, by) in joints.iter_mut().zip(SLICE) {
                *joint += by * far;
            }
        }
        sample.pose = Guard {
            joints: Some(joints),
            ..trunk
        };
        if phase >= 1. {
            let next = self.easy;
            self.home(sample.pose, Vec3::ZERO, HOME[0] + HOME[1] * line.wind, true);
            self.easy = next;
        }
        sample
    }

    /// He steps into a stroke as the blade sets off, and draws the foot back
    /// when that is over.
    fn steps_out(&self) -> f32 {
        let far = |wind| mix(LUNGE[0], LUNGE[1], wind);
        if let Some(home) = &self.recovery {
            let stays = home.own && home.elapsed < STAYS;
            return if stays { self.lunge } else { 0. };
        }
        match &self.action {
            Some(cut) if cut.goes => far(cut.wind),
            _ => self.lunge.min(GATHERS * far(self.wind)),
        }
    }

    /// The stroke that he is about.
    fn present(&self, make: &Make) -> Line {
        let (dir, wind) = (self.action.as_ref())
            .map_or((Vec2::from_angle(self.last_angle), self.wind), |cut| {
                (cut.direction, cut.wind)
            });
        Line {
            dir,
            wind,
            heft: make.heft(),
            both: self.both,
        }
    }

    /// Something has stopped him, or his cut has run out.
    fn recover(&mut self, dt: f32, rest: Guard, arm: Reached) -> Sample {
        let home = self.recovery.as_mut().unwrap();
        home.elapsed += dt;
        let (freeing, over) = (home.freeing(), home.elapsed >= home.duration);
        let (from, duration) = (home.from, home.duration);
        let t = home.elapsed / duration;
        let pose = freeing.unwrap_or_else(|| {
            let joints = self.go(Does::Rests, rest.joints.unwrap(), None, dt, arm);
            Guard {
                joints: Some(joints),
                grip: arm.pose.grip,
                ..rest.on(from.blend(rest, ease(t)))
            }
        });
        if over {
            self.recovery = None;
        }
        Sample {
            pose,
            effort: 0.,
            started: false,
            covering: false,
        }
    }

    /// Where the arm is meant to be in this step on its way to `goal`, or on
    /// from there through a cut, with the turn that meets what he aims at.
    fn go(
        &mut self,
        does: Does,
        goal: Angles,
        cut: Option<(Angles, Vec2, f32)>,
        dt: f32,
        arm: Reached,
    ) -> Angles {
        // With another hold he goes over to it as from one stroke to the next.
        // Before his first step he is nowhere yet and begins right there.
        let most = match does {
            Does::Strikes => TURNS * dt,
            Does::Rests => LEAPS,
            Does::Covers => f32::MAX,
        };
        let jumps = self.place.is_some() && way(goal, self.goal) > most;
        if does != self.does || jumps {
            let from = self.at(arm);
            let far = way(from.place, goal);
            let slow = self.slow;
            let [swift, least] = [SWIFT, LEAST].map(|it| self.careful(it));
            // To cover himself he is as fast as he can be.
            self.glide = match does {
                Does::Covers => None,
                Does::Strikes => Some(slow * (swift * far.sqrt()).clamp(least, 0.60)),
                Does::Rests => {
                    let own = self.recovery.as_ref().map_or(0., |home| home.duration);
                    Some((slow * (CALM * far.sqrt()).clamp(0.25, 0.9)).max(own))
                }
            }
            .map(|long| Glide::new(from, goal, long));
            self.does = does;
        }
        self.goal = goal;
        let share = self.waits_for(arm);
        let mut to = cut.map_or(goal, |(to, ..)| to);
        if let Some(glide) = &mut self.glide {
            glide.go_on(dt * share);
            let left = glide.left();
            to = std::array::from_fn(|k| to[k] + left[k]);
        }
        if let Some((_, by, chest)) = cut {
            to = about(to, by, chest);
        }
        let rests = Motion {
            place: to,
            ..Motion::default()
        };
        let went = self.place.filter(|_| dt > 0.);
        self.place = Some(went.map_or(rests, |own| own.goes_on(to, dt)));
        to
    }

    /// While the button is down or its stroke waits he turns to where the
    /// mouse has pulled him, and winds up.
    fn means(&mut self, dt: f32, make: &Make) {
        let Some(offset) = self.drag.or(self.queued).map(|pull| self.meant(pull)) else {
            return;
        };
        self.held += dt;
        let way = -offset;
        let delta = Vec2::from_angle(self.last_angle).angle_to(way);
        self.last_angle = if self.load < 0.04 {
            way.to_angle()
        } else {
            self.last_angle + delta.clamp(-dt * 15., dt * 15.)
        };
        if self.drag.is_some() && self.load > 0.4 {
            let held = if self.asked.is_some() { self.held } else { 0. };
            let far = (held - HELD[0]) / (HELD[1] - HELD[0]);
            let goal = far.clamp(0., room(self.present(make)));
            let able = (self.slow * if self.both { BOTH } else { 1. }).recip();
            let most = WINDING * able;
            let want = (ENDS * (goal - self.wind)).clamp(-most, most);
            let gain = GAINS * able * dt;
            self.winds += (want - self.winds).clamp(-gain, gain);
            self.wind = (self.wind + self.winds * dt).clamp(0., 1.);
        } else {
            self.winds = 0.;
        }
    }

    /// The button is up, and he is near enough. That decides the stroke.
    fn let_go(&mut self, dt: f32, able: f32, make: &Make, arm: Reached) {
        let waits = self.far || self.both && arm.waits;
        if self.queued.is_some() && waits && self.comes < COMES {
            self.comes += dt;
            return;
        }
        let Some(offset) = self.queued.take() else {
            return;
        };
        self.easy += 1;
        self.rested = 0.;
        // A wound-up arm swings along the line that it was drawn for.
        let dir = if self.wind > 0. {
            Vec2::from_angle(self.last_angle)
        } else {
            -offset.normalize()
        };
        // He swings from as far back as his arm has come. Hardly drawn back
        // at all, it is still a quick cut.
        let mut line = Line {
            dir,
            wind: self.wind,
            heft: make.heft(),
            both: self.both,
        };
        let most = room(line);
        let far = self.wind.min(wound(line, arm.angle)) / most;
        line.wind = most * ((far - EARLY) / (1. - EARLY)).max(0.);
        line.dir = settle(line);
        self.wind = line.wind;
        let form = form(line);
        let strength = 0.79 + 0.21 * ease(self.held / 0.34);
        let able = able * (1. - 0.38 * self.fatigue);
        self.fatigue = (self.fatigue + strength * (0.16 + 0.20 * line.wind)).min(1.);
        // Across his own chest he has less room to put his body into it. With
        // both hands the form itself already comes back less far.
        let left = ((line.dir.x - 0.7) / 0.2).clamp(0., 1.);
        let slower = if self.both {
            1.
        } else {
            1. + NARROW * left * line.wind
        };
        self.action = Some(Cut {
            waited: 0.,
            elapsed: 0.,
            duration: TIME * form.time * longer(able) * slower,
            effort: strength * (1. + 0.6 * line.wind) * able,
            direction: line.dir,
            wind: line.wind,
            form,
            goes: false,
            aim: None,
            bitten: None,
        });
    }

    /// He is as far drawn back as his arm has come. Far enough, the cut sets
    /// off, and the hips go first.
    fn set_off(&mut self, dt: f32, form: &Form, arm: Reached) {
        if self.action.as_ref().is_some_and(|cut| cut.goes) {
            self.load = (self.load + dt * 4.).min(1.);
            return;
        }
        let left = way(form.drawn, arm.angle);
        let far = self.draw.get_or_insert(left);
        *far = far.max(left);
        let done = 1. - left / far.max(0.05);
        self.load = self.load.max(done.min(self.load + dt * 6.));
        let read = self.held >= READS;
        let [draws, nearly] = [DRAWS, NEARLY].map(|it| self.careful(it));
        if let Some(cut) = self.action.as_mut() {
            self.held += dt;
            cut.waited += dt;
            if self.load > draws && left < nearly && read || cut.waited > WAITS * self.slow {
                (cut.goes, cut.aim) = (true, self.aim);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A man whose arm is always where he means it to be.
    #[derive(Default)]
    struct Man {
        make: &'static Make,
        stroke: Stroke,
        arm: Reached,
        /// Which way his cuts went.
        ways: Vec<Vec2>,
    }

    impl Man {
        /// One with a sword for one hand, and one with the long one.
        fn both() -> [Self; 2] {
            [false, true].map(|both| Self {
                make: (Make::all().iter())
                    .find(|make| make.left.is_some() == both)
                    .unwrap(),
                arm: Reached {
                    both,
                    ..Reached::default()
                },
                ..Self::default()
            })
        }

        fn step(&mut self) -> Sample {
            let sample = self.stroke.advance(1. / 120., 1., self.make, self.arm);
            self.arm.angle = sample.pose.joints.unwrap_or(self.arm.angle);
            if sample.started {
                self.ways
                    .push(self.stroke.action.as_ref().unwrap().direction);
            }
            sample
        }

        /// The button goes down and up again within a few steps, and the hand
        /// hardly moves.
        fn clicks(&mut self, at: &[usize], steps: usize) {
            for i in 0..steps {
                if at.contains(&i) {
                    self.stroke.press(true);
                    self.stroke.drag(Vec2::new(4., -6.));
                }
                if at.contains(&i.wrapping_sub(8)) {
                    self.stroke.press(false);
                }
                self.step();
            }
        }
    }

    #[test]
    fn a_plain_click_is_a_quick_cut() {
        let mut man = Man::default();
        man.clicks(&[0], 200);
        // From over his right shoulder down to the left.
        assert!(man.ways.len() == 1 && man.ways[0].x < -0.5 && man.ways[0].y < -0.5);
        assert!(!man.stroke.busy());
        // Not even a frame lies between the button's two ways.
        let mut man = Man::default();
        man.stroke.press(true);
        man.stroke.press(false);
        man.clicks(&[], 200);
        assert_eq!(man.ways.len(), 1);
        // The other button takes it back.
        let mut man = Man::default();
        man.stroke.press(true);
        man.stroke.cover(true);
        man.stroke.press(false);
        man.stroke.cover(false);
        man.clicks(&[], 200);
        assert!(man.ways.is_empty());
    }

    /// Whoever clicks on and on strikes from another side each time, and no
    /// click that came a little early is lost.
    #[test]
    fn click_after_click_strikes_from_all_sides() {
        let mut man = Man::default();
        man.clicks(&[0, 70, 140, 210], 460);
        assert_eq!(man.ways.len(), 4, "{:?}", man.ways);
        for two in man.ways.windows(2) {
            assert!(two[0].distance(two[1]) > 0.5, "{:?}", man.ways);
        }
        // After a rest he begins again with the first.
        man.clicks(&[230], 460);
        assert!(man.ways.len() == 5 && man.ways[4].distance(man.ways[0]) < 0.01);
    }

    /// The mouse decides from where he strikes, and holding the button how
    /// hard.
    #[test]
    fn holding_winds_up_and_a_pull_gives_the_way() {
        let swing = |pull: Vec2, steps: usize| {
            let mut man = Man::default();
            man.stroke.press(true);
            for i in 0..steps + 60 {
                if i < 10 {
                    man.stroke.drag(pull / 10.);
                }
                if i == steps {
                    man.stroke.press(false);
                }
                man.step();
                if let Some(cut) = &man.stroke.action {
                    return (cut.direction, cut.wind);
                }
            }
            panic!("no cut")
        };
        assert!(swing(Vec2::ZERO, 12).1 <= 0.);
        assert!(swing(Vec2::ZERO, 130).1 > 0.9);
        let (way, wind) = swing(Vec2::new(120., 0.), 14);
        assert!(way.x < -0.9 && wind <= 0.);
        let (way, wind) = swing(Vec2::new(0., 120.), 130);
        assert!(way.y < -0.9 && wind > 0.9);
    }

    /// The hand whips back while he still holds the button, and the blade goes
    /// with it. Slashed back once more it cuts the other way.
    #[test]
    fn the_blade_goes_along_with_a_hand_that_whips_back() {
        let mut man = Man::default();
        man.stroke.press(true);
        let mut goes = vec![];
        for i in 0..260 {
            man.stroke.drag(match i {
                0..8 => Vec2::new(12., 0.),
                50..58 | 110..118 => Vec2::new(if i < 60 { -20. } else { 20. }, 0.),
                _ => Vec2::ZERO,
            });
            let before = man.ways.len();
            man.step();
            if man.ways.len() > before {
                goes.push((i, man.ways[before]));
            }
        }
        let [(first, left), (second, right)] = goes[..] else {
            panic!("{goes:?}")
        };
        assert!((50..75).contains(&first) && left.x < -0.9, "{goes:?}");
        assert!((110..170).contains(&second) && right.x > 0.9, "{goes:?}");
        // The button that is still down means nothing after that.
        man.stroke.press(false);
        man.clicks(&[], 120);
        assert_eq!(man.ways.len(), 2);
    }

    /// Slowly led round to the other side, the sword only follows.
    #[test]
    fn a_slow_hand_does_not_strike() {
        let mut man = Man::default();
        man.stroke.press(true);
        man.stroke.drag(Vec2::new(120., 0.));
        for _ in 0..240 {
            man.stroke.drag(Vec2::new(-1., 0.));
            man.step();
        }
        assert!(man.ways.is_empty() && man.stroke.last_angle.cos() > 0.9);
    }

    /// Whoever flicks the mouse aside and clicks means that side.
    #[test]
    fn a_flick_just_before_the_click_says_the_way() {
        for (rests, sideways) in [(2, true), (60, false)] {
            let mut man = Man::default();
            for _ in 0..4 {
                man.stroke.drag(Vec2::new(-35., 0.));
                man.step();
            }
            man.clicks(&[], rests);
            man.clicks(&[0], 90);
            assert_eq!(man.ways[0].x > 0.95, sideways, "{:?}", man.ways);
        }
    }

    #[test]
    fn short_gestures_survive_one_refresh() {
        let mut man = Man::default();
        assert!(man.stroke.begin());
        man.stroke.drag(Vec2::new(28., -48.));
        man.stroke.release();
        assert!(man.stroke.busy());
        let samples: Vec<_> = (0..200).map(|_| man.step()).collect();
        assert_eq!(samples.iter().filter(|p| p.started).count(), 1);
        assert!(samples.iter().any(|s| s.effort > 0.4));
        assert!(!man.stroke.busy());
    }

    /// An arm that something holds fast strikes all the same after a while,
    /// and does not stay drawn for good.
    #[test]
    fn he_does_not_wait_for_an_arm_that_is_held_up() {
        let mut stroke = Stroke::default();
        stroke.press(true);
        stroke.press(false);
        let still = Reached::default();
        let starts = (0..120)
            .filter(|_| {
                stroke
                    .advance(1. / 120., 1., Default::default(), still)
                    .started
            })
            .count();
        assert_eq!(starts, 1);
    }

    /// Whatever he does next, his arm goes on from where it is and as fast as
    /// it moves. No joint jumps.
    #[test]
    fn one_movement_leads_into_the_next() {
        for mut man in Man::both() {
            let mut dice = 77u32;
            let mut roll = |n: u32| {
                dice = dice.wrapping_mul(1664525).wrapping_add(1013904223);
                (dice >> 8) % n
            };
            man.step();
            let (mut last, mut pace) = (man.arm.angle, [0f32; 7]);
            let mut worst = [0f32; 2];
            for i in 0..12000 {
                if i % 24 == 0 {
                    match roll(6) {
                        0 | 1 => man.stroke.press(true),
                        2 | 3 => man.stroke.press(false),
                        4 => man.stroke.cover(roll(3) == 0),
                        _ => {
                            let pull = Vec2::new(roll(400) as f32 - 200., roll(400) as f32 - 200.);
                            man.stroke.drag(pull);
                        }
                    }
                }
                man.stroke.fatigue = 0.;
                // How he covers himself is not one of his strokes.
                let covers = man.stroke.cover > 0.;
                man.step();
                for k in 0..7 {
                    let now = (man.arm.angle[k] - last[k]) * 120.;
                    if !covers && man.stroke.cover <= 0. {
                        worst[0] = worst[0].max(now.abs());
                        worst[1] = worst[1].max((now - pace[k]).abs() * 120.);
                    }
                    pace[k] = now;
                }
                last = man.arm.angle;
            }
            let id = &man.make.id;
            println!("{id}: {:.1} rad/s and {:.0} rad/s2", worst[0], worst[1]);
            assert!(worst[0] < 20. && worst[1] < 600.);
            assert!(man.ways.len() > 40);
        }
    }

    /// He takes the long sword into both hands, or has to do with one again.
    /// Nothing changes within a stroke, and his arm does not leap.
    #[test]
    fn the_other_hand_comes_between_two_strokes() {
        let [_, mut man] = Man::both();
        man.arm.both = false;
        let (mut last, mut worst) = (None, 0f32);
        for i in 0..1300 {
            if i < 1200 && i % 200 == 0 {
                man.stroke.press(true);
                man.stroke.press(false);
            }
            // Always in the middle of a stroke.
            if i < 1200 && i % 400 == 40 {
                man.arm.both = !man.arm.both;
            }
            let was = man.stroke.both;
            man.step();
            assert!(was == man.stroke.both || man.stroke.action.is_none());
            let far = last.map_or(0., |last| way(man.arm.angle, last) * 120.);
            worst = worst.max(far);
            last = Some(man.arm.angle);
        }
        assert!(man.ways.len() == 6 && man.stroke.both, "{:?}", man.ways);
        assert!(worst < 20., "{worst:.0} rad/s");
        // The blade does not set off before the hand is there, and not much
        // later if it cannot come at all.
        let [_, mut man] = Man::both();
        man.arm.waits = true;
        man.step();
        man.clicks(&[0], 60);
        assert!(man.ways.is_empty());
        man.clicks(&[], 160);
        assert_eq!(man.ways.len(), 1);
    }

    /// The same stroke again, asked for before the first has run out. His
    /// arm goes all the way back to where it was drawn.
    #[test]
    fn the_same_stroke_again_needs_the_way_back() {
        for i in 0..16 {
            let pull = 120. * Vec2::from_angle(i as f32 * std::f32::consts::PI / 8.);
            let mut man = Man::default();
            man.step();
            let (mut last, mut worst) = (man.arm.angle, 0f32);
            for i in 0..400 {
                if i % 60 == 20 {
                    man.stroke.press(true);
                    man.stroke.drag(pull);
                }
                if i % 60 == 28 {
                    man.stroke.press(false);
                }
                man.step();
                worst = worst.max(way(man.arm.angle, last) * 120.);
                last = man.arm.angle;
            }
            assert!(man.ways.len() > 2, "{pull}: {:?}", man.ways);
            // The fastest cut has 23.
            assert!(worst < 30., "{pull}: {worst:.0} rad/s");
        }
    }

    /// Neighbouring ways need neighbouring arms, except where he has to
    /// choose between two.
    #[test]
    fn the_arm_changes_gently_with_the_way() {
        let mut jumps = 0;
        for wind in [0., 0.5, 1.] {
            for (heft, both) in [(0., false), (0.5, false), (1., false), (1., true)] {
                for i in 0..720 {
                    let a = i as f32 * std::f32::consts::PI / 360.;
                    let [x, y] = [a, a + 0.001].map(|angle| {
                        let dir = Vec2::from_angle(angle);
                        form(Line {
                            dir,
                            wind,
                            heft,
                            both,
                        })
                    });
                    jumps += usize::from(way(x.drawn, y.drawn).max(way(x.end, y.end)) > 0.02);
                }
            }
        }
        assert!(jumps <= 12 * 4, "{jumps}");
    }
}
