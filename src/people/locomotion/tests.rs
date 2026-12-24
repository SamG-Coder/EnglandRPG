use super::*;
use crate::people::tests::crowding;

mod angles;
mod hips;
mod turns;

fn level() -> Walk {
    let mut walk = super::super::tests::level(0.0146);
    walk.sole_z = -0.0205;
    walk.spread = 0.055;
    walk
}

#[test]
fn live_pose_uses_world_placement_and_freezes_at_zero_dt() {
    let rig = level();
    let p = Vec3::new(2., 7., -0.8);
    let mut actor = Locomotion::new(p, 0.5);
    let start = actor.step(&rig, p, 0., |_| p.z).frame;
    assert!(start.root.truncate().abs_diff_eq(p.truncate(), 1e-5));
    assert!((start.root.z - p.z + rig.sole_z).abs() < 0.002);
    assert!(start.facing.is_some());
    let [left, right] = start.foot_centres();
    let expected = Quat::from_rotation_z(0.5) * Vec3::X * 0.174;
    assert!((left - right).abs_diff_eq(expected, 1e-5));
    let pause = actor.step(&rig, p, 0., |_| p.z);
    assert_eq!(start.joints, pause.frame.joints);
    assert_eq!(start.time, pause.frame.time);
    assert!(pause.landing.is_none());
}

fn check_legs(frame: &Frame, h: f32) {
    for i in 0..2 {
        let chain = &frame.joints[limb(i)..];
        let hip = Vec3::new(0.087 * side(i), 0.004, 0.876 + 0.696 * h);
        let knee = Vec3::new(0.086 * side(i), -0.015, 0.482 + 0.414 * h);
        let ankle = Vec3::new(0.087 * side(i), 0.006, 0.069);
        for (a, b, pivot) in [
            (frame.joints[PELVIS], chain[THIGH], hip),
            (chain[THIGH], chain[SHIN], knee),
            (chain[SHIN], chain[FOOT], ankle),
        ] {
            let gap = a.point(pivot).distance(b.point(pivot));
            assert!(gap < 2e-5, "{gap} at {:?}, t={}", pivot, frame.time);
        }
    }
}

#[test]
fn walk_rolls_over_a_fixed_sole_and_running_has_flight_at_every_rate() {
    let rig = level();
    for hz in [24, 60, 144, 240] {
        for speed in [1.85, 4.] {
            let dt = 1. / hz as f32;
            let mut actor = Locomotion::new(Vec3::ZERO, 0.);
            let mut previous = [[Vec3::Z; 3]; 2];
            let mut impacts = Vec::new();
            let mut double = 0;
            let mut flight = 0;
            for tick in 1..=hz * 4 {
                let p = Vec3::NEG_Y * (speed * tick as f32 * dt);
                let motion = actor.step(&rig, p, dt, |_| 0.);
                let f = &motion.frame;
                check_legs(f, rig.stature);
                let mut loaded = 0;
                for (i, last) in previous.iter_mut().enumerate() {
                    let point = |bone: usize, y| {
                        let sole = Vec3::new(side(i) * 0.087, y, rig.sole_z);
                        f.placement(false)
                            .transform_point3(f.joints[limb(i) + bone].point(sole))
                    };
                    // Heel, ball of the toes and their tip.
                    let probes = [point(FOOT, 0.069), point(TOE, -0.157), point(TOE, -0.205)];
                    for (a, b) in probes.iter().zip(last.iter()) {
                        assert!(a.z > -1e-5);
                        if a.z < 1e-7 && b.z < 1e-7 {
                            assert!(
                                a.distance(*b) < 0.001,
                                "plant slid at {hz} Hz, {speed} m/s, {tick} {b:?} -> {a:?}"
                            );
                        }
                    }
                    *last = probes;
                    let contact = probes.iter().any(|v| v.z < 1e-5);
                    if motion.landing == Some(1 - i) {
                        assert!(contact);
                        impacts.push(i);
                    }
                    loaded += usize::from(contact);
                }
                if tick > hz {
                    double += usize::from(loaded == 2);
                    flight += usize::from(loaded == 0);
                }
            }
            assert!(impacts.windows(2).all(|pair| pair[0] != pair[1]));
            if speed < 2. {
                assert!((9..=11).contains(&impacts.len()));
                assert!(double > 0 && flight == 0);
            } else {
                assert!((12..=14).contains(&impacts.len()));
                assert!(double == 0 && flight > 0);
            }
        }
    }
}

#[test]
fn braking_finishes_the_last_stride_without_extra_standing_impacts() {
    let rig = level();
    for hz in [24, 38, 60, 120, 165] {
        let dt = 1. / hz as f32;
        for speed in [1.85, 4.] {
            let mut landed = false;
            // Stop at different phases, including just after toe-off.
            for stop in 0..12 {
                let mut actor = Locomotion::new(Vec3::ZERO, 0.);
                let mut root = Vec3::ZERO;
                for _ in 0..hz + stop * hz / 24 {
                    root.y -= speed * dt;
                    actor.step(&rig, root, dt, |_| 0.);
                }
                for tick in 1..=hz {
                    let motion = actor.step(&rig, root, dt, |_| 0.);
                    if motion.landing.is_some() {
                        assert!(tick as f32 * dt <= 0.22 + dt);
                        landed = true;
                    }
                }
            }
            assert!(landed, "missing last stride at {speed} m/s, {hz} Hz");
        }
    }
}

#[test]
fn turn_across_a_slope_keeps_shoes_apart_then_settles_at_a_wall() {
    let ground = |xy: Vec2| 0.085 * xy.y - 0.06 * xy.x;
    let rig = level();
    for hz in [30, 60, 120] {
        let dt = 1. / hz as f32;
        let mut actor = Locomotion::new(Vec3::ZERO, 0.);
        let mut xy = Vec2::ZERO;
        let mut velocity = Vec2::ZERO;
        for tick in 0..hz * 6 {
            let t = tick as f32 * dt;
            let desired = if t < 1.0 {
                Vec2::NEG_Y * 1.85
            } else if t < 2.25 {
                Vec2::NEG_Y * 4.
            } else if t < 2.9 {
                Vec2::X * 1.85
            } else {
                Vec2::NEG_X * 1.85
            };
            // As hard as he brakes from a run.
            velocity += (desired - velocity).clamp_length_max(8. * dt);
            if t < 4. {
                xy += velocity * dt;
            }
            let origin = xy.extend(ground(xy));
            let motion = actor.step(&rig, origin, dt, ground);
            let f = &motion.frame;
            check_legs(f, rig.stature);
            // Sent back at once he goes backwards until he has turned round.
            let low = f.root.z - origin.z;
            assert!(low.abs() < 0.18, "{low} at {t} s, {hz} Hz");
            let boot = |i| {
                let foot = f.joints[limb(i) + FOOT];
                [0.028, -0.065, -0.135].map(|y| foot.point(Vec3::new(0.087 * side(i), y, 0.024)))
            };
            for a in boot(0) {
                for b in boot(1) {
                    assert!(a.distance(b) > 0.08, "shoes crossed at {t} s, {hz} Hz");
                }
            }
            if t >= 5. {
                assert!(motion.landing.is_none());
                assert!(f.root.truncate().distance(xy) < 1e-4);
                assert!((f.facing.unwrap() * Vec3::NEG_Y).dot(Vec3::NEG_X) > 0.99);
                for foot in f.foot_centres() {
                    assert!(foot.truncate().distance(xy) < 0.11);
                }
            }
        }
    }
}

/// Two seconds of standing, then walking, running, two turns and a stop on
/// a slope. The speed only changes on sixths of a second, where every
/// display rate below has a frame.
#[test]
fn every_display_rate_draws_the_same_man() {
    let ground = |xy: Vec2| 0.085 * xy.y - 0.06 * xy.x;
    let rig = level();
    let speed = |sixth: usize| match sixth {
        12..24 => Vec2::NEG_Y * 1.85,
        24..36 => Vec2::NEG_Y * 4.,
        36..42 => Vec2::X * 1.85,
        42..51 => Vec2::NEG_X * 1.85,
        _ => Vec2::ZERO,
    };
    let run = |hz: usize, guard: bool| {
        let dt = 1. / hz as f32;
        let mut actor = Locomotion::new(Vec3::ZERO, 0.);
        let mut poses = vec![];
        let mut landings = vec![];
        let mut from = Vec2::ZERO;
        for sixth in 0..72 {
            if guard {
                actor.face(Vec2::from_angle(-1.6 + 0.02 * sixth as f32));
            }
            let to = from + speed(sixth) / 6.;
            let n = hz / 6;
            let mut last = None;
            for i in 1..=n {
                let xy = from.lerp(to, i as f32 / n as f32);
                let motion = actor.step(&rig, xy.extend(ground(xy)), dt, ground);
                landings.extend(motion.landing.map(|foot| (sixth, foot)));
                last = Some(motion.frame);
            }
            poses.push(last.unwrap());
            from = to;
        }
        (poses, landings)
    };
    for guard in [false, true] {
        let (base, steps) = run(120, guard);
        assert!(steps.len() > 8);
        for hz in [30, 60, 90, 144, 240] {
            let (poses, landings) = run(hz, guard);
            // On guard two quick steps can end within one picture, and a
            // picture reports only the last. The poses below still agree.
            assert!(guard || landings == steps, "footfalls differ at {hz} Hz");
            for (sixth, (a, b)) in base.iter().zip(&poses).enumerate() {
                assert_eq!(a.time, b.time);
                // Compare a point 30 cm from every joint, in the world. The
                // differences left come from the rounding of the route.
                for (k, (p, q)) in a.joints.iter().zip(&b.joints).enumerate() {
                    let probe = Vec3::new(0.1, -0.1, 1.1);
                    let p = a.placement(false).transform_point3(p.point(probe));
                    let q = b.placement(false).transform_point3(q.point(probe));
                    let off = p.distance(q);
                    assert!(
                        off < 0.001,
                        "joint {k} is {off} m off at {hz} Hz, sixth {sixth}"
                    );
                }
            }
        }
    }
}

#[test]
fn a_minute_of_standing_lives_over_fixed_soles() {
    let ground = |xy: Vec2| 0.05 * xy.y - 0.04 * xy.x;
    let rig = level();
    let dt = 1. / 60.;
    let mut actor = Locomotion::new(Vec3::ZERO, 0.4);
    let mut soles: Option<[Vec3; 4]> = None;
    let mut track: Vec<[Vec3; 5]> = vec![];
    for tick in 0..60 * 60 {
        let motion = actor.step(&rig, Vec3::ZERO, if tick == 0 { 0. } else { dt }, ground);
        assert!(motion.landing.is_none());
        let f = &motion.frame;
        check_legs(f, rig.stature);
        let world = f.placement(false);
        let at = |joint: usize, p: Vec3| world.transform_point3(f.joints[joint].point(p));
        let sole = |i: usize, bone: usize, y: f32| {
            at(limb(i) + bone, Vec3::new(0.087 * side(i), y, rig.sole_z))
        };
        let now = [
            sole(0, FOOT, 0.069),
            sole(0, TOE, -0.157),
            sole(1, FOOT, 0.069),
            sole(1, TOE, -0.157),
        ];
        let first = *soles.get_or_insert(now);
        for (a, b) in now.iter().zip(first) {
            assert!(a.distance(b) < 2e-5, "a boot slid while he stood");
        }
        assert!(
            (f.joints[HEAD].rotation * Vec3::Z).z > 0.95,
            "head not level"
        );
        let h = rig.stature;
        let palm = |i: usize| at(limb(i) + HAND, Vec3::new(0.232 * side(i), -0.037, 0.743));
        track.push([
            at(PELVIS, Vec3::Z * (0.876 + 0.696 * h)),
            at(CHEST, Vec3::new(0., -0.12, 1.3)),
            at(HEAD, Vec3::new(0., -0.095, 1.6 + h)),
            palm(0),
            palm(1),
        ]);
    }
    // His weight goes from one foot to the other.
    let across = Quat::from_rotation_z(0.4) * Vec3::X;
    let side: Vec<f32> = track.iter().map(|p| p[0].dot(across)).collect();
    let [low, high] = side
        .iter()
        .fold([f32::MAX, f32::MIN], |[a, b], &x| [a.min(x), b.max(x)]);
    assert!(low < -0.025 && high > 0.025, "hips from {low} to {high}");
    // Nothing freezes for a second, and nothing jerks.
    for (k, w) in track.windows(60).enumerate() {
        let moved: f32 = w.windows(2).map(|p| p[0][1].distance(p[1][1])).sum();
        assert!(moved > 0.0012, "a mannequin at {k}");
    }
    for (k, w) in track.windows(3).enumerate() {
        for (n, ((a, b), c)) in w[0].iter().zip(w[1]).zip(w[2]).enumerate() {
            let jolt = (*a - 2. * b + c).length() / (dt * dt);
            assert!(jolt < 3., "point {n} jolts by {jolt} m/s2 at {k}");
        }
    }
    // No stretch of ten seconds comes back.
    for lag in 120..track.len() - 600 {
        let apart = (0..600)
            .step_by(30)
            .map(|k| {
                track[k][0].distance(track[k + lag][0]) + track[k][3].distance(track[k + lag][3])
            })
            .fold(0., f32::max);
        assert!(apart > 0.006, "loops after {} s", lag as f32 * dt);
    }
}

#[test]
fn both_hands_stay_clear_of_the_skirts() {
    // Each man with the spread that his own clothes need.
    for (height, spread) in [(0.0146, 0.055), (-0.0354, 0.098)] {
        let mut rig = super::super::tests::level(height);
        rig.spread = spread;
        let check = |f: &Frame, doing: &str| {
            for i in 0..2 {
                let short = crowding(&rig, f, i);
                assert!(short < 4., "{doing}, hand {i} is {short} mm too near");
            }
        };
        for tick in 0..360 {
            check(&rig.sample(tick as f32 / 60.), "on his route");
        }
        let mut actor = Locomotion::new(Vec3::ZERO, 0.);
        let (mut feet, mut velocity) = (Vec3::ZERO, Vec2::ZERO);
        for tick in 0..45 * 60 {
            let (doing, wanted) = match tick / 60 {
                0..25 => ("standing", Vec2::ZERO),
                25..28 => ("walking", Vec2::NEG_Y * 1.85),
                28..32 => ("running", Vec2::NEG_Y * 4.),
                32..35 => ("after the run", Vec2::ZERO),
                35..38 => ("turning", Vec2::new(1.6, 0.9)),
                _ => ("at rest again", Vec2::ZERO),
            };
            velocity += (wanted - velocity).clamp_length_max(0.4);
            feet += (velocity / 60.).extend(0.);
            check(&actor.step(&rig, feet, 1. / 60., |_| 0.).frame, doing);
        }
    }
}

#[test]
fn reset_and_teleport_forget_ground_anchors_without_rewinding_cloth() {
    let rig = level();
    let mut actor = Locomotion::new(Vec3::ZERO, 0.);
    let start = actor.step(&rig, Vec3::NEG_Y * 0.15, 0.05, |_| 0.);
    let p = Vec3::new(-20., 3., 1.5);
    actor.reset(p, -0.7);
    let cut = actor.step(&rig, p, 0., |_| p.z);
    assert!(cut.frame.time >= start.frame.time + 0.24);
    assert!(cut.landing.is_none());
    assert!(cut.frame.root.truncate().abs_diff_eq(p.truncate(), 1e-5));
    let jump = actor.step(&rig, Vec3::ZERO, 0.01, |_| 0.);
    assert!(jump.frame.time >= cut.frame.time + 0.24);
    assert!(jump.landing.is_none());
    assert!(jump.frame.root.truncate().length() < 1e-5);
    assert_eq!(jump.frame.facing, cut.frame.facing);
}

#[test]
fn running_does_not_turn_the_toe_box_or_knee_inside_out() {
    use crate::people::{Region, weights};

    let rig = level();
    let mut actor = Locomotion::new(Vec3::ZERO, 0.);
    let mut bend = 0_f32;
    let mut push = 0_f32;
    let grade = 0.25;
    for tick in 0..300 {
        let d = tick as f32 * 4. / 120.;
        let p = Vec3::new(0., -d, d * grade);
        let f = actor.step(&rig, p, 1. / 120., |xy| -xy.y * grade).frame;
        let palette = f.joints.map(Rigid::dual);
        let deform = |q| {
            weights(q, &rig, Region::Lower, None)
                .resolve(&palette)
                .point(q)
        };
        for i in 0..2 {
            let j = &f.joints[limb(i)..];
            bend = bend.max(j[THIGH].rotation.angle_between(j[SHIN].rotation));
            push = push.max(j[FOOT].rotation.angle_between(j[TOE].rotation));
            // One-millimetre probes on the boot upper, inside seam and
            // back of the knee. An inverted volume folds through the skin.
            for p in [
                Vec3::new(0.083, -0.133, 0.046),
                Vec3::new(0.017, -0.035, 0.581),
                Vec3::new(0.032, 0.067, 0.534),
            ] {
                let p = p * Vec3::new(side(i), 1., 1.);
                let [x, y, z] = [Vec3::X, Vec3::Y, Vec3::Z].map(|axis| {
                    let step = 0.0005 * axis;
                    deform(p + step) - deform(p - step)
                });
                assert!(x.dot(y.cross(z)) > 0., "inverted at {p:?} on tick {tick}");
            }
        }
    }
    assert!(bend.to_degrees() > 95.);
    assert!(push.to_degrees() > 45.);
}

/// Below a run one boot always carries him, whenever he sets off, turns
/// back or stops. In a fight that is several times a second.
#[test]
fn one_boot_stays_down_through_every_change_of_mind() {
    let rig = level();
    let mut worst = (0f32, 0);
    for trial in 0..48u32 {
        let mut seed = trial.wrapping_mul(2654435761).wrapping_add(97);
        let mut chance = move || {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            (seed >> 8) as f32 / 16777216.
        };
        let mut gait = Locomotion::new(Vec3::ZERO, 0.);
        let mut at = Vec3::ZERO;
        let (mut velocity, mut facing, mut left) = (Vec2::ZERO, Vec2::NEG_Y, 0.);
        for _ in 0..1200 {
            if left <= 0. {
                left = 0.04 + 0.5 * chance();
                let speed = if chance() < 0.4 { 0. } else { chance() * 1.85 };
                velocity = Vec2::from_angle(TAU * chance()) * speed;
                facing = Vec2::from_angle(0.5 * (chance() - 0.5)).rotate(facing);
            }
            left -= 1. / 120.;
            at += (velocity / 120.).extend(0.);
            gait.face(facing);
            let frame = gait.step(&rig, at, 1. / 120., |_| 0.).frame;
            let lowest = rig
                .stance(&frame)
                .feet
                .iter()
                .flat_map(|s| [s.heel[0], s.heel[1], s.ball, s.toe[0], s.toe[1]])
                .map(|p| p.z)
                .fold(f32::MAX, f32::min);
            if lowest > worst.0 {
                worst = (lowest, trial);
            }
        }
    }
    assert!(
        worst.0 < 0.008,
        "both boots {:.0} mm up in {}",
        worst.0 * 1e3,
        worst.1
    );
}
