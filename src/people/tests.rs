use super::*;
use serde_json::json;

pub(crate) fn level(height: f32) -> Walk {
    let steps = (0..7)
        .map(|i| {
            json!({
                "leg":i%2, "time":1.05+0.54*i as f32,
                "basis":[[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]],
                "translation":[0.,-0.52*((i+1).min(6) as f32),0.]
            })
        })
        .collect::<Vec<_>>();
    serde_json::from_value(json!({"stature":height,"steps":steps})).unwrap()
}

/// Where his left eye looks in the world.
pub(crate) fn sight(f: &Frame) -> Vec3 {
    let eye = f.joints[skeleton::EYE].rotation * Vec3::NEG_Y;
    f.placement(false).transform_vector3(eye)
}

/// How many millimetres nearer to the skirts a hand comes than when he was
/// dressed. They hang round the upright line below his hips.
pub(super) fn crowding(rig: &Walk, f: &Frame, i: usize) -> f32 {
    use {skeleton::*, stride::side};

    let h = rig.stature;
    let bind = rig.arm_bind(i);
    let nearest = |joints: &[Rigid; JOINTS]| {
        let middle = joints[PELVIS].point(Vec3::Z * (0.876 + 0.696 * h));
        let mut least = f32::MAX;
        for (d, knuckles) in digits::PIVOTS.iter().enumerate().take(4) {
            let ends = knuckles.map(|p| {
                Vec3::from_array(p) * Vec3::new(side(i), 1., 1.) * 0.001 + Vec3::Z * (0.478 * h)
            });
            let ends = ends.into_iter().chain([digits::tip(i, h, d, 0.)]);
            for (k, p) in ends.enumerate() {
                let dressed = bind.rotation.conjugate() * (p - bind.offset);
                let p = joints[finger(i, d) + k.min(2)].point(dressed) - middle;
                least = least.min(p.truncate().length());
            }
        }
        least
    };
    1000. * (nearest(&[Rigid::ID; JOINTS]) - nearest(&f.joints))
}

#[test]
fn sole_contact_is_stationary_through_roll_and_weight_transfer() {
    for h in [-0.09, 0., 0.105] {
        let walk = level(h);
        walk.validate().unwrap();
        for frame in 0..591 {
            let t = frame as f32 / 120.;
            let p = walk.sample(t);
            for i in 0..2 {
                let sign = stride::side(i);
                let leg = &p.joints[skeleton::limb(i)..];
                let hip = Vec3::new(0.087 * sign, 0.004, 0.876 + 0.696 * h);
                let knee = Vec3::new(0.086 * sign, -0.015, 0.482 + 0.414 * h);
                let ankle = Vec3::new(0.087 * sign, 0.006, 0.069);
                for (a, b, v) in [
                    (p.joints[0], leg[skeleton::THIGH], hip),
                    (leg[skeleton::THIGH], leg[skeleton::SHIN], knee),
                    (leg[skeleton::SHIN], leg[skeleton::FOOT], ankle),
                ] {
                    assert!(
                        a.point(v).distance(b.point(v)) < 2e-5,
                        "joint separated {i} at {t}"
                    );
                }
                let tip = Vec3::new(0.087 * sign, -0.193, -0.011);
                let heel = Vec3::new(0.087 * sign, 0.055, -0.011);
                let fore = leg[skeleton::TOE].point(tip) + p.root;
                let back = leg[skeleton::FOOT].point(heel) + p.root;
                assert!(
                    fore.z >= tip.z - 0.0002 && back.z >= heel.z - 0.0002,
                    "strike at {t} {fore} {back}"
                );
                let n = (0..7)
                    .filter(|n| n % 2 == i)
                    .rfind(|n| 1.05 + 0.54 * (*n as f32) <= t);
                let next = n.map_or(i, |n| n + 2);
                if next < 7 && t > 1.05 + 0.54 * next as f32 - 0.436 {
                    continue;
                }
                let translation = Vec3::NEG_Y * n.map_or(0., |n| 0.52 * ((n + 1).min(6) as f32));
                let contact = (fore - tip - translation)
                    .length()
                    .min((back - heel - translation).length());
                assert!(contact < 0.0001, "slid {contact} at {t}");
            }
        }
    }
}

#[test]
fn dressed_arm_preserves_the_elbow_wrist_and_finger_pivots() {
    use skeleton::*;
    for h in [-0.092, 0.0146, 0.105] {
        let mut walk = level(h);
        walk.spread = 3.15_f32.to_radians();
        walk.validate().unwrap();
        for tick in 0..600 {
            let pose = walk.sample(tick as f32 / 120.);
            for i in 0..2 {
                let from = walk.arm_bind(i);
                let original = |v: Vec3| from.rotation.conjugate() * (v - from.offset);
                let chain = &pose.joints[limb(i)..];
                let s = stride::side(i);
                for (a, b, point) in [
                    (CLAVICLE, ARM, walk.shoulder(i)),
                    (ARM, FOREARM, Vec3::new(s * 0.220, 0.016, 1.111 + 0.674 * h)),
                    (
                        FOREARM,
                        HAND,
                        Vec3::new(s * 0.246, -0.041, 0.854 + 0.478 * h),
                    ),
                ] {
                    let pivot = original(point);
                    assert!(chain[a].point(pivot).distance(chain[b].point(pivot)) < 1.0e-5);
                }
                for (d, finger_points) in digits::PIVOTS.iter().enumerate() {
                    let mut parent = chain[HAND];
                    for (k, xyz) in finger_points.iter().enumerate() {
                        let point = Vec3::from_array(*xyz) * Vec3::new(s, 1., 1.) * 0.001
                            + Vec3::Z * (0.478 * h);
                        let pivot = original(point);
                        let child = pose.joints[finger(i, d) + k];
                        assert!(parent.point(pivot).distance(child.point(pivot)) < 1.0e-5);
                        parent = child;
                    }
                }
            }
        }
    }
}

#[test]
fn malformed_support_and_impossible_step_rejected() {
    for (key, value) in [
        ("leg", json!(1)),
        ("translation", json!([0., -1.3, 0.])),
        ("basis", json!([[1., 0., 0.], [0., 1., 0.], [0., 0., -1.]])),
    ] {
        let mut c = json!({"leg":0,"time":1.05,"basis":[[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]],"translation":[0.,-0.52,0.]});
        let mut b = c.clone();
        b["time"] = json!(1.59);
        b["leg"] = json!(1);
        c[key] = value;
        let walk: Walk = serde_json::from_value(json!({"stature":0.0,"steps":[c,b]})).unwrap();
        assert!(walk.validate().is_err());
    }
}

#[test]
fn turned_out_boots_hold_the_places_of_their_plan() {
    use skeleton::*;
    let turn = [-0.14_f32, 0.10];
    let foot = |leg: usize, time: f32, ahead: f32| {
        json!({
            "leg":leg, "time":time, "turn":turn[leg],
            "basis":[[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]], "translation":[0.,-ahead,0.]
        })
    };
    let step = |i: usize| (1.05 + 0.54 * i as f32, 0.52 * (i + 1).min(6) as f32);
    let steps: Vec<_> = (0..7).map(|i| foot(i % 2, step(i).0, step(i).1)).collect();
    let rest = [-0.017, 0.017];
    let stance = [foot(0, 0., rest[0]), foot(1, 0., rest[1])];
    let plan = json!({"stature":0.0146,"stance":stance,"steps":steps});
    let walk: Walk = serde_json::from_value(plan.clone()).unwrap();
    walk.validate().unwrap();
    // He stands over the middle of both feet.
    assert!(walk.sample(0.).root.truncate().length() < 1e-5);
    for tick in 0..600 {
        let t = tick as f32 / 120.;
        let pose = walk.sample(t);
        for i in 0..2 {
            let own = || (0..7).filter(|n| n % 2 == i);
            if own().any(|n| (step(n).0 - 0.436..step(n).0).contains(&t)) {
                continue;
            }
            let ahead = own()
                .rfind(|&n| step(n).0 <= t)
                .map_or(rest[i], |n| step(n).1);
            let middle = Vec3::new(0.087 * stride::side(i), 0.010, 0.);
            let planned = |v: Vec3| {
                middle + Quat::from_rotation_z(turn[i]) * (v - middle) + Vec3::NEG_Y * ahead
            };
            // The heel or the toe carries him, whichever is down.
            let slip = [(FOOT, 0.055), (TOE, -0.193)].map(|(joint, y)| {
                let v = Vec3::new(middle.x, y, -0.011);
                let at = pose.joints[limb(i) + joint].point(v) + pose.root;
                at.distance(planned(v))
            });
            assert!(slip[0].min(slip[1]) < 1e-4, "foot {i} slid at {t} {slip:?}");
        }
    }
    for (key, value) in [
        ("leg", json!(1)),
        ("turn", json!(0.5)),
        ("translation", json!([0., -0.4, 0.])),
    ] {
        let mut bad = plan.clone();
        bad["stance"][0][key] = value;
        let walk: Walk = serde_json::from_value(bad).unwrap();
        assert!(walk.validate().is_err(), "{key}");
    }
}

// Export exactly the joint poses used by a local replay. No body data,
// Vulkan device or generated fixture needed by the normal test run.
#[test]
#[ignore = "requires a fitted resident manifest"]
fn sample_fitted_walk() -> anyhow::Result<()> {
    let manifest = std::path::PathBuf::from(std::env::var("PEOPLE_WALK")?);
    let data: serde_json::Value = serde_json::from_reader(std::fs::File::open(&manifest)?)?;
    let walk: Walk = serde_json::from_value(data["motion"].clone())?;
    walk.validate()?;
    let frames=(0..=600).map(|i|{
        let f=walk.sample(i as f32/120.);
        json!({"t":f.time,"root":f.root.to_array(),"pose":f.joints.map(|j|j.matrix().to_cols_array()).as_slice()})
    }).collect::<Vec<_>>();
    let file = std::fs::File::create_new(manifest.with_extension("poses.json"))?;
    serde_json::to_writer(std::io::BufWriter::new(file), &frames)?;
    Ok(())
}

#[test]
fn knuckles_and_orbits_do_not_separate_when_looking_ahead() {
    use skeleton::*;
    for h in [-0.092, 0.0146, 0.105] {
        let walk = level(h);
        let mut previous = [Vec3::ZERO; 2];
        for t in 0..600 {
            let pose = walk.sample(t as f32 / 120.);
            let j = pose.joints;
            for i in 0..2 {
                let s = stride::side(i);
                let centre = Vec3::new(0.0317 * s, -0.095, 1.600 + h);
                let eye = j[EYE + i];
                assert!(eye.point(centre).distance(j[HEAD].point(centre)) < 0.00001);
                let ray = eye.rotation * Vec3::NEG_Y;
                let forward = j[HEAD].rotation * Vec3::NEG_Y;
                assert!(forward.dot(ray) > 0.992);
                if t > 0 {
                    assert!(ray.distance(previous[i]) < 0.025);
                }
                previous[i] = ray;
                for d in 0..5 {
                    let mut parent = j[limb(i) + HAND];
                    for (k, p) in super::digits::PIVOTS[d].iter().enumerate() {
                        let u = Vec3::from_array(*p) * Vec3::new(s, 1., 1.) * 0.001
                            + Vec3::Z * (0.478 * h);
                        let child = j[finger(i, d) + k];
                        assert!(parent.point(u).distance(child.point(u)) < 0.00001);
                        parent = child;
                    }
                }
            }
        }
    }
}

/// Half way between two far apart poses of a swing, every bone still meets
/// its neighbour. Offsets blended on their own would open the wrist.
#[test]
fn poses_between_two_steps_stay_joined() {
    let walk = level(0.);
    let mut arm = WeaponArm::default();
    let mut poses = [0., 0.5].map(|phase: f32| {
        let mut frame = walk.sample(0.);
        let aim = Vec3::new(phase.cos(), -0.32, phase.sin()).normalize();
        let target = Guard {
            grip: Vec3::new(-0.16, -0.4, 1.18) + aim * 0.46,
            blade: aim,
            ..Guard::READY
        };
        // A long first solve reaches the pose at once.
        arm = WeaponArm::default();
        let command = walk.prepare_weapon(&mut frame, target, &mut arm, 1. / 120., [1.; 5]);
        walk.finish_weapon(&mut frame, &command, command.angle);
        frame
    });
    poses[1].facing = Some(Quat::from_rotation_z(0.1));
    poses[0].facing = Some(Quat::IDENTITY);
    let [a, b] = &poses;
    let undo = walk.arm_bind(0).matrix().inverse();
    let k = skeleton::limb(0);
    let wrist = undo.transform_point3(Vec3::new(-0.246, -0.041, 0.854));
    let gap = |f: &Frame| {
        let at = |j: usize| f.joints[k + j].point(wrist);
        at(skeleton::FOREARM).distance(at(skeleton::HAND))
    };
    let turned = a.joints[k + skeleton::HAND]
        .rotation
        .angle_between(b.joints[k + skeleton::HAND].rotation);
    assert!(turned > 0.2, "{turned}");
    for i in 0..=8 {
        let t = i as f32 / 8.;
        let shown = a.between(b, t);
        let share = gap(&shown);
        assert!(share < 0.0035, "wrist open by {share} at {t}");
        for j in shown.joints {
            assert!((j.rotation.length() - 1.).abs() < 1e-5);
        }
    }
    assert_eq!(a.between(b, 0.).joints, a.joints);
    assert_eq!(a.between(b, 1.).joints, b.joints);
}
