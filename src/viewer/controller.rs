//! The pad uses the same keys and pointer as the window.
use super::*;
use glam::Vec2;
use pad::*;
use winit::event::MouseScrollDelta;

fn look(stick: Vec2, dt: f32) -> Vec2 {
    let curve = |x: f32| x.signum() * x.abs().powf(1.8);
    Vec2::new(3.2 * curve(stick.x), 1.7 * curve(stick.y)) * dt
}

/// Counts of the mouse that the stick pulls the sword to a side, and how far
/// it has to be pushed for that.
const PULLS: f32 = 90.;
const PUSHED: f32 = 0.5;

/// While the trigger is down the stick says on which side the sword is drawn.
/// A stick that only springs back to the middle leaves it there. `side` is
/// where it has it so far.
fn stroke(change: Change, side: &mut Vec2) -> Vec2 {
    if change.now.buttons & RT == 0 {
        return Vec2::ZERO;
    }
    if change.pressed(RT) {
        *side = Vec2::ZERO;
    }
    if change.now.right.length() < PUSHED {
        return Vec2::ZERO;
    }
    let to = change.now.right.normalize() * PULLS;
    to - std::mem::replace(side, to)
}

fn triggers(input: &mut Input, change: Change, walks: bool) {
    if change.lost && change.released(RT | LT) && !input.points(false) {
        input.note(Act::Lower);
    }
    for (bit, button) in [
        (RT, MouseButton::Left),
        (LT, MouseButton::Right),
        (RS, MouseButton::Middle),
    ] {
        if change.pressed(bit) || change.released(bit) {
            input.pointer_button(button, change.pressed(bit), walks, true);
        }
    }
}

#[test]
fn controller_triggers_follow_the_mouse_and_disconnect_cancels_before_release() {
    let mut input = Input::new(true);
    input.keep_journal();
    let mut change = Change {
        at: Instant::now(),
        was: State::default(),
        now: State {
            buttons: RT | LT | RS,
            ..State::default()
        },
        lost: false,
    };
    triggers(&mut input, change, true);
    change.lost = true;
    std::mem::swap(&mut change.now, &mut change.was);
    triggers(&mut input, change, true);
    assert!(matches!(
        input.take_acts().as_slice(),
        [
            (_, Act::Strike(true)),
            (_, Act::Guard(true)),
            (_, Act::Lock),
            (_, Act::Lower),
            (_, Act::Strike(false)),
            (_, Act::Guard(false))
        ]
    ));
}

#[test]
fn controller_and_mouse_do_not_let_go_for_each_other() {
    let mut input = Input::new(true);
    input.keep_journal();
    for (down, pad) in [(true, false), (true, true), (false, false), (false, true)] {
        input.pointer_button(MouseButton::Left, down, true, pad);
    }
    assert!(matches!(
        input.take_acts().as_slice(),
        [(_, Act::Strike(true)), (_, Act::Strike(false))]
    ));
}

#[test]
fn controller_look_has_a_fine_middle_and_the_same_turn_at_any_rate() {
    assert_eq!(look(Vec2::ZERO, 1.), Vec2::ZERO);
    let turn = Vec2::new(-3.2, 1.7);
    for hz in [30., 60., 144.] {
        assert!((look(Vec2::new(-1., 1.), 1. / hz) * hz).abs_diff_eq(turn, 1e-6));
    }
    assert!((look(Vec2::X * 0.5, 1.).x - 0.9189587).abs() < 1e-6);
}

#[test]
fn controller_stroke_starts_on_the_held_side_and_only_moves_the_difference() {
    let mut change = Change {
        at: Instant::now(),
        was: State {
            right: Vec2::NEG_X,
            ..State::default()
        },
        now: State {
            buttons: RT,
            right: Vec2::NEG_X,
            ..State::default()
        },
        lost: false,
    };
    let mut side = Vec2::ONE;
    assert_eq!(stroke(change, &mut side), Vec2::NEG_X * 90.);
    change.was = change.now;
    assert_eq!(stroke(change, &mut side), Vec2::ZERO);
    // It springs back, and he goes on holding the sword there.
    change.now.right = Vec2::ZERO;
    assert_eq!(stroke(change, &mut side), Vec2::ZERO);
    change.now.right = Vec2::Y * 0.6;
    assert_eq!(stroke(change, &mut side), Vec2::new(90., 90.));
    change.now.buttons = 0;
    assert_eq!(stroke(change, &mut side), Vec2::ZERO);
}

impl Live {
    pub(super) fn look_counts(&mut self, radians: Vec2) {
        let prefs = self.pause.active;
        let scale = f32::from(prefs.sensitivity) * 0.01;
        let Vec2 { x, y } = radians;
        let turn = Vec2::new(x, if prefs.invert_y { -y } else { y }) * scale;
        self.point(radians * 500., turn);
    }

    pub(super) fn stick_look(&mut self, dt: f32) {
        let state = self.pad.state;
        if state.buttons & RT == 0 && state.right != Vec2::ZERO && dt > 0. {
            self.look_counts(look(state.right, dt));
        }
    }

    pub(super) fn zoom(&mut self, delta: MouseScrollDelta) {
        if self.grounded
            && let Some(player) = &mut self.player
        {
            player.zoom(input::wheel_steps(delta));
            return;
        }
        let Some(fov) = wheel_fov(self.renderer.camera.fov, delta) else {
            return;
        };
        self.playback.follow = false;
        let r = &mut self.renderer;
        r.camera.fov = fov;
        r.samples = 0;
    }

    pub(super) fn controller(&mut self, o: &Options) -> Result<bool> {
        while let Some(change) = self.pad.next() {
            if self.pause.open() {
                if self.page_button(change, o) {
                    return Ok(true);
                }
            } else {
                self.input.sampled = Some(change.at);
                let result = self.play_button(change, o);
                self.input.sampled = None;
                result?;
            }
        }
        if self.pause.open()
            && let Some(way) = self.pad.direction(Instant::now())
        {
            self.page_direction(way, o);
        }
        Ok(false)
    }

    /// While they speak the pad goes on, goes through the answers or breaks off.
    fn speech_button(&mut self, change: Change, o: &Options) {
        const PUSHED: f32 = 0.5;
        let goes = |up: f32| {
            let [was, now] = [change.was, change.now].map(|it| up * it.left.y > PUSHED);
            now && !was
        };
        for (hit, key) in [
            (change.pressed(UP) || goes(1.), K::ArrowUp),
            (change.pressed(DOWN) || goes(-1.), K::ArrowDown),
            (change.pressed(A | X), K::KeyX),
            (change.pressed(B), K::KeyN),
        ] {
            if hit {
                self.press(key, o);
            }
        }
    }

    fn play_button(&mut self, mut change: Change, o: &Options) -> Result<()> {
        if change.pressed(u16::MAX) && !self.input.captured {
            self.mouse_look(true);
            // The click that takes the mouse must not strike.
            self.pad.silence(RT);
            change.now = self.pad.state;
        }
        if change.pressed(START) {
            self.show_menu();
            return Ok(());
        }
        if self.living.as_ref().is_some_and(|it| it.speaks()) {
            self.speech_button(change, o);
            return Ok(());
        }
        if change.pressed(LEFT) {
            let down = self.bout.as_ref().is_some_and(|bout| bout.duel.down());
            let living = self.living.as_ref();
            if living.is_some_and(|it| !down && !it.has_drowned()) {
                // Whoever stands looks at his map.
                self.press(K::KeyM, o);
                return Ok(());
            }
            if self.bout.is_some() {
                self.begin_again()?;
            }
        }
        if change.pressed(UP | DOWN) {
            let lines = if change.pressed(UP) { 1. } else { -1. };
            self.zoom(MouseScrollDelta::LineDelta(0., lines));
        }
        if change.was.left == Vec2::ZERO && change.now.left != Vec2::ZERO {
            // Walking away ends work even when no key is down.
            self.press(K::KeyW, o);
        }
        self.input.stick(change.now.left, self.pad.runs());
        triggers(&mut self.input, change, self.grounded);
        let motion = stroke(change, &mut self.drawn);
        if motion != Vec2::ZERO {
            self.point(motion, Vec2::ZERO);
        }
        // In the village X takes what is before him. E lifts the free camera.
        let use_it = self.grounded && self.player.is_some();
        for (bit, key) in [
            (A, K::KeyE),
            (X, K::KeyX),
            (Y, K::KeyZ),
            (
                B,
                if self.living.is_some() || self.grounded && self.player.is_some() {
                    K::KeyN
                } else {
                    K::KeyQ
                },
            ),
            (RIGHT, K::KeyT),
            (RB, K::KeyL),
            (BACK, K::KeyI),
        ] {
            if change.released(bit) {
                self.input.button(key, ElementState::Released);
            }
            if !change.pressed(bit) {
                continue;
            }
            if (Input::movement_key(key) || self.living.is_some() && living::Living::takes(key))
                && self.input.button(key, ElementState::Pressed)
            {
                self.press(if bit == A && use_it { K::KeyX } else { key }, o);
            }
            if self.pause.open() {
                break;
            }
        }
        Ok(())
    }
}
