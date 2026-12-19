use super::*;
use footing::Footing;
use glam::Vec3;
use motion::Time;
use present::Chain;
use std::collections::HashSet;
use winit::{
    application::ApplicationHandler,
    dpi::PhysicalSize,
    event::{DeviceEvent, DeviceId, ElementState, MouseButton, MouseScrollDelta, WindowEvent},
    event_loop::{ActiveEventLoop, EventLoop},
    keyboard::{KeyCode as K, PhysicalKey},
    window::{CursorGrabMode, Fullscreen, Window, WindowId},
};
mod village_review;
pub(super) use village_review::VILLAGE_FRAMES;

/// Smooth the turnaround of the authored moves. Wind has a continuous clock
/// in seconds. Each switch pauses its own channel without seeking the others.
struct Playback {
    phase: [f64; 3],
    tour: bool,
    wind: f64,
    running: bool,
    follow: bool,
    last_guide: Option<scene::Camera>,
    light: bool,
    hinge: bool,
    breeze: bool,
    blackout: bool,
}
impl Playback {
    fn new(o: &Options) -> Self {
        let time = o.time;
        Self {
            phase: [time.camera, time.light, time.rigid].map(|x| {
                if o.tour {
                    f64::from(x)
                } else {
                    (1. - 2. * f64::from(x)).acos()
                }
            }),
            tour: o.tour,
            wind: f64::from(time.wind),
            running: o.animate,
            follow: o.walk,
            last_guide: None,
            light: true,
            hinge: true,
            breeze: true,
            blackout: false,
        }
    }
    fn guide(&mut self, camera: &mut scene::Camera, floor: Option<&Footing>) {
        if let Some(ground) = floor {
            if self.tour {
                *camera = tour::camera(self.phase[0], ground);
            } else {
                camera.eye = ground.step(camera.eye, Vec3::ZERO);
            }
        }
        self.last_guide = Some(*camera);
    }
    fn advance(&mut self, dt: f32) -> Time {
        if self.running {
            for (p, active) in self
                .phase
                .iter_mut()
                .zip([self.follow, self.light, self.hinge])
            {
                if active {
                    if self.tour {
                        *p = (*p + f64::from(dt) / tour::PERIOD).rem_euclid(1.);
                    } else {
                        *p += f64::from(dt) * std::f64::consts::PI / 4.;
                    }
                }
            }
            if self.breeze {
                self.wind = (self.wind + f64::from(dt)) % 86400.;
            }
        }
        if self.tour {
            return Time {
                camera: 0.,
                light: tour::panel(self.phase[1]),
                rigid: tour::hinge(self.phase[2]),
                wind: self.wind as f32,
            };
        }
        let [camera, light, rigid] = self.phase.map(|p| ((1. - p.cos()) * 0.5) as f32);
        Time {
            camera,
            light,
            rigid,
            wind: self.wind as f32,
        }
    }
}

#[derive(Default)]
struct CameraKeys {
    axes: Vec3, // strafe, forward, vertical
    yaw: f32,
    tilt: f32,
    pointer_yaw: f32,
    pitch_before_pointer: Option<f32>,
    slow: bool,
}
impl CameraKeys {
    fn takes_over(&self) -> bool {
        self.axes != Vec3::ZERO || self.yaw != 0. || self.tilt != 0.
    }
    fn travel(&self, forward: Vec3, dt: f32) -> Vec3 {
        let movement = forward * self.axes.y
            + forward.cross(Vec3::Z).normalize_or_zero() * self.axes.x
            + Vec3::Z * self.axes.z;
        let speed = if self.slow { 0.14 } else { 1.25 };
        // Normalization limits diagonals. Restore the short tap fraction.
        movement.normalize_or_zero() * dt * self.axes.abs().max_element() * speed
    }
    // Mouse turns are already visible here. Arrow turns follow in draw().
    // Integrate both over the same interval as the ground step. Flight
    // also follows pitch, including any time at its vertical limit.
    fn flight(&self, camera: scene::Camera, dt: f32) -> Vec3 {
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
    fn walk(&self, floor: &Footing, camera: scene::Camera, dt: f32) -> (Vec3, bool) {
        let mut eye = floor.step(camera.eye, Vec3::ZERO);
        let landed = eye != camera.eye;
        if eye.truncate() != camera.eye.truncate() || self.axes == Vec3::ZERO || dt == 0. {
            return (eye, landed);
        }
        // Follow the turn from both mouse and keys at the midpoint of each
        // interval. Keep contacts about 5 mm apart even on a long frame.
        // The view has already turned to its final heading for this draw.
        let steps = (dt * 240.).ceil() as u32;
        let h = dt / steps as f32;
        let end = camera.forward.x.atan2(camera.forward.y);
        let turn = self.yaw * h * look_gain(camera.fov) + self.pointer_yaw / steps as f32;
        for i in (0..steps).rev() {
            let (sin, cos) = (end - (i as f32 + 0.5) * turn).sin_cos();
            eye = floor.step(eye, self.travel(Vec3::new(sin, cos, 0.), h));
        }
        (eye, landed)
    }
}

fn look_gain(fov: f32) -> f32 {
    (fov / 45.).clamp(0.12, 1.3)
}

fn live_step(seconds: f32) -> f32 {
    // Bound pauses and OS stalls without slowing the scene, controls and
    // lighting together on displays taking 50–125 ms per frame.
    seconds.min(0.125)
}

#[derive(Default)]
struct Input {
    focused: bool,
    held: HashSet<K>,
    pending: HashSet<K>,
    slow_tap: bool,
    pointer_yaw: f32,
    pitch_before_pointer: Option<f32>,
    drag: bool,
    last: Option<(f64, f64)>,
}
impl Input {
    fn set_drag(&mut self, active: bool) {
        self.drag = active;
    }
    fn cancel_pointer(&mut self) {
        self.drag = false;
        self.last = None;
    }
    fn cursor(&mut self, xy: (f64, f64)) -> Option<(f64, f64)> {
        if !self.focused {
            return None;
        }
        // Remember hover positions. A complete drag may have only one
        // move event, and a button event carries no cursor coordinates.
        let (x, y) = self.last.replace(xy)?;
        (self.drag && xy != (x, y)).then_some((xy.0 - x, y - xy.1))
    }
    fn slow(&self) -> bool {
        self.held.contains(&K::ShiftLeft) || self.held.contains(&K::ShiftRight)
    }
    fn begin_pointer_turn(&mut self, camera: scene::Camera, dx: f32) {
        self.pointer_yaw += dx * look_gain(camera.fov);
        // Keep the initial pitch once. A clamped mouse turn can be much
        // smaller than the sum of its raw motion events.
        self.pitch_before_pointer
            .get_or_insert_with(|| elevation(camera.forward));
    }
    fn clear_pending(&mut self) {
        self.pending.clear();
        self.slow_tap = false;
        self.pointer_yaw = 0.;
        self.pitch_before_pointer = None;
    }
    fn camera_keys(&mut self, dt: f32) -> CameraKeys {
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
            if self.held.contains(&k) {
                1.
            } else if self.pending.contains(&k) {
                tap
            } else {
                0.
            }
        };
        let axis = |a, b| amount(a) - amount(b);
        let keys = CameraKeys {
            axes: Vec3::new(
                axis(K::KeyD, K::KeyA),
                axis(K::KeyW, K::KeyS),
                axis(K::KeyE, K::KeyQ),
            ),
            yaw: axis(K::ArrowRight, K::ArrowLeft),
            tilt: axis(K::ArrowUp, K::ArrowDown),
            pointer_yaw: self.pointer_yaw,
            pitch_before_pointer: self.pitch_before_pointer,
            slow: self.slow() || self.slow_tap,
        };
        self.clear_pending();
        keys
    }
    fn focus(&mut self, focused: bool) {
        self.focused = focused;
        if !focused {
            self.held.clear();
            self.clear_pending();
            self.cancel_pointer();
        }
    }
    fn key(&mut self, k: K, state: ElementState, synthetic: bool, repeat: bool) -> bool {
        if state == ElementState::Released {
            self.held.remove(&k);
            return false;
        }
        // On focus gain winit synthesizes a press for every key already
        // held. Require a fresh physical press before moving or toggling.
        if !self.focused || synthetic || repeat || !self.held.insert(k) {
            return false;
        }
        if matches!(k, K::KeyP | K::KeyR) {
            self.cancel_pointer();
            self.clear_pending();
        } else if matches!(
            k,
            K::KeyW
                | K::KeyA
                | K::KeyS
                | K::KeyD
                | K::KeyE
                | K::KeyQ
                | K::ArrowLeft
                | K::ArrowRight
                | K::ArrowUp
                | K::ArrowDown
        ) {
            self.pending.insert(k);
            self.slow_tap |= self.slow();
        }
        true
    }
}

fn wheel_fov(fov: f32, delta: MouseScrollDelta) -> Option<f32> {
    let steps = match delta {
        MouseScrollDelta::LineDelta(_, lines) => lines,
        MouseScrollDelta::PixelDelta(p) => p.y as f32 / 80.,
    };
    // A custom camera can start outside the interactive range. Never
    // reverse the direction of a wheel step to enter that interval.
    let next = (fov * 0.88f32.powf(steps)).clamp(fov.min(6.), fov.max(110.));
    (steps.is_finite() && steps != 0. && next != fov).then_some(next)
}

pub(super) const PAUSE_FRAMES: u32 = 800;

// A settled display should encode the accumulated mean through resolve.comp.
// Use an independent CPU conversion and allow a single code of rounding.
fn display_error(c: &renderer::Capture, s: Settings) -> u8 {
    let mut error = 0;
    for (linear, pixel) in c.rgb.iter().zip(&c.pixels) {
        for (i, x) in linear[..3].iter().enumerate() {
            let v = s.curve.preview(*x * s.exposure.exp2());
            let srgb = if v <= 0.0031308 {
                12.92 * v
            } else {
                1.055 * v.powf(1. / 2.4) - 0.055
            };
            let observed = pixel[if s.bgra { 2 - i } else { i }];
            error = error.max(observed.abs_diff((srgb * 255.).round() as u8));
        }
    }
    error
}

struct Live {
    renderer: Renderer,
    chain: Chain,
    window: Window,
    input: Input,
    mouse_look: bool,
    footing: Option<Footing>,
    visits: visits::Visits,
    errand: Option<bread::Errand>,
    gate: Option<gate::Gate>,
    grounded: bool,
    clock: Instant,
    frames: u32,
    timing: Vec<[f64; 14]>,
    dirty: bool,
    next_mode: Option<dlss::Mode>,
    help: bool,
    cue: (&'static str, f32),
    playback: Playback,
    home: scene::Camera,
}
const PITCH_LIMIT: f32 = 1.53;
fn elevation(forward: Vec3) -> f32 {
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
fn look(r: &mut Renderer, dx: f32, dy: f32) {
    let before = r.camera;
    turn(&mut r.camera, dx, dy);
    if before != r.camera {
        r.samples = 0;
    }
}
impl Live {
    fn create(el: &ActiveEventLoop, o: &Options, scene: &Scene) -> Result<Self> {
        let window = el.create_window(
            Window::default_attributes()
                .with_title("EnglandRPG")
                .with_visible(o.smoke == 0)
                .with_inner_size(PhysicalSize::new(o.width, o.height)),
        )?;
        let g = Gpu::new(Some(&window), o.validate, &o.adapter)?;
        let size = window.inner_size();
        let chain = Chain::new(&g, size.width, size.height)?;
        let mut renderer = Renderer::new(
            &g,
            scene,
            chain.extent.width,
            chain.extent.height,
            o.settings,
        )?;
        renderer.settings.bgra = chain.bgra;
        let footing = Footing::new(scene);
        ensure!(
            scene.site.is_none() || footing.is_some(),
            "outdoor start obstructed or outside the walkable terrain"
        );
        ensure!(
            !o.tour || (footing.is_some() && scene.site.is_none()),
            "--tour requires the aperture or grain room"
        );
        let mut playback = Playback::new(o);
        let mut pose = scene.pose(playback.advance(0.))?;
        if let Some(camera) = o.camera {
            pose.camera = camera;
        } else if playback.follow {
            playback.guide(&mut pose.camera, footing.as_ref());
        }
        let home = pose.camera;
        renderer.set_pose(pose);
        Ok(Self {
            renderer,
            chain,
            input: Input {
                focused: window.has_focus(),
                ..Input::default()
            },
            window,
            mouse_look: false,
            grounded: (o.walk || (scene.site.is_some() && o.camera.is_none())) && footing.is_some(),
            visits: visits::Visits::new(scene, footing.as_ref()),
            errand: bread::Errand::new(scene),
            gate: scene.site.as_ref().and_then(|site| site.gate.clone()),
            footing,
            clock: Instant::now(),
            frames: 0,
            timing: Vec::new(),
            dirty: false,
            next_mode: None,
            help: false,
            cue: if scene.site.is_some() && o.smoke == 0 {
                ("WASD   Walk       Tab   Look       F1   Controls", 5.)
            } else {
                ("", 0.)
            },
            playback,
            home,
        })
    }
    fn pointer_look(&mut self, dx: f32, dy: f32) {
        self.playback.follow = false;
        // Apply each event immediately, retaining the angles for travel.
        self.input.begin_pointer_turn(self.renderer.camera, dx);
        look(&mut self.renderer, dx, dy);
    }
    fn mouse_look(&mut self, enable: bool) {
        self.input.cancel_pointer();
        self.input.clear_pending();
        let available = if enable {
            self.window
                .set_cursor_grab(CursorGrabMode::Confined)
                .or_else(|_| self.window.set_cursor_grab(CursorGrabMode::Locked))
                .is_ok()
        } else {
            let _ = self.window.set_cursor_grab(CursorGrabMode::None);
            false
        };
        self.window.set_cursor_visible(!available);
        self.mouse_look = available;
        if available {
            self.playback.follow = false;
        }
    }
    fn press(&mut self, k: K, o: &Options) {
        let r = &mut self.renderer;
        let p = &mut self.playback;
        if k == K::F1 && r.outdoor {
            self.help = !self.help;
            self.cue.1 = 0.;
            return;
        }
        if matches!(k, K::KeyW | K::KeyA | K::KeyS | K::KeyD | K::KeyX | K::KeyR)
            || self.visits.at(k).is_some()
        {
            self.help = false;
            self.cue.1 = 0.;
        }
        if let (Some(gate), Some(floor)) = (&mut self.gate, &mut self.footing) {
            let loaded = self.errand.as_ref().is_some_and(bread::Errand::busy);
            if k == K::KeyR {
                gate.reset(floor);
            }
            if k == K::KeyX
                && self.grounded
                && let Some(msg) = gate.interact(r.camera, floor, loaded)
            {
                self.cue = (msg, if msg.is_empty() { 0. } else { 2.1 });
                p.follow = false;
                self.input.clear_pending();
                return;
            }
            if gate.busy()
                && (self.visits.at(k).is_some() || matches!(k, K::KeyP | K::KeyC | K::F8))
            {
                return;
            }
            if k == K::KeyP && !gate.open() {
                self.cue = ("Open both gates to follow the walk", 2.4);
                return;
            }
            if k == K::F8 && !loaded {
                if let Some(c) = gate.visit(floor, 0) {
                    self.grounded = true;
                    self.help = false;
                    self.cue.1 = 0.;
                    self.input.cancel_pointer();
                    self.input.clear_pending();
                    p.follow = false;
                    r.camera = c;
                    r.cut();
                }
                return;
            }
        }
        if let Some(job) = &mut self.errand {
            if k == K::KeyX && self.grounded {
                if let Some(floor) = &self.footing
                    && job.interact(r.camera, floor)
                {
                    p.follow = false;
                    self.input.clear_pending();
                }
                return;
            }
            if k == K::KeyR {
                job.reset();
            }
            if job.busy() && (self.visits.at(k).is_some() || matches!(k, K::KeyC | K::KeyP)) {
                return;
            }
        }
        if let Some(camera) = self.visits.at(k) {
            p.follow = false;
            self.grounded = true;
            self.input.cancel_pointer();
            self.input.clear_pending();
            r.camera = camera;
            r.cut();
            return;
        }
        // Queue changes after the preceding present and before the next
        // acquire. The diagnostic passes need full native history buffers.
        if r.settings.temporal {
            let mode = self.next_mode.unwrap_or_else(|| r.mode());
            if k == K::F6 {
                self.next_mode = Some(match mode {
                    dlss::Mode::Off => dlss::Mode::Auto,
                    dlss::Mode::Dlaa => dlss::Mode::Off,
                    _ => dlss::Mode::Dlaa,
                });
                r.settings.debug_view = 0;
                return;
            }
            if mode != dlss::Mode::Off && matches!(k, K::KeyF | K::KeyV | K::KeyT) {
                self.next_mode = Some(dlss::Mode::Off);
            }
        }
        let s = &mut r.settings;
        match k {
            K::KeyC if self.footing.is_some() => {
                // The control switch alone cannot invalidate a stationary
                // image. A real landing is detected by the next draw.
                self.grounded = !self.grounded;
                p.follow = false;
            }
            K::KeyH => s.curve = s.curve.next(r.outdoor),
            K::F11 => {
                let target = self
                    .window
                    .fullscreen()
                    .is_none()
                    .then_some(Fullscreen::Borderless(None));
                self.window.set_fullscreen(target);
            }
            K::Space => p.running = !p.running,
            K::KeyP => {
                p.follow = !p.follow;
                if p.follow {
                    self.grounded = self.footing.is_some();
                    p.running = true;
                }
            }
            K::KeyL => p.light = !p.light,
            K::KeyG => p.hinge = !p.hinge,
            K::KeyB => p.breeze = !p.breeze,
            K::KeyO => p.blackout = !p.blackout,
            K::KeyF if s.temporal => {
                s.debug_view = if s.debug_view >= 2 {
                    0
                } else {
                    s.debug_view + 1
                }
            }
            K::KeyV if s.temporal => {
                s.debug_view = match s.debug_view {
                    5 | 6 => s.debug_view + 1,
                    7 => 0,
                    _ => 5,
                };
            }
            K::KeyF => s.filter = !s.filter,
            K::KeyT if s.temporal => {
                s.debug_view = match s.debug_view {
                    3 => 4,
                    4 => 0,
                    _ => 3,
                };
            }
            K::KeyR => {
                r.camera = self.home;
                self.grounded =
                    (o.walk || (r.outdoor && o.camera.is_none())) && self.footing.is_some();
                *p = Playback::new(o);
                r.cut();
            }
            K::BracketLeft => s.exposure = (s.exposure - 0.5).max(-16.),
            K::BracketRight => s.exposure = (s.exposure + 0.5).min(16.),
            _ => {}
        }
    }
    fn drawable_size(&self) -> Option<PhysicalSize<u32>> {
        let size = self.window.inner_size();
        (size.width > 0 && size.height > 0 && self.window.is_minimized() != Some(true))
            .then_some(size)
    }
    fn draw(&mut self, o: &Options, scene: &Scene) -> Result<bool> {
        let resizing = self.dirty || self.next_mode.is_some();
        if self.dirty {
            let Some(size) = self.drawable_size() else {
                return Ok(false);
            };
            self.chain.resize(size.width, size.height)?;
            self.renderer.settings.bgra = self.chain.bgra;
            self.dirty = false;
        }
        let r = &mut self.renderer;
        let extent = self.chain.extent;
        if let Some(mode) = self.next_mode.take() {
            let size = [extent.width, extent.height];
            if let Err(e) = r.reconstruct_at(mode, size) {
                if mode == dlss::Mode::Off {
                    return Err(e);
                }
                eprintln!(
                    "Unable to select {} ({e:#}). Returning to native.",
                    mode.label()
                );
                r.reconstruct_at(dlss::Mode::Off, size)?;
            }
            self.help = false;
            self.cue = if mode != dlss::Mode::Off && r.mode() == dlss::Mode::Off {
                ("Native    ·    DLSS unavailable", 3.)
            } else {
                (r.mode().label(), 2.3)
            };
        } else if resizing {
            r.resize(extent.width, extent.height)?;
        }
        let dt = if o.smoke > 0 {
            1. / 60.
        } else if resizing {
            // Minimized time and swapchain recreation aren't camera travel.
            0.
        } else {
            live_step(self.clock.elapsed().as_secs_f32())
        };
        self.clock = Instant::now();
        let acquire = self.clock;
        if !self.chain.acquire()? {
            self.dirty = true;
            return Ok(false);
        }
        let simulation = Instant::now();
        // Hand over the last drawn camera before the route can take another
        // step. This also covers input held while a route was reset.
        let keys = self.input.camera_keys(dt);
        if keys.takes_over() {
            self.playback.follow = false;
        }
        let time = self.playback.advance(dt);
        let extraction = Instant::now();
        let mut pose = scene.pose(time)?;
        if self.playback.follow {
            // Manual control freezes the route clock. Returning from the
            // same viewpoint is a normal step, even if P resumed playback.
            let returning = self.playback.last_guide != Some(r.camera);
            self.playback.guide(&mut pose.camera, self.footing.as_ref());
            if returning && pose.camera != r.camera {
                r.cut();
            }
        } else {
            pose.camera = r.camera;
        }
        if self.playback.blackout {
            pose.light[3] = glam::Vec4::ZERO;
        }
        let input = Instant::now();
        let before_arrows = pose.camera;
        if keys.yaw != 0. || keys.tilt != 0. {
            turn(&mut pose.camera, keys.yaw * dt, keys.tilt * dt);
        }
        let swinging = self.gate.as_ref().is_some_and(gate::Gate::busy);
        if !swinging && keys.axes.z != 0. && !self.errand.as_ref().is_some_and(bread::Errand::busy)
        {
            self.grounded = false;
        }
        if swinging {
            if let (Some(gate), Some(floor)) = (&mut self.gate, &mut self.footing) {
                gate.advance(floor, &mut pose.camera, dt);
            }
        } else if !self.playback.follow {
            let old_eye = pose.camera.eye;
            let (eye, landed) = match &self.footing {
                Some(floor) if self.grounded => keys.walk(floor, pose.camera, dt),
                _ => (old_eye + keys.flight(before_arrows, dt), false),
            };
            pose.camera.eye = eye;
            if let (Some(job), Some(floor)) = (&mut self.errand, &self.footing) {
                job.advance(floor, old_eye, &mut pose.camera, dt);
            }
            if landed || pose.camera.eye.distance_squared(old_eye) > 0.25 {
                r.cut();
            }
        }
        if let Some(job) = &self.errand {
            job.apply(&mut pose);
        }
        if let Some(gate) = &self.gate {
            gate.apply(&mut pose);
        }
        r.set_pose(pose);
        if r.outdoor {
            use crate::legend::Text;
            let mut hint = self
                .errand
                .as_ref()
                .filter(|_| self.grounded)
                .map_or("", |job| job.hint(r.camera));
            if self.grounded
                && let Some(gate) = &self.gate
            {
                let loaded = self.errand.as_ref().is_some_and(bread::Errand::busy);
                let prompt = gate.hint(r.camera, loaded);
                if !prompt.is_empty() {
                    hint = prompt;
                }
            }
            let (text, alpha) = if r.settings.debug_view != 0 {
                (Text::Hidden, 0.)
            } else if self.help {
                (Text::Help, 1.)
            } else if self.cue.1 > 0. {
                (Text::Message(self.cue.0), (self.cue.1 * 2.5).min(1.))
            } else if !hint.is_empty() {
                (Text::Message(hint), 1.)
            } else {
                (Text::Hidden, 0.)
            };
            r.notice(text, alpha)?;
            self.cue.1 = (self.cue.1 - dt).max(0.);
        }
        let record = Instant::now();
        r.frame_ms = (dt * 1000.).clamp(1., 250.);
        let times = r.render(1, true, Some(&mut self.chain))?;
        let present = Instant::now();
        self.dirty = !self.chain.present()?;
        if o.smoke > 0 && !o.smoke_pause && o.smoke_village.is_none() && self.frames >= o.warmup {
            let elapsed = |a: Instant, b: Instant| (b - a).as_secs_f64() * 1e3;
            let submitted = Instant::now();
            let gpu = times.iter().sum::<f64>() + r.update_ms + r.reconstruct_ms;
            self.timing.push([
                elapsed(acquire, simulation),
                elapsed(simulation, extraction),
                elapsed(extraction, input),
                elapsed(input, record),
                (elapsed(record, present) - r.q.submit_ms - r.q.wait_ms).max(0.),
                r.q.submit_ms,
                r.q.wait_ms,
                elapsed(present, submitted),
                elapsed(acquire, submitted),
                r.update_ms,
                times[0],
                r.reconstruct_ms,
                times[1] + times[2],
                gpu,
            ]);
        }
        if self.frames.is_multiple_of(15) {
            let view = if r.mode() != dlss::Mode::Off {
                r.mode().label()
            } else if r.settings.temporal {
                [
                    "Native",
                    "raw camera sample",
                    "spatial",
                    "age",
                    "motion",
                    "direct diffuse",
                    "indirect diffuse",
                    "glossy",
                ][r.settings.debug_view as usize]
            } else if r.settings.filter {
                "spatial mean"
            } else {
                "raw mean"
            };
            let p = &self.playback;
            let playback = if p.follow {
                "guided"
            } else if self.grounded {
                "walking"
            } else {
                "free"
            };
            let state = if p.running { "" } else { " paused" };
            let gpu = times.iter().sum::<f64>() + r.update_ms + r.reconstruct_ms;
            let hint = self.errand.as_ref().map_or("", |job| job.hint(r.camera));
            self.window.set_title(&format!("EnglandRPG    {hint}    |    {} × {}    |    {playback}{state}    |    {view}    |    {:.2} ms GPU    |    EV {:+.2}    |    Tab  look     F6  quality     F11  fullscreen",
                self.chain.extent.width,self.chain.extent.height,gpu,r.settings.exposure));
        }
        self.frames += 1;
        if o.smoke_village.is_some() {
            return Ok(self.frames == VILLAGE_FRAMES);
        }
        if o.smoke_pause {
            return Ok(self.frames == PAUSE_FRAMES);
        }
        if o.smoke > 0 && self.frames == o.smoke {
            let order = [
                "acquire",
                "simulation",
                "extract",
                "input",
                "record_and_other",
                "submit",
                "fence_wait",
                "present",
                "host_through_present",
                "update",
                "trace",
                "reconstruct",
                "display_and_copy",
                "gpu_total",
            ];
            let stages = order
                .iter()
                .enumerate()
                .map(|(i, name)| {
                    (
                        *name,
                        stats(&self.timing.iter().map(|t| t[i]).collect::<Vec<_>>()),
                    )
                })
                .collect::<std::collections::BTreeMap<_, _>>();
            let report = json!({"width":self.chain.extent.width,"height":self.chain.extent.height,
                "reconstruction":r.mode().label(),"render_size":r.render_size(),
                "device":r.g.name,"driver_raw":r.g.driver,"validation":o.validate,
                "hidden":true,"present_mode":"FIFO","warmup":o.warmup,
                "memory":r.g.memory_stats(),"ms":stages});
            println!("WSI {report}");
            let c = r.capture()?;
            ensure!(
                c.rgb.iter().flatten().all(|v| v.is_finite() && *v >= 0.),
                "invalid viewer capture"
            );
            if o.settings.power > 0. && !self.playback.blackout {
                ensure!(c.rgb.iter().any(|v| v[0] > 0.), "empty viewer");
                ensure!(
                    c.pixels.len()
                        == self.chain.extent.width as usize * self.chain.extent.height as usize
                        && c.pixels.iter().any(|v| v[..3].iter().any(|&b| b != 0))
                        && c.pixels.iter().all(|v| v[3] == 255),
                    "incomplete or black presentation image"
                );
            }
            println!(
                "Presented {} frames, {} samples after reset, last GPU ms {:?}",
                self.frames, r.samples, times
            );
            return Ok(true);
        }
        Ok(false)
    }

    fn check_pause(&mut self, o: &Options, scene: &Scene) -> Result<()> {
        // Endpoint in presented frames, keys for this interval, expected
        // accumulated samples. The last moving frame is sample one.
        let stages: &[(&str, u32, &[K], u32)] = &[
            ("guided", 10, &[], 1),
            ("pause", 11, &[K::Space], 2),
            ("threshold", 777, &[], 768),
            ("free", 778, &[K::KeyC], 769),
            ("settled", 779, &[K::KeyC, K::KeyP, K::Space], 770),
            ("step", 780, &[K::KeyD, K::ArrowRight], 1),
            ("still", 781, &[], 2),
            ("off", 782, &[K::KeyO], 1),
            ("hold_off", 783, &[], 2),
            ("on", 784, &[K::KeyO], 1),
            ("hold_on", 785, &[], 2),
            ("resume", 786, &[K::KeyP], 1),
            ("moving_off", 787, &[K::KeyO], 1),
            ("moving_on", 788, &[K::KeyO], 1),
            ("retake", 789, &[K::Space, K::KeyD, K::ArrowRight], 1),
            ("rise", 790, &[K::KeyE], 1),
            ("hover", 791, &[], 2),
            ("land", 792, &[K::KeyC], 1),
            ("landed", 793, &[], 2),
            ("return", 794, &[K::KeyP], 1),
            ("camera_only", 795, &[K::KeyG, K::KeyL, K::KeyB], 1),
            ("hinge_only", 796, &[K::KeyG], 1),
            ("panel_only", 797, &[K::KeyG, K::KeyL], 1),
            ("wind_only", 798, &[K::KeyL, K::KeyB], 1),
            ("together", 799, &[K::KeyG, K::KeyL], 1),
            ("end", PAUSE_FRAMES, &[], 1),
        ];
        let mut rows = Vec::new();
        let mut attempts = 0;
        // Hidden windows have no OS focus. Exercise the local input
        // state, including a complete tap and repeated power changes.
        self.input.focus(true);
        for &(stage, end, keys, samples) in stages {
            let before = self.renderer.camera;
            let phase = self.playback.phase;
            let wind = self.playback.wind;
            let tap = matches!(end, 780 | 789);
            if end == 779 {
                // The same-size swapchain must survive recreation with
                // its paused radiance and accumulated samples intact.
                self.dirty = true;
            }
            for &key in keys {
                ensure!(
                    self.input.key(key, ElementState::Pressed, false, false),
                    "{stage} ignored {key:?}"
                );
                self.press(key, o);
                // Both movement edges arrive before we draw again. The
                // first manual frame must consume each tap exactly once.
                if tap {
                    self.input.key(key, ElementState::Released, false, false);
                }
            }
            // Steer against the arrow tap. A ground step must include
            // the pointer contribution exactly once in its curved path.
            const POINTER: f32 = -30. * 0.002;
            if end == 789 {
                self.pointer_look(POINTER, 0.);
            }
            while self.frames < end {
                attempts += 1;
                ensure!(attempts <= PAUSE_FRAMES + 8, "{stage} failed to present");
                self.draw(o, scene)?;
            }
            if !tap {
                for &key in keys {
                    self.input.key(key, ElementState::Released, false, false);
                }
            }
            let r = &mut self.renderer;
            let p = &self.playback;
            let paused = matches!(end, 11..=785 | 789..=793);
            let manual = matches!(end, 778 | 780..=785 | 789..=793);
            let flight = matches!(end, 778 | 790 | 791);
            let off = matches!(end, 782 | 783 | 787);
            let channels = match end {
                795 => [false; 3],
                796 => [false, true, false],
                797 => [true, false, false],
                798 => [false, false, true],
                _ => [true; 3],
            };
            ensure!(
                p.running != paused
                    && p.follow != manual
                    && self.grounded != flight
                    && p.blackout == off
                    && [p.light, p.hinge, p.breeze] == channels
                    && (wind == p.wind) == (paused || !p.breeze),
                "{stage} unexpected playback state"
            );
            // A moving camera always has one raw sample. Only the submitted
            // history bit can distinguish a continuation from a full cut.
            let history = !matches!(end, 782..=784 | 786..=788 | 792 | 794);
            let pose = |phase: [f64; 3], wind: f64| {
                scene.pose(Time {
                    camera: 0.,
                    light: tour::panel(phase[1]),
                    rigid: tour::hinge(phase[2]),
                    wind: wind as f32,
                })
            };
            let mut a = pose(phase, wind)?;
            let mut b = pose(p.phase, p.wind)?;
            a.camera = before;
            b.camera = if manual {
                r.camera
            } else {
                let floor = self.footing.as_ref().context("missing tour footing")?;
                tour::camera(p.phase[0], floor)
            };
            if off {
                b.light[3] = glam::Vec4::ZERO;
            }
            // Only the first interval spans multiple moving frames.
            if end > 10 {
                r.check_present(stage, &a, &b, history)?;
            }
            if end >= 794 {
                // These intervals are exactly one presented frame. Test
                // continuation from the old phase, including paused channels.
                let dt = f64::from(1.0f32 / 60.);
                for (i, active) in [true, p.light, p.hinge].into_iter().enumerate() {
                    let expected = if active {
                        (phase[i] + dt / tour::PERIOD).rem_euclid(1.)
                    } else {
                        phase[i]
                    };
                    ensure!(p.phase[i] == expected, "{stage} lost phase {i}");
                }
                if p.breeze {
                    ensure!(p.wind == (wind + dt) % 86400., "{stage} lost wind phase");
                }
                // A moving camera alone leaves the acceleration structures
                // untouched. Compare extracted transforms so absent foliage
                // and a stationary hinge require no spurious updates.
                let blades = scene
                    .parts
                    .iter()
                    .filter(|part| part.kind == motion::Kind::Foliage)
                    .count() as u32;
                let bottom = if a.wind == b.wind { 0 } else { blades };
                let top = u32::from(a.transforms != b.transforms || bottom > 0);
                ensure!(
                    r.world.updates == [bottom, top],
                    "{stage} expected [{bottom}, {top}] updates, got {:?}",
                    r.world.updates
                );
            }
            if tap {
                ensure!(
                    before.eye != r.camera.eye && before.forward != r.camera.forward,
                    "{stage} did not move and turn"
                );
                if end == 789 {
                    let mut expected = before;
                    turn(&mut expected, POINTER + 1. / 60., 0.);
                    let right = (before.forward + expected.forward)
                        .cross(Vec3::Z)
                        .normalize();
                    // Ground level varies even during a short strafe.
                    let floor = self.footing.as_ref().context("missing tour footing")?;
                    let step = floor.step(before.eye, right * (1.25 / 60.));
                    ensure!(
                        expected.forward.distance(r.camera.forward) < 2.0e-6
                            && step.distance(r.camera.eye) < 0.000025,
                        "{stage} inconsistent mouse and keyboard turn"
                    );
                }
            } else if matches!(end, 790 | 792) {
                let dz = if flight { 1.25 / 60. } else { -1.25 / 60. };
                ensure!(
                    before.forward == r.camera.forward
                        && before.eye.truncate() == r.camera.eye.truncate()
                        && (r.camera.eye.z - before.eye.z - dz).abs() < 1.0e-6
                        && (flight
                            || self.footing.as_ref().is_some_and(|floor| {
                                floor.step(before.eye, Vec3::ZERO) == r.camera.eye
                            })),
                    "{stage} unexpected vertical movement"
                );
            } else {
                ensure!((before == r.camera) == paused, "{stage} camera motion");
            }
            ensure!(
                r.samples == samples,
                "{stage} expected {samples} samples, got {}",
                r.samples
            );
            let c = r.capture()?;
            ensure!(
                c.rgb.iter().flatten().all(|v| v.is_finite() && *v >= 0.),
                "{stage} invalid film"
            );
            let y = c
                .rgb
                .iter()
                .map(|v| {
                    0.2126 * f64::from(v[0]) + 0.7152 * f64::from(v[1]) + 0.0722 * f64::from(v[2])
                })
                .sum::<f64>()
                / c.rgb.len() as f64;
            let lit = c.pixels.iter().filter(|v| v[..3] != [0; 3]).count();
            let error = (samples > 768).then(|| display_error(&c, r.settings));
            rows.push(json!({
                "stage":stage, "frame":end, "samples":r.samples, "mean_y":y, "lit_pixels":lit,
                "max_display_error":error, "running":p.running, "guided":p.follow,
                "blackout":p.blackout, "grounded":self.grounded, "wind":p.wind,
                "phase":p.phase, "channels":channels, "updates":r.world.updates,
                "history":(end > 10).then_some(history), "lamp":b.light[0].to_array(),
                "eye":r.camera.eye.to_array(),
                "forward":r.camera.forward.to_array()
            }));
            ensure!(
                (y == 0.) == off && (lit == 0) == off,
                "{stage} unexpected light, mean {y}, {lit} lit pixels"
            );
            ensure!(
                error.is_none_or(|e| e <= 1),
                "{stage} display differs from mean by {error:?} codes"
            );
        }
        let report = json!({
            "device":self.renderer.g.name, "validation":o.validate, "frames":self.frames,
            "width": self.chain.extent.width, "height":self.chain.extent.height, "stages":rows
        });
        println!("PAUSE {report}");
        Ok(())
    }
}
struct App {
    live: Option<Live>,
    o: Options,
    scene: Scene,
    err: Option<anyhow::Error>,
}
impl ApplicationHandler for App {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        if self.live.is_none() {
            match Live::create(el, &self.o, &self.scene) {
                Ok(mut live) if self.o.smoke_pause => {
                    self.err = live.check_pause(&self.o, &self.scene).err();
                    el.exit();
                }
                Ok(mut live) if self.o.smoke_village.is_some() => {
                    self.err = live.check_village(&self.o, &self.scene).err();
                    el.exit();
                }
                Ok(mut live) if self.o.smoke > 0 => {
                    // Hidden windows may never receive WM_PAINT. Exercise the
                    // complete acquire/render/present path explicitly.
                    let frames = self.o.smoke;
                    let result = (|| -> Result<()> {
                        for _ in 0..frames.saturating_add(8) {
                            if live.frames == 2 {
                                live.input.held.extend([K::KeyD, K::ArrowRight]);
                            } else if live.frames == 4 {
                                live.input.held.clear();
                            } else if live.frames == 5 {
                                live.input.held.insert(K::KeyQ);
                            } else if live.frames == 6 {
                                live.input.held.clear();
                                live.press(K::KeyC, &self.o);
                            } else if live.frames == 7 {
                                live.dirty = true;
                            } else if live.frames == 9 {
                                live.press(K::KeyR, &self.o);
                            }
                            if live.draw(&self.o, &self.scene)? {
                                return Ok(());
                            }
                        }
                        bail!("unable to present {frames} frames")
                    })();
                    self.err = result.err();
                    el.exit();
                }
                Ok(live) => self.live = Some(live),
                Err(e) => {
                    self.err = Some(e);
                    el.exit();
                }
            }
        }
    }
    fn device_event(&mut self, _: &ActiveEventLoop, _: DeviceId, event: DeviceEvent) {
        if let Some(l) = self.live.as_mut()
            && l.input.focused
            && l.mouse_look
            && let DeviceEvent::MouseMotion { delta: (dx, dy) } = event
            && (dx != 0. || dy != 0.)
        {
            l.pointer_look(dx as f32 * 0.002, -dy as f32 * 0.002);
        }
    }
    fn window_event(&mut self, el: &ActiveEventLoop, _: WindowId, event: WindowEvent) {
        let Some(l) = self.live.as_mut() else { return };
        match event {
            WindowEvent::CloseRequested => el.exit(),
            WindowEvent::Resized(_) => {
                l.input.cancel_pointer();
                l.dirty = true;
            }
            WindowEvent::CursorLeft { .. } => l.input.cancel_pointer(),
            WindowEvent::Focused(focused) => {
                l.input.focus(focused);
                if !focused && l.mouse_look {
                    l.mouse_look(false);
                }
            }
            WindowEvent::KeyboardInput {
                event,
                is_synthetic,
                ..
            } => {
                let PhysicalKey::Code(k) = event.physical_key else {
                    return;
                };
                if !l.input.key(k, event.state, is_synthetic, event.repeat) {
                    return;
                }
                match k {
                    K::Escape if l.mouse_look => l.mouse_look(false),
                    K::Escape => el.exit(),
                    K::Tab => l.mouse_look(!l.mouse_look),
                    _ => {
                        if l.mouse_look && matches!(k, K::KeyP | K::KeyR) {
                            l.mouse_look(false);
                        }
                        l.press(k, &self.o);
                    }
                }
            }
            WindowEvent::MouseWheel { delta, .. } if l.input.focused => {
                let Some(fov) = wheel_fov(l.renderer.camera.fov, delta) else {
                    return;
                };
                l.playback.follow = false;
                let r = &mut l.renderer;
                r.camera.fov = fov;
                r.samples = 0;
            }
            WindowEvent::MouseInput {
                state,
                button: MouseButton::Left,
                ..
            } => {
                l.input
                    .set_drag(l.input.focused && !l.mouse_look && state == ElementState::Pressed);
            }
            WindowEvent::CursorMoved { position, .. } if !l.mouse_look => {
                if let Some((dx, dy)) = l.input.cursor((position.x, position.y)) {
                    l.pointer_look(dx as f32 * 0.003, dy as f32 * 0.003);
                }
            }
            WindowEvent::RedrawRequested => match l.draw(&self.o, &self.scene) {
                Ok(true) => el.exit(),
                Ok(false) => {}
                Err(e) => {
                    self.err = Some(e);
                    el.exit();
                }
            },
            _ => {}
        }
    }
    fn about_to_wait(&mut self, _: &ActiveEventLoop) {
        if let Some(l) = &self.live
            && l.drawable_size().is_some()
        {
            l.window.request_redraw();
        }
    }
}
pub fn run(o: Options, scene: Scene) -> Result<()> {
    let mut app = App {
        live: None,
        o,
        scene,
        err: None,
    };
    EventLoop::new()?.run_app(&mut app)?;
    if let Some(e) = app.err {
        return Err(e);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use winit::dpi::PhysicalPosition;

    #[test]
    fn settled_mean_obeys_the_display_curve_and_channel_order() {
        let mut s = Options::parse(["room".to_string()].into_iter())
            .unwrap()
            .settings;
        let mut c = renderer::Capture {
            rgb: vec![[1., 0.5, 0.001, 0.]],
            pixels: vec![[255, 188, 3, 255]],
            counts: [0; 4],
            ms: 0.,
        };
        assert_eq!(display_error(&c, s), 0);
        s.exposure = 1.;
        s.curve = renderer::Curve::Reinhard;
        s.bgra = true;
        c.pixels[0] = [7, 188, 213, 255];
        assert_eq!(display_error(&c, s), 0);
        c.pixels[0][1] += 2;
        assert_eq!(display_error(&c, s), 2);
    }

    #[test]
    fn village_curve_preserves_shadow_and_highlight_order() {
        use renderer::Curve;
        let curve = Curve::Filmic;
        assert_eq!(curve.preview(0.), 0.);
        let mut prev = 0.;
        for i in -120..=110 {
            let v = curve.preview(2f32.powf(i as f32 / 10.));
            assert!(v > prev && v <= 1.);
            prev = v;
        }
        assert!(curve.preview(0.1) < Curve::Reinhard.preview(0.1));
        assert!(curve.preview(64.) < Curve::Reinhard.preview(64.));
        assert_eq!(curve.next(true).next(true).next(true), curve);
        assert_eq!(Curve::Linear.next(false).next(false), Curve::Linear);
    }

    #[test]
    fn focus_requires_a_fresh_key_press() {
        use ElementState::{Pressed, Released};
        for k in [
            K::Tab,
            K::KeyW,
            K::KeyP,
            K::KeyR,
            K::KeyO,
            K::F11,
            K::Escape,
        ] {
            let mut input = Input::default();
            assert!(!input.key(k, Pressed, false, false));
            input.focus(true);
            assert!(input.key(k, Pressed, false, false));
            assert!(!input.key(k, Pressed, false, false));
            input.set_drag(true);
            input.last = Some((24., 37.));
            input.focus(false);
            assert!(input.held.is_empty() && !input.drag && input.last.is_none());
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
    fn restoring_camera_ends_drag_but_other_controls_do_not() {
        let mut input = Input::default();
        input.focus(true);
        for key in [K::KeyP, K::KeyR] {
            input.set_drag(true);
            input.last = Some((24., 37.));
            assert!(input.key(K::Space, ElementState::Pressed, false, false));
            assert!(input.drag && input.last.is_some());
            input.key(K::Space, ElementState::Released, false, false);
            assert!(input.key(key, ElementState::Pressed, false, false));
            assert!(!input.drag && input.last.is_none());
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
        use ElementState::{Pressed, Released};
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
        assert!((d.length() - 1.25 / 60.).abs() < 1e-6);
        assert!((keys.yaw * dt - 1. / 60.).abs() < 1e-6);
        assert!(!input.camera_keys(dt).takes_over());
        assert!(input.key(K::KeyW, Pressed, false, false));
        for _ in 0..3 {
            let d = input.camera_keys(dt).travel(Vec3::Y, dt);
            assert_eq!(d, Vec3::Y * dt * 1.25);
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
        assert_eq!(d, -Vec3::Z * fast * 0.14);
    }
    #[test]
    fn cancel_short_taps_on_focus_loss_or_camera_restore() {
        use ElementState::{Pressed, Released};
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
    fn one_event_drag_uses_hover_anchor_and_cancels_cleanly() {
        let mut input = Input::default();
        input.focus(true);
        assert_eq!(input.cursor((17., 23.)), None);
        input.set_drag(true);
        assert_eq!(input.cursor((42., 14.)), Some((25., 9.)));
        input.set_drag(false);
        assert_eq!(input.cursor((45., 14.)), None);
        input.set_drag(true);
        assert_eq!(input.cursor((46., 17.)), Some((1., -3.)));
        input.cancel_pointer();
        assert!(!input.drag && input.last.is_none());
        input.set_drag(true);
        assert_eq!(input.cursor((500., 500.)), None);
        assert_eq!(input.cursor((500., 500.)), None);
        input.focus(false);
        assert_eq!(input.cursor((1., 1.)), None);
        assert!(!input.drag && input.last.is_none());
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
        let expected = start + (1.25 / 1.3) * Vec3::new(1. - 1.3_f32.cos(), 1.3_f32.sin(), 0.);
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
        let home = floor.step(scene.camera.eye, Vec3::ZERO);
        let mut flying = scene.camera;
        flying.eye = Vec3::new(-0.48, -1.43, 3.);
        assert_eq!(keys.walk(&floor, flying, 0.05), (home, true));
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
        ) * 1.25;
        let right = Vec3::new(w.sin(), w.cos() - 1., 0.) * (1.25 / w);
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
        assert!(keys.flight(view, dt).distance(Vec3::Y * (dt * 1.25)) < 1e-6);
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
        ) * 1.25;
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
            lifted.eye.z += 1.25 * dt;
            assert_eq!(hold.walk(&floor, view, dt), (view.eye, false));
            assert_eq!(hold.walk(&floor, lifted, dt), (view.eye, true));
            let (travel, corrected) = step.walk(&floor, view, dt);
            assert!(!corrected);
            assert_ne!(travel, view.eye);
            assert_eq!(step.walk(&floor, lifted, dt), (travel, true));
        }
    }

    #[test]
    fn pause_takeover_and_return() {
        let o = Options::parse(["a", "--walk"].map(str::to_string).into_iter()).unwrap();
        let mut p = Playback::new(&o);
        assert_eq!(p.advance(0.), Time::at(0.));
        let halfway = p.advance(2.);
        assert_eq!(halfway, Time::at(0.5));
        p.running = false;
        assert_eq!(p.advance(11.), halfway);
        p.follow = false;
        p.breeze = false;
        p.light = false;
        p.running = true;
        assert_eq!(
            p.advance(2.),
            Time {
                rigid: 1.,
                ..halfway
            }
        );
        assert_eq!(
            p.advance(4.),
            Time {
                rigid: 0.,
                ..halfway
            }
        );
    }
    #[test]
    fn guide_loops_while_light_hinge_and_breeze_can_pause_independently() {
        let o = Options::parse(["opening", "--tour"].into_iter().map(str::to_owned)).unwrap();
        let mut p = Playback::new(&o);
        let first = p.advance(0.);
        p.hinge = false;
        let a = p.advance(2.);
        assert_eq!(a.rigid, first.rigid);
        assert_ne!(a.light, first.light);
        p.light = false;
        p.hinge = true;
        p.breeze = false;
        let b = p.advance(2.);
        assert_ne!(a.rigid, b.rigid);
        assert_eq!(a.light, b.light);
        assert_eq!(a.wind, b.wind);
        p.follow = false;
        let saved = p.phase[0];
        p.advance(1.);
        assert_eq!(p.phase[0], saved);
        p.running = false;
        assert_eq!(p.advance(0.), p.advance(2.));
        let mut p = Playback::new(&o);
        let next = p.advance(tour::PERIOD as f32);
        assert_eq!(first.light, next.light);
        assert_eq!(first.rigid, next.rigid);
        assert_eq!(p.phase[0], 0.);
        assert!(next.wind > first.wind);
    }
}
