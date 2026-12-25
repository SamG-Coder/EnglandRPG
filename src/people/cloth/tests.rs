use super::*;

fn swatch() -> Pattern {
    let nodes = (0..9)
        .map(|i| {
            let x = 0.071 + ((i % 3) as f32) * 0.03;
            let z = 0.76 + ((i / 3) as f32) * 0.046;
            let travel = if i >= 6 { 0. } else { 0.024 };
            Node {
                point: Vec3::new(x, -0.139, z),
                outward: Vec3::NEG_Y,
                travel,
                clearance: travel * 0.1,
            }
        })
        .collect();
    let cells = [0, 1, 3, 4].map(|i| [i, i + 1, i + 4, i + 3]).to_vec();
    let attachments = vec![Attachment {
        corner: [0, 1, 3, 4],
        uv: [32768, 32768],
    }];
    Pattern {
        nodes,
        cells,
        attachments,
        sleeves: Vec::new(),
        hang: None,
        rides: false,
        fabric: Fabric::Linen,
        opened: 0.,
    }
}

fn close(sim: &Simulation, i: usize) -> &Close {
    let Garment::Close(garment) = &sim.garments[i] else {
        panic!("not a close garment");
    };
    garment
}

fn rig() -> Simulation {
    let mut sim = Simulation::new(Arc::new(crate::people::tests::level(0.)), Quat::IDENTITY);
    sim.add(&swatch(), Region::Lower, &mut vec![]);
    sim
}

fn player_frame(time: f32, root: Vec3, yaw: f32) -> Frame {
    Frame {
        time,
        root,
        facing: Some(Quat::from_rotation_z(yaw)),
        joints: [Rigid::ID; crate::people::JOINTS],
        press: None,
        bath: None,
        again: false,
    }
}

#[test]
fn raised_knee_and_elbow_support_only_the_panel_in_contact() {
    use crate::people::skeleton::{FOREARM, Leg, THIGH, limb};

    let walk = crate::people::tests::level(0.);
    let mut shirt = swatch();
    shirt.sleeves = vec![0; shirt.nodes.len()];
    shirt.nodes[1].point.y = 0.125; // back hem
    for (i, sign) in [(2, 1.), (3, -1.)] {
        shirt.nodes[i].point = Vec3::new(sign * 0.24, 0., 1.1);
        shirt.nodes[i].outward = sign * Vec3::X;
        shirt.sleeves[i] = 255;
    }
    let cut = support::Tailoring::new(&shirt, &walk).unwrap();
    let shift = |frame: &Frame, i: usize| {
        let n = shirt.nodes[i];
        cut.pose(frame).point(i, Rigid::ID, n, n.point, n.outward) - n.point
    };
    let mut frame = player_frame(0., Vec3::ZERO, 0.);
    for i in 0..shirt.nodes.len() {
        assert_eq!(shift(&frame, i), Vec3::ZERO);
    }
    let leg = Leg::new(1., walk.stature);
    frame.joints[limb(1) + THIGH] = Rigid::about(leg.hip, Quat::from_rotation_x(-0.7));
    frame.joints[limb(1) + FOREARM].rotation = Quat::from_rotation_x(1.4);
    assert!(shift(&frame, 0).y < -0.01);
    assert_eq!(shift(&frame, 1), Vec3::ZERO);
    assert!(shift(&frame, 2).x > 0.005);
    assert_eq!(shift(&frame, 3), Vec3::ZERO);
}

#[test]
fn wide_stance_takes_the_point_out_of_a_lifted_front_hem() {
    use crate::people::skeleton::{THIGH, limb};

    let walk = crate::people::tests::level(0.);
    let mut shirt = swatch();
    shirt.sleeves = vec![0; shirt.nodes.len()];
    shirt.nodes[0].point.z = 0.65;
    shirt.nodes[1].point.y = 0.13;
    let cut = support::Tailoring::new(&shirt, &walk).unwrap();
    let hem = |frame: &Frame, i: usize| {
        let n = shirt.nodes[i];
        let lifted = n.point + Vec3::new(0., -0.08, 0.10);
        cut.pose(frame).point(i, Rigid::ID, n, lifted, n.outward)
    };
    let mut frame = player_frame(0., Vec3::ZERO, 0.);
    let front = hem(&frame, 0);
    let back = hem(&frame, 1);
    frame.joints[limb(0) + THIGH].offset.x -= 0.05;
    frame.joints[limb(1) + THIGH].offset.x += 0.05;
    let wide = hem(&frame, 0);
    assert!(wide.z < front.z && wide.z > shirt.nodes[0].point.z);
    assert!(wide.y > front.y && wide.y < shirt.nodes[0].point.y);
    assert_eq!(wide.x, front.x);
    assert_eq!(hem(&frame, 1), back);
}

#[test]
fn a_folded_seam_keeps_its_turn_across_the_normal_limit() {
    let panel_turn = |from: Vec3, to: Vec3, sewn: bool| {
        let turn = close::panel_turn(Points::all(from), Points::all(to), sewn);
        let [x, y, z, w] = [turn.v.x, turn.v.y, turn.v.z, turn.w].map(|v| v.0[0]);
        Quat::from_xyzw(x, y, z, w)
    };
    let normal = |c: f32| Vec3::new((1. - c * c).sqrt(), 0., c);
    let turn = |c| panel_turn(Vec3::Z, normal(c), true);
    for c in [0.08, 0.25] {
        let a = turn(c - 1e-5) * Vec3::Z;
        let b = turn(c + 1e-5) * Vec3::Z;
        assert!(a.distance(b) < 1e-4);
        assert!(a.x > 0.90);
    }
    assert_eq!(turn(-1.), Quat::IDENTITY);
    assert_eq!(panel_turn(Vec3::Z, Vec3::ZERO, true), Quat::IDENTITY);
    assert_eq!(panel_turn(Vec3::Z, normal(0.07), false), Quat::IDENTITY);
    assert!((turn(0.5) * Vec3::Z).distance(normal(0.5)) < 1e-5);
}

#[test]
fn a_recumbent_or_tucked_wearer_carries_the_hem_on_the_thighs() {
    use crate::people::skeleton::{THIGH, limb};
    let walk = crate::people::tests::level(0.);
    let mut shirt = swatch();
    shirt.sleeves = vec![0; shirt.nodes.len()];
    let cut = support::Tailoring::new(&shirt, &walk).unwrap();
    let n = shirt.nodes[0];
    let check = |frame: &Frame| {
        let skin = frame.joints[limb(0) + THIGH];
        let point = skin.point(n.point) + Vec3::new(0., -0.08, 0.1);
        cut.pose(frame).point(0, skin, n, point, n.outward) == point
    };
    let mut frame = player_frame(0., Vec3::ZERO, 0.);
    assert!(!check(&frame));
    for i in 0..2 {
        frame.joints[limb(i) + THIGH].offset.z = 0.25;
    }
    assert!(check(&frame));
    for joint in &mut frame.joints {
        joint.offset = Vec3::ZERO;
        joint.rotation = Quat::from_rotation_x(std::f32::consts::FRAC_PI_2);
    }
    assert!(check(&frame));
}

#[test]
fn reaching_arm_lifts_its_own_seam_in_chest_space() {
    use crate::people::skeleton::{ARM, FOREARM, HAND, limb};

    let walk = crate::people::tests::level(0.);
    let mut shirt = swatch();
    shirt.sleeves = vec![255; shirt.nodes.len()];
    shirt.nodes[0].point = Vec3::new(-0.200, -0.06, 1.410); // raised shoulder
    shirt.nodes[1].point = Vec3::new(-0.265, -0.02, 0.850); // cuff
    shirt.nodes[2].point = Vec3::new(0.200, -0.06, 1.410);
    let cut = support::Tailoring::new(&shirt, &walk).unwrap();
    let offset = |frame: &Frame, i: usize| {
        let n = shirt.nodes[i];
        let axis = frame.joints[limb(0) + ARM].rotation * n.outward;
        cut.pose(frame).point(i, Rigid::ID, n, n.point, axis) - n.point
    };
    let mut frame = player_frame(0., Vec3::ZERO, 0.);
    let raised = Quat::from_rotation_x(-1.20);
    for joint in [ARM, FOREARM, HAND] {
        frame.joints[limb(0) + joint].rotation = raised;
    }
    let lift = offset(&frame, 0);
    assert!(lift.z > 0.01);
    assert_eq!(offset(&frame, 1), Vec3::ZERO);
    assert_eq!(offset(&frame, 2), Vec3::ZERO);

    frame.joints[limb(0) + HAND].rotation *= Quat::from_rotation_y(1.05);
    let cuff = offset(&frame, 1);
    assert!(cuff.length() > 0.01);
    let lean = Quat::from_rotation_z(-0.81) * Quat::from_rotation_x(0.44);
    for joint in &mut frame.joints {
        joint.rotation = lean * joint.rotation;
    }
    assert!(offset(&frame, 0).abs_diff_eq(lean * lift, 1.0e-6));
    assert!(offset(&frame, 1).abs_diff_eq(lean * cuff, 1.0e-6));
}

#[test]
fn close_linen_limits_slip_without_pinning_the_loose_panel() {
    let walk = crate::people::tests::level(0.);
    let mut linen = swatch();
    linen.nodes[0].clearance = 0.;
    let nodes = support::fitted_nodes(&linen, &walk);
    assert!(nodes[0].travel > 0. && nodes[0].travel < 0.001);
    assert_eq!(nodes[1].travel, linen.nodes[1].travel);
    assert_eq!(nodes[6].travel, 0.);
    assert!(nodes.iter().all(|node| node.clearance <= node.travel));
}

#[test]
fn intermediate_physics_ticks_need_no_render_surface() {
    let walk = crate::people::tests::level(0.);
    let air = Air {
        velocity: Vec3::new(0.6, 0.2, 0.),
        moisture: 0.7,
        water: DRY,
        ticks: 1.,
    };
    for sleeves in [vec![], vec![0; 9]] {
        let mut pattern = swatch();
        pattern.sleeves = sleeves;
        let mut every = Close::new(&pattern, &walk, Region::Lower);
        let mut visible = Close::new(&pattern, &walk, Region::Lower);
        let mut full = [Correction::ID; 9];
        let mut last = full;
        for i in 0..120 {
            let frame = walk.sample(1. + i as f32 * STEP);
            every.integrate(&frame, i == 0, air, Some(&mut full));
            let draw = i % 4 == 0;
            visible.integrate(&frame, i == 0, air, draw.then_some(&mut last));
            assert_eq!(every.positions, visible.positions);
            assert_eq!(every.velocity, visible.velocity);
            if draw {
                assert_eq!(bytemuck::bytes_of(&full), bytemuck::bytes_of(&last));
            }
        }
    }
}

#[test]
fn live_panel_follows_turns_and_stays_fixed_during_a_pause() {
    let dry = Sample::default();
    for fps in [12, 30, 61, 144] {
        let mut simulation = rig();
        let mut motion = 0.0f32;
        for i in 0..=fps {
            let t = i as f32 / fps as f32;
            let angle = t * 3.2;
            let (s, c) = angle.sin_cos();
            let pose = player_frame(t, Vec3::new(47. + s, 516. - c, 0.1 * t), angle);
            let live = simulation.pose(&pose, dry).to_vec();
            let paused = simulation.pose(&pose, dry);
            for (j, (node, stopped)) in live.iter().zip(paused).enumerate() {
                assert_eq!(node.displacement, stopped.displacement);
                assert_eq!(node.rotation, stopped.rotation);
                assert!(node.rotation.is_finite());
                let travel = node.displacement.length();
                assert!(travel <= if j < 6 { 0.02401 } else { 0.00001 });
                motion = motion.max(travel);
            }
        }
        assert!(motion > 0.001);
    }
}

#[test]
fn teleport_discards_old_cloth_velocity_without_leaking_into_replay() {
    let mut simulation = rig();
    let dry = Sample::default();
    simulation.pose(&player_frame(0., Vec3::ZERO, 0.), dry);
    simulation.pose(&player_frame(0.03, Vec3::Y * 0.1, 0.15), dry);
    let jump = player_frame(0.06, Vec3::X * 100., 3.);
    let snapshot = |v: &[Correction]| {
        v.iter()
            .map(|c| (c.displacement, c.rotation))
            .collect::<Vec<_>>()
    };
    assert_eq!(
        snapshot(simulation.pose(&jump, dry)),
        snapshot(rig().pose(&jump, dry))
    );
    assert_eq!(
        snapshot(simulation.sample(0.6, dry)),
        snapshot(rig().sample(0.6, dry))
    );
}

#[test]
fn independent_items_keep_their_attachments() {
    let mut sim = rig();
    let mut links = vec![];
    sim.add(&swatch(), Region::Lower, &mut links);
    assert_eq!(links[0].corner, [9, 10, 12, 13]);
    assert_eq!(sim.len(), 18);
}

#[test]
fn close_matching_panels_share_the_available_gap() {
    let mut sim = rig();
    let mut coat = swatch();
    coat.fabric = Fabric::Wool;
    for node in &mut coat.nodes {
        node.point.y -= 0.012;
    }
    coat.nodes[0].outward = Vec3::Y;
    sim.add(&coat, Region::Lower, &mut vec![]);
    let first = &close(&sim, 0).nodes;
    assert_eq!(first[0].travel, 0.024);
    assert!(first[1].travel > 0. && first[1].travel + coat.nodes[1].clearance < 0.012);
    assert_eq!(first[6].travel, 0.);
    assert_eq!(close(&sim, 1).nodes[1].travel, 0.024);
}

#[test]
fn cloth_is_repeatable_through_stops_and_frame_rates() {
    let mut slow = rig();
    let mut fast = rig();
    let dry = Sample::default();
    let mut travel = 0f32;
    for i in 0..=492 {
        let t = i as f32 / 120.;
        let result = fast.sample(t, dry);
        for (k, c) in result.iter().enumerate() {
            assert!(c.rotation.is_finite());
            let len = c.displacement.length();
            if k >= 6 {
                assert_eq!(len, 0.);
            }
            assert!(len <= 0.02401);
            travel = travel.max(len);
        }
        if i % 4 == 0 {
            let compare = |s: &[Correction]| bytemuck::cast_slice::<Correction, u8>(s).to_vec();
            let frame = compare(slow.sample(t, dry));
            assert_eq!(frame, compare(result));
            assert_eq!(frame, compare(slow.sample(t, dry)));
        }
    }
    assert!(travel > 0.001);
    for (x, y) in slow.sample(0., dry).iter().zip(rig().sample(0., dry)) {
        assert_eq!(x.displacement, y.displacement);
    }
}

#[test]
fn wet_weather_changes_the_response_without_detaching_the_waist() {
    let mut a = rig();
    let mut b = rig();
    let wet = Sample {
        wetness: 1.,
        drift: 0.28,
        ..Default::default()
    };
    let mut diff = 0f32;
    for i in 0..90 {
        let t = i as f32 / 60.;
        for (j, (x, y)) in a
            .sample(t, wet)
            .iter()
            .zip(b.sample(t, Sample::default()))
            .enumerate()
        {
            if j >= 6 {
                assert_eq!(x.displacement, y.displacement);
            }
            diff = diff.max(x.displacement.distance(y.displacement));
        }
    }
    assert!(diff > 1e-4);
}

#[test]
fn sewn_sleeve_and_waist_stay_independent_across_the_same_point() {
    let mut shirt = swatch();
    assert_eq!(shirt.anchor(0), None);
    shirt.sleeves = vec![0, 255, 0, 0, 255, 0, 0, 255, 0];
    let centre = shirt.nodes[0].point.lerp(shirt.nodes[4].point, 0.5);
    assert!(shirt.anchor(0).unwrap().abs_diff_eq(centre, 1.0e-6));
    shirt.nodes[1].point = shirt.nodes[0].point;
    let garment = Close::new(&shirt, &crate::people::tests::level(0.), Region::Lower);
    assert_ne!(garment.skin.joint[0], garment.skin.joint[1]);
}

#[test]
fn limbs_turn_about_their_joints_between_two_pictures() {
    use crate::people::{
        JOINTS,
        skeleton::{ARM, CHEST, CLAVICLE, FOREARM, HAND, carrier, limb},
    };
    use live::Way;
    let joints = [
        (0.204, 0.019, 1.409),
        (0.220, 0.016, 1.111),
        (0.246, -0.041, 0.854),
    ];
    let [shoulder, elbow, wrist] = joints.map(Vec3::from);
    let bones = [CLAVICLE, ARM, FOREARM, HAND].map(|j| limb(1) + j);
    let pose = |lean: f32, lift: f32, bend: f32| {
        let turn = Quat::from_rotation_x;
        let mut all = [Rigid::ID; JOINTS];
        all[CHEST] = Rigid::about(Vec3::new(0., 0., 1.2), turn(lean));
        let arm = all[CHEST].child(shoulder, turn(lift));
        let fore = arm.child(elbow, turn(bend));
        for (j, pose) in bones.into_iter().zip([all[CHEST], arm, fore, fore]) {
            all[j] = pose;
        }
        all
    };
    let way = Way::new(&pose(0., 0.2, -0.3), &pose(0.4, -1.9, -1.8));
    for i in 0..=8 {
        let t = i as f32 / 8.;
        let (now, want) = (way.at(t), pose(0.4 * t, 0.2 - 2.1 * t, -0.3 - 1.5 * t));
        for j in bones {
            for p in [shoulder, elbow, wrist] {
                assert!(now[j].point(p).distance(want[j].point(p)) < 1e-4);
            }
        }
    }
    // Every other joint hangs on one that is posed before it.
    assert!(carrier(0).is_none());
    assert!((1..JOINTS).all(|j| carrier(j).is_some_and(|k| k < j)));
}
