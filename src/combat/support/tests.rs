use super::*;

fn boot(x: f32) -> Sole {
    Sole {
        heel: [-0.04, 0.04].map(|s| Vec3::new(x + s, 0.056, 0.)),
        toe: [-0.04, 0.04].map(|s| Vec3::new(x + s, -0.181, 0.)),
        ball: Vec3::new(x, -0.105, 0.),
        reach: 0.96,
        knee: 0.54,
    }
}

fn on_floor() -> Footing {
    Footing::level([Vec2::splat(-20.), Vec2::splat(20.)], Vec2::ZERO).unwrap()
}

fn stance() -> Stance {
    Stance {
        mass_centre: Vec3::Z * 0.91,
        chest: Vec3::Z * 1.17,
        head: Vec3::Z * 1.63,
        feet: [boot(-0.18), boot(0.18)],
    }
}

#[test]
fn suspended_feet_and_no_traction_cannot_drive_motion() {
    let floor = on_floor();
    let sword = Sword::default();
    for (grip, legs) in [(0., [1.; 2]), (1., [0.; 2]), (0., [0.; 2])] {
        let mut motor = Balance::default();
        let here = Vec3::Z * crate::footing::EYE;
        let mut p = here;
        for _ in 0..36 {
            p = motor.travel(
                stance(),
                Surface {
                    floor: &floor,
                    sword: &sword,
                    grip,
                    legs,
                    burden: Default::default(),
                },
                p,
                Vec2::X * 2.,
                1. / 120.,
            );
            assert_eq!(p, here);
            assert_eq!(motor.gauge.traction_n, 0.);
        }
        if legs[0] == 0. {
            assert!(motor.failed() && motor.gauge.sinking_m > 0.41);
        }
    }
    let mut s = boot(0.);
    s.heel = s.heel.map(|p| p + Vec3::Z * 0.02);
    assert_eq!(Patch::sense(s, &floor, 1.).pads, 3);
    s.ball.z = 0.02;
    s.toe = s.toe.map(|p| p + Vec3::Z * 0.02);
    assert_eq!(Patch::sense(s, &floor, 1.).capacity, 0.);
}

#[test]
fn reaction_transfers_and_momentum_survives_losing_traction() {
    let floor = on_floor();
    let sword = Sword::default();
    let mut motor = Balance::default();
    let mut p = Vec3::Z * crate::footing::EYE;
    for _ in 0..8 {
        p = motor.travel(
            stance(),
            Surface {
                floor: &floor,
                sword: &sword,
                grip: 0.7,
                legs: [0., 1.],
                burden: Default::default(),
            },
            p,
            Vec2::X,
            1. / 120.,
        );
        let g = motor.gauge;
        assert_eq!(g.normal_n[0], 0.);
        assert!((g.normal_n[1] - MASS * G).abs() < 0.01);
        assert!(g.traction_n <= 0.7 * g.normal_n[1] + 0.01);
    }
    let speed = motor.velocity();
    assert!(speed.x > 0.4);
    motor.travel(
        stance(),
        Surface {
            floor: &floor,
            sword: &sword,
            grip: 0.,
            legs: [1.; 2],
            burden: Default::default(),
        },
        p,
        Vec2::NEG_X,
        1. / 120.,
    );
    assert_eq!(motor.velocity(), speed);
}
