//! Hands that do something, for any fitted man who stands or walks. Whatever
//! they hold says where they go. The trunk bends as the work asks for it, and
//! further where an arm would be too short. Both feet stay.
pub(crate) use super::eat::{facing, part};
use super::{
    Frame, Rigid, Walk,
    carry::{flipped, mirrored},
    digits::{self, ACROSS, PALM},
    eat::middle,
    skeleton::*,
    stride::side,
};
use glam::{Quat, Vec2, Vec3};
use std::f32::consts::{FRAC_PI_2, TAU};

/// How a hand lies on something. The gate needs only one of them, the others
/// are for the movements of work.
#[allow(dead_code)]
#[derive(Clone, Copy, Debug)]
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
    /// Half closed round as much as fits into it, such as berries.
    Full,
    /// Shut on a strap.
    Rein,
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

/// The fingers over the far edge of a rail 85 mm thick, an open hand, a full
/// one, and a straight one, in the terms of `digits::all`. Those on the rail
/// were fitted to the skin of two men, so that every finger touches the wood
/// and none sinks in.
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
const FULL: [[f32; 6]; 5] = [
    [0.10, 0.50, 0.25, 0., 0., 0.],
    [0.12, 0.52, 0.25, 0., 0., 0.],
    [0.12, 0.50, 0.25, 0., 0., 0.],
    [0.06, 0.48, 0.25, 0., 0., 0.],
    [0.05, 0.25, 0.30, 0., 0., 0.],
];
const SHUT: [[f32; 6]; 5] = [
    [0.95, 1.15, 0.60, 0., 0., 0.],
    [0.95, 1.25, 0.62, 0., 0., 0.],
    [0.90, 1.30, 0.65, 0., 0., 0.],
    [0.75, 1.30, 0.62, 0., 0., 0.],
    [0.45, 0.45, 0.55, -0.20, 0.05, 0.],
];
const FLAT: [[f32; 6]; 5] = [
    [-0.12, -0.10, -0.05, 0., 0., 0.],
    [-0.10, -0.12, -0.05, 0., 0., 0.],
    [-0.10, -0.12, -0.05, 0., 0., 0.],
    [-0.12, -0.10, -0.05, 0., 0., 0.],
    [-0.20, -0.15, -0.05, 0.15, 0., 0.],
];
/// By this share of the way an arm has left how it was, and half way it is
/// shorter by so much of its length.
const LEAVES: f32 = 0.3;
const FOLDS: f32 = 0.15;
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

impl Grip {
    /// Where the thing is in the right hand: Z from the little finger to the
    /// thumb, and Y out of the palm.
    pub(super) fn seat(self, h: f32) -> Rigid {
        match self {
            Self::Shaft | Self::Rein => digits::shaft(h),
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
            Self::Full => FULL,
            Self::Rein => SHUT,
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
        // The chest as it will be.
        let bent = self.bend_down(
            start,
            Trunk {
                deep: high,
                ..trunk
            },
        )[2];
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
            let pole = |chest: Rigid| see_way(chest.rotation * see_way(it.elbow));
            let (hand, pole) = if it.share < 1. {
                let has = std::array::from_fn(|n| see(i, j[arm + n]).then(undo.undo()));
                let trunks = [j[CHEST], bent].map(|chest| {
                    let collar = chest.then(own[limb(i) + CLAVICLE]);
                    [see(i, chest), see(i, collar)]
                });
                self.on_its_way(trunks, has, (hand, pole(bent)), it.share)
            } else {
                (hand, pole(j[CHEST]))
            };
            let bones = self.arm_at(see(i, collar), hand, pole);
            let missed = bones[2].offset.distance(hand.offset);
            let digits = it.grip.digits(bones[2], h);
            let joint = |r: Rigid| see(i, r.then(undo));
            let leaves = part(0., LEAVES, it.share);
            for (n, bone) in bones.into_iter().enumerate() {
                let by = if n == 0 { collar } else { joint(bones[n - 1]) };
                let goal = by.undo().then(joint(bone));
                j[arm + n] = j[arm + n - 1].then(own[arm + n].between(goal, leaves));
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

    /// A hand that has gone this share of the way from where his own arm `has`
    /// it, and where the elbow is then. The `trunks` are chest and collar bone
    /// now and when he has stooped. All of it on the right side.
    ///
    /// The arm folds a little as it goes, and the elbow comes round behind him
    /// and at his side, the only way a shoulder lets it. If every bone went by
    /// itself instead, his upper arm would turn over on the way.
    fn on_its_way(
        &self,
        trunks: [[Rigid; 2]; 2],
        has: [Rigid; 3],
        (to, pole): (Rigid, Vec3),
        share: f32,
    ) -> (Rigid, Vec3) {
        let [shoulder, elbow, wrist] = self.right_arm();
        // As if the arm hung down: a quarter turn is behind him, a half one at
        // his side.
        let hung = |way: Vec3| Quat::from_rotation_arc(Vec3::NEG_Z, way.normalize());
        // How the hand is turned on a forearm that does not roll.
        let fore =
            |collar: Rigid, at: Vec3, pole: Vec3| self.folded(collar, wrist, at, pole)[1].rotation;
        // Everything as the chest has it, now and when he has stooped.
        let as_it_is = |[chest, collar]: [Rigid; 2], hand: Rigid, pole: Vec3| {
            let home = chest.rotation.conjugate();
            let way = home * (hand.point(wrist) - collar.point(shoulder));
            let round = hung(way).conjugate() * home * pole;
            let round = if round.truncate().length() < 1e-4 {
                FRAC_PI_2
            } else {
                (round.y.atan2(round.x) + FRAC_PI_2).rem_euclid(TAU) - FRAC_PI_2
            };
            let turned = fore(collar, hand.point(wrist), pole).conjugate() * hand.rotation;
            (way, round, turned)
        };
        let [now, then] = trunks;
        let from = now[1].point(shoulder);
        let (first, start, held) = as_it_is(now, has[2], has[0].point(elbow) - from);
        let (last, end, holds) = as_it_is(then, to, pole);

        let turn = Quat::from_rotation_arc(first.normalize(), last.normalize());
        let way = Quat::IDENTITY.slerp(turn, share) * first.normalize();
        let folds = 1. - 4. * FOLDS * share * (1. - share);
        let far = (first.length() + (last.length() - first.length()) * share) * folds;
        let (sin, cos) = (start + (end - start) * share).sin_cos();
        let at = from + now[0].rotation * way * far;
        let pole = now[0].rotation * hung(way) * Vec3::new(cos, sin, 0.);
        let rotation = fore(now[1], at, pole) * held.slerp(holds, share);
        let hand = Rigid {
            rotation,
            offset: at - rotation * wrist,
        };
        (hand, pole)
    }

    /// Where a hand can lean on his thigh just above the knee, and which way up
    /// is there. In the world, and the right leg comes first.
    pub(crate) fn knee(&self, frame: &Frame, i: usize) -> [Vec3; 2] {
        /// So far above the knee, and above the bone.
        const ABOVE: [f32; 2] = [0.06, 0.075];
        let (leg, thigh) = (
            Leg::new(side(i), self.stature),
            frame.joint(limb(i) + THIGH),
        );
        let [hip, knee] = [leg.hip, leg.knee].map(|p| thigh.point(p));
        let down = (knee - hip).normalize();
        let ahead = frame.facing.unwrap_or(Quat::IDENTITY) * Vec3::NEG_Y;
        let up = (Vec3::Z + 0.5 * ahead)
            .reject_from_normalized(down)
            .normalize();
        [knee - ABOVE[0] * down + ABOVE[1] * up, up]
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

    /// Where the middle of a palm is in the world, which way it looks, and
    /// where the fingers would end if they were straight.
    #[cfg(test)]
    pub(crate) fn palm(&self, frame: &Frame, i: usize) -> [Vec3; 3] {
        let hand = frame.joints[limb(i) + HAND].then(self.arm_bind(i).undo());
        let see = |v: Vec3| if i == 1 { flipped(v) } else { v };
        let [at, palm] = [middle(self.stature), PALM.normalize()];
        let world = frame.placement(false);
        [
            world.transform_point3(hand.point(see(at))),
            world.transform_vector3(hand.rotation * see(palm)),
            world.transform_point3(hand.point(see(at + 0.1 * palm.cross(ACROSS)))),
        ]
    }

    /// How far a wrist is bent, in radians.
    #[cfg(test)]
    pub(crate) fn wrist(frame: &Frame, i: usize) -> f32 {
        let j = &frame.joints[limb(i)..];
        j[FOREARM].rotation.angle_between(j[HAND].rotation)
    }
}

#[cfg(test)]
mod tests;
