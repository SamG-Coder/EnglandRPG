//! Hands that do something, for any fitted man who stands or walks. Whatever
//! they hold says where they go. The trunk bends as the work asks for it, and
//! further where an arm would be too short. Both feet stay.
use super::{
    Frame, Rigid, Walk,
    carry::{flipped, mirrored},
    digits::{self, ACROSS, PALM},
    skeleton::*,
    stride::side,
};
use glam::{Mat3, Quat, Vec2, Vec3};
use std::f32::consts::{PI, TAU};

/// How a hand lies on something. The gate needs only one of them, the others
/// are for the movements of work.
#[allow(dead_code)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Grip {
    /// Round a shaft, in a fist.
    Shaft,
    /// On the upper edge of a rail, with the fingers down its far side. Where
    /// the hand is tilted forwards by so much they are bent less.
    Rail(f32),
    /// Open, with nothing in it.
    Open,
    /// Straight, with the palm on the other one.
    Flat,
}

/// What one hand does. Places and directions are those of the world.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Hand {
    /// The middle of what it holds, the way from the little finger to the
    /// thumb there, and the way that the palm looks.
    pub at: Vec3,
    pub along: Vec3,
    pub palm: Vec3,
    /// Where the elbow would like to be, as the right shoulder sees it and the
    /// left one in the mirror.
    pub elbow: Vec3,
    pub grip: Grip,
    /// How far the hand has gone there, up to one.
    pub share: f32,
}

/// How the trunk helps: how far he stoops, and how far at the most where an arm
/// is too short, how far he turns to his left in radians, and where his hips
/// go, to his left and behind him, in metres.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Trunk {
    pub deep: f32,
    pub most: f32,
    pub turn: f32,
    pub shift: Vec2,
}

/// The fingers over the far edge of a rail 85 mm thick, an open hand, and a
/// straight one, in the terms of `digits::all`. Those on the rail were fitted
/// to the skin of two men, so that every finger touches the wood and none
/// sinks in.
const RAIL: [[f32; 6]; 5] = [
    [0.354, 0.397, 0.177, 0., 0., 0.],
    [0.441, 0.397, 0.327, 0., 0., 0.],
    [0.319, 0.535, 0.243, 0., 0., 0.],
    [0.184, 0.217, 0.470, 0., 0., 0.],
    [-0.418, -0.580, 0.088, -0.143, -0.026, 0.],
];
const OPEN: [[f32; 6]; 5] = [
    [0.10, 0.15, 0.08, 0., 0., 0.],
    [0.05, 0.10, 0.06, 0., 0., 0.],
    [0.02, 0.08, 0.05, 0., 0., 0.],
    [-0.03, 0.06, 0.05, 0., 0., 0.],
    [-0.15, -0.05, 0.05, 0., 0., 0.],
];
const FLAT: [[f32; 6]; 5] = [
    [-0.12, -0.10, -0.05, 0., 0., 0.],
    [-0.10, -0.12, -0.05, 0., 0., 0.],
    [-0.10, -0.12, -0.05, 0., 0., 0.],
    [-0.12, -0.10, -0.05, 0., 0., 0.],
    [-0.20, -0.15, -0.05, 0.15, 0., 0.],
];
/// The fingers close from this share of the way on.
const CLOSES: f32 = 0.4;

/// Where the hips go in a stoop: at first only back, and then down with bent
/// knees.
fn hips(deep: f32) -> Vec3 {
    Vec3::new(0., 0.14 * deep, -(0.04 + 0.18 * deep) * deep)
}
/// How far hips, waist and chest bend in it.
const BENDS: [f32; 3] = [0.55, 0.30, 0.35];
/// The shares of a turn that they take.
const TURNS: [f32; 3] = [0.2, 0.4, 0.4];
/// Neck and head rise again by these shares of the bend, up to so much.
const UPRIGHT: [[f32; 2]; 2] = [[0.5, 0.4], [0.4, 0.3]];
/// The deepest stoop that he has.
pub(crate) const DEEPEST: f32 = 1.35;
/// How much of its length an arm is easy with.
const EASY: f32 = 0.955;

/// From nothing at `a` to all of it at `b`, without a jerk at either end.
pub(crate) fn part(a: f32, b: f32, t: f32) -> f32 {
    let t = ((t - a) / (b - a)).clamp(0., 1.);
    t * t * t * (10. - 15. * t + 6. * t * t)
}

/// The rotation that turns Z to the first way and Y as near as it can to the
/// second.
pub(crate) fn facing(z: Vec3, y: Vec3) -> Quat {
    let z = z.normalize();
    let y = y.reject_from_normalized(z).normalize();
    Quat::from_mat3(&Mat3::from_cols(y.cross(z), y, z))
}

/// The middle of the right palm as it was fitted.
fn middle(h: f32) -> Vec3 {
    Vec3::new(-0.2321, -0.0372, 0.7426 + 0.478 * h)
}

impl Grip {
    /// Where the thing is in the right hand: Z from the little finger to the
    /// thumb, and Y out of the palm.
    fn seat(self, h: f32) -> Rigid {
        match self {
            Self::Shaft => digits::shaft(h),
            _ => Rigid {
                rotation: facing(ACROSS, PALM),
                offset: middle(h),
            },
        }
    }

    fn digits(self, hand: Rigid, h: f32) -> [Rigid; 15] {
        let table = match self {
            Self::Shaft => return digits::round(hand, h),
            Self::Rail(tilt) => {
                let mut table = RAIL;
                for [first, ..] in &mut table[..4] {
                    *first -= 0.5 * tilt;
                }
                table
            }
            Self::Open => OPEN,
            Self::Flat => FLAT,
        };
        digits::all(table, hand, h)
    }
}

impl Walk {
    /// Puts his hands, the right one first, to what they hold. Returns how far
    /// each of them is from it, in metres.
    pub(crate) fn work(
        &self,
        frame: &mut Frame,
        trunk: Trunk,
        hands: [Option<Hand>; 2],
    ) -> [f32; 2] {
        let h = self.stature;
        let share = hands
            .iter()
            .flatten()
            .fold(0f32, |most, it| most.max(it.share));
        if share <= 0. {
            return [0.; 2];
        }
        let world = Rigid {
            rotation: frame.facing.unwrap_or(Quat::IDENTITY),
            offset: frame.root,
        };
        let j = &mut frame.joints;
        let mut own: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));
        // The left hand is a right one in the mirror.
        let see = |i: usize, r: Rigid| if i == 1 { mirrored(r) } else { r };
        let goals = std::array::from_fn::<_, 2, _>(|i| {
            hands[i].map(|it| {
                let home = world.rotation.conjugate();
                let [at, along, palm] = [it.at - world.offset, it.along, it.palm].map(|v| {
                    let v = home * v;
                    if i == 1 { flipped(v) } else { v }
                });
                let seat = it.grip.seat(h);
                let rotation = facing(along, palm) * seat.rotation.conjugate();
                let offset = at - rotation * seat.offset;
                (it, Rigid { rotation, offset })
            })
        });

        // He stoops until both wrists can get there.
        let start = [j[PELVIS], own[WAIST], own[CHEST]];
        let [shoulder, elbow, wrist] = self.right_arm();
        let length = EASY * (shoulder.distance(elbow) + elbow.distance(wrist));
        let far = |deep: f32| {
            let chest = self.bend_down(start, Trunk { deep, ..trunk })[2];
            let far = goals.iter().enumerate().filter_map(|(i, goal)| {
                let collar = see(i, chest.then(own[limb(i) + CLAVICLE]));
                let (_, hand) = goal.as_ref()?;
                Some(collar.point(shoulder).distance(hand.point(wrist)))
            });
            far.fold(0., f32::max)
        };
        let (mut low, mut high) = (trunk.deep, trunk.deep);
        if trunk.most > low && far(low) > length {
            high = trunk.most;
            for _ in 0..14 {
                let half = 0.5 * (low + high);
                if far(half) > length {
                    low = half;
                } else {
                    high = half;
                }
            }
        }
        let deep = high * share;
        if deep > 0. || trunk.turn != 0. || trunk.shift != Vec2::ZERO {
            let trunk = Trunk {
                deep,
                turn: trunk.turn * share,
                shift: trunk.shift * share,
                ..trunk
            };
            [j[PELVIS], j[WAIST], j[CHEST]] = self.bend_down(start, trunk);
            let down = BENDS.iter().sum::<f32>() * deep;
            for ((i, z), [by, most]) in [(NECK, 1.443 + 0.956 * h), (HEAD, 1.524 + h)]
                .into_iter()
                .zip(UPRIGHT)
            {
                let up = Quat::from_rotation_x(-(by * down).min(most));
                own[i] = Rigid::about(Vec3::Z * z, up).then(own[i]);
            }
            let legs = [0, 1].map(|i| limb(i) + THIGH..=limb(i) + TOE);
            for i in NECK..JOINTS {
                if let Some(by) = carrier(i).filter(|_| !legs.iter().any(|leg| leg.contains(&i))) {
                    j[i] = j[by].then(own[i]);
                }
            }
            for i in [0, 1] {
                Leg::new(side(i), h).solve(j[PELVIS], &mut j[limb(i)..]);
            }
        }

        let undo = self.arm_bind(0);
        std::array::from_fn(|i| {
            let Some((it, hand)) = goals[i] else {
                return 0.;
            };
            let (arm, collar) = (limb(i) + ARM, j[limb(i) + CLAVICLE]);
            // Both are solved on the right side.
            let see_way = |v: Vec3| if i == 1 { flipped(v) } else { v };
            let pole = see_way(j[CHEST].rotation * see_way(it.elbow));
            let bones = self.arm_at(see(i, collar), hand, pole);
            let missed = bones[2].offset.distance(hand.offset);
            let digits = it.grip.digits(bones[2], h);
            let joint = |r: Rigid| see(i, r.then(undo));
            for (n, bone) in bones.into_iter().enumerate() {
                let by = if n == 0 { collar } else { joint(bones[n - 1]) };
                let goal = by.undo().then(joint(bone));
                j[arm + n] = j[arm + n - 1].then(own[arm + n].between(goal, it.share));
            }
            let shut = part(CLOSES, 1., it.share);
            for (n, digit) in digits.into_iter().enumerate() {
                let k = finger(i, 0) + n;
                let (by, from) = if n % 3 == 0 {
                    (joint(bones[2]), j[limb(i) + HAND])
                } else {
                    (joint(digits[n - 1]), j[k - 1])
                };
                let goal = by.undo().then(joint(digit));
                j[k] = from.then(own[k].between(goal, shut));
            }
            missed
        })
    }

    /// Pelvis, waist and chest in a stoop. Of the latter two `start` has the
    /// place in the joint below.
    fn bend_down(&self, start: [Rigid; 3], trunk: Trunk) -> [Rigid; 3] {
        let h = self.stature;
        let Trunk {
            deep, turn, shift, ..
        } = trunk;
        let bend = |z: f32, i: usize| {
            let turn = Quat::from_rotation_z(TURNS[i] * turn);
            Rigid::about(Vec3::Z * z, turn * Quat::from_rotation_x(BENDS[i] * deep))
        };
        let mut hips = bend(start[0].point(Vec3::Z * (0.876 + 0.696 * h)).z, 0);
        // The knees give a little where the hips go to one side.
        hips.offset += self::hips(deep) + shift.extend(-0.25 * shift.length());
        let pelvis = hips.then(start[0]);
        let waist = pelvis.then(bend(0.965 + 0.69 * h, 1).then(start[1]));
        let chest = waist.then(bend(1.175 + 0.79 * h, 2).then(start[2]));
        [pelvis, waist, chest]
    }

    /// Where the middle of a palm is in the world, and which way it looks.
    #[cfg(test)]
    pub(crate) fn palm(&self, frame: &Frame, i: usize) -> [Vec3; 2] {
        let hand = frame.joints[limb(i) + HAND].then(self.arm_bind(i).undo());
        let see = |v: Vec3| if i == 1 { flipped(v) } else { v };
        let at = hand.point(see(middle(self.stature)));
        let world = frame.placement(false);
        [
            world.transform_point3(at),
            world.transform_vector3(hand.rotation * see(PALM.normalize())),
        ]
    }

    /// How far a wrist is bent, in radians.
    #[cfg(test)]
    pub(crate) fn wrist(frame: &Frame, i: usize) -> f32 {
        let j = &frame.joints[limb(i)..];
        j[FOREARM].rotation.angle_between(j[HAND].rotation)
    }

    /// The right arm to a hand in this place, its bones as they were fitted.
    /// The elbow goes as far towards the pole as it can. A hand that is too
    /// far away stays on the arm.
    fn arm_at(&self, collar: Rigid, hand: Rigid, pole: Vec3) -> [Rigid; 3] {
        let [shoulder, elbow, wrist] = self.right_arm();
        let from = collar.point(shoulder);
        let way = hand.point(wrist) - from;
        let (u, f) = (elbow - shoulder, wrist - elbow);
        // The elbow bends about X alone: how far, for the wrist to be so far
        // away from the shoulder.
        let same = u.length_squared() + f.length_squared() + 2. * u.x * f.x;
        let (c, s) = (2. * (u.y * f.y + u.z * f.z), 2. * (u.y * f.z - u.z * f.y));
        let open = (way.length_squared() - same) / c.hypot(s);
        let bend = s.atan2(c) + open.clamp(-1., 1.).acos();
        let folded = u + Quat::from_rotation_x(-bend) * f;
        let ahead = way.normalize();
        let arc = Quat::from_rotation_arc(folded.normalize(), ahead);
        let side = (arc * u).reject_from_normalized(ahead);
        let pole = pole.reject_from_normalized(ahead);
        let swing = side.cross(pole).dot(ahead).atan2(side.dot(pole));
        let rotation = Quat::from_axis_angle(ahead, swing) * arc;
        let upper = Rigid {
            rotation,
            offset: from - rotation * shoulder,
        };
        let hinge = upper.child(elbow, Quat::from_rotation_x(-bend));
        // The forearm rolls along with the hand, the wrist bends the rest.
        let axis = f.normalize();
        let turn = hinge.rotation.conjugate() * hand.rotation;
        let roll = 2. * turn.xyz().dot(axis).atan2(turn.w);
        let roll = (roll + PI).rem_euclid(TAU) - PI;
        let fore = hinge.child(elbow, Quat::from_axis_angle(axis, 0.72 * roll));
        let hand = Rigid {
            offset: fore.point(wrist) - hand.rotation * wrist,
            ..hand
        };
        [upper, fore, hand]
    }
}

#[cfg(test)]
mod tests;
