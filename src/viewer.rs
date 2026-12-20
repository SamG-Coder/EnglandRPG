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
mod experiment;
#[cfg(test)]
mod input_review;
mod menu_review;
mod pacing;
mod pacing_review;
mod pause;
pub(crate) mod preferences;
mod village_review;
use experiment::Experiment;
use pacing::Pacing;
pub(super) use village_review::VILLAGE_FRAMES;

/// Smooth the turnaround of the authored moves. Wind has a continuous clock
/// in seconds. Each switch pauses its own channel without seeking the others.
struct Playback {
    phase: [f64; 3],
    tour: bool,
    wind: f64,
    fire: f64,
    weather: crate::weather::Weather,
    weather_time: f64,
    running: bool,
    follow: bool,
    last_guide: Option<scene::Camera>,
    light: bool,
    hinge: bool,
    panel_stop: Option<f32>,
    shutter_stop: Option<f32>,
    breeze: bool,
    blackout: bool,
    experiment: Option<Experiment>,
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
            fire: f64::from(time.wind),
            weather: o.weather,
            weather_time: f64::from(time.wind),
            running: o.animate,
            follow: o.walk,
            last_guide: None,
            light: !o.experiment,
            hinge: !o.experiment,
            panel_stop: None,
            shutter_stop: None,
            breeze: true,
            blackout: false,
            experiment: o.experiment.then(Experiment::default),
        }
    }
    fn conditions(&self) -> crate::weather::Sample {
        self.weather.sample(self.weather_time as f32, self.breeze)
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
    // Hold an exact endpoint without seeking the saved phase.
    fn snap_studio(&mut self, key: K) {
        if !self.tour && self.experiment.is_none() {
            return;
        }
        let now = self.advance(0.);
        let (active, stop, position) = match key {
            K::KeyJ => (&mut self.light, &mut self.panel_stop, now.light),
            K::KeyK => (&mut self.hinge, &mut self.shutter_stop, now.rigid),
            _ => return,
        };
        *stop = Some(if position < 0.5 { 1. } else { 0. });
        *active = false;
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
            self.fire = (self.fire + f64::from(dt)) % 86400.;
            self.weather_time = (self.weather_time + f64::from(dt)) % 86400.;
            if let Some(experiment) = &mut self.experiment {
                experiment.advance(dt);
            }
        }
        // Resuming a channel while paused must not change this pose.
        if self.running && dt > 0. {
            if self.light {
                self.panel_stop = None;
            }
            if self.hinge {
                self.shutter_stop = None;
            }
        }
        let [camera, light, rigid] = if self.tour {
            [0., tour::panel(self.phase[1]), tour::hinge(self.phase[2])]
        } else {
            self.phase.map(|p| ((1. - p.cos()) * 0.5) as f32)
        };
        Time {
            camera,
            light: self.panel_stop.unwrap_or(light),
            rigid: self.shutter_stop.unwrap_or(rigid),
            wind: self.wind as f32,
        }
    }
}

const WALK_SPEED: f32 = 1.85;
const RUN_SPEED: f32 = 4.;
const LOAD_SPEED: f32 = 1.25;

#[derive(Default)]
struct CameraKeys {
    axes: Vec3, // strafe, forward, vertical
    yaw: f32,
    tilt: f32,
    pointer_yaw: f32,
    pitch_before_pointer: Option<f32>,
    running: bool,
    loaded: bool,
}
impl CameraKeys {
    fn carrying(&mut self) {
        self.axes.z = 0.;
        self.loaded = true;
    }
    fn takes_over(&self) -> bool {
        self.axes != Vec3::ZERO || self.yaw != 0. || self.tilt != 0.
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
        // interval. Each sweep spans at most 17 mm even at a run.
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
    captured: bool,
    held: HashSet<K>,
    pending: HashSet<K>,
    run_tap: bool,
    pointer_yaw: f32,
    pitch_before_pointer: Option<f32>,
}
impl Input {
    fn wants_capture(&self, button: MouseButton, state: ElementState) -> bool {
        self.focused && !self.captured && button == MouseButton::Left && state.is_pressed()
    }
    fn capture_key(&self, key: K) -> Option<bool> {
        match key {
            K::Tab => Some(!self.captured),
            K::Escape if self.captured => Some(false),
            _ => None,
        }
    }
    fn grab_window(&mut self, window: &Window, enable: bool) {
        self.capture(enable, |mode| window.set_cursor_grab(mode).is_ok());
        window.set_cursor_visible(!self.captured);
    }
    fn window_focus(&mut self, window: &Window, focused: bool) {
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
    fn raw_motion(&self, (dx, dy): (f64, f64)) -> Option<(f32, f32)> {
        let (yaw, pitch) = (dx as f32 * 0.002, -dy as f32 * 0.002);
        (self.focused
            && self.captured
            && yaw.is_finite()
            && pitch.is_finite()
            && (yaw != 0. || pitch != 0.))
            .then_some((yaw, pitch))
    }
    fn shift(&self) -> bool {
        self.held.contains(&K::ShiftLeft) || self.held.contains(&K::ShiftRight)
    }
    fn movement_key(k: K) -> bool {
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
    fn begin_pointer_turn(&mut self, camera: scene::Camera, dx: f32) {
        self.pointer_yaw += dx * look_gain(camera.fov);
        // Keep the initial pitch once. A clamped mouse turn can be much
        // smaller than the sum of its raw motion events.
        self.pitch_before_pointer
            .get_or_insert_with(|| elevation(camera.forward));
    }
    fn clear_pending(&mut self) {
        self.pending.clear();
        self.run_tap = false;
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
            // Retain a complete Shift+movement tap between draws. A
            // released modifier must never accelerate a held walk.
            running: self.shift()
                || (self.run_tap && !self.held.iter().copied().any(Self::translation)),
            loaded: false,
        };
        self.clear_pending();
        keys
    }
    fn focus(&mut self, focused: bool) {
        self.focused = focused;
        if !focused {
            self.held.clear();
            self.clear_pending();
            self.captured = false;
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

// Check sr_display.comp against the full-size HDR image it receives.
// Use an independent CPU conversion and allow a single code of rounding.
fn display_error(hdr: &[[f32; 4]], pixels: &[[u8; 4]], s: Settings) -> u8 {
    assert_eq!(hdr.len(), pixels.len());
    let mut error = 0;
    for (linear, pixel) in hdr.iter().zip(pixels) {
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
    audio: Option<crate::sound::Output>,
    renderer: Renderer,
    rig: motion::Rig,
    chain: Chain,
    pause: pause::Pause,
    window: Window,
    input: Input,
    footing: Option<Footing>,
    visits: visits::Visits,
    errand: Option<bread::Errand>,
    gate: Option<gate::Gate>,
    grounded: bool,
    clock: Instant,
    pacing: Pacing,
    frames: u32,
    timing: Vec<[f64; 14]>,
    dirty: bool,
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
    fn create(el: &ActiveEventLoop, o: &Options, source: Scene) -> Result<Self> {
        let scene = &source;
        let interactive = o.smoke == 0;
        let pacing = Pacing::new(o);
        let pause = pause::Pause::new(o, scene.site.is_some());
        let video = pause.active;
        let initial = if interactive && !pacing.reviewing() && !video.fullscreen {
            pause::window_size(video, el.primary_monitor().as_ref())
        } else {
            PhysicalSize::new(video.width, video.height)
        };
        // No blank window eating clicks while the geometry and DLSS load.
        // Show it from resumed once the live event handler owns the scene.
        let window = el.create_window(
            Window::default_attributes()
                .with_title("EnglandRPG")
                .with_visible(false)
                .with_fullscreen(video.fullscreen.then_some(Fullscreen::Borderless(None)))
                .with_active(interactive && !pacing.reviewing())
                .with_inner_size(initial),
        )?;
        let g = Gpu::new(Some(&window), o.validate, &o.adapter)?;
        crate::load_mark("Vulkan device and window");
        let size = window.inner_size();
        let mut chain = Chain::new(&g, size.width, size.height, interactive)?;
        chain.set_output([video.width, video.height])?;
        let [width, height] = chain.output();
        let mut settings = o.settings;
        settings.dlss = video.upscaler.mode(video.nvidia.reconstruction);
        let mut renderer = Renderer::new(&g, scene, width, height, settings)?;
        renderer.settings.bgra = chain.bgra;
        println!("Display  {width} × {height}  {}", renderer.mode().label());
        let footing = Footing::new(scene);
        crate::load_mark("collision");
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
        pose.weather = playback.conditions();
        if let Some(camera) = o.camera {
            pose.camera = camera;
            if o.grounded {
                let floor = footing
                    .as_ref()
                    .context("camera start needs a walkable scene")?;
                let eye = floor.step(camera.eye, Vec3::ZERO);
                ensure!(
                    eye.truncate() == camera.eye.truncate(),
                    "camera start is obstructed or outside the walkable terrain"
                );
                pose.camera.eye = eye;
            }
        } else if playback.follow {
            playback.guide(&mut pose.camera, footing.as_ref());
        }
        let home = pose.camera;
        renderer.set_pose(pose);
        let audio = if scene.site.is_none() || o.mute || pacing.reviewing() {
            None
        } else if o.smoke_menu.is_some() {
            renderer.listen()?;
            Some(crate::sound::Output::monitor())
        } else if interactive {
            match crate::sound::Output::open().and_then(|output| {
                renderer.listen()?;
                Ok(output)
            }) {
                Ok(output) => Some(output),
                Err(reason) => {
                    eprintln!("Continuing without audio: {reason:#}");
                    None
                }
            }
        } else {
            None
        };
        if interactive {
            renderer.q.defer_presentation();
        }
        Ok(Self {
            audio,
            renderer,
            chain,
            pause,
            input: Input {
                focused: window.has_focus(),
                ..Input::default()
            },
            window,
            grounded: (o.grounded || o.walk || (scene.site.is_some() && o.camera.is_none()))
                && footing.is_some(),
            visits: visits::Visits::new(scene, footing.as_ref()),
            errand: bread::Errand::new(scene),
            gate: scene.site.as_ref().and_then(|site| site.gate.clone()),
            footing,
            clock: Instant::now(),
            pacing,
            frames: 0,
            timing: Vec::new(),
            dirty: false,
            help: false,
            cue: if scene.site.is_some() && o.smoke == 0 {
                (
                    "Click to look       WASD   Walk       Shift   Run       Esc   Menu",
                    5.,
                )
            } else {
                ("", 0.)
            },
            playback,
            home,
            rig: source.into_rig(),
        })
    }
    fn pointer_look(&mut self, dx: f32, dy: f32) {
        self.playback.follow = false;
        // Apply each event immediately, retaining the angles for travel.
        self.input.begin_pointer_turn(self.renderer.camera, dx);
        look(&mut self.renderer, dx, dy);
    }
    fn mouse_look(&mut self, enable: bool) {
        self.input.grab_window(&self.window, enable);
        if self.input.captured {
            self.playback.follow = false;
            self.help = false;
            self.cue.1 = 0.;
        } else if enable {
            self.cue = ("Mouse capture unavailable. Use the arrows to look.", 3.);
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
            self.input.clear_pending();
            r.camera = camera;
            r.cut();
            return;
        }
        if matches!(k, K::KeyF | K::KeyV | K::KeyT) {
            // Do not let a diagnostic signal bleed into a different view.
            r.cut();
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
                let fullscreen = self.window.fullscreen().is_none();
                self.window
                    .set_fullscreen(fullscreen.then_some(Fullscreen::Borderless(None)));
                self.pause.sync_fullscreen(fullscreen);
                self.dirty = true;
            }
            K::Space => p.running = !p.running,
            K::KeyP => {
                p.follow = !p.follow;
                if p.follow {
                    self.grounded = self.footing.is_some();
                    p.running = true;
                }
            }
            K::KeyJ | K::KeyK if !r.outdoor => p.snap_studio(k),
            K::KeyU | K::KeyI | K::KeyN | K::KeyM | K::F6 => {
                if let Some(experiment) = &mut p.experiment {
                    experiment.press(k);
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
                self.grounded = (o.grounded || o.walk || (r.outdoor && o.camera.is_none()))
                    && self.footing.is_some();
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
    fn present_frame(&mut self) -> Result<()> {
        if let Some(audio) = &mut self.audio {
            if let Some(levels) = self.pause.audio_levels().filter(|_| self.input.focused) {
                audio.update(self.renderer.sound_field()?, levels);
            } else {
                audio.suspend();
            }
        }
        self.dirty |= !self.chain.present()?;
        if self.dirty {
            self.pause.invalidate();
        } else {
            self.pause.presented(Instant::now());
        }
        Ok(())
    }
    fn draw(&mut self, o: &Options) -> Result<bool> {
        // A resize, a host write to the legend or camera, and a command
        // pool reset all require the preceding frame's fence first.
        ensure!(!self.renderer.q.pending(), "live frame still in flight");
        self.apply_changes()?;
        if self.dirty {
            self.pause.invalidate();
            let Some(size) = self.drawable_size() else {
                return Ok(false);
            };
            self.chain.resize(size.width, size.height)?;
            let v = self.pause.active;
            self.chain.set_output([v.width, v.height])?;
            self.renderer.settings.bgra = self.chain.bgra;
            self.pacing.freeze();
            self.dirty = false;
        }
        let panel = self.pause_panel();
        let r = &mut self.renderer;
        let [width, height] = self.chain.output();
        let acquire = Instant::now();
        match self.chain.acquire()? {
            present::Acquired::Ready => {}
            result => {
                self.dirty = result == present::Acquired::OutOfDate;
                self.pacing.retry_image();
                return Ok(false);
            }
        }
        // An unavailable surface image consumes neither the clock nor
        // movement taps. Sample the elapsed time at the actual takeover.
        let simulation = Instant::now();
        let interval = simulation - self.clock;
        self.clock = simulation;
        let dt = if panel.is_some() {
            0.
        } else if o.smoke > 0 {
            1. / 60.
        } else {
            self.pacing.elapsed(interval)
        };
        // Hand over the last drawn camera before the route can take another
        // step. This also covers input held while a route was reset.
        let mut keys = self.input.camera_keys(dt);
        if self.errand.as_ref().is_some_and(bread::Errand::busy) {
            keys.carrying();
        }
        if keys.takes_over() {
            self.playback.follow = false;
        }
        let time = self.playback.advance(dt);
        let extraction = Instant::now();
        let prop = self
            .playback
            .experiment
            .as_ref()
            .map_or(0., Experiment::prop);
        let mut pose = self.rig.pose_with_prop(time, prop)?;
        pose.weather = self.playback.conditions();
        if self.rig.has_fires {
            pose.fire = self.playback.fire as f32;
        }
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
            pose.gain = 0.;
        }
        let input = Instant::now();
        let before_arrows = pose.camera;
        if keys.yaw != 0. || keys.tilt != 0. {
            turn(&mut pose.camera, keys.yaw * dt, keys.tilt * dt);
        }
        let swinging = self.gate.as_ref().is_some_and(gate::Gate::busy);
        if !swinging && keys.axes.z != 0. {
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
            if landed {
                r.cut();
            }
        }
        if let Some(job) = &self.errand {
            job.apply(&mut pose);
        }
        if let Some(gate) = &self.gate {
            gate.apply(&mut pose);
        }
        let input_camera = pose.camera;
        if let Some(audio) = &mut self.audio {
            audio.motion = crate::sound::Travel {
                eye: input_camera.eye,
                seconds: dt,
                grounded: self.grounded && !swinging && panel.is_none(),
                loaded: keys.loaded,
            };
        }
        if let Some(experiment) = &self.playback.experiment {
            experiment.apply(&mut pose)?;
        }
        r.set_pose(pose);
        if let Some(panel) = panel {
            r.menu(panel)?;
        } else if r.outdoor {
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
        } else {
            r.notice(crate::legend::Text::Hidden, 0.)?;
        }
        let record = Instant::now();
        r.frame_ms = (dt * 1000.).clamp(1., 250.);
        let times = r.render(1, true, Some(&mut self.chain))?;
        self.pause.queued();
        // Keep the rendered camera in history and the unmodified one for input.
        r.camera = input_camera;
        let present = Instant::now();
        if o.smoke == 0 {
            ensure!(r.q.pending(), "live frame did not queue");
            self.pacing.queued(acquire, simulation, present, interval);
        } else {
            self.present_frame()?;
            if self.frames == 0 {
                crate::load_mark("first present");
            }
        }
        if o.smoke_menu.is_some() {
            self.frames += 1;
            return Ok(false);
        }
        let r = &mut self.renderer;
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
        if self.frames.is_multiple_of(15) && (o.smoke > 0 || self.pacing.gpu_ms.is_some()) {
            let view = r.mode().label();
            let channel = [
                "",
                "   sample",
                "   spatial",
                "   age",
                "   motion",
                "   direct diffuse",
                "   indirect diffuse",
                "   glossy",
            ][r.settings.debug_view as usize];
            let p = &self.playback;
            let playback = if p.follow {
                "guided"
            } else if self.grounded {
                "walking"
            } else {
                "free"
            };
            let state = if p.running && panel.is_none() {
                ""
            } else {
                " paused"
            };
            let gpu = self
                .pacing
                .gpu_ms
                .unwrap_or_else(|| times.iter().sum::<f64>() + r.update_ms + r.reconstruct_ms);
            let hint = self.errand.as_ref().map_or("", |job| job.hint(r.camera));
            self.window.set_title(&format!("EnglandRPG    {hint}    |    {} × {}    |    {playback}{state}    |    {view}{channel}    |    {:.2} ms GPU    |    EV {:+.2}    |    Esc  Menu",
                width,height,gpu,r.settings.exposure));
        }
        self.frames += 1;
        if o.smoke == 0 {
            return self.review_queued(o);
        }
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
            let report = json!({"width":width,"height":height,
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
                    c.pixels.len() == width as usize * height as usize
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

    fn check_pause(&mut self, o: &Options) -> Result<()> {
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
            ("off", 782, &[K::KeyO], 3),
            ("hold_off", 783, &[], 4),
            ("on", 784, &[K::KeyO], 5),
            ("hold_on", 785, &[], 6),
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
                self.draw(o)?;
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
            let history = !matches!(end, 786 | 792 | 794);
            let pose = |phase: [f64; 3], wind: f64| {
                self.rig.pose(Time {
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
                b.gain = 0.;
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
                let blades = self
                    .rig
                    .parts
                    .iter()
                    .filter(|part| part.kind == motion::Kind::Foliage)
                    .count() as u32;
                let bottom = if a.wind == b.wind { 0 } else { blades };
                let top = u32::from(
                    a.transforms != b.transforms
                        || bottom > 0
                        || (a.wind != b.wind && r.world.stem_count() > 0),
                );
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
                    let step = floor.step(before.eye, right * (WALK_SPEED / 60.));
                    ensure!(
                        expected.forward.distance(r.camera.forward) < 2.0e-6
                            && step.distance(r.camera.eye) < 0.000025,
                        "{stage} inconsistent mouse and keyboard turn"
                    );
                }
            } else if matches!(end, 790 | 792) {
                let dz = if flight { WALK_SPEED } else { -WALK_SPEED } / 60.;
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
            // Compare the actual output-size HDR against the presented
            // bytes. The path tracer's raw mean is on a different grid.
            let error = if samples > 768 || matches!(end, 782..=785 | 787..=788) {
                Some(display_error(&r.presented_hdr()?, &c.pixels, r.settings))
            } else {
                None
            };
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
                "{stage} display differs from reconstructed HDR by {error:?} codes"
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
    scene: Option<Scene>,
    err: Option<anyhow::Error>,
}
impl ApplicationHandler for App {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        if let Some(scene) = self.scene.take() {
            match Live::create(el, &self.o, scene) {
                Ok(mut live) if self.o.smoke_pause => {
                    self.err = live.check_pause(&self.o).err();
                    el.exit();
                }
                Ok(mut live) if self.o.smoke_menu.is_some() => {
                    self.err = live.review_menu(&self.o).err();
                    el.exit();
                }
                Ok(mut live) if self.o.smoke_village.is_some() => {
                    self.err = live.check_village(&self.o).err();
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
                            if live.draw(&self.o)? {
                                return Ok(());
                            }
                        }
                        bail!("unable to present {frames} frames")
                    })();
                    self.err = result.err();
                    el.exit();
                }
                Ok(live) => {
                    let live = self.live.insert(live);
                    if !live.pacing.reviewing() {
                        live.window.set_visible(true);
                        live.input.focus(live.window.has_focus());
                    }
                }
                Err(e) => {
                    self.err = Some(e);
                    el.exit();
                }
            }
        }
    }
    fn device_event(&mut self, _: &ActiveEventLoop, _: DeviceId, event: DeviceEvent) {
        if let Some(l) = self.live.as_mut()
            && !l.pacing.reviewing()
            && let DeviceEvent::MouseMotion { delta } = event
            && let Some((dx, dy)) = l.input.raw_motion(delta)
        {
            let prefs = l.pause.active;
            let scale = f32::from(prefs.sensitivity) * 0.01;
            l.pointer_look(dx * scale, dy * if prefs.invert_y { -scale } else { scale });
        }
    }
    fn window_event(&mut self, el: &ActiveEventLoop, _: WindowId, event: WindowEvent) {
        let Some(l) = self.live.as_mut() else { return };
        match event {
            WindowEvent::CloseRequested => el.exit(),
            WindowEvent::Resized(_) => {
                l.dirty = true;
                l.pause.invalidate();
            }
            // The hidden review has no OS focus or physical user input.
            // Its draws are driven by the same fence and acquire deadlines.
            _ if l.pacing.reviewing() => {}
            WindowEvent::Focused(focused) => {
                l.pause.clear_pointer();
                l.input.window_focus(&l.window, focused);
                if !focused && let Some(audio) = &mut l.audio {
                    audio.suspend();
                }
            }
            WindowEvent::Moved(_) if l.pause.open() => {
                // A monitor change can alter the Desktop resolution choice.
                l.pause.invalidate();
            }
            WindowEvent::CursorMoved { position, .. } if !l.input.captured => {
                l.menu_pointer(Some([position.x, position.y]))
            }
            WindowEvent::CursorLeft { .. } => l.menu_pointer(None),
            WindowEvent::KeyboardInput {
                event,
                is_synthetic,
                ..
            } => {
                let PhysicalKey::Code(k) = event.physical_key else {
                    return;
                };
                if k == K::Escape {
                    if l.input.focused && !is_synthetic && !event.repeat && event.state.is_pressed()
                    {
                        l.menu_back();
                    }
                    return;
                }
                // Keep navigation and renderer controls out of the movement
                // key map. Inspection shortcuts remain in the standalone lab.
                if l.pause.open() || (l.renderer.outdoor && !Input::movement_key(k)) {
                    return;
                }
                if !l.input.key(k, event.state, is_synthetic, event.repeat) {
                    return;
                }
                if let Some(capture) = l.input.capture_key(k) {
                    l.mouse_look(capture);
                } else {
                    if l.input.captured && matches!(k, K::KeyP | K::KeyR) {
                        l.mouse_look(false);
                    }
                    l.press(k, &self.o);
                }
            }
            WindowEvent::MouseWheel { delta, .. } if l.input.focused && !l.pause.open() => {
                let Some(fov) = wheel_fov(l.renderer.camera.fov, delta) else {
                    return;
                };
                l.playback.follow = false;
                let r = &mut l.renderer;
                r.camera.fov = fov;
                r.samples = 0;
            }
            WindowEvent::MouseInput { button, state, .. } => {
                if l.pause.open() {
                    if button == MouseButton::Left && l.menu_click(state.is_pressed(), &self.o) {
                        el.exit();
                    }
                } else if l.input.wants_capture(button, state) {
                    l.mouse_look(true);
                }
            }
            WindowEvent::RedrawRequested if l.can_draw() => match l.draw(&self.o) {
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
    fn about_to_wait(&mut self, el: &ActiveEventLoop) {
        if !el.exiting()
            && let Some(l) = &mut self.live
            && let Err(error) = l.schedule(el, &self.o)
        {
            self.err = Some(error);
            el.exit();
        }
        // The Windows loop can enter its message wait once more after
        // AboutToWait requests exit. Do not sleep with no future wake.
        if el.exiting() {
            el.set_control_flow(winit::event_loop::ControlFlow::Poll);
        }
    }
    fn exiting(&mut self, _: &ActiveEventLoop) {
        if let Some(l) = &mut self.live {
            if l.input.captured {
                l.mouse_look(false);
            }
            if self.err.is_some() {
                l.pacing.review = None;
            }
            if let Err(error) = l.finish_live() {
                self.err.get_or_insert(error);
            }
        }
    }
}
pub fn run(o: Options, scene: Scene) -> Result<()> {
    let mut app = App {
        live: None,
        o,
        scene: Some(scene),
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
    fn reconstructed_hdr_obeys_the_display_curve_and_channel_order() {
        let mut s = Options::parse(["room".to_string()].into_iter())
            .unwrap()
            .settings;
        let hdr = [[1., 0.5, 0.001, 0.]];
        let mut pixels = [[255, 188, 3, 255]];
        assert_eq!(display_error(&hdr, &pixels, s), 0);
        s.exposure = 1.;
        s.curve = renderer::Curve::Reinhard;
        s.bgra = true;
        pixels[0] = [7, 188, 213, 255];
        assert_eq!(display_error(&hdr, &pixels, s), 0);
        pixels[0][1] += 2;
        assert_eq!(display_error(&hdr, &pixels, s), 2);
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
        let expected =
            start + (WALK_SPEED / 1.3) * Vec3::new(1. - 1.3_f32.cos(), 1.3_f32.sin(), 0.);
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

    #[test]
    fn pause_takeover_and_return() {
        let o = Options::parse(["a", "--walk"].map(str::to_string).into_iter()).unwrap();
        let mut p = Playback::new(&o);
        assert_eq!(p.advance(0.), Time::at(0.));
        let halfway = p.advance(2.);
        assert_eq!(halfway, Time::at(0.5));
        p.running = false;
        assert_eq!(p.advance(11.), halfway);
        assert_eq!(p.fire, 2.);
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
    fn only_the_master_pause_stops_burning() {
        let o = Options::parse(["a", "--walk"].map(str::to_string).into_iter()).unwrap();
        let mut p = Playback::new(&o);
        p.light = false;
        p.breeze = false;
        p.advance(1.5);
        assert_eq!((p.wind, p.fire), (0., 1.5));
        p.running = false;
        p.advance(2.);
        assert_eq!(p.fire, 1.5);
        p.running = true;
        p.advance(0.25);
        assert_eq!((p.wind, p.fire), (0., 1.75));
    }

    #[test]
    fn experiment_pauses_motion_without_changing_explicit_endpoints() {
        let o = Options::parse(
            ["room", "--view", "--experiment", "--animate"]
                .into_iter()
                .map(str::to_owned),
        )
        .unwrap();
        let mut p = Playback::new(&o);
        assert!(!p.hinge && !p.light);
        p.snap_studio(K::KeyK);
        p.experiment.as_mut().unwrap().press(K::KeyM);
        p.snap_studio(K::KeyJ);
        let now = p.advance(0.25);
        assert_eq!((now.light, now.rigid), (1., 1.));
        let prop = p.experiment.as_ref().unwrap().prop();
        assert!(prop > 0.);
        p.running = false;
        p.snap_studio(K::KeyK);
        assert_eq!(p.advance(0.25).rigid, 0.);
        assert_eq!(p.experiment.as_ref().unwrap().prop(), prop);
    }

    #[test]
    fn studio_jumps_reverse_even_with_the_clock_and_power_off() {
        let o = Options::parse(["opening", "--tour"].into_iter().map(str::to_owned)).unwrap();
        let mut p = Playback::new(&o);
        p.running = false;
        p.blackout = true;
        let start = p.advance(0.);
        assert!(start.light > 0.5 && start.rigid > 0.5);
        p.snap_studio(K::KeyJ);
        assert_eq!(p.advance(1.), Time { light: 0., ..start });
        p.snap_studio(K::KeyK);
        assert_eq!(
            p.advance(1.),
            Time {
                light: 0.,
                rigid: 0.,
                ..start
            }
        );
        p.snap_studio(K::KeyJ);
        p.snap_studio(K::KeyK);
        let held = Time {
            light: 1.,
            rigid: 1.,
            ..start
        };
        assert_eq!(p.advance(1.), held);
        assert!(p.blackout && !p.running && p.follow && !p.light && !p.hinge);

        p.light = true;
        assert_eq!(p.advance(1.), held);
        p.running = true;
        assert_eq!(p.advance(0.), held);
        let resumed = p.advance(1.);
        assert_eq!(resumed.light, tour::panel(1. / tour::PERIOD));
        assert_eq!(resumed.rigid, 1.);
    }

    #[test]
    fn studio_jump_holds_only_the_selected_channel_and_saves_its_phase() {
        let o = Options::parse(["opening", "--tour"].into_iter().map(str::to_owned)).unwrap();
        let mut p = Playback::new(&o);
        let mut control = Playback::new(&o);
        let start = p.advance(9.);
        control.advance(9.);
        assert!(start.rigid < 0.5);
        p.snap_studio(K::KeyK);
        for _ in 0..2 {
            assert_eq!(
                p.advance(0.25),
                Time {
                    rigid: 1.,
                    ..control.advance(0.25)
                }
            );
            assert_eq!(p.phase[0], control.phase[0]);
            assert_eq!(p.phase[2], 0.75);
        }
        p.hinge = true;
        assert_eq!(
            p.advance(0.25).rigid,
            tour::hinge(0.75 + 0.25 / tour::PERIOD)
        );
    }

    #[test]
    fn studio_jumps_leave_regular_walk_playback_untouched() {
        let o = Options::parse(["opening", "--walk"].into_iter().map(str::to_owned)).unwrap();
        let mut p = Playback::new(&o);
        p.snap_studio(K::KeyJ);
        p.snap_studio(K::KeyK);
        assert_eq!(p.advance(1.), Playback::new(&o).advance(1.));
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
