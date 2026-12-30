use super::*;
use crate::people::{Locomotion, tests::level};

/// The right place on a cart that looks north, and the left one.
fn perch(left: bool) -> Perch {
    let s = if left { -1. } else { 1. };
    let at = |x: f32, y: f32, z: f32| Vec3::new(s * x, y, z);
    let stave = Vec3::new(s * 0.18, 0., 0.98);
    let [back, front] = [-0.13, 0.11].map(|y| [at(0.615, y, 1.235), stave]);
    Perch {
        from: at(1.12, 0.18, 0.),
        faces: Vec2::new(-s, 0.),
        step: at(0.71, 0.14, 0.42),
        board: at(0.33, 0.38, 0.812),
        seat: at(0.33, 0., 1.292),
        ahead: Vec2::Y,
        edge: 0.15,
        holds: if left { [back, front] } else { [front, back] },
        grip: Grip::Shaft,
    }
}

fn stands(walk: &Walk) -> Frame {
    let mut gait = Locomotion::new(Vec3::ZERO, 0.);
    for _ in 0..30 {
        gait.step(walk, Vec3::ZERO, 1. / 60., |_| 0.);
    }
    gait.step(walk, Vec3::ZERO, 1. / 60., |_| 0.).frame
}

fn poses(walk: &Walk, left: bool, steps: usize) -> Vec<Frame> {
    let (stood, perch) = (stands(walk), perch(left));
    let up = |k: usize| k as f32 / steps as f32;
    let pose = |k| {
        let mut frame = stood.clone();
        walk.boards(&mut frame, &perch, up(k), Lean::default());
        frame
    };
    (0..=steps).map(pose).collect()
}

#[test]
fn he_climbs_up_from_both_sides_without_a_jolt() {
    let walk = level(0.02);
    for left in [false, true] {
        const STEPS: usize = 360;
        let all = poses(&walk, left, STEPS);
        // Nothing of him goes faster than a hand or a foot does.
        let most = 3.7 * UP / STEPS as f32;
        for (k, two) in all.windows(2).enumerate() {
            for i in [PELVIS, CHEST, HEAD, limb(0) + FOOT, limb(1) + FOOT] {
                let [a, b] = [&two[0], &two[1]].map(|frame| {
                    let middle = Vec3::Z * if i > HEAD { 0.05 } else { 1.2 };
                    frame.joint(i).point(middle)
                });
                assert!(a.distance(b) < most, "{left} {k} {i} {}", a.distance(b));
            }
        }
        let [first, last] = [&all[0], &all[STEPS]];
        let perch = perch(left);
        assert!(first.root.distance(perch.from) < 1e-4);
        let hips = 0.5
            * ([0, 1].map(|i| {
                last.joint(limb(i) + THIGH)
                    .point(Leg::new(side(i), walk.stature).hip)
            }))
            .into_iter()
            .sum::<Vec3>();
        assert!(hips.distance(perch.seat + 0.1 * Vec3::Z) < 0.03, "{hips}");
    }
}

#[test]
fn a_foot_that_stands_never_slides() {
    let walk = level(0.02);
    for left in [false, true] {
        const STEPS: usize = 360;
        let all = poses(&walk, left, STEPS);
        let perch = perch(left);
        for i in [0, 1] {
            let sole = Vec3::new(Leg::new(side(i), walk.stature).ankle.x, SOLE, walk.sole_z);
            let at = |frame: &Frame| frame.joint(limb(i) + FOOT).point(sole);
            let mut slid = 0f32;
            for two in all.windows(2) {
                let [a, b] = [&two[0], &two[1]].map(at);
                // On the ground, on the tread or on the board.
                let low = [0., perch.step.z, perch.board.z];
                let on = |p: Vec3| low.iter().any(|z| (p.z - walk.sole_z - z).abs() < 0.004);
                if on(a) && on(b) {
                    slid += a.truncate().distance(b.truncate());
                }
            }
            assert!(slid < 0.05, "{left} {i}: {slid} m");
        }
    }
}

#[test]
fn his_knees_bend_and_his_wrists_are_easy() {
    let walk = level(0.02);
    for left in [false, true] {
        for (k, frame) in poses(&walk, left, 90).iter().enumerate() {
            for i in [0, 1] {
                let wrist = Walk::wrist(frame, i);
                assert!(wrist < 0.85, "{left} {k} {i}: {wrist}");
                let stance = walk.stance(frame);
                let foot = &stance.feet[i];
                assert!(foot.knee < 2.6, "{left} {k} {i}: {}", foot.knee);
                assert!(foot.reach < 1.005, "{left} {k} {i}: {}", foot.reach);
            }
        }
    }
}

#[test]
fn a_driver_has_a_rein_in_each_hand_and_leans_with_the_cart() {
    let walk = level(0.02);
    let perch = perch(true);
    let mut frame = stands(&walk);
    let lean = Lean {
        ahead: 0.1,
        left: 0.15,
    };
    walk.boards(&mut frame, &perch, 1., lean);
    let turn = frame.facing.unwrap();
    let head = |frame: &Frame| frame.joint(HEAD).point(Vec3::Z * (1.6 + walk.stature));
    let mut upright = stands(&walk);
    walk.boards(&mut upright, &perch, 1., Lean::default());
    let by = turn.conjugate() * (head(&frame) - head(&upright));
    // To his left, and forward.
    assert!(by.x > 0.05 && by.y < -0.03, "{by}");
    let at = [0.22f32, 0.44].map(|x| Vec3::new(-x, 0.385, 1.545));
    let ends = walk.drives(&mut frame, at, 1.);
    for i in [0, 1] {
        assert!(ends[i].distance(at[i]) < 0.10, "{} {}", ends[i], at[i]);
        assert!(Walk::wrist(&frame, i) < 0.6, "{}", Walk::wrist(&frame, i));
    }
}
