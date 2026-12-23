//! Empty hands. Whoever gives up shows them beside his shoulders, open and
//! with the palms to the other man. The arm is given by its joints, as the
//! sword arm is, and is as easy for a tall man as for a short one.
use super::{Frame, Walk, carry::seen, digits, skeleton::*};

/// The right arm, and in a mirror the left one. A search found it: the palm
/// looks ahead, the elbow stays at his side, and the wrist bends back no
/// further than it likes to.
const SHOWN: [f32; 7] = [0.18, 0.26, -0.20, 2.02, -1.15, -0.18, -0.32];
/// How far his fingers still bend, as a share of a hand at rest, the little
/// one first.
const OPEN: [f32; 5] = [0.40, 0.25, 0.20, 0.20, 0.35];

impl Walk {
    /// His right hand or his left one has gone this share of the way there,
    /// from wherever it is.
    pub(crate) fn show_hand(&self, frame: &mut Frame, i: usize, share: f32) {
        if share <= 0. {
            return;
        }
        let before = frame.joints;
        let j = &mut frame.joints;
        let k = limb(i);
        let chain = self.chain(seen(i, j[k + CLAVICLE]), [0.; 2]);
        let reach = chain.pose(SHOWN);
        for (n, bone) in (k + ARM..).zip([reach.upper, reach.fore, reach.hand]) {
            j[n] = seen(i, bone);
        }
        digits::close(j, i, self.stature, OPEN);
        let bind = self.arm_bind(i);
        for n in (k + ARM..=k + HAND).chain(finger(i, 0)..finger(i, 0) + 15) {
            j[n] = j[n].then(bind);
        }
        frame.leave(&before, share);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::{joint, tests::level};
    use glam::Vec3;

    /// Both palms look ahead at the height of his shoulders, the fingers point
    /// up and no wrist is bent far. Trunk, head and legs stay as they were.
    #[test]
    fn both_hands_are_open_beside_his_shoulders() {
        for h in [-0.09, 0., 0.105] {
            let walk = level(h);
            let before = walk.sample(0.);
            let mut frame = before.clone();
            for i in [0, 1] {
                walk.show_hand(&mut frame, i, 1.);
            }
            for i in [0, 1] {
                let side = [-1., 1.][i];
                let hand = frame.joints[limb(i) + HAND].then(walk.arm_bind(i).undo());
                let palm = Vec3::new(0.2321 * side, -0.0372, 0.7426 + 0.478 * h);
                let tip = Vec3::new(0.247 * side, -0.042, 0.655 + 0.478 * h);
                let out = digits::PALM.normalize() * Vec3::new(-side, 1., 1.);
                let (at, looks) = (hand.point(palm), hand.rotation * out);
                let up = (hand.point(tip) - at).normalize();
                let shoulder = frame.joints[limb(i) + ARM].point(walk.shoulder(i));
                let j = &frame.joints[limb(i)..];
                let wrist = j[FOREARM].rotation.angle_between(j[HAND].rotation);
                println!(
                    "{h:+.3} hand {i}: {:.2} m above the shoulder and {:.2} m before it, looks \
                     {looks:.2}, fingers {up:.2}, wrist {:.0} degrees",
                    at.z - shoulder.z,
                    shoulder.y - at.y,
                    wrist.to_degrees()
                );
                assert!((at.z - shoulder.z).abs() < 0.12 && at.x * side > 0.24);
                assert!(looks.y < -0.8 && up.z > 0.9, "he does not show it");
                assert!(wrist < 0.65, "a bent wrist");
            }
            for i in [joint::PELVIS, joint::CHEST, joint::HEAD, limb(0) + FOOT] {
                let (a, b) = (frame.joints[i], before.joints[i]);
                let turn = a.rotation.angle_between(b.rotation);
                assert!(turn < 1e-3 && a.offset.distance(b.offset) < 1e-5, "{i}");
            }
        }
    }

    /// Up and down again no joint leaps, and at no share nothing moves.
    #[test]
    fn hands_go_up_without_a_leap() {
        let walk = level(0.03);
        let start = walk.sample(0.);
        let mut last = start.clone();
        walk.show_hand(&mut last, 1, 0.);
        assert_eq!(last.joints, start.joints);
        for i in 0..=60 {
            let mut frame = start.clone();
            for k in [0, 1] {
                walk.show_hand(&mut frame, k, i as f32 / 60.);
            }
            for (k, (a, b)) in last.joints.iter().zip(&frame.joints).enumerate() {
                let turn = a.rotation.angle_between(b.rotation);
                assert!(turn < 0.09, "joint {k} leaps by {turn} at {i}");
            }
            last = frame;
        }
    }
}
