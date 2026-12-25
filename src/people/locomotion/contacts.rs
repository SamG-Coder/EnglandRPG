//! Each support stores a world-space patch of ground. Only the lifted shoe
//! is retargeted, so planted feet stay fixed as the body turns.
use super::{PI, Quat, Rigid, Vec2, Vec3, curves, gain, ramp, side, wrap};
use crate::people::{life::Nature, stride::Sole};
use std::f32::consts::TAU;

#[derive(Clone, Copy)]
struct Patch {
    centre: Vec3,
    rotation: Quat,
    yaw: f32,
}

impl Patch {
    fn at(xy: Vec2, yaw: f32, ground: &impl Fn(Vec2) -> f32) -> Self {
        let x = Vec2::from_angle(yaw);
        let y = x.perp();
        // Sample both sides at the heel and ball, in metres. The centre
        // follows the sole plane rather than copying a single noisy height.
        let sample = |dx, dy| ground(xy + dx * x + dy * y);
        let a = sample(-0.04, 0.04);
        let b = sample(0.04, 0.04);
        let c = sample(-0.04, -0.16);
        let d = sample(0.04, -0.16);
        let dx = ((b + d - a - c) / 0.16).clamp(-0.55, 0.55);
        let dy = ((a + b - c - d) / 0.40).clamp(-0.60, 0.60);
        let normal = Vec3::new(-dx, -dy, 1.).normalize();
        let rotation = Quat::from_rotation_z(yaw) * Quat::from_rotation_arc(Vec3::Z, normal);
        let crown = rotation * Vec3::new(0., -0.145, 0.);
        let mut height = ground(xy + crown.truncate()) - crown.z;
        for (width, length, rise) in [
            (0.041, 0.055, 0.),
            (0.061, -0.081, 0.001),
            (0.049, -0.158, 0.),
            (0.034, -0.19, 0.),
            (0.022, -0.217, 0.006),
        ] {
            for lateral in [-width, width] {
                let p = rotation * Vec3::new(lateral, length, rise);
                height = height.max(ground(xy + p.truncate()) - p.z);
            }
        }
        Self {
            centre: xy.extend(height),
            rotation,
            yaw,
        }
    }
}

#[derive(Clone, Copy)]
struct Swing {
    from: Vec3,
    origin: Vec2,
    bearing: f32,
    progress: f32,
    beats: f32,
    lift: f32,
    /// How far the sole was turned up as it left the ground, on the ball and
    /// on the tip of the toe.
    bend: f32,
    tip: f32,
    /// No two steps come down quite alike.
    stray: Vec2,
    stride: bool,
}

#[derive(Clone)]
pub(super) struct Foot {
    i: usize,
    pad: Patch,
    swing: Option<Swing>,
    age: f32,
    roll: f32,
    /// How far all of it is turned up on the tip of the toe.
    tip: f32,
    toe: f32,
    strike: f32,
    /// Heel raised further than the stride asks, for want of leg length.
    rise: f32,
    /// How far the boot is held back within reach of the leg.
    tether: Vec3,
    /// How much he swivels on the ball of this foot, up to one.
    swivel: f32,
    /// Where it will come down, as he sees it from here, and in how many
    /// seconds.
    lands: Option<(Patch, f32)>,
}

// What of his nature shows in his steps, among the draws of the body.
const CADENCE: u64 = 50;
const STRAY: u64 = 51; // and 52

// Stagger, then narrow towards the regular lanes at a run. Settle onto
// these targets through the normal release and plant, never slide a boot.
const GUARD: Vec2 = Vec2::new(0.081, 0.209);
const GUARD_YAW: [f32; 2] = [-0.105, 0.442];
/// Metres by which the boot that carries him may lie behind him as he starts,
/// and how far away from him it may be at any slow pace.
const BEHIND: f32 = 0.17;
const FAR: f32 = 0.50;
/// How far his toes bend up against the foot, in radians.
const TOES: f32 = 1.;

/// The boot that goes first. He means to begin with the `near` one, but the
/// other must not be far behind him while it carries him alone.
fn starts(near: usize, behind: [f32; 2]) -> usize {
    let stays = 1 - near;
    if behind[stays] > BEHIND.max(behind[near] + 0.08) {
        stays
    } else {
        near
    }
}

/// Keep room between the insides of the boots when a trailing foot is
/// still facing across a turn. The toe reaches further than the heel.
fn lane(side: f32, bearing: f32, room: f32) -> f32 {
    let s = side * bearing.sin();
    room + (-0.169 * s).max(0.067 * s)
}

impl Foot {
    pub fn shift(&mut self, by: Vec3) {
        self.pad.centre += by;
        if let Some(swing) = &mut self.swing {
            swing.from += by;
            swing.origin += by.truncate();
        }
        if let Some((pad, _)) = &mut self.lands {
            pad.centre += by;
        }
    }

    pub(super) fn planted(
        i: usize,
        centre: Vec2,
        yaw: f32,
        pace: &Pace,
        ground: &impl Fn(Vec2) -> f32,
    ) -> Self {
        let (at, bearing) = pace.stance(i);
        let at = centre + Vec2::from_angle(yaw).rotate(at);
        Self {
            i,
            pad: Patch::at(at, yaw + bearing, ground),
            swing: None,
            age: 1.,
            roll: 0.,
            tip: 0.,
            toe: 0.,
            strike: 0.,
            rise: 0.,
            tether: Vec3::ZERO,
            swivel: 0.,
            lands: None,
        }
    }

    /// Nobody can stay twisted over a boot that stands. As the body turns away
    /// from it, it comes along on the ball of the foot, late and then wholly.
    fn swivel(&mut self, travel: &Travel, pace: &Pace, dt: f32, ground: &impl Fn(Vec2) -> f32) {
        let own = side(self.i) * pace.splay[self.i];
        let off = wrap(self.pad.yaw - travel.yaw - own);
        let share = if off * travel.turned < 0. {
            pace.either(ramp(0.25, 0.75, off.abs()), 0.)
        } else {
            0.
        };
        let speed = (travel.turned / dt.max(1e-6)).abs();
        self.swivel += (share * ramp(0., 2., speed) - self.swivel) * gain(dt, 22.);
        if share > 0. {
            let ball = |yaw| Vec2::from_angle(yaw).rotate(Vec2::new(0., -0.135));
            let yaw = self.pad.yaw + share * travel.turned;
            let centre = self.pad.centre.truncate() + ball(self.pad.yaw) - ball(yaw);
            self.pad = Patch::at(centre, wrap(yaw), ground);
        }
    }

    /// A trailing heel comes up rather than pull the hips down. `short` is
    /// the height they lack, or the height to spare when negative.
    pub(super) fn relieve(
        &mut self,
        short: f32,
        centre: Vec3,
        inverse: Quat,
        pace: &Pace,
        dt: f32,
    ) {
        self.tether = Vec3::ZERO;
        let behind = (inverse * (self.pad.centre - centre)).y;
        let limit = if self.roll < 0. {
            0.
        } else {
            0.6 * ramp(0.01, 0.09, behind)
        };
        // Raising the heel by a radian lifts this ankle about 15 cm.
        let want = (self.rise + short / 0.15).clamp(0., limit);
        let change = dt * (10. + 14. * pace.run);
        // Once off the ground the heel sinks again without hurry.
        let hurry = self.swing.as_ref().map_or(1., |s| 0.4 + s.progress.powi(2));
        self.rise += (want - self.rise).clamp(-hurry * change, change);
        self.spare_toes(pace);
    }

    /// His toes and the leather over them bend no further.
    fn spare_toes(&mut self, pace: &Pace) {
        let left = (TOES - self.toe).max(0.);
        self.rise = self.rise.min(pace.either(left, 1.));
    }

    /// Leg length he may lack while this boot is in the air. None at all is
    /// left by the time it lands.
    pub(super) fn slack(&self) -> f32 {
        let left = |s: &Swing| 1. - ramp(0.80, 1., s.progress);
        self.swing.as_ref().map_or(0., |s| 0.07 * left(s))
    }

    pub(super) fn hold_back(&mut self, by: Vec3) {
        self.tether = by;
    }

    pub(super) fn is_up(&self) -> bool {
        self.swing.is_some()
    }

    /// Where its ball stands, if it does. He may swivel on that.
    #[cfg(test)]
    pub(super) fn stands(&self) -> Option<Vec2> {
        let ball = Vec2::from_angle(self.pad.yaw).rotate(Vec2::new(0., -0.135));
        (!self.is_up()).then(|| self.pad.centre.truncate() + ball)
    }

    /// The boot in the air as it will stand, and in how many seconds.
    pub(super) fn lands(&self) -> Option<(Self, f32)> {
        let (pad, left) = self.lands?;
        let there = Self {
            pad,
            swing: None,
            roll: self.strike,
            tip: 0.,
            toe: 0.,
            rise: 0.,
            tether: Vec3::ZERO,
            ..self.clone()
        };
        Some((there, left))
    }

    /// World to pelvis-relative coordinates. The heel accepts the first
    /// load, the toe stays planted as the heel rises for push-off.
    pub(super) fn local(&self, root: Vec3, inverse: Quat, sole: f32) -> Sole {
        let x = side(self.i) * 0.087;
        let rotation = inverse * self.pad.rotation;
        let centre = self.pad.centre + self.tether;
        let offset = inverse * (centre - root) - rotation * Vec3::new(x, 0., sole);
        let tip = Vec3::new(x, -0.205, sole);
        let base = Rigid { rotation, offset }.child(tip, Quat::from_rotation_x(self.tip));
        // Hinge inside the ball of the foot. Toe counter-rotation about
        // the same joint keeps the sole still without crushing the upper.
        let ball = Vec3::new(x, -0.135, sole + 0.036);
        let heel = Vec3::new(x, 0.069, sole);
        let roll = self.roll + self.rise;
        let bent = self.toe + self.rise.min(roll.max(0.));
        let pivot = if roll < 0. { heel } else { ball };
        let foot = base.child(pivot, Quat::from_rotation_x(roll));
        let toe = foot.child(ball, Quat::from_rotation_x(-bent));
        Sole { foot, toe }
    }

    /// How far his boot reaches below the ground that it is held over, bent
    /// as it is now. The heel, the ball and the tip of the toe can be lowest.
    fn depth(&self) -> f32 {
        let turn = |p: Vec2, about: Vec2, by: f32| about + Vec2::from_angle(by).rotate(p - about);
        let [heel, ball, tip] = [0.069, -0.135, -0.205].map(|y| Vec2::new(y, 0.));
        let hinge = ball + Vec2::Y * 0.036;
        let roll = self.roll + self.rise;
        let bent = self.toe + self.rise.min(roll.max(0.));
        let about = if roll < 0. { heel } else { hinge };
        let toe = turn(tip, hinge, -bent);
        let low = |p: Vec2| turn(turn(p, about, roll), tip, self.tip).y;
        -low(heel).min(low(ball)).min(low(toe))
    }

    fn lift(&mut self, travel: &Travel, beats: f32, height: f32, stride: bool) {
        let stray = if stride { travel.stray } else { Vec2::ZERO };
        self.roll += std::mem::take(&mut self.rise);
        self.toe = self.roll.max(0.);
        self.swing = Some(Swing {
            from: self.pad.centre,
            origin: travel.local(self.pad.centre.truncate()),
            bearing: wrap(self.pad.yaw - travel.yaw),
            progress: 0.,
            beats,
            lift: height,
            bend: self.roll,
            tip: self.tip,
            stray,
            stride,
        });
    }

    /// `alone` while the other boot is in the air and this one carries him,
    /// `next` if it has been on the ground longer than the other.
    /// Tells how many beats a step takes that he has to make out of turn.
    fn support(
        &mut self,
        travel: &Travel,
        pace: &Pace,
        dt: f32,
        [settle, alone, next]: [bool; 3],
        ground: &impl Fn(Vec2) -> f32,
    ) -> Option<f32> {
        // The leg has drawn it along, and there it stays.
        let drawn = std::mem::take(&mut self.tether).truncate();
        if drawn != Vec2::ZERO {
            self.pad = Patch::at(self.pad.centre.truncate() + drawn, self.pad.yaw, ground);
        }
        self.swivel(travel, pace, dt, ground);
        // Only a run takes both boots off the ground, one after the other.
        let flight = !alone || travel.support < 1.;
        let i = self.i;
        let phase = (pace.phase + i as f32) % 2.;
        self.age += dt;
        let local = travel.local(self.pad.centre.truncate());
        let bearing = wrap(self.pad.yaw - travel.yaw);
        let crossed = local.x * side(i) < -pace.either(0.10, 0.022)
            || local.x.abs() > pace.either(0.34, 0.236);
        let far = pace.either(0.70, 0.472 + 0.032 * pace.run);
        let before = pace.either(0.46, 0.331 + pace.ahead(i));
        let behind = local.y > far || local.y < -before;
        let pivot = bearing.abs() > pace.either(1.25, 0.78);
        // On guard he moves whichever foot is wrong. Otherwise they take turns,
        // but no leg is longer than it is.
        let out = !pace.guard && local.length() > 0.62;
        let wrong = (pace.guard || next) && (crossed || behind || pivot);
        let recover = pace.moving && !alone && (wrong || out);
        // Walking freely he lets go in the tick within which the time is up.
        // A whole tick later the body would have left the boot behind.
        let soon = phase + pace.either(pace.rate * dt, 0.);
        let lift = pace.moving && soon >= travel.support && phase < 1.985 && self.age >= 0.09;
        let trailing = pace.moving && local.y > 0.;
        let [push, tip] = if trailing {
            let [free, tip] = curves::push(phase, travel.support, pace.run);
            let guarded = ramp(travel.support - 0.385, travel.support - 0.028, phase)
                * (0.54 + 0.32 * pace.run);
            [pace.either(free.min(TOES), guarded), pace.either(tip, 0.)]
                .map(|angle| angle * pace.amount)
        } else if !pace.moving && local.y > 0.25 {
            [self.roll.max(0.), 0.]
        } else {
            [0.; 2]
        };
        // The heel has to be off the ground for that.
        let push = push.max(0.16 * self.swivel);

        let left = pace.either(
            curves::settle(self.age * pace.rate),
            1. - ramp(0., 0.11 - 0.054 * pace.run, self.age),
        );
        let strike = self.strike * left;
        let change = dt * (8. + 6. * pace.run);
        self.roll += (strike + push - self.roll).clamp(-change, change);
        self.tip += (tip - self.tip).clamp(-change, change);
        self.toe = self.roll.max(0.);
        self.spare_toes(pace);
        if lift && flight || recover {
            // On guard the boot comes down again within a fifth of a second,
            // however early in the stride it had to go.
            let quick = if pace.guard { 0.18 * pace.rate } else { 2. };
            let beats = (2. - phase).max(0.26).min(quick);
            let extra = !lift && !pace.guard;
            let beats = if extra {
                (0.28 * pace.rate).clamp(0.26, 0.8)
            } else {
                beats
            };
            self.lift(travel, beats, travel.lift, true);
            return extra.then_some(beats);
        } else if settle {
            // A quiet shift of stance carries little weight. Keep the toe
            // close to the ground when drawing the boot back under the hip.
            let step = pace.guard && local.distance(pace.stance(i).0) > 0.12;
            let lift = if step { 0.045 } else { 0.024 };
            let [time, lift] = if pace.guard {
                [0.20, lift]
            } else {
                pace.on_the_spot()
            };
            self.lift(travel, pace.rate * time, lift, step);
        }
        None
    }

    fn swing(
        &mut self,
        dt: f32,
        pace: &Pace,
        travel: &Travel,
        hurry: f32,
        ground: &impl Fn(Vec2) -> f32,
    ) -> bool {
        let swing = self.swing.as_mut().unwrap();
        // Do not stretch the last swing over a complete slow stride as
        // the root brakes. A boot already in the air still needs to land.
        let mut beat = pace.rate * dt * hurry / swing.beats;
        if !pace.moving {
            beat = beat.max(dt / if swing.stride { 0.22 } else { 0.32 });
        }
        let left = 1. - swing.progress;
        swing.progress += beat;
        swing.stride |= pace.moving;
        let swing = *swing;
        // Snap the final fraction of a millisecond. A rounding remainder
        // must not drag a heel forward for another whole contact tick.
        let t = if swing.progress >= 0.9995 {
            1.
        } else {
            swing.progress
        };
        // The boot lands at its own moment within the tick. Looking ahead
        // by a part of the tick then finds the same place on the ground.
        let travel = &travel.at((left / beat).min(1.));
        let transfer = ramp(0., 1., t);
        let run = pace.run;
        let s = side(self.i);
        // Place the heel in the moving frame, so braking shortens the
        // stride. The drift term eases the foot to rest at contact.
        let velocity = travel.velocity;
        let step = velocity.y / pace.rate;
        let lead = pace.either(
            (step * travel.lead).clamp(-0.42, 0.22),
            (step * 0.415).clamp(-0.29 + 0.025 * run, 0.18),
        ) / (1. + 0.5 * velocity.x.abs());
        let width = pace.either(
            0.087 - 0.029 * pace.amount - 0.012 * run,
            0.087 - 0.006 * pace.amount + 0.012 * run,
        ) + velocity.x.abs().min(1.5) * 0.038
            + (velocity.x * s * 0.070).clamp(-0.006, 0.106);
        let farther = pace.ahead(self.i);
        let bias = if pace.guard {
            pace.on_guard(self.i).0 * (1. - pace.amount * 0.81)
                - Vec2::Y * (farther * (1. - pace.amount))
        } else {
            Vec2::Y * (s * (1. - pace.amount) * pace.stagger)
        };
        // On the spot he puts it where it can stay for the next step, or for
        // good.
        let round = s * (s * pace.round).clamp(-0.40, 0.70);
        let still = pace.either(1. - ramp(0., 0.35, pace.amount), 0.);
        let goal = Vec2::new(s * width, lead) + bias + swing.stray;
        let goal = Vec2::from_angle(still * round).rotate(goal);
        let drift = (transfer - t) * (1. - 3.25 * t * (1. - t));
        let drift = drift * (1. - 0.65 * run * (1. - ramp(0.79, 1., t)));
        let drift = pace.either(curves::drift(t, run), drift);
        let carry = velocity * (swing.beats / pace.rate);
        let way = pace.either(curves::way(t, run), transfer);
        let mut xy = swing.origin.lerp(goal, way) + drift * carry;
        // In a turn the foot comes down ahead of the hips. It turns out more
        // easily than in.
        let aside = (0.74 * velocity.x).clamp(-0.72, 0.72);
        let ahead = s * (0.6 * aside + 0.2 * pace.turning);
        let ahead = s * ahead.clamp(-0.40, 0.70);
        let ahead = pace.either(ahead + (round - ahead) * still, aside);
        let there = ahead
            + if pace.guard {
                pace.on_guard(self.i).1 * (1. - pace.amount)
            } else {
                s * pace.splay[self.i]
            };
        let bearing = swing.bearing * (1. - ramp(0., 0.56, t)) + there * transfer;
        let arch = (PI * t).sin().powi(2);
        // Widen around the planted toe before crossing the other leg.
        // Where the foot opens a turn on the spot it goes back as well, and
        // its heel comes to lie behind the other one.
        let base = |bearing: f32, wider: f32| {
            let back = still * 0.067 * (s * bearing.sin()).max(0.);
            lane(s, bearing, pace.room() + wider) - back
        };
        let other = travel.encroachment[1 - self.i];
        let lands = (base(there, 0.) + other).min(0.24);
        let base = base(bearing, pace.either(0.007 * arch, 0.));
        let start = (s * swing.origin.x).min(base);
        let minimum = (start + (base - start) * ramp(0., 0.27, t) + other).min(0.24);
        let previous = s * travel.local(self.pad.centre.truncate()).x;
        let lateral = (s * xy.x).clamp(minimum, 0.25);
        let change = dt * 4.2;
        xy.x = s * lateral.clamp(previous - change, previous + change);
        let [before, after] = [pace.either(0.50, 0.36 + farther), pace.either(0.80, 0.54)];
        xy.y = xy.y.clamp(-before, after);
        // The body goes on until then, up or down with the ground.
        let left = (1. - t) * dt / beat;
        let goes = left * travel.axis.rotate(velocity);
        let climbs = ground(travel.centre + goes) - ground(travel.centre);
        let spot = Vec2::new(
            s * (s * goal.x).clamp(lands, 0.25),
            goal.y.clamp(-before, after),
        );
        let mut spot = Patch::at(travel.world(spot) + goes, travel.yaw + there, ground);
        spot.centre -= goes.extend(climbs);
        self.lands = Some((spot, left));
        let heading = travel.yaw + bearing;
        // A wall can stop the body in one tick. Limit shoe speed as well.
        let last = self.pad.centre.truncate();
        let reach = dt * pace.either(7. + 5. * run, 5.2 + 4.3 * run);
        let target = last + (travel.world(xy) - last).clamp_length_max(reach);
        self.pad = Patch::at(target, heading, ground);

        self.strike = -pace.either(0.36 - 0.03 * run, 0.17 - 0.088 * run) * pace.amount;
        let release = swing.bend + swing.tip;
        let flex = (0.14 + 0.29 * run) * (TAU * t).sin() * arch;
        let guarded = release + (self.strike - release) * transfer + flex;
        // A heel that he has not pushed off with comes up in the air.
        let spare = if swing.stride {
            (0.62 * pace.amount - release).max(0.) * ramp(0., 0.25, t) * (1. - ramp(0.3, 0.75, t))
        } else {
            0.
        };
        let free = self.strike + (release - self.strike) * curves::roll(t, run) + spare;
        self.tip = swing.tip * (1. - ramp(0., 0.25, t));
        self.roll = pace.either(free, guarded) - self.tip;
        // The toes stay up a little until he puts them down.
        let up = 0.26 * pace.amount * ramp(0.1, 0.4, t) * (1. - ramp(0.72, 1., t));
        let bend = swing.bend.max(0.);
        self.toe = pace.either(
            (bend * (1. - ramp(0., 0.45, t)) + up).min(TOES),
            bend * (1. - ramp(0., 0.49, t)),
        );
        // Keep the curved tip above ground while the toe unrolls.
        let toe_depth = (self.roll - self.toe).sin() * 0.082 - 0.005;
        let guarded = (swing.lift * arch).max(toe_depth);
        let clear = 0.011 * ramp(0., 0.35, t) * (1. - ramp(0.70, 1., t));
        let [free, least] = [swing.lift * curves::lift(t, run), clear + self.depth()];
        let soft = 0.8 * clear + 1e-6;
        let blend = (soft - (free - least).abs()).max(0.);
        let free = free.max(least) + blend * blend / (4. * soft);
        self.pad.centre.z += pace.either(free, guarded);
        if t < 1. {
            return false;
        }
        let impact = swing.stride && swing.from.distance(self.pad.centre) > 0.10;
        self.swing = None;
        self.lands = None;
        self.age = 0.;
        impact
    }
}

#[derive(Clone, Copy)]
struct Travel {
    /// Where the body was as this tick began, relative to where it is now.
    from: Vec2,
    turned: f32,
    centre: Vec2,
    yaw: f32,
    axis: Vec2,
    velocity: Vec2,
    /// Extra lateral room occupied by each planted boot during a turn.
    encroachment: [f32; 2],
    support: f32,
    lift: f32,
    /// Where a foot comes down, as a share of a step before the hips, and
    /// how far beside that this time.
    lead: f32,
    stray: Vec2,
}

impl Travel {
    /// The body's own frame after a share of the tick.
    fn at(self, share: f32) -> Self {
        let left = 1. - share;
        let yaw = self.yaw - left * self.turned;
        Self {
            centre: self.centre + left * self.from,
            yaw,
            axis: Vec2::from_angle(yaw),
            ..self
        }
    }
    fn local(&self, p: Vec2) -> Vec2 {
        let d = p - self.centre;
        Vec2::new(self.axis.dot(d), self.axis.perp_dot(d))
    }
    fn world(&self, v: Vec2) -> Vec2 {
        self.centre + self.axis.rotate(v)
    }
}

#[derive(Clone, Default)]
pub(super) struct Pace {
    pub guard: bool,
    /// He keeps an opponent before him, whichever way he goes.
    pub faces: bool,
    /// His left foot goes first then, and not the one below his sword.
    pub left: bool,
    /// His boots have to carry him, on guard or not. Then one of them stays
    /// on the ground at anything below a run.
    pub laden: bool,
    /// How far the rest of his body has taken up that stance.
    pub alert: f32,
    /// How far each foot turns out, right and left.
    pub splay: [f32; 2],
    /// How far the right foot rests ahead of the middle and the left behind.
    pub stagger: f32,
    /// How much farther he sets the right foot ahead for a stroke on guard.
    pub lunge: f32,
    /// Two beats per stride, one per footfall.
    pub phase: f32,
    /// By how much the body is ahead of the feet when a step out of turn has
    /// changed their beat.
    late: f32,
    pub amount: f32,
    pub run: f32,
    /// The arms sink later than the feet stop.
    pub drawn: f32,
    pub swing: f32,
    /// Lower the centre of mass sooner when stepping downhill.
    pub grade: f32,
    pub shift: f32,
    /// Metres from one footfall to the next, and what they do to the height
    /// of the hips.
    pub step: f32,
    pub bob: f32,
    /// How hard he gathers speed, brakes or turns, in the world and as a
    /// share of his weight.
    pub thrust: Vec2,
    pub nature: Nature,
    /// How much more often than a man he, or she, sets a foot down, less one.
    pub quick: f32,
    velocity: Vec2,
    /// Radians a second that he turns.
    turning: f32,
    /// How far his hips still have to go round while he keeps one side to the
    /// front.
    pub round: f32,
    moving: bool,
    rate: f32,
    steps: i64,
}

impl Pace {
    /// How far he moves as on guard, up to one.
    pub(super) fn wary(&self) -> f32 {
        ramp(0., 1., self.alert)
    }

    /// Where the hips, trunk and arms are in the stride.
    pub(super) fn beat(&self) -> f32 {
        self.phase + self.late
    }

    /// The feet go on in another part of the stride. The rest of him follows
    /// without a jump.
    fn change_step(&mut self, phase: f32) {
        let phase = phase.rem_euclid(2.);
        self.late = (self.late + self.phase - phase + 1.).rem_euclid(2.) - 1.;
        self.phase = phase;
    }

    /// Something that is not the same when he walks freely and on guard.
    pub(super) fn either(&self, free: f32, guarded: f32) -> f32 {
        let wary = self.wary();
        guarded * wary + free * (1. - wary)
    }

    /// How far from the middle a boot has to pass the other one.
    fn room(&self) -> f32 {
        self.either(0.075 - 0.019 * self.amount, 0.075)
    }

    /// Where a foot is on guard beside its place in a walk, and how far it is
    /// turned.
    fn on_guard(&self, i: usize) -> (Vec2, f32) {
        let s = side(i);
        if self.left {
            (GUARD * Vec2::new(s, -s), -GUARD_YAW[1 - i])
        } else {
            (GUARD * s, GUARD_YAW[i])
        }
    }

    /// How much farther ahead than usual he sets this foot on guard.
    fn ahead(&self, i: usize) -> f32 {
        if i == 0 { self.lunge } else { 0. }
    }

    /// Where a foot rests beside the body, and how far it is turned.
    fn stance(&self, i: usize) -> (Vec2, f32) {
        let s = side(i);
        let mut at = Vec2::X * (s * 0.087);
        if self.guard {
            let (beside, bearing) = self.on_guard(i);
            at.y -= self.ahead(i);
            return (at + beside, bearing);
        }
        at.y += s * self.stagger;
        // Turn the foot under the ankle, which lies behind the middle.
        let bearing = s * self.splay[i];
        let ankle = Vec2::new(0., 0.006);
        at += ankle - Vec2::from_angle(bearing).rotate(ankle);
        (at, bearing)
    }

    /// The side on which he stands while he turns on the spot, left above
    /// zero. He is over that leg before the other one goes.
    fn carries(&self, feet: &[Foot; 2]) -> f32 {
        let turns = self.either(ramp(0.1, 0.4, self.round.abs()), 0.);
        if self.moving || turns == 0. {
            return 0.;
        }
        let [right, left] = feet.each_ref().map(|f| f.swing.is_some());
        let on = match (right, left) {
            (true, _) => 1.,
            (_, true) => -1.,
            // He opens the turn with the foot on that side.
            _ if feet.iter().all(|f| f.age > 0.4) => -self.round.signum(),
            _ if feet[0].age < feet[1].age => -1.,
            _ => 1.,
        };
        turns * on
    }

    /// How long a step on the spot takes, and how high it goes. The faster he
    /// turns, the quicker they are.
    fn on_the_spot(&self) -> [f32; 2] {
        let turns = ramp(0.2, 1.2, self.turning.abs());
        let hurries = ramp(2.2, 5.2, self.turning.abs());
        [0.24 + 0.06 * turns - 0.12 * hurries, 0.024 + 0.014 * turns]
    }

    /// Both feet are where he means to keep them.
    pub(super) fn settled(&self, feet: &[Foot; 2]) -> bool {
        !self.moving && feet.iter().all(|f| f.swing.is_none())
    }

    fn track(
        &mut self,
        feet: &[Foot; 2],
        centre: Vec2,
        [yaw, turned]: [f32; 2],
        velocity: Vec2,
        dt: f32,
        ground: &impl Fn(Vec2) -> f32,
    ) -> Travel {
        let speed = velocity.length();
        let moving = speed > 0.01;
        let effort = ramp(0., 1.48, speed).sqrt();
        let run = self.either(ramp(2.0, 3.0, speed), ramp(2.0, 3.75, speed));
        let direction = velocity.normalize_or_zero() * 0.32;
        let slope = if moving {
            let most = self.either(0.55, 0.32);
            ((ground(centre + direction) - ground(centre - direction)) / 0.64).clamp(-most, most)
        } else {
            0.
        };
        let grade = slope.abs();
        self.grade += (grade - 0.40 * slope - self.grade) * gain(dt, 20.);
        let free = curves::Stride::at(speed, grade, self.run);
        if dt > 0. {
            self.turning += (turned / dt - self.turning) * gain(dt, 16.);
        }
        let cadence = self.either(
            // Quick short steps take him round.
            (free.rate * (1. + 0.035 * self.nature.bias(CADENCE, 0)) * (1. + self.quick))
                .max(0.55 * self.turning.abs()),
            (1.55 + 0.53 * speed - 0.185 * (speed - 2.).max(0.)) * (1. + 0.68 * grade),
        );
        self.rate = if moving { cadence } else { self.rate.max(1.9) };
        self.amount += (effort - self.amount) * gain(dt, 13.);
        self.run += (run - self.run) * gain(dt, 12.);
        self.drawn = (self.run * self.amount).max(self.drawn * (1. - gain(dt, 4.5)));
        let step = if moving { speed / cadence } else { 0. };
        self.step += (step - self.step) * gain(dt, 12.);
        let thrust = (velocity - self.velocity) * (27. / 9.81);
        self.thrust += (thrust.clamp_length_max(1.) - self.thrust) * gain(dt, 9.);
        self.velocity += (velocity - self.velocity) * gain(dt, 27.);
        let across = Vec2::from_angle(yaw);
        if moving && !self.moving {
            // A boot already in the air leads, and lands when it would have.
            let up = |f: &Foot| f.swing.map(|s| (f.i, (1. - s.progress) * s.beats));
            let behind = feet
                .each_ref()
                .map(|f| velocity.dot(centre - f.pad.centre.truncate()) / speed);
            // On guard the rear boot of the two starts, except to the side.
            let aside = across.dot(velocity).abs() > 0.7 * speed;
            let turns = turned / dt.max(1e-6);
            let near = if self.guard && !aside {
                usize::from(behind[1] > behind[0])
            } else if !self.guard && turns.abs() > 0.2 {
                // He opens a turn with the foot on that side.
                usize::from(turns > 0.)
            } else {
                usize::from(across.dot(velocity) > 0.02)
            };
            let near = if self.guard {
                near
            } else {
                starts(near, behind)
            };
            let (first, left) = feet
                .iter()
                .find_map(up)
                .unwrap_or((near, 0.53 - 0.055 * run));
            self.phase = (first as f32 + 2. - left) % 2.;
            self.velocity = velocity;
        }
        self.moving = moving;
        let step = self.rate * dt;
        if moving {
            self.phase = (self.phase + step) % 2.;
        }
        // What follows a wave smoothly comes late. Walking freely he looks
        // ahead by as much.
        self.late -= self.late * gain(dt, 7.);
        let angle = PI * (self.beat() + self.either(self.rate / 32., 0.));
        let bob = curves::bob(self.phase + self.rate / 60., self.step, self.run);
        self.bob += (bob - self.bob) * gain(dt, 60.);
        self.swing += (self.amount * angle.cos() - self.swing) * gain(dt, 32.);
        let carries = self.carries(feet);
        let shift = carries - self.amount * angle.sin();
        self.shift += (shift - self.shift) * gain(dt, if carries == 0. { 32. } else { 9. });
        // During a walk there is a short double support. At a run, the
        // supporting toe leaves before the opposite foot reaches the ground.
        let support = self.either(
            free.support,
            ((0.749 - 0.435 * grade - 0.063 * self.run) * cadence / speed.max(0.2))
                .clamp(0.578, 1.12),
        );
        // On guard he takes short quick steps. The stance is too wide to
        // balance for long on either boot.
        let quick = (2. - 0.30 * self.rate - support).max(0.) * (1. - ramp(1.2, 2., speed));
        let support = support + if self.guard { quick } else { 0. };
        let encroachment = feet.each_ref().map(|foot| {
            if foot.swing.is_some() {
                return 0.;
            }
            let sign = side(foot.i);
            let lane = lane(sign, wrap(foot.pad.yaw - yaw), self.room());
            let actual = sign * across.dot(foot.pad.centre.truncate() - centre);
            (lane - actual).clamp(0., 0.132)
        });
        Travel {
            from: -velocity * dt,
            turned,
            centre,
            yaw,
            axis: across,
            encroachment,
            support,
            lift: self.either(
                curves::clearance(speed, self.amount, self.run),
                0.032 + 0.037 * effort + 0.074 * self.run,
            ),
            lead: free.lead,
            stray: Vec2::new(
                0.008 * self.nature.bias(STRAY, self.steps),
                0.014 * self.nature.bias(STRAY + 1, self.steps),
            ) * self.either(self.amount, 0.),
            velocity: Vec2::new(across.dot(self.velocity), across.perp_dot(self.velocity)),
        }
    }

    /// How much faster the boot in the air has to come down so that the leg
    /// which carries him still reaches the ground. He is `past` the boot that
    /// stands and leaves it at an even pace as far behind as one step takes.
    fn hurry(&self, up: &Swing, past: Vec2, velocity: Vec2, lead: f32) -> f32 {
        let left = (1. - up.progress) * up.beats / self.rate;
        let speed = velocity.length_squared().max(1e-4);
        let far = ((1. - lead) * speed.sqrt() / self.rate).max(FAR);
        let (along, over) = (past.dot(velocity), past.length_squared() - far * far);
        let lasts = ((along * along - speed * over).max(0.).sqrt() - along) / speed;
        (left / lasts.max(1e-3) - 0.10).clamp(1., 3.)
    }

    /// `heading` is the yaw now and how much of it is new in this tick.
    pub(super) fn advance(
        &mut self,
        feet: &mut [Foot; 2],
        centre: Vec2,
        heading: [f32; 2],
        velocity: Vec2,
        dt: f32,
        ground: &impl Fn(Vec2) -> f32,
    ) -> Option<usize> {
        let yaw = heading[0];
        let travel = self.track(feet, centre, heading, velocity, dt, ground);
        let slow = self.guard || velocity.length() < 0.6;
        if self.moving && slow && feet.iter().all(|f| f.swing.is_none()) {
            // He may turn back at any time. The boot that he has left
            // furthest behind goes first.
            let way = velocity.normalize_or_zero();
            let left = feet.each_ref().map(|f| {
                let s = side(f.i);
                let guard = self.on_guard(f.i).0 * (1. - self.amount * 0.81);
                let beside = Vec2::X * (s * 0.087) + guard;
                let beside = if self.guard { beside } else { Vec2::ZERO };
                let home = centre + Vec2::from_angle(yaw).rotate(beside);
                way.dot(home - f.pad.centre.truncate())
            });
            let next = usize::from((self.phase + 1.) % 2. > self.phase);
            let other = (self.phase + 1.) % 2.;
            if self.guard {
                if left[1 - next] > left[next] + 0.06 {
                    self.phase = other;
                }
            } else if starts(next, left) != next {
                self.change_step(other);
            }
        }
        // On stopping, bring only the more displaced foot home first.
        let settling = if self.settled(feet) {
            let errors = feet.each_ref().map(|f| {
                let (at, bearing) = self.stance(f.i);
                let at = centre + Vec2::from_angle(yaw).rotate(at);
                f.pad.centre.truncate().distance(at) + 0.1 * wrap(f.pad.yaw - yaw - bearing).abs()
            });
            // He opens a turn with the foot on that side.
            let opens = !self.guard && self.round.abs() > 0.1 && feet.iter().all(|f| f.age > 0.4);
            let i = usize::from(if opens {
                self.round > 0.
            } else {
                errors[1] > errors[0]
            });
            // A boot that has only just come down stays there for a moment.
            // In a turn both carry him for a moment.
            let both = 0.075 * (1. - ramp(2.5, 5., self.turning.abs()));
            let rested = self.guard || feet[i].age > 0.14 && feet[1 - i].age > both;
            // Nobody stands to the inch, so afterwards they may stay as they
            // came down.
            let turned = 1. - ramp(0.1, 0.3, self.round.abs());
            let far = self.either(0.05 + 0.025 * turned, 0.027);
            (errors[i] > far && rested).then_some(i)
        } else {
            None
        };
        // Put a boot down sooner when the leg that carries him runs out.
        let hurry = [0, 1].map(|i| match (&feet[1 - i], &feet[i].swing) {
            (on, Some(up)) if on.swing.is_none() && (self.laden || !self.guard) => {
                let past = centre - on.pad.centre.truncate();
                let guarded = 1. + 2. * ramp(0.27, 0.42, past.length());
                // Across his hips and backwards a leg reaches less far.
                let ahead = -travel.velocity.y / travel.velocity.length().max(0.01);
                let less = f32::from(u8::from(self.faces)) * (1. - ramp(0.6, 0.95, ahead));
                let free = self.hurry(up, past, velocity, travel.lead);
                self.either(free.max(1. + (guarded - 1.) * less), guarded)
            }
            _ => 1.,
        });
        let mut landing = None;
        let ages = feet.each_ref().map(|f| f.age);
        for i in 0..2 {
            let alone = self.laden && feet[1 - i].swing.is_some();
            let next = ages[i] >= ages[1 - i];
            let f = &mut feet[i];
            if f.swing.is_none() {
                let state = [settling == Some(i), alone, next];
                let extra = f.support(&travel, self, dt, state, ground);
                self.steps += i64::from(f.swing.is_some());
                if let Some(beats) = extra {
                    self.change_step(2. - beats - i as f32);
                }
            } else {
                if f.swing(dt, self, &travel, hurry[i], ground) {
                    landing = Some(i);
                }
                let early = 2. - (self.phase + i as f32) % 2.;
                if f.swing.is_none() && !self.guard && self.moving && (0.03..1.).contains(&early) {
                    // It is down before its time, so the next beat begins now.
                    self.change_step(2. - i as f32);
                }
            }
        }
        landing
    }
}
