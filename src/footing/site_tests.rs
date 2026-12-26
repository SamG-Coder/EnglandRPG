//! Use the exported terrain, real collision rectangles and manual walking code.
use super::*;
use std::{collections::BTreeMap, path::PathBuf};

type Paths = BTreeMap<String, Vec<[f32; 2]>>;

fn beside(scene: &Scene, label: &str, point: [f32; 2]) {
    // Check a real mesh point at the working position. A clear walk to the
    // former location of a table or stack would otherwise pass unnoticed.
    let part = scene
        .parts
        .iter()
        .find(|p| p.name.starts_with(label))
        .unwrap_or_else(|| panic!("missing {label}"));
    let first = part.first as usize * 3;
    let target = Vec2::from(point);
    let gap = scene.indices[first..first + part.count as usize * 3]
        .iter()
        .map(|&id| {
            scene.vertices[id as usize]
                .position
                .truncate()
                .truncate()
                .distance(target)
        })
        .fold(f32::INFINITY, f32::min);
    assert!(gap < 0.9, "{label} is {gap:.3} m from {target}");
}

fn work_paths(scene: &Scene, floor: &Footing) -> Paths {
    let site = scene.site.as_ref().unwrap();
    let has = |prefix: &str| scene.parts.iter().any(|p| p.name.starts_with(prefix));
    let room_at = |x: f32, y: f32| {
        site.interiors
            .iter()
            .find(|r| (r.center[0] - x).abs() < 0.01 && (r.center[1] - y).abs() < 0.01)
    };
    let mut paths = Paths::new();
    if has("E1 House |") {
        let east: Paths =
            serde_json::from_str(include_str!("../../fixtures/holding/east.json")).unwrap();
        let mut route = east["lane_to_hall"].clone();
        if has("E1 Mending |") {
            // Back away from the occupied board before crossing the hall
            // again. Continue to the rear door without resetting the eye.
            let hall = *route.last().unwrap();
            let spur = &east["mending"];
            route.extend(spur);
            beside(scene, "E1 Mending | Cleft board", *route.last().unwrap());
            route.extend(spur.iter().rev().skip(1));
            route.push(hall);
        }
        route.extend(&east["rear_door"]);
        if has("E1 flax |") {
            route.extend(&east["flax"]);
            beside(
                scene,
                "E1 flax | polished striking stone",
                *route.last().unwrap(),
            );
        }
        paths.insert("east_row".into(), route);
        if has("E1 yard |") {
            paths.insert("east_gate_to_croft".into(), east["gate_to_croft"].clone());
        }
    }
    if has("North Manor barn |") {
        let mut manor: Paths =
            serde_json::from_str(include_str!("../../fixtures/holding/manor.json")).unwrap();
        let barn = room_at(-47.95, 129.32).expect("missing North Manor interior");
        let crop = "North Manor barn | Bound crop";
        beside(scene, crop, *manor["green_to_south_crop"].last().unwrap());
        beside(scene, crop, manor["north_crop_and_service"][3]);
        // Use the exported apertures to distinguish the stopped east wall.
        // Inferring this from obstructions would hide a blocked open door.
        match barn.openings.len() {
            5 => {}
            3 => {
                let across = manor.remove("paired_doors").unwrap();
                // Each half runs between the two aprons through a threshing
                // floor centre. Sweep from both centres towards the east.
                for (center, outside) in [(2, 4), (7, 5)] {
                    let from = Vec2::from(across[center]);
                    let delta = Vec2::from(across[outside]) - from;
                    let stop = floor.step(from.extend(0.), delta.extend(0.));
                    assert!(
                        (3.0..4.2).contains(&from.distance(stop.truncate())),
                        "expected the stopped east wall at {stop}"
                    );
                }
            }
            n => panic!("unexpected North Manor aperture count {n}"),
        }
        paths.extend(manor);
    }
    let baking: Paths =
        serde_json::from_str(include_str!("../../fixtures/holding/baking.json")).unwrap();
    if has("H01 bread work |") {
        beside(
            scene,
            "H01 bread work | Single broad board",
            *baking["baking_board"].last().unwrap(),
        );
        paths.insert("baking_board".into(), baking["baking_board"].clone());
    }
    if has("Common oven | Serving ledge") && room_at(14., -55.).is_some() {
        beside(
            scene,
            "Common oven | Serving ledge",
            *baking["serving_board"].last().unwrap(),
        );
        paths.insert("serving_board".into(), baking["serving_board"].clone());
    }
    paths
}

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
    let mut paths: Paths =
        serde_json::from_str(include_str!("../../fixtures/holding/paths.json")).unwrap();
    if site.lower[1] <= -302. {
        let south: Paths =
            serde_json::from_str(include_str!("../../fixtures/holding/valley.json")).unwrap();
        paths.extend(south);
    }
    paths.extend(work_paths(&scene, &floor));
    let mut distance = 0.;
    for (name, waypoints) in paths {
        let mut low = f32::INFINITY;
        let mut steps = 0;
        let mut length = 0.;
        assert!(waypoints.len() >= 2, "empty route {name}");
        let start = Vec2::from(waypoints[0]);
        let mut eye = floor.step(start.extend(0.), Vec3::ZERO);
        assert_eq!(eye.truncate(), start, "{name} start was blocked");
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
                    .chain(floor.moving.iter().map(|b| b.distance(eye.truncate())))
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

/// Whoever walks about in a place that somebody has built stays on its ground
/// and inside its bounds, and does not get stuck where he begins.
#[test]
#[ignore = "needs ENGLANDRPG_PLACE, a scene with a site"]
fn a_wanderer_stays_on_the_ground_of_a_place() {
    let name = std::env::var_os("ENGLANDRPG_PLACE").expect("ENGLANDRPG_PLACE");
    let scene = Scene::load(&PathBuf::from(name)).unwrap();
    let floor = Footing::new(&scene).unwrap();
    let from = scene.camera.eye;
    let start = floor.step(from, Vec3::ZERO);
    let tall = start.z - floor.floor.sample(start.truncate());
    let [low, high] = floor.bounds();
    let (mut far, mut steepest, mut least) = (0f32, 0f32, f32::INFINITY);
    let mut reached = Vec::new();
    for walk in 0..360 {
        let mut heading = (walk as f32).to_radians();
        let mut eye = start;
        // A minute at a run, and a little to one side all the time.
        for step in 0..3600 {
            let before = eye;
            heading += 0.006 * (step as f32 * 0.011 + walk as f32).sin();
            eye = floor.step(
                eye,
                Vec3::new(heading.cos(), heading.sin(), 0.) * (3.6 / 60.),
            );
            let at = eye.truncate();
            assert!(eye.is_finite(), "walk {walk} is lost after {step} steps");
            assert!(
                at.cmpge(low - 0.01).all() && at.cmple(high + 0.01).all(),
                "walk {walk} leaves the place at {at}"
            );
            let stands = eye.z - floor.floor.sample(at);
            assert!(
                (stands - tall).abs() < 0.12,
                "walk {walk}: {stands} m over {at}"
            );
            steepest = steepest.max((eye.z - before.z).abs() / 0.06);
            least = least.min(eye.z);
        }
        far = far.max(eye.distance(start));
        reached.push(eye.truncate());
    }
    let free = reached
        .iter()
        .filter(|p| p.distance(start.truncate()) > 3.)
        .count();
    println!("eye {tall:.2} m high, {far:.1} m away at most, {free} of 360 get away");
    println!("lowest eye {least:.2} m, steepest step {steepest:.2}, bounds {low} {high}");
    assert!(free > 300, "too many get stuck: {free}");
}
