//! His body in the water. He wades with his arms out of it, he keeps himself up
//! in one place, and he swims as people of his time who could did: on his
//! breast with his head over the water, and with the kick of a frog. Whoever
//! gets into trouble beats down on the water with both arms.
//! docs/history/swimming.md says what was known then and what has been measured
//! on swimmers since.
//!
//! Hands and feet follow lines that are given against his shoulders and his
//! hips. All that he does is mixed on these lines, before a limb is solved, so
//! that he goes from one to the other without a jump.
use super::{
    Frame, Rigid, Walk,
    carry::{flipped, seen},
    digits, ramp,
    skeleton::*,
    stride::side,
};
use glam::{Mat3, Quat, Vec3};
use std::f32::consts::TAU;

/// What he does in the water.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Swims {
    /// Metres of water where he is, and the height of its surface.
    pub depth: f32,
    pub level: f32,
    /// How much of him the water carries. At nothing he stands or walks.
    pub afloat: f32,
    /// Where he is in the round of a stroke, and of keeping himself up.
    pub stroke: f32,
    pub treads: f32,
    /// From keeping himself up, at nothing, to swimming, at one.
    pub ahead: f32,
    /// How far he struggles, and where he is in that.
    pub struggles: f32,
    pub beats: f32,
    /// He does nothing any more.
    pub limp: f32,
    /// He turns to the left, below nothing, or to the right.
    pub leans: f32,
    /// How far his eyes are under the place where he can hold them.
    pub sunk: f32,
    /// The side that he has to the front there, in radians.
    pub yaw: f32,
}

/// One hand: its wrist seen from the shoulder, where the elbow goes, where the
/// palm looks and how much the fingers bend out of the line of the forearm. One
/// foot: its ankle seen from the hip, where the knee goes, how far the foot is
/// stretched and how far it is turned out. Places and ways go ahead, away from
/// the middle of him and up.
#[derive(Clone, Copy, Debug)]
struct Shape {
    hands: [[Vec3; 4]; 2],
    feet: [[Vec3; 3]; 2],
    /// How far pelvis, chest and head are bent forward, in radians.
    trunk: Vec3,
    /// His eyes over the water, and how far the shoulders go up with the arms.
    rise: f32,
    shrug: f32,
}

impl Shape {
    fn between(self, end: Self, t: f32) -> Self {
        let mix = |a: Vec3, b: Vec3| a.lerp(b, t);
        let hand = |i: usize, n: usize| mix(self.hands[i][n], end.hands[i][n]);
        let foot = |i: usize, n: usize| mix(self.feet[i][n], end.feet[i][n]);
        Self {
            hands: [0, 1].map(|i| [0, 1, 2, 3].map(|n| hand(i, n))),
            feet: [0, 1].map(|i| [0, 1, 2].map(|n| foot(i, n))),
            trunk: mix(self.trunk, end.trunk),
            rise: self.rise + (end.rise - self.rise) * t,
            shrug: self.shrug + (end.shrug - self.shrug) * t,
        }
    }
}

/// Points on a closed line, each with the share of the round at which it is
/// there.
type Round<const N: usize, const K: usize> = [(f32, [[f32; 3]; N]); K];

/// Where somebody is on such a line. It has no corners.
fn along<const N: usize, const K: usize>(line: &Round<N, K>, at: f32) -> [Vec3; N] {
    let at = at.rem_euclid(1.);
    let next = line.partition_point(|key| key.0 <= at);
    let key = |i: usize| {
        let i = i + K - 2;
        let (when, points) = &line[i % K];
        (when + (i / K) as f32 - 1., points)
    };
    // The point before him is the second of these.
    let four = [0, 1, 2, 3].map(|n| key(next + n));
    let [t0, t1, t2, t3] = four.map(|it| it.0);
    let u = (at - t1) / (t2 - t1);
    let v = 1. - u;
    std::array::from_fn(|n| {
        let [a, b, c, d] = four.map(|it| Vec3::from(it.1[n]));
        let slope = |a: Vec3, c: Vec3, from: f32, to: f32| (c - a) * ((t2 - t1) / (to - from));
        let [first, last] = [slope(a, c, t0, t2), slope(b, d, t1, t3)];
        v * v * (1. + 2. * u) * b + u * u * (1. + 2. * v) * c + u * v * (v * first - u * last)
    })
}

/// A stroke on the breast. It begins as he lies stretched out. The hands go
/// apart and back under the surface with the elbows low, as nobody has taught
/// him to keep them up. They come together under his chin and go ahead again.
/// While they do that he draws up his heels, turns his feet out and kicks round
/// to both sides until his legs are shut.
#[rustfmt::skip]
const HANDS: Round<4, 9> = [
    // wrist, elbow, palm, fingers
    (0.00, [[0.530, -0.06, -0.09], [0., 0.9, -0.3], [-0.1, 0.1, -1.], [0., 0.16, 0.]]),
    (0.09, [[0.51, 0.02, -0.15], [0., 1., -0.45], [-0.3, 0.5, -0.8], [0., 0.16, -0.05]]),
    (0.20, [[0.37, 0.29, -0.26], [0., 0.9, -0.12], [-0.8, 0.5, -0.4], [0., 0.05, -0.15]]),
    (0.29, [[0.20, 0.30, -0.34], [-0.1, 0.95, -0.10], [-1., 0., -0.1], [0., -0.1, -0.2]]),
    (0.37, [[0.15, 0.13, -0.36], [-0.4, 0.9, -0.05], [-0.6, -0.8, 0.1], [0.1, 0., -0.05]]),
    (0.45, [[0.21, -0.03, -0.27], [-0.5, 0.8, -0.5], [0., -0.7, -0.6], [0.2, 0.28, 0.]]),
    (0.55, [[0.36, -0.06, -0.17], [-0.2, 0.8, -0.8], [0., -0.4, -0.9], [0.1, 0.30, 0.]]),
    (0.65, [[0.48, -0.07, -0.11], [0., 0.8, -0.6], [-0.1, -0.1, -1.], [0., 0.24, 0.]]),
    (0.82, [[0.535, -0.07, -0.09], [0., 0.8, -0.5], [-0.1, 0., -1.], [0., 0.18, 0.]]),
];
#[rustfmt::skip]
const FEET: Round<3, 9> = [
    // ankle, knee, how far the foot is stretched and turned out
    (0.00, [[-0.83, -0.02, -0.13], [0., 0.15, -1.], [0.75, 0.05, 0.]]),
    (0.20, [[-0.80, 0.00, -0.18], [0., 0.2, -1.], [0.65, 0.05, 0.]]),
    (0.32, [[-0.68, 0.04, -0.22], [0.1, 0.4, -1.], [0.45, 0.10, 0.]]),
    (0.43, [[-0.47, 0.10, -0.14], [0.2, 0.7, -1.], [0.10, 0.25, 0.]]),
    (0.51, [[-0.38, 0.17, -0.08], [0.2, 0.9, -0.9], [-0.25, 0.60, 0.]]),
    (0.57, [[-0.45, 0.29, -0.11], [0.2, 0.9, -0.9], [-0.28, 0.75, 0.]]),
    (0.63, [[-0.62, 0.30, -0.18], [0.1, 0.7, -1.], [-0.05, 0.55, 0.]]),
    (0.70, [[-0.80, 0.11, -0.17], [0., 0.3, -1.], [0.40, 0.20, 0.]]),
    (0.78, [[-0.83, 0.00, -0.13], [0., 0.15, -1.], [0.70, 0.05, 0.]]),
];
/// Pelvis, chest and head bent forward. Then his eyes over the water, and how
/// far his shoulders go along with the arms. He hollows his back and looks a
/// little down at the water ahead, so that his neck does not have to bend back
/// as far as it goes.
#[rustfmt::skip]
const TRUNK: Round<2, 7> = [
    (0.00, [[1.30, 1.04, 0.20], [0.115, 1., 0.]]),
    (0.15, [[1.28, 1.02, 0.17], [0.115, 0.8, 0.]]),
    (0.30, [[1.18, 0.91, 0.08], [0.145, 0.4, 0.]]),
    (0.40, [[1.10, 0.85, 0.05], [0.165, 0.35, 0.]]),
    (0.52, [[1.14, 0.93, 0.10], [0.145, 0.7, 0.]]),
    (0.64, [[1.22, 1.01, 0.16], [0.112, 1., 0.]]),
    (0.80, [[1.29, 1.05, 0.21], [0.105, 1., 0.]]),
];

/// From his eyes down to his hips while he keeps himself up.
const UPRIGHT: Vec3 = Vec3::new(0.12, 0.26, -0.04);
/// So far in the water he begins to hold his hands up, and has them up.
const LIFTS: [f32; 2] = [0.72, 1.02];
/// His feet keep so far off the bed while they go from under him to behind him
/// and back. They would drag along it otherwise.
const CLEARS: f32 = 0.13;

impl Swims {
    fn strokes(&self) -> Shape {
        let hand = |late: f32| along(&HANDS, self.stroke - late);
        let foot = |late: f32| along(&FEET, self.stroke - late);
        let [trunk, more] = along(&TRUNK, self.stroke);
        Shape {
            // Nobody who has taught himself moves both sides quite alike.
            hands: [hand(0.), hand(0.012)],
            feet: [foot(0.015), foot(0.)],
            trunk,
            rise: more.x,
            shrug: more.y,
        }
    }

    /// His hands go out and in on the water before him, and his feet round
    /// under him, one after the other.
    fn stays(&self) -> Shape {
        let hand = |i: usize| {
            let (sin, cos) = (TAU * (self.treads + 0.06 * i as f32)).sin_cos();
            [
                Vec3::new(
                    0.25 + 0.03 * sin,
                    0.23 - 0.15 * cos,
                    -0.23 + 0.03 * (2. * sin).sin(),
                ),
                Vec3::new(-0.6, 0.9, -0.3),
                // The palm leads a little on either way, which holds him up.
                Vec3::new(-0.1, 0.45 * sin, -1.),
                Vec3::ZERO,
            ]
        };
        let foot = |i: usize| {
            let (sin, cos) = (TAU * (0.5 * self.treads + 0.5 * i as f32)).sin_cos();
            [
                Vec3::new(0.02 - 0.17 * cos, 0.10 + 0.05 * sin, -0.62 + 0.11 * sin),
                Vec3::new(1., 0.35, 0.2),
                Vec3::new(0.35 + 0.25 * cos, 0.15, 0.),
            ]
        };
        Shape {
            hands: [0, 1].map(hand),
            feet: [0, 1].map(foot),
            trunk: UPRIGHT,
            rise: 0.130 + 0.012 * (TAU * self.treads).sin(),
            shrug: 0.15,
        }
    }

    /// He beats the water down at his sides, his head back and his mouth
    /// hardly over it.
    fn drowns(&self) -> Shape {
        let hand = |i: usize| {
            let (sin, cos) = (TAU * (self.beats + 0.42 * i as f32)).sin_cos();
            [
                Vec3::new(0.16 + 0.07 * cos, 0.37 + 0.05 * sin, 0.02 + 0.24 * cos),
                Vec3::new(-0.7, 0.7, -0.5),
                Vec3::new(-0.1, 0.1, -1.),
                Vec3::new(0., 0., -0.15 * sin),
            ]
        };
        let foot = |i: usize| {
            let (sin, cos) = (TAU * (0.5 * self.beats + 0.5 * i as f32)).sin_cos();
            [
                Vec3::new(0.04 - 0.19 * cos, 0.05, -0.66 + 0.12 * sin),
                Vec3::new(1., 0.2, 0.2),
                Vec3::new(0.40 + 0.25 * cos, 0.08, 0.),
            ]
        };
        Shape {
            hands: [0, 1].map(hand),
            feet: [0, 1].map(foot),
            trunk: Vec3::new(0.02, 0.08 + 0.05 * (TAU * self.beats).sin(), -0.42),
            rise: 0.05 + 0.035 * (TAU * self.beats).cos(),
            shrug: 0.55,
        }
    }

    /// His limbs float up from him.
    fn hangs(&self) -> Shape {
        let drift = 0.05 * (0.4 * TAU * self.beats).sin();
        let side = |x: f32| {
            [
                Vec3::new(0.30, 0.27 + drift, -0.02 + x),
                Vec3::new(-0.3, 1., 0.3),
                Vec3::new(-0.3, 0., -1.),
                Vec3::new(0., 0., -0.3),
            ]
        };
        let foot = |x: f32| {
            [
                Vec3::new(-0.22 + x, 0.09, -0.69),
                Vec3::new(1., 0.3, 0.),
                Vec3::new(0.65, 0.12, 0.),
            ]
        };
        Shape {
            hands: [side(0.03), side(-0.02)],
            feet: [foot(0.04), foot(-0.05)],
            trunk: Vec3::new(0.28, 0.52, 0.85),
            rise: 0.02,
            shrug: 0.4,
        }
    }

    /// How far his eyes go up and down with each stroke, from the place where
    /// the water would hold them at rest.
    pub(crate) fn rises(&self) -> f32 {
        self.afloat * (self.shape().rise - 0.10)
    }

    /// Round parts of somebody who looks out of his own eyes and has no body to
    /// see, in the order of `Walk::parts`. Over the ground he goes by paces:
    /// where he is in them, and how much of a stride he makes.
    pub(crate) fn outline(
        &self,
        eye: Vec3,
        look: Vec3,
        [paces, goes]: [f32; 2],
    ) -> Vec<(Vec3, f32)> {
        let shape = self.shape();
        let [hips, chest, _] = shape.trunk.to_array();
        let up = |lean: f32| Vec3::new(lean.sin(), 0., lean.cos());
        let neck = Vec3::new(-0.09, 0., -0.12);
        let shoulders = neck - 0.10 * up(chest);
        let pelvis = neck - 0.30 * up(chest) - 0.28 * up(hips);
        // Each is given as it swims and as it walks: ahead, away from the
        // middle and up from his eyes.
        let deep = (self.depth - 0.75).clamp(0., 0.35);
        let trunk = [
            (shoulders - 0.08 * up(chest), Vec3::new(-0.04, 0., -0.32)),
            (pelvis, Vec3::new(-0.04, 0., -0.68)),
            (Vec3::new(-0.08, 0., 0.03), Vec3::new(-0.08, 0., 0.03)),
        ];
        let sides = (0..2).flat_map(|i| {
            let shoulder = shoulders + 0.18 * Vec3::Y;
            let hip = pelvis + 0.09 * Vec3::Y;
            let ([wrist, elbow, ..], [ankle, knee, _]) = (shape.hands[i], shape.feet[i]);
            let bent = 0.5 * wrist + 0.10 * elbow;
            let (sin, cos) = (TAU * (0.5 * paces + 0.5 * i as f32)).sin_cos();
            let foot = Vec3::new(0.30 * sin, 0., 0.09 * cos.max(0.)) * goes;
            let sole = Vec3::new(0.05, 0.10, -1.54) + foot;
            let thigh = Vec3::new(-0.02, 0.09, -0.92) + 0.3 * foot;
            let shin = Vec3::new(0.02, 0.10, -1.24) + 0.65 * foot;
            let arm = Vec3::new(0.05 - 0.12 * sin * goes, 0.24, -0.78 + deep);
            let held = Vec3::new(-0.05, 0.24, -0.40);
            [
                (shoulder + 1.1 * wrist, arm),
                (shoulder + 0.5 * (wrist + bent), 0.6 * arm + 0.4 * held),
                (shoulder + bent, 0.2 * arm + 0.8 * held),
                (shoulder + 0.5 * bent, held + 0.1 * Vec3::Z),
                (hip + 0.25 * ankle + 0.06 * knee, thigh),
                (hip + 0.65 * ankle + 0.06 * knee, shin),
                (hip + ankle, sole),
            ]
        });
        let turned = |yaw: f32| {
            let ahead = Vec3::new(yaw.sin(), -yaw.cos(), 0.);
            [ahead, ahead.cross(Vec3::Z)]
        };
        let [swims, walks] = [self.yaw, look.x.atan2(-look.y)].map(turned);
        let all = trunk.into_iter().chain(sides).zip(PARTS).enumerate();
        all.map(|(n, ((afloat, stands), r))| {
            // The right side comes first.
            let aside = if n < 10 { 1. } else { -1. };
            let place = |v: Vec3, [ahead, right]: [Vec3; 2]| {
                ahead * v.x + right * (aside * v.y) + Vec3::Z * v.z
            };
            let at = place(stands, walks).lerp(place(afloat, swims), self.afloat);
            (eye + at, r)
        })
        .collect()
    }

    fn shape(&self) -> Shape {
        let swims = self.stays().between(self.strokes(), self.ahead);
        let fights = swims.between(self.drowns(), self.struggles);
        fights.between(self.hangs(), self.limp)
    }
}

/// From ahead, away from the middle and up to the axes of the man, who faces
/// -Y and has his left at +X.
fn own(i: usize, v: Vec3) -> Vec3 {
    Vec3::new(side(i) * v.y, -v.x, v.z)
}

/// The turn of a bone from here to there whose hinge points this way. X is the
/// hinge of the fitted knee.
fn hinged(bone: Vec3, way: Vec3, hinge: Vec3) -> Quat {
    let frame = |along: Vec3, hinge: Vec3| {
        let along = along.normalize();
        let hinge = hinge.reject_from_normalized(along).normalize();
        Mat3::from_cols(hinge, along, hinge.cross(along))
    };
    Quat::from_mat3(&(frame(way, hinge) * frame(bone, Vec3::X).transpose())).normalize()
}

/// The longest that an arm or a leg gets, as a share of its bones. From the
/// second share on it gets there ever more slowly.
const REACH: [f32; 2] = [0.992, 0.93];

/// As far that way as a limb of this length goes.
fn within(way: Vec3, long: f32) -> Vec3 {
    let [most, soft] = REACH;
    let far = way.length() / long;
    let more = most - soft;
    if far <= soft {
        return way;
    }
    way * ((soft + more * (1. - ((soft - far) / more).exp())) / far)
}

impl Walk {
    /// Upper arm, forearm and hand on this collar bone.
    fn paddles(&self, i: usize, collar: Rigid, [to, elbow, palm, bend]: [Vec3; 4]) -> [Rigid; 3] {
        let see = |v: Vec3| {
            let v = own(i, v);
            if i == 1 { flipped(v) } else { v }
        };
        let collar = seen(i, collar);
        let from = collar.point(self.shoulder(0));
        let [shoulder, joint, wrist] = self.right_arm();
        let long = joint.distance(shoulder) + wrist.distance(joint);
        let at = from + within(see(to), long);
        let pole = see(elbow);
        let [upper, _] = self.folded(collar, wrist, at, pole);
        // The hand stays nearly in line with the forearm, whatever that does.
        let fore = (at - upper.point(joint)).normalize();
        let fingers = (fore + see(bend)).normalize();
        self.arm_at(collar, self.hand_with(at, fingers, see(palm)), pole)
            .map(|bone| seen(i, bone))
    }

    /// Thigh, shin and foot on this pelvis.
    fn kicks(&self, i: usize, pelvis: Rigid, [to, knee, foot]: [Vec3; 3]) -> [Rigid; 3] {
        let leg = Leg::new(side(i), self.stature);
        let hip = pelvis.point(leg.hip);
        let way = within(own(i, to), leg.a + leg.b);
        let (long, ahead) = (way.length(), own(i, knee));
        let axis = way / long;
        let along = (long * long + leg.a * leg.a - leg.b * leg.b) / (2. * long);
        let lateral = (leg.a * leg.a - along * along).max(0.).sqrt();
        let out = ahead.reject_from_normalized(axis).normalize();
        let joints = [hip, hip + along * axis + lateral * out, hip + way];
        let rests = [leg.hip, leg.knee, leg.ankle];
        let bone = |n: usize| {
            let turn = hinged(
                rests[n + 1] - rests[n],
                joints[n + 1] - joints[n],
                out.cross(axis),
            );
            Rigid {
                rotation: turn,
                offset: joints[n] - turn * rests[n],
            }
        };
        let [thigh, shin] = [bone(0), bone(1)];
        let turn = Quat::from_rotation_z(side(i) * foot.y) * Quat::from_rotation_x(foot.x);
        [thigh, shin, shin.child(leg.ankle, turn)]
    }

    /// He walks with his hands on the water, or over it, as they swing.
    fn wades(&self, j: &mut [Rigid; JOINTS], how: &Swims, over: f32) {
        let share = ramp(LIFTS[0], LIFTS[1], how.depth) * (1. - how.afloat);
        if share <= 0. {
            return;
        }
        let undo = |i: usize| self.arm_bind(i).undo();
        for i in 0..2 {
            let k = limb(i);
            let collar = j[k + CLAVICLE];
            let shoulder = collar.point(self.shoulder(i));
            let swings = shoulder.y - j[k + HAND].then(undo(i)).point(self.wrist_of(i)).y;
            let up = (over - shoulder.z + 0.035).clamp(-0.40, 0.02);
            // The lower the water is, the less room there is before him.
            let low = ramp(-0.22, -0.40, up);
            let to = Vec3::new(
                0.21 - 0.05 * low + 0.45 * swings,
                0.18 - 0.03 * low + 0.12 * swings.abs(),
                up + 0.05 * swings,
            );
            let hand = [
                to,
                Vec3::new(-0.5, 0.8, -0.75),
                Vec3::new(0., -0.25, -1.),
                Vec3::new(0., 0., 0.05),
            ];
            self.reaches(j, i, hand, 0.5, share);
        }
    }

    fn wrist_of(&self, i: usize) -> Vec3 {
        let wrist = self.right_arm()[2];
        if i == 1 { flipped(wrist) } else { wrist }
    }

    /// An arm on the collar bone that it has goes so far to there.
    fn reaches(&self, j: &mut [Rigid; JOINTS], i: usize, hand: [Vec3; 4], curl: f32, share: f32) {
        let k = limb(i);
        let digits = finger(i, 0)..finger(i, 0) + 15;
        let moved = (k + ARM..=k + HAND).chain(digits.clone());
        let before = *j;
        let bones = self.paddles(i, j[k + CLAVICLE], hand);
        j[k + ARM..=k + HAND].copy_from_slice(&bones);
        digits::close(j, i, self.stature, [curl; 5]);
        let bind = self.arm_bind(i);
        for n in moved.clone() {
            j[n] = j[n].then(bind);
        }
        let goal = *j;
        for n in moved {
            let by = carrier(n).expect("an arm hangs on something");
            let [from, to] = [&before, &goal].map(|all| all[by].undo().then(all[n]));
            j[n] = j[by].then(from.between(to, share));
        }
    }

    /// The pose that he has in the water, out of the one with which he would
    /// walk over its bed.
    pub(crate) fn swim(&self, frame: &mut Frame, how: &Swims) {
        let h = self.stature;
        let over = how.level - frame.root.z;
        frame.bath = Some(over);
        if how.afloat <= 0. {
            self.wades(&mut frame.joints, how, over);
            return;
        }
        let faced = frame.facing.unwrap_or(Quat::IDENTITY);
        let facing = faced.slerp(Quat::from_rotation_z(how.yaw), ramp(0., 0.6, how.afloat));
        frame.facing = Some(facing);
        self.wades(&mut frame.joints, how, over);

        let shape = how.shape();
        let j = &mut frame.joints;
        let stood: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));
        let pitch = Quat::from_rotation_x;
        let [hips, chest, head] = shape.trunk.to_array();
        let roll = Quat::from_rotation_y(0.16 * how.leans * how.ahead);
        let mut s = [Rigid::ID; JOINTS];
        s[PELVIS] = Rigid::about(Vec3::ZERO, roll * pitch(hips));
        s[WAIST] = s[PELVIS].child(Vec3::Z * (0.965 + 0.69 * h), pitch(0.45 * (chest - hips)));
        s[CHEST] = s[WAIST].child(Vec3::Z * (1.175 + 0.79 * h), pitch(0.55 * (chest - hips)));
        // His head stays level when he leans over.
        let level = roll.conjugate();
        let half = level.slerp(Quat::IDENTITY, 0.5);
        s[NECK] = s[CHEST].child(
            Vec3::Z * (1.443 + 0.956 * h),
            half * pitch(0.5 * (head - chest)),
        );
        s[HEAD] = s[NECK].child(Vec3::Z * (1.524 + h), half * pitch(0.5 * (head - chest)));

        // His eyes are over the place where he would stand, and ahead of it as
        // far as he lies down.
        let eyes = s[HEAD].point(self.bridge());
        let ahead = 0.30 * chest.max(0.).sin();
        let goal = Vec3::new(0., -0.095 - ahead, over + shape.rise - how.sunk);
        s[PELVIS].offset += goal - eyes;
        for n in [WAIST, CHEST, NECK, HEAD] {
            s[n].offset += goal - eyes;
        }
        for n in EYE..JOINTS {
            let by = carrier(n).expect("a face is on a head");
            s[n] = s[by].then(stood[n]);
        }
        for i in 0..2 {
            let k = limb(i);
            let lifts = Quat::from_rotation_y(-side(i) * 0.30 * shape.shrug);
            s[k + CLAVICLE] = s[CHEST].child(Vec3::Z * (1.362 + 0.92 * h), lifts);
            self.reaches(&mut s, i, shape.hands[i], 0.35, 1.);
            let leg = self.kicks(i, s[PELVIS], shape.feet[i]);
            s[k + THIGH..=k + FOOT].copy_from_slice(&leg);
            s[k + TOE] = s[k + FOOT].then(stood[k + TOE]);
        }

        let share = how.afloat;
        j[PELVIS] = j[PELVIS].between(s[PELVIS], share);
        for n in 1..JOINTS {
            let by = carrier(n).expect("everything hangs on the pelvis");
            let own = s[by].undo().then(s[n]);
            j[n] = j[by].then(stood[n].between(own, share));
        }
        let clear = CLEARS * ramp(0., 0.18, share) * (1. - ramp(0.5, 0.85, share));
        if clear > 0. {
            for i in 0..2 {
                self.lifts(j, i, over - how.depth + clear);
            }
        }
    }

    /// This foot is nowhere lower than it would be if it stood at such a height.
    fn lifts(&self, j: &mut [Rigid; JOINTS], i: usize, height: f32) {
        let k = limb(i);
        let leg = Leg::new(side(i), self.stature);
        let [thigh, shin, foot, toe] = [THIGH, SHIN, FOOT, TOE].map(|n| j[k + n]);
        let [hip, knee, ankle] = [
            thigh.point(leg.hip),
            shin.point(leg.knee),
            shin.point(leg.ankle),
        ];
        // The toes hang below the ankle while the foot is stretched.
        let at = |y: f32, z: f32| Vec3::new(leg.ankle.x, y, self.sole_z + z);
        let points = [
            (foot, leg.ankle),
            (foot, at(-0.135, 0.036)),
            (toe, at(-0.2, 0.03)),
        ];
        let up = points.map(|(bone, p)| height + p.z - bone.point(p).z);
        let up = up.into_iter().fold(0., f32::max);
        if up <= 0. {
            return;
        }
        let way = ankle + up * Vec3::Z - hip;
        let long = way.length().min(0.999 * (leg.a + leg.b));
        let axis = way.normalize();
        let along = (long * long + leg.a * leg.a - leg.b * leg.b) / (2. * long);
        let lateral = (leg.a * leg.a - along * along).max(0.).sqrt();
        // The knee stays on its side, which is ahead if the leg is straight.
        let out = (knee - hip - 0.01 * Vec3::Y).reject_from_normalized(axis);
        let [bent, to] = [
            hip + along * axis + lateral * out.normalize(),
            hip + long * axis,
        ];
        let turned = |bone: Rigid, rest: Vec3, [from, end]: [Vec3; 2], [a, b]: [Vec3; 2]| {
            let arc = Quat::from_rotation_arc((end - from).normalize(), (b - a).normalize());
            let rotation = (arc * bone.rotation).normalize();
            Rigid {
                rotation,
                offset: a - rotation * rest,
            }
        };
        j[k + THIGH] = turned(thigh, leg.hip, [hip, knee], [hip, bent]);
        j[k + SHIN] = turned(shin, leg.knee, [knee, ankle], [bent, to]);
        j[k + FOOT].offset += to - ankle;
        j[k + TOE] = j[k + FOOT].then(foot.undo().then(toe));
    }
}

/// How large the parts of him are that push water aside.
const PARTS: [f32; 17] = [
    0.15, 0.14, 0.095, 0.045, 0.045, 0.055, 0.05, 0.075, 0.055, 0.05, 0.045, 0.045, 0.055, 0.05,
    0.075, 0.055, 0.05,
];

impl Walk {
    /// How far his neck and his wrists bend, in radians.
    #[cfg(test)]
    pub(crate) fn bends(&self, frame: &Frame) -> [f32; 3] {
        let between = |a: usize, b: usize| {
            let [a, b] = [a, b].map(|n| frame.joints[n].rotation);
            a.angle_between(b)
        };
        let wrist = |i: usize| between(limb(i) + FOREARM, limb(i) + HAND);
        [between(CHEST, HEAD), wrist(0), wrist(1)]
    }

    /// Round parts of him in the world, his chest first: what pushes the water
    /// aside.
    pub(crate) fn parts(&self, frame: &Frame) -> Vec<(Vec3, f32)> {
        let h = self.stature;
        let trunk = [
            (CHEST, Vec3::Z * (1.28 + 0.88 * h)),
            (PELVIS, Vec3::Z * (0.95 + 0.69 * h)),
            (HEAD, Vec3::Z * (1.60 + h)),
        ];
        let sides = (0..2).flat_map(|i| {
            let k = limb(i);
            let leg = Leg::new(side(i), h);
            let [_, elbow, wrist] = self.right_arm();
            let [elbow, wrist] = [elbow, wrist].map(|v| if i == 1 { flipped(v) } else { v });
            let ahead = (wrist - elbow).normalize();
            [
                (k + HAND, wrist + 0.09 * ahead),
                (k + FOREARM, 0.5 * (elbow + wrist)),
                (k + ARM, elbow),
                (k + ARM, 0.5 * (self.shoulder(i) + elbow)),
                (k + THIGH, 0.5 * (leg.hip + leg.knee)),
                (k + SHIN, 0.7 * leg.knee + 0.3 * leg.ankle),
                (k + FOOT, leg.ankle - 0.07 * Vec3::Y),
            ]
        });
        let all = trunk.into_iter().chain(sides).zip(PARTS);
        all.map(|((joint, at), r)| (frame.joint(joint).point(at), r))
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::tests::level;

    const LEVEL: f32 = 2.1;

    fn how() -> Swims {
        Swims {
            depth: LEVEL,
            level: LEVEL,
            afloat: 1.,
            ahead: 1.,
            ..Default::default()
        }
    }

    fn posed(how: Swims) -> Frame {
        let walk = level(0.);
        let mut frame = walk.sample(0.);
        frame.facing = Some(Quat::IDENTITY);
        walk.swim(&mut frame, &how);
        frame
    }

    /// Every joint in the world, from its own pivot.
    fn pivots(frame: &Frame) -> Vec<Vec3> {
        let walk = level(0.);
        let mut all = vec![frame.joint(HEAD).point(walk.bridge())];
        for i in 0..2 {
            let leg = Leg::new(side(i), 0.);
            let k = limb(i);
            all.push(frame.joint(k + THIGH).point(leg.hip));
            all.push(frame.joint(k + SHIN).point(leg.knee));
            all.push(frame.joint(k + FOOT).point(leg.ankle));
            all.push(frame.joint(k + ARM).point(walk.shoulder(i)));
            all.push(frame.joint(k + HAND).point(walk.wrist_of(i)));
        }
        all
    }

    #[test]
    fn a_round_of_the_stroke_has_no_jump_and_no_corner() {
        let steps = 240;
        let at = |i: usize| {
            pivots(&posed(Swims {
                stroke: i as f32 / steps as f32,
                ..how()
            }))
        };
        let all: Vec<_> = (0..steps + 2).map(at).collect();
        for three in all.windows(3) {
            for ((a, b), c) in three[0].iter().zip(&three[1]).zip(&three[2]) {
                assert!(a.distance(*b) < 0.028, "{a} {b}");
                assert!((*a - 2. * *b + *c).length() < 0.005, "{a} {b} {c}");
            }
        }
    }

    #[test]
    fn his_head_stays_over_the_water_and_the_rest_of_him_in_it() {
        for i in 0..48 {
            for ahead in [0., 0.5, 1.] {
                let t = i as f32 / 48.;
                let how = Swims {
                    ahead,
                    stroke: t,
                    treads: t,
                    ..how()
                };
                let frame = posed(how);
                let all = pivots(&frame);
                assert!((0.05..0.18).contains(&(all[0].z - LEVEL)), "{}", all[0]);
                for joint in &all[1..] {
                    assert!(joint.z < LEVEL + 0.04, "{ahead} {t} {joint}");
                }
            }
        }
    }

    #[test]
    fn no_joint_is_bent_further_than_it_goes() {
        let walk = level(0.);
        for i in 0..96 {
            let t = i as f32 / 96.;
            for (ahead, struggles) in [(1., 0.), (0., 0.), (0., 1.), (0.5, 0.5)] {
                let frame = posed(Swims {
                    ahead,
                    struggles,
                    stroke: t,
                    treads: t,
                    beats: t,
                    ..how()
                });
                let bend = |a: usize, b: usize| {
                    let turn = frame.joints[a].rotation.conjugate() * frame.joints[b].rotation;
                    2. * turn.w.abs().min(1.).acos()
                };
                for i in 0..2 {
                    let k = limb(i);
                    let [shoulder, elbow, wrist] = [
                        frame.joint(k + ARM).point(walk.shoulder(i)),
                        frame.joint(k + HAND).point(walk.wrist_of(i)),
                        Vec3::ZERO,
                    ];
                    let _ = wrist;
                    assert!(shoulder.distance(elbow) > 0.12);
                    // The hand goes along with the forearm.
                    let turn = bend(k + FOREARM, k + HAND);
                    assert!(turn < 0.95, "{ahead} {struggles} {t} wrist {turn}");
                    assert!(bend(k + SHIN, k + FOOT) < 1., "{t}");
                }
                assert!(bend(CHEST, HEAD) < 1.05 && bend(PELVIS, CHEST) < 0.4);
            }
        }
    }

    #[test]
    fn he_goes_from_wading_to_swimming_without_a_jump() {
        let mut last: Option<Vec<Vec3>> = None;
        for i in 0..=120 {
            let how = Swims {
                depth: 1.28,
                level: 1.28,
                afloat: ramp(0., 1., i as f32 / 120.),
                ahead: ramp(0.2, 1., i as f32 / 120.),
                stroke: 0.6 * i as f32 / 120.,
                ..Default::default()
            };
            let now = pivots(&posed(how));
            if let Some(last) = &last {
                for (a, b) in last.iter().zip(&now) {
                    assert!(a.distance(*b) < 0.035, "{i} {a} {b}");
                }
            }
            last = Some(now);
        }
    }

    #[test]
    fn whoever_wades_holds_his_hands_out_of_the_water() {
        for depth in [1.05, 1.15, 1.25] {
            let how = Swims {
                depth,
                level: depth,
                ..Default::default()
            };
            let all = pivots(&posed(how));
            for wrist in [all[5], all[10]] {
                assert!(wrist.z > depth - 0.02 && wrist.z < depth + 0.2, "{wrist}");
            }
        }
    }
}
