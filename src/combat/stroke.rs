//! Mouse intent is continuous. No nearest compass point, scripted target
//! contact, or minimum damage on a click. Angles use screen right and up.
use crate::people::Guard;
use glam::{Vec2, Vec3};

fn ease(x: f32) -> f32 {
    let t = x.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

#[derive(Debug, Default)]
pub(super) struct Stroke {
    drag: Option<Vec2>,
    queued: Option<Vec2>,
    held: f32,
    guard: bool,
    cover: f32,
    /// Where the other man's cut comes from, as an angle from his left
    /// through overhead, and how far the guard has turned to meet it.
    side: f32,
    sure: f32,
    /// How far the arm is drawn back, and how far it had to go for that.
    load: f32,
    draw: Option<f32>,
    last_angle: f32,
    /// One when the other man stands within reach.
    close: f32,
    action: Option<Cut>,
    recovery: Option<Recovery>,
    pub fatigue: f32,
}

/// Where his arm stands and how far it still is from what was asked.
#[derive(Clone, Copy)]
pub(super) struct Reached {
    pub pose: Guard,
    pub left: f32,
}

impl Default for Reached {
    fn default() -> Self {
        Self {
            pose: Guard::READY,
            left: 0.,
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
}

impl Recovery {
    fn pose(&self, ready: Guard) -> Guard {
        let t = self.elapsed / self.duration;
        let draw = if self.out == Vec3::ZERO { 0. } else { 0.38 };
        let body = self.from.blend(ready, ease((t - draw) / (1. - draw)));
        if t >= draw {
            return ready.on(body);
        }
        Guard {
            grip: self.from.grip + self.out * ease(t / draw),
            ..self.from
        }
    }
}

#[derive(Debug)]
struct Cut {
    elapsed: f32,
    duration: f32,
    effort: f32,
    direction: Vec2,
    /// Where the blade was when it set off, once the arm is drawn back.
    from: Option<Guard>,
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

/// One cut: the drawn arm by its joints, where the hand reaches furthest,
/// where it runs out, how far past straight ahead the blade turns and how
/// far it then leaves the plane of the cut.
#[derive(Clone, Copy, Debug)]
pub(super) struct Arc {
    pub drawn: [f32; 7],
    pub reach: Vec3,
    pub end: Vec3,
    pub past: f32,
    pub lay: f32,
}

/// Cuts every 22.5 degrees, from his right over the head to the left and
/// back underneath: the drawn arm, the reach, the end, the turn past
/// straight ahead and the lay. A search over simulated strokes by both
/// fitted men found them, for speed, edge, direction, an easy wrist and a
/// blade that stays clear of its owner. They are not taken from a fight
/// book.
const CUTS: [[f32; 15]; 16] = [
    [
        0.692, 1.144, 0.959, 1.238, -0.383, -0.275, 0.01, -0.26, -0.62, 1.291, -0.192, -0.514,
        1.085, 1.121, 0.191,
    ],
    [
        0.557, 1.115, 0.752, 1.253, -0.362, -0.272, 0.221, -0.26, -0.499, 1.36, -0.397, -0.458,
        1.098, 1.478, 0.22,
    ],
    [
        0.681, 0.659, 0.823, 0.93, -0.692, -0.232, 0.343, -0.252, -0.536, 1.36, -0.479, -0.415,
        1.32, 1.046, -0.081,
    ],
    [
        0.624, 0.443, 1.277, 0.496, -0.951, -0.36, -0.023, -0.172, -0.537, 1.36, -0.467, -0.441,
        1.412, 0.7, 0.098,
    ],
    [
        0.603, 0.566, 1.28, 0.722, -1.19, -0.297, -0.143, -0.177, -0.579, 1.36, -0.432, -0.52,
        1.643, 0.7, 0.112,
    ],
    [
        -0.195, 0.359, -0.345, 0.484, -1.062, -0.093, -0.29, -0.173, -0.484, 1.355, -0.408, -0.189,
        1.587, 1.419, -0.011,
    ],
    [
        0.356, 0.243, 0.111, 0.846, 1.052, -0.46, 0.122, -0.17, -0.48, 1.16, 0.235, -0.508, 1.516,
        1.5, 0.193,
    ],
    [
        0.036, 0.43, 0.313, 1.222, 1.043, -0.28, 0.311, -0.029, -0.48, 1.195, 0.34, -0.353, 1.205,
        1.267, -0.385,
    ],
    [
        0.63, 0.31, 0.508, 0.699, 0.82, -0.433, 0.141, 0.017, -0.48, 1.135, 0.265, -0.518, 0.947,
        1.5, -0.392,
    ],
    [
        -0.21, 0.981, 0.08, 1.964, 0.838, 0.024, -0.204, -0.07, -0.48, 1.126, 0.34, -0.264, 1.061,
        1.241, -0.193,
    ],
    [
        0.736, 0.643, 0.981, 1.039, 1.056, -0.361, -0.165, -0.179, -0.505, 1.125, 0.096, -0.477,
        0.953, 1.076, -0.167,
    ],
    [
        0.901, 0.338, 0.341, 0.923, 0.552, -0.276, 0.004, -0.189, -0.492, 1.129, -0.217, -0.517,
        0.902, 1.334, 0.16,
    ],
    [
        1.099, 0.336, 0.607, 1.124, -0.043, -0.252, 0.156, -0.114, -0.508, 1.12, -0.17, -0.466,
        1.011, 0.729, 0.165,
    ],
    [
        0.848, 0.873, 0.785, 1.289, 0.038, -0.018, -0.098, -0.256, -0.48, 1.123, -0.349, -0.479,
        0.813, 1.327, 0.222,
    ],
    [
        0.6, 0.753, 0.782, 0.905, -0.441, -0.391, -0.205, -0.236, -0.538, 1.132, 0.231, -0.328,
        0.837, 1.306, -0.042,
    ],
    [
        0.186, 1.012, 0.398, 1.075, -0.181, -0.28, 0.137, -0.26, -0.48, 1.143, 0.34, -0.484, 1.198,
        1.5, 0.058,
    ],
];

/// Something between two arms, each given by its seven joints and more.
/// Knuckles up and knuckles down are two ways to hold the same line, with
/// nothing useful between them. Then it is the nearer one.
fn between<const N: usize>(low: [f32; N], high: [f32; N], t: f32) -> [f32; N] {
    let apart = (0..7).map(|k| (low[k] - high[k]).powi(2)).sum::<f32>();
    let t = if apart > 1.6 * 1.6 { t.round() } else { t };
    std::array::from_fn(|k| low[k] + (high[k] - low[k]) * t)
}

fn arc(dir: Vec2) -> Arc {
    let turns = dir.to_angle().rem_euclid(std::f32::consts::TAU) / std::f32::consts::TAU * 16.;
    let i = turns as usize;
    let f = turns.fract();
    let v = between(CUTS[i % 16], CUTS[(i + 1) % 16], f);
    Arc {
        drawn: std::array::from_fn(|k| v[k]),
        reach: Vec3::new(v[7], v[8], v[9]),
        end: Vec3::new(v[10], v[11], v[12]),
        past: v[13],
        lay: v[14],
    }
}

/// How the body goes along with a cut. The hips lead.
pub(super) fn body(dir: Vec2, t: f32) -> Guard {
    let axis = Vec3::new(-dir.x, 0., dir.y);
    let swing = 2. * ease((t + 0.045) / 0.94) - 1.;
    let arm = ease(t / 0.96);
    let vertical = axis.z.abs();
    let weight = ease(t / 0.66);
    Guard {
        turn: 0.16 + 0.58 * axis.x * swing + 0.17 * vertical * swing,
        lean: 0.035 + 0.12 * ease(t / 0.70) - 0.10 * axis.z * swing,
        bank: axis.x * swing * 0.106 - vertical * 0.035,
        brace: 0.76 + 0.96 * arm * (1. - arm),
        hips: Vec3::new(
            0.025 * axis.x * swing,
            0.04 - 0.14 * weight,
            -0.012 - 0.022 * weight,
        ),
        ..Guard::READY
    }
}

/// From where the arm was drawn back to, the shoulder brings the hand
/// through and the wrist brings the blade round last. Sweep the actual
/// blade returned by the arm, never this arc.
fn path(dir: Vec2, from: Guard, t: f32) -> Guard {
    let axis = Vec3::new(-dir.x, 0., dir.y);
    let side = axis.cross(Vec3::Y);
    let cut = arc(dir);
    let arm = ease(t / 0.96);
    let wrist = ease((t - 0.10) / 0.86);
    // How far the blade is turned back and out of the plane of the cut.
    let back = (-axis.dot(from.blade)).atan2(-from.blade.y);
    let out = side.dot(from.blade).clamp(-0.96, 0.96);
    let out = out / (1. - out * out).sqrt();
    let (sin, cos) = (wrist * (back + cut.past) - back).sin_cos();
    let lay = out + (cut.lay - out) * wrist;
    let bend = cut.reach * 2. - (from.grip + cut.end) * 0.5;
    let left = 1. - arm;
    Guard {
        grip: from.grip * (left * left) + bend * (2. * arm * left) + cut.end * (arm * arm),
        blade: (Vec3::NEG_Y * cos + axis * sin + side * lay).normalize(),
        edge: axis * cos + Vec3::Y * sin,
        cut: true,
        ..body(dir, t)
    }
}

/// Upright before the shoulder. At arm's length a level point would foul
/// the other blade or rest on his chest, and every cut starts from here.
const CLOSE: Guard = Guard {
    grip: Vec3::new(-0.345, -0.262, 1.292),
    blade: Vec3::new(0.045, -0.262, 0.964),
    edge: Vec3::new(0.09, -0.961, -0.265),
    turn: 0.160,
    lean: 0.050,
    bank: 0.,
    brace: 0.22,
    hips: Vec3::ZERO,
    joints: None,
    cut: false,
};

const COVER: Guard = Guard {
    grip: Vec3::new(-0.30, -0.442, 1.142),
    blade: Vec3::new(0.733, -0.193, 0.652),
    edge: Vec3::NEG_Y,
    turn: 0.235,
    lean: -0.059,
    bank: -0.065,
    brace: 1.,
    hips: Vec3::ZERO,
    joints: None,
    cut: false,
};

/// Guards against a cut from the left, then every 45 degrees over the head
/// to the right and back underneath, as the arm by its joints and how far
/// the body turns. A search over simulated blows between the fitted men
/// found where each one stops the cut on an easy wrist. They are not taken
/// from a fight book.
const WARDS: [[f32; 8]; 8] = [
    [0.546, 0.179, 1.083, 0.898, 0.953, -0.444, 0.198, 0.254],
    [0.217, 0.807, -0.417, 1.788, -1.167, -0.265, -0.027, 0.532],
    [1.188, 0.236, 0.864, 0.896, -1.192, -0.382, 0.034, -0.099],
    [0.071, 0.973, 0.802, 0.562, 0.993, -0.099, 0.145, 0.448],
    [0.051, 0.46, 1.014, 0.998, 0.847, -0.115, -0.005, 0.122],
    [0.047, 0.212, 1.26, 0.344, 0.961, -0.276, 0.306, 0.302],
    [0.497, 0.444, 1.199, 0.511, 1.132, -0.116, 0.157, 0.461],
    [0.171, 0.179, 1.238, 0.127, -0.013, -0.457, 0.201, 0.594],
];

fn ward(side: f32) -> Guard {
    let turns = side.rem_euclid(std::f32::consts::TAU) / std::f32::consts::FRAC_PI_4;
    let i = turns as usize;
    let v = between(WARDS[i % 8], WARDS[(i + 1) % 8], turns.fract());
    Guard {
        joints: Some(std::array::from_fn(|k| v[k])),
        turn: v[7],
        ..COVER
    }
}

impl Stroke {
    pub fn ready(&self) -> bool {
        !self.busy() && !self.guard && self.fatigue <= 0.92
    }

    pub fn begin(&mut self) -> bool {
        if !self.ready() {
            return false;
        }
        self.drag = Some(Vec2::ZERO);
        self.held = 0.;
        true
    }

    pub fn drag(&mut self, movement: Vec2) -> bool {
        let Some(offset) = &mut self.drag else {
            return false;
        };
        if movement.is_finite() {
            *offset = (*offset + movement).clamp_length_max(900.);
        }
        true
    }

    pub fn release(&mut self) {
        self.queued = self.drag.take().filter(|d| d.length_squared() >= 100.);
    }

    pub fn cover(&mut self, active: bool) {
        self.guard = active;
        if active {
            self.drag = None;
            self.queued = None;
        }
    }

    /// The way his blade will travel, on his own screen, once the other man
    /// can read it from the drawn arm.
    pub fn line(&self) -> Option<Vec2> {
        if let Some(cut) = &self.action {
            return (cut.phase() < 0.85).then_some(cut.direction);
        }
        let drawn = self.drag.or(self.queued)?;
        (drawn.length_squared() > 400. && self.load > 0.25).then(|| drawn.normalize())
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
        self.drag = None;
        self.queued = None;
    }

    /// Raise the point as the other man comes within `gap` metres.
    pub fn measure(&mut self, gap: f32, dt: f32) {
        let goal = 1. - ease((gap - 1.34) / 0.42);
        self.close += (goal - self.close).clamp(-2.6 * dt, 2.6 * dt);
    }

    fn rest(&self) -> Guard {
        Guard::READY.blend(CLOSE, ease(self.close))
    }

    pub fn aiming(&self) -> bool {
        self.drag.is_some()
    }
    pub fn busy(&self) -> bool {
        self.action.is_some() || self.recovery.is_some() || self.queued.is_some()
    }
    /// He hurries to strike and to cover himself. Bringing the blade home
    /// as fast as he can would fling it round behind his head.
    pub fn haste(&self) -> f32 {
        let strikes = self.action.is_some() || self.drag.is_some() || self.queued.is_some();
        if strikes || self.guard { 1. } else { 0.65 }
    }
    pub fn attacking(&self) -> bool {
        self.action.is_some()
    }
    /// The arm is drawn back and the blade on its way.
    #[cfg(test)]
    pub fn swinging(&self) -> bool {
        (self.action.as_ref()).is_some_and(|cut| cut.from.is_some())
    }
    pub fn interrupt(&mut self, from: Guard, seconds: f32) {
        self.give_up(from, Vec3::ZERO, seconds);
    }

    /// Give up the stroke and move the grip along `out` before recovering.
    pub fn withdraw(&mut self, from: Guard, out: Vec3, seconds: f32) {
        self.give_up(from, out, seconds);
    }

    fn give_up(&mut self, from: Guard, out: Vec3, seconds: f32) {
        self.action = None;
        self.recovery = Some(Recovery {
            from,
            out,
            elapsed: 0.,
            duration: seconds,
        });
        self.load = 0.;
        self.draw = None;
        self.cover = 0.;
        self.drag = None;
        self.queued = None;
    }

    /// The pose to reach for next. It may jump. The arm follows as it can.
    /// `able` is the share of his strength that he has.
    pub fn advance(&mut self, dt: f32, able: f32, arm: Reached) -> Sample {
        let mut started = false;
        let rest = self.rest();
        self.fatigue = (self.fatigue - dt * if self.busy() { 0.095 } else { 0.27 }).max(0.);
        if let Some(recovery) = &mut self.recovery {
            recovery.elapsed += dt;
            let pose = recovery.pose(rest);
            if recovery.elapsed >= recovery.duration {
                self.recovery = None;
            }
            return Sample {
                pose,
                started,
                effort: 0.,
                covering: false,
            };
        }
        let intent = self.drag.or(self.queued);
        if let Some(offset) = intent {
            self.held += dt;
            if offset.length_squared() > 16. {
                let goal = offset.to_angle();
                let delta = Vec2::from_angle(self.last_angle).angle_to(offset);
                self.last_angle = if self.load < 0.04 {
                    goal
                } else {
                    self.last_angle + delta.clamp(-dt * 15., dt * 15.)
                };
            }
        }
        if let Some(offset) = self.queued.take() {
            let draw = (offset.length() / 133.).min(1.);
            let strength = 0.49 + 0.30 * draw + 0.21 * ease(self.held / 0.34);
            let able = able * (1. - 0.38 * self.fatigue);
            let effort = strength * able;
            self.fatigue = (self.fatigue + strength * 0.24).min(1.);
            self.action = Some(Cut {
                elapsed: 0.,
                duration: (0.564 - 0.139 * strength) * longer(able),
                effort,
                direction: offset.normalize(),
                from: None,
            });
        }

        let preparing = intent.is_some_and(|o| o.length_squared() > 16.) || self.action.is_some();
        if !preparing {
            self.draw = None;
            self.load = (self.load - dt * 4.2).max(0.);
        } else if self.action.as_ref().is_some_and(|cut| cut.from.is_some()) {
            self.load = (self.load + dt * 4.).min(1.);
        } else if let Some(far) = &mut self.draw {
            // He is as far drawn back as his arm has come.
            *far = far.max(arm.left);
            let done = 1. - arm.left / far.max(0.05);
            self.load = self.load.max(done.min(self.load + dt * 6.));
        } else {
            self.draw = Some(0.);
        }
        self.cover =
            (self.cover + dt * if self.guard && !preparing { 4.6 } else { -4.6 }).clamp(0., 1.);
        let ward = if self.sure > 0. {
            let ward = ward(self.side);
            ward.on(COVER.blend(ward, ease(self.sure)))
        } else {
            COVER
        };
        let hands = if self.guard { ward } else { rest };
        let mut sample = Sample {
            pose: hands.on(rest.blend(ward, ease(self.cover))),
            effort: 0.,
            started,
            covering: self.cover >= 0.75,
        };
        let mut dir = Vec2::from_angle(self.last_angle);
        let mut phase = 0.;
        let mut from = None;
        if let Some(cut) = self.action.as_mut() {
            dir = cut.direction;
            if cut.from.is_none() && self.load > 0.90 {
                cut.from = Some(arm.pose);
            }
            from = cut.from;
            if from.is_some() {
                let old = cut.phase();
                cut.elapsed += dt;
                phase = cut.phase().clamp(0., 1.);
                started = old < 0.10 && phase >= 0.10;
            }
            sample.started = started;
            if (0.15..0.98).contains(&phase) {
                sample.effort = cut.effort;
            }
        }
        if self.load > 0. || preparing {
            let trunk = sample.pose.blend(body(dir, phase), self.load);
            sample.pose = match from {
                Some(from) => path(dir, from, phase),
                None if preparing => Guard {
                    joints: Some(arc(dir).drawn),
                    ..trunk
                },
                None => sample.pose,
            }
            .on(trunk);
        }
        if phase >= 1. {
            self.interrupt(
                sample.pose,
                0.34 + 0.074 * self.action.as_ref().unwrap().effort,
            );
        }
        sample
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn still() -> Reached {
        Reached {
            pose: Guard::READY,
            left: 0.,
        }
    }

    #[test]
    fn taps_cancel_and_short_gestures_survive_one_refresh() {
        let mut stroke = Stroke::default();
        assert!(stroke.begin());
        stroke.drag(Vec2::new(4., -6.));
        stroke.release();
        assert!(!stroke.busy());
        assert!(stroke.begin());
        stroke.drag(Vec2::new(28., -18.));
        stroke.release();
        assert!(stroke.busy());
        let samples: Vec<_> = (0..140)
            .map(|_| stroke.advance(1. / 120., 1., still()))
            .collect();
        assert_eq!(samples.iter().filter(|p| p.started).count(), 1);
        assert!(samples.iter().any(|s| s.effort > 0.4));
        assert!(!stroke.busy());
    }

    #[test]
    fn angle_is_continuous_both_sides_of_a_diagonal() {
        for i in 0..360 {
            let a = (i as f32).to_radians();
            let b = a + 0.001;
            let (x, y) = (
                path(Vec2::from_angle(a), Guard::READY, 0.20),
                path(Vec2::from_angle(b), Guard::READY, 0.20),
            );
            assert!(x.grip.distance(y.grip) < 0.002);
            assert!(x.blade.distance(y.blade) < 0.002);
        }
    }
}
