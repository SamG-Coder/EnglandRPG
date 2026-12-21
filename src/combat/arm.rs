//! A torque-driven arm with one moving base and seven coupled coordinates.
//! IK requests a posture. Only muscle, passive joint and contact torques
//! can accelerate the bones. The identical links drive the visible mesh.
mod hand;
mod inertia;
mod muscle;
use crate::people::sword::{ArmCommand, Base, Links, MAX, MIN, RATE};
use glam::Vec3;
pub(super) use hand::Hand;
use inertia::{Mass, Twist};
use muscle::Muscles;

type Angles = [f32; 7];
type Matrix = [Angles; 7];

#[inline]
fn dot(a: Angles, b: Angles) -> f32 {
    let mut v = 0.;
    for i in 0..7 {
        v += a[i] * b[i];
    }
    v
}

pub(super) struct Drive<'a> {
    pub target: &'a ArmCommand,
    pub arm: &'a mut Arm,
    /// What is left at each joint after fatigue and injury.
    pub strength: Angles,
}

#[derive(Default, Clone, serde::Serialize)]
pub(super) struct Arm {
    pub angle: Angles,
    pub hand: Hand,
    desired: Angles,
    velocity: Angles,
    activation: Muscles,
    effort_nm: Angles,
    contact_nm: Angles,
    wrist: [f32; 3],
    wrist_load: [f32; 3],
    gravity_nm: [f32; 3],
    #[serde(skip)]
    base: Option<Base>,
    #[serde(skip)]
    twist: Twist,
    #[serde(skip)]
    last_goal_rate: Angles,
    #[serde(skip)]
    pub strength: [f32; 7],
}

pub(super) fn muscle_names() -> [&'static str; 25] {
    muscle::names()
}

#[derive(Clone, Copy, Default)]
pub(super) struct Coupling {
    projection: Angles,
    response: Angles,
    pub inverse: f32,
}

impl Coupling {
    #[inline]
    pub fn speed(self, rate: Angles) -> f32 {
        dot(self.projection, rate)
    }
    #[inline]
    pub fn apply(self, rate: &mut Angles, j: f32) {
        for (d, g) in rate.iter_mut().zip(self.response) {
            *d -= g * j;
        }
    }
}

pub(super) struct JointLoad {
    pub rate: Angles,
    free: Angles,
    mass: Mass,
    inverse: Matrix,
    pub links: Links,
}

impl JointLoad {
    pub fn coupling(&self, p: Vec3, axis: Vec3) -> Coupling {
        let projection =
            std::array::from_fn(|i| self.links.axis[i].dot((p - self.links.pivot[i]).cross(axis)));
        let response = self.inverse.map(|row| dot(row, projection));
        Coupling {
            projection,
            response,
            inverse: dot(projection, response),
        }
    }
}

impl Arm {
    pub fn new(grip: f32) -> Self {
        Self {
            hand: Hand::new(grip),
            strength: [1.; 7],
            ..Self::default()
        }
    }

    pub fn mount(&mut self, target: &ArmCommand) -> Base {
        if let Some(b) = self.base {
            return b;
        }
        self.base = Some(target.base);
        self.desired = target.angle;
        self.angle = target.angle;
        target.base
    }

    pub fn goal(&self) -> Angles {
        self.desired
    }

    /// Where the joints would be after `dt` at their present rates.
    pub fn ahead(&self, dt: f32) -> Angles {
        std::array::from_fn(|i| (self.angle[i] + dt * self.velocity[i]).clamp(MIN[i], MAX[i]))
    }

    pub fn begin(
        &mut self,
        command: &ArmCommand,
        end: Base,
        goal: Angles,
        strength: Angles,
        holding: bool,
        h: f32,
    ) -> JointLoad {
        let base = self.mount(command);
        let links = command.links(base, self.angle);
        let raw = Twist {
            linear: (end.position - base.position) / h,
            angular: (end.rotation * base.rotation.conjugate()).to_scaled_axis() / h,
        };
        let acceleration = Twist {
            linear: ((raw.linear - self.twist.linear) * 48.).clamp_length_max(75.),
            angular: ((raw.angular - self.twist.angular) * 48.).clamp_length_max(170.),
        };
        self.twist.linear += acceleration.linear * h;
        self.twist.angular += acceleration.angular * h;
        self.base = Some(end);
        let (m, acc, spin) = Mass::limb(&links, self.velocity, acceleration, self.twist.angular);
        let mut desired_acc = [0.; 7];
        let mut stiffness = [0.; 7];
        for i in 0..7 {
            let delta = (goal[i] - self.desired[i]) / h;
            let v = delta.clamp(-RATE[i], RATE[i]);
            let feed = ((v - self.last_goal_rate[i]) * 28.).clamp(-105., 105.);
            self.last_goal_rate[i] += h * feed;
            let gain = [16., 16., 16., 16., 15., 15., 15.][i];
            let error = goal[i] - self.angle[i];
            stiffness[i] = [27., 28., 21., 26., 14., 13., 11.][i] * error
                + [1.95, 2., 1.35, 1.75, 0.65, 0.63, 0.54][i] * (v - self.velocity[i]);
            desired_acc[i] = (error * gain * gain + (v - self.velocity[i]) * 1.69 * gain + feed)
                .clamp(-136., 136.);
        }
        self.desired = goal;
        let mut request = m.effort(desired_acc);
        if holding {
            let load = inertia::expected_load(&links, acc, spin, desired_acc);
            for i in 0..7 {
                request[i] += load[i];
            }
        }
        for i in 0..7 {
            request[i] += stiffness[i];
        }
        let wrap = if holding { command.wrap } else { [0.; 4] };
        self.hand
            .clamp_grip(self.angle, self.velocity, command.brace, wrap);
        request[6] -= self.hand.tendon_nm;
        let mut torque = self.activation.excite(
            self.angle,
            self.velocity,
            request,
            std::array::from_fn(|i| self.strength[i] * strength[i]),
            h,
        );
        torque[6] += self.hand.tendon_nm;
        self.effort_nm = torque;
        self.wrist = links.pivot[5].to_array();
        let inv = inertia::inverse(m.matrix);
        let rhs = std::array::from_fn(|i| torque[i] + m.loads[i]);
        let rate = std::array::from_fn(|i| self.velocity[i] + h * dot(inv[i], rhs));
        JointLoad {
            links,
            rate,
            free: rate,
            mass: m,
            inverse: inv,
        }
    }

    pub fn finish(&mut self, load: JointLoad, force: Vec3, moment: Vec3, weight: Vec3, h: f32) {
        let impulse = std::array::from_fn(|i| (load.rate[i] - load.free[i]) / h);
        self.contact_nm = load.mass.matrix.map(|row| dot(row, impulse));
        self.wrist_load = (moment
            + (load.links.hilt.w_axis.truncate() - load.links.pivot[5]).cross(force))
        .to_array();
        self.gravity_nm = weight.to_array();
        self.velocity = load.rate;
        // Project the unilateral stops in joint space so that an elbow
        // stop also feeds back into the shoulder and the distal joints.
        for i in (0..7).chain((0..7).rev()) {
            let speed = self.velocity[i];
            let limit = RATE[i] * 1.75;
            let bounded = speed
                .clamp(-limit, limit)
                .clamp((MIN[i] - self.angle[i]) / h, (MAX[i] - self.angle[i]) / h);
            let change = (bounded - speed) / load.inverse[i][i];
            if change != 0. {
                for (v, r) in self.velocity.iter_mut().zip(load.inverse[i]) {
                    *v += change * r;
                }
            }
        }
        for i in 0..7 {
            let angle = self.angle[i];
            self.angle[i] = (angle + h * self.velocity[i]).clamp(MIN[i], MAX[i]);
            self.velocity[i] = (self.angle[i] - angle) / h;
        }
    }
}
