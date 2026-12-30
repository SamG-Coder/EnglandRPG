//! A torque-driven arm with one moving base and seven coupled coordinates.
//! IK requests a posture. Only muscle, passive joint and contact torques
//! can accelerate the bones. The identical links drive the visible mesh.
mod bid;
mod hand;
mod inertia;
mod muscle;
mod second;
use super::sword::Make;
use crate::people::sword::{ArmCommand, Base, Lay, Links, MAX, MIN, RATE};
pub(super) use bid::{Bid, Held};
use glam::Vec3;
pub(super) use hand::Hand;
use inertia::{Mass, Twist};
use muscle::Muscles;
pub(super) use second::Second;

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

/// How much harder than for a quick cut he drives each joint with his whole
/// body behind it.
const WHOLE: f32 = 1.5;

pub(super) struct Drive<'a> {
    pub target: &'a ArmCommand,
    pub arm: &'a mut Arm,
    /// What is left at each joint after fatigue and injury.
    pub strength: Angles,
    /// A blow to the arm that it has yet to feel.
    pub blow: Option<Blow>,
    /// What is left in the other arm, where that one holds the sword too.
    pub second: f32,
}

/// Newton seconds handed to the arm at one place.
#[derive(Clone, Copy)]
pub(super) struct Blow {
    pub point: Vec3,
    pub impulse: Vec3,
    /// How many of the seven coordinates lie between it and the shoulder.
    pub joints: usize,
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
    /// How the shoulder that carries it was last speeding up.
    #[serde(skip)]
    heave: Twist,
    #[serde(skip)]
    last_goal_rate: Angles,
    #[serde(skip)]
    pub strength: [f32; 7],
}

impl Arm {
    pub fn shift(&mut self, by: Vec3) {
        self.base.iter_mut().for_each(|base| base.position += by);
    }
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
    /// How fast each joint may go on at most, back and forth, before it comes
    /// to its end.
    room: [[f32; 2]; 7],
    mass: Mass,
    inverse: Matrix,
    pub links: Links,
    /// The force that the other hand gives the sword here.
    pub given: Vec3,
}

impl JointLoad {
    /// How the handle will lie in the palm after `h` seconds.
    pub fn lay(&self, h: f32) -> Lay {
        let Lay { angle, gear } = self.links.lay;
        Lay {
            angle: (angle + gear * self.free[5] * h).clamp(0., Lay::MOST),
            gear,
        }
    }

    /// A joint at its end bears what comes. The hand is then as firm as the
    /// forearm behind it, and the fingers feel the whole sword. `borne` is
    /// what each joint has taken up so far in this step.
    pub fn stops(&self, rate: &mut Angles, borne: &mut Angles) {
        for i in 0..7 {
            let own = self.inverse[i][i];
            let free = rate[i] - own * borne[i];
            let bears = (free.clamp(self.room[i][0], self.room[i][1]) - free) / own;
            let more = bears - borne[i];
            if more != 0. {
                for (v, r) in rate.iter_mut().zip(self.inverse[i]) {
                    *v += more * r;
                }
                borne[i] = bears;
            }
        }
    }

    /// Take a blow. The joints past it only follow.
    pub fn strike(&mut self, blow: Blow) {
        let turn: Angles = std::array::from_fn(|i| {
            if i < blow.joints {
                let lever = blow.point - self.links.pivot[i];
                self.links.axis[i].dot(lever.cross(blow.impulse))
            } else {
                0.
            }
        });
        for (rate, row) in self.rate.iter_mut().zip(self.inverse) {
            *rate += dot(row, turn);
        }
    }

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

    /// The same for a turn of the hand about this axis.
    pub fn twist(&self, axis: Vec3) -> Coupling {
        let projection = self.links.axis.map(|own| own.dot(axis));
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

    /// The hand is open, and the next command finds the arm where it wants
    /// it.
    pub fn rest(&mut self) {
        self.hand.start(0.);
        *self = Self {
            hand: self.hand.clone(),
            strength: self.strength,
            ..Self::default()
        };
    }

    pub fn mount(&mut self, target: &ArmCommand) -> Base {
        if let Some(b) = self.base {
            return b;
        }
        self.base = Some(target.base);
        self.desired = target.angle;
        // His trunk can be bent so far that the command asks for more
        // than his joints have.
        self.angle = std::array::from_fn(|i| target.angle[i].clamp(MIN[i], MAX[i]));
        target.base
    }

    pub fn goal(&self) -> Angles {
        self.desired
    }

    pub fn rate(&self) -> Angles {
        self.velocity
    }

    /// The share that the weakest joint has, from injury, tired muscles and
    /// the settings together.
    pub fn vigour(&self, strength: Angles) -> f32 {
        let least = (0..7).fold(f32::MAX, |m, i| m.min(strength[i] * self.strength[i]));
        least * (1. - self.activation.tired())
    }

    /// The most that each joint could give in this posture, down and up.
    /// Fingers that hold the handle also pull the wrist closed.
    fn reserve(&self, q: Angles, v: Angles, strength: Angles) -> [[f32; 2]; 7] {
        let strength = std::array::from_fn(|i| self.strength[i] * strength[i]);
        let mut most = self.activation.reserve(q, v, strength);
        most[6][0] = (most[6][0] - self.hand.tendon_nm).max(0.);
        most[6][1] += self.hand.tendon_nm;
        most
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
        held: Option<(&Make, Option<Second>)>,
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
        self.heave = acceleration;
        self.twist.linear += acceleration.linear * h;
        self.twist.angular += acceleration.angular * h;
        self.base = Some(end);
        let (m, acc, spin) = Mass::limb(&links, self.velocity, acceleration, self.twist.angular);
        let mut desired_acc = [0.; 7];
        let mut stiffness = [0.; 7];
        // With his whole body behind it he is quicker than he is precise.
        let all = 1. + WHOLE * command.drive;
        for i in 0..7 {
            let delta = (goal[i] - self.desired[i]) / h;
            let fast = 1.5 * all * RATE[i];
            let v = delta.clamp(-fast, fast);
            let feed = ((v - self.last_goal_rate[i]) * 28.).clamp(-105. * all, 105. * all);
            self.last_goal_rate[i] += h * feed;
            let gain = [16., 16., 16., 16., 15., 15., 15.][i];
            let error = goal[i] - self.angle[i];
            stiffness[i] = [27., 28., 21., 26., 14., 13., 11.][i] * error
                + [1.95, 2., 1.35, 1.75, 0.65, 0.63, 0.54][i] * (v - self.velocity[i]);
            desired_acc[i] = (error * gain * gain + (v - self.velocity[i]) * 1.69 * gain + feed)
                .clamp(-136. * all, 136. * all);
        }
        self.desired = goal;
        let mut request = m.effort(desired_acc);
        let mut given = Vec3::ZERO;
        if let Some((make, second)) = held {
            let load = inertia::expected_load(make, &links, acc, spin, desired_acc);
            for (i, request) in request.iter_mut().enumerate() {
                *request += load.at(&links, i);
            }
            if let Some(second) = second {
                let speed = self.twist.linear + second.speed(&links, self.velocity);
                given = second.couple(&links, load.about_the_hand(&links), speed);
                for (i, request) in request.iter_mut().enumerate() {
                    *request -= second.at(&links, i, given);
                }
            }
        }
        for i in 0..7 {
            request[i] += stiffness[i];
        }
        let wrap = if held.is_some() {
            command.wrap
        } else {
            [0.; 4]
        };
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
            room: std::array::from_fn(|i| self.room(i, command.drive, h)),
            mass: m,
            inverse: inv,
            given,
        }
    }

    /// How fast joint `i` may go in the next `h` seconds, back and forth.
    fn room(&self, i: usize, drive: f32, h: f32) -> [f32; 2] {
        let limit = RATE[i] * (1.75 + drive);
        [MIN, MAX].map(|end| ((end[i] - self.angle[i]) / h).clamp(-limit, limit))
    }

    pub fn finish(
        &mut self,
        load: JointLoad,
        [force, moment, weight]: [Vec3; 3],
        drive: f32,
        h: f32,
    ) {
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
            let [back, forth] = self.room(i, drive, h);
            let bounded = speed.clamp(back, forth);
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
