use super::*;
use crate::people::{
    tests::level,
    work::{Grip, Hand, Trunk},
};

/// Both hands so far to the side, before him and up from the middle of his
/// shoulders, in metres.
fn reaches(walk: &Walk, at: Vec3) -> Frame {
    let mut frame = walk.sample(0.);
    let from = frame.root + Vec3::Z * walk.right_arm()[0].z;
    let hands = [-1., 1.].map(|side| {
        let to = Vec3::new(at.x * side, -at.y, at.z);
        Some(Hand {
            at: from + to,
            along: Vec3::X * -side,
            palm: Vec3::NEG_Y,
            elbow: Vec3::new(-0.8, -0.4, -0.3),
            grip: Grip::Shaft,
            share: 1.,
        })
    });
    walk.work(&mut frame, Trunk::default(), hands);
    frame
}

/// The three joints of an arm in this pose.
fn arm(walk: &Walk, frame: &Frame, i: usize) -> [Vec3; 3] {
    let see = |v: Vec3| if i == 1 { flipped(v) } else { v };
    let own = walk.right_arm().map(see);
    [0, 1, 2].map(|n| frame.joints[limb(i) + ARM + n].point(own[n]))
}

#[test]
fn hanging_arms_stay_as_they_are() {
    let walk = level(0.02);
    let mut frame = walk.sample(0.);
    let before = frame.joints;
    walk.girds(&mut frame);
    for (a, b) in before.iter().zip(&frame.joints) {
        assert!(a.offset.distance(b.offset) < 1e-4, "{a:?} {b:?}");
        assert!(a.rotation.angle_between(b.rotation) < 2e-3);
    }
}

#[test]
fn shoulders_go_with_the_arms_and_hands_stay() {
    for h in [-0.09, 0., 0.1] {
        let walk = level(h);
        for (at, rises) in [
            (Vec3::new(0.30, 0.15, 0.50), 0.038..0.055),
            (Vec3::new(0.60, 0.10, 0.02), 0.008..0.024),
            (Vec3::new(0.20, 0.45, -0.05), 0.014..0.024),
            (Vec3::new(0.25, 0.25, -0.35), -0.003..0.012),
        ] {
            let mut frame = reaches(&walk, at);
            let before = frame.clone();
            walk.girds(&mut frame);
            for i in [0, 1] {
                let [old, new] = [&before, &frame].map(|it| arm(&walk, it, i));
                let up = new[0].z - old[0].z;
                assert!(rises.contains(&up), "{h} {at}: {up}");
                // An arm that is all stretched out takes it along by a hair.
                assert!(new[2].distance(old[2]) < 1e-3, "{h} {at}: {new:?} {old:?}");
                for n in [0, 1] {
                    let long = |it: [Vec3; 3]| it[n].distance(it[n + 1]);
                    assert!((long(old) - long(new)).abs() < 1e-4);
                }
                // The hand itself, and with it whatever is in it.
                let hand = limb(i) + HAND;
                assert_eq!(before.joints[hand].rotation, frame.joints[hand].rotation);
            }
        }
    }
}

#[test]
fn a_moving_arm_takes_the_shoulder_along_without_a_jerk() {
    let walk = level(0.02);
    let way = |t: f32| {
        let turn = Quat::from_rotation_y(2.6 * t);
        let to = turn * Vec3::new(-0.05, 0.12, -0.5);
        reaches(&walk, Vec3::new(-to.x, to.y, to.z))
    };
    let mut last: Option<[[Vec3; 3]; 2]> = None;
    for n in 0..=200 {
        let mut frame = way(n as f32 / 200.);
        let plain = arm(&walk, &frame, 0);
        walk.girds(&mut frame);
        let now = [plain, arm(&walk, &frame, 0)];
        if let Some(last) = last {
            // Not much more than the arm moves without it.
            let [plain, girt] = [0, 1].map(|m| {
                let far = |k: usize| now[m][k].distance(last[m][k]);
                (0..3).map(far).fold(0., f32::max)
            });
            assert!(girt < 1.3 * plain + 0.002, "{n}: {girt} {plain}");
        }
        last = Some(now);
    }
}

/// The shapes of the skin are made for these very turnings.
#[test]
fn it_turns_as_the_tool_for_the_skin_does() {
    for (way, turn) in [
        ([-1., 0., 0.], [-0.0068, 0.0782, 0.086, 0.9932]),
        ([0., -1., 0.], [0.0034, 0.0784, -0.043, 0.996]),
    ] {
        let own = turns(Vec3::from(way));
        let turn = Quat::from_array(turn).normalize();
        assert!(own.angle_between(turn) < 1e-3, "{way:?}: {own:?}");
    }
}
