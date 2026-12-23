use super::*;
use crate::people::{Recorded, tests::level};
use glam::Vec2;

const ALL: [Food; 3] = [Food::Loaf, Food::Cheese, Food::Cup];
/// William, Nicholas, and a small and a tall man.
const MEN: [f32; 4] = [0.0146, -0.0114, -0.05, 0.06];

/// What the joints of his right arm do, in degrees: elbow, roll of the
/// forearm, wrist to the little finger, wrist to the palm. And where his elbow
/// is.
fn joints(walk: &Walk, frame: &Frame) -> ([f32; 4], Vec3) {
    let undo = walk.arm_bind(0).undo();
    let arm = limb(0);
    let [upper, fore, hand] = [ARM, FOREARM, HAND].map(|k| frame.joints[arm + k].then(undo));
    let [shoulder, elbow, wrist] = walk.right_arm();
    let s = frame.joints[arm + CLAVICLE].point(shoulder);
    assert!(s.distance(upper.point(shoulder)) < 1e-4, "his arm is off");
    assert!(
        upper.point(elbow).distance(fore.point(elbow)) < 1e-4,
        "his elbow is apart"
    );
    assert!(
        fore.point(wrist).distance(hand.point(wrist)) < 1e-4,
        "his wrist is apart"
    );
    let axis = (wrist - elbow).normalize();
    let twist = |q: Quat, axis: Vec3| {
        let turn = 2. * q.xyz().dot(axis).atan2(q.w);
        (turn + PI).rem_euclid(TAU) - PI
    };
    // The forearm has 0.72 of the roll in it, and the elbow bends about X.
    let bent = upper.rotation.conjugate() * fore.rotation;
    let hinged = bent * axis;
    let bend = (hinged.y.atan2(-hinged.z) - axis.y.atan2(-axis.z)).rem_euclid(TAU);
    let bend = if bend > PI { TAU - bend } else { bend };
    let rolled = Quat::from_rotation_x(bend) * bent;
    let roll = twist(rolled, axis) / 0.72;
    let whole = upper.rotation * Quat::from_rotation_x(-bend) * Quat::from_axis_angle(axis, roll);
    let rest = whole.conjugate() * hand.rotation;
    let [side, flex] = [PALM, ACROSS].map(|a| twist(rest, a.normalize()).to_degrees());
    (
        [bend.to_degrees(), roll.to_degrees(), side + 15.6, flex],
        upper.point(elbow),
    )
}

fn stands(h: f32) -> (Walk, Frame) {
    let walk = level(h);
    let frame = walk.sample(0.);
    (walk, frame)
}

/// With the food at his lips for this bite.
fn at_mouth(food: Food, bite: usize, at: f32) -> Eating {
    Eating {
        reach: 1.,
        lift: 1.,
        near: 1.,
        bite,
        at,
        out: food.pushed(bite),
        holds: 1.,
        ..Eating::default()
    }
}

#[test]
fn neither_wrist_nor_elbow_is_bent_further_than_is_easy() {
    for h in MEN {
        let walk = level(h);
        let check = |food: Food, how: Eating| {
            let mut frame = walk.sample(0.);
            walk.eat(&mut frame, food, &how);
            let ([bend, roll, side, flex], elbow) = joints(&walk, &frame);
            let told = format!("{h} {food:?} {how:?}: {bend} {roll} {side} {flex} {elbow}");
            assert!((60. ..138.).contains(&bend), "elbow: {told}");
            assert!(roll.abs() < 45., "forearm: {told}");
            // It goes 20 degrees to the thumb and 35 to the little finger.
            assert!((-16. ..24.).contains(&side), "wrist to the side: {told}");
            assert!((-30. ..25.).contains(&flex), "wrist: {told}");
            // His ribs are 13 cm from the middle there, with his clothes.
            let clear = Vec2::new(elbow.x / 0.20, elbow.y / 0.19).length();
            assert!(clear > 1.1, "ribs: {told}");
            let shoulder = walk.right_arm()[0].z;
            assert!(elbow.z < shoulder, "too high: {told}");
        };
        for food in ALL {
            for lift in [0., 0.25, 0.5, 0.75, 1.] {
                let (reach, holds) = (1., 1.);
                check(
                    food,
                    Eating {
                        reach,
                        lift,
                        holds,
                        ..Eating::default()
                    },
                );
            }
            for bite in 0..food.bites() {
                let time = if food == Food::Cup { DRINKING } else { BITING };
                for k in 0..=4 {
                    let part = k as f32 / 4.;
                    let there = at_mouth(food, bite, time * part);
                    check(food, there);
                    check(
                        food,
                        Eating {
                            at: 0.,
                            near: part,
                            ..there
                        },
                    );
                }
            }
        }
    }
}

#[test]
fn no_ale_runs_out_on_the_way_to_his_mouth() {
    for h in MEN {
        // He bends forward and turns, as on a stool.
        for bent in [0., 0.25] {
            for bite in 0..DRAUGHTS {
                for k in 0..=20 {
                    let (walk, mut frame) = stands(h);
                    let turn = Quat::from_rotation_z(0.4) * Quat::from_rotation_x(bent);
                    let bow = Rigid::about(Vec3::Z * (1. + h), turn);
                    for joint in &mut frame.joints {
                        *joint = bow.then(*joint);
                    }
                    let way = k as f32 / 10.;
                    let how = Eating {
                        lift: way.min(1.),
                        near: (way - 1.).max(0.),
                        ..at_mouth(Food::Cup, bite, 0.)
                    };
                    let cup = walk.eat(&mut frame, Food::Cup, &how).food;
                    let lean = cup.transform_vector3(Vec3::Z).angle_between(Vec3::Z);
                    let rim = ale::reaches(how.left());
                    assert!(lean < rim, "{h} {bent} {how:?}: {lean} of {rim}");
                }
            }
        }
    }
}

#[test]
fn every_bite_and_every_draught_is_at_his_lips() {
    for h in MEN {
        for food in ALL {
            for bite in 0..food.bites() {
                let (walk, mut frame) = stands(h);
                let how = at_mouth(food, bite, 0.);
                let served = walk.eat(&mut frame, food, &how);
                let head = frame.placement(false) * frame.joints[HEAD].matrix();
                let (place, lips) = match food {
                    Food::Cup => {
                        let (sin, cos) = SIP.sin_cos();
                        let rim = Vec3::new(RIM[0] * cos, RIM[0] * sin, RIM[1]);
                        (rim, walk.lips() + TO_LIPS)
                    }
                    _ => (bitten(food, bite).1, walk.lips()),
                };
                let far =
                    (served.food.transform_point3(place)).distance(head.transform_point3(lips));
                assert!(far < 5e-4, "{h} {food:?} {bite}: {far} m apart");
                if food != Food::Cup {
                    let far = served
                        .food
                        .to_cols_array()
                        .into_iter()
                        .zip(served.piece.to_cols_array())
                        .map(|(a, b)| (a - b).abs())
                        .fold(0., f32::max);
                    assert!(far < 5e-4, "{h} {food:?} {bite}: the piece is off by {far}");
                }
            }
        }
    }
}

#[test]
fn nothing_but_head_and_right_arm_moves() {
    let right = limb(0) + ARM..limb(0) + HAND + 1;
    let fingers = finger(0, 0)..finger(0, 0) + 15;
    for food in ALL {
        let (walk, mut frame) = stands(0.0146);
        let was = frame.clone();
        walk.eat(&mut frame, food, &at_mouth(food, 0, 0.));
        for (i, (a, b)) in was.joints.iter().zip(&frame.joints).enumerate() {
            let his = i == NECK || FACE.contains(&i) || right.contains(&i) || fingers.contains(&i);
            assert_eq!(a != b, his, "{food:?}, joint {i}");
        }
        let (walk, mut frame) = stands(0.0146);
        walk.eat(&mut frame, food, &Eating::default());
        for (i, (a, b)) in was.joints.iter().zip(&frame.joints).enumerate() {
            let far = (a.point(Vec3::Z) - b.point(Vec3::Z)).length();
            assert!(far < 1e-5, "{food:?} moves joint {i} by {far} from afar");
        }
    }
}

#[test]
fn his_head_goes_back_further_with_every_draught() {
    let mut last = 0.;
    for bite in 0..DRAUGHTS {
        for at in [0., 0.5, 1., 1.5, DRINKING] {
            let how = at_mouth(Food::Cup, bite, at);
            let lean = how.lean();
            assert!(
                lean >= last - 0.06 && lean < 1.5,
                "{bite} {at}: {lean} after {last}"
            );
            assert!(back(lean) < 0.46);
            last = lean;
        }
    }
    assert!(last > 1.2, "he never empties it: {last}");
}

/// Writes a bite of bread and of cheese and the first and the last draught,
/// from his side and back again. audit_layers in people/cloth/audit.rs plays
/// them as CLOTH_POSES and tells how much skin comes through his shirt.
#[test]
#[ignore = "uses a complete local fitting. Writes to the folder EAT_POSES"]
fn record_meals() {
    let [fit, out] = ["CLOTH_FIT", "EAT_POSES"].map(|k| std::env::var(k).unwrap());
    let text = std::fs::read_to_string(fit).unwrap();
    let mut fit: serde_json::Value = serde_json::from_str(&text).unwrap();
    let facing = Quat::from_rotation_z(fit["yaw"].as_f64().unwrap() as f32);
    let walk: Walk = serde_json::from_value(fit["motion"].take()).unwrap();
    for (food, bite) in [
        (Food::Loaf, 3),
        (Food::Cheese, 1),
        (Food::Cup, 0),
        (Food::Cup, DRAUGHTS - 1),
    ] {
        let time = if food == Food::Cup { DRINKING } else { BITING };
        let there = 2.7;
        let back = there + time;
        let mut lines = String::new();
        for k in 0..(60. * (back + 1.2)) as usize {
            let t = k as f32 / 60.;
            let goes = |a: f32, b: f32| ((t - a) / (b - a)).clamp(0., 1.);
            let mut frame = walk.sample(0.);
            let how = Eating {
                reach: goes(1., 1.45),
                lift: goes(1.45, 2.05),
                near: goes(2.05, there) - goes(back, back + 0.65),
                ..at_mouth(food, bite, (t - there).clamp(0., time))
            };
            walk.eat(&mut frame, food, &how);
            frame.time = t;
            frame.root = facing * frame.root;
            frame.facing = Some(facing);
            lines += &serde_json::to_string(&[Recorded::from(&frame)]).unwrap();
            lines.push('\n');
        }
        let file = format!("{}-{bite}.ndjson", food.model());
        std::fs::write(std::path::Path::new(&out).join(file), lines).unwrap();
    }
}
