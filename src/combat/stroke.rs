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
    load: f32,
    last_angle: f32,
    /// One when the other man stands within reach.
    close: f32,
    action: Option<Cut>,
    recovery: Option<Recovery>,
    pub fatigue: f32,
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
        let mut from = self.from;
        if draw > 0. {
            from.grip += self.out * ease(t / draw);
        }
        from.blend(ready, ease((t - draw) / (1. - draw)))
    }
}

#[derive(Debug)]
struct Cut {
    elapsed: f32,
    duration: f32,
    effort: f32,
    direction: Vec2,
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

/// Profile film, ~0.57 s guard, 0.77 s extension, 1.07 s follow-through.
/// Shoulder travel leads wrist rotation. Sweep the actual forearm-limited
/// blade returned by the IK solve, never this desired arc.
fn path(dir: Vec2, t: f32) -> Guard {
    let axis = Vec3::new(-dir.x, 0., dir.y);
    let body = 2. * ease((t + 0.045) / 0.94) - 1.;
    let arm = 2. * ease(t / 0.94) - 1.;
    let wrist = 2. * ease((t - 0.09) / 0.76) - 1.;
    let extension = (1. - arm * arm).max(0.);
    let vertical = axis.z.abs();
    let radius = Vec3::new(0.391, 0., 0.386);
    let mut grip = Vec3::new(-0.084, -0.221 - 0.402 * extension, 1.273) + radius * axis * arm;
    // Keep a vertical chamber outside the face and the body cylinder.
    grip.x -= vertical * (0.092 + 0.151 * (1. - extension));
    grip.y -= 0.068 * (1. - extension) * (1. + axis.x * arm);
    grip.z += 0.11 * (1. - vertical) * (1. - t);
    let angle = wrist * 1.35;
    let (sin, cos) = angle.sin_cos();
    let blade = Vec3::NEG_Y * cos + axis * sin + Vec3::X * 0.08 - Vec3::Z * 0.047;
    Guard {
        grip,
        blade: blade.normalize(),
        edge: axis * cos + Vec3::Y * sin,
        turn: 0.16 + 0.58 * axis.x * body + 0.17 * vertical * body,
        lean: 0.035 + 0.12 * ease(t / 0.70) - 0.10 * axis.z * body,
        bank: axis.x * body * 0.106 - vertical * 0.035,
        brace: 0.76 + 0.24 * extension,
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
};

const COVER: Guard = Guard {
    grip: Vec3::new(-0.30, -0.442, 1.142),
    blade: Vec3::new(0.733, -0.193, 0.652),
    edge: Vec3::NEG_Y,
    turn: 0.235,
    lean: -0.059,
    bank: -0.065,
    brace: 1.,
};

/// Guards against a cut from the left, then every 45 degrees over the head
/// to the right and back underneath, as grip, blade and body turn. A search
/// over simulated blows between the fitted men found where each one stops
/// the cut. They are not taken from a fight book.
const WARDS: [([f32; 3], [f32; 3], f32); 8] = [
    ([0.155, -0.322, 1.053], [0.766, -0.240, 0.596], 0.42),
    ([-0.073, -0.372, 1.600], [0.991, -0.052, -0.124], 0.30),
    ([-0.217, -0.506, 1.596], [0.960, -0.259, 0.103], 0.00),
    ([0.024, -0.359, 1.577], [0.791, 0.029, 0.612], -0.29),
    ([-0.454, -0.481, 1.081], [-0.475, 0.041, 0.879], -0.04),
    ([-0.196, -0.558, 1.273], [0.633, -0.168, -0.756], 0.55),
    ([-0.252, -0.480, 1.025], [0.974, 0.010, -0.226], 0.00),
    ([0.160, -0.458, 1.112], [0.720, -0.294, -0.628], -0.04),
];

fn ward(side: f32) -> Guard {
    let at = |i: usize| {
        let (grip, blade, turn) = WARDS[i % 8];
        let blade = Vec3::from_array(blade).normalize();
        let (up, left) = (i as f32 * std::f32::consts::FRAC_PI_4).sin_cos();
        // The edge faces the cut, eased towards the front for the wrist.
        let edge = Vec3::new(left * 0.7, -0.6, up * 0.7);
        Guard {
            grip: Vec3::from_array(grip),
            blade,
            edge: edge.reject_from_normalized(blade).normalize(),
            turn,
            lean: -0.05,
            bank: -0.05,
            brace: 1.,
        }
    };
    let turns = side.rem_euclid(std::f32::consts::TAU) / std::f32::consts::FRAC_PI_4;
    let i = turns as usize;
    at(i).blend(at(i + 1), ease(turns.fract()))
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
        let delta = Vec2::from_angle(self.side).angle_to(Vec2::from_angle(goal));
        self.side += delta.clamp(-11. * dt, 11. * dt);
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
    pub fn attacking(&self) -> bool {
        self.action.is_some()
    }
    pub fn interrupt(&mut self, from: Guard, seconds: f32) {
        self.withdraw(from, Vec3::ZERO, seconds);
    }

    /// Give up the stroke and move the grip along `out` before recovering.
    pub fn withdraw(&mut self, from: Guard, out: Vec3, seconds: f32) {
        self.action = None;
        self.recovery = Some(Recovery {
            from,
            out,
            elapsed: 0.,
            duration: seconds,
        });
        self.load = 0.;
        self.cover = 0.;
        self.drag = None;
        self.queued = None;
    }

    pub fn advance(&mut self, dt: f32, balance: f32) -> Sample {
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
            let effort = strength * balance * (1. - 0.38 * self.fatigue);
            self.fatigue = (self.fatigue + strength * 0.24).min(1.);
            self.action = Some(Cut {
                elapsed: -0.277 * (1. - self.load),
                duration: 0.564 - 0.139 * effort,
                effort,
                direction: offset.normalize(),
            });
        }

        let preparing = intent.is_some_and(|o| o.length_squared() > 16.) || self.action.is_some();
        self.load = (self.load + dt * if preparing { 3.61 } else { -4.2 }).clamp(0., 1.);
        self.cover =
            (self.cover + dt * if self.guard && !preparing { 4.6 } else { -4.6 }).clamp(0., 1.);
        let mut sample = Sample {
            pose: rest.blend(
                COVER.blend(ward(self.side), ease(self.sure)),
                ease(self.cover),
            ),
            effort: 0.,
            started,
            covering: self.cover >= 0.75,
        };
        let mut dir = Vec2::from_angle(self.last_angle);
        let mut phase = 0.;
        if let Some(cut) = self.action.as_mut() {
            let old = cut.phase();
            cut.elapsed += dt;
            phase = cut.phase().clamp(0., 1.);
            dir = cut.direction;
            started = old < 0.10 && phase >= 0.10;
            sample.started = started;
            if (0.15..0.98).contains(&phase) {
                sample.effort = cut.effort;
            }
        }
        if self.load > 0. {
            sample.pose = sample.pose.blend(path(dir, phase), ease(self.load));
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
        let samples: Vec<_> = (0..140).map(|_| stroke.advance(1. / 120., 1.)).collect();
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
                path(Vec2::from_angle(a), 0.20),
                path(Vec2::from_angle(b), 0.20),
            );
            assert!(x.grip.distance(y.grip) < 0.002);
            assert!(x.blade.distance(y.blade) < 0.002);
        }
    }
}
