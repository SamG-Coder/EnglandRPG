//! He goes on in another place, in the same window and on the same card, with
//! everything that he has on him. What the card and the memory hold of the old
//! place goes first, for the two of them do not fit in at once. Meanwhile the
//! last picture, which is dark and has a line about the road, stays in the
//! window.
use super::*;
use crate::{
    gpu::Gpu,
    parish::{Parish, Place},
    people::Walk,
};
use std::{sync::Arc, thread, time::Duration};
use stream::Reads;
use winit::event_loop::ControlFlow;

/// How often he looks whether the other place has been read.
const LOOKS: Duration = Duration::from_millis(40);

/// What there is already when a game begins. The first one has no more than
/// the window of the start menu.
#[derive(Default)]
pub(super) struct Given {
    // It has to go before the window to which it belongs.
    pub card: Option<Card>,
    pub window: Option<Window>,
    /// How he comes there.
    pub parish: Option<Parish>,
}

pub(super) struct Card {
    pub chain: Chain,
    pub g: Arc<Gpu>,
    pub pause: pause::Pause,
    pub settings: Settings,
    /// What was left of the renderer when he set out.
    pub kept: Option<Box<renderer::Kept>>,
}

/// He is on his way.
pub(super) struct Journey {
    given: Given,
    reads: Reads,
    /// He has the same body everywhere.
    walk: Arc<Walk>,
    /// Where he comes from. Without it he is on his way back already, and this
    /// is why.
    back: Option<Box<(Place, Parish)>>,
    why: String,
    /// The mouse belonged to the game.
    captured: bool,
    weather: (crate::weather::Weather, f64),
    /// The one that he had before he set out, if a leg has a weather of its own.
    before: Option<crate::weather::Weather>,
}

/// Reads it while the window goes on to answer.
fn read(o: &Options, walk: Arc<Walk>) -> Result<Reads> {
    let o = o.clone();
    let name = "the other place".to_owned();
    Ok(thread::Builder::new()
        .name(name)
        .spawn(move || stream::reads(o, walk, crate::read_scene))?)
}

impl Live {
    /// He goes over the edge. Whether the other place can be shown has to be
    /// known before it gets dark, and what he leaves has to be saved. Once it
    /// is dark the options are those of the other place. Returns where he comes
    /// from, and the state in which he arrives.
    pub(super) fn sets_out(&mut self, o: &mut Options) -> Result<Option<(Place, Parish)>> {
        let Some(living) = &mut self.living else {
            return Ok(None);
        };
        if let Some(to) = living.asks_way() {
            match o.opens(to) {
                Ok(()) => living.may_go(),
                Err(reason) => self.stays(to, &reason)?,
            }
            return Ok(None);
        }
        let Some((to, parish)) = living.sets_out() else {
            return Ok(None);
        };
        let from = o.here();
        if let Err(reason) = o.goes_to(to, &parish) {
            self.stays(to, &reason)?;
            return Ok(None);
        }
        Ok(Some((from, parish)))
    }

    fn stays(&mut self, to: Place, reason: &anyhow::Error) -> Result<()> {
        let line = format!("{} cannot be shown, so you stay here", to.name());
        eprintln!("{line}: {reason:#}");
        let living = self.living.as_mut().context("nobody lives here")?;
        if living.goes_nowhere(line) {
            self.go_back()?;
        }
        Ok(())
    }

    /// Only the window, the card and the menu stay.
    fn leaves(self) -> Given {
        self.chain.suspend();
        self.renderer.g.wait_idle();
        let Self {
            chain,
            pause,
            window,
            renderer,
            ..
        } = self;
        let (g, settings) = (renderer.g.clone(), renderer.settings);
        let kept = Some(Box::new(renderer.leaves()));
        Given {
            card: Some(Card {
                chain,
                g,
                pause,
                settings,
                kept,
            }),
            window: Some(window),
            parish: None,
        }
    }

    /// The same for a review, which has no events to wait for.
    pub(super) fn travels(
        mut self,
        el: &ActiveEventLoop,
        o: &mut Options,
        (from, parish): (Place, Parish),
    ) -> Result<Self> {
        let (frames, hz) = (self.frames, self.replay_hz);
        let sound = self.audio.take().is_some();
        let mut journey = Journey::begin(self, o, from, parish)?;
        loop {
            match journey.ends(el, o)? {
                Ok(mut live) => {
                    (live.frames, live.replay_hz) = (frames, hz);
                    live.input.focus(true);
                    if sound {
                        live.renderer.listen()?;
                        live.audio = Some(crate::sound::Output::monitor());
                    }
                    return Ok(live);
                }
                Err(back) => journey = back,
            }
        }
    }
}

impl Journey {
    /// The options are those of the other place already.
    pub fn begin(mut live: Live, o: &Options, from: Place, parish: Parish) -> Result<Self> {
        // Reading takes a while, and Windows shall not call that dead.
        #[cfg(windows)]
        crate::title::screen::never_ghost();
        crate::load_mark("he sets out in the dark");
        live.finish_live()?;
        let ahead = live.locks.read_ahead(o.here());
        let walk = live.player.as_ref().context("nobody goes anywhere")?.body();
        let captured = live.input.captured;
        live.input.grab_window(&live.window, false);
        live.window.set_cursor_visible(!captured);
        let weather = (live.playback.weather, live.playback.weather_time);
        let before = live.locks.before.take();
        let living = live.living.take().context("nobody lives here")?;
        let back = Box::new((from, living.parish));
        let mut given = live.leaves();
        given.parish = Some(parish);
        Ok(Self {
            given,
            reads: ahead.map_or_else(|| read(o, walk.clone()), Ok)?,
            walk,
            back: Some(back),
            why: String::new(),
            captured,
            weather,
            before,
        })
    }

    /// The card needs a window that it can draw into.
    fn may_end(&self) -> bool {
        let size = self.given.window.as_ref().map(Window::inner_size);
        self.reads.is_finished() && size.is_some_and(|it| it.width > 0 && it.height > 0)
    }

    /// He is there, or on his way back if that place cannot be shown.
    fn ends(mut self, el: &ActiveEventLoop, o: &mut Options) -> Result<Result<Live, Self>> {
        let scene = self.reads.join();
        let scene = scene.unwrap_or_else(|_| bail!("reading the place has stopped"));
        let live = scene.and_then(|(plan, scene)| {
            // Whatever was read ahead has all horses, and so have its options.
            o.clone_from(&plan.o);
            let mut live = Live::create(el, o, scene, Some(plan), &mut self.given)?;
            // Some of what can go wrong shows in the first picture only.
            if let Err(reason) = live.draw(o) {
                let _ = live.finish_live();
                self.given = live.leaves();
                return Err(reason);
            }
            Ok(live)
        });
        let reason = match live {
            Ok(mut live) => {
                (live.playback.weather, live.playback.weather_time) = self.weather;
                live.locks.before = self.before;
                live.finds_the_weather();
                // Meanwhile he can have gone to another window.
                if self.captured && live.window.has_focus() {
                    live.mouse_look(true);
                }
                if !live.input.captured {
                    live.window.set_cursor_visible(true);
                }
                let living = live.living.as_mut().context("nobody lives here")?;
                if self.why.is_empty() {
                    living.is_there();
                } else {
                    living.goes_nowhere(self.why);
                }
                return Ok(Ok(live));
            }
            Err(reason) => reason,
        };
        let name = o.here().name();
        let Some(back) = self.back.take() else {
            return Err(reason.context(format!("{name} cannot be shown either")));
        };
        eprintln!("{name} cannot be shown: {reason:#}");
        let (place, parish) = *back;
        o.goes_to(place, &parish)?;
        self.given.parish = Some(parish);
        Ok(Err(Self {
            reads: read(o, self.walk.clone())?,
            why: format!("{name} cannot be shown, so you have turned back"),
            back: None,
            ..self
        }))
    }
}

impl App {
    /// He sets out, is on his way or arrives.
    pub(super) fn sees_to_the_road(&mut self, el: &ActiveEventLoop) -> Result<()> {
        if let Some(journey) = self.journey.take() {
            if !journey.may_end() {
                self.journey = Some(journey);
                el.set_control_flow(ControlFlow::WaitUntil(Instant::now() + LOOKS));
                return Ok(());
            }
            match journey.ends(el, &mut self.o)? {
                Ok(live) => self.live = Some(live),
                Err(back) => self.journey = Some(back),
            }
            return Ok(());
        }
        let Some(live) = &mut self.live else {
            return Ok(());
        };
        if !live.renderer.q.pending() {
            live.passes_locks(&mut self.o)?;
        }
        let Some((from, parish)) = live.sets_out(&mut self.o)? else {
            return Ok(());
        };
        let live = self.live.take().context("a game")?;
        self.journey = Some(Journey::begin(live, &self.o, from, parish)?);
        Ok(())
    }

    /// The game ends while he is on his way. He is still where he set out, for
    /// that is saved.
    pub(super) fn ends_on_the_road(&mut self) {
        let window = self
            .journey
            .as_ref()
            .and_then(|it| it.given.window.as_ref());
        if let Some(window) = window.filter(|_| self.o.restore_display)
            && let Err(reason) = place::keep(window)
        {
            eprintln!("{reason:#}");
        }
        crate::parish::let_go();
    }
}

impl Drop for App {
    fn drop(&mut self) {
        // Also cover errors and unwinding where exiting was not delivered.
        if let Some(live) = &mut self.live
            && live.renderer.q.pending()
        {
            let _ = live.renderer.q.retire_present(None);
        }
    }
}

#[cfg(all(test, windows))]
mod tests {
    use super::*;
    use crate::parish::{Kinds, Road};
    use preferences::Preferences;
    use winit::platform::windows::EventLoopBuilderExtWindows;

    /// Where the test is: he goes there, and then back.
    #[derive(Debug, PartialEq)]
    enum Part {
        Begins(Place),
        Goes(Place),
        Over,
    }

    struct Probe {
        app: Option<App>,
        window: Option<WindowId>,
        part: Part,
        /// The picture of the live game in which this part has begun.
        begun: u32,
        arrived: u32,
        ends: Instant,
    }

    fn saved(app: &App) -> Place {
        let file = app.o.state.as_deref().unwrap();
        let parish = Parish::load(file, &Kinds::read().unwrap()).unwrap();
        parish.unwrap().place
    }

    /// He stands so many metres before the edge.
    fn puts(live: &mut Live, from: Place, before: f32) {
        let road = Road::out_of(from).next().unwrap();
        let [at, on] = [before, before - 1.].map(|metres| road.before(metres));
        let floor = live.footing.as_ref().unwrap();
        let eye = floor.step(at.extend(0.), Vec3::ZERO);
        live.visit(chase::control(eye, (on - at).extend(0.)));
    }

    impl Probe {
        fn goes_on(&mut self, el: &ActiveEventLoop) {
            let app = self.app.as_mut().unwrap();
            app.about_to_wait(el);
            app.window_event(el, self.window.unwrap(), WindowEvent::RedrawRequested);
            assert!(app.err.is_none(), "{:?}", app.err);
            assert!(Instant::now() < self.ends, "{:?} takes too long", self.part);
            el.set_control_flow(ControlFlow::Poll);
            match (&self.part, &mut app.live) {
                (Part::Begins(place), Some(live)) => {
                    let place = *place;
                    assert_eq!(live.window.id(), self.window.unwrap());
                    assert_eq!(app.o.here(), place);
                    match live.frames - self.begun {
                        12..24 => puts(live, place, 5.),
                        24..36 => puts(live, place, -0.5),
                        _ => {}
                    }
                }
                (Part::Begins(place), None) => {
                    println!("He leaves {}", place.name());
                    self.part = Part::Goes(app.o.here());
                }
                (Part::Goes(to), None) => {
                    // He is in the place that he has left if it ends now.
                    let from = if *to == Place::York {
                        Place::Wharram
                    } else {
                        Place::York
                    };
                    assert_eq!(saved(app), from);
                    if self.arrived == 2 {
                        self.part = Part::Over;
                        el.exit();
                    }
                }
                (Part::Goes(to), Some(live)) if app.o.here() == *to => {
                    let to = *to;
                    (self.begun, self.arrived) = (live.frames, self.arrived + 1);
                    println!("He is in {} at picture {}", to.name(), live.frames);
                    assert_eq!(saved(app), to);
                    self.part = Part::Begins(to);
                }
                _ => {}
            }
        }
    }

    impl ApplicationHandler for Probe {
        fn resumed(&mut self, el: &ActiveEventLoop) {
            let look = Window::default_attributes().with_visible(false);
            let look = look.with_inner_size(PhysicalSize::new(1280, 720));
            let window = el.create_window(look.with_active(false)).unwrap();
            self.window = Some(window.id());
            let app = self.app.as_mut().unwrap();
            app.given.window = Some(window);
            let scene = app.scene.take().unwrap();
            app.live = Some(Live::create(el, &app.o, scene, None, &mut app.given).unwrap());
        }

        fn window_event(&mut self, _: &ActiveEventLoop, _: WindowId, _: WindowEvent) {}

        fn about_to_wait(&mut self, el: &ActiveEventLoop) {
            if self.part != Part::Over {
                self.goes_on(el);
            }
        }

        fn exiting(&mut self, el: &ActiveEventLoop) {
            self.app.as_mut().unwrap().exiting(el);
        }
    }

    /// It runs by itself, for a program gets only one loop of events.
    /// ENGLANDRPG_ROAD holds the options of the game as a list, with a --place.
    #[test]
    #[ignore = "makes a hidden window and needs both places"]
    fn he_goes_from_one_place_to_the_other_in_the_same_window() {
        let args = std::env::var("ENGLANDRPG_ROAD").unwrap();
        let mut args: Vec<String> = serde_json::from_str(&args).unwrap();
        let folder = std::env::temp_dir().join(format!("englandrpg-road-{}", std::process::id()));
        std::fs::create_dir_all(&folder).unwrap();
        let file = folder.join("001.json");
        args.extend([
            "--mute".into(),
            "--live-state".into(),
            file.display().to_string(),
        ]);
        let mut o = Options::parse(args.into_iter()).unwrap();
        o.menu = Some(Preferences::new(1280, 720, false, Default::default()));
        let scene = crate::read_scene(&o).unwrap();
        let events = EventLoop::builder().with_any_thread(true).build().unwrap();
        let mut probe = Probe {
            app: Some(App::new(o, scene, None)),
            window: None,
            part: Part::Begins(Place::Wharram),
            begun: 0,
            arrived: 0,
            ends: Instant::now() + Duration::from_secs(170),
        };
        events.run_app(&mut probe).unwrap();
        // The game was closed on the road.
        assert_eq!(probe.part, Part::Over);
        assert_eq!(saved(probe.app.as_ref().unwrap()), Place::Wharram);
        drop(probe);
        std::fs::remove_dir_all(&folder).unwrap();
    }
}
