//! A load that he carries in front of him in both hands. The load goes where
//! the errand puts it. The hands go to its ends, and the hips, the knees and
//! the back give as far as the arms need.
use super::{
    Frame, Rigid, Walk, digits,
    skeleton::*,
    stride::side,
    sword::{Chain, Guard, Reach},
};
use glam::{Quat, Vec2, Vec3};

/// Something with a ledge at either end, as it lies in the world.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Hold {
    /// Halfway between the two ledges, and which way that is from him.
    pub middle: Vec3,
    pub along: Vec2,
    /// From there to either ledge, in metres.
    pub half: f32,
    /// How far his hands have gone to it, up to one.
    pub share: f32,
}

/// An arm that carries. The elbow stays by his side and the palm is turned
/// up. The joints are those of the sword arm.
const REST: [f32; 7] = [0.20, 0.32, 0.10, 0.95, 1.06, -0.26, -0.12];
/// Where the fingers point under a ledge: towards the other hand, away from
/// him, and up. The palm looks up.
const FINGERS: Vec3 = Vec3::new(0.56, 0.83, 0.);
const PALM: Vec3 = Vec3::new(0.05, 0., 1.);
/// From the middle of the ledge to where the arm is aimed, so that the ledge
/// lies in the fold of the thumb, and to the wrist. In the same terms.
const SEAT: Vec3 = Vec3::new(-0.002, -0.002, -0.001);
const WRIST: Vec3 = Vec3::new(-0.056, -0.094, -0.030);
/// An arm is comfortable up to this share of its full length.
const EASY: f32 = 0.945;

/// The other half of him in a mirror.
pub(super) fn mirrored(r: Rigid) -> Rigid {
    let [x, y, z, w] = r.rotation.to_array();
    Rigid {
        rotation: Quat::from_xyzw(x, -y, -z, w),
        offset: flipped(r.offset),
    }
}

pub(super) fn flipped(v: Vec3) -> Vec3 {
    Vec3::new(-v.x, v.y, v.z)
}

/// The right side as it is, and the left one in the mirror.
pub(super) fn seen(i: usize, r: Rigid) -> Rigid {
    if i == 1 { mirrored(r) } else { r }
}

impl Walk {
    /// Put his hands to the load, from the pose that the walk alone gives
    /// him. Both feet stay where they are.
    pub(crate) fn carry(&self, frame: &mut Frame, hold: Hold) {
        let share = hold.share.clamp(0., 1.);
        if share <= 0. {
            return;
        }
        let home = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
        let middle = home * (hold.middle - frame.root);
        let away = (home * hold.along.extend(0.)).truncate();
        let away = away.normalize_or(Vec2::NEG_Y);
        // Towards the other hand, away from him, and up, for either hand.
        let axes = |i: usize| [away.perp() * -side(i), away].map(|v| v.extend(0.));
        let place = |i: usize, v: Vec3| {
            let [inwards, ahead] = axes(i);
            inwards * v.x + ahead * v.y + Vec3::Z * v.z
        };
        let end = |i: usize| middle - axes(i)[0] * hold.half;

        let j = &mut frame.joints;
        let mut own: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));
        let turn = Vec2::NEG_Y.angle_to(away).clamp(-0.5, 0.5);
        let start = [j[PELVIS], j[WAIST], j[CHEST]];
        let reach = |bend: f32| {
            let trunk = self.bow(start, share * turn, share * bend);
            let short = [0, 1].map(|i| {
                let collar = trunk[2].then(own[limb(i) + CLAVICLE]);
                let wrist = end(i) + place(i, WRIST);
                collar.point(self.shoulder(i)).distance(wrist)
            });
            (trunk, short[0].max(short[1]))
        };
        let length = EASY * self.arm_length();
        let (mut low, mut high) = (0., 1.);
        if reach(0.).1 > length {
            for _ in 0..12 {
                let half = 0.5 * (low + high);
                if reach(half).1 > length {
                    low = half;
                } else {
                    high = half;
                }
            }
        }
        let trunk = reach(low).0;
        for i in [0, 1] {
            let arm = limb(i) + ARM..=limb(i) + HAND;
            let joints = arm.chain(finger(i, 0)..finger(i, 0) + 15);
            let held = self.held_from_below(
                i,
                trunk[2].then(own[limb(i) + CLAVICLE]),
                [
                    end(i) + place(i, SEAT),
                    place(i, FINGERS).normalize(),
                    place(i, PALM).normalize(),
                ],
            );
            for (k, held) in joints.zip(held) {
                own[k] = own[k].between(held, share);
            }
        }
        [j[PELVIS], j[WAIST], j[CHEST]] = trunk;
        let leg = |i: usize| {
            [0, 1]
                .map(limb)
                .iter()
                .any(|k| (k + THIGH..=k + TOE).contains(&i))
        };
        for i in NECK..JOINTS {
            if let Some(by) = carrier(i).filter(|_| !leg(i)) {
                j[i] = j[by].then(own[i]);
            }
        }
        for i in [0, 1] {
            Leg::new(side(i), self.stature).solve(trunk[0], &mut j[limb(i)..]);
        }
    }

    /// From the shoulder to the wrist of a straight arm.
    fn arm_length(&self) -> f32 {
        let [shoulder, elbow, wrist] = self.right_arm();
        shoulder.distance(elbow) + elbow.distance(wrist)
    }

    /// He bends in the hips and the back and lets the knees give, `bend`
    /// from nothing to all he can without squatting, and turns to the side.
    /// Pelvis, waist and chest.
    fn bow(&self, [pelvis, waist, chest]: [Rigid; 3], turn: f32, bend: f32) -> [Rigid; 3] {
        let h = self.stature;
        let pitch = |a: f32| Quat::from_rotation_x(a * bend);
        let yaw = |a: f32| Quat::from_rotation_z(a * turn);
        let middle = pelvis.point(Vec3::Z * (0.876 + 0.696 * h));
        let mut hips = Rigid::about(middle, yaw(0.2) * pitch(0.46));
        hips.offset += Vec3::new(0., 0.075, -0.055) * bend;
        let pelvis = hips.then(pelvis);
        let spine = |z: f32, turn: f32, lean: f32| {
            Rigid::about(pelvis.point(Vec3::Z * z), yaw(turn) * pitch(lean))
        };
        let low = spine(0.96 + 0.69 * h, 0.4, 0.24);
        let high = low.then(spine(1.17 + 0.79 * h, 0.4, 0.26));
        [
            pelvis,
            low.then(hips).then(waist),
            high.then(hips).then(chest),
        ]
    }

    /// One arm and hand under a ledge at `[place, fingers, palm]`, each joint
    /// as the one that carries it sees it.
    fn held_from_below(&self, i: usize, collar: Rigid, goal: [Vec3; 3]) -> [Rigid; 18] {
        let reach = self.reaching(i, collar, REST, goal, 1);
        let digits = digits::under(reach.hand, self.stature);
        let undo = self.arm_bind(0);
        let whole = [reach.upper, reach.fore, reach.hand];
        let mut all = [Rigid::ID; 18];
        for (to, from) in all.iter_mut().zip(whole.into_iter().chain(digits)) {
            *to = seen(i, from.then(undo));
        }
        std::array::from_fn(|k| {
            let by = match k {
                0 => collar,
                1 | 2 => all[k - 1],
                _ if (k - 3) % 3 == 0 => all[2],
                _ => all[k - 1],
            };
            by.undo().then(all[k])
        })
    }

    /// Upper arm, forearm and hand on their way to `[place, fingers, palm]`,
    /// each as the one that carries it sees it. What the place leaves open
    /// stays near `rest`.
    pub(super) fn arm_to(
        &self,
        i: usize,
        collar: Rigid,
        rest: [f32; 7],
        goal: [Vec3; 3],
    ) -> [Rigid; 3] {
        let reach = self.reaching(i, collar, rest, goal, 4);
        let undo = self.arm_bind(0);
        let [upper, fore, hand] =
            [reach.upper, reach.fore, reach.hand].map(|joint| seen(i, joint.then(undo)));
        [
            collar.undo().then(upper),
            upper.undo().then(fore),
            fore.undo().then(hand),
        ]
    }

    /// Both arms are solved as a right one. More rounds come nearer to the
    /// goal and leave the rest further behind.
    fn reaching(
        &self,
        i: usize,
        collar: Rigid,
        rest: [f32; 7],
        [at, fingers, palm]: [Vec3; 3],
        rounds: usize,
    ) -> Reach {
        let see = |v: Vec3| if i == 1 { flipped(v) } else { v };
        let [_, elbow, wrist] = self.right_arm();
        let chain = Chain {
            shoulder: self.shoulder(0),
            elbow,
            wrist,
            centre: Vec3::new(-0.2321, -0.0372, 0.7426 + 0.478 * self.stature),
            parent: seen(i, collar),
            steel: [0.; 2],
        };
        let [edge, up] = [see(fingers), see(palm)];
        let goal = Guard {
            grip: see(at),
            blade: edge.cross(up).normalize(),
            edge,
            ..Guard::READY
        };
        let mut near = chain.sweep(rest, rest, goal, &[], 14);
        for _ in 0..rounds {
            near = chain.sweep(near, near, goal, &[], 10);
        }
        chain.pose(near)
    }

    /// Shoulder, elbow and wrist of the right arm as he was fitted.
    pub(super) fn right_arm(&self) -> [Vec3; 3] {
        let h = self.stature;
        [
            self.shoulder(0),
            Vec3::new(-0.220, 0.016, 1.111 + 0.674 * h),
            Vec3::new(-0.246, -0.041, 0.854 + 0.478 * h),
        ]
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::tests::level;

    /// The trough on its way and at the table, for a man who faces -Y.
    const CARRIED: Vec3 = Vec3::new(0., -0.42, 1.089);
    const TABLE: Vec3 = Vec3::new(0., -0.574, 0.873);

    fn hold(middle: Vec3, along: Vec2, share: f32) -> Hold {
        Hold {
            middle,
            along,
            half: 0.333,
            share,
        }
    }

    /// The middle of the palm, and which way it looks.
    fn palm(walk: &Walk, frame: &Frame, i: usize) -> (Vec3, Vec3) {
        let hand = frame.joints[limb(i) + HAND].then(walk.arm_bind(i).undo());
        let at = Vec3::new(0.2321 * side(i), -0.0372, 0.7426 + 0.478 * walk.stature);
        let out = digits::PALM.normalize() * Vec3::new(-side(i), 1., 1.);
        let world = frame.placement(false);
        (
            world.transform_point3(hand.point(at)),
            world.transform_vector3(hand.rotation * out),
        )
    }

    /// Carrying it and lifting it off the table both palms are at the ledges
    /// and no wrist is bent far. The feet do not move.
    #[test]
    fn both_hands_reach_the_ends() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            for (name, middle, turn) in [
                ("carried", CARRIED, 0.),
                ("on the table", TABLE, 0.),
                ("in a turn", CARRIED, 0.25),
                ("in a turn", CARRIED, -0.25),
            ] {
                let mut frame = walk.sample(0.);
                let before = frame.clone();
                let along = Vec2::from_angle(turn).rotate(Vec2::NEG_Y);
                let far = middle.truncate().length();
                let middle = (along * far).extend(middle.z);
                walk.carry(&mut frame, hold(before.root + middle, along, 1.));
                let left = along.perp().extend(0.);
                for i in [0, 1] {
                    let end = before.root + middle + left * side(i) * 0.333;
                    let (at, up) = palm(&walk, &frame, i);
                    let off = at.distance(end);
                    let j = &frame.joints[limb(i)..];
                    let wrist = j[FOREARM].rotation.angle_between(j[HAND].rotation);
                    let back = [&before, &frame].map(|f| f.joints[CHEST].rotation);
                    println!(
                        "{h:+.3} {name} {turn:+.2} hand {i}: {:.0} mm off, wrist {:.0}, back {:.0} degrees",
                        off * 1000.,
                        wrist.to_degrees(),
                        back[0].angle_between(back[1]).to_degrees()
                    );
                    assert!(off < 0.02, "a hand misses its ledge by {off}");
                    assert!(up.z > 0.9, "the palm does not lie under it: {up}");
                    assert!(wrist < 0.65, "a bent wrist");
                    assert_eq!(j[FOOT], before.joints[limb(i) + FOOT]);
                    let hip = Vec3::new(0.087 * side(i), 0.004, 0.876 + 0.696 * h);
                    let thigh = j[THIGH].point(hip);
                    assert!(thigh.distance(frame.joints[PELVIS].point(hip)) < 1e-4);
                }
                for (i, joint) in frame.joints.iter().enumerate() {
                    assert!(
                        joint.rotation.is_normalized() && joint.offset.is_finite(),
                        "{i}"
                    );
                }
            }
        }
    }

    /// From nothing to a firm hold and back no joint jumps, and without a
    /// load nothing moves at all.
    #[test]
    fn hands_come_and_go_smoothly() {
        let walk = level(0.03);
        let start = walk.sample(0.);
        let mut last = start.clone();
        walk.carry(&mut last, hold(start.root + TABLE, Vec2::NEG_Y, 0.));
        assert_eq!(last.joints, start.joints);
        for i in 0..=240 {
            let t = i as f32 / 240.;
            let share = (t * 4.).min(1.);
            let lift = ((t - 0.3) / 0.5).clamp(0., 1.);
            let mut frame = start.clone();
            let middle = TABLE.lerp(CARRIED, lift);
            walk.carry(&mut frame, hold(start.root + middle, Vec2::NEG_Y, share));
            for (k, (a, b)) in last.joints.iter().zip(&frame.joints).enumerate() {
                let turn = a.rotation.angle_between(b.rotation);
                assert!(turn < 0.07, "joint {k} jumps {turn} at {t}");
            }
            last = frame;
        }
    }
}
