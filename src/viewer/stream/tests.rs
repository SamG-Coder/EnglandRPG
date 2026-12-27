use super::*;
use crate::gpu::{Buffer, Usage};
use crate::parish::{self, Lock, Stage};
use preferences::Preferences;
use winit::{event_loop::ControlFlow, platform::windows::EventLoopBuilderExtWindows};

/// What he does with one lock after the other.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Part {
    /// He stands before it, and the place behind it is fetched.
    Waits,
    /// It is there, and he stands a while longer.
    Stands,
    /// He goes through it.
    Goes,
    /// He goes on behind it.
    After,
    Over,
}

/// Pictures for which he stands before he goes, and for which he goes on.
const STANDS: u32 = 120;
const AFTER: u32 = 200;
/// Metres before the lock where he begins.
const BEFORE: f32 = 12.;

/// Pictures after which he turns round behind a change, still in the lock.
const TURNS: u32 = 10;
/// The size of one piece of what another program holds on the card.
const PIECE: u64 = 256 << 20;

/// What one picture has cost.
struct Row {
    lock: usize,
    part: Part,
    /// He has come out of the other place since the last picture.
    over: bool,
    at: f64,
    interval: f64,
    gpu: f64,
    laps: crate::clock::Row,
}

struct Probe {
    app: App,
    window: Option<WindowId>,
    /// The places that he comes to, and the one he comes from first.
    ways: Vec<[parish::Place; 2]>,
    lock: usize,
    part: Part,
    /// The picture with which this part has begun.
    begun: u32,
    drawn: u32,
    last: Instant,
    start: Instant,
    rows: Vec<Row>,
    /// What the card holds, and what is left of it.
    /// How he goes: he runs if it is true.
    runs: bool,
    /// Streamline fails once while both places are there.
    fails: bool,
    /// He turns round as soon as he is over, and saves the game there.
    turns: bool,
    /// He begins where the saved game has him.
    goes_on: bool,
    /// Another program holds so much of the card that no place behind a lock has
    /// room, so it gets dark.
    full: bool,
    /// He begins in the lock and goes on at once, before the other place has
    /// come. It does not get dark for all that.
    soon: bool,
    /// What the other program holds.
    holds: Vec<Buffer>,
    /// Where he was in the last picture, and in which place.
    at: (parish::Place, Vec3),
}

fn middle(mut of: Vec<f64>) -> f64 {
    of.sort_by(f64::total_cmp);
    of.get(of.len() / 2).copied().unwrap_or(0.)
}

/// By how much a picture took longer than the middle of its neighbours.
fn over(rows: &[Row], i: usize) -> f64 {
    let near = rows.len().min(i + 13);
    let near = rows[i.saturating_sub(12)..near].iter();
    rows[i].interval - middle(near.map(|row| row.interval).collect())
}

impl Probe {
    fn lock(&self) -> &'static Lock {
        let [from, to] = self.ways[self.lock];
        Lock::between(from, to).unwrap()
    }

    /// What the card holds now, and which lines of the program hold most of it.
    fn notes(&self, what: &str) {
        let r = &self.app.live.as_ref().unwrap().renderer;
        let g = &r.g;
        let stats = g.memory_stats();
        let [from, to] = self.ways[self.lock].map(|it| it.name());
        let mib = |bytes: &serde_json::Value| bytes.as_u64().unwrap_or(0) >> 20;
        println!(
            "{from} to {to}, {what}: {} MiB in buffers, {} MiB left",
            mib(&stats["buffer_bytes"]),
            g.room().unwrap_or(0) >> 20
        );
        let lines = stats["ledger_megabytes"].as_array().unwrap().iter();
        lines.take(16).for_each(|line| println!("    {line}"));
        let holds = r.place.world.holds().map(|it| it >> 20);
        println!("    fixed, trees and people of this place: {holds:?} MiB of structures");
    }

    fn begins(&mut self, part: Part) {
        println!(
            "{part:?} at {:.2} s, {:?}",
            self.start.elapsed().as_secs_f64(),
            self.ways[self.lock]
        );
        (self.part, self.begun) = (part, self.drawn);
    }

    /// Another program takes so much that no other place has room, and as much
    /// more as becomes free.
    fn fills(&mut self) {
        let Some(live) = self.app.live.as_ref() else {
            return;
        };
        let here = live.living.as_ref().unwrap().parish.place;
        let least = Lock::out_of(here).map(|lock| locks::needs(lock.to)).min();
        let most = least.unwrap() + locks::LEFT - PIECE;
        let g = &live.renderer.g;
        while g.room().unwrap() > most {
            let usage = Usage::STORAGE_BUFFER;
            self.holds
                .push(Buffer::new(g, PIECE, usage, false).unwrap());
        }
    }

    /// The saved game has him where he is.
    fn saves(&mut self) {
        let live = self.app.live.as_ref().unwrap();
        live.living.as_ref().unwrap().save().unwrap();
        let file = self.app.o.state.as_deref().unwrap();
        let kinds = parish::Kinds::read().unwrap();
        let saved = Parish::load(file, &kinds).unwrap().unwrap();
        let (place, eye) = self.at;
        let [at, _] = saved.stood.unwrap().map(Vec3::from);
        assert_eq!(saved.place, place);
        assert!(at.distance(eye) < 1., "{at} is not {eye}");
        println!("Saved in {} at {at}", place.name());
    }

    /// He stands before the lock, or in it if he is to be there too soon.
    fn puts(&mut self) {
        let lock = self.lock();
        let along = if self.soon { 1. } else { -BEFORE };
        let live = self.app.live.as_mut().unwrap();
        let [at, on] = [along, along + 1.].map(|along| lock.at(along));
        let floor = live.footing.as_ref().unwrap();
        let eye = floor.step(at.extend(0.), Vec3::ZERO);
        live.visit(chase::control(eye, (on - at).extend(0.)));
    }

    /// He looks along the road and goes there.
    fn steers(&mut self, goes: bool) {
        let (lock, runs) = (self.lock(), self.runs);
        let live = self.app.live.as_mut().unwrap();
        live.input.focus(true);
        for (key, down) in [(K::ShiftLeft, runs && goes), (K::KeyW, goes)] {
            let state = if down {
                ElementState::Pressed
            } else {
                ElementState::Released
            };
            live.input.key(key, state, false, false);
        }
        if !goes {
            return;
        }
        let camera = live.renderer.camera;
        let mut at = camera.eye.truncate();
        if live.living.as_ref().unwrap().parish.place == lock.to {
            at -= lock.shift().truncate();
        }
        let to = lock.after(at, 6.) - at;
        let yaw = to.x.atan2(to.y) - camera.forward.x.atan2(camera.forward.y);
        let yaw = (yaw + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU);
        let turn = (yaw - std::f32::consts::PI) / input::look_gain(camera.fov);
        let turn = glam::Vec2::new(turn.clamp(-0.02, 0.02), 0.);
        live.point(500. * turn, turn);
    }

    fn goes_on(&mut self, el: &ActiveEventLoop) -> Result<()> {
        if self.full {
            self.fills();
        }
        let (before, stood) = self.at;
        self.app.about_to_wait(el);
        assert!(self.app.err.is_none(), "{:?}", self.app.err);
        let Some(live) = &self.app.live else {
            assert!(self.full, "it got dark");
            return Ok(());
        };
        let place = live.living.as_ref().unwrap().parish.place;
        let went = place != before;
        self.app
            .window_event(el, self.window.unwrap(), WindowEvent::RedrawRequested);
        assert!(self.app.err.is_none(), "{:?}", self.app.err);
        el.set_control_flow(ControlFlow::Poll);
        let lock = self.lock();
        let live = self.app.live.as_mut().unwrap();
        if live.frames == self.drawn {
            assert!(!went, "the change has no picture");
            return Ok(());
        }
        self.drawn = live.frames;
        // On the other side of a dark road the pictures are counted anew.
        self.begun = self.begun.min(self.drawn);
        let eye = live.renderer.camera.eye;
        self.at = (place, eye);
        let now = Instant::now();
        self.rows.push(Row {
            lock: self.lock,
            part: self.part,
            over: went,
            at: (now - self.start).as_secs_f64(),
            interval: (now - self.last).as_secs_f64() * 1e3,
            gpu: live.pacing.gpu_ms.unwrap_or(0.),
            laps: crate::clock::take(),
        });
        self.last = now;
        let done = self.drawn - self.begun;
        let there = live.locks.next().is_some_and(|it| it == (lock.to, true));
        let dark = live.living.as_ref().unwrap().dark();
        assert!(dark < 1. || self.lock == 0 || self.full);
        match self.part {
            Part::Waits if done == 1 => {
                let goes_on = std::mem::take(&mut self.goes_on);
                if !goes_on || self.soon {
                    self.puts();
                }
            }
            Part::Waits if done == 12 && self.soon => {
                self.begins(Part::Goes);
            }
            Part::Waits if done == 60 => self.notes("he comes near"),
            Part::Waits if done == 90 && self.full => self.begins(Part::Goes),
            Part::Waits if done > 60 && there => {
                self.notes("both are there");
                self.begins(Part::Stands);
            }
            Part::Stands if done == 30 && self.fails => {
                self.fails = false;
                assert!(live.pause.active.nvidia.presentation.generated());
                live.chain.fails();
                self.begins(Part::Waits);
            }
            Part::Stands if done == STANDS => {
                // Whatever has failed works again by now, if there is room.
                let room = live.renderer.g.room().unwrap();
                assert!(room < lost::ROOM || !live.pause.has_lost_presentation());
                self.begins(Part::Goes);
            }
            Part::Goes if self.full && !went => {
                assert!(live.locks.next().is_none(), "there is no room for it");
            }
            Part::Goes if went => {
                let at = eye - lock.shift();
                let (stage, far) = if self.full {
                    (Stage::Through, 3.)
                } else {
                    (Stage::Open, 1.)
                };
                assert_eq!(lock.stage(at.truncate()), stage);
                assert!(at.distance(stood) < far, "{stood} is not {at}");
                println!("Another program holds {} pieces", self.holds.len());
                self.begins(Part::After);
            }
            Part::After if done == TURNS && self.turns => {
                self.saves();
                self.report();
                self.lock += 1;
                if self.lock == self.ways.len() {
                    self.lock -= 1;
                    self.begins(Part::Over);
                    el.exit();
                    return Ok(());
                }
                self.begins(Part::Goes);
            }
            Part::After if done == AFTER => {
                self.steers(false);
                self.notes("he is through");
                self.report();
                if self.lock + 1 == self.ways.len() {
                    self.begins(Part::Over);
                    el.exit();
                    return Ok(());
                }
                self.lock += 1;
                self.begins(Part::Waits);
            }
            _ => {}
        }
        if matches!(self.part, Part::Goes | Part::After) {
            self.steers(true);
        }
        Ok(())
    }

    /// What this lock has cost. The program may be stopped at the next one.
    fn report(&mut self) {
        let lock = self.lock;
        for part in [Part::Waits, Part::Stands, Part::Goes, Part::After] {
            self.tells(lock, part);
        }
        let row = (self.rows.iter()).position(|it| it.lock == lock && it.over);
        let near = row.map_or(0..0, |i| i.saturating_sub(6)..self.rows.len().min(i + 7));
        let near: Vec<_> = (self.rows[near].iter())
            .map(|it| format!("{:.1}", it.interval))
            .collect();
        println!("    around the change: {}", near.join(" "));
    }

    fn tells(&self, lock: usize, part: Part) {
        let mine = |i: &usize| self.rows[*i].part == part && self.rows[*i].lock == lock;
        // He is set down somewhere else at the beginning.
        let skip = if part == Part::Waits { 60 } else { 0 };
        let mine: Vec<_> = (0..self.rows.len()).filter(mine).skip(skip).collect();
        if mine.is_empty() {
            return;
        }
        let of = |f: fn(&Row) -> f64| mine.iter().map(|i| f(&self.rows[*i])).collect();
        let times: Vec<f64> = of(|row| row.interval);
        let sum: f64 = times.iter().sum();
        let above = |ms: f64| mine.iter().filter(|i| over(&self.rows, **i) > ms).count();
        println!(
            "  {part:?}: {} pictures in {:.1} s, middle {:.2} ms, longest {:.2} ms, card {:.2} ms, above their neighbours by 2 ms {}, 4 ms {}, 8 ms {}",
            mine.len(),
            sum / 1e3,
            middle(times.clone()),
            times.iter().copied().fold(0., f64::max),
            middle(of(|row| row.gpu)),
            above(2.),
            above(4.),
            above(8.),
        );
        let mut worst = mine;
        worst.sort_by(|a, b| over(&self.rows, *b).total_cmp(&over(&self.rows, *a)));
        for &i in worst.iter().take(if part == Part::Waits { 8 } else { 4 }) {
            let row = &self.rows[i];
            // What took longer than usual.
            let usual = |name: &str| {
                let near = self.rows[i.saturating_sub(12)..self.rows.len().min(i + 13)].iter();
                let laps = near.map(|row| row.laps.iter().find(|lap| lap.0 == name));
                middle(laps.map(|lap| lap.map_or(0., |lap| lap.1)).collect())
            };
            let more = row.laps.iter().map(|lap| (lap.0, lap.1 - usual(lap.0)));
            let mut more: Vec<_> = more.filter(|lap| lap.1 > 0.3).collect();
            more.sort_by(|a, b| b.1.total_cmp(&a.1));
            let more: Vec<_> = more
                .iter()
                .map(|it| format!("{} {:.1}", it.0, it.1))
                .collect();
            println!(
                "    {:8.3} s  {:6.2} ms, {:5.2} more, card {:5.2} {}  {}",
                row.at,
                row.interval,
                over(&self.rows, i),
                row.gpu,
                if row.over { "change" } else { "" },
                more.join("  "),
            );
        }
    }
}

impl ApplicationHandler for Probe {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        let size = PhysicalSize::new(self.app.o.width, self.app.o.height);
        let look = Window::default_attributes().with_visible(false);
        let look = look.with_inner_size(size).with_decorations(false);
        let window = el.create_window(look.with_active(false)).unwrap();
        self.window = Some(window.id());
        self.app.given.window = Some(window);
        let scene = self.app.scene.take().unwrap();
        self.app.live =
            Some(Live::create(el, &self.app.o, scene, None, &mut self.app.given).unwrap());
        crate::clock::start();
        (self.last, self.start) = (Instant::now(), Instant::now());
        crate::load_mark("the clock of the pictures");
    }

    fn window_event(&mut self, _: &ActiveEventLoop, _: WindowId, _: WindowEvent) {}

    fn about_to_wait(&mut self, el: &ActiveEventLoop) {
        if self.part != Part::Over {
            // The window would go on and wait for the other thread.
            if let Err(reason) = self.goes_on(el) {
                eprintln!("{reason:#}");
                std::process::exit(1);
            }
        }
    }

    fn exiting(&mut self, el: &ActiveEventLoop) {
        self.app.exiting(el);
    }
}

/// He goes through one lock after the other in a hidden window.
/// ENGLANDRPG_ROAD holds the options of the game as a list, with its size and
/// a --place for the way and one for York, and ENGLANDRPG_WAYS the places one after the
/// other, such as "wharram way york way wharram". With ENGLANDRPG_RUNS he runs,
/// and with ENGLANDRPG_FAILS Frame Generation fails once. With ENGLANDRPG_BACK
/// he turns round behind each change. ENGLANDRPG_KEEPS is a saved game, and if
/// there is one he goes on from it. With ENGLANDRPG_FULL another program fills
/// the card, and with ENGLANDRPG_SOON he goes into the lock at once.
#[test]
#[ignore = "makes a hidden window and needs all three places"]
fn he_goes_from_place_to_place_without_a_dark_picture() {
    let args = std::env::var("ENGLANDRPG_ROAD").unwrap();
    let mut args: Vec<String> = serde_json::from_str(&args).unwrap();
    let folder = std::env::temp_dir().join(format!("englandrpg-stream-{}", std::process::id()));
    std::fs::create_dir_all(&folder).unwrap();
    let keeps = std::env::var_os("ENGLANDRPG_KEEPS").map(std::path::PathBuf::from);
    let file = keeps.unwrap_or_else(|| folder.join("001.json"));
    let goes_on = file.exists();
    args.extend([
        "--mute".into(),
        "--live-state".into(),
        file.display().to_string(),
    ]);
    let mut o = Options::parse(args.into_iter()).unwrap();
    o.menu = Some(Preferences::new(
        o.width,
        o.height,
        false,
        Default::default(),
    ));
    let ways = std::env::var("ENGLANDRPG_WAYS").unwrap_or("wharram way".into());
    let ways: Vec<_> = ways
        .split_whitespace()
        .map(|it| parish::Place::of(it).unwrap())
        .collect();
    o.go_on_where_saved().unwrap();
    assert_eq!(o.here(), ways[0]);
    let scene = crate::read_scene(&o).unwrap();
    priority::goes_first();
    let events = EventLoop::builder().with_any_thread(true).build().unwrap();
    let mut probe = Probe {
        app: App::new(o, scene, None),
        window: None,
        ways: ways.windows(2).map(|it| [it[0], it[1]]).collect(),
        lock: 0,
        part: Part::Waits,
        begun: 0,
        drawn: 0,
        last: Instant::now(),
        start: Instant::now(),
        rows: vec![],
        runs: std::env::var_os("ENGLANDRPG_RUNS").is_some(),
        fails: std::env::var_os("ENGLANDRPG_FAILS").is_some(),
        turns: std::env::var_os("ENGLANDRPG_BACK").is_some(),
        goes_on,
        full: std::env::var_os("ENGLANDRPG_FULL").is_some(),
        soon: std::env::var_os("ENGLANDRPG_SOON").is_some(),
        holds: vec![],
        at: (ways[0], Vec3::ZERO),
    };
    events.run_app(&mut probe).unwrap();
    assert_eq!(probe.part, Part::Over);
    drop(probe);
    std::fs::remove_dir_all(&folder).unwrap();
}
