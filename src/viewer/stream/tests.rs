use super::*;
use crate::parish;
use preferences::Preferences;
use winit::{event_loop::ControlFlow, platform::windows::EventLoopBuilderExtWindows};

/// Pictures before he sends for the other place, and after it is there.
const BEFORE: u32 = 420;
const AFTER: u32 = 240;

#[derive(Clone, Copy, Debug, PartialEq)]
enum Part {
    Warms,
    Before,
    Loads,
    After,
    Shows,
    Back,
    Over,
}

/// What one picture has cost.
struct Row {
    part: Part,
    at: f64,
    interval: f64,
    gpu: f64,
    laps: crate::clock::Row,
}

struct Probe {
    app: App,
    window: Option<WindowId>,
    out: std::path::PathBuf,
    part: Part,
    /// The picture with which this part has begun.
    begun: u32,
    drawn: u32,
    last: Instant,
    start: Instant,
    rows: Vec<Row>,
    memory: Vec<(&'static str, u64)>,
    /// The other place, once it has been shown.
    other: Option<Place>,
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
    fn bytes(live: &Live) -> u64 {
        let stats = live.renderer.g.memory_stats();
        let usage = &stats["driver_device_local_bytes"];
        usage.as_array().map_or(0, |heaps| {
            heaps.iter().filter_map(|it| it["usage"].as_u64()).sum()
        })
    }

    fn begins(&mut self, part: Part) {
        println!("{part:?} at {:.2} s", self.start.elapsed().as_secs_f64());
        (self.part, self.begun) = (part, self.drawn);
    }

    /// The other place as it is before anybody has moved.
    fn shows(&mut self) -> Result<()> {
        let live = self.app.live.as_mut().unwrap();
        let ready = live.stream.take().unwrap().take().unwrap();
        assert!(ready.footing.is_some());
        self.memory.push(("both", Self::bytes(live)));
        let r = &mut live.renderer;
        if ready.place.form != r.place.form {
            println!("{:?}\n{:?}", r.place.form, ready.place.form);
            return Ok(());
        }
        let change = Instant::now();
        let before = r.exchange(ready.place)?;
        println!("Changed in {:.2} ms", change.elapsed().as_secs_f64() * 1e3);
        r.set_pose(ready.pose);
        let mut shows = || Ok(r.render(1, true, None)?.iter().sum());
        let times: Result<Vec<f64>> = (0..64).map(|_| shows()).collect();
        println!("A picture there takes {:.2} ms of the card", middle(times?));
        let file = self.out.join("other-place.png");
        let _ = std::fs::remove_file(&file);
        let bytes = village_review::rgba(r.preview_bytes()?, &live.chain);
        village_review::write_png(&file, &bytes, live.chain.output())?;
        let other = r.exchange(before)?;
        self.other = Some(other);
        Ok(())
    }

    fn goes_on(&mut self, el: &ActiveEventLoop) -> Result<()> {
        self.app.about_to_wait(el);
        if self.part == Part::Shows {
            el.set_control_flow(ControlFlow::Poll);
            let live = self.app.live.as_ref().unwrap();
            if !live.renderer.q.pending() {
                self.shows()?;
                self.last = Instant::now();
                crate::clock::take();
                self.begins(Part::Back);
            }
            return Ok(());
        }
        self.app
            .window_event(el, self.window.unwrap(), WindowEvent::RedrawRequested);
        assert!(self.app.err.is_none(), "{:?}", self.app.err);
        el.set_control_flow(ControlFlow::Poll);
        let live = self.app.live.as_mut().unwrap();
        if live.frames == self.drawn {
            return Ok(());
        }
        self.drawn = live.frames;
        let now = Instant::now();
        self.rows.push(Row {
            part: self.part,
            at: (now - self.start).as_secs_f64(),
            interval: (now - self.last).as_secs_f64() * 1e3,
            gpu: live.pacing.gpu_ms.unwrap_or(0.),
            laps: crate::clock::take(),
        });
        self.last = now;
        let done = self.drawn - self.begun;
        match self.part {
            Part::Warms if done == 120 => {
                self.memory.push(("one place", Self::bytes(live)));
                self.begins(Part::Before);
            }
            Part::Before if done == BEFORE => {
                let mut o = self.app.o.clone();
                let parish = live.living.as_ref().unwrap().parish.clone();
                live.stream = Some(Stream::begin(move || {
                    o.goes_to(parish::Place::York, &parish)?;
                    Ok(o)
                })?);
                self.begins(Part::Loads);
            }
            Part::Loads => {
                let there = live.stream.as_ref().unwrap().is_there();
                if there.map_err(|reason| anyhow::anyhow!("{reason:#}"))? {
                    self.begins(Part::After);
                }
            }
            Part::After if done == AFTER => self.begins(Part::Shows),
            Part::Back if done == 40 => {
                // It goes while the game is played on.
                let other = self.other.take().unwrap();
                let start = self.start;
                beside("lets go of the other place", move || {
                    let from = start.elapsed();
                    gently(|| drop(other));
                    println!("Let go from {from:.2?} to {:.2?}", start.elapsed());
                    Ok(())
                })?;
            }
            Part::Back if done == 220 => {
                self.memory.push(("let go", Self::bytes(live)));
                self.begins(Part::Over);
                self.report();
                el.exit();
            }
            _ => {}
        }
        Ok(())
    }

    fn report(&self) {
        for (name, bytes) in &self.memory {
            println!("{name}: {:.2} GB on the card", *bytes as f64 / 1e9);
        }
        for part in [Part::Before, Part::Loads, Part::After, Part::Back] {
            // The first ones after a change have no neighbours yet.
            let skip = if part == Part::Back { 8 } else { 0 };
            let mine = |i: &usize| self.rows[*i].part == part;
            let mine: Vec<_> = (0..self.rows.len()).filter(mine).skip(skip).collect();
            let of = |f: fn(&Row) -> f64| mine.iter().map(|i| f(&self.rows[*i])).collect();
            let times: Vec<f64> = of(|row| row.interval);
            let sum: f64 = times.iter().sum();
            let above = |ms: f64| mine.iter().filter(|i| over(&self.rows, **i) > ms).count();
            let mut sorted = times.clone();
            sorted.sort_by(f64::total_cmp);
            println!(
                "{part:?}: {} pictures in {:.1} s, middle {:.2} ms, 99 of 100 below {:.2} ms, longest {:.2} ms, card {:.2} ms, above their neighbours by 2 ms {}, 4 ms {}, 8 ms {}",
                mine.len(),
                sum / 1e3,
                middle(times),
                sorted[sorted.len() * 99 / 100],
                sorted.last().unwrap(),
                middle(of(|row| row.gpu)),
                above(2.),
                above(4.),
                above(8.),
            );
            let mut worst = mine.clone();
            worst.sort_by(|a, b| over(&self.rows, *b).total_cmp(&over(&self.rows, *a)));
            for &i in worst.iter().take(if part == Part::Loads { 14 } else { 4 }) {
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
                    "    {:8.3} s  {:6.2} ms, {:5.2} more, card {:5.2}   {}",
                    row.at,
                    row.interval,
                    over(&self.rows, i),
                    row.gpu,
                    more.join("  "),
                );
            }
        }
    }
}

impl ApplicationHandler for Probe {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        let size = std::env::var("ENGLANDRPG_STREAM_SIZE").unwrap_or("2560x1440".into());
        let (w, h) = size.split_once('x').unwrap();
        let size = PhysicalSize::new(w.parse::<u32>().unwrap(), h.parse().unwrap());
        let look = Window::default_attributes().with_visible(false);
        let look = look.with_inner_size(size).with_decorations(false);
        let window = el.create_window(look.with_active(false)).unwrap();
        self.window = Some(window.id());
        self.app.given.window = Some(window);
        let scene = self.app.scene.take().unwrap();
        self.app.live = Some(Live::create(el, &self.app.o, scene, &mut self.app.given).unwrap());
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

/// The village is played in a hidden window while York comes to the card.
/// ENGLANDRPG_ROAD holds the options of the game as a list, with a --place.
#[test]
#[ignore = "makes a hidden window and needs both places"]
fn another_place_comes_to_the_card_while_this_one_is_played() {
    let args = std::env::var("ENGLANDRPG_ROAD").unwrap();
    let mut args: Vec<String> = serde_json::from_str(&args).unwrap();
    let folder = std::env::temp_dir().join(format!("englandrpg-stream-{}", std::process::id()));
    std::fs::create_dir_all(&folder).unwrap();
    let file = folder.join("001.json");
    args.extend([
        "--mute".into(),
        "--live-state".into(),
        file.display().to_string(),
    ]);
    let mut o = Options::parse(args.into_iter()).unwrap();
    o.menu = Some(Preferences::new(2560, 1440, false, Default::default()));
    let out = std::env::var("ENGLANDRPG_STREAM_OUT").unwrap_or("out/stream".into());
    std::fs::create_dir_all(&out).unwrap();
    let scene = crate::read_scene(&o).unwrap();
    priority::goes_first();
    let events = EventLoop::builder().with_any_thread(true).build().unwrap();
    let mut probe = Probe {
        app: App::new(o, scene, None),
        window: None,
        out: out.into(),
        part: Part::Warms,
        begun: 0,
        drawn: 0,
        last: Instant::now(),
        start: Instant::now(),
        rows: vec![],
        memory: vec![],
        other: None,
    };
    events.run_app(&mut probe).unwrap();
    assert_eq!(probe.part, Part::Over);
    drop(probe);
    std::fs::remove_dir_all(&folder).unwrap();
}
