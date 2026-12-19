//! Use the exported terrain, real collision rectangles and manual walking code.
use super::*;
use std::{collections::BTreeMap, path::PathBuf};

#[test]
#[ignore = "requires BlenderCLI and TreeGen village export"]
fn walk_all_holding_approaches_in_both_directions() {
    let name = std::env::var_os("ENGLANDRPG_SITE")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("out/holding/village.json"));
    let scene = Scene::load(&name).expect("load the actual playable export");
    let site = scene.site.as_ref().expect("expected a village");
    let floor = Footing::new(&scene).expect("start must be walkable");
    crate::visits::Visits::new(&scene, Some(&floor)).verify(&scene, &floor);
    if site.trough.is_some() {
        crate::bread::verify_route(&scene, &floor);
    }
    assert!(!site.plants.is_empty());
    type Paths = BTreeMap<String, Vec<[f32; 2]>>;
    let mut paths: Paths =
        serde_json::from_str(include_str!("../../fixtures/holding/paths.json")).unwrap();
    if site.lower[1] <= -302. {
        let south: Paths =
            serde_json::from_str(include_str!("../../fixtures/holding/valley.json")).unwrap();
        paths.extend(south);
    }
    let mut distance = 0.;
    for (name, waypoints) in paths {
        let mut low = f32::INFINITY;
        let mut steps = 0;
        let mut length = 0.;
        let mut eye = floor.step(Vec2::from(waypoints[0]).extend(0.), Vec3::ZERO);
        for &target in waypoints
            .iter()
            .skip(1)
            .chain(waypoints.iter().rev().skip(1))
        {
            let xy = Vec2::from(target);
            let delta = xy - eye.truncate();
            let count = (delta.length() / (1.25 / 60.)).ceil().max(1.) as usize;
            length += delta.length();
            for j in 0..count {
                let previous = eye;
                // At the pond a single float step is about 30 microns.
                // Re-aim at each station as a player would to avoid a
                // cumulative miss over a long unobstructed descent.
                let v = ((xy - eye.truncate()) / (count - j) as f32).extend(0.);
                eye = floor.step(previous, v);
                assert!(floor.clear(eye.truncate()));
                assert!(
                    eye.is_finite() && (eye.z - previous.z).abs() < 0.035,
                    "{name} step {j} abrupt height change {previous} to {eye}"
                );
                let clearance = floor
                    .blocks
                    .iter()
                    .map(|b| b.separation(eye.truncate()).length())
                    .fold(f32::INFINITY, f32::min);
                low = low.min(clearance);
                assert!(
                    (eye.truncate() - previous.truncate()).abs_diff_eq(v.truncate(), 0.00002),
                    "{name} blocked at {previous} walking to {target:?}"
                );
            }
            assert!(
                eye.truncate().distance(xy) < 0.004,
                "{name} missed {target:?} at {eye}"
            );
            steps += count;
        }
        assert!(low > RADIUS);
        println!("{name} {steps} steps over {length:.2} m, {low:.3} m to nearest solid");
        distance += length;
    }
    assert!(distance > 300.);
    // Sweep across the south wall away from its real aperture.
    let stop = floor.step(Vec3::new(-6., 11.25, 0.), Vec3::new(0., 4., 0.));
    assert!(
        stop.y < 13. && stop.y > 12.,
        "escaped through the wall at {stop}"
    );
    // Invalid landings after a free flight return to the original ground.
    let lost = floor.step(Vec3::new(5000., 0., 0.), Vec3::ZERO);
    assert_eq!(lost.truncate(), scene.camera.eye.truncate());
    println!(
        "{distance:.2} m against {} collision rectangles, {} triangles",
        site.barriers.len(),
        scene.indices.len() / 3
    );
}
