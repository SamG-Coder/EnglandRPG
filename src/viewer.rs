use super::*;
use glam::Vec3;
use present::Chain;
use std::collections::HashSet;
use winit::{
    application::ApplicationHandler,
    dpi::PhysicalSize,
    event::{ElementState, MouseButton, MouseScrollDelta, WindowEvent},
    event_loop::{ActiveEventLoop, EventLoop},
    keyboard::{KeyCode as K, PhysicalKey},
    window::{Window, WindowId},
};

struct Live {
    renderer: Renderer,
    chain: Chain,
    window: Window,
    held: HashSet<K>,
    drag: bool,
    last: Option<(f64, f64)>,
    clock: Instant,
    frames: u32,
    dirty: bool,
}
fn look(r: &mut Renderer, dx: f32, dy: f32) {
    let v = r.camera.forward;
    let sensitivity = (r.camera.fov / 45.).clamp(0.12, 1.3);
    let yaw = v.x.atan2(v.y) + dx * sensitivity;
    let pitch = (v.z.clamp(-1., 1.).asin() + dy * sensitivity).clamp(-1.53, 1.53);
    r.camera.forward = Vec3::new(
        yaw.sin() * pitch.cos(),
        yaw.cos() * pitch.cos(),
        pitch.sin(),
    );
    r.samples = 0;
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
        let mut pose = scene.pose(o.time)?;
        if let Some(camera) = o.camera {
            pose.camera = camera;
        }
        renderer.set_pose(pose);
        Ok(Self {
            renderer,
            chain,
            window,
            held: HashSet::new(),
            drag: false,
            last: None,
            clock: Instant::now(),
            frames: 0,
            dirty: false,
        })
    }
    fn draw(&mut self, o: &Options) -> Result<bool> {
        let r = &mut self.renderer;
        if self.dirty {
            let size = self.window.inner_size();
            if size.width == 0 || size.height == 0 {
                return Ok(false);
            }
            self.chain = Chain::new(&r.g, size.width, size.height)?;
            r.resize(self.chain.extent.width, self.chain.extent.height)?;
            r.settings.bgra = self.chain.bgra;
            self.dirty = false;
        }
        let dt = self.clock.elapsed().as_secs_f32().min(0.05);
        self.clock = Instant::now();
        let axis =
            |a, b| self.held.contains(&a) as i32 as f32 - self.held.contains(&b) as i32 as f32;
        let turn = axis(K::ArrowRight, K::ArrowLeft);
        let tilt = axis(K::ArrowUp, K::ArrowDown);
        if turn != 0. || tilt != 0. {
            look(r, turn * dt, tilt * dt);
        }
        let fwd = r.camera.forward;
        let movement = fwd * axis(K::KeyW, K::KeyS)
            + fwd.cross(Vec3::Z).normalize() * axis(K::KeyD, K::KeyA)
            + Vec3::Z * axis(K::KeyE, K::KeyQ);
        if movement.length_squared() > 0. {
            r.camera.eye += movement.normalize()
                * dt
                * if self.held.contains(&K::ShiftLeft) {
                    0.14
                } else {
                    1.25
                };
            r.samples = 0;
        }
        if o.smoke > 0 && self.frames == 2 {
            look(r, 0.05, 0.);
        }
        if !self.chain.acquire()? {
            self.dirty = true;
            return Ok(false);
        }
        let times = r.render(1, true, Some(&mut self.chain))?;
        self.dirty = !self.chain.present()?;
        if self.frames.is_multiple_of(15) {
            self.window.set_title(&format!("EnglandRPG   |   {} × {}   |   1 spp, {} accumulated   |   {:.2} ms trace   |   filter {}   |   EV {:+.1}",
                self.chain.extent.width,self.chain.extent.height,r.samples,times[0],r.settings.filter,r.settings.exposure));
        }
        self.frames += 1;
        if o.smoke > 0 && self.frames == o.smoke {
            let c = r.capture()?;
            ensure!(c.rgb.iter().any(|v| v[0] > 0.), "empty viewer");
            println!(
                "Presented {} native frames, {} samples after reset, last GPU ms {:?}",
                self.frames, r.samples, times
            );
            return Ok(true);
        }
        Ok(false)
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
                Ok(mut live) if self.o.smoke > 0 => {
                    // Hidden windows may never receive WM_PAINT. Exercise the
                    // complete acquire/render/present path explicitly.
                    let frames = self.o.smoke;
                    let result = (|| -> Result<()> {
                        for _ in 0..frames.saturating_add(8) {
                            if live.draw(&self.o)? {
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
    fn window_event(&mut self, el: &ActiveEventLoop, _: WindowId, event: WindowEvent) {
        let Some(l) = self.live.as_mut() else { return };
        match event {
            WindowEvent::CloseRequested => el.exit(),
            WindowEvent::Resized(_) => l.dirty = true,
            WindowEvent::Focused(false) => {
                l.held.clear();
                l.drag = false;
                l.last = None;
            }
            WindowEvent::KeyboardInput { event, .. } => {
                let PhysicalKey::Code(k) = event.physical_key else {
                    return;
                };
                if event.state == ElementState::Released {
                    l.held.remove(&k);
                    return;
                }
                if !l.held.insert(k) {
                    return;
                }
                let r = &mut l.renderer;
                match k {
                    K::Escape => el.exit(),
                    K::KeyF => r.settings.filter = !r.settings.filter,
                    K::KeyR => {
                        r.camera = self.scene.camera;
                        r.samples = 0;
                    }
                    K::BracketLeft => r.settings.exposure = (r.settings.exposure - 0.5).max(-16.),
                    K::BracketRight => r.settings.exposure = (r.settings.exposure + 0.5).min(16.),
                    _ => {}
                }
            }
            WindowEvent::MouseWheel { delta, .. } => {
                let steps = match delta {
                    MouseScrollDelta::LineDelta(_, lines) => lines,
                    MouseScrollDelta::PixelDelta(p) => p.y as f32 / 80.,
                };
                let r = &mut l.renderer;
                r.camera.fov = (r.camera.fov * 0.88f32.powf(steps)).clamp(6., 110.);
                r.samples = 0;
            }
            WindowEvent::MouseInput {
                state,
                button: MouseButton::Left,
                ..
            } => {
                l.drag = state == ElementState::Pressed;
                l.last = None;
            }
            WindowEvent::CursorMoved { position, .. } if l.drag => {
                if let Some((x, y)) = l.last {
                    look(
                        &mut l.renderer,
                        (position.x - x) as f32 * 0.003,
                        (y - position.y) as f32 * 0.003,
                    );
                }
                l.last = Some((position.x, position.y));
            }
            WindowEvent::RedrawRequested => match l.draw(&self.o) {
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
        if let Some(l) = &self.live {
            let size = l.window.inner_size();
            if size.width > 0 && size.height > 0 {
                l.window.request_redraw();
            }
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
