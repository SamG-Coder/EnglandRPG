use super::*;
use crate::people::{
    sword::WeaponArm,
    tests::{crowding, level},
};

#[test]
fn a_spring_does_not_depend_on_how_time_is_cut_up() {
    let run = |parts: usize| {
        let mut s = Some(Spring::follow(None, [0.3_f32, -1.], 14., 0.86, 0.));
        for (goal, seconds) in [([1., 0.], 0.2), ([-0.5, 0.4], 0.5), ([0.2, 0.2], 0.1)] {
            for _ in 0..parts {
                s = Some(Spring::follow(s, goal, 14., 0.86, seconds / parts as f32));
            }
        }
        s.unwrap()
    };
    let whole = run(1);
    for parts in [2, 5, 60] {
        let s = run(parts);
        for k in 0..2 {
            assert!((s.at[k] - whole.at[k]).abs() < 1e-5);
            assert!((s.speed[k] - whole.speed[k]).abs() < 1e-3);
        }
    }
}

/// A man on guard with another one going round him. He is hit after three
/// seconds and loses the use of his empty arm after eight.
fn guard(seconds: usize, mut see: impl FnMut(f32, &Frame, Vec3)) {
    let mut walk = level(0.0146);
    walk.spread = 0.055;
    let mut state = WeaponArm::default();
    for tick in 0..=120 * seconds {
        let time = tick as f32 / 120.;
        let mut frame = walk.sample(0.);
        frame.time = time;
        let angle = 0.7 * (0.9 * time).sin();
        let eyes = Vec3::new(1.6 * angle.sin(), -1.6 * angle.cos(), 1.66);
        state.poise.watch = Some([eyes, eyes - Vec3::Z * 0.25, eyes - Vec3::Z * 0.4]);
        state.poise.strain = Strain {
            effort: (time / 8.).min(0.8),
            hurt: 0.,
            stagger: if time < 3. { 0. } else { (3.3 - time).max(0.) },
            lame: if time < 8. { 0. } else { 1. },
        };
        let dt = if tick == 0 { 0. } else { 1. / 120. };
        walk.prepare_weapon(&mut frame, Guard::READY, &mut state, dt, [1.; 5]);
        see(time, &frame, eyes);
    }
}

#[test]
fn the_eyes_hold_the_other_man_and_nothing_snaps() {
    let mut last: Option<[Quat; 3]> = None;
    guard(12, |time, f, other| {
        let j = &f.joints;
        let eye = f.root + j[HEAD].point(Vec3::new(0., -0.095, 1.6146));
        let [aim, gaze] =
            [other - eye, j[EYE].rotation * Vec3::NEG_Y].map(|v| v.truncate().normalize());
        assert!(
            time < 0.5 || aim.angle_to(gaze).abs() < 0.10,
            "looks past him at {time}"
        );
        let now = [HEAD, limb(1) + ARM, limb(1) + HAND].map(|k| j[k].rotation);
        for (a, b) in now.iter().zip(last.unwrap_or(now)) {
            assert!(a.angle_between(b) < 0.09, "jumped at {time}");
        }
        last = Some(now);
    });
}

#[test]
fn a_useless_arm_hangs_beside_him() {
    let mut rig = level(0.0146);
    rig.spread = 0.055;
    guard(12, |time, f, _| {
        let j = &f.joints;
        let arm = &j[limb(1)..];
        let palm = f.root + arm[HAND].point(Vec3::new(0.232, -0.037, 0.75));
        if time < 8. {
            assert!(palm.z > 0.87, "dropped his guard at {time}");
        } else if time > 9. {
            assert!(palm.z < 0.82, "still held up at {time}, {palm}");
            let near = crowding(&rig, f, 1);
            assert!(near > -40., "stands off by {near} mm at {time}");
        }
        if time > 8. {
            let near = crowding(&rig, f, 1);
            assert!(near < 4., "{near} mm too near at {time}");
        }
    });
}

#[test]
fn the_same_fight_always_shows_the_same_man() {
    let run = || {
        let mut poses = vec![];
        guard(5, |_, f, _| poses.push(f.joints));
        poses
    };
    assert_eq!(run(), run());
}
