use super::*;

const WIDE: f32 = 16. / 9.;

fn open(a: Vec3, b: Vec3, _: f32) -> f32 {
    a.distance(b)
}

/// Nothing hangs there.
fn bare(a: Vec3, b: Vec3) -> f32 {
    a.distance(b)
}

fn start() -> Camera {
    control(Vec3::Z * EYE, Vec3::Y)
}

fn project(camera: Camera, point: Vec3, w: u32, h: u32) -> Vec2 {
    let [eye, direction, right, up] = camera.vectors(w, h);
    let d = point - eye.truncate();
    let axis = |v: Vec3| d.dot(v) / (d.dot(direction.truncate()) * v.length_squared());
    Vec2::new(
        0.5 + 0.5 * axis(right.truncate()),
        0.5 - 0.5 * axis(up.truncate()),
    )
}

#[test]
fn horizon_head_and_heels_stay_in_frame() {
    for [w, h] in [[2560, 1440], [1280, 960], [3440, 1440], [5120, 1440]] {
        let view = Chase::default().follow(start(), 0., w as f32 / h as f32, open, bare);
        let head = project(view, Vec3::Z * 1.78, w, h);
        let heels = project(view, Vec3::ZERO, w, h);
        let trailing = project(view, Vec3::new(0., -0.56, 0.025), w, h);
        let horizon = project(view, Vec3::Y * 500., w, h);
        assert!((0.39..0.49).contains(&head.x));
        assert!((0.19..0.32).contains(&head.y));
        assert!((0.80..0.92).contains(&heels.y));
        assert!(trailing.y < 0.99, "trailing heel {trailing} at {w} x {h}");
        assert!((0.18..0.32).contains(&horizon.y));
    }
}

#[test]
fn medium_obstruction_keeps_the_boot_line_in_frame() {
    for cm in 240..=348 {
        let limit = cm as f32 * 0.01;
        let short = |from: Vec3, to: Vec3, _| from.distance(to).min(limit);
        let view = Chase::default().follow(start(), 0., WIDE, short, bare);
        let head = project(view, Vec3::Z * 1.78, 2560, 1440);
        let heels = project(view, Vec3::ZERO, 2560, 1440);
        assert!(head.y > 0.06 && heels.y < 0.97, "{limit} m arm");
    }
}

#[test]
fn orbit_tracks_the_mouse_without_changing_the_control_eye() {
    let mut chase = Chase::default();
    let mut player = start();
    chase.follow(player, 0., WIDE, open, bare);
    let orbit = control(player.eye, Vec3::X);
    let view = chase.follow(orbit, 1. / 30., WIDE, open, bare);
    assert_eq!(view.forward, orbit.forward);
    assert!(view.eye.x < -3. && view.eye.y < 0.);
    for dir in [Vec3::Z, -Vec3::Z] {
        player.forward = dir;
        limit_pitch(&mut player);
        assert!(player.forward.is_normalized());
        assert!(player.forward.z.abs() <= 0.90);
        assert_eq!(player.eye, start().eye);
    }
}

#[test]
fn a_running_turn_uphill_has_the_same_framing_at_different_rates() {
    let advance = |hz: u32| {
        let mut chase = Chase::default();
        let mut player = start();
        let mut view = chase.follow(player, 0., WIDE, open, bare);
        let dt = 1. / hz as f32;
        for i in 1..=hz {
            player.eye = start().eye + Vec3::new(2.4, 3.2, 0.8) * (i as f32 * dt);
            view = chase.follow(player, dt, WIDE, open, bare);
        }
        assert!(chase.range > DISTANCE + 0.20);
        assert!(chase.lag.z > 0.07 && chase.lag.z < 0.1);
        assert_eq!(view, chase.follow(player, 0., WIDE, open, bare));
        view.eye
    };
    let reference = advance(144);
    for hz in [8, 20, 30, 60] {
        assert!(reference.distance(advance(hz)) < 0.0001);
    }
}

#[test]
fn a_wall_retracts_immediately_then_releases_without_popping() {
    let mut chase = Chase::default();
    let wide = chase.follow(start(), 0., WIDE, open, bare);
    let wall = |from: Vec3, to: Vec3, radius: f32| {
        let ray = to - from;
        let t = (from.y + 0.33 - radius) / -ray.y;
        t.min(1.) * ray.length()
    };
    let close = chase.follow(start(), 1. / 30., WIDE, wall, bare);
    assert!(close.eye.y >= -0.201 && close.eye.y <= 0.);
    assert!(close.eye.z > 1.82);
    assert_eq!(close.forward, wide.forward);
    let next = chase.follow(start(), 1. / 60., WIDE, open, bare);
    assert!(next.eye.y < close.eye.y);
    assert!(next.eye.distance(close.eye) < 0.4);
    let mut view = next;
    for _ in 0..90 {
        view = chase.follow(start(), 1. / 60., WIDE, open, bare);
    }
    assert!(wide.eye.distance(view.eye) < 0.002);
}

#[test]
fn the_lens_glides_before_leaves_at_any_rate() {
    let bush = |from: Vec3, to: Vec3| from.distance(to).min(2.);
    let arm = |view: Camera| view.eye.y.abs();
    let ends = [30, 60, 144].map(|hz| {
        let mut chase = Chase::default();
        let far = arm(chase.follow(start(), 0., WIDE, open, bare));
        let dt = 1. / hz as f32;
        let mut last = far;
        let mut run = |view: fn(Vec3, Vec3) -> f32, frames: usize| {
            for _ in 0..frames {
                let now = arm(chase.follow(start(), dt, WIDE, open, view));
                assert!((now - last).abs() < 12. * dt, "{last} to {now} at {hz}");
                last = now;
            }
            last
        };
        let near = run(bush, hz);
        assert!((1.7..2.1).contains(&near) && far > 3.2, "{far} {near}");
        assert!((run(bare, 3 * hz) - far).abs() < 0.02);
        near
    });
    assert!(
        ends.iter().all(|end| (end - ends[0]).abs() < 0.01),
        "{ends:?}"
    );
    // After a cut there is nothing to glide from.
    let cut = Chase::default().follow(start(), 0., WIDE, open, bush);
    assert!((arm(cut) - ends[2]).abs() < 0.05);
}

#[test]
fn a_low_beam_and_a_side_wall_still_leave_a_safe_shoulder() {
    let mut count = 0;
    let corner = |from: Vec3, to: Vec3, radius: f32| {
        count += 1;
        let ray = to - from;
        let mut t = 1_f32;
        for (component, gap) in [(-ray.y, 0.24), (ray.x, 0.26), (ray.z, 1.82 - from.z)] {
            if component > 0. {
                t = t.min((gap - radius) / component);
            }
        }
        t * ray.length()
    };
    let view = Chase::default().follow(start(), 0., WIDE, corner, bare);
    assert!(count <= 5);
    assert!(view.eye.x < -0.24 && view.eye.y >= -0.111 && view.eye.z <= 1.82 - TIGHT_RADIUS + 1e-5);
    assert_eq!(view.forward, start().forward);
}

#[test]
fn zoom_is_bounded_and_teleport_discards_the_old_wall_and_velocity() {
    let mut chase = Chase::default();
    chase.zoom(60.);
    let near = chase.follow(start(), 1. / 30., WIDE, open, bare);
    assert!(near.eye.y > -1.8 && near.eye.y < -1.5);
    assert!(near.eye.z > 1.70);
    assert!(project(near, Vec3::Z * 1.78, 2560, 1440).y > 0.1);
    chase.zoom(-60.);
    let next = chase.follow(start(), 1. / 60., WIDE, open, bare);
    assert!(next.eye.y < near.eye.y && next.eye.y > -2.);
    chase.follow(start(), 1. / 30., WIDE, |_, _, _| 0.1, bare);
    let reset = control(start().eye + Vec3::Y * 24., Vec3::Y);
    let view = chase.follow(reset, 0., WIDE, open, bare);
    assert!(view.eye.y < 19. && view.eye.y > 18.6);
    assert_eq!(chase.lag, Vec3::ZERO);
}

#[test]
#[ignore = "requires a prepared Village"]
fn prepared_village_lens() {
    use crate::{footing::Footing, scene::Scene};
    use std::collections::BTreeMap;
    fn orbit(floor: &Footing, at: Vec2) -> usize {
        let eye = floor.step(at.extend(EYE), Vec3::ZERO);
        assert!(eye.truncate().distance(at) < 0.01, "blocked path {at}");
        let feet = eye - Vec3::Z * EYE;
        let pivot = feet + Vec3::Z * PIVOT;
        let cast = |a, b, r| floor.camera_distance(a, b, r);
        let mut chase = Chase::default();
        let tilts = [-0.75_f32, -0.2, 0.25];
        for tilt in tilts {
            for j in 0..24 {
                let heading = Vec2::from_angle((15. * j as f32).to_radians());
                let mut player = control(eye, heading.extend(0.));
                player.forward = heading.extend(tilt.tan()).normalize();
                let p = chase.follow(player, 1. / 30., WIDE, cast, bare).eye;
                let gap = p - feet;
                // Recast the actual lens independently, keeping 4 cm of wall
                // clearance and allowing 2 mm for conservative sweep tolerance.
                assert!(
                    cast(pivot, p, 0.04) + 0.002 >= p.distance(pivot),
                    "occluded from {at} to {p}"
                );
                assert!(
                    gap.z >= 1.79 || gap.truncate().length() >= 0.22,
                    "inside body at {at} with offset {gap}"
                );
            }
        }
        tilts.len() * 24
    }

    let path = &crate::scene::prepared_village();
    let plants = path.with_extension("plants.json");
    let plants = plants.exists().then_some(&*plants);
    let scene = Scene::load_for_view(path, None, plants, &[], &[], &[]).unwrap();
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    drop(scene);
    let spawn = floor.step(Vec3::new(2.6833334, 10.833333, 0.), Vec3::ZERO);
    let facing = control(spawn, Vec3::new(1.16_f32.sin(), -1.16_f32.cos(), 0.));
    let clear = |a, b, r| floor.camera_distance(a, b, r);
    let lens = Chase::default().follow(facing, 0., WIDE, clear, bare);
    let heels = project(lens, spawn - Vec3::Z * EYE, 2560, 1440);
    let head = project(lens, spawn + Vec3::Z * (1.78 - EYE), 2560, 1440);
    println!(
        "Yard post framing, lens {}, head {head}, heels {heels}",
        lens.eye
    );
    assert!(head.y > 0.06 && heels.y < 0.97);
    let mut frames = 0;
    for (source, routes) in [
        (
            include_str!("../../../fixtures/holding/paths.json"),
            &["gate", "barn", "south", "north"][..],
        ),
        (
            include_str!("../../../fixtures/holding/valley.json"),
            &["church", "north_door"][..],
        ),
        (
            include_str!("../../../fixtures/holding/east.json"),
            &["lane_to_hall"][..],
        ),
    ] {
        let paths: BTreeMap<String, Vec<[f32; 2]>> = serde_json::from_str(source).unwrap();
        for &route in routes {
            for pair in paths[route].windows(2) {
                let a = Vec2::from(pair[0]);
                let b = Vec2::from(pair[1]);
                let n = (a.distance(b) / 0.4).ceil().max(1.) as u32;
                for i in 0..=n {
                    frames += orbit(&floor, a.lerp(b, i as f32 / n as f32));
                }
            }
        }
    }
    println!("Checked {frames} Village lens positions.");
}

/// The man he is locked on to gives up, and the next one is another. The view
/// goes over to him as gently as it came to the first.
#[test]
fn the_view_goes_over_to_the_next_man_gently() {
    let mut camera = control(Vec3::Z * 1.6, Vec3::NEG_Y);
    let mut gaze = Gaze::default();
    let dt = 1. / 120.;
    let men = [0f32, 0.75].map(|off| Vec3::new(off.sin(), -off.cos(), 0.) * 2.4 + Vec3::Z * 1.3);
    let mut seen = vec![];
    for i in 0..360 {
        gaze.keep_to(&mut camera, men[usize::from(i >= 180)], Vec2::ZERO, dt);
        seen.push(Vec2::NEG_Y.angle_to(camera.forward.truncate()));
    }
    let turn = |w: &[f32]| (w[1] - w[0]) / dt;
    let speeds: Vec<f32> = seen.windows(2).map(turn).collect();
    let most = speeds.iter().fold(0f32, |m, v| m.max(v.abs()));
    let push = speeds
        .windows(2)
        .map(turn)
        .fold(0f32, |m, v| m.max(v.abs()));
    println!("{most:.2} rad/s, pushed {push:.0} rad/s2");
    assert!((seen[359] - 0.75).abs() < 0.03);
    assert!(most < 3.2 && push < 20.);
}
