//! Single-handed weapon constraint. The gesture supplies an intention in
//! chest space. The solver returns the hilt actually reached by the palm.
use super::{Frame, Rigid, Walk, digits, skeleton::*};
use glam::{Mat4, Quat, Vec3};

#[derive(Clone, Copy, Debug)]
pub(crate) struct Guard {
    /// Hand centre and blade axis in the actor's upright coordinate frame.
    pub grip: Vec3,
    pub blade: Vec3,
    pub edge: Vec3,
    pub turn: f32,
    pub lean: f32,
    pub bank: f32,
    pub brace: f32,
}

impl Guard {
    pub const READY: Self = Self {
        grip: Vec3::new(-0.349, -0.354, 1.064),
        blade: Vec3::new(0.174, -0.967, 0.185),
        edge: Vec3::new(0.4, -0.20, -0.9),
        turn: 0.191,
        lean: 0.058,
        bank: 0.,
        brace: 0.,
    };

    pub fn blend(self, target: Self, t: f32) -> Self {
        Self {
            grip: self.grip.lerp(target.grip, t),
            blade: self.blade.lerp(target.blade, t).normalize_or(target.blade),
            edge: self.edge.lerp(target.edge, t).normalize_or(target.edge),
            turn: self.turn + t * (target.turn - self.turn),
            lean: self.lean + t * (target.lean - self.lean),
            bank: self.bank + t * (target.bank - self.bank),
            brace: self.brace + t * (target.brace - self.brace),
        }
    }
}

// The hand and entire hilt share one mounting transform. All dimensions
// are fitted to the metacarpals in the relaxed palm, before arm splay.
const HANDLE: Vec3 = Vec3::new(-0.3068, -0.9442, -0.1197);
const KNUCKLES: Vec3 = Vec3::new(0.951, -0.309, 0.);

// Shoulder elevation, abduction, internal rotation, elbow flexion,
// forearm roll, wrist deviation, wrist flexion. Local radians / rad s^-1.
// Keep the elbow outside the chest and a reserve before lockout.
pub(crate) const MIN: [f32; 7] = [-0.34, 0.129, -1.26, 0.027, -1.35, -0.34, -0.81];
pub(crate) const MAX: [f32; 7] = [1.97, 1.23, 1.38, 2.12, 1.35, 0.77, 0.82];
pub(crate) const RATE: [f32; 7] = [7.8, 6.2, 8., 10., 10., 8.8, 9.2];
const REST: [f32; 7] = [0.34, 0.34, 0.40, 0.91, -0.39, 0.27, 0.];

// Warm-start a small joint-space solve. Solving on the joint manifold
// avoids switching the bend plane as hand, elbow and point line up.
#[derive(Default)]
pub(crate) struct WeaponArm {
    target: Option<[f32; 7]>,
    motor: [f32; 7],
    angle: [f32; 7],
    trunk: Option<Guard>,
}

#[derive(Clone, Copy)]
struct Chain {
    shoulder: Vec3,
    elbow: Vec3,
    wrist: Vec3,
    centre: Vec3,
    parent: Rigid,
}

struct Reach {
    upper: Rigid,
    fore: Rigid,
    hand: Rigid,
    hilt: Mat4,
    axes: [Vec3; 7],
}

impl Chain {
    fn pose(&self, a: [f32; 7]) -> Reach {
        let lift = Quat::from_rotation_x(-a[0]);
        let out = lift * Quat::from_rotation_y(a[1]);
        let upper = self
            .parent
            .child(self.shoulder, out * Quat::from_rotation_z(a[2]));
        let hinge = upper.child(self.elbow, Quat::from_rotation_x(-a[3]));
        let axis = (self.wrist - self.elbow).normalize();
        let roll = Quat::from_axis_angle(axis, a[4]);
        // Distribute pronation across the sleeve and wrist.
        let fore = hinge.child(self.elbow, Quat::from_axis_angle(axis, 0.72 * a[4]));
        let turn = hinge.child(self.elbow, roll);
        let side = turn.child(
            self.wrist,
            Quat::from_axis_angle(KNUCKLES.normalize(), a[5]),
        );
        let hand = side.child(self.wrist, Quat::from_axis_angle(HANDLE.normalize(), a[6]));
        let z = hand.rotation * HANDLE.normalize();
        let y = hand.rotation * KNUCKLES.normalize();
        let x = y.cross(z).normalize();
        Reach {
            upper,
            fore,
            hand,
            hilt: Mat4::from_cols(
                x.extend(0.),
                z.cross(x).extend(0.),
                z.extend(0.),
                (hand.point(self.centre) + z * 0.010).extend(1.),
            ),
            axes: [
                self.parent.rotation * Vec3::NEG_X,
                self.parent.rotation * lift * Vec3::Y,
                self.parent.rotation * out * Vec3::Z,
                upper.rotation * Vec3::NEG_X,
                hinge.rotation * axis,
                turn.rotation * KNUCKLES.normalize(),
                side.rotation * HANDLE.normalize(),
            ],
        }
    }

    fn solve(&self, state: &mut WeaponArm, target: Guard, dt: f32) -> Reach {
        let first = state.target.is_none();
        let start = state.target.unwrap_or(REST);
        let mut a = start;
        let budget = RATE.map(|rate| if first { 4. } else { dt * rate });
        let mut pose = self.pose(a);
        // Each column of the Jacobian is the instantaneous velocity of
        // the palm, blade direction and guard. A few projected sweeps of
        // the linearised problem are enough at the 120 Hz collision rate.
        for _ in 0..if first { 14 } else { 3 } {
            let grip = pose.hilt.w_axis.truncate();
            let point = pose.hilt.z_axis.truncate();
            let edge = pose.hilt.x_axis.truncate();
            let shoulder = self.parent.point(self.shoulder);
            let elbow = pose.upper.point(self.elbow);
            let wrist = pose.fore.point(self.wrist);
            let pivots = [shoulder, shoulder, shoulder, elbow, elbow, wrist, wrist];
            let mut pos = target.grip - grip;
            let mut aim = target.blade - point;
            // This is a double-edged blade. Both faces are valid. A soft
            // squared alignment term leaves the wrist free near 90 degrees.
            let mut roll = target.edge * edge.dot(target.edge) - edge;
            let mut delta = [0.; 7];
            let mut columns = [(Vec3::ZERO, Vec3::ZERO, Vec3::ZERO); 7];
            for (i, c) in columns.iter_mut().enumerate() {
                let axis = pose.axes[i];
                *c = (
                    axis.cross(grip - pivots[i]),
                    axis.cross(point),
                    axis.cross(edge),
                );
            }
            const AIM: f32 = 0.29 * 0.29;
            const EDGE: f32 = 0.118 * 0.118;
            for i in (0..7).chain((0..7).rev()).chain(0..7) {
                let (p, z, x) = columns[i];
                let prior = [0.003, 0.006, 0.005, 0.003, 0.009, 0.023, 0.012][i];
                let d = a[i] + delta[i];
                let num =
                    p.dot(pos) + AIM * z.dot(aim) + EDGE * x.dot(roll) + prior * (REST[i] - d)
                        - 0.003 * delta[i];
                let den = p.length_squared()
                    + AIM * z.length_squared()
                    + EDGE * x.length_squared()
                    + prior
                    + 0.003;
                // Leave room for the passive end stops to absorb external loads.
                let reserve = [0.04, 0.05, 0.065, 0.07, 0.13, 0.145, 0.12][i];
                let low = (MIN[i] + reserve)
                    .max(start[i] - budget[i])
                    .max(a[i] - 0.24);
                let high = (MAX[i] - reserve)
                    .min(start[i] + budget[i])
                    .min(a[i] + 0.24);
                let step = (d + num / den).clamp(low, high) - d;
                delta[i] += step;
                pos -= p * step;
                aim -= z * step;
                roll -= x * step;
            }
            for i in 0..7 {
                a[i] = (a[i] + delta[i]).clamp(MIN[i], MAX[i]);
            }
            pose = self.pose(a);
        }
        state.target = Some(a);
        if first {
            state.angle = a;
            state.motor = a;
            return pose;
        }
        // Cascaded muscle response bounds acceleration as the IK target
        // reverses. The blade's mass is handled separately by the grip.
        let t = 1. - (-30. * dt).exp();
        for (i, goal) in a.into_iter().enumerate() {
            state.motor[i] += t * (goal - state.motor[i]);
            state.angle[i] += t * (state.motor[i] - state.angle[i]);
        }
        self.pose(state.angle)
    }
}

/// Reference frame supplied by the moving clavicle. World-space dynamics
/// and the render rig always use the very same forward kinematics.
#[derive(Clone, Copy)]
pub(crate) struct Base {
    pub position: Vec3,
    pub rotation: Quat,
}

impl Base {
    pub fn interpolate(self, b: Self, t: f32) -> Self {
        Self {
            position: self.position.lerp(b.position, t),
            rotation: self.rotation.slerp(b.rotation, t),
        }
    }
}

pub(crate) struct ArmCommand {
    pub base: Base,
    pub angle: [f32; 7],
    pub wrap: [f32; 4],
    chain: Chain,
    pub brace: f32,
    closure: [f32; 5],
}

pub(crate) struct Links {
    pub pivot: [Vec3; 7],
    pub axis: [Vec3; 7],
    pub hilt: Mat4,
    pub palm: Vec3,
}

impl ArmCommand {
    pub fn links(&self, base: Base, angle: [f32; 7]) -> Links {
        let mut world = self.chain;
        world.parent = Rigid {
            rotation: base.rotation,
            offset: base.position - base.rotation * world.shoulder,
        };
        let reach = world.pose(angle);
        let p = base.position;
        let e = reach.upper.point(world.elbow);
        let w = reach.fore.point(world.wrist);
        Links {
            pivot: [p, p, p, e, e, w, w],
            axis: reach.axes,
            hilt: reach.hilt,
            palm: reach.hand.point(world.centre),
        }
    }
}

impl Walk {
    /// The guard that would put the hand where this sword is.
    pub(crate) fn guard(&self, frame: &Frame, sword: Rigid, like: Guard) -> Guard {
        let turn = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
        let rise = 0.75 * self.stature + frame.joints[PELVIS].offset.z;
        Guard {
            grip: turn * (sword.offset - frame.root) - Vec3::Z * rise,
            blade: turn * (sword.rotation * Vec3::Z),
            edge: turn * (sword.rotation * Vec3::X),
            ..like
        }
    }

    /// Replace the command with the physically achieved rotations, including
    /// every finger. No independent translation of the hand is allowed.
    pub(crate) fn finish_weapon(&self, frame: &mut Frame, command: &ArmCommand, angle: [f32; 7]) {
        let reach = command.chain.pose(angle);
        let k = limb(0);
        let j = &mut frame.joints;
        j[k + ARM] = reach.upper;
        j[k + FOREARM] = reach.fore;
        j[k + HAND] = reach.hand;
        digits::grip(j, self.stature, command.brace, command.closure, reach.hilt);
        let undo = self.arm_bind(0);
        for i in (k + ARM..=k + HAND).chain(finger(0, 0)..finger(0, 0) + 15) {
            j[i] = j[i].then(undo);
        }
    }

    /// Compose above a complete gait. Keep the legs and both ground
    /// contacts. Follow-through passes through the spine before the head.
    pub(crate) fn prepare_weapon(
        &self,
        frame: &mut Frame,
        target: Guard,
        state: &mut WeaponArm,
        dt: f32,
        closure: [f32; 5],
    ) -> ArmCommand {
        let j = &mut frame.joints;
        let h = self.stature;
        let pitch = Quat::from_rotation_x;
        let roll = Quat::from_rotation_y;
        let yaw = Quat::from_rotation_z;
        let trunk = state
            .trunk
            .map_or(target, |old| old.blend(target, 1. - (-46. * dt).exp()));
        state.trunk = Some(trunk);
        let turn = trunk.turn.clamp(-0.76, 0.78);
        let lean = trunk.lean.clamp(-0.26, 0.39);
        let bank = trunk.bank.clamp(-0.27, 0.27);
        let spine = |z: f32, influence: f32| {
            Rigid::about(
                j[PELVIS].point(Vec3::Z * z),
                yaw(turn * influence) * roll(bank * influence) * pitch(lean * influence),
            )
        };
        let low = spine(0.96 + 0.69 * h, 0.49);
        let high = low.then(spine(1.17 + 0.79 * h, 0.51));
        j[WAIST] = low.then(j[WAIST]);
        j[CHEST] = high.then(j[CHEST]);
        let neck = high.then(Rigid::about(
            j[NECK].point(Vec3::Z * (1.443 + 0.956 * h)),
            pitch(-0.50 * lean) * roll(-0.55 * bank) * yaw(-0.59 * turn),
        ));
        j[NECK] = neck.then(j[NECK]);
        let head = neck.then(Rigid::about(
            j[HEAD].point(Vec3::Z * (1.524 + h)),
            yaw(-0.22 * turn) * pitch(-0.28 * lean),
        ));
        for id in [HEAD, EYE, EYE + 1] {
            j[id] = head.then(j[id]);
        }

        // Keep the empty hand clear of the path of the weapon.
        let brace = trunk.brace.clamp(0., 1.);
        self.pose_arm(
            j,
            1,
            Arm {
                collar: yaw(0.075),
                upper: roll(-0.18 - self.spread - 0.14 * brace) * pitch(0.14 + 0.22 * brace),
                elbow: yaw(-0.41) * pitch(-1.12 - 0.25 * brace),
                wrist: pitch(-0.10),
                lag: brace,
            },
            frame.time,
        );
        let k = limb(0);
        let clavicle = Vec3::Z * (1.362 + 0.92 * h);
        j[k + CLAVICLE] = j[CHEST].child(
            clavicle,
            yaw(0.11 * brace) * roll(0.22 * (trunk.grip.z - 1.21).clamp(-0.35, 0.52)),
        );
        let chain = Chain {
            shoulder: self.shoulder(0),
            elbow: Vec3::new(-0.220, 0.016, 1.111 + 0.674 * h),
            wrist: Vec3::new(-0.246, -0.041, 0.854 + 0.478 * h),
            centre: Vec3::new(-0.2321, -0.0372, 0.7426 + 0.478 * h),
            parent: j[k + CLAVICLE],
        };
        let grip = target.grip + Vec3::Z * (0.75 * h + j[PELVIS].offset.z);
        let reach = chain.solve(state, Guard { grip, ..target }, dt);
        j[k + ARM] = reach.upper;
        j[k + FOREARM] = reach.fore;
        j[k + HAND] = reach.hand;
        let wrap = digits::grip(j, h, brace, closure, reach.hilt);
        let undo = self.arm_bind(0);
        for i in (k + ARM..=k + HAND).chain(finger(0, 0)..finger(0, 0) + 15) {
            j[i] = j[i].then(undo);
        }
        let root = frame.placement(false);
        let parent = Rigid {
            rotation: Quat::from_mat4(&root) * chain.parent.rotation,
            offset: root.transform_point3(chain.parent.offset),
        };
        ArmCommand {
            base: Base {
                position: parent.point(chain.shoulder),
                rotation: parent.rotation,
            },
            chain,
            angle: state.angle,
            wrap,
            brace,
            closure,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::tests::level;

    #[test]
    fn moving_target_holds_both_links_and_bounds_the_wrist() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            let mut state = WeaponArm::default();
            let mut last: Option<Mat4> = None;
            for i in 0..720 {
                let mut frame = walk.sample(0.);
                let angle = i as f32 * 0.031;
                let aim = Vec3::new(angle.cos(), -0.32, angle.sin()).normalize();
                let target = Guard {
                    grip: Vec3::new(-0.16, -0.4, 1.18) + aim * 0.46,
                    blade: aim,
                    ..Guard::READY
                };
                let command =
                    walk.prepare_weapon(&mut frame, target, &mut state, 1. / 120., [1.; 5]);
                let hilt = command.links(command.base, command.angle).hilt;
                let pads = command.wrap;
                assert!(pads.iter().all(|p| *p > 0.5), "incomplete grip {pads:?}");
                let j = &frame.joints[limb(0)..];
                let elbow = Vec3::new(-0.220, 0.016, 1.111 + 0.674 * h);
                let wrist = Vec3::new(-0.246, -0.041, 0.854 + 0.478 * h);
                for (x, y, v) in [
                    (CLAVICLE, ARM, walk.shoulder(0)),
                    (ARM, FOREARM, elbow),
                    (FOREARM, HAND, wrist),
                ] {
                    assert!(j[x].point(v).distance(j[y].point(v)) < 1e-5);
                }
                assert!(hilt.is_finite() && (hilt.determinant() - 1.).abs() < 1e-5);
                assert!(j[FOREARM].rotation.angle_between(j[HAND].rotation) < 1.50);
                if let Some(old) = last {
                    assert!(old.z_axis.dot(hilt.z_axis) > 0.97, "point snapped at {i}");
                }
                last = Some(hilt);
            }
        }
    }
}
