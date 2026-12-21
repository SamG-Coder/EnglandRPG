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
