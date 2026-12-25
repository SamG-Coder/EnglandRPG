//! Single-handed weapon constraint. The gesture supplies an intention in
//! chest space. The solver returns the hilt actually reached by the palm.
use super::{
    Frame, Rigid, Walk,
    carry::mirrored,
    digits,
    poise::{Loose, Poise},
    skeleton::*,
    stride::side,
};
use glam::{Mat4, Quat, Vec3};
mod second;
pub(crate) use second::{Other, Second};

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
    /// How much of his whole body he puts into a swing, up to one.
    pub drive: f32,
    /// How far the hips move from the middle of the stance.
    pub hips: Vec3,
    /// How far he has let go of his guard. At one he only carries the sword.
    pub ease: f32,
    /// The arm itself, where that is known. The hand only follows it.
    pub joints: Option<[f32; 7]>,
    /// Part of one continuous cut.
    pub cut: bool,
}

impl Guard {
    pub const READY: Self = Self {
        grip: Vec3::new(-0.315, -0.370, 1.060),
        blade: Vec3::new(0.150, -0.870, 0.470),
        edge: Vec3::new(0.10, -0.47, -0.88),
        turn: 0.191,
        lean: 0.058,
        bank: 0.,
        brace: 0.,
        drive: 0.,
        hips: Vec3::ZERO,
        ease: 0.,
        joints: None,
        cut: false,
    };

    /// The other edge, if that one is nearer. Both are sharp.
    fn nearer(self, edge: Vec3) -> Vec3 {
        if self.edge.dot(edge) < 0. {
            -edge
        } else {
            edge
        }
    }

    /// Directions turn along the arc at an even pace. A straight line
    /// between two nearly opposite ones would flip over in the middle.
    pub fn blend(self, target: Self, t: f32) -> Self {
        Self {
            grip: self.grip.lerp(target.grip, t),
            blade: self.blade.slerp(target.blade, t).normalize(),
            edge: self.edge.slerp(self.nearer(target.edge), t).normalize(),
            turn: self.turn + t * (target.turn - self.turn),
            lean: self.lean + t * (target.lean - self.lean),
            bank: self.bank + t * (target.bank - self.bank),
            brace: self.brace + t * (target.brace - self.brace),
            drive: self.drive + t * (target.drive - self.drive),
            hips: self.hips.lerp(target.hips, t),
            ease: self.ease + t * (target.ease - self.ease),
            joints: None,
            cut: false,
        }
    }

    /// These arms on that body.
    pub fn on(self, body: Self) -> Self {
        Self {
            turn: body.turn,
            lean: body.lean,
            bank: body.bank,
            brace: body.brace,
            drive: body.drive,
            hips: body.hips,
            ease: body.ease,
            ..self
        }
    }
}

// The hand and entire hilt share one mounting transform. All dimensions
// are fitted to the metacarpals in the relaxed palm, before arm splay.
const HANDLE: Vec3 = digits::ACROSS;
const KNUCKLES: Vec3 = digits::PALM;

// Shoulder elevation, abduction, internal rotation, elbow flexion,
// forearm roll, wrist deviation, wrist flexion. Local radians / rad s^-1.
// Keep the elbow outside the chest and a reserve before lockout.
// The fitted hand rests 15.6 degrees towards the little finger and 8.6
// back. From a straight wrist these stops lie 20 degrees towards the thumb,
// 35 towards the little finger, 55 back and 38 forward.
pub(crate) const MIN: [f32; 7] = [-0.34, 0.129, -1.26, 0.027, -1.35, -0.62, -0.81];
pub(crate) const MAX: [f32; 7] = [1.97, 1.23, 1.38, 2.12, 1.35, 0.34, 0.82];
pub(crate) const RATE: [f32; 7] = [7.8, 6.2, 8., 10., 10., 8.8, 9.2];
const REST: [f32; 7] = [0.34, 0.34, 0.40, 0.91, -0.39, -0.18, -0.10];
/// Deviation of a straight wrist in these coordinates.
pub(crate) const STRAIGHT: f32 = -0.272;

/// How the handle lies in the palm, in radians from square across it. With
/// the wrist cocked it is square. As the wrist turns towards the little
/// finger, the lower fingers let the pommel up against the heel of the hand
/// and the point goes forward on an almost straight wrist.
#[derive(Clone, Copy, Default)]
pub(crate) struct Lay {
    pub angle: f32,
    /// Change of that angle for each radian of the wrist.
    pub gear: f32,
}

impl Lay {
    pub const MOST: f32 = 0.54;
    const FROM: f32 = -0.55;
    const TO: f32 = 0.;

    pub fn at(deviation: f32) -> Self {
        let span = Self::TO - Self::FROM;
        let t = ((deviation - Self::FROM) / span).clamp(0., 1.);
        Self {
            angle: Self::MOST * t * t * (3. - 2. * t),
            gear: Self::MOST * 6. * t * (1. - t) / span,
        }
    }
}

// Warm-start a small joint-space solve. Solving on the joint manifold
// avoids switching the bend plane as hand, elbow and point line up.
pub(crate) struct WeaponArm {
    /// Where the blade in that hand begins and ends, in metres along the
    /// handle axis from the middle of the hand.
    pub steel: [f32; 2],
    angle: Option<[f32; 7]>,
    /// The hand and blade that these angles were found for.
    asked: Option<[Vec3; 2]>,
    /// Turn, lean, bank and shift of the hips, and how fast they change.
    trunk: Option<[[f32; 2]; 6]>,
    /// Counts the steps between second looks.
    look: u8,
    pub poise: Poise,
    /// The left hand, where the handle is long enough for both.
    pub other: Other,
}

/// How fast a trunk turns, leans, banks and shifts at the hips, and how
/// hard it sets off and stops. Radians, metres and seconds. In a full swing
/// he puts two thirds as much again into it.
const SWAY: [[f32; 2]; 6] = [
    [7., 48.],
    [3.5, 30.],
    [3.5, 30.],
    [1.2, 9.],
    [1.2, 9.],
    [1.2, 9.],
];

/// How much of the lift and of the bend of a walking arm is left in one
/// that carries a sword.
const LOOSE: [f32; 2] = [0.3, 0.3];

impl Default for WeaponArm {
    fn default() -> Self {
        Self::with([0.051, 0.746])
    }
}

impl WeaponArm {
    pub fn with(steel: [f32; 2]) -> Self {
        Self {
            steel,
            angle: None,
            asked: None,
            trunk: None,
            look: 0,
            poise: Poise::default(),
            other: Other::default(),
        }
    }

    /// Take the trunk of this pose along as fast as it can go.
    fn sway(&mut self, pose: Guard, dt: f32) -> Guard {
        let goal = [
            pose.turn,
            pose.lean,
            pose.bank,
            pose.hips.x,
            pose.hips.y,
            pose.hips.z,
        ];
        let all = 1. + 0.65 * pose.drive;
        let trunk = self.trunk.get_or_insert(goal.map(|at| [at, 0.]));
        for (([at, rate], goal), [fast, hard]) in trunk.iter_mut().zip(goal).zip(SWAY) {
            let (fast, hard) = (fast * all, hard * all);
            // As fast as it can still stop from.
            let gap = goal - *at;
            let far = gap.abs();
            let speed = (hard * 1.1 * far).sqrt().min(28. * far).min(fast);
            let push = speed.copysign(gap) - *rate;
            *rate += push.clamp(-hard * dt, hard * dt);
            *at += *rate * dt;
        }
        let [turn, lean, bank, x, y, z] = trunk.map(|t| t[0]);
        Guard {
            turn,
            lean,
            bank,
            hips: Vec3::new(x, y, z),
            ..pose
        }
    }
}

#[derive(Clone, Copy)]
pub(super) struct Chain {
    pub shoulder: Vec3,
    pub elbow: Vec3,
    pub wrist: Vec3,
    pub centre: Vec3,
    pub parent: Rigid,
    /// Steel from the guard to the point of what the hand holds.
    pub steel: [f32; 2],
    /// How far a lifted arm may go across his chest, in radians.
    pub across: f32,
}

/// One of his own limbs, which his blade has to go round.
#[derive(Clone, Copy)]
pub(crate) struct Rod {
    pub ends: [Vec3; 2],
    pub radius: f32,
}

/// The nearest points of two lines, on the first and on the second.
pub(crate) fn nearest(a: [Vec3; 2], b: [Vec3; 2]) -> [Vec3; 2] {
    let (u, v, w) = (a[1] - a[0], b[1] - b[0], a[0] - b[0]);
    let (uu, uv, vv) = (u.dot(u), u.dot(v), v.dot(v).max(1e-9));
    let (uw, vw) = (u.dot(w), v.dot(w));
    let den = uu * vv - uv * uv;
    let s = if den > 1e-9 {
        ((uv * vw - vv * uw) / den).clamp(0., 1.)
    } else {
        0.
    };
    let t = ((uv * s + vw) / vv).clamp(0., 1.);
    let s = ((uv * t - uw) / uu.max(1e-9)).clamp(0., 1.);
    [a[0] + u * s, b[0] + v * t]
}

pub(super) struct Reach {
    pub upper: Rigid,
    pub fore: Rigid,
    pub hand: Rigid,
    pub hilt: Mat4,
    axes: [Vec3; 7],
    pub lay: Lay,
}

impl Chain {
    /// The least angle of joint `i` with the arm lifted like this. A hanging
    /// arm has the trunk beside it. One that is raised goes past it.
    fn least(&self, i: usize, lift: f32) -> f32 {
        let past = ((lift - 0.2) / 0.9).clamp(0., 1.);
        MIN[i] - if i == 1 { self.across * past } else { 0. }
    }

    pub fn pose(&self, a: [f32; 7]) -> Reach {
        self.hold(a, Lay::at(a[5]))
    }

    fn hold(&self, a: [f32; 7], lay: Lay) -> Reach {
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
        let square = hand.rotation * HANDLE.normalize();
        let y = hand.rotation * KNUCKLES.normalize();
        let slant = Quat::from_axis_angle(y, lay.angle);
        let z = slant * square;
        let x = y.cross(z).normalize();
        // Towards the fingers, out of the palm and along the handle.
        let [reach, away, along] = digits::seat(lay.angle / Lay::MOST);
        let seat = y.cross(square) * reach + y * away + square * (0.010 + along);
        Reach {
            upper,
            fore,
            hand,
            hilt: Mat4::from_cols(
                x.extend(0.),
                z.cross(x).extend(0.),
                z.extend(0.),
                (hand.point(self.centre) + seat).extend(1.),
            ),
            lay,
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

    /// Angles that meet this pose as well as the joints allow.
    fn solve(&self, state: &mut WeaponArm, target: Guard, own: &[Rod]) -> Reach {
        if let Some(angle) = target.joints {
            state.angle = Some(angle);
            state.asked = None;
            return self.pose(angle);
        }
        // Look again from the resting arm when the pose has jumped.
        let asked = [target.grip, target.blade];
        let near = state.asked.is_none_or(|[grip, blade]| {
            grip.distance(target.grip) < 0.09 && blade.distance(target.blade) < 0.45
        });
        state.asked = Some(asked);
        let mut best = match state.angle.filter(|_| near) {
            Some(warm) => self.sweep(warm, REST, target, own, 3),
            None => self.sweep(REST, REST, target, own, 14),
        };
        // Wound up against its stops, the arm turns over instead. Along a
        // cut it cannot.
        let miss = |a| {
            let hilt = self.pose(a).hilt;
            let off = hilt.z_axis.truncate().angle_between(target.blade);
            hilt.w_axis.truncate().distance(target.grip) + 0.29 * off
        };
        state.look = (state.look + 1) % 8;
        if near && !target.cut && state.look == 0 && miss(best) > 0.17 {
            let fresh = self.sweep(REST, REST, target, own, 14);
            if miss(fresh) < 0.6 * miss(best) {
                best = fresh;
            }
        }
        state.angle = Some(best);
        self.pose(best)
    }

    /// Go from the angles `a` towards the target. What the target leaves open
    /// stays near `rest`.
    pub fn sweep(
        &self,
        mut a: [f32; 7],
        rest: [f32; 7],
        target: Guard,
        own: &[Rod],
        sweeps: usize,
    ) -> [f32; 7] {
        let mut pose = self.pose(a);
        // Each column of the Jacobian is the instantaneous velocity of
        // the palm, blade direction and guard. A few projected sweeps of
        // the linearised problem are enough at the 120 Hz collision rate.
        for _ in 0..sweeps {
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
                // The handle turns further than the wrist does.
                let gear = if i == 5 { 1. + pose.lay.gear } else { 1. };
                *c = (
                    axis.cross(grip - pivots[i]),
                    axis.cross(point) * gear,
                    axis.cross(edge) * gear,
                );
            }
            // Rows for the gaps between the blade and his own body. Each
            // one counts only where the step would close it.
            let blade = self.steel.map(|s| grip + point * s);
            let mut gaps = [(1f32, [0f32; 7]); 9];
            for (row, rod) in gaps.iter_mut().zip(own) {
                let [p, q] = nearest(blade, rod.ends);
                let away = p - q;
                let far = away.length();
                if far < rod.radius + 0.30 && far > 1e-4 {
                    let n = away / far;
                    let turn = |i: usize| {
                        let own = pose.axes[i].cross(p - pivots[i]);
                        let lay = pose.axes[5].cross(p - grip) * pose.lay.gear;
                        n.dot(if i == 5 { own + lay } else { own })
                    };
                    *row = (far - rod.radius, std::array::from_fn(turn));
                }
            }
            const BODY: f32 = 16.;
            const AIM: f32 = 0.29 * 0.29;
            const EDGE: f32 = 0.118 * 0.118;
            for i in (0..7).chain((0..7).rev()).chain(0..7) {
                let (p, z, x) = columns[i];
                let prior = [0.003, 0.006, 0.005, 0.003, 0.009, 0.023, 0.012][i];
                let d = a[i] + delta[i];
                let mut num =
                    p.dot(pos) + AIM * z.dot(aim) + EDGE * x.dot(roll) + prior * (rest[i] - d)
                        - 0.003 * delta[i];
                let mut den = p.length_squared()
                    + AIM * z.length_squared()
                    + EDGE * x.length_squared()
                    + prior
                    + 0.003;
                for (gap, turn) in &gaps {
                    if *gap < 0. {
                        num -= BODY * turn[i] * gap;
                        den += BODY * turn[i] * turn[i];
                    }
                }
                // Leave room for the passive end stops to absorb external loads.
                let reserve = [0.04, 0.05, 0.065, 0.07, 0.13, 0.145, 0.12][i];
                let low = (self.least(i, a[0]) + reserve).max(a[i] - 0.24);
                let high = (MAX[i] - reserve).min(a[i] + 0.24).max(low);
                let step = (d + num / den).clamp(low, high) - d;
                delta[i] += step;
                pos -= p * step;
                aim -= z * step;
                roll -= x * step;
                for (gap, turn) in &mut gaps {
                    *gap += turn[i] * step;
                }
            }
            for i in 0..7 {
                a[i] = (a[i] + delta[i]).clamp(self.least(i, a[0]), MAX[i]);
            }
            pose = self.pose(a);
        }
        a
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
    /// How much of his whole body goes into it, up to one.
    pub drive: f32,
    closure: [f32; 5],
    /// His own body in the world, which the blade has to go round.
    pub own: [Rod; 9],
    /// What his left hand does for it.
    pub second: Option<Second>,
}

pub(crate) struct Links {
    pub pivot: [Vec3; 7],
    pub axis: [Vec3; 7],
    pub hilt: Mat4,
    pub palm: Vec3,
    pub lay: Lay,
}

impl Links {
    /// How a place fixed to the sword moves as joint `i` turns, given from
    /// the middle of the handle, and how the sword turns with it.
    pub fn carry(&self, i: usize, from: Vec3) -> (Vec3, Vec3) {
        let axis = self.axis[i];
        let shift = axis.cross(self.hilt.w_axis.truncate() + from - self.pivot[i]);
        if i == 5 {
            let lay = axis * self.lay.gear;
            (shift + lay.cross(from), axis + lay)
        } else {
            (shift, axis)
        }
    }
}

impl ArmCommand {
    /// Where the blade begins and ends along the handle axis.
    pub fn steel(&self) -> [f32; 2] {
        self.chain.steel
    }

    pub fn links(&self, base: Base, angle: [f32; 7]) -> Links {
        self.hold(base, angle, Lay::at(angle[5]))
    }

    /// The same arm with the handle lying in the palm as given.
    pub fn hold(&self, base: Base, angle: [f32; 7], lay: Lay) -> Links {
        let mut world = self.chain;
        world.parent = Rigid {
            rotation: base.rotation,
            offset: base.position - base.rotation * world.shoulder,
        };
        let reach = world.hold(angle, lay);
        let p = base.position;
        let e = reach.upper.point(world.elbow);
        let w = reach.fore.point(world.wrist);
        Links {
            pivot: [p, p, p, e, e, w, w],
            axis: reach.axes,
            hilt: reach.hilt,
            palm: reach.hand.point(world.centre),
            lay,
        }
    }
}

impl Walk {
    /// The right arm on this collar bone.
    pub(super) fn chain(&self, parent: Rigid, steel: [f32; 2]) -> Chain {
        let h = self.stature;
        Chain {
            shoulder: self.shoulder(0),
            elbow: self.elbow(0),
            wrist: Vec3::new(-0.246, -0.041, 0.854 + 0.478 * h),
            centre: Vec3::new(-0.2321, -0.0372, 0.7426 + 0.478 * h),
            parent,
            steel,
            across: 0.,
        }
    }

    /// His left arm by the joints of the right one in a mirror, `share` of
    /// the way from where it is. The fingers stay as they are.
    pub(crate) fn lay_left(&self, frame: &mut Frame, angle: [f32; 7], share: f32) {
        let before = frame.joints;
        let j = &mut frame.joints;
        let k = limb(1);
        let chain = self.chain(mirrored(j[k + CLAVICLE]), [0.; 2]);
        let reach = chain.pose(angle);
        let undo = self.arm_bind(0);
        for (i, bone) in (k + ARM..).zip([reach.upper, reach.fore, reach.hand]) {
            j[i] = mirrored(bone.then(undo));
        }
        let moved = j[k + HAND].then(before[k + HAND].undo());
        for finger in &mut j[finger(1, 0)..finger(1, 0) + 15] {
            *finger = moved.then(*finger);
        }
        frame.leave(&before, share);
    }

    /// His left arm hangs out from the shoulder by so many radians more.
    pub(crate) fn part_left(&self, frame: &mut Frame, angle: f32) {
        let j = &mut frame.joints;
        let k = limb(1);
        let pivot = j[k + CLAVICLE].point(self.shoulder(1));
        let turn = Quat::from_axis_angle(j[CHEST].rotation * Vec3::Y, -angle);
        let out = Rigid {
            rotation: turn,
            offset: pivot - turn * pivot,
        };
        for i in (k + ARM..=k + HAND).chain(finger(1, 0)..finger(1, 0) + 15) {
            j[i] = out.then(j[i]);
        }
    }

    /// The guard that would put the hand where this sword is.
    pub(crate) fn guard(&self, frame: &Frame, sword: Rigid, like: Guard) -> Guard {
        let turn = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
        Guard {
            grip: turn * (sword.offset - frame.root) - self.shifted(frame),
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
        let lay = reach.lay.angle / Lay::MOST;
        digits::grip(
            j,
            self.stature,
            command.brace,
            command.closure,
            lay,
            reach.hilt,
        );
        let undo = self.arm_bind(0);
        for i in (k + ARM..=k + HAND).chain(finger(0, 0)..finger(0, 0) + 15) {
            j[i] = j[i].then(undo);
        }
        if let Some(second) = &command.second {
            self.lay_second(j, second, reach.hilt, command.brace);
        }
    }

    /// Where the hips have gone, which the hand is measured from.
    fn shifted(&self, frame: &Frame) -> Vec3 {
        let middle = Vec3::Z * (0.876 + 0.696 * self.stature);
        frame.joints[PELVIS].point(middle) - middle + Vec3::Z * (0.75 * self.stature)
    }

    /// Drive the hips over planted boots. The knees and the ankles give, and
    /// the hips sink where a leg would not reach. The walk has seen to that
    /// already where he only walks.
    pub(super) fn drive(&self, j: &mut [Rigid; JOINTS], shift: Vec3, turn: f32, share: f32) {
        let h = self.stature;
        let middle = j[PELVIS].point(Vec3::Z * (0.876 + 0.696 * h));
        let mut hips = Rigid::about(middle, Quat::from_rotation_z(turn));
        hips.offset += shift;
        let legs = [0, 1].map(|i| Leg::new(side(i), h));
        let spare = [0, 1].map(|i| legs[i].limit(hips.then(j[PELVIS]), j[limb(i) + FOOT]) - 0.002);
        // Round the corner where the other leg takes over.
        let (a, b) = (spare[0].min(spare[1]), spare[0].max(spare[1]));
        let gap = (0.02 - (b - a)).max(0.);
        hips.offset.z += share * (a - gap * gap / 0.08).min(0.);
        for id in [PELVIS, WAIST, CHEST, NECK, BREATH].into_iter().chain(FACE) {
            j[id] = hips.then(j[id]);
        }
        let pelvis = j[PELVIS];
        for (i, leg) in legs.iter().enumerate() {
            leg.solve(pelvis, &mut j[limb(i)..]);
        }
    }

    /// Waist and chest turn, lean and bank above the hips.
    pub(super) fn bend_spine(&self, j: &mut [Rigid; JOINTS], by: [f32; 3]) {
        let h = self.stature;
        let spine = |z: f32, influence: f32| {
            let [turn, lean, bank] = by.map(|angle| angle * influence);
            Rigid::about(
                j[PELVIS].point(Vec3::Z * z),
                Quat::from_rotation_z(turn)
                    * Quat::from_rotation_y(bank)
                    * Quat::from_rotation_x(lean),
            )
        };
        let low = spine(0.96 + 0.69 * h, 0.49);
        let high = low.then(spine(1.17 + 0.79 * h, 0.51));
        j[WAIST] = low.then(j[WAIST]);
        j[CHEST] = high.then(j[CHEST]);
    }

    /// His legs, trunk, head and free arm as rounded rods, with room for
    /// clothes and for the width of the blade.
    pub(crate) fn obstacles(&self, j: &[Rigid; JOINTS]) -> [Rod; 9] {
        let h = self.stature;
        let up = |z: f32, slope: f32| Vec3::Z * (z + slope * h);
        let rod = |joint: usize, a: Vec3, b: Vec3, radius: f32| Rod {
            ends: [j[joint].point(a), j[joint].point(b)],
            radius: radius + 0.028,
        };
        let limb_rod = |i: usize, part: usize, a: [f32; 4], b: [f32; 4], radius: f32| {
            let at = |v: [f32; 4]| Vec3::new(v[0] * side(i), v[1], v[2] + v[3] * h);
            rod(limb(i) + part, at(a), at(b), radius)
        };
        let hip = [0.087, 0.004, 0.846, 0.696];
        let knee = [0.086, -0.015, 0.482, 0.414];
        let ankle = [0.087, -0.03, 0.069, 0.];
        let shoulder = [0.204, 0.019, 1.409, 0.956];
        let elbow = [0.220, 0.016, 1.111, 0.674];
        let hand = [0.240, -0.040, 0.758, 0.478];
        let undo = self.arm_bind(1).matrix().inverse();
        let arm = |part: usize, a: [f32; 4], b: [f32; 4], radius: f32| {
            let at = |v: [f32; 4]| undo.transform_point3(Vec3::new(v[0], v[1], v[2] + v[3] * h));
            rod(limb(1) + part, at(a), at(b), radius)
        };
        [
            limb_rod(0, THIGH, hip, knee, 0.075),
            limb_rod(0, SHIN, knee, ankle, 0.056),
            limb_rod(1, THIGH, hip, knee, 0.075),
            limb_rod(1, SHIN, knee, ankle, 0.056),
            rod(PELVIS, up(0.876, 0.696), up(1.015, 0.74), 0.135),
            rod(CHEST, up(1.06, 0.76), up(1.30, 0.88), 0.135),
            rod(HEAD, up(1.55, 0.98), up(1.66, 1.), 0.10),
            arm(ARM, shoulder, elbow, 0.05),
            arm(FOREARM, elbow, hand, 0.042),
        ]
    }

    /// Compose above a complete gait with both boots where they are. The
    /// hips lead a stroke, the spine follows and the head stays on its mark.
    pub(crate) fn prepare_weapon(
        &self,
        frame: &mut Frame,
        target: Guard,
        state: &mut WeaponArm,
        dt: f32,
        closure: [f32; 5],
    ) -> ArmCommand {
        let mood = state.poise.feel(self, frame.time, target.brace, dt);
        let mut target = mood.unsettle(target);
        let ease = target.ease.clamp(0., 1.);
        // At peace head and arms belong to the walk. The sword only takes
        // some of the swing out of the arm that carries it.
        let loose = (ease > 0.).then(|| Loose::of(&frame.joints));
        if let Some(arm) = target.joints.as_mut().filter(|_| ease > 0.) {
            let [lift, bend] = self.swinging(&frame.joints);
            arm[0] += ease * LOOSE[0] * lift;
            arm[3] += ease * LOOSE[1] * bend;
        }
        let j = &mut frame.joints;
        let h = self.stature;
        let roll = Quat::from_rotation_y;
        let yaw = Quat::from_rotation_z;
        let trunk = state.sway(target, dt);
        let whole = trunk.turn.clamp(-1.05, 1.02);
        let hip = 0.40 * whole;
        // The walk turns the hips as well. Only that swings the empty arm.
        let stride = 2. * j[PELVIS].rotation.z;
        self.drive(j, trunk.hips, hip, 1. - ease);
        let turn = whole - hip;
        let lean = trunk.lean.clamp(-0.26, 0.39);
        let bank = trunk.bank.clamp(-0.27, 0.27);
        self.bend_spine(j, [turn, lean, bank]);
        // The head stays on the other man, and the empty hand clear of the
        // path of the weapon.
        self.inhale(j, (1. - ease) * mood.air);
        self.heed(frame, &mut state.poise, &mood, dt);
        let j = &mut frame.joints;
        self.free_arm(j, &mut state.poise, &mood, [whole, stride], dt);
        if let Some(loose) = loose {
            loose.keep(j, ease, ease * (1. - state.poise.notice.clamp(0., 1.)));
        }
        let brace = trunk.brace.clamp(0., 1.);
        let k = limb(0);
        let clavicle = Vec3::Z * (1.362 + 0.92 * h);
        j[k + CLAVICLE] = j[CHEST].child(
            clavicle,
            yaw(0.11 * brace)
                * roll(0.22 * (trunk.grip.z - 1.21).clamp(-0.35, 0.52) + mood.shoulder()),
        );
        let chain = self.chain(j[k + CLAVICLE], state.steel);
        let middle = Vec3::Z * (0.876 + 0.696 * h);
        let grip = target.grip + j[PELVIS].point(middle) - middle + Vec3::Z * (0.75 * h);
        let mut own = self.obstacles(j);
        let reach = chain.solve(state, Guard { grip, ..target }, &own);
        let second = self.second(j, &mut state.other, reach.hilt, 1. - ease, dt);
        if let Some(second) = second {
            // The arm that holds the handle goes along with the blade.
            for rod in &mut own[7..] {
                rod.radius -= second.share;
            }
        }
        j[k + ARM] = reach.upper;
        j[k + FOREARM] = reach.fore;
        j[k + HAND] = reach.hand;
        let lay = reach.lay.angle / Lay::MOST;
        let wrap = digits::grip(j, h, brace, closure, lay, reach.hilt);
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
            angle: state.angle.expect("solved above"),
            wrap,
            brace,
            drive: trunk.drive.clamp(0., 1.),
            closure,
            own: own.map(|rod| Rod {
                ends: rod.ends.map(|p| root.transform_point3(p)),
                ..rod
            }),
            second,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::tests::level;

    /// The hand goes round in front of him with the blade pointing outwards.
    /// Down to the low right he can follow with one turn of the arm. All the
    /// way round he has to turn it over once.
    #[test]
    fn moving_target_holds_both_links_and_bounds_the_wrist() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            for round in [false, true] {
                let mut state = WeaponArm::default();
                let mut last: Option<Mat4> = None;
                let mut turned = 0;
                for i in 0..720 {
                    let mut frame = walk.sample(0.);
                    let t = i as f32 * 0.031;
                    let angle = if round {
                        t
                    } else {
                        1.1 + 1.95 * (1. - t.cos()) * 0.5 * 1.9
                    };
                    let aim = Vec3::new(angle.cos(), -0.32, angle.sin()).normalize();
                    let target = Guard {
                        grip: Vec3::new(-0.16, -0.4, 1.18) + aim * 0.40,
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
                    // Anatomical bend, with the mesh resting 18 degrees off.
                    assert!(j[FOREARM].rotation.angle_between(j[HAND].rotation) < 1.10);
                    let off = hilt.z_axis.truncate().angle_between(aim);
                    assert!(off < 0.85, "blade {off:.2} rad off at {angle:.2}");
                    if let Some(old) = last.replace(hilt)
                        && old.z_axis.dot(hilt.z_axis) < 0.97
                    {
                        turned += 1;
                        assert!(round, "point snapped at {i}, {angle:.2}");
                    }
                }
                assert!(turned <= 5, "{turned} turns in three and a half rounds");
            }
        }
    }
}
