//! Exercise the same camera, room geometry and swept movement as the live
//! viewer without a window, a Vulkan device or a generated material pack.
use super::*;
use crate::{scene::Camera, tour, viewer::turn};
use std::{f32::consts::PI, path::Path, sync::OnceLock};

fn room() -> &'static Footing {
    static ROOM: OnceLock<Footing> = OnceLock::new();
    ROOM.get_or_init(|| {
        let scene = Scene::load(Path::new("fixtures/aperture/aperture.json")).unwrap();
        Footing::new(&scene).unwrap()
    })
}

#[test]
fn manual_step_is_available_throughout_the_guided_lap() {
    let floor = room();
    const N: usize = 12 * 60;
    let camera = |i: usize| tour::camera((i % N) as f64 / N as f64, floor);
    for i in 0..N {
        let here = camera(i);
        let next = camera(i + 1);
        let p = here.eye;
        // Include the last-to-first chord. A forced snap home or a missed
        // shoulder contact must not masquerade as a smooth camera takeover.
        assert!(floor.clear(p.truncate()), "blocked pose {i}");
        assert!(floor.step(p, Vec3::ZERO).abs_diff_eq(p, 0.001));
        let end = floor.step(p, next.eye - p);
        assert!(end.abs_diff_eq(next.eye, 0.001), "obstructed chord {i}");

        // Include diagonal keys and downward views of the board. Travel
        // speed is measured horizontally, regardless of camera pitch.
        let forward = here.forward.with_z(0.).normalize();
        let right = forward.cross(Vec3::Z);
        for direction in [
            forward,
            -forward,
            right,
            -right,
            forward + right,
            forward - right,
            -forward + right,
            -forward - right,
        ] {
            let axis = direction.normalize();
            let wanted = axis * (1.25 / 60.);
            let eye = floor.step(p, wanted);
            assert!(
                eye.truncate().abs_diff_eq((p + wanted).truncate(), 1.0e-5),
                "first step from pose {i} in direction {axis} stopped at {eye}"
            );
            assert!(floor.clear(eye.truncate()));
            // A long frame can meet the post. Contact must still leave
            // at least one normal frame of travel and a supported eye.
            let long = floor.step(p, 0.05 * 1.25 * axis);
            assert!(floor.clear(long.truncate()));
            assert!((long - p).dot(axis) >= wanted.length() - 1.0e-5);
            assert!(p.truncate().distance(long.truncate()) <= 0.06251);
            assert!((long.z - p.z).abs() < 0.005);
        }
    }
}

#[test]
fn rapid_half_turns_at_extreme_pitch_preserve_horizontal_control() {
    let floor = room();
    let eye = floor.step(Vec3::new(0., -2.32, 1.6), Vec3::ZERO);
    let mut camera = Camera::new(eye, eye + Vec3::Y, 45.).unwrap();
    for sign in [1., -1., 1., -1.] {
        turn(&mut camera, PI, sign * 8.);
        assert_eq!(camera.eye, eye);
        let [_, view, right, up] = camera.vectors(1920, 1080);
        let heading = view.truncate().with_z(0.).normalize();
        assert!(heading.abs_diff_eq(-sign * Vec3::Y, 1.0e-5));
        assert!(
            right
                .truncate()
                .normalize()
                .abs_diff_eq(-sign * Vec3::X, 1.0e-5)
        );
        assert!(up.z > 0. && sign * view.z > 0.99);
        assert!(view.dot(right).abs() < 1.0e-6 && view.dot(up).abs() < 1.0e-6);
        assert!((view.length_squared() - 1.).abs() < 1.0e-6);
        let next = floor.step(eye, heading * (1.25 * 0.05));
        assert!((next.y - eye.y + sign * 0.0625).abs() < 1.0e-6);
    }
}

#[test]
fn walking_into_either_side_wall_preserves_slide_at_different_frame_rates() {
    let floor = room();
    for sign in [1., -1.] {
        let start = Vec3::new(1.55 * sign, -2.97, EYE);
        let velocity = Vec3::new(0.75 * sign, 1., 0.);
        let stop = floor.step(start, velocity);
        assert!(stop.x * sign > start.x * sign && stop.x * sign < 1.81);
        assert!((stop.y - start.y - 1.).abs() < 1.0e-5);
        for hz in [20, 60, 144, 240] {
            let mut eye = start;
            for _ in 0..hz {
                eye = floor.step(eye, velocity / hz as f32);
                assert!(floor.clear(eye.truncate()));
            }
            assert!(
                eye.abs_diff_eq(stop, 0.0001),
                "slide at {hz} Hz ended at {eye}"
            );
            let away = floor.step(eye, -sign * Vec3::X * 0.0625);
            assert!((away.x - eye.x + sign * 0.0625).abs() < 1.0e-6);
        }
    }
}

#[test]
fn leaving_flight_keeps_a_valid_location_or_recovers_before_travel() {
    let floor = room();
    let home = floor.step(floor.home.extend(EYE), Vec3::ZERO);
    let safe = floor.step(Vec3::new(1.30, -2.20, EYE), Vec3::ZERO);
    assert_ne!(safe, home);
    for altitude in [-2., 3.5] {
        assert_eq!(floor.step(safe.with_z(altitude), Vec3::ZERO), safe);
    }
    let stride = Vec3::Y * (1.25 / 60.);
    for blocked in [
        Vec3::new(-0.48, -1.43, 3.), // post
        Vec3::new(0.15, -0.6, 2.),   // board and shutter sweep
        Vec3::new(1., -6., 1.6),     // outside the floor
    ] {
        assert!(!floor.clear(blocked.truncate()));
        // Discard the attempted stride on the recovery frame only.
        let recovered = floor.step(blocked, stride);
        assert_eq!(recovered, home);
        let next = floor.step(recovered, stride);
        assert!((next.y - home.y - stride.y).abs() < 1.0e-6);
    }
}
