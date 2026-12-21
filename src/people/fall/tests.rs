use super::*;
use crate::people::{Locomotion, tests::level};

#[test]
fn falls_keep_boots_separate_and_transforms_finite() {
    let mut worst_gap = f32::INFINITY;
    let mut worst_link = 0f32;
    let mut height = 0f32;
    let mut final_speed = 0f32;
    for h in [-0.065, 0., 0.082] {
        let walk = level(h);
        let mut gait = Locomotion::new(Vec3::ZERO, 0.);
        gait.face(Vec2::NEG_Y);
        let initial = gait.step(&walk, Vec3::ZERO, 0., |_| 0.).frame;
        for turn in 0..12 {
            let v = Vec2::from_angle(turn as f32 * std::f32::consts::TAU / 12.);
            let mut fall = Fall::new(&walk, &initial, v.extend(-0.18));
            for _ in 0..300 {
                let pose = fall.advance(1. / 60., &|_| 0.);
                let p = &fall.points;
                assert!(pose.joints.iter().all(|j| j.matrix().is_finite()));
                for side in 0..2 {
                    let i = BASE + side * LIMB;
                    let k = BASE + (1 - side) * LIMB;
                    for a in [i + 6, i + 7] {
                        for b in [k + 4, k + 5, k + 6, k + 7] {
                            worst_gap = worst_gap.min(p[a].distance(p[b]));
                        }
                    }
                    for (a, b) in [(0, 1), (1, 2), (4, 5), (5, 6)] {
                        let difference = p[i + a].distance(p[i + b])
                            - fall.initial[i + a].distance(fall.initial[i + b]);
                        worst_link = worst_link.max(difference.abs());
                    }
                }
            }
            if fall.points[0].z > 0.45 {
                println!("height {h} turn {turn} ended {:.3}", fall.points[0].z);
            }
            height = height.max(fall.points[0].z);
            for (a, b) in fall.points.iter().zip(fall.old) {
                final_speed = final_speed.max(a.distance(b) * 120.);
            }
            assert!(
                fall.quiet >= 0.19,
                "h {h} turn {turn} height {:.3} speed {final_speed:.3}",
                fall.points[0].z
            );
            let resting = fall.advance(0.3, &|_| 0.);
            assert_eq!(resting.joints, fall.advance(0.1, &|_| 0.).joints);
        }
    }
    println!(
        "opposite foot min {worst_gap:.3}, link error {worst_link:.4}, pelvis max {height:.3}, end speed {final_speed:.4}"
    );
    assert!(worst_gap > 0.105);
    assert!(worst_link < 0.028);
    assert!(height < 0.48);
    assert!(final_speed < 0.01);
}
