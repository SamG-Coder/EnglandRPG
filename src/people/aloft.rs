//! A torch that he holds up in his left hand. The arm is given by the angles
//! of its joints, so that it is as easy for a tall man as for a short one,
//! and the torch goes where the hand is.
use super::{
    Frame, Rigid, Walk,
    carry::mirrored,
    digits, ramp,
    skeleton::*,
    sword::{Chain, Lay},
};
use glam::{Mat4, Quat, Vec3};

/// The left arm in a mirror, in the joints of the sword arm: at his hip,
/// before him while he walks, and farther from his clothes and his hair when
/// he runs.
const HIP: [f32; 7] = [-0.30, 0.35, 0.25, 0.75, 0., -0.20, -0.10];
const WALK: [f32; 7] = [0.43, 0.27, 0., 1.15, 0.04, -0.29, -0.10];
const RUN: [f32; 7] = [0.54, 0.47, -0.17, 1.11, 0.15, -0.24, -0.10];
/// How much of its swing a walking arm keeps when it carries fire.
const SWING: f32 = 0.16;

/// What the arm does, each up to one.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Aloft {
    /// How far the hand has gone to his hip, and how far up from there.
    pub reach: f32,
    pub lift: f32,
    /// How much of a run it is.
    pub run: f32,
}

fn between(a: [f32; 7], b: [f32; 7], t: f32) -> [f32; 7] {
    std::array::from_fn(|i| a[i] + (b[i] - a[i]) * t)
}

impl Walk {
    /// Raise his left arm out of the pose that the walk gave him. Returns
    /// where the torch in this hand is in the world. It points along Z.
    pub(crate) fn raise(&self, frame: &mut Frame, aloft: Aloft) -> Mat4 {
        let arm = limb(1);
        let joints: [usize; 18] = std::array::from_fn(|k| match k {
            0..3 => arm + ARM + k,
            _ => finger(1, 0) + k - 3,
        });
        let j = &mut frame.joints;
        let by = joints.map(|k| carrier(k).expect("an arm hangs on something"));
        let own: [Rigid; 18] = std::array::from_fn(|k| j[by[k]].undo().then(j[joints[k]]));

        // How far forward the walk alone swings this arm.
        let hang = self.arm_bind(0).rotation.conjugate() * Vec3::NEG_Z;
        let down = mirrored(own[0]).rotation * hang;
        let swing = (-down.y).atan2(-down.z);
        let lift = ramp(0., 1., aloft.lift);
        let mut angle = between(HIP, between(WALK, RUN, ramp(0., 1., aloft.run)), lift);
        angle[0] += SWING * lift * swing;

        let h = self.stature;
        let chain = Chain {
            shoulder: self.shoulder(0),
            elbow: Vec3::new(-0.220, 0.016, 1.111 + 0.674 * h),
            wrist: Vec3::new(-0.246, -0.041, 0.854 + 0.478 * h),
            centre: Vec3::new(-0.2321, -0.0372, 0.7426 + 0.478 * h),
            parent: mirrored(j[arm + CLAVICLE]),
        };
        let reach = chain.pose(angle);
        let mut right = [reach.hand; JOINTS];
        let lay = reach.lay.angle / Lay::MOST;
        digits::grip(&mut right, h, 0., [1.; 5], lay, reach.hilt);
        let undo = self.arm_bind(0);
        let held: [Rigid; 18] = std::array::from_fn(|k| {
            let joint = match k {
                0 => reach.upper,
                1 => reach.fore,
                2 => reach.hand,
                _ => right[finger(0, 0) + k - 3],
            };
            mirrored(joint.then(undo))
        });

        let share = ramp(0., 1., aloft.reach);
        let shut = ramp(0.4, 1., aloft.reach);
        let collar = j[arm + CLAVICLE];
        for k in 0..18 {
            let up = joints.iter().position(|&i| i == by[k]);
            let goal = up.map_or(collar, |i| held[i]).undo().then(held[k]);
            let share = if k < 3 { share } else { shut };
            j[joints[k]] = j[by[k]].then(own[k].between(goal, share));
        }
        let grip = Rigid {
            rotation: Quat::from_mat4(&reach.hilt),
            offset: reach.hilt.w_axis.truncate(),
        };
        let torch = held[2].undo().then(mirrored(grip));
        let hand = j[arm + HAND];
        frame.placement(false) * hand.then(torch).matrix()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::tests::level;

    const UP: Aloft = Aloft {
        reach: 1.,
        lift: 1.,
        run: 0.,
    };

    /// Where the fire is, as he sees it: to his left, ahead and up.
    fn fire(frame: &Frame, torch: Mat4) -> Vec3 {
        let head = torch.transform_point3(Vec3::Z * 0.55);
        let home = frame.placement(false).inverse().transform_point3(head);
        Vec3::new(home.x, -home.y, home.z)
    }

    #[test]
    fn the_fire_is_before_him_and_above_his_eyes_on_an_easy_arm() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            let eye = 1.60 + h;
            for (name, run, side) in [("walks", 0., 0.3..0.55), ("runs", 1., 0.5..0.75)] {
                let mut seen = [Vec3::INFINITY, Vec3::NEG_INFINITY];
                for i in 0..40 {
                    let mut frame = walk.sample(i as f32 * 0.05);
                    let before = frame.clone();
                    let torch = walk.raise(&mut frame, Aloft { run, ..UP });
                    let at = fire(&frame, torch) - Vec3::Z * eye;
                    let up = torch.z_axis.z;
                    let j = &frame.joints[limb(1)..];
                    let wrist = j[FOREARM].rotation.angle_between(j[HAND].rotation);
                    let elbow = j[ARM].rotation.angle_between(j[FOREARM].rotation);
                    seen = [seen[0].min(at), seen[1].max(at)];
                    assert!(side.contains(&at.x) && at.y > 0.2, "{name} {at}");
                    assert!((0.1..0.45).contains(&at.z), "{name} {at}");
                    assert!(
                        up > 0.9 && wrist < 0.4 && elbow < 1.8,
                        "{up} {wrist} {elbow}"
                    );
                    // Nothing else moves, and no joint comes apart.
                    for k in 0..JOINTS {
                        let moved = (limb(1) + ARM..=limb(1) + HAND).contains(&k)
                            || (finger(1, 0)..finger(1, 0) + 15).contains(&k);
                        assert!(moved || frame.joints[k] == before.joints[k]);
                    }
                    let shoulder = Vec3::new(0.204, 0.019, 1.409 + 0.956 * h);
                    let apart = j[CLAVICLE].point(shoulder).distance(j[ARM].point(shoulder));
                    assert!(apart < 1e-4, "the shoulder is {apart} apart");
                }
                println!("{h:+.3} {name}: fire {:.2} to {:.2}", seen[0], seen[1]);
            }
        }
    }

    #[test]
    fn the_arm_goes_up_and_comes_back_without_a_jump() {
        let walk = level(0.03);
        let start = walk.sample(0.);
        let mut last = start.clone();
        walk.raise(&mut last, Aloft::default());
        for (a, b) in last.joints.iter().zip(&start.joints) {
            assert!(a.rotation.angle_between(b.rotation) < 1e-3);
            assert!(a.offset.distance(b.offset) < 1e-4);
        }
        let mut hand = None;
        for i in 0..=300 {
            let t = i as f32 / 300.;
            let aloft = Aloft {
                reach: (3. * t).min(1.),
                lift: ((t - 0.33) / 0.4).clamp(0., 1.),
                run: ((t - 0.75) / 0.25).clamp(0., 1.),
            };
            let mut frame = start.clone();
            let torch = walk.raise(&mut frame, aloft);
            for (k, (a, b)) in last.joints.iter().zip(&frame.joints).enumerate() {
                let turn = a.rotation.angle_between(b.rotation);
                assert!(turn < 0.07, "joint {k} jumps {turn} at {t}");
            }
            let at = torch.w_axis.truncate();
            if let Some(before) = hand.replace(at) {
                assert!(at.distance(before) < 0.02, "the torch jumps at {t}");
            }
            last = frame;
        }
    }
}
