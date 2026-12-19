//! Local input and cursor tests. No desktop input, pointer warps or renderer.
use super::*;
use ElementState::{Pressed, Released};
use MouseButton::{Left, Right};

fn check_turn(input: &mut Input) {
    let mut view = scene::Camera::new(Vec3::ZERO, Vec3::Y, 62.).unwrap();
    let delta = input.raw_motion((13., -4.)).expect("mouse look detached");
    input.begin_pointer_turn(view, delta.0);
    turn(&mut view, delta.0, delta.1);
    assert!(view.forward.x > 0. && view.forward.z > 0.);
    let keys = input.camera_keys(1. / 60.);
    assert!((keys.pointer_yaw - view.forward.x.atan2(view.forward.y)).abs() < 1e-6);
    assert_eq!(input.camera_keys(1. / 60.).pointer_yaw, 0.);
}

#[test]
fn click_captures_until_explicit_release() {
    let mut input = Input::default();
    assert!(!input.wants_capture(Left, Pressed));
    input.focus(true);
    assert!(!input.wants_capture(Right, Pressed));
    assert!(input.wants_capture(Left, Pressed));
    assert_eq!(input.raw_motion((3., 4.)), None);
    let mut modes = Vec::new();
    input.capture(true, |mode| {
        modes.push(mode);
        mode == CursorGrabMode::Confined
    });
    assert_eq!(modes, [CursorGrabMode::Locked, CursorGrabMode::Confined]);
    assert!(input.captured);
    assert!(!input.wants_capture(Left, Released));
    assert!(!input.wants_capture(Left, Pressed));
    assert_eq!(input.raw_motion((0., 0.)), None);
    assert_eq!(input.raw_motion((f64::INFINITY, 1.)), None);
    check_turn(&mut input);
    assert_eq!(input.capture_key(K::Space), None);
    assert_eq!(input.capture_key(K::Escape), Some(false));
    input.capture(false, |mode| {
        assert_eq!(mode, CursorGrabMode::None);
        true
    });
    assert_eq!(input.raw_motion((3., 4.)), None);
    assert_eq!(input.capture_key(K::Escape), None);
    for enabled in [true, false] {
        let toggle = input.capture_key(K::Tab).unwrap();
        assert_eq!(toggle, enabled);
        input.capture(toggle, |_| true);
        assert_eq!(input.captured, enabled);
    }
    input.capture(true, |_| false);
    assert!(!input.captured && input.wants_capture(Left, Pressed));
}

#[test]
fn shift_runs_without_diagonal_boost_and_a_load_keeps_both_feet_down() {
    for shift in [K::ShiftLeft, K::ShiftRight] {
        let mut input = Input::default();
        input.focus(true);
        let dt = 0.1;
        input.key(K::KeyW, Pressed, false, false);
        assert!((input.camera_keys(dt).travel(Vec3::Y, dt).y - 0.185).abs() < 1e-6);
        input.key(shift, Pressed, false, false);
        input.key(K::KeyD, Pressed, false, false);
        let diagonal = input.camera_keys(dt).travel(Vec3::Y, dt);
        assert_eq!(diagonal.x, diagonal.y);
        assert!((diagonal.length() - 0.4).abs() < 1e-6);
        input.key(K::KeyE, Pressed, false, false);
        let mut keys = input.camera_keys(dt);
        keys.carrying();
        let loaded = keys.travel(Vec3::Y, dt);
        assert_eq!(loaded.z, 0.);
        assert!((loaded.length() - 0.125).abs() < 1e-6);
        input.key(K::KeyE, Released, false, false);
        input.key(shift, Released, false, false);
        let walk = input.camera_keys(dt).travel(Vec3::Y, dt);
        assert!((walk.length() - 0.185).abs() < 1e-6);
        input.focus(false);
        assert!(!input.camera_keys(dt).takes_over());
    }
}

#[test]
fn a_shift_tap_does_not_boost_a_held_walk_or_a_later_tap() {
    let mut input = Input::default();
    input.focus(true);
    let dt = 0.125;
    input.key(K::KeyW, Pressed, false, false);
    input.camera_keys(dt);
    for key in [K::ArrowLeft, K::KeyA] {
        input.key(K::ShiftLeft, Pressed, false, false);
        input.key(key, Pressed, false, false);
        input.key(key, Released, false, false);
        input.key(K::ShiftLeft, Released, false, false);
        let keys = input.camera_keys(dt);
        assert!(!keys.running);
        assert!((keys.travel(Vec3::Y, dt).length() - WALK_SPEED * dt).abs() < 1e-6);
    }
    input.key(K::KeyW, Released, false, false);
    input.key(K::ShiftRight, Pressed, false, false);
    input.key(K::ArrowRight, Pressed, false, false);
    input.key(K::ShiftRight, Released, false, false);
    input.key(K::KeyD, Pressed, false, false);
    input.key(K::KeyD, Released, false, false);
    let keys = input.camera_keys(dt);
    assert!(
        keys.travel(Vec3::Y, dt)
            .distance(Vec3::X * (WALK_SPEED / 60.))
            < 1e-6
    );
}

#[test]
fn running_diagonally_follows_the_combined_mouse_and_arrow_arc() {
    let scene = Scene::load(std::path::Path::new("fixtures/aperture/aperture.json")).unwrap();
    let floor = Footing::new(&scene).unwrap();
    let start = floor.step(Vec3::new(0., -3.1, 1.6), Vec3::ZERO);
    for hz in [8, 16, 20, 32, 44, 60, 144, 240] {
        let dt = live_step(1. / hz as f32);
        // Right arrow and a mouse turn at half that rate, in either
        // direction. Starting north, W+D travels northeast at full speed.
        for sign in [-1., 1.] {
            let mut view = scene::Camera::new(start, start + Vec3::Y, 62.).unwrap();
            let mut input = Input::default();
            input.focus(true);
            input.capture(true, |_| true);
            for k in [K::ShiftLeft, K::KeyW, K::KeyD, K::ArrowRight] {
                assert!(input.key(k, Pressed, false, false));
            }
            let rate = 1.3 * (1. + 0.5 * sign);
            let diagonal = std::f32::consts::FRAC_PI_4;
            for frame in 1..=hz / 4 {
                let motion = (250. * f64::from(sign * dt), -32. * f64::from(dt));
                let (dx, dy) = input.raw_motion(motion).unwrap();
                input.begin_pointer_turn(view, dx);
                turn(&mut view, dx, dy);
                let keys = input.camera_keys(dt);
                turn(&mut view, keys.yaw * dt, keys.tilt * dt);
                let (eye, landed) = keys.walk(&floor, view, dt);
                assert!(!landed && floor.clear(eye.truncate()));
                assert!(eye.truncate().distance(view.eye.truncate()) <= RUN_SPEED * dt + 1e-5);
                view.eye = eye;
                let end = diagonal + rate * frame as f32 * dt;
                let expected = start
                    + (RUN_SPEED / rate)
                        * Vec3::new(diagonal.cos() - end.cos(), end.sin() - diagonal.sin(), 0.);
                assert!(
                    eye.truncate().distance(expected.truncate()) < 0.0001,
                    "{hz} Hz, mouse {sign}, frame {frame}, {eye:?} vs {expected:?}"
                );
            }
        }
    }
}

#[test]
fn run_sweeps_against_the_room_wall_even_after_a_frame_stall() {
    let scene = Scene::load(std::path::Path::new("fixtures/aperture/aperture.json")).unwrap();
    let floor = Footing::new(&scene).unwrap();
    let mut view = tour::camera(0.5, &floor);
    let keys = CameraKeys {
        axes: Vec3::Y,
        running: true,
        ..CameraKeys::default()
    };
    view.forward = Vec3::Y;
    for _ in 0..16 {
        let (next, corrected) = keys.walk(&floor, view, live_step(1.));
        assert!(!corrected && floor.clear(next.truncate()));
        assert!(next.y >= view.eye.y && next.y - view.eye.y <= 0.5001);
        assert_eq!(floor.step(next, Vec3::ZERO), next);
        view.eye = next;
    }
    assert_eq!(keys.walk(&floor, view, live_step(1.)), (view.eye, false));
}

#[cfg(target_os = "windows")]
#[test]
fn hidden_windows_capture_requests_and_local_mouse_look() {
    use winit::platform::windows::EventLoopBuilderExtWindows;

    #[derive(Default)]
    struct Probe {
        checked: bool,
    }
    impl ApplicationHandler for Probe {
        fn resumed(&mut self, event_loop: &ActiveEventLoop) {
            let window = event_loop
                .create_window(
                    Window::default_attributes()
                        .with_active(false)
                        .with_visible(false)
                        .with_inner_size(PhysicalSize::new(320, 180)),
                )
                .unwrap();
            assert_eq!(window.is_visible(), Some(false));
            assert!(!window.has_focus());
            let mut input = Input::default();
            let mut accepted = 0;
            for lose_focus in [false, true] {
                // Only the input state is focused. The OS window remains
                // hidden and inactive, so winit cannot clip the desktop.
                input.window_focus(&window, true);
                assert!(input.wants_capture(Left, Pressed));
                assert!(!window.has_focus());
                input.grab_window(&window, true);
                if input.captured {
                    accepted += 1;
                } else {
                    // Some backends reject a grab on an inactive surface.
                    // Keep the failure visible in the test report.
                    assert!(input.raw_motion((1., 1.)).is_none());
                    input.capture(true, |_| true);
                }
                assert!(!input.wants_capture(Left, Released));
                check_turn(&mut input);
                input.key(K::KeyW, Pressed, false, false);
                if lose_focus {
                    input.window_focus(&window, false);
                    assert!(input.held.is_empty());
                } else {
                    assert!(input.key(K::Escape, Pressed, false, false));
                    let enabled = input.capture_key(K::Escape).unwrap();
                    input.grab_window(&window, enabled);
                    input.key(K::Escape, Released, false, false);
                    input.key(K::KeyW, Released, false, false);
                }
                assert!(!input.captured && !window.has_focus());
                assert!(input.raw_motion((13., -4.)).is_none());
            }
            println!(
                "Hidden Windows capture requests accepted {accepted}/2, local fallback {}/2. \
                 Local turns, Escape and focus loss checked. Physical cursor and hardware delivery unobserved.",
                2 - accepted
            );
            self.checked = true;
            event_loop.exit();
        }

        fn window_event(&mut self, _: &ActiveEventLoop, _: WindowId, _: WindowEvent) {}
    }
    let event_loop = EventLoop::builder().with_any_thread(true).build().unwrap();
    let mut probe = Probe::default();
    event_loop.run_app(&mut probe).unwrap();
    assert!(probe.checked);
}
