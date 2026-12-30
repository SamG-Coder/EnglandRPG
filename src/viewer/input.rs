//! Raw input, tap retention and frame-rate-independent camera travel.
//! The display loop consumes one CameraKeys snapshot after a successful acquire.
use crate::{footing::Footing, scene};
use glam::{Vec2, Vec3};
use std::{collections::HashSet, time::Instant};
use winit::{
    event::{ElementState, MouseButton, MouseScrollDelta},
    keyboard::KeyCode as K,
    window::{CursorGrabMode, Window},
};

#[cfg(test)]
mod tests;

pub(super) const WALK_SPEED: f32 = 1.85;
const RUN_SPEED: f32 = 4.;
const LOAD_SPEED: f32 = 1.25;

/// At peace he walks briskly. Any faster and people begin to run.
const EASY_SPEED: f32 = 1.6;
/// The ground under him can lie this much higher or lower than it did, as in the
/// next place, and he has not come down from anywhere.
const LANDS: f32 = 0.03;
/// How much speed a walk and a run gain in a second, and how much he loses
/// when he brakes.
const GAINS: [f32; 2] = [4.5, 4.];
const BRAKES: [f32; 2] = [5., 8.];
/// How hard his feet push him to the side before they slip, in m/s2.
const HOLD: f32 = 14.;
/// His feet go this far aside from where he faces, in radians.
const ASIDE: f32 = 0.35;

/// The body that the keys have to move.
pub(super) struct Body<'a> {
    pub velocity: &'a mut Vec3,
    /// Where he faces, when he goes there and nowhere else. On guard or with
    /// both hands at a load he can go to any side.
    pub facing: Option<Vec2>,
}

/// He turns before he goes. This much of his speed he takes up with the way
/// he wants to go so far from the one that he faces.
pub(super) fn turned(off: f32) -> f32 {
    ((off.cos() + 0.35) / 1.35).clamp(0.08, 1.)
}

/// How a man goes on who wants to go like this but has to take his weight
/// along.
fn strides(now: Vec2, wish: Vec2, facing: Vec2, dt: f32) -> Vec2 {
    let speed = now.length();
    let (mut way, mut goal) = (now.normalize_or(facing), 0.);
    if wish != Vec2::ZERO {
        let off = facing.angle_to(wish);
        let ahead = Vec2::from_angle(off.clamp(-ASIDE, ASIDE)).rotate(facing);
        let along = if speed > 0. { way } else { ahead };
        goal = wish.length() * turned(off) * along.dot(ahead).max(0.);
        let most = HOLD / speed.max(0.5) * dt;
        way = Vec2::from_angle(along.angle_to(ahead).clamp(-most, most)).rotate(along);
    }
    let runs = usize::from(speed > EASY_SPEED);
    way * if goal > speed {
        (speed + GAINS[runs] * dt).min(goal)
    } else {
        (speed - BRAKES[runs] * dt).max(goal)
    }
}

/// What somebody who rides wants of the horse: which way over the ground the
/// keys send her, if any, and where he looks, whether he holds the key that
/// makes her faster and the one that stops her, and how often he has pressed
/// each of the two so far.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Reins {
    pub way: Option<Vec2>,
    pub front: Vec2,
    pub fast: bool,
    pub back: bool,
    pub presses: [u32; 2],
    /// Nobody goes faster than that now, if it is there.
    pub limit: Option<f32>,
}

#[derive(Default)]
pub(super) struct CameraKeys {
    pub(super) axes: Vec3, // strafe, forward, vertical
    pub(super) yaw: f32,
    pub(super) tilt: f32,
    pointer_yaw: f32,
    pitch_before_pointer: Option<f32>,
    running: bool,
    pub(super) loaded: bool,
    /// What water takes from his pace, up to one.
    held: f32,
    /// He goes no faster than that now.
    limit: Option<f32>,
}
impl CameraKeys {
    /// He wants to go as fast as he can.
    pub(super) fn hurries(&self) -> bool {
        self.running && !self.loaded
    }
    /// The pace that he would have on dry ground.
    pub(super) fn pace(&self) -> f32 {
        if self.loaded {
            LOAD_SPEED
        } else if self.running {
            RUN_SPEED
        } else {
            EASY_SPEED
        }
    }
    /// He holds these keys down.
    #[cfg(test)]
    pub(super) fn pressed([aside, ahead]: [f32; 2], running: bool) -> Self {
        Self {
            axes: Vec3::new(aside, ahead, 0.),
            running,
            ..Self::default()
        }
    }
    /// Water leaves him so much of that.
    pub(super) fn wades(&mut self, share: f32) {
        self.held = 1. - share;
    }
    pub(super) fn carrying(&mut self) {
        self.axes.z = 0.;
        self.loaded = true;
    }
    pub(super) fn takes_over(&self) -> bool {
        self.axes != Vec3::ZERO || self.yaw != 0. || self.tilt != 0.
    }
    /// Which way over the ground he wants to go from here, if any.
    pub(super) fn way(&self, forward: Vec3) -> Option<Vec2> {
        self.travel(forward, 1.).truncate().try_normalize()
    }
    fn travel(&self, forward: Vec3, dt: f32) -> Vec3 {
        let movement = forward * self.axes.y
            + forward.cross(Vec3::Z).normalize_or_zero() * self.axes.x
            + Vec3::Z * self.axes.z;
        let speed = if self.loaded {
            LOAD_SPEED
        } else if self.running {
            RUN_SPEED
        } else {
            WALK_SPEED
        };
        // Normalization limits diagonals. Restore the short tap fraction.
        let speed = speed.min(self.limit.unwrap_or(f32::MAX)) * (1. - self.held);
        movement.normalize_or_zero() * dt * self.axes.abs().max_element() * speed
    }
    // Mouse turns are already visible here. Arrow turns follow in draw().
    // Integrate both over the same interval as the ground step. Flight
    // also follows pitch, including any time at its vertical limit.
    pub(super) fn flight(&self, camera: scene::Camera, dt: f32) -> Vec3 {
        if self.axes == Vec3::ZERO || dt == 0. {
            return Vec3::ZERO;
        }
        // Equal and opposite mouse and arrow turns leave the final
        // heading fixed, but this camera still carries the mouse turn.
        if self.pitch_before_pointer.is_none() && self.yaw == 0. && self.tilt == 0. {
            return self.travel(camera.forward, dt);
        }
        let gain = dt * look_gain(camera.fov);
        let yaw = self.pointer_yaw + self.yaw * gain;
        let pitch = elevation(camera.forward);
        let start = self.pitch_before_pointer.unwrap_or(pitch);
        let tilt = pitch - start + self.tilt * gain;
        let heading = camera.forward.x.atan2(camera.forward.y) - self.pointer_yaw;
        let steps = (dt * 240.).ceil() as u32;
        let h = dt / steps as f32;
        let mut delta = Vec3::ZERO;
        for i in 0..steps {
            let t = (i as f32 + 0.5) / steps as f32;
            let (sy, cy) = (heading + t * yaw).sin_cos();
            let (sp, cp) = (start + t * tilt)
                .clamp(-PITCH_LIMIT, PITCH_LIMIT)
                .sin_cos();
            delta += self.travel(Vec3::new(sy * cp, cy * cp, sp), h);
        }
        delta
    }
    // The flag separates a change in floor support on landing from
    // ordinary travel along the same surface. Either can move the eye.
    pub(super) fn walk(&self, floor: &Footing, camera: scene::Camera, dt: f32) -> (Vec3, bool) {
        self.walk_from(floor, camera, dt, None)
    }

    /// Accelerate toward the input in ground space. The animated gait
    /// consumes only the distance actually admitted by the floor sweep.
    pub(super) fn walk_from(
        &self,
        floor: &Footing,
        camera: scene::Camera,
        dt: f32,
        mut body: Option<Body>,
    ) -> (Vec3, bool) {
        let mut eye = floor.step(camera.eye, Vec3::ZERO);
        let landed = !eye.abs_diff_eq(camera.eye, LANDS);
        let rests = (body.as_ref()).is_none_or(|body| *body.velocity == Vec3::ZERO);
        let still = self.axes == Vec3::ZERO && rests;
        if eye.truncate() != camera.eye.truncate() || still || dt == 0. {
            return (eye, landed);
        }
        // Follow the turn from both mouse and keys at the midpoint of each
        // interval. Each sweep spans at most 17 mm even at a run.
        // The view has already turned to its final heading for this draw.
        let steps = (dt * 240.).ceil() as u32;
        let h = dt / steps as f32;
        let end = camera.forward.x.atan2(camera.forward.y);
        let turn = self.yaw * h * look_gain(camera.fov) + self.pointer_yaw / steps as f32;
        // Nobody takes a stair as fast as level ground.
        let goes = self.travel(Vec3::new(end.sin(), end.cos(), 0.), 1.);
        let goes = goes.truncate().normalize_or_zero();
        let stair = body
            .as_ref()
            .and_then(|_| floor.stair(eye.truncate(), goes, self.running));
        for i in (0..steps).rev() {
            let (sin, cos) = (end - (i as f32 + 0.5) * turn).sin_cos();
            let forward = Vec3::new(sin, cos, 0.);
            if let Some(Body {
                velocity: v,
                facing,
            }) = &mut body
            {
                let target = self.travel(forward, 1.);
                let way = target.truncate().normalize_or_zero();
                let target = target * floor.climbs(eye.truncate(), way, self.running);
                let target = target.clamp_length_max(stair.unwrap_or(f32::MAX));
                let next = if let Some(facing) = *facing {
                    let easy = if self.running || self.loaded {
                        1.
                    } else {
                        EASY_SPEED / WALK_SPEED
                    };
                    strides(v.truncate(), easy * target.truncate(), facing, h).extend(0.)
                } else if target.dot(**v) < v.length_squared() {
                    v.move_towards(target, 33. * h)
                } else {
                    v.move_towards(target, 24. * h)
                };
                let distance = (**v + next) * (0.5 * h);
                let moved = floor.step(eye, distance);
                // Reject a blocked component immediately. No stored momentum
                // into the wall, and no accidental acceleration along it.
                let blocked = (eye + distance - moved).truncate();
                **v = if blocked.length_squared() > 1.0e-9 {
                    let normal = blocked.normalize().extend(0.);
                    next - normal * next.dot(normal).max(0.)
                } else {
                    next
                };
                eye = moved;
            } else {
                eye = floor.step(eye, self.travel(forward, h));
            }
        }
        (eye, landed)
    }
}

pub(super) fn look_gain(fov: f32) -> f32 {
    (fov / 45.).clamp(0.12, 1.3)
}

/// One thing the player did. An encounter replays these on its own clock.
#[derive(Clone, Copy, Debug)]
pub(super) enum Act {
    Key(K, bool),
    Stick(Vec2, bool),
    /// Raw counts with y up, and the turn of the view they stand for when
    /// no blade is being aimed.
    Point {
        motion: Vec2,
        turn: Vec2,
    },
    Strike(bool),
    Guard(bool),
    /// Lock on to the other man, or let go of him.
    Lock,
    /// The pointer was let go. Lower a raised blade.
    Lower,
    /// A menu or another window took the keyboard.
    Release,
}

#[derive(Default)]
pub(super) struct Input {
    pub(super) focused: bool,
    pub(super) captured: bool,
    journal: Option<Vec<(Instant, Act)>>,
    pub(super) sampled: Option<Instant>,
    stick: Vec2,
    running: bool,
    buttons: HashSet<K>,
    /// Whether the left and the right button are down, on the mouse and the pad.
    pointers: [[bool; 2]; 2],
    held: HashSet<K>,
    pending: HashSet<K>,
    run_tap: bool,
    pointer_yaw: f32,
    pitch_before_pointer: Option<f32>,
    /// Nobody goes faster than that now, whatever the keys say.
    pub(super) limit: Option<f32>,
    /// How often he has wanted to go faster, and slower. A short press counts,
    /// however few pictures there are.
    presses: [u32; 2],
}
impl Input {
    pub(super) fn new(focused: bool) -> Self {
        Self {
            focused,
            ..Self::default()
        }
    }
    /// Keep the moment of every later act until `take_acts`.
    pub(super) fn keep_journal(&mut self) {
        self.journal.get_or_insert_default();
    }
    pub(super) fn note(&mut self, act: Act) {
        if let Some(journal) = &mut self.journal {
            let at = self.sampled.unwrap_or_else(Instant::now);
            // A pad edge can predate the last window event.
            if journal.last().is_some_and(|(last, _)| *last > at) {
                let i = journal.partition_point(|(time, _)| *time <= at);
                journal.insert(i, (at, act));
            } else {
                journal.push((at, act));
            }
        }
    }
    pub(super) fn take_acts(&mut self) -> Vec<(Instant, Act)> {
        self.journal
            .as_mut()
            .map(std::mem::take)
            .unwrap_or_default()
    }
    pub(super) fn wants_capture(&self, button: MouseButton, state: ElementState) -> bool {
        self.focused && !self.captured && button == MouseButton::Left && state.is_pressed()
    }
    /// Notes what a mouse button means to a man on foot. True asks for the
    /// mouse. That click does nothing else, and the next one strikes.
    pub(super) fn click(&mut self, button: MouseButton, state: ElementState, walks: bool) -> bool {
        if self.wants_capture(button, state) {
            return true;
        }
        if self.captured {
            self.pointer_button(button, state.is_pressed(), walks, false);
        }
        false
    }
    /// A button of the mouse, or the `pad` in its place. Let go on one of them
    /// it is still down on the other.
    pub(super) fn pointer_button(
        &mut self,
        button: MouseButton,
        down: bool,
        walks: bool,
        pad: bool,
    ) {
        let (which, act): (_, fn(bool) -> Act) = match button {
            MouseButton::Left => (0, Act::Strike),
            MouseButton::Right => (1, Act::Guard),
            MouseButton::Middle if down && walks => return self.note(Act::Lock),
            _ => return,
        };
        let both = &mut self.pointers[which];
        both[usize::from(pad)] = down;
        if !both[usize::from(!pad)] {
            self.note(act(down));
        }
    }
    /// Is the mouse or the pad holding one of these buttons?
    pub(super) fn points(&self, pad: bool) -> bool {
        self.pointers.iter().any(|both| both[usize::from(pad)])
    }
    pub(super) fn capture_key(&self, key: K) -> Option<bool> {
        match key {
            K::Tab => Some(!self.captured),
            K::Escape if self.captured => Some(false),
            _ => None,
        }
    }
    pub(super) fn grab_window(&mut self, window: &Window, enable: bool) {
        self.capture(enable, |mode| window.set_cursor_grab(mode).is_ok());
        window.set_cursor_visible(!self.captured);
    }
    pub(super) fn window_focus(&mut self, window: &Window, focused: bool) {
        if !focused && self.captured {
            self.grab_window(window, false);
        }
        self.focus(focused);
    }
    fn capture(&mut self, enable: bool, mut grab: impl FnMut(CursorGrabMode) -> bool) {
        self.clear_pending();
        self.captured = if enable && self.focused {
            // Some window systems only support confinement. Raw deltas
            // continue past the window edges in either mode.
            grab(CursorGrabMode::Locked) || grab(CursorGrabMode::Confined)
        } else {
            grab(CursorGrabMode::None);
            false
        };
    }
    pub(super) fn raw_motion(&self, (dx, dy): (f64, f64)) -> Option<(f32, f32)> {
        let (yaw, pitch) = (dx as f32 * 0.002, -dy as f32 * 0.002);
        (self.focused
            && self.captured
            && yaw.is_finite()
            && pitch.is_finite()
            && (yaw != 0. || pitch != 0.))
            .then_some((yaw, pitch))
    }
    fn shift(&self) -> bool {
        self.running || self.holds(K::ShiftLeft) || self.holds(K::ShiftRight)
    }
    pub(super) fn stick(&mut self, way: Vec2, run: bool) {
        if (self.stick, self.running) != (way, run) {
            let back = |way: Vec2| way.y < -0.5;
            self.presses[0] += u32::from(run && !self.running);
            self.presses[1] += u32::from(back(way) && !back(self.stick));
            self.stick = way;
            self.running = run;
            self.note(Act::Stick(way, run));
        }
    }
    fn stronger(&self, keys: Vec2) -> Vec2 {
        let amount = self.stick.length().min(1.);
        if amount > keys.abs().max_element() {
            // Travel measures key diagonals by their larger component.
            self.stick * (amount / self.stick.abs().max_element())
        } else {
            keys
        }
    }
    pub(super) fn movement_key(k: K) -> bool {
        Self::translation(k)
            || matches!(
                k,
                K::ArrowLeft
                    | K::ArrowRight
                    | K::ArrowUp
                    | K::ArrowDown
                    | K::ShiftLeft
                    | K::ShiftRight
                    | K::Tab
                    | K::KeyX
            )
    }
    fn translation(k: K) -> bool {
        matches!(k, K::KeyW | K::KeyA | K::KeyS | K::KeyD | K::KeyE | K::KeyQ)
    }
    pub(super) fn begin_pointer_turn(&mut self, camera: scene::Camera, dx: f32) {
        self.pointer_yaw += dx * look_gain(camera.fov);
        // Keep the initial pitch once. A clamped mouse turn can be much
        // smaller than the sum of its raw motion events.
        self.pitch_before_pointer
            .get_or_insert_with(|| elevation(camera.forward));
    }
    // Menus and focus loss cancel held keys as well as between-frame taps.
    // A camera change only discards the unconsumed part of the last frame.
    pub(super) fn cancel_motion(&mut self) {
        self.held.clear();
        self.buttons.clear();
        self.pointers = Default::default();
        self.stick = Vec2::ZERO;
        self.running = false;
        self.clear_pending();
        self.note(Act::Release);
    }
    pub(super) fn clear_pending(&mut self) {
        self.pending.clear();
        self.run_tap = false;
        self.pointer_yaw = 0.;
        self.pitch_before_pointer = None;
    }
    pub(super) fn camera_keys(&mut self, dt: f32) -> CameraKeys {
        // Keep press edges through swapchain recreation. The next real
        // timestep can still consume a tap even after release.
        if dt == 0. {
            // The displayed view will already include the turn on this draw.
            self.pointer_yaw = 0.;
            self.pitch_before_pointer = None;
            return CameraKeys::default();
        }
        // Window events carry no press duration. Honor a press and release
        // between draws once, for at most one 60 Hz step. A key that is
        // still down always gets just the usual full step.
        let tap = if dt > 1. / 60. { (1. / 60.) / dt } else { 1. };
        let amount = |k| {
            if self.holds(k) {
                1.
            } else if self.pending.contains(&k) {
                tap
            } else {
                0.
            }
        };
        let axis = |a, b| amount(a) - amount(b);
        let keys = CameraKeys {
            axes: self
                .stronger(Vec2::new(axis(K::KeyD, K::KeyA), axis(K::KeyW, K::KeyS)))
                .extend(axis(K::KeyE, K::KeyQ)),
            yaw: axis(K::ArrowRight, K::ArrowLeft),
            tilt: axis(K::ArrowUp, K::ArrowDown),
            pointer_yaw: self.pointer_yaw,
            pitch_before_pointer: self.pitch_before_pointer,
            // Retain a complete Shift+movement tap between draws. A
            // released modifier must never accelerate a held walk.
            running: self.shift()
                || (self.run_tap
                    && self.stick == Vec2::ZERO
                    && !self
                        .held
                        .iter()
                        .chain(&self.buttons)
                        .copied()
                        .any(Self::translation)),
            loaded: false,
            held: 0.,
            limit: self.limit,
        };
        self.clear_pending();
        keys
    }
    pub(super) fn released(&self) -> bool {
        !self.captured
            && self.held.is_empty()
            && self.buttons.is_empty()
            && self.stick == Vec2::ZERO
            && !self.running
    }
    pub(super) fn holds(&self, k: K) -> bool {
        self.held.contains(&k) || self.buttons.contains(&k)
    }
    /// What the keys ask of the horse below somebody who looks that way.
    pub(super) fn reins(&self, forward: Vec3) -> Reins {
        let axis = |a, b| f32::from(self.holds(a)) - f32::from(self.holds(b));
        let [right, ahead] = self
            .stronger(Vec2::new(axis(K::KeyD, K::KeyA), axis(K::KeyW, K::KeyS)))
            .to_array();
        let front = forward.truncate().normalize_or_zero();
        let way = front * ahead - front.perp() * right;
        Reins {
            way: way.try_normalize().filter(|_| ahead >= 0.),
            front,
            fast: self.shift(),
            back: ahead < 0.,
            presses: self.presses,
            limit: self.limit,
        }
    }
    // The hidden presentation check has no OS focus and injects no tap events.
    pub(super) fn hold_for_review(&mut self, keys: &[K]) {
        let next = keys.iter().copied().collect();
        let last = std::mem::replace(&mut self.held, next);
        for &k in keys.iter().filter(|k| !last.contains(k)) {
            self.note(Act::Key(k, true));
        }
        for k in last.into_iter().filter(|k| !keys.contains(k)) {
            self.note(Act::Key(k, false));
        }
    }
    pub(super) fn focus(&mut self, focused: bool) {
        self.focused = focused;
        if !focused {
            self.cancel_motion();
            self.captured = false;
        }
    }
    pub(super) fn key(&mut self, k: K, state: ElementState, synthetic: bool, repeat: bool) -> bool {
        self.change(k, state, synthetic || repeat, false)
    }
    pub(super) fn button(&mut self, k: K, state: ElementState) -> bool {
        self.change(k, state, false, true)
    }
    fn change(&mut self, k: K, state: ElementState, ignore: bool, pad: bool) -> bool {
        let (own, other) = if pad {
            (&mut self.buttons, &self.held)
        } else {
            (&mut self.held, &self.buttons)
        };
        if state == ElementState::Released {
            if own.remove(&k) && !other.contains(&k) {
                self.note(Act::Key(k, false));
            }
            return false;
        }
        // On focus gain winit synthesizes a press for every key already
        // held. Require a fresh physical press before moving or toggling.
        if !self.focused || ignore || !own.insert(k) || other.contains(&k) {
            return false;
        }
        self.note(Act::Key(k, true));
        match k {
            K::ShiftLeft | K::ShiftRight => self.presses[0] += 1,
            K::KeyS => self.presses[1] += 1,
            _ => {}
        }
        if matches!(k, K::KeyP | K::KeyR) {
            self.clear_pending();
        } else if Self::translation(k) {
            self.pending.insert(k);
            self.run_tap |= self.shift();
        } else if matches!(k, K::ArrowLeft | K::ArrowRight | K::ArrowUp | K::ArrowDown) {
            self.pending.insert(k);
        }
        true
    }
}

pub(super) fn wheel_steps(delta: MouseScrollDelta) -> f32 {
    match delta {
        MouseScrollDelta::LineDelta(_, lines) => lines,
        MouseScrollDelta::PixelDelta(p) => p.y as f32 / 80.,
    }
}

pub(super) fn wheel_fov(fov: f32, delta: MouseScrollDelta) -> Option<f32> {
    let steps = wheel_steps(delta);
    // A custom camera can start outside the interactive range. Never
    // reverse the direction of a wheel step to enter that interval.
    let next = (fov * 0.88f32.powf(steps)).clamp(fov.min(6.), fov.max(110.));
    (steps.is_finite() && steps != 0. && next != fov).then_some(next)
}

const PITCH_LIMIT: f32 = 1.53;
pub(super) fn elevation(forward: Vec3) -> f32 {
    forward.z.clamp(-1., 1.).asin()
}

pub(crate) fn turn(camera: &mut scene::Camera, dx: f32, dy: f32) {
    let v = camera.forward;
    let sensitivity = look_gain(camera.fov);
    let yaw = v.x.atan2(v.y) + dx * sensitivity;
    let pitch = (elevation(v) + dy * sensitivity).clamp(-PITCH_LIMIT, PITCH_LIMIT);
    // Pressing further into the vertical limit cannot move the eye.
    // Avoid perturbing its yaw by a round trip through atan2.
    if dx == 0. && (dy == 0. || pitch.sin() == v.z) {
        return;
    }
    camera.forward = Vec3::new(
        yaw.sin() * pitch.cos(),
        yaw.cos() * pitch.cos(),
        pitch.sin(),
    );
}
