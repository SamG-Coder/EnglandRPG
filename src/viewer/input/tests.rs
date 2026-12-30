//! Local input and cursor tests. No desktop input, pointer warps or renderer.
use super::*;
use crate::{scene::Scene, tour, viewer::live_step};
use ElementState::{Pressed, Released};
use MouseButton::{Left, Right};
use winit::dpi::PhysicalPosition;
#[cfg(target_os = "windows")]
use winit::{
    application::ApplicationHandler,
    dpi::PhysicalSize,
    event::WindowEvent,
    event_loop::{ActiveEventLoop, EventLoop},
    window::WindowId,
};

#[test]
fn controller_pace_is_radial_and_keys_can_take_over() {
    let mut input = Input::new(true);
    input.keep_journal();
    for way in [Vec2::Y, Vec2::ONE.normalize()] {
        for pace in [0.5, 1.] {
            input.stick(way * pace, false);
            for _ in 0..2 {
                let d = input.camera_keys(0.1).travel(Vec3::Y, 0.1);
                assert!(
                    d.truncate()
                        .abs_diff_eq(way * pace * WALK_SPEED * 0.1, 1e-6)
                );
            }
        }
    }
    input.stick(Vec2::X * 0.5, true);
    assert!(input.reins(Vec3::Y).fast);
    assert_eq!(input.reins(Vec3::Y).way, Some(Vec2::X));
    input.key(K::KeyW, Pressed, false, false);
    let keys = input.camera_keys(0.1);
    assert_eq!(keys.axes, Vec3::Y);
    assert!(keys.running);
    input.button(K::KeyZ, Pressed);
    input.focus(false);
    assert!(input.released());
    assert!(!input.camera_keys(0.1).takes_over());
    let acts = input.take_acts();
    assert!(matches!(acts[0].1, Act::Stick(_, false)));
    assert!(matches!(acts.last().unwrap().1, Act::Release));
}

#[test]
fn controller_edges_keep_their_time_and_do_not_release_the_keyboard() {
    let mut input = Input::new(true);
    input.keep_journal();
    let at = Instant::now() - std::time::Duration::from_millis(5);
    input.key(K::KeyZ, Pressed, false, false);
    input.sampled = Some(at);
    input.button(K::KeyX, Pressed);
    input.button(K::KeyX, Released);
    input.button(K::KeyZ, Pressed);
    input.button(K::KeyZ, Released);
    assert!(input.holds(K::KeyZ));
    assert!(matches!(
        input.take_acts().as_slice(),
        [
            (_, Act::Key(K::KeyX, true)),
            (_, Act::Key(K::KeyX, false)),
            (_, Act::Key(K::KeyZ, true))
        ]
    ));
}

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
fn opening_a_menu_cancels_the_whole_step_but_a_camera_cut_keeps_held_keys() {
    let mut input = Input::new(true);
    let dt = 1. / 60.;
    let view = scene::Camera::new(Vec3::ZERO, Vec3::Y, 62.).unwrap();
    for menu in [false, true] {
        for key in [K::ShiftLeft, K::KeyW, K::KeyD] {
            assert!(input.key(key, Pressed, false, false));
        }
        input.key(K::KeyD, Released, false, false);
        input.begin_pointer_turn(view, 0.25);
        if menu {
            input.cancel_motion();
        } else {
            input.clear_pending();
        }
        let keys = input.camera_keys(dt);
        assert_eq!(keys.axes, if menu { Vec3::ZERO } else { Vec3::Y });
        assert_eq!(keys.running, !menu);
        assert_eq!(keys.pointer_yaw, 0.);
        assert!(keys.pitch_before_pointer.is_none());
        assert_eq!(input.released(), menu);
        input.cancel_motion();
    }
}

#[test]
fn the_click_that_catches_the_mouse_is_no_blow() {
    let mut input = Input::new(true);
    input.keep_journal();
    assert!(input.click(Left, Pressed, true));
    input.capture(true, |_| true);
    assert!(input.take_acts().is_empty());
    // He still holds the button, and lets it go. Only the next click strikes.
    assert!(!input.click(Left, Released, true));
    let struck = |input: &mut Input| {
        let mut acts = input.take_acts().into_iter();
        acts.any(|(_, act)| matches!(act, Act::Strike(true)))
    };
    assert!(!struck(&mut input));
    assert!(!input.click(Left, Pressed, true));
    assert!(struck(&mut input));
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

#[test]
fn focus_requires_a_fresh_key_press() {
    for k in [
        K::Tab,
        K::KeyW,
        K::KeyP,
        K::KeyR,
        K::KeyO,
        K::KeyJ,
        K::KeyK,
        K::KeyU,
        K::KeyI,
        K::KeyM,
        K::KeyN,
        K::F6,
        K::F11,
        K::Escape,
    ] {
        let mut input = Input::default();
        assert!(!input.key(k, Pressed, false, false));
        input.focus(true);
        assert!(input.key(k, Pressed, false, false));
        assert!(!input.key(k, Pressed, false, false));
        input.capture(true, |_| true);
        input.focus(false);
        assert!(input.held.is_empty() && !input.captured);
        // Focus events and synthesized keyboard events may interleave.
        assert!(!input.key(k, Pressed, true, false));
        input.focus(true);
        assert!(!input.key(k, Pressed, true, false));
        assert!(!input.key(k, Pressed, false, true));
        assert!(input.held.is_empty());
        assert!(!input.key(k, Released, false, false));
        assert!(input.key(k, Pressed, false, false));
        assert!(input.held.contains(&k));
        assert!(!input.key(k, Released, true, false));
        assert!(!input.held.contains(&k));
    }
}

#[test]
fn look_clamped_at_the_pole_preserves_a_settled_camera() {
    for direction in [-1., 1.] {
        let mut c = scene::Camera::new(Vec3::ZERO, Vec3::new(0.72, 1., 0.), 62.).unwrap();
        turn(&mut c, 0., 4. * direction);
        let limit = c;
        turn(&mut c, 0., 0.01 * direction);
        assert_eq!(c, limit);
        turn(&mut c, 0., -0.01 * direction);
        assert_ne!(c, limit);
    }
}

#[test]
fn taps_take_over_once_and_held_keys_keep_full_speed() {
    let mut input = Input::default();
    input.focus(true);
    for k in [K::KeyW, K::KeyA, K::ArrowRight] {
        assert!(input.key(k, Pressed, false, false));
        assert!(!input.key(k, Released, false, false));
    }
    assert!(!input.camera_keys(0.).takes_over());
    let dt = 0.05;
    let keys = input.camera_keys(dt);
    assert!(keys.takes_over());
    let d = keys.travel(Vec3::Y, dt);
    assert!(d.x < 0. && d.y > 0.);
    assert!((d.length() - WALK_SPEED / 60.).abs() < 1e-6);
    assert!((keys.yaw * dt - 1. / 60.).abs() < 1e-6);
    assert!(!input.camera_keys(dt).takes_over());
    assert!(input.key(K::KeyW, Pressed, false, false));
    for _ in 0..3 {
        let d = input.camera_keys(dt).travel(Vec3::Y, dt);
        assert_eq!(d, Vec3::Y * dt * WALK_SPEED);
    }
    input.key(K::KeyW, Released, false, false);
    assert!(!input.camera_keys(dt).takes_over());
    for k in [K::ShiftRight, K::KeyQ] {
        assert!(input.key(k, Pressed, false, false));
    }
    for k in [K::KeyQ, K::ShiftRight] {
        input.key(k, Released, false, false);
    }
    let fast = 1. / 120.;
    let d = input.camera_keys(fast).travel(Vec3::Y, fast);
    assert_eq!(d, -Vec3::Z * fast * RUN_SPEED);
}
#[test]
fn cancel_short_taps_on_focus_loss_or_camera_restore() {
    let mut input = Input::default();
    input.focus(true);
    for action in [None, Some(K::KeyP), Some(K::KeyR)] {
        assert!(input.key(K::KeyD, Pressed, false, false));
        input.key(K::KeyD, Released, false, false);
        if let Some(k) = action {
            assert!(input.key(k, Pressed, false, false));
            input.key(k, Released, false, false);
        } else {
            input.focus(false);
            input.focus(true);
        }
        assert!(!input.camera_keys(0.05).takes_over());
    }
    assert!(!input.key(K::KeyD, Pressed, true, false));
    assert!(!input.key(K::KeyD, Pressed, false, true));
    assert!(!input.camera_keys(0.05).takes_over());
    // A real tap after a reset is a new takeover.
    assert!(input.key(K::KeyD, Pressed, false, false));
    input.key(K::KeyD, Released, false, false);
    assert!(input.camera_keys(0.05).takes_over());
}
#[test]
fn only_effective_vertical_wheel_input_takes_over() {
    use MouseScrollDelta::{LineDelta, PixelDelta};
    let pixels = |x, y| PixelDelta(PhysicalPosition::new(x, y));
    assert_eq!(wheel_fov(62., LineDelta(1., 0.)), None);
    assert_eq!(wheel_fov(62., pixels(-12., 0.)), None);
    assert_eq!(wheel_fov(6., LineDelta(0., 1.)), None);
    assert_eq!(wheel_fov(3., LineDelta(0., 1.)), None);
    assert_eq!(wheel_fov(140., LineDelta(0., -1.)), None);
    assert!(wheel_fov(3., LineDelta(0., -1.)).unwrap() > 3.);
    assert!(wheel_fov(140., LineDelta(0., 1.)).unwrap() < 140.);
    assert_eq!(wheel_fov(110., LineDelta(0., -1.)), None);
    assert_eq!(
        wheel_fov(62., pixels(1., 80.)),
        wheel_fov(62., LineDelta(0., 1.))
    );
    assert!(wheel_fov(62., pixels(0., 80.)).unwrap() < 62.);
    assert!(wheel_fov(62., pixels(0., -80.)).unwrap() > 62.);
}

#[test]
fn a_mouse_turn_uses_the_ground_arc_once_per_frame() {
    let scene = Scene::load(std::path::Path::new("fixtures/aperture/aperture.json")).unwrap();
    let floor = Footing::new(&scene).unwrap();
    for hz in [8, 15, 20, 30, 44, 60, 144, 240] {
        let mut input = Input::default();
        input.focus(true);
        input.key(K::KeyD, ElementState::Pressed, false, false);
        let dt = live_step(1. / hz as f32);
        let mut view = tour::camera(0.5, &floor);
        // Five hundred counts per second to the left at a 62-degree
        // lens. Round cumulative counts to avoid losing short events.
        let mut previous = 0.;
        for k in 1..=2 * hz {
            let count = (-500. * k as f32 / hz as f32).round();
            let dx = (count - previous) * 0.002;
            previous = count;
            input.begin_pointer_turn(view, dx);
            turn(&mut view, dx, 0.);
            let keys = input.camera_keys(dt);
            assert_eq!(keys.yaw, 0.);
            assert_eq!(input.pointer_yaw, 0.);
            view.eye = keys.walk(&floor, view, dt).0;
        }
        assert!(view.eye.x > 0.74 && view.eye.y > -0.68, "{hz}: {view:?}");
    }
    let mut input = Input::default();
    input.focus(true);
    input.pointer_yaw = 0.2;
    input.camera_keys(0.);
    assert_eq!(input.camera_keys(0.02).pointer_yaw, 0.);
    input.pointer_yaw = 0.2;
    input.key(K::KeyR, ElementState::Pressed, false, false);
    assert_eq!(input.camera_keys(0.02).pointer_yaw, 0.);
    input.pointer_yaw = 0.2;
    input.focus(false);
    assert_eq!(input.camera_keys(0.02).pointer_yaw, 0.);
}
#[test]
fn held_turn_uses_the_same_ground_arc_on_fast_and_slow_frames() {
    let scene = Scene::load(std::path::Path::new("fixtures/aperture/aperture.json")).unwrap();
    let floor = Footing::new(&scene).unwrap();
    let start = Vec3::new(0., -3.1, 1.6);
    let keys = CameraKeys {
        axes: Vec3::Y,
        yaw: 1.,
        ..CameraKeys::default()
    };
    let strafe = CameraKeys {
        axes: Vec3::X,
        yaw: -1.,
        ..CameraKeys::default()
    };
    let expected = start + (WALK_SPEED / 1.3) * Vec3::new(1. - 1.3_f32.cos(), 1.3_f32.sin(), 0.);
    for hz in [8, 15, 20, 30, 44, 60, 144, 240] {
        let dt = live_step(1. / hz as f32);
        let mut view = scene::Camera::new(start, start + Vec3::Y, 62.).unwrap();
        for _ in 0..hz {
            turn(&mut view, keys.yaw * dt, 0.);
            view.eye = keys.walk(&floor, view, dt).0;
        }
        assert!(
            view.eye.truncate().distance(expected.truncate()) < 0.0001,
            "{hz}: {view:?}"
        );
        // Taking over at six seconds, follow the curved end of the
        // shutter. Coarse stepping used to send the view back to the post.
        let mut view = tour::camera(0.5, &floor);
        for _ in 0..2 * hz {
            turn(&mut view, strafe.yaw * dt, 0.);
            let (eye, landed) = strafe.walk(&floor, view, dt);
            assert!(!landed, "unexpected correction while walking at {hz} Hz");
            view.eye = eye;
        }
        assert!(view.eye.x > 0.74 && view.eye.y > -0.68, "{hz}: {view:?}");
    }
    // Out of a flight he comes down beside the post.
    let mut flying = scene.camera;
    flying.eye = Vec3::new(-0.48, -1.43, 3.);
    let beside = floor.step(flying.eye, Vec3::ZERO);
    assert!(beside.truncate().distance(flying.eye.truncate()) < 1.);
    assert_eq!(keys.walk(&floor, flying, 0.05), (beside, true));
    assert_eq!(live_step(1.), 0.125);
}

#[test]
fn free_turns_follow_the_same_arc_at_different_frame_rates() {
    // Looking along +Y with yaw and pitch both advancing at w,
    // W follows (sin(wt) cos(wt), cos²(wt), sin(wt)).
    let w = 1.3_f32;
    let expected = Vec3::new(
        w.sin().powi(2) / (2. * w),
        0.5 + (2. * w).sin() / (4. * w),
        (1. - w.cos()) / w,
    ) * WALK_SPEED;
    let right = Vec3::new(w.sin(), w.cos() - 1., 0.) * (WALK_SPEED / w);
    for hz in [8, 15, 20, 30, 44, 60, 144, 240] {
        let dt = live_step(1. / hz as f32);
        for (mouse, arrows) in [(0., 1.), (1., 0.), (0.5, 0.5)] {
            let mut input = Input::default();
            input.focus(true);
            input.key(K::KeyW, ElementState::Pressed, false, false);
            let mut view = scene::Camera::new(Vec3::ZERO, Vec3::Y, 62.).unwrap();
            let mut strafe = Vec3::ZERO;
            for _ in 0..hz {
                if mouse > 0. {
                    let a = 0.5 * mouse * dt;
                    for _ in 0..2 {
                        input.begin_pointer_turn(view, a);
                        turn(&mut view, a, a);
                    }
                }
                let mut keys = input.camera_keys(dt);
                keys.yaw = arrows;
                keys.tilt = arrows;
                let movement = keys.flight(view, dt);
                view.eye += movement;
                keys.axes = Vec3::X;
                strafe += keys.flight(view, dt);
                turn(&mut view, keys.yaw * dt, keys.tilt * dt);
            }
            assert!(
                view.eye.distance(expected) < 0.0001,
                "{hz} {mouse} {view:?}"
            );
            assert!(strafe.distance(right) < 0.0001, "{hz} {mouse} {strafe:?}");
        }
    }
}

#[test]
fn opposed_pointer_and_arrow_turns_preserve_the_original_heading_in_flight() {
    let mut input = Input::default();
    input.focus(true);
    let mut view = scene::Camera::new(Vec3::ZERO, Vec3::Y, 62.).unwrap();
    for key in [K::KeyW, K::ArrowRight, K::ArrowUp] {
        input.key(key, ElementState::Pressed, false, false);
    }
    let dt = 0.125;
    input.begin_pointer_turn(view, -dt);
    turn(&mut view, -dt, -dt);
    let keys = input.camera_keys(dt);
    assert!(keys.flight(view, dt).distance(Vec3::Y * (dt * WALK_SPEED)) < 1e-6);
    assert!(input.camera_keys(dt).pitch_before_pointer.is_none());
}

#[test]
fn flight_keeps_still_and_straight_steps_exact_and_respects_the_pitch_limit() {
    let mut view = scene::Camera::new(Vec3::ZERO, Vec3::Y, 62.).unwrap();
    let mut keys = CameraKeys {
        yaw: 1.,
        ..CameraKeys::default()
    };
    assert_eq!(keys.flight(view, 0.125), Vec3::ZERO);
    keys.yaw = 0.;
    keys.axes = Vec3::Y;
    turn(&mut view, 0., 1.4 / 1.3);
    assert_eq!(keys.flight(view, 0.125), keys.travel(view.forward, 0.125));
    assert_eq!(keys.flight(view, 0.), Vec3::ZERO);
    // From 1.40 rad, 0.10 s to the stop and 0.025 s at the stop.
    keys.tilt = 1.;
    let expected = Vec3::new(
        0.,
        (PITCH_LIMIT.sin() - 1.4_f32.sin()) / 1.3 + 0.025 * PITCH_LIMIT.cos(),
        (1.4_f32.cos() - PITCH_LIMIT.cos()) / 1.3 + 0.025 * PITCH_LIMIT.sin(),
    ) * WALK_SPEED;
    assert!(keys.flight(view, 0.125).distance(expected) < 0.00001);
}

#[test]
fn switching_at_eye_height_preserves_the_view_but_a_landing_corrects_it() {
    let scene = Scene::load(std::path::Path::new("fixtures/aperture/aperture.json")).unwrap();
    let floor = Footing::new(&scene).unwrap();
    let hold = CameraKeys::default();
    let step = CameraKeys {
        axes: Vec3::Y,
        ..CameraKeys::default()
    };
    let dt = 1. / 60.;
    for i in 0..120 {
        let view = tour::camera(f64::from(i) / 120., &floor);
        let mut lifted = view;
        lifted.eye.z += WALK_SPEED * dt;
        assert_eq!(hold.walk(&floor, view, dt), (view.eye, false));
        assert_eq!(hold.walk(&floor, lifted, dt), (view.eye, true));
        let (travel, corrected) = step.walk(&floor, view, dt);
        assert!(!corrected);
        assert_ne!(travel, view.eye);
        assert_eq!(step.walk(&floor, lifted, dt), (travel, true));
    }
}
