//! Each support stores a world-space patch of ground. Only the lifted shoe
//! is retargeted, so planted feet stay fixed as the body turns.
use super::{PI, Quat, Rigid, Vec2, Vec3, gain, ramp, side, wrap};
use crate::people::stride::Sole;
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
        let dx = ((b + d - a - c) / 0.16).clamp(-0.28, 0.28);
        let dy = ((a + b - c - d) / 0.40).clamp(-0.35, 0.35);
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
    release: f32,
    stride: bool,
}

#[derive(Clone)]
pub(super) struct Foot {
    i: usize,
    pad: Patch,
    swing: Option<Swing>,
    age: f32,
    roll: f32,
    toe: f32,
    strike: f32,
    /// Heel raised further than the stride asks, for want of leg length.
    rise: f32,
    /// How far a boot in the air is held back within reach of the leg.
    tether: Vec3,
}

// Stagger, then narrow towards the regular lanes at a run. Settle onto
// these targets through the normal release and plant, never slide a boot.
const GUARD: Vec2 = Vec2::new(0.081, 0.209);
const GUARD_YAW: [f32; 2] = [-0.105, 0.442];

/// Keep room between the insides of the boots when a trailing foot is
/// still facing across a turn. The toe reaches further than the heel.
fn lane(side: f32, bearing: f32) -> f32 {
    let s = side * bearing.sin();
    0.075 + (-0.169 * s).max(0.067 * s)
}

impl Foot {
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
            toe: 0.,
            strike: 0.,
            rise: 0.,
            tether: Vec3::ZERO,
        }
    }

    /// A trailing heel comes up rather than pull the hips down. `short` is
    /// the height they lack, or the height to spare when negative.
    pub(super) fn relieve(&mut self, short: f32, centre: Vec3, inverse: Quat, run: f32, dt: f32) {
        self.tether = Vec3::ZERO;
        let behind = (inverse * (self.pad.centre - centre)).y;
        let limit = if self.roll < 0. {
            0.
        } else {
            0.6 * ramp(0.01, 0.09, behind)
        };
        // Raising the heel by a radian lifts this ankle about 15 cm.
        let want = (self.rise + short / 0.15).clamp(0., limit);
        let change = dt * (10. + 14. * run);
        // Once off the ground the heel sinks again without hurry.
        let hurry = self.swing.as_ref().map_or(1., |s| 0.4 + s.progress.powi(2));
        self.rise += (want - self.rise).clamp(-hurry * change, change);
    }

    /// Leg length he may lack while this boot is in the air. None at all is
    /// left by the time it lands.
    pub(super) fn slack(&self) -> f32 {
        let left = |s: &Swing| 1. - ramp(0.80, 1., s.progress);
        self.swing.as_ref().map_or(0., |s| 0.07 * left(s))
    }

    pub(super) fn hold_back(&mut self, by: Vec3) {
        if self.swing.is_some() {
            self.tether = by;
        }
    }

    /// World to pelvis-relative coordinates. The heel accepts the first
    /// load, the toe stays planted as the heel rises for push-off.
    pub(super) fn local(&self, root: Vec3, inverse: Quat, sole: f32) -> Sole {
        let x = side(self.i) * 0.087;
        let rotation = inverse * self.pad.rotation;
        let centre = self.pad.centre + self.tether;
        let offset = inverse * (centre - root) - rotation * Vec3::new(x, 0., sole);
        let base = Rigid { rotation, offset };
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

    fn lift(&mut self, travel: &Travel, beats: f32, height: f32, stride: bool) {
        self.roll += std::mem::take(&mut self.rise);
        self.toe = self.roll.max(0.);
        self.swing = Some(Swing {
            from: self.pad.centre,
            origin: travel.local(self.pad.centre.truncate()),
            bearing: wrap(self.pad.yaw - travel.yaw),
            progress: 0.,
            beats,
            lift: height,
            release: self.roll,
            stride,
        });
    }

    /// `alone` while the other boot is in the air and this one carries him.
    fn support(&mut self, travel: &Travel, pace: &Pace, dt: f32, settle: bool, alone: bool) {
        // Only a run takes both boots off the ground, one after the other.
        let flight = !alone || travel.support < 1.;
        let i = self.i;
        let phase = (pace.phase + i as f32) % 2.;
        self.age += dt;
        let local = travel.local(self.pad.centre.truncate());
        let bearing = wrap(self.pad.yaw - travel.yaw);
        let crossed = local.x * side(i) < -0.022 || local.x.abs() > 0.236;
        let behind = local.y > 0.472 + 0.032 * pace.run || local.y < -0.331;
        let pivot = bearing.abs() > 0.78;
        let recover = pace.moving && !alone && (crossed || behind || pivot);
        let lift = pace.moving && phase >= travel.support && phase < 1.985 && self.age >= 0.09;
        let trailing = pace.moving && local.y > 0.;
        let push = if trailing {
            ramp(travel.support - 0.385, travel.support - 0.028, phase)
                * (0.54 + 0.32 * pace.run)
                * pace.amount
        } else if !pace.moving && local.y > 0.25 {
            self.roll.max(0.)
        } else {
            0.
        };

        let strike = self.strike * (1. - ramp(0., 0.11 - 0.054 * pace.run, self.age));
        let change = dt * (8. + 6. * pace.run);
        self.roll += (strike + push - self.roll).clamp(-change, change);
        self.toe = self.roll.max(0.);
        if lift && flight || recover {
            // On guard the boot comes down again within a fifth of a second,
            // however early in the stride it had to go. So does one that he
            // has to move in a sharp turn.
            let quick = if pace.guard || pace.laden && !lift {
                0.18 * pace.rate
            } else {
                2.
            };
            self.lift(travel, (2. - phase).max(0.26).min(quick), travel.lift, true);
        } else if settle {
            // A quiet shift of stance carries little weight. Keep the toe
            // close to the ground when drawing the boot back under the hip.
            self.lift(travel, pace.rate * 0.20, 0.024, false);
        }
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
            beat = beat.max(dt / 0.22);
        }
        let left = 1. - swing.progress;
        swing.progress += beat;
        swing.stride |= pace.moving;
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
        let s = side(self.i);
        // Place the heel in the moving frame, so braking shortens the
        // stride. The drift term eases the foot to rest at contact.
        let velocity = travel.velocity;
        let lead = (velocity.y * 0.415 / pace.rate).clamp(-0.29 + 0.025 * pace.run, 0.18)
            / (1. + 0.5 * velocity.x.abs());
        let width = 0.087 - 0.006 * pace.amount
            + 0.012 * pace.run
            + velocity.x.abs().min(1.5) * 0.038
            + (velocity.x * s * 0.070).clamp(-0.006, 0.106);
        let bias = if pace.guard {
            GUARD * (s * (1. - pace.amount * 0.81))
        } else {
            Vec2::Y * (s * (1. - pace.amount) * pace.stagger)
        };
        let goal = Vec2::new(s * width, lead) + bias;
        let drift = (transfer - t) * (1. - 3.25 * t * (1. - t));
        let drift = drift * (1. - 0.65 * pace.run * (1. - ramp(0.79, 1., t)));
        let carry = velocity * (swing.beats / pace.rate);
        let mut xy = swing.origin.lerp(goal, transfer) + drift * carry;
        let bearing = swing.bearing * (1. - ramp(0., 0.56, t))
            + (0.74 * velocity.x).clamp(-0.72, 0.72) * transfer
            + if pace.guard {
                GUARD_YAW[self.i] * (1. - pace.amount) * transfer
            } else {
                s * pace.splay[self.i] * transfer
            };
        // Widen around the planted toe before crossing the other leg.
        let base = lane(s, bearing);
        let start = (s * swing.origin.x).min(base);
        let minimum =
            (start + (base - start) * ramp(0., 0.27, t) + travel.encroachment[1 - self.i])
                .min(0.24);
        let previous = s * travel.local(self.pad.centre.truncate()).x;
        let lateral = (s * xy.x).clamp(minimum, 0.25);
        let change = dt * 4.2;
        xy.x = s * lateral.clamp(previous - change, previous + change);
        xy.y = xy.y.clamp(-0.36, 0.54);
        let arch = (PI * t).sin().powi(2);
        let heading = travel.yaw + bearing;
        // A wall can stop the body in one tick. Limit shoe speed as well.
        let last = self.pad.centre.truncate();
        let reach = dt * (5.2 + 4.3 * pace.run);
        let target = last + (travel.world(xy) - last).clamp_length_max(reach);
        self.pad = Patch::at(target, heading, ground);

        self.strike = -(0.17 - 0.088 * pace.run) * pace.amount;
        let flex = (0.14 + 0.29 * pace.run) * (TAU * t).sin() * arch;
        self.roll = swing.release + (self.strike - swing.release) * transfer + flex;
        self.toe = swing.release.max(0.) * (1. - ramp(0., 0.49, t));
        // Keep the curved tip above ground while the toe unrolls.
        let toe_depth = (self.roll - self.toe).sin() * 0.082 - 0.005;
        self.pad.centre.z += (swing.lift * arch).max(toe_depth);
        if t < 1. {
            return false;
        }
        let impact = swing.stride && swing.from.distance(self.pad.centre) > 0.10;
        self.swing = None;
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
    /// His boots have to carry him, on guard or not. Then one of them stays
    /// on the ground at anything below a run.
    pub laden: bool,
    /// How far the rest of his body has taken up that stance.
    pub alert: f32,
    /// How far each foot turns out, right and left.
    pub splay: [f32; 2],
    /// How far the right foot rests ahead of the middle and the left behind.
    pub stagger: f32,
    /// Two beats per stride, one per footfall.
    pub phase: f32,
    pub amount: f32,
    pub run: f32,
    /// The arms sink later than the feet stop.
    pub drawn: f32,
    pub swing: f32,
    /// Lower the centre of mass sooner when stepping downhill.
    pub grade: f32,
    pub shift: f32,
    velocity: Vec2,
    moving: bool,
    rate: f32,
}

impl Pace {
    /// Where a foot rests beside the body, and how far it is turned.
    fn stance(&self, i: usize) -> (Vec2, f32) {
        let s = side(i);
        let mut at = Vec2::X * (s * 0.087);
        if self.guard {
            return (at + GUARD * s, GUARD_YAW[i]);
        }
        at.y += s * self.stagger;
        // Turn the foot under the ankle, which lies behind the middle.
        let bearing = s * self.splay[i];
        let ankle = Vec2::new(0., 0.006);
        at += ankle - Vec2::from_angle(bearing).rotate(ankle);
        (at, bearing)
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
        let run = ramp(2.0, 3.75, speed);
        let direction = velocity.normalize_or_zero() * 0.32;
        let slope = if moving {
            ((ground(centre + direction) - ground(centre - direction)) / 0.64).clamp(-0.32, 0.32)
        } else {
            0.
        };
        let grade = slope.abs();
        self.grade += (grade - 0.40 * slope - self.grade) * gain(dt, 20.);
        let cadence = (1.55 + 0.53 * speed - 0.185 * (speed - 2.).max(0.)) * (1. + 0.68 * grade);
        self.rate = if moving { cadence } else { self.rate.max(1.9) };
        self.amount += (effort - self.amount) * gain(dt, 13.);
        self.run += (run - self.run) * gain(dt, 12.);
        self.drawn = (self.run * self.amount).max(self.drawn * (1. - gain(dt, 4.5)));
        self.velocity += (velocity - self.velocity) * gain(dt, 27.);
        let across = Vec2::from_angle(yaw);
        if moving && !self.moving {
            // On guard a boot already in the air leads, and lands when it
            // would have. The ordinary walk keeps to the side he goes to.
            let up = |f: &Foot| f.swing.map(|s| (f.i, (1. - s.progress) * s.beats));
            let ahead = |f: &Foot| velocity.dot(f.pad.centre.truncate());
            // From a wide stance the rear boot of the two starts, except to
            // the side.
            let aside = across.dot(velocity).abs() > 0.7 * speed;
            let near = if self.guard && !aside {
                usize::from(ahead(&feet[1]) < ahead(&feet[0]))
            } else {
                usize::from(across.dot(velocity) > 0.02)
            };
            let (first, left) = feet
                .iter()
                .find_map(up)
                .filter(|_| self.guard)
                .unwrap_or((near, 0.53 - 0.055 * run));
            self.phase = (first as f32 + 2. - left) % 2.;
            self.velocity = velocity;
        }
        self.moving = moving;
        let step = self.rate * dt;
        if moving {
            self.phase = (self.phase + step) % 2.;
        }
        let angle = self.phase * PI;
        self.swing += (self.amount * angle.cos() - self.swing) * gain(dt, 32.);
        self.shift += (-self.amount * angle.sin() - self.shift) * gain(dt, 32.);
        // During a walk there is a short double support. At a run, the
        // supporting toe leaves before the opposite foot reaches the ground.
        let support = ((0.749 - 0.435 * grade - 0.063 * self.run) * cadence / speed.max(0.2))
            .clamp(0.578, 1.12);
        // On guard he takes short quick steps. The stance is too wide to
        // balance for long on either boot.
        let quick = (2. - 0.30 * self.rate - support).max(0.) * (1. - ramp(1.2, 2., speed));
        let support = support + if self.guard { quick } else { 0. };
        let encroachment = feet.each_ref().map(|foot| {
            if foot.swing.is_some() {
                return 0.;
            }
            let sign = side(foot.i);
            let lane = lane(sign, wrap(foot.pad.yaw - yaw));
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
            lift: 0.032 + 0.037 * effort + 0.074 * self.run,
            velocity: Vec2::new(across.dot(self.velocity), across.perp_dot(self.velocity)),
        }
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
        if self.guard && self.moving && feet.iter().all(|f| f.swing.is_none()) {
            // He may turn back at any time. The boot that he has left
            // furthest behind goes first.
            let way = velocity.normalize_or_zero();
            let left = feet.each_ref().map(|f| {
                let s = side(f.i);
                let beside = Vec2::X * (s * 0.087) + GUARD * (s * (1. - self.amount * 0.81));
                let home = centre + Vec2::from_angle(yaw).rotate(beside);
                way.dot(home - f.pad.centre.truncate())
            });
            let next = usize::from((self.phase + 1.) % 2. > self.phase);
            if left[1 - next] > left[next] + 0.06 {
                self.phase = (self.phase + 1.) % 2.;
            }
        }
        // On stopping, bring only the more displaced foot home first.
        let settling = if self.settled(feet) {
            let errors = feet.each_ref().map(|f| {
                let (at, bearing) = self.stance(f.i);
                let at = centre + Vec2::from_angle(yaw).rotate(at);
                f.pad.centre.truncate().distance(at) + 0.1 * wrap(f.pad.yaw - yaw - bearing).abs()
            });
            let i = usize::from(errors[1] > errors[0]);
            (errors[i] > 0.027).then_some(i)
        } else {
            None
        };
        // Put a boot down sooner when the leg that carries him runs out.
        let hurry = feet.each_ref().map(|f| {
            let far = f.pad.centre.truncate().distance(centre);
            if self.laden && f.swing.is_none() {
                1. + 2. * ramp(0.27, 0.42, far)
            } else {
                1.
            }
        });
        let mut landing = None;
        for i in 0..2 {
            let alone = self.laden && feet[1 - i].swing.is_some();
            let f = &mut feet[i];
            if f.swing.is_none() {
                f.support(&travel, self, dt, settling == Some(i), alone);
            } else if f.swing(dt, self, &travel, hurry[1 - i], ground) {
                landing = Some(i);
            }
        }
        landing
    }
}
