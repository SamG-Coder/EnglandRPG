use super::*;
use crate::people::{Locomotion, tests::level};
use std::{
    f32::consts::{PI, TAU},
    ops::Range,
    path::PathBuf,
};

/// The floors of the houses are level, each at a height of its own.
fn floor(seat: &Seat) -> f32 {
    match seat.house.as_str() {
        "west-4" => -0.5,
        "west-5" => 0.,
        "west-6" => 0.65,
        house => panic!("nobody knows the floor of {house}"),
    }
}

/// He stands before the seat with his back to it.
fn before(walk: &Walk, seat: &Seat) -> Frame {
    let front = Vec2::from(seat.front);
    let feet = Vec2::from(seat.feet).extend(floor(seat));
    let mut gait = Locomotion::new(feet, front.x.atan2(-front.y));
    for _ in 0..30 {
        gait.step(walk, feet, 1. / 60., |_| feet.z);
    }
    gait.step(walk, feet, 1. / 60., |_| feet.z).frame
}

fn at(walk: &Walk, seat: &Seat, stood: &Frame, [down, laid, asleep]: [f32; 3]) -> Frame {
    let mut frame = stood.clone();
    let how = Posture { down, laid, asleep };
    walk.rest(&mut frame, seat, how);
    frame
}

/// All that he does with a seat, from standing to sleep.
fn way(seat: &Seat, steps: usize) -> impl Iterator<Item = [f32; 3]> {
    let parts = if seat.bed.is_some() { 3 } else { 1 };
    (0..=parts * steps)
        .map(move |k| std::array::from_fn(|i| ((k as f32 / steps as f32) - i as f32).clamp(0., 1.)))
}

fn everybody() -> impl Iterator<Item = (Walk, &'static Seat, Frame)> {
    let men = [-0.06, 0., 0.05];
    men.into_iter().flat_map(|stature| {
        seats().iter().map(move |seat| {
            let walk = level(stature);
            let stood = before(&walk, seat);
            (walk, seat, stood)
        })
    })
}

#[test]
fn the_list_of_seats_can_be_read() {
    assert!(seats().iter().any(|s| s.bed.is_none()));
    assert!(seats().iter().any(|s| s.bed.is_some()));
}

#[test]
fn his_limbs_hold_together_and_his_feet_stay_until_he_lies_back() {
    for (walk, seat, stood) in everybody() {
        let same = at(&walk, seat, &stood, [0.; 3]);
        assert_eq!(same.joints, stood.joints);
        for how in way(seat, 60) {
            let j = at(&walk, seat, &stood, how).joints;
            for i in [0, 1] {
                let k = limb(i);
                let leg = Leg::new(side(i), walk.stature);
                let apart = |a: usize, b: usize, p: Vec3| j[a].point(p).distance(j[b].point(p));
                assert!(apart(PELVIS, k + THIGH, leg.hip) < 1e-4, "{how:?}");
                assert!(apart(k + THIGH, k + SHIN, leg.knee) < 1e-4, "{how:?}");
                assert!(apart(k + SHIN, k + FOOT, leg.ankle) < 1e-3, "{how:?}");
                if how[1] == 0. {
                    let feet = k + FOOT..=k + TOE;
                    assert_eq!(j[feet.clone()], stood.joints[feet]);
                }
            }
        }
    }
}

#[test]
fn he_comes_to_rest_on_the_seat_and_on_the_bed() {
    for (walk, seat, stood) in everybody() {
        let hips = |frame: &Frame| {
            let middle = Leg::new(1., walk.stature).hip.with_x(0.);
            frame.joint(PELVIS).point(middle)
        };
        let sat = hips(&at(&walk, seat, &stood, [1., 0., 0.]));
        assert!(sat.distance(Vec3::from(seat.at) + Vec3::Z * SEATED) < 0.004);
        if let Some(bed) = seat.bed {
            let lies = at(&walk, seat, &stood, [1., 1., 0.]);
            let place = Vec3::from(bed.hips) + Vec3::Z * LAIN;
            assert!(hips(&lies).distance(place) < 0.004);
            // His head lies on the pillow, and his feet point the other way.
            let head = lies.joint(HEAD).point(Vec3::Z * (1.62 + walk.stature));
            let along = (head - place).truncate().dot(bed.head.into());
            assert!((0.6..0.85).contains(&along), "{along}");
            let nape = lies
                .joint(HEAD)
                .point(Vec3::new(0., 0.088, 1.62 + walk.stature));
            assert!(
                (nape.z - bed.pillow).abs() < 0.02,
                "{} {}",
                nape.z,
                bed.pillow
            );
        }
    }
}

/// Mass of each part as a share of the whole, and its middle. As in
/// fall/body.rs.
fn weight(walk: &Walk, frame: &Frame) -> Vec3 {
    let h = walk.stature;
    let mut parts = vec![
        (PELVIS, 0.142, Vec3::new(0., 0.004, 0.92 + 0.7 * h)),
        (WAIST, 0.139, Vec3::new(0., 0., 1.06 + 0.74 * h)),
        (CHEST, 0.216, Vec3::new(0., 0., 1.29 + 0.87 * h)),
        (HEAD, 0.081, Vec3::new(0., -0.01, 1.62 + h)),
    ];
    for i in [0, 1] {
        let (k, leg) = (limb(i), Leg::new(side(i), h));
        let arm = Vec3::new(0.22 * side(i), 0., 1.1 + 0.67 * h);
        parts.extend([
            (k + ARM, 0.027, arm.with_z(1.26 + 0.81 * h)),
            (k + FOREARM, 0.023, arm.with_z(0.95 + 0.55 * h)),
            (k + THIGH, 0.1, leg.hip.lerp(leg.knee, 0.433)),
            (k + SHIN, 0.0465, leg.knee.lerp(leg.ankle, 0.433)),
            (k + FOOT, 0.0145, Vec3::new(leg.ankle.x, -0.04, 0.03)),
        ]);
    }
    let all: f32 = parts.iter().map(|p| p.1).sum();
    let sum = parts
        .iter()
        .map(|&(i, mass, p)| frame.joint(i).point(p) * mass);
    sum.sum::<Vec3>() / all
}

#[test]
fn his_weight_stays_over_his_feet_until_the_seat_is_near() {
    for (walk, seat, stood) in everybody() {
        let front = Vec2::from(seat.front);
        for k in 0..=100 {
            let frame = at(&walk, seat, &stood, [k as f32 / 100., 0., 0.]);
            let joints = Vec3::Z * (0.876 + 0.696 * walk.stature);
            let hips = frame.joint(PELVIS).point(joints).z;
            let over = weight(&walk, &frame).truncate() - Vec2::from(seat.feet);
            // From the edge of the heel to the ball of the foot.
            let over = over.dot(front);
            if hips - seat.at[2] > 0.20 {
                assert!((-0.07..0.12).contains(&over), "{} {k} {over}", seat.id);
            }
        }
    }
}

#[test]
fn no_posture_jumps_from_the_one_before() {
    for (walk, seat, stood) in everybody() {
        const STEPS: usize = 240;
        let mut last: Option<Frame> = None;
        for how in way(seat, STEPS) {
            let frame = at(&walk, seat, &stood, how);
            if let Some(last) = last.replace(frame.clone()) {
                for i in 0..JOINTS {
                    let p = Vec3::new(0., 0., 1.);
                    let far = frame.joints[i].point(p).distance(last.joints[i].point(p));
                    let turn = frame.joints[i]
                        .rotation
                        .angle_between(last.joints[i].rotation);
                    assert!(far < 0.03 && turn < 0.06, "{how:?} joint {i} {far} {turn}");
                }
            }
        }
    }
}

#[test]
fn no_joint_bends_further_than_is_easy() {
    for (walk, seat, stood) in everybody() {
        for how in way(seat, 60) {
            let j = at(&walk, seat, &stood, how).joints;
            let bend = |i: usize| {
                let own = j[carrier(i).unwrap()].undo().then(j[i]).rotation;
                own.angle_between(Quat::IDENTITY)
            };
            let limbs = [0, 1].into_iter().flat_map(|i| {
                [
                    (ARM, 1.3),
                    (FOREARM, 2.3),
                    (HAND, 0.95),
                    (THIGH, 2.1),
                    (SHIN, 2.1),
                    (FOOT, 0.7),
                ]
                .map(|(part, most)| (limb(i) + part, most))
            });
            let trunk = [(WAIST, 0.45), (CHEST, 0.42), (NECK, 0.45), (HEAD, 0.45)];
            for (i, most) in trunk.into_iter().chain(limbs) {
                assert!(bend(i) < most, "{how:?} joint {i} bends {}", bend(i));
            }
        }
    }
}

/// The flesh of a thigh and of his buttocks behind it, as spheres along the
/// line from the hip to the knee.
fn flesh(hip: Vec3, knee: Vec3, radius: f32) -> impl Iterator<Item = Vec3> {
    (0..=40).flat_map(move |k| {
        let middle = hip.lerp(knee, k as f32 / 40.);
        (0..24 * 12).map(move |n| {
            let around = Quat::from_rotation_z((n % 24) as f32 / 24. * TAU);
            let down = Quat::from_rotation_y((n / 24) as f32 / 12. * PI);
            middle + around * (down * Vec3::Z) * radius
        })
    })
}

#[test]
fn the_seat_presses_flesh_and_clothes_flat_and_keeps_their_order() {
    let hip = Vec3::new(0.02, 0.36, 0.46);
    let top = Top {
        height: 0.36,
        front: Vec2::NEG_Y,
        edge: -0.22,
    };
    // His knees at the height of the hips, lower, and drawn up.
    for knee in [[0.02, -0.03, 0.47], [0.02, -0.02, 0.38], [0.02, 0.08, 0.74]] {
        let knee = Vec3::from(knee);
        let press = Press::new(hip, knee, top).unwrap();
        let pairs = flesh(hip, knee, 0.13).zip(flesh(hip, knee, 0.15));
        for (inner, outer) in pairs {
            let [a, b] = [inner, outer].map(|p| press.point(p));
            // Skin and cloth lie on the seat and not in it, up to its edge.
            if inner.y.min(outer.y) > 0.22 {
                assert!(a.z > top.height - 0.001, "{knee} {inner} {a}");
                assert!(b.z > top.height - 0.001, "{knee} {outer} {b}");
            } else if inner.y < 0.07 {
                assert_eq!(a, inner);
            }
            // Nobody moves to the side, and what is above stays above.
            assert_eq!(a.truncate(), inner.truncate());
            let above = press.point(inner + Vec3::Z * 0.002);
            assert!(above.z > a.z, "{inner} {a} {above}");
        }
    }
}

#[test]
fn a_man_who_stands_has_no_seat_below_his_thighs() {
    let hip = Vec3::new(0., 0., 0.9);
    let top = Top {
        height: 0.4,
        front: Vec2::NEG_Y,
        edge: 0.1,
    };
    for knee in [hip - Vec3::Z * 0.4, hip - Vec3::new(0., 0.2, 0.35)] {
        assert!(Press::new(hip, knee, top).is_none());
    }
}

/// How high these triangles are above a place.
fn heights(all: impl Iterator<Item = [Vec3; 3]>, at: Vec2) -> impl Iterator<Item = f32> {
    all.filter_map(move |[a, b, c]| {
        let [u, v, w] = [b - a, c - a, at.extend(0.) - a].map(Vec3::truncate);
        let all = u.perp_dot(v);
        let [s, t] = [w.perp_dot(v) / all, u.perp_dot(w) / all];
        (all != 0. && s >= 0. && t >= 0. && s + t <= 1.)
            .then_some(a.z + s * (b.z - a.z) + t * (c.z - a.z))
    })
}

fn triangles(scene: &crate::scene::Scene, part: Range<usize>) -> impl Iterator<Item = [Vec3; 3]> {
    let corners = scene.indices[3 * part.start..3 * part.end].chunks_exact(3);
    corners.map(|t| [0, 1, 2].map(|k| scene.vertices[t[k] as usize].position.truncate()))
}

/// The highest point of a part of the scene above a place.
fn surface(scene: &crate::scene::Scene, name: &str, at: Vec2) -> Option<f32> {
    let part = scene.parts.iter().find(|p| p.name == name)?;
    let first = part.first as usize;
    let all = triangles(scene, first..first + part.count as usize);
    heights(all, at).max_by(f32::total_cmp)
}

#[test]
#[ignore = "needs the prepared village"]
fn every_seat_of_the_list_is_where_its_furniture_stands() {
    let name = std::env::var_os("ENGLANDRPG_SITE")
        .map_or_else(|| PathBuf::from("out/holding/village.json"), PathBuf::from);
    let scene = crate::scene::Scene::load(&name).unwrap();
    let ground = crate::footing::Footing::new(&scene).unwrap();
    for seat in seats() {
        let mut places = vec![Vec3::from(seat.at)];
        places.extend(seat.bed.map(|bed| Vec3::from(bed.hips)));
        let front = Vec2::from(seat.front).extend(0.) * seat.edge;
        assert!(surface(&scene, &seat.part, (places[0] + 0.7 * front).truncate()).is_some());
        assert!(surface(&scene, &seat.part, (places[0] + 1.4 * front).truncate()).is_none());
        for at in places {
            // A cover has folds. He rests on them and not between them.
            let around = (0..81).map(|n| Vec2::new((n % 9) as f32 - 4., (n / 9) as f32 - 4.));
            let tops: Vec<_> = around
                .filter_map(|d| surface(&scene, &seat.part, at.truncate() + 0.025 * d))
                .collect();
            let mean = tops.iter().sum::<f32>() / tops.len() as f32;
            let most = tops.iter().fold(0f32, |a, &b| a.max(b));
            assert!(
                (mean - 0.005..most + 0.005).contains(&at.z),
                "{} {at} {mean} {most}",
                seat.id
            );
        }
        // Head and heels lie on the bed as well.
        if let Some(bed) = seat.bed {
            let (hips, head) = (Vec3::from(bed.hips).truncate(), Vec2::from(bed.head));
            let leg = Leg::new(1., 0.);
            let ankles = hips - LONG * (leg.a + leg.b) * head;
            let right = APART * head.perp();
            let [a, b] = bed.heels;
            for (at, z) in [
                (hips + 0.75 * head, bed.pillow),
                (ankles + right, a),
                (ankles - right, b),
            ] {
                let top = surface(&scene, &seat.part, at).unwrap();
                assert!((top - z).abs() < 0.02, "{} {at} {top} {z}", seat.id);
            }
        }
        let feet = Vec2::from(seat.feet);
        assert!(ground.clear(feet), "{} has no room", seat.id);
        assert!((ground.ground_height(feet) - floor(seat)).abs() < 0.01);
        // He can come from the front or from one side.
        let front = Vec2::from(seat.front);
        let comes = |way: Vec2| {
            let from = feet + 0.56 * way;
            let end = ground.step(from.extend(0.), (feet - from).extend(0.));
            ground.clear(from) && end.truncate().distance(feet) < 0.01
        };
        let ways = [front, front.perp(), -front.perp()];
        assert!(ways.into_iter().any(comes), "nobody gets to {}", seat.id);
        // His sword lies on the floor and not in a leg or a board: pommel,
        // both ends of the cross and the scabbard down to its end.
        let [hilt, point] = seat.sword.map(Vec2::from);
        let along = (point - hilt).normalize();
        let lies = (-2..18).map(|n| 0.05 * n as f32 * along);
        let cross = [-0.1, 0.1].map(|across| 0.06 * along + across * along.perp());
        let close = |t: &[Vec3; 3]| t.iter().any(|p| p.truncate().distance(hilt) < 1.5);
        let near: Vec<_> = (triangles(&scene, 0..scene.indices.len() / 3))
            .filter(close)
            .collect();
        for at in lies.chain(cross).map(|d| hilt + d) {
            let low = ground.ground_height(at);
            let tops = heights(near.iter().copied(), at).filter(|z| *z < low + 0.5);
            let high = tops.fold(low, f32::max) - low;
            assert!(high < 0.03, "{} {at}: {high:.3}", seat.id);
        }
    }
}
