use super::*;
use glam::Vec2;

fn floor() -> Footing {
    Footing::level([Vec2::splat(-20.), Vec2::splat(20.)], Vec2::ZERO).unwrap()
}

#[test]
fn the_vertical_sword_pulls_without_bending_the_grip() {
    let ground = floor();
    let Make { mass, centre, .. } = *<&Make>::default();
    for degrees in [0_f32, 30., 45., 60., 90., 120., 135., 150., 180.] {
        let mut s = Sword::default();
        let theta = degrees.to_radians();
        let dir = Quat::from_rotation_x(theta);
        let hand = Mat4::from_rotation_translation(dir, Vec3::Z * 1.15);
        for _ in 0..180 {
            s.fixed(Some(hand), [83., 122., 141., 116.], 1. / 120., &ground);
        }
        let expected = (dir * Vec3::Z * centre).cross(Vec3::NEG_Z * (G * mass));
        println!(
            "tilt {degrees:3}   {:.3} N   {:.4} Nm   expected {:.4}",
            s.gauge.support_n,
            s.gauge.moment_nm,
            expected.length()
        );
        assert!(s.held() && s.gauge.slip_mm < 1.);
        assert!((s.gauge.support_n - mass * G).abs() < 0.10);
        assert!((s.gauge.moment_nm - expected.length()).abs() < 0.025);
    }
}

#[test]
fn gravity_support_and_release_are_contact_driven() {
    let ground = floor();
    let Make { mass, centre, .. } = *<&Make>::default();
    let mut sword = Sword::default();
    let hand = Mat4::from_rotation_translation(Quat::from_rotation_x(-1.39), Vec3::Z * 1.10);
    for _ in 0..480 {
        sword.fixed(Some(hand), [83., 122., 141., 116.], 1. / 120., &ground);
    }
    println!("grip {:?}", sword.gauge);
    assert!(sword.held() && sword.gauge.slip_mm < 4.);
    assert!((sword.gauge.support_n - mass * G).abs() < 0.8);
    assert!((sword.gauge.moment_nm - mass * G * centre * 1.39f32.sin()).abs() < 0.22);
    for _ in 0..500 {
        sword.fixed(Some(hand), [0.; 4], 1. / 120., &ground);
    }
    println!("drop {:?}", sword.gauge);
    assert!(!sword.held() && !sword.moving());
    assert!(sword.blade().tip.z.abs() < 0.04);
    assert!(sword.transform().w_axis.z.abs() < 0.05);
}

#[test]
#[ignore = "recorded development poses for grip tuning"]
fn replay_contact() {
    let path = std::env::var("ENGLANDRPG_GRIP_POSES").unwrap();
    let data: Vec<Mat4> = std::fs::read_to_string(path)
        .unwrap()
        .lines()
        .map(|line| {
            let v: serde_json::Value = serde_json::from_str(line).unwrap();
            let mut hand =
                Mat4::from_cols_array(&serde_json::from_value(v[0]["hilt"].clone()).unwrap());
            hand.w_axis.z -= v[0]["root"][2].as_f64().unwrap() as f32;
            hand
        })
        .collect();
    let f = floor();
    for effort in [0.025, 0.08, 0.15, 0.35, 0.60, 0.85, 1., 1.5] {
        let mut s = Sword::default();
        let mut peak = [0f32; 6];
        let mut lost = None;
        let mut last = data[0];
        for (i, &hand) in data.iter().enumerate() {
            for j in 1..=2 {
                let p = Palm::from(last).at(Palm::from(hand), j as f32 * 0.5);
                s.fixed(
                    Some(Mat4::from_rotation_translation(p.orientation, p.centre)),
                    [83., 122., 141., 116.].map(|v| v * effort),
                    1. / 120.,
                    &f,
                );
                let g = s.gauge;
                if g.released {
                    lost.get_or_insert(i);
                } else {
                    for (p, v) in peak.iter_mut().zip([
                        g.slip_mm,
                        g.angle_deg,
                        g.load,
                        g.support_n,
                        g.moment_nm,
                        g.speed,
                    ]) {
                        *p = p.max(v);
                    }
                }
            }
            last = hand;
        }
        println!(
            "strength {effort} lost {lost:?} peak {peak:.2?} settled {}",
            s.gauge.resting
        );
    }
}

#[test]
fn a_hand_that_lets_go_in_a_step_of_no_length_lets_go_of_it_at_rest() {
    let mut sword = Sword::default();
    let at = |x: f32| Rigid {
        rotation: glam::Quat::from_rotation_y(x),
        offset: Vec3::X * x,
    };
    sword.take([at(0.2), at(0.1)], 0.);
    let place = sword.placement();
    assert!(place.offset.is_finite() && place.rotation.is_finite());
    assert!(place.offset.distance(at(0.2).offset) < 0.5);
    assert_eq!(sword.body().unwrap().velocity, Vec3::ZERO);
}
