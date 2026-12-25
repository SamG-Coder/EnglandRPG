//! Measure static loads with the very same rig, finger fits and constrained
//! sword as the interactive room. These tests require local fitted assets.
use super::*;
use crate::people::{
    Guard,
    sword::{MAX, MIN},
};
use serde_json::json;

#[test]
#[ignore = "fitted resident angle and load sweep"]
fn fitted_leverage() {
    let (duel, floor) = fitted();
    let mut rows = vec![];
    for (id, fighter) in duel.fighters.iter().enumerate() {
        let mut gait = Locomotion::new(Vec3::ZERO, 0.);
        gait.face(Vec2::NEG_Y);
        let h = 1. / 120.;
        let mut frame = gait.step(&fighter.walk, Vec3::ZERO, h, |_| 0.).frame;
        let mut command = fighter.walk.prepare_weapon(
            &mut frame,
            Guard::READY,
            &mut WeaponArm::default(),
            h,
            [1.; 5],
        );
        let neutral = command.angle;
        let mut heights = Vec::with_capacity(2);
        for (joint, steps) in [(1, 20), (3, 20), (4, 20), (5, 20), (6, 20), (7, 1)] {
            for i in 0..=steps {
                let mut a = arm::Arm::new(1.);
                let mut s = Sword::default();
                let f = i as f32 / steps as f32;
                command.angle = neutral;
                if joint == 7 {
                    a.strength[5..].fill(f);
                } else {
                    command.angle[joint] = MIN[joint] + (MAX[joint] - MIN[joint]) * f;
                }
                let mut low = f32::INFINITY;
                for _ in 0..180 {
                    a.hand.advance(1., h);
                    s.advance(
                        Some(arm::Drive {
                            target: &command,
                            arm: &mut a,
                            strength: [1.; 7],
                            second: 0.,
                            blow: None,
                        }),
                        h,
                        &floor,
                    );
                    low = low.min(s.blade().tip.z);
                    assert!(s.transform().is_finite());
                    for k in 0..7 {
                        assert!((MIN[k]..=MAX[k]).contains(&a.angle[k]));
                    }
                }
                if joint == 7 {
                    heights.push(s.blade().tip.z);
                    println!(
                        "actor {id}, wrist {:.0}%, tip {:.3} m (minimum {low:.3}), grip {:?}, wrist {:.3?}",
                        f * 100.,
                        s.blade().tip.z,
                        s.gauge,
                        &a.angle[5..]
                    );
                    assert!(s.held(), "sword should sag while hand keeps its grasp");
                }
                rows.push(json!({"actor":id,"axis":joint,"fraction":f,"arm":a,"hilt":s.transform().to_cols_array(),"tip_z":s.blade().tip.z,"low":low,"grip":s.gauge}));
            }
        }
        assert!(
            heights[0] + 0.06 < heights[1],
            "wrist power must affect the tip {heights:?}"
        );
    }
    if let Some(dir) = env::var_os("ENGLANDRPG_ARM_DUMP").map(PathBuf::from) {
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(
            dir.join("angles.json"),
            json!({"muscles":arm::muscle_names(),"poses":rows}).to_string(),
        )
        .unwrap();
    }
}
