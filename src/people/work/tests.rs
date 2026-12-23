use super::*;
use crate::people::tests::level;

/// Each hand on a rail before him.
fn rail(share: f32) -> [Hand; 2] {
    [-1., 1.].map(|side| Hand {
        at: Vec3::new(0.2 * side, -0.45, 1.15),
        along: Vec3::NEG_X * side,
        palm: Vec3::NEG_Z,
        elbow: Vec3::new(-0.55, 0.15, -1.),
        grip: Grip::Rail(0.),
        share,
    })
}

#[test]
fn both_hands_are_where_the_work_is_and_no_wrist_is_bent() {
    for h in [-0.09, 0., 0.105] {
        let walk = level(h);
        for facing in [0., 2.1] {
            let mut frame = walk.sample(0.);
            let turn = Quat::from_rotation_z(facing);
            (frame.root, frame.facing) = (Vec3::new(3., -7., 0.4), Some(turn));
            let before = frame.clone();
            let there = |hand: Hand| Hand {
                at: before.root + turn * hand.at,
                along: turn * hand.along,
                palm: turn * hand.palm,
                ..hand
            };
            let hands = rail(1.).map(there);
            let off = walk.work(&mut frame, Trunk::default(), hands.map(Some));
            assert!(off.iter().all(|off| *off < 1e-3), "{h}: {off:?}");
            for i in [0, 1] {
                let [at, looks, _] = walk.palm(&frame, i);
                assert!(at.distance(hands[i].at) < 1e-3 && looks.z < -0.999);
                let bent = Walk::wrist(&frame, i);
                assert!(bent < 0.7, "{h}, hand {i}: {bent}");
                assert_eq!(frame.joints[limb(i) + FOOT], before.joints[limb(i) + FOOT]);
            }
        }
    }
}

/// Something on the ground before him. He stoops for it as far as he has to,
/// and with an arm alone he would not reach it.
#[test]
fn he_stoops_for_what_lies_low() {
    let walk = level(0.02);
    let low = Hand {
        at: Vec3::new(-0.15, -0.45, 0.08),
        ..rail(1.)[0]
    };
    let [stiff, stoops] = [0., DEEPEST].map(|most| {
        let mut frame = walk.sample(0.);
        let trunk = Trunk {
            most,
            ..Trunk::default()
        };
        let hand = Hand {
            at: frame.root + low.at,
            ..low
        };
        let off = walk.work(&mut frame, trunk, [Some(hand), None])[0];
        (off, frame.joints)
    });
    assert!(stiff.0 > 0.2 && stoops.0 < 1e-3, "{} {}", stiff.0, stoops.0);
    let hip = Vec3::new(0.087, 0.004, 0.876 + 0.696 * 0.02);
    for i in [0, 1] {
        let hip = hip * Vec3::new(side(i), 1., 1.);
        let thigh = stoops.1[limb(i) + THIGH].point(hip);
        assert!(thigh.distance(stoops.1[PELVIS].point(hip)) < 1e-4);
    }
}

#[test]
fn hands_come_and_go_without_a_jerk() {
    let walk = level(0.03);
    let start = walk.sample(0.);
    let mut last = start.clone();
    let hands = |share: f32| {
        rail(share).map(|hand| {
            Some(Hand {
                at: start.root + hand.at,
                ..hand
            })
        })
    };
    assert_eq!(walk.work(&mut last, Trunk::default(), hands(0.)), [0.; 2]);
    assert_eq!(last.joints, start.joints);
    for i in 0..=120 {
        let t = i as f32 / 60.;
        let share = part(0., 1., 1. - (t - 1.).abs());
        let mut frame = start.clone();
        walk.work(&mut frame, Trunk::default(), hands(share));
        for (k, (a, b)) in last.joints.iter().zip(&frame.joints).enumerate() {
            let turn = a.rotation.angle_between(b.rotation);
            assert!(turn < 0.18, "joint {k} jumps {turn} at {t}");
        }
        last = frame;
    }
    assert_eq!(last.joints, start.joints);
}
