use super::*;
use crate::footing::{Obstacle, Rect};
use std::time::Instant;

fn flat() -> Footing {
    Footing {
        floor: Floor {
            bounds: Rect {
                lo: Vec2::ZERO,
                hi: Vec2::splat(4.),
            },
            scale: Vec2::ONE,
            cols: 5,
            heights: vec![0.; 25],
        },
        blocks: vec![],
        added: 0,
        later: vec![],
        doors: vec![],
        aloft: None,
        moving: vec![],
        leaves: vec![],
        home: Vec2::splat(2.),
        camera: Some(Arc::default()),
        water: None,
        wades: false,
    }
}

fn geometry(floor: &mut Footing) -> &mut Geometry {
    Arc::get_mut(floor.camera.as_mut().unwrap()).unwrap()
}

#[test]
fn what_was_put_there_stays_when_the_movers_change() {
    let base = flat();
    let mut floor = base.clone();
    let solid = Obstacle {
        centre: Vec2::splat(2.),
        along: Vec2::X,
        half: Vec2::new(0.1, 0.5),
    };
    let walk = |floor: &Footing| {
        let mut eye = Vec3::new(1., 2., 1.);
        for _ in 0..10 {
            eye = floor.step(eye, Vec3::X * 0.2);
        }
        eye.x
    };
    floor.put(solid);
    floor.moving = Vec::new();
    assert_eq!(floor.lasting().collect::<Vec<_>>(), [solid.corners()]);
    assert!(!floor.clear(solid.centre) && !floor.holds(solid));
    assert!(walk(&floor) < 1.9);

    // The place is settled again from the bare ground.
    floor = base;
    assert_eq!(floor.lasting().count(), 0);
    assert!(floor.clear(solid.centre) && floor.holds(solid));
    assert!(walk(&floor) > 2.9);
}

#[test]
fn sphere_rounds_a_corner_and_survives_a_discontinuous_endpoint() {
    let mut arm = Arm::new(Vec3::new(-1., -0.08, 0.5), Vec3::new(6., -0.08, 0.5), 0.1);
    arm.stop(Vec3::ZERO, Vec3::ONE);
    assert!((arm.length - 0.94).abs() < 0.0005, "{}", arm.length);
    let mut clear = Arm::new(
        Vec3::new(-0.09, -0.09, -1.),
        Vec3::new(-0.09, -0.09, 3.),
        0.1,
    );
    clear.stop(Vec3::ZERO, Vec3::ONE);
    assert_eq!(clear.length, 4.);
}

#[test]
fn thin_wall_across_negative_brick_coordinates_keeps_both_clearances() {
    let mut floor = flat();
    let solids = &mut geometry(&mut floor).solids;
    for (low, high) in [(0., 0.8), (2.2, 5.2)] {
        let a = Vec3::new(-0.25, -1., low);
        let b = Vec3::new(-0.25, 1., low);
        let h = Vec3::Z * (high - low);
        solids.triangle(a, b, b + h);
        solids.triangle(a, b + h, a + h);
    }
    let check = |z| floor.camera_distance(Vec3::new(-1., -0.2, z), Vec3::new(1., -0.2, z), 0.125);
    for z in [0.4, 2.6, 3.98, 4.01] {
        assert!((check(z) - 0.625).abs() < 0.0005, "{}", check(z));
    }
    assert_eq!(check(1.3), 2.);
    assert_eq!(floor.camera_distance(Vec3::ONE, Vec3::ONE, 0.12), 0.);
    assert!((floor.camera_distance(Vec3::ONE, Vec3::new(1., 1., -1.), 0.12) - 0.88).abs() < 1.0e-4);
}

#[test]
fn gate_collision_rotates_with_the_moving_leaf() {
    let mut floor = flat();
    floor.moving.push(Obstacle {
        centre: Vec2::splat(2.),
        along: Vec2::X,
        half: Vec2::new(0.8, 0.06),
    });
    geometry(&mut floor).gate_heights.push([0., 1.]);
    let cast =
        |floor: &Footing, z| floor.camera_distance(Vec3::new(2., 0., z), Vec3::new(2., 4., z), 0.1);
    assert!((cast(&floor, 0.8) - 1.84).abs() < 0.0005);
    floor.moving[0].along = Vec2::Y;
    assert!((cast(&floor, 0.8) - 1.1).abs() < 0.0005);
    assert_eq!(cast(&floor, 1.2), 4.);
}

#[test]
fn a_falling_body_finds_walls_rails_and_gates_but_no_gravel() {
    let mut floor = flat();
    let solids = &mut geometry(&mut floor).solids;
    let mut sheet = |a: Vec3, b: Vec3, up: f32| {
        let h = Vec3::Z * up;
        solids.triangle(a, b, b + h);
        solids.triangle(a, b + h, a + h);
    };
    // A wall, two rails of a fence and a flat stone in the grass.
    sheet(Vec3::new(0.5, 3., 0.), Vec3::new(3.5, 3., 0.), 1.2);
    for z in [0.45, 1.0] {
        sheet(Vec3::new(1., 0.6, z), Vec3::new(1., 2.4, z), 0.08);
    }
    sheet(Vec3::new(2., 2., 0.), Vec3::new(2.3, 2., 0.), 0.05);
    let mut found = Vec::new();
    floor.walls(Vec2::ZERO, Vec2::splat(4.), &mut found);
    let solid = |found: &[Wall], p: Vec3| {
        found
            .iter()
            .any(|w| p.cmpge(w.low - 1e-4).all() && p.cmple(w.high + 1e-4).all())
    };
    for i in 0..=20 {
        let t = i as f32 / 20.;
        assert!(solid(&found, Vec3::new(0.5 + 3. * t, 3., 0.02 + 1.1 * t)));
        assert!(solid(&found, Vec3::new(1., 0.6 + 1.8 * t, 0.49)));
        assert!(!solid(&found, Vec3::new(1., 0.6 + 1.8 * t, 0.75)));
        assert!(!solid(&found, Vec3::new(2. + 0.3 * t, 2., 0.03)));
    }
    assert!(found.iter().all(|w| w.high.cmpgt(w.low).all()));
    assert!(found.len() < 12, "{} boxes", found.len());
    // Only what is near is asked for.
    found.clear();
    floor.walls(Vec2::new(1.6, 0.), Vec2::new(4., 2.6), &mut found);
    assert!(found.is_empty(), "{found:?}");
    // A gate half open keeps its angle.
    let along = Vec2::from_angle(0.7);
    floor.moving.push(Obstacle {
        centre: Vec2::new(3., 1.),
        along,
        half: Vec2::new(0.8, 0.06),
    });
    geometry(&mut floor).gate_heights.push([0., 1.]);
    floor.walls(Vec2::new(1.6, 0.), Vec2::new(4., 2.6), &mut found);
    for i in 0..=20 {
        let p = Vec2::new(3., 1.) + along * (0.08 * i as f32 - 0.8);
        assert!(solid(&found, p.extend(0.5)));
        assert!(!solid(&found, (p + along.perp() * 0.2).extend(0.5)));
    }
}

#[test]
fn subcell_footing_keeps_ruts_steps_shared_edges_and_outer_limits() {
    let mut floor = flat();
    floor.floor.heights[24] = 0.125;
    let grid = floor.floor.clone();
    let support = &mut geometry(&mut floor).support;
    support.terrain(&grid, Vec3::new(1., 1.5, -0.035));
    support.terrain(&grid, Vec3::new(1.5, 1.5, 0.04));
    support.cap(
        &grid,
        Vec3::new(1.8, 1.8, 0.056),
        Vec3::new(2.5, 1.8, 0.056),
        Vec3::new(1.8, 2.5, 0.056),
        true,
    );
    support.cap(
        &grid,
        Vec3::new(1.8, 1.8, 0.8),
        Vec3::new(2.5, 1.8, 0.8),
        Vec3::new(1.8, 2.5, 0.8),
        true,
    );
    for x in [0.99999, 1., 1.00001] {
        assert!((floor.ground_height(Vec2::new(x, 1.5)) + 0.035).abs() < 0.00001);
    }
    assert!((floor.ground_height(Vec2::splat(1.5)) - 0.04).abs() < 0.00001);
    assert!((floor.ground_height(Vec2::splat(2.)) - 0.056).abs() < 0.00001);
    // The slab lets nothing through. The rut beside it does.
    assert_eq!(floor.earthen(Vec2::splat(2.)), 0.);
    assert_eq!(floor.earthen(Vec2::new(1.2, 1.5)), 1.);
    assert_eq!(floor.ground_height(Vec2::splat(-3.)), 0.);
    assert_eq!(floor.ground_height(Vec2::splat(6.)), 0.125);
    let high = Vec3::new(1.5, 1.5, 1.);
    let near = floor.camera_distance(high, high - 2. * Vec3::Z, 0.045);
    assert!((0.89..=0.915).contains(&near));
}

// A few support probes hit actual gravel above the ground. Intersect those
// tops independently of the collision index before comparing to the boot.
fn tread(scene: &Scene, p: Vec3) -> f32 {
    let mut top = p.z;
    for part in scene.parts.iter().filter(|p| p.name.starts_with("Lane |")) {
        let first = part.first as usize * 3;
        let point = |i: u32| scene.vertices[i as usize].position.truncate();
        for ids in scene.indices[first..first + part.count as usize * 3].chunks_exact(3) {
            let a = point(ids[0]);
            let b = point(ids[1]) - a;
            let c = point(ids[2]) - a;
            let d = p - a;
            let n = b.cross(c);
            if n.z <= 0. {
                continue;
            }
            let (s, t) = (d.cross(c).z, b.cross(d).z);
            if s >= 0. && t >= 0. && s + t <= n.z {
                top = top.max(a.z + (s * b.z + t * c.z) / n.z);
            }
        }
    }
    top
}

#[test]
#[ignore = "requires a prepared Village"]
fn village_arm_and_surface_checks() {
    let path = &crate::scene::prepared_village();
    let plants = path.with_extension("plants.json");
    let resident = std::env::var_os("ENGLANDRPG_RESIDENT").map(std::path::PathBuf::from);
    let scene = Scene::load_for_view(
        path,
        None,
        plants.exists().then_some(&plants),
        resident.as_deref().as_slice(),
        &[],
        &[],
    )
    .unwrap();
    let mut floor = Footing::new(&scene).unwrap();
    let start = Instant::now();
    floor.prepare_camera(&scene);
    let geometry = floor.camera.as_ref().unwrap();
    println!(
        "build {:?}, {:.2} MiB solids, {:.2} MiB support, gate heights {:?}",
        start.elapsed(),
        geometry.solids.storage() as f64 / 1048576.,
        geometry.support.storage() as f64 / 1048576.,
        geometry.gate_heights
    );
    let view = |x, y, z| Vec3::new(x, y, floor.ground_height(Vec2::new(x, y)) + z);
    let wall = floor.camera_distance(view(-6., 11.25, 1.09), view(-6., 15., 1.09), 0.13);
    let door = floor.camera_distance(view(-7.35, 11.6, 1.09), view(-7.35, 14.87, 1.09), 0.13);
    let up = floor.camera_distance(view(-6., 12.5, 1.09), view(-6., 12.5, 5.), 0.13);
    let trunk = floor.camera_distance(view(-1.88, 14.81, 1.09), view(-1.88, 16.81, 1.09), 0.13);
    println!("wall {wall}, door {door}, up {up}, trunk {trunk}");
    let pivot = floor.step(Vec3::new(2.6833333, 10.833333, 0.), Vec3::ZERO)
        + Vec3::Z * (1.09 - crate::footing::EYE);
    let desired = Vec3::new(-0.566887, 11.910927, pivot.z + 0.6938);
    // The near yard post clips the shoulder-level arm, but a small lift
    // should clear the top without retracting across the entire yard.
    assert!((2.5..2.75).contains(&floor.camera_distance(pivot, desired, 0.13)));
    let above = desired + 0.28 * Vec3::Z;
    assert!((floor.camera_distance(pivot, above, 0.13) - pivot.distance(above)).abs() < 1e-5);
    assert!((1.2..1.75).contains(&wall));
    assert!(door > 3.26);
    assert!((0.55..2.6).contains(&up));
    assert!((0.45..0.95).contains(&trunk));
    let mut error = 0f32;
    let mut n = 0;
    for part in scene
        .parts
        .iter()
        .filter(|p| p.name.starts_with("Ground |"))
    {
        let start = part.first as usize * 3;
        for &id in scene.indices[start..start + part.count as usize * 3]
            .iter()
            .step_by(73)
        {
            let p = scene.vertices[id as usize].position.truncate();
            if (1.5..=4.).contains(&p.x) && (3.0..=16.).contains(&p.y) {
                let foot = floor.ground_height(p.truncate());
                let surface = if foot > p.z + 0.0006 {
                    tread(&scene, p)
                } else {
                    p.z
                };
                error = error.max((foot - surface).abs());
                n += 1;
            }
        }
    }
    println!("lane samples {n}, worst error {error}");
    assert!(n > 200 && error < 0.0006);
    let start = Instant::now();
    let mut sum = 0.;
    let pivots = [
        view(-7.35, 13., 1.09),
        view(2.68, 10.83, 1.09),
        view(-8.8, 15., 1.09),
        view(-12., 3., 1.09),
    ];
    let count = 20000;
    for frame in 0..count {
        let p = pivots[frame % pivots.len()];
        let d = Vec2::from_angle(frame as f32 * 0.117);
        sum += floor.camera_distance(p, p + 5.7 * d.extend(d.x * 0.7).normalize(), 0.13);
    }
    println!(
        "{} μs/cast across {count} casts, sum {sum}",
        start.elapsed().as_secs_f64() * 1e6 / count as f64
    );
    assert!(sum > 1000.);
    let walk = |walk: &Footing| {
        let now = Instant::now();
        let mut p = pivots[0];
        let mut result = Vec::with_capacity(4096);
        for i in 0..4096 {
            if i % 128 == 0 {
                p = pivots[(i / 128) % pivots.len()];
            }
            let d = Vec2::from_angle((i / 128) as f32 * 0.825);
            p = walk.step(p, (d * 0.017).extend(0.));
            result.push(p);
        }
        (result, now.elapsed())
    };
    let (indexed, fast) = walk(&floor);
    floor.camera = None;
    let (all, baseline) = walk(&floor);
    assert_eq!(indexed, all);
    println!("4096 Village steps, original {baseline:?}, indexed {fast:?}");
}

#[test]
fn a_hand_meets_the_slope_itself_and_not_the_block_around_it() {
    let mut floor = flat();
    let grade = Vec2::new(0.3, -0.2);
    for (i, z) in floor.floor.heights.iter_mut().enumerate() {
        *z = grade.dot(Vec2::new((i % 5) as f32, (i / 5) as f32));
    }
    let above = |p: Vec2, z: f32| p.extend(floor.ground_height(p) + z);
    let (a, b) = (Vec2::new(1.1, 1.9), Vec2::new(2.3, 1.2));
    // Along the slope, well under the highest corner of every cell.
    let (from, to) = (above(a, 0.05), above(b, 0.05));
    assert_eq!(floor.solid_distance(from, to, 0.01), from.distance(to));
    assert_eq!(floor.camera_distance(from, to, 0.01), 0.);
    // Straight down, and into the rising ground.
    let (from, to) = (above(a, 0.5), above(a, -0.5));
    let down = floor.solid_distance(from, to, 0.01);
    assert!((down - 0.49).abs() < 0.001, "{down}");
    let (from, to) = (above(a, 0.1), above(a, 0.1) + Vec3::X);
    let level = floor.solid_distance(from, to, 0.);
    assert!((level - 0.1 / 0.3).abs() < 0.001, "{level}");
    assert_eq!(floor.solid_distance(above(a, -0.01), to, 0.), 0.);
    // A wall across it still stops the hand.
    let solids = &mut geometry(&mut floor).solids;
    let (p, h) = (Vec3::new(1.5, 0., -1.), Vec3::Z * 4.);
    solids.triangle(p, p + Vec3::Y * 4., p + Vec3::Y * 4. + h);
    solids.triangle(p, p + Vec3::Y * 4. + h, p + h);
    let wall = floor.solid_distance(from, to, 0.);
    assert!((0.28..0.41).contains(&wall), "{wall}");
}

#[test]
fn the_lens_slides_over_the_pond_and_never_dips_into_it() {
    let floor = Footing::basin();
    let level = floor.water_level(Vec2::new(-54., -300.)).unwrap();
    let him = Vec3::new(-54., -300., level + 0.2);
    let low = him + Vec3::new(-2.5, 0., -0.9);
    assert_eq!(floor.over_water(low), low.with_z(level + LENS));
    let far = him.distance(low);
    assert!((floor.camera_distance(him, low, 0.13) - far).abs() < 1e-4);
    let high = him + Vec3::new(-2.5, 0., 0.9);
    assert_eq!(floor.over_water(high), high);
    let bank = Vec3::new(-64., -300., level - 1.);
    assert_eq!(floor.over_water(bank), bank);
}
