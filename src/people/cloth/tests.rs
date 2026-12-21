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
        fabric: Fabric::Linen,
    }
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
        ticks: 1.,
    };
    for sleeves in [vec![], vec![0; 9]] {
        let mut pattern = swatch();
        pattern.sleeves = sleeves;
        let mut every = Garment::new(&pattern, &walk, Region::Lower);
        let mut visible = Garment::new(&pattern, &walk, Region::Lower);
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
    let first = &sim.garments[0].nodes;
    assert_eq!(first[0].travel, 0.024);
    assert!(first[1].travel > 0. && first[1].travel + coat.nodes[1].clearance < 0.012);
    assert_eq!(first[6].travel, 0.);
    assert_eq!(sim.garments[1].nodes[1].travel, 0.024);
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
    let garment = Garment::new(&shirt, &crate::people::tests::level(0.), Region::Lower);
    assert_ne!(garment.weights[0].joint, garment.weights[1].joint);
}
