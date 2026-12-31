use super::*;
use crate::nvidia::presentation::Marker;
use crate::scene::slim::Source;
use footing::Footing;
use glam::Vec3;
use motion::Time;
use present::Chain;
use winit::{
    application::ApplicationHandler,
    dpi::PhysicalSize,
    event::{DeviceEvent, DeviceId, ElementState, MouseButton, WindowEvent},
    event_loop::{ActiveEventLoop, EventLoop},
    keyboard::{KeyCode as K, PhysicalKey},
    window::{Fullscreen, Window, WindowId},
};
mod blood_review;
mod bout;
mod chase;
mod combat_review;
mod controller;
mod experiment;
mod flesh_review;
mod input;
// Not every system uses all of it yet.
mod grounds;
mod living;
mod locks;
mod lost;
mod menu_review;
mod neighbours;
mod pacing;
mod pacing_review;
mod pause;
pub(crate) mod place;
mod player;
mod player_review;
pub(crate) mod preferences;
pub(crate) mod priority;
mod review;
mod road;
/// Nobody sends for another place yet. The locks on the way will.
#[cfg_attr(not(test), allow(dead_code))]
mod stream;
mod swim;
mod understudy;
mod veil;
mod village_review;
mod wade;
mod work;

// Times the live loop. It is not a part of the game.
mod bench;

use crate::week::Week;
use experiment::Experiment;
pub(crate) use input::turn;
use input::{Act, Input, wheel_fov};
use pacing::Pacing;
pub(super) use review::PAUSE_FRAMES;
use road::{Card, Given, Journey};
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
    /// Whether the mills grind, how fast their wheels go by now, and for how
    /// many seconds they have gone.
    grinds: bool,
    runs: f32,
    wheel: f64,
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
            grinds: true,
            runs: 1.,
            wheel: time.wheel,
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
    /// The wind clock after one more step.
    fn wind_after(&self, dt: f32) -> f64 {
        (self.wind + f64::from(dt)) % 86400.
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
                self.wind = self.wind_after(dt);
                // The gate comes down, and the wheel runs on for some turns.
                let goal = f32::from(u8::from(self.grinds));
                self.runs += (goal - self.runs).clamp(-dt / 20., dt / 8.);
                self.wheel += f64::from(dt * self.runs);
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
            wheel: self.wheel,
        }
    }
}

fn live_step(seconds: f32) -> f32 {
    // Bound pauses and OS stalls without slowing the scene, controls and
    // lighting together on displays taking 50–125 ms per frame.
    seconds.min(0.125)
}

struct Live {
    audio: Option<crate::sound::Output>,
    /// The place that he can come to next. It goes before the card.
    locks: locks::Locks,
    /// From this the people of this place can come to live there once more.
    base: Option<grounds::Base>,
    /// The bodies of those whom a review looks at closely.
    figures: Option<living::review::Figures>,
    // Retire the swapchain and any generated presents before releasing guides.
    chain: Chain,
    renderer: Renderer,
    rig: motion::Rig,
    pause: pause::Pause,
    window: Window,
    input: Input,
    pad: pad::Pad,
    /// Where the stick of the pad has drawn the sword to, in counts.
    drawn: glam::Vec2,
    footing: Option<Footing>,
    player: Option<player::Player>,
    bout: Option<Box<bout::Bout>>,
    visits: visits::Visits,
    errand: Option<bread::Errand>,
    gate: Option<gate::Gate>,
    /// The week in which he earns his sword.
    work: Option<work::Work>,
    neighbours: Option<neighbours::Neighbours>,
    veil: veil::Veil,
    /// The village that lives by the clock, instead of the week.
    living: Option<Box<living::Living>>,
    /// Whoever walks about alone may go into the water here.
    wader: Option<Box<wade::Wader>>,
    grounded: bool,
    clock: Instant,
    pacing: Pacing,
    frames: u32,
    timing: Vec<[f64; 14]>,
    dirty: bool,
    help: bool,
    /// The compass, and what is on it.
    points: crate::legend::compass::Compass,
    cue: (&'static str, f32),
    playback: Playback,
    home: scene::Camera,
    /// Images a second in a replay without a clock on the wall.
    replay_hz: f32,
    /// Whose sword hand a replay looks at, and from where.
    close: Option<(usize, Vec3)>,
}
fn look(r: &mut Renderer, dx: f32, dy: f32) {
    let before = r.camera;
    turn(&mut r.camera, dx, dy);
    if before != r.camera {
        r.samples = 0;
    }
}
/// Where the village is kept that he plays, or that a review only reads.
pub(crate) fn saved_in(o: &Options) -> Option<std::path::PathBuf> {
    // A review neither reads nor writes what somebody has played.
    let played = o.smoke == 0 && o.review_live.is_none();
    let folder = played.then(|| preferences::folder().ok()).flatten();
    o.state
        .clone()
        .or(folder.map(|dir| dir.join("parish.json")))
}

impl Live {
    /// The window and the card for the first scene.
    fn prepare(
        el: &ActiveEventLoop,
        o: &Options,
        scene: &Scene,
        given: &mut Given,
    ) -> Result<Card> {
        let interactive = o.smoke == 0;
        let reviewing = o.review_live.is_some();
        let mut pause = pause::Pause::new(o, scene.site.is_some());
        let video = pause.active;
        let initial = if interactive && !reviewing && !video.fullscreen {
            pause::window_size(video, el.primary_monitor().as_ref())
        } else {
            PhysicalSize::new(video.width, video.height)
        };
        // No blank window eating clicks while the geometry and DLSS load.
        // Show it from resumed once the live event handler owns the scene.
        let mut look = Window::default_attributes()
            .with_title("EnglandRPG")
            .with_inner_size(initial);
        if interactive && !reviewing && o.restore_display {
            look = place::open(look, el);
        }
        if given.window.is_none() {
            given.window = Some(
                el.create_window(
                    look.with_visible(false)
                        .with_fullscreen(video.fullscreen.then_some(Fullscreen::Borderless(None)))
                        .with_active(interactive && !reviewing),
                )?,
            );
        }
        let window = given.window.as_ref().context("a window")?;
        crate::load_mark("window");
        let g = Gpu::new(Some(window), o.validate, &o.adapter)?;
        crate::load_mark("Vulkan device");
        pause.start_presentation(Chain::capabilities(&g), o)?;
        let video = pause.active;
        let size = window.inner_size();
        let chain = Chain::new(
            &g,
            size.width,
            size.height,
            interactive,
            video.nvidia.presentation,
        )?;
        Ok(Card {
            chain,
            g,
            pause,
            settings: o.settings,
            kept: None,
        })
    }

    /// What is given stays there until all of it works, so that he can go on
    /// somewhere else if this scene cannot be shown.
    /// The plan belongs to the scene, if somebody has made one already.
    fn create(
        el: &ActiveEventLoop,
        o: &Options,
        source: Scene,
        plan: Option<Box<grounds::Plan>>,
        given: &mut Given,
    ) -> Result<Self> {
        let scene = &source;
        let interactive = o.smoke == 0;
        let pacing = Pacing::new(o);
        let first = given.card.is_none();
        if first {
            given.card = Some(Self::prepare(el, o, scene, given)?);
        }
        let window = given.window.as_ref().context("a window")?;
        let Card {
            chain,
            g,
            pause,
            settings,
            kept,
        } = given.card.as_mut().context("a card")?;
        let video = pause.active;
        chain.set_output([video.width, video.height])?;
        let [width, height] = chain.output();
        let mut settings = *settings;
        settings.dlss = video.upscaler.mode(video.nvidia.reconstruction);
        let (footing, planned) = match plan {
            Some(it) => (Some(it.footing), Some((it.home, it.duel, it.visits))),
            None => (Footing::new(scene), None),
        };
        let mut footing = footing;
        crate::load_mark("collision");
        ensure!(
            scene.site.is_none() || footing.is_some(),
            "outdoor start obstructed or outside the walkable terrain"
        );
        let alone = !o.third_person && o.cast.is_none();
        let wader = (footing.as_mut())
            .filter(|_| alone)
            .and_then(|floor| wade::Wader::new(scene, floor));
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
        let player = if o.third_person {
            ensure!(
                scene.site.is_some() || scene.level_deck().is_some(),
                "third person requires a prepared Village or movement room"
            );
            let floor = footing
                .as_mut()
                .context("player requires a walkable scene")?;
            let (player, control) = match &planned {
                Some((home, ..)) => {
                    let walk = scene.actors[0].walk.clone();
                    (player::Player::standing(walk, *home), *home)
                }
                None => player::Player::prepare(scene, floor)?,
            };
            pose.camera = control;
            Some(player)
        } else {
            None
        };
        let (planned, visits) = planned.map(|(_, duel, visits)| (duel, visits)).unzip();
        let mut input = Input::new(window.has_focus());
        let bout = if let Some(opponent) = &o.opponent {
            // Of those who only live there some can fight.
            let files = [o.resident.as_ref(), Some(opponent)].into_iter().flatten();
            let files = files.chain(&o.neighbours).zip(&scene.actors);
            let files: Vec<_> = files
                .map(|(file, man)| man.fights.then_some(file.as_path()))
                .collect();
            let duel = match planned {
                Some(duel) => duel,
                None => Box::new(crate::combat::Duel::new(
                    scene,
                    &files,
                    footing.as_ref().unwrap(),
                    pose.camera.eye,
                    pose.camera.forward,
                    o.combat,
                )?),
            };
            input.keep_journal();
            let mut bout = Box::new(bout::Bout::new(duel, pose.camera));
            if !interactive || o.bench.is_some() || o.review_live.is_some() {
                // A replay shows the fight from its first image.
                bout.duel.begin(true);
            }
            Some(bout)
        } else {
            None
        };
        let figures = living::review::Figures::wanted(scene);
        // Nothing below asks for the shapes of the people any more.
        let mut source = source;
        let whole = Source::Goes(&mut source);
        let mut renderer = Renderer::with(kept.take(), g, whole, [width, height], settings)?;
        renderer.settings.bgra = chain.bgra;
        println!("Display  {width} × {height}  {}", renderer.mode().label());
        let scene = &source;
        let alone = o.neighbours.is_empty() || o.cast.is_some();
        let neighbours = match footing.as_mut().filter(|_| !alone) {
            Some(floor) => {
                let residents = 1 + usize::from(o.opponent.is_some());
                let theirs = scene.actors.iter().skip(residents).map(|a| a.walk.clone());
                let people: Vec<_> = theirs.zip(work::PLACES.map(|days| days[0])).collect();
                ensure!(
                    people.len() == o.neighbours.len(),
                    "a neighbour has to be fitted with --walk"
                );
                let player = scene.actors[0].walk.clone();
                Some(neighbours::Neighbours::new(player, people, floor)?)
            }
            None => None,
        };
        let work = if o.work {
            ensure!(
                scene.site.as_ref().is_some_and(|site| site.gate.is_some())
                    && bread::Errand::new(scene).is_some(),
                "--work needs the Village with its trough and its yard gate"
            );
            pose.camera = work::Work::home(footing.as_ref().unwrap());
            Some(work::Work::new())
        } else {
            None
        };
        let mut bout = bout;
        let mut bare = None;
        let living = match (&o.cast, &mut footing, &mut bout) {
            (Some(cast), Some(floor), Some(bout)) => {
                let whole = |site: &crate::site::Site| {
                    site.gate.is_some() || site.place != crate::parish::Place::Wharram
                };
                ensure!(
                    scene.site.as_ref().is_some_and(whole),
                    "--live needs the Village or another place of the game"
                );
                let (names, doubles) = cast.names();
                let played = interactive && !pacing.reviewing();
                let file = saved_in(o);
                if let Some(file) = file.as_deref().filter(|_| played) {
                    let free = crate::parish::hold(file)?;
                    ensure!(free, "{} is being played in another window", file.display());
                }
                let items = scene.worn_by(0);
                let mut living = match given.parish.take() {
                    Some(parish) => living::Living::comes(parish, names, &items, file)?,
                    None => living::Living::new(names, &items, file)?,
                };
                living.look_alike(doubles);
                if !played {
                    living.keep_file();
                }
                if o.bench.is_none() && !pacing.reviewing() {
                    living.may_reach(o.reaches());
                }
                if let Some(hour) = o.hour {
                    living.go_on_to(hour);
                }
                let herd: Vec<_> = cast.beasts.iter().map(|it| it.who.clone()).collect();
                bare = Some(floor.clone());
                living.settle(scene, &herd, floor)?;
                // Speed is measured on the walk of the other reviews.
                if o.bench.is_none() {
                    pose.camera = living.stands(floor);
                }
                bout.duel.agree(Some(living.truce(floor)));
                bout.restart(pose.camera, floor)?;
                Some(Box::new(living))
            }
            _ => None,
        };
        let home = match (&living, &footing) {
            (Some(living), Some(floor)) if o.bench.is_none() => living.home(floor),
            _ => pose.camera,
        };
        renderer.set_pose(pose);
        let audio = if scene.site.is_none() || o.mute || (pacing.reviewing() && o.bench.is_none()) {
            None
        } else if o.smoke_menu.is_some()
            || o.bench.is_some()
            || (o.smoke_village.is_some() && player.is_some())
        {
            renderer.listen()?;
            Some(crate::sound::Output::monitor())
        } else if interactive {
            let place = crate::sound::Place::beside(&o.path);
            match place
                .and_then(crate::sound::Output::open)
                .and_then(|output| {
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
        if o.passes {
            renderer.q.enable_probes()?;
        }
        let card = given.card.take().context("a card")?;
        let visits = visits.unwrap_or_else(|| visits::Visits::new(scene, footing.as_ref()));
        let rig = source.slims();
        Ok(Self {
            audio,
            locks: Default::default(),
            renderer,
            chain: card.chain,
            pause: card.pause,
            input,
            pad: pad::Pad::new(),
            drawn: glam::Vec2::ZERO,
            window: given.window.take().context("a window")?,
            grounded: (o.grounded
                || o.walk
                || o.third_person
                || (source.site.is_some() && o.camera.is_none()))
                && footing.is_some(),
            visits,
            player,
            bout,
            errand: bread::Errand::new(&source),
            work,
            neighbours,
            veil: veil::Veil::default(),
            living,
            wader: wader.map(Box::new),
            gate: source.site.as_ref().and_then(|site| site.gate.clone()),
            footing,
            clock: Instant::now(),
            pacing,
            frames: 0,
            timing: Vec::new(),
            // The window can have changed while he was on the road.
            dirty: !first,
            help: false,
            points: Default::default(),
            cue: if first && source.site.is_some() && o.smoke == 0 && o.check_generation.is_none() {
                (
                    "Click to look       WASD   Walk       Shift   Run       Esc   Menu",
                    5.,
                )
            } else {
                ("", 0.)
            },
            playback,
            home,
            replay_hz: 60.,
            figures,
            close: None,
            rig,
            base: bare.map(|floor| grounds::Base {
                scene: source,
                floor,
            }),
        })
    }
    fn pointer_look(&mut self, dx: f32, dy: f32) {
        self.playback.follow = false;
        // Apply each event immediately, retaining the angles for travel.
        self.input.begin_pointer_turn(self.renderer.camera, dx);
        look(&mut self.renderer, dx, dy);
        if self.player.is_some() && self.grounded {
            chase::limit_pitch(&mut self.renderer.camera);
        }
    }
    /// `motion` in counts with y up, `look` in radians.
    fn point(&mut self, motion: glam::Vec2, look: glam::Vec2) {
        self.input.note(Act::Point { motion, turn: look });
        // On his feet the player aims through the encounter's own clock.
        let steered = self
            .bout
            .as_ref()
            .is_some_and(|bout| self.grounded || bout.aiming());
        if steered {
            self.playback.follow = false;
        } else {
            self.pointer_look(look.x, look.y);
        }
    }
    fn mouse_look(&mut self, enable: bool) {
        if !enable {
            self.input.note(Act::Lower);
        }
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
        if self.living.as_ref().is_some_and(|it| it.answers(k)) {
            self.press_living(k);
            return;
        }
        if k == K::F1 && self.renderer.outdoor() {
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
        if self.press_living(k) {
            return;
        }
        if let Some(work) = &mut self.work {
            // He goes where he has to on his own feet.
            let elsewhere = self.visits.at(k).is_some() || matches!(k, K::KeyC | K::KeyP | K::F8);
            if elsewhere || k == K::KeyX && self.grounded && work.week.press(work.seen) {
                self.input.clear_pending();
                return;
            }
            if k == K::KeyR {
                work.week.again();
                return;
            }
        }
        let r = &mut self.renderer;
        let p = &mut self.playback;
        let free = self.bout.as_ref().is_none_or(|bout| bout.duel.bare());
        let works = self.work.as_ref().is_none_or(|work| work.week.works());
        if let (Some(gate), Some(floor)) = (&mut self.gate, &mut self.footing) {
            let loaded = self.errand.as_ref().is_some_and(bread::Errand::busy);
            let men = (self.bout.as_ref()).map_or(vec![], |bout| bout.duel.men());
            if k == K::KeyR {
                gate.reset(floor);
            }
            if k == K::KeyX
                && self.grounded
                && let Some(msg) = gate.interact(r.camera, floor, loaded, &men)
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
                    self.help = false;
                    self.cue.1 = 0.;
                    self.visit(c);
                }
                return;
            }
        }
        if let Some(job) = &mut self.errand {
            if k == K::KeyX && self.grounded {
                if let Some(floor) = &self.footing
                    && free
                    && works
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
            self.visit(camera);
            return;
        }
        if self.bout.is_some() && self.grounded && k == K::KeyQ {
            self.input.note(Act::Lock);
            return;
        }
        if self.bout.is_some() && k == K::KeyP {
            self.cue = ("No guided walk during an encounter", 2.4);
            return;
        }
        if self.bout.is_some() && k == K::KeyR {
            self.visit(self.home);
            return;
        }
        if matches!(k, K::KeyF | K::KeyV | K::KeyT) {
            // Do not let a diagnostic signal bleed into a different view.
            r.cut();
        }
        let outdoor = r.outdoor();
        let s = &mut r.settings;
        match k {
            K::KeyC if self.footing.is_some() => {
                // The control switch alone cannot invalidate a stationary
                // image. A real landing is detected by the next draw.
                self.grounded = !self.grounded;
                p.follow = false;
            }
            K::KeyH => s.curve = s.curve.next(outdoor),
            K::F11 => {
                self.chain.suspend();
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
            K::KeyJ | K::KeyK if !outdoor => p.snap_studio(k),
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
                player::cut(r, &mut self.player, self.home);
                self.grounded =
                    (o.grounded || o.walk || o.third_person || (r.outdoor() && o.camera.is_none()))
                        && self.footing.is_some();
                *p = Playback::new(o);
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
            if let Some(mut levels) = self.pause.audio_levels().filter(|_| self.input.focused) {
                // The night is quiet too, though not silent.
                let dark = self.work.as_ref().map_or(0., |work| work.week.dark());
                let dark = self.living.as_ref().map_or(dark, |living| living.quiet());
                levels.master = (f32::from(levels.master) * (1. - 0.86 * dark)).round() as u8;
                audio.update(self.renderer.sound_field()?, levels);
            } else {
                audio.suspend();
            }
        }
        self.dirty |= !self.chain.present()?;
        let caps = self.chain.available();
        let now = Instant::now();
        let wants = self.pause.active.nvidia.presentation;
        let g = &self.renderer.g;
        let room = || g.room().is_none_or(|bytes| bytes >= lost::ROOM);
        let changed = if wants.resolve(caps, true).is_err() {
            self.pause.loses_presentation(caps, now)?;
            true
        } else {
            self.pause.tries_presentation(now, room) && {
                self.chain.recovers();
                (self.pause).resolve_presentation(self.chain.available(), false)?;
                true
            }
        };
        if changed {
            self.chain
                .configure(self.pause.active.nvidia.presentation)?;
            self.dirty = true;
        }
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
        if self.input.focused && !self.pacing.reviewing() && o.smoke == 0 && self.controller(o)? {
            return Ok(true);
        }
        self.apply_changes()?;
        self.arrange_week()?;
        self.go_where_led();
        self.keep_in_time();
        self.show_him(o);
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
        let [width, height] = self.chain.output();
        let acquire = Instant::now();
        self.chain.sleep();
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
        self.chain.mark(Marker::SimulationStart);
        let simulation = Instant::now();
        let interval = simulation - self.clock;
        self.clock = simulation;
        let dt = if panel.is_some() {
            0.
        } else if o.smoke > 0 {
            1. / self.replay_hz
        } else {
            self.pacing.elapsed(interval)
        };
        // Pacing has seen the real interval, as in play, but the scene steps
        // by a fixed one.
        let dt = if o.bench.is_some() { 1. / 60. } else { dt };
        if panel.is_none() && self.input.focused {
            self.stick_look(dt);
        }
        let r = &mut self.renderer;
        // Between two days the picture is dark and the world stands still.
        let whole = dt;
        // Eyes get used to the light behind a page too.
        let looks = match panel {
            None => dt,
            Some(_) if o.smoke > 0 => 1. / self.replay_hz,
            Some(_) => live_step(interval.as_secs_f32()),
        };
        let dt = match (&mut self.work, &self.bout, &self.gate, &self.errand) {
            (Some(work), Some(bout), Some(gate), Some(job)) => {
                let eye = self.grounded.then_some(r.camera.eye);
                let near = |eye| self.neighbours.as_ref().and_then(|n| n.nearest(eye));
                work.seen.neighbour = eye.and_then(near);
                work.pass(dt, eye, bout, gate, job)
            }
            _ => dt,
        };
        let mut asleep = self.work.as_ref().is_some_and(|work| work.week.still());
        let dt = self.living.as_mut().map_or(dt, |living| living.pass(dt));
        if let Some(living) = &mut self.living {
            asleep = living.still();
            if living.jumped() {
                r.cut();
                living.keep();
            }
        }
        if self.player.is_some() && o.check_generation.is_some() {
            player_review::steer(&mut self.input, self.frames);
        }
        // Hand over the last drawn camera before the route can take another
        // step. This also covers input held while a route was reset.
        let mut keys = self.input.camera_keys(dt);
        if self.errand.as_ref().is_some_and(bread::Errand::busy) {
            keys.carrying();
        }
        if keys.takes_over() {
            self.playback.follow = false;
        }
        let living = self.living.as_ref();
        self.playback.grinds = living.is_none_or(|living| living.parish.now.grinds());
        let time = self.playback.advance(dt);
        let extraction = Instant::now();
        crate::clock::lap("take a frame");
        let prop = self
            .playback
            .experiment
            .as_ref()
            .map_or(0., Experiment::prop);
        let mut control = if self.playback.follow {
            // Manual control freezes the route clock. Returning from the
            // same viewpoint is a normal step, even if P resumed playback.
            let returning = self.playback.last_guide != Some(r.camera);
            let mut guide = self.rig.camera_at(time.camera)?;
            self.playback.guide(&mut guide, self.footing.as_ref());
            if returning && guide != r.camera {
                r.cut();
            }
            guide
        } else {
            r.camera
        };
        let input = Instant::now();
        let before_arrows = control;
        if keys.yaw != 0. || keys.tilt != 0. {
            turn(&mut control, keys.yaw * dt, keys.tilt * dt);
        }
        if self.grounded && self.player.is_some() {
            keys.axes.z = 0.;
            chase::limit_pitch(&mut control);
        }
        let swinging = self.gate.as_ref().is_some_and(gate::Gate::busy);
        if !swinging && keys.axes.z != 0. {
            self.grounded = false;
        }
        let aspect = width as f32 / height as f32;
        let mut landing = None;
        let mut frames = None;
        if let (Some(bout), Some(player), Some(floor)) =
            (&mut self.bout, &mut self.player, &mut self.footing)
        {
            let replay = o.smoke > 0 || o.bench.is_some();
            if asleep {
                bout.listen_in_the_dark(&mut self.input);
            } else {
                bout.listen(&mut self.input, simulation, dt, replay);
            }
            let lead = if self.playback.follow {
                bout::Lead::Route
            } else if self.grounded {
                bout::Lead::Player
            } else {
                control.eye += keys.flight(before_arrows, dt);
                bout::Lead::Nobody
            };
            let eye = r.camera.eye;
            bout.limits(self.locks.limit());
            let rides = (self.living.as_mut()).filter(|_| lead == bout::Lead::Player);
            let carried = rides.and_then(|l| l.rides(dt, bout.reins(), eye, floor));
            player.rides(self.living.as_ref().map_or(0., |l| l.up()));
            let world = bout::World {
                player: &mut *player,
                floor,
                gate: self.gate.as_mut(),
                errand: self.errand.as_mut(),
                kept: self.living.as_ref().is_some_and(|l| l.keeps_him()),
                laden: self.living.as_ref().is_some_and(|l| l.is_laden()),
                way: self.living.as_ref().and_then(|l| l.way()),
                tether: self.living.as_ref().and_then(|l| l.tether()),
                carried,
            };
            let view = if lead == bout::Lead::Player {
                r.camera
            } else {
                control
            };
            let shown = bout.advance(dt, view, lead, world);
            if shown.cut {
                r.cut();
            }
            control = shown.control;
            landing = shown.landing;
            frames = Some(shown.frames);
            if self.grounded {
                player.frame_pair(bout.duel.framing(control.eye, control.forward), dt);
                if let Some(shock) = bout.shock() {
                    // One that meets him throws him more than one that he gives.
                    let force = shock.force * if shock.got { 1.5 } else { 0.8 };
                    player.throw(shock.way, control.forward, force);
                    if pad::hints() {
                        // Flesh is dull, and steel rings in the hand.
                        let [low, high] = if shock.steel { [0.3, 0.9] } else { [0.8, 0.4] };
                        let force = force.min(1.);
                        pad::shake(low * force, high * force, 0.09 + 0.12 * force);
                    }
                }
            }
        } else if swinging {
            if let (Some(gate), Some(floor)) = (&mut self.gate, &mut self.footing) {
                gate.advance(floor, &mut control, dt);
            }
        } else if !self.playback.follow {
            let old_eye = control.eye;
            let (eye, landed) = match (&self.footing, &mut self.player) {
                (Some(floor), Some(player)) if self.grounded => {
                    player.walk(&keys, floor, control, dt)
                }
                (Some(floor), None) if self.grounded && self.wader.is_some() => {
                    let wader = self.wader.as_mut().expect("it was there");
                    wader.goes(&mut keys, floor, control, dt)
                }
                (Some(floor), _) if self.grounded => keys.walk(floor, control, dt),
                _ => (old_eye + keys.flight(before_arrows, dt), false),
            };
            control.eye = eye;
            if let (Some(job), Some(floor)) = (&mut self.errand, &self.footing) {
                job.advance(floor, old_eye, &mut control, dt);
            }
            if landed {
                r.cut();
            }
        }
        let mut camera = control;
        let mut timing = crate::sound::Timing::Distance;
        if let (Some(player), Some(floor)) = (&mut self.player, &self.footing) {
            if swinging || self.playback.follow {
                player.stop();
            }
            if self.grounded {
                let mut seen = control;
                seen.eye += self.living.as_ref().map_or(Vec3::ZERO, |l| l.aside());
                camera = player.follow(seen, floor, dt, aspect);
            }
            if frames.is_none() {
                let job = self.errand.as_ref().filter(|_| self.grounded);
                player.front(job.and_then(bread::Errand::front));
                let mut motion = player.stride(self.grounded.then_some(control.eye), floor, dt);
                player.carry(&mut motion.frame, job.and_then(|job| job.hold(control.eye)));
                landing = motion.landing;
                frames = Some(vec![motion.frame]);
            }
            timing = crate::sound::Timing::Contact(landing);
        }
        if let (Some(wader), Some(floor)) = (&mut self.wader, &self.footing) {
            if self.grounded && !self.playback.follow {
                let (lens, word) = wader.stirs(floor, control, dt);
                camera = lens;
                self.cue = word.map_or(self.cue, |word| (word, 5.));
            } else {
                wader.anew();
            }
        }
        // Only this lens goes along behind him, and only it can be covered.
        let follows = (self.grounded && self.player.is_some()).then_some(camera);
        if let (Some(close), Some(bout)) = (self.close, &self.bout) {
            camera = bout.close(close).unwrap_or(camera);
        }
        if let (Some(others), Some(frames), Some(floor)) =
            (&mut self.neighbours, &mut frames, &self.footing)
        {
            let theirs = others.advance(&frames[0], &camera, floor, dt);
            frames.extend(theirs);
        }
        if let (Some(living), Some(frames), Some(floor)) =
            (&mut self.living, &mut frames, &mut self.footing)
        {
            let around = living::Around {
                floor,
                bout: self.bout.as_deref_mut(),
                errand: self.errand.as_mut(),
                gate: self.gate.as_mut(),
                view: control,
                lens: camera,
                weather: self.playback.conditions(),
            };
            living.sees(r.seen()?, looks);
            camera = living.advance(dt, around, frames)?;
            if living.cuts() {
                r.cut();
            }
            self.cue = living.cue().unwrap_or(self.cue);
        }
        let fights =
            (self.bout.as_ref()).is_some_and(|bout| bout.duel.on_guard() || bout.duel.down());
        let kept = (self.living.as_ref()).is_some_and(|living| living.keeps_him());
        let unseen = (frames.as_deref())
            .filter(|_| follows == Some(camera))
            .map(|frames| (self.veil).looks_past(camera.eye, frames, !fights && !kept));
        let mut pose = self
            .rig
            .compose(time, prop, self.playback.fire as f32, camera, frames)?;
        pose.unseen = unseen.unwrap_or_default();
        crate::clock::lap("gait and fight");
        pose.weather = self.playback.conditions();
        if self.rig.has_fires {
            pose.fire = self.playback.fire as f32;
        }
        if self.playback.blackout {
            pose.gain = 0.;
        }
        if let Some(bout) = &self.bout {
            bout.apply(&mut pose);
        }
        if let Some(job) = &self.errand {
            let load = self.bout.as_ref().and_then(|b| b.load());
            job.show(&mut pose, load.unwrap_or(job.load()));
        }
        if let Some(gate) = &self.gate {
            let shut = self.bout.as_ref().and_then(|b| b.shut());
            gate.show(&mut pose, shut.unwrap_or(gate.shut()));
        }
        if let Some(living) = &mut self.living {
            living.show(&mut pose);
        }
        if let Some(wader) = &mut self.wader {
            wader.show(&mut pose);
        }
        if let Some(audio) = &mut self.audio {
            audio.motion = crate::sound::Travel {
                eye: control.eye,
                ahead: control.forward,
                seconds: dt,
                grounded: self.grounded
                    && !swinging
                    && panel.is_none()
                    && !self.living.as_ref().is_some_and(|living| living.wades())
                    && !self.wader.as_ref().is_some_and(|wader| wader.wades()),
                loaded: keys.loaded,
                timing,
            };
            if let Some(living) = &mut self.living {
                audio.hour = living.parish.now.hour() as f32;
                let fights = (self.bout.as_ref()).is_some_and(|bout| bout.duel.on_guard());
                audio.mood = living.mood(fights);
                audio.flame = living.heard(control);
                audio.speaker = living.says();
                let (swish, blow) = living.strikes(control);
                (audio.swish, audio.blow) = (swish, blow.or(audio.blow));
            }
            if let Some(wader) = &mut self.wader {
                audio.blow = wader.heard(control).or(audio.blow);
            }
        }
        if let Some(experiment) = &self.playback.experiment {
            experiment.apply(&mut pose)?;
        }
        r.set_pose(pose);
        let clear = self.grounded && panel.is_none() && self.close.is_none();
        r.mark = (self.bout.as_ref())
            .filter(|_| clear)
            .filter(|_| self.living.as_ref().is_none_or(|it| it.lens.is_none()))
            .and_then(|bout| bout.mark());
        let week = self.work.as_ref().map(|work| &work.week);
        let living = self.living.as_deref();
        let playing = o.smoke == 0 && !self.pacing.reviewing() && o.check_generation.is_none();
        r.dot = living
            .filter(|_| clear && playing && !fights)
            .filter(|_| !self.playback.blackout && r.settings.debug_view == 0)
            .and_then(|it| it.dot(control.eye, r.dot, whole));
        // It goes in a fight, in a talk and while somebody is asleep.
        let points = living
            .filter(|it| clear && !fights && (playing || it.shows_points))
            .filter(|_| !self.playback.blackout && r.settings.debug_view == 0)
            .filter(|it| it.lens.is_none() && !it.speaks() && it.dark() == 0. && !it.is_dead());
        let step = whole / 0.3;
        self.points.share = match points {
            Some(it) => {
                self.points.signs = it.signs(control.eye);
                (self.points.share + step).min(1.)
            }
            None => (self.points.share - step).max(0.),
        };
        self.points.heading = control.heading();
        r.points(Some(&self.points))?;
        r.fades(whole);
        r.darken(living.map_or(week.map_or(0., Week::dark), living::Living::dark));
        if let Some(panel) = panel {
            r.menu(panel)?;
        } else if r.outdoor() || self.bout.is_some() {
            use crate::legend::Text;
            let free = self.bout.as_ref().is_none_or(|bout| bout.duel.bare());
            let mut hint = self
                .errand
                .as_ref()
                .filter(|_| self.grounded && week.is_none_or(Week::works))
                .map_or("", |job| match job.hint(control) {
                    lift if !free && lift.starts_with('X') => "You need both hands for the trough",
                    hint => hint,
                });
            if self.grounded
                && let Some(gate) = &self.gate
            {
                let loaded = self.errand.as_ref().is_some_and(bread::Errand::busy);
                let prompt = gate.hint(control, loaded);
                if !prompt.is_empty() {
                    hint = prompt;
                }
            }
            // The key does this first (press_living).
            let offer = living.filter(|_| self.grounded).map_or("", |l| l.hint());
            if !offer.is_empty() {
                hint = offer;
            }
            // At peace his work comes first. When they call on him to give up he
            // can do so in a fight as well.
            if let Some(bout) = &self.bout
                && (hint.is_empty() || bout.duel.on_guard() || bout.duel.down())
            {
                let own = bout.duel.hint();
                if !(own.is_empty() && living.is_some_and(living::Living::is_called)) {
                    hint = own;
                }
            }
            let duel = self.bout.as_ref().map(|bout| &bout.duel);
            let drowned = living.is_some_and(living::Living::has_drowned);
            let fallen = drowned || duel.is_some_and(|duel| duel.down());
            if let Some(living) = living.filter(|_| fallen) {
                // Most of the time he gets up by himself.
                let stays = duel.is_some_and(|duel| duel.helpless());
                hint = if stays || living.is_dead() {
                    living.fallen()
                } else {
                    ""
                };
            }
            if let Some(work) = &self.work
                && !fallen
                && (hint.is_empty() || work.seen.spoken_to())
            {
                let word = work.week.hint(work.seen);
                hint = if word.is_empty() { hint } else { word };
            }
            // A new line waits until the one in the last picture is gone.
            let waits = r.is_fading();
            let (text, alpha) = if r.settings.debug_view != 0 || waits {
                (Text::Hidden, 0.)
            } else if let Some((line, alpha)) =
                (week.and_then(Week::line)).or(living.and_then(living::Living::line))
            {
                (Text::Line(line), alpha)
            } else if let Some((page, chosen)) = living.and_then(living::Living::spoken) {
                (Text::Speech(page, chosen), 1.)
            } else if living.is_some_and(living::Living::speaks) {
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
            if !waits {
                self.cue.1 = (self.cue.1 - whole).max(0.);
            }
        } else {
            r.notice(crate::legend::Text::Hidden, 0.)?;
        }
        let record = Instant::now();
        self.chain.mark(Marker::SimulationEnd);
        self.chain.mark(Marker::RenderStart);
        r.frame_ms = (whole * 1000.).clamp(1., 250.);
        let times = r.render(1, true, Some(&mut self.chain))?;
        self.pause.queued();
        // Keep the rendered camera in history and the unmodified one for input.
        r.camera = control;
        let present = Instant::now();
        if o.smoke == 0 {
            ensure!(r.q.pending(), "live frame did not queue");
            self.pacing.queued(acquire, simulation, present, interval);
            self.locks.goes_on(&self.renderer)?;
            // Generated pictures follow a frame at once and come first.
            if !self.pause.active.nvidia.presentation.generated() {
                self.head_start(dt)?;
            }
        } else {
            self.pacing.gpu_ms = Some(times.iter().sum::<f64>() + r.update_ms + r.reconstruct_ms);
            self.present_frame()?;
            self.locks.goes_on(&self.renderer)?;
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
        if self.frames == o.smoke {
            self.finish_smoke(o, &times)?;
            return Ok(true);
        }
        Ok(false)
    }
}

pub(crate) struct App {
    live: Option<Live>,
    o: Options,
    scene: Option<Scene>,
    pub err: Option<anyhow::Error>,
    given: Given,
    /// He is on the road from one place to another.
    journey: Option<Journey>,
}
impl ApplicationHandler for App {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        if let Some(scene) = self.scene.take() {
            match Live::create(el, &self.o, scene, None, &mut self.given) {
                Ok(live) if self.o.smoke_village.is_some() && live.living.is_some() => {
                    self.err = live.check_living(el, &mut self.o).err();
                    el.exit();
                }
                Ok(mut live) if self.o.smoke > 0 => {
                    self.err = live.run_smoke(&self.o).err();
                    el.exit();
                }
                Ok(live) => {
                    let live = self.live.insert(live);
                    if !live.pacing.reviewing() {
                        live.window.set_visible(true);
                        // The presentation check is explicitly interactive.
                        // Request focus once, never again if the user tabs out.
                        if self.o.check_generation.is_some() && !live.window.has_focus() {
                            live.window.focus_window();
                        }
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
            && l.input.focused
        {
            pad::mouse(delta);
            if let Some((dx, dy)) = l.input.raw_motion(delta) {
                l.look_counts(glam::Vec2::new(dx, dy));
            }
        }
    }
    fn window_event(&mut self, el: &ActiveEventLoop, _: WindowId, event: WindowEvent) {
        if self.journey.is_some() && event == WindowEvent::CloseRequested {
            el.exit();
        }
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
                l.pad.reset();
                l.pause.clear_pointer();
                l.input.window_focus(&l.window, focused);
                if !focused {
                    l.input.note(Act::Lower);
                }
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
                if l.input.focused && !is_synthetic && event.state.is_pressed() {
                    pad::keyboard();
                }
                if k == K::Escape {
                    if l.input.focused && !is_synthetic && !event.repeat && event.state.is_pressed()
                    {
                        l.menu_back();
                    }
                    return;
                }
                if l.pause.open() {
                    let pressed = event.state.is_pressed() && !is_synthetic;
                    if !event.repeat {
                        l.pause.turn_key(k, pressed);
                    }
                    if pressed && l.bout.is_some() && l.menu_key(k, event.repeat, &self.o) {
                        el.exit();
                    }
                    return;
                }
                // Keep navigation and renderer controls out of the movement
                // key map. Inspection shortcuts remain in the standalone lab.
                if !l.pause.open()
                    && l.input.focused
                    && !is_synthetic
                    && !event.repeat
                    && event.state.is_pressed()
                    && k == K::KeyR
                    && l.bout.is_some()
                {
                    if let Err(e) = l.begin_again() {
                        self.err = Some(e);
                        el.exit();
                    }
                    return;
                }
                let answers = (l.living.as_ref()).is_some_and(|it| it.answers(k));
                let known = Input::movement_key(k)
                    || (l.living.is_some() && living::Living::takes(k))
                    || answers;
                if l.pause.open() || (l.renderer.outdoor() && !known) {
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
            WindowEvent::MouseWheel { delta, .. } if l.input.focused && l.pause.open() => {
                pad::keyboard();
                l.menu_wheel(input::wheel_steps(delta));
            }
            WindowEvent::MouseWheel { delta, .. } if l.input.focused && !l.pause.open() => {
                pad::keyboard();
                l.zoom(delta);
            }
            WindowEvent::MouseInput { button, state, .. } => {
                if l.input.focused && state.is_pressed() {
                    pad::keyboard();
                }
                if l.pause.open() {
                    if button == MouseButton::Left && l.menu_click(state.is_pressed(), &self.o) {
                        el.exit();
                    }
                    if button == MouseButton::Right && state.is_pressed() {
                        l.drop_pointed();
                    }
                } else if l.input.click(button, state, l.grounded) {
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
        if !el.exiting() {
            let went = match &mut self.live {
                Some(l) => l.schedule(el, &self.o),
                None => Ok(()),
            };
            if let Err(error) = went.and_then(|()| self.sees_to_the_road(el)) {
                self.err = Some(error);
                el.exit();
            }
        }
        // The Windows loop can enter its message wait once more after
        // AboutToWait requests exit. Do not sleep with no future wake.
        if el.exiting() {
            el.set_control_flow(winit::event_loop::ControlFlow::Poll);
        }
    }
    fn exiting(&mut self, _: &ActiveEventLoop) {
        pad::stop();
        if self.journey.is_some() {
            self.ends_on_the_road();
        }
        if let Some(l) = &mut self.live {
            if l.input.captured {
                l.mouse_look(false);
            }
            if self.err.is_some() {
                l.pacing.review = None;
            }
            let saved = l.living.as_ref().map_or(Ok(()), |living| living.save());
            if self.o.restore_display
                && self.o.smoke == 0
                && let Err(reason) = place::keep(&l.window)
            {
                eprintln!("{reason:#}");
            }
            if let Err(reason) = saved {
                // He hears of it while the game is still there.
                if !crate::title::mourns(&reason) {
                    self.err.get_or_insert(reason);
                }
            }
            crate::parish::let_go();
            if l.pause.to_title {
                // The menu lies over the game before that is gone.
                crate::title::again();
            }
            if let Err(error) = l.finish_live() {
                self.err.get_or_insert(error);
            }
        }
    }
}
impl App {
    pub fn new(o: Options, scene: Scene, window: Option<Window>) -> Self {
        Self {
            live: None,
            o,
            scene: Some(scene),
            err: None,
            given: Given {
                window,
                ..Given::default()
            },
            journey: None,
        }
    }
}
pub fn run(o: Options, scene: Scene) -> Result<()> {
    priority::goes_first();
    let mut app = App::new(o, scene, None);
    let mut builder = EventLoop::builder();
    #[cfg(streamline)]
    crate::nvidia::presentation::listen(&mut builder);
    builder.build()?.run_app(&mut app)?;
    app.err.take().map_or(Ok(()), Err)
}

#[cfg(test)]
mod tests {
    use super::*;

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
    fn the_wheel_runs_out_when_the_mill_stops() {
        let o = Options::parse(["a", "--walk"].map(str::to_string).into_iter()).unwrap();
        let mut p = Playback::new(&o);
        p.advance(0.5);
        assert_eq!(p.wheel, 0.5);
        p.grinds = false;
        for _ in 0..400 {
            p.advance(0.1);
        }
        let stands = p.wheel;
        assert!((8.0..13.0).contains(&stands), "{stands}");
        assert_eq!(p.advance(0.1).wheel, stands);
        p.grinds = true;
        p.advance(0.1);
        assert!(p.wheel > stands);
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
