//! The start menu. It is there at once, before the village is read, and the
//! game goes on in its window.
use crate::{
    Options, Scene,
    menu::{Line, TitlePage as Page, View},
    nvidia::{Generation, Reflex, ScaleMode},
    pad,
    parish::{self, Kinds, Moment, Parish, Place, Purse},
    viewer::{
        self,
        preferences::{self, Preferences},
    },
};
use anyhow::{Context, Result, bail, ensure};
use serde::{Deserialize, Serialize};
use std::{
    collections::BTreeMap,
    env, fs,
    path::{Path, PathBuf},
    process::Command,
    sync::Mutex,
    thread::{self, JoinHandle},
    time::{Duration, Instant, SystemTime},
};
use winit::{
    application::ApplicationHandler,
    dpi::PhysicalSize,
    event::{DeviceEvent, DeviceId, ElementState, MouseButton, MouseScrollDelta, WindowEvent},
    event_loop::{ActiveEventLoop, ControlFlow, EventLoop},
    keyboard::{KeyCode as K, PhysicalKey},
    window::{Fullscreen, Window, WindowId},
};

/// It is set for a game that this menu has started.
pub const CALLED: &str = "ENGLANDRPG_TITLE";
/// The game says this once its first picture is there.
const SHOWN: &str = "first present";
/// So many saved games fit on the page.
const ROWS: usize = 7;
const SIZES: [[u32; 2]; 6] = [
    [1280, 720],
    [1600, 900],
    [1920, 1080],
    [2560, 1440],
    [3440, 1440],
    [3840, 2160],
];

/// What there is to play, in play.json beside the program.
#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Play {
    /// The game runs in this folder, and all paths are seen from there.
    folder: PathBuf,
    #[serde(default)]
    env: BTreeMap<String, String>,
    village: Vec<String>,
    #[serde(default)]
    demos: Vec<Demo>,
    /// Where a new game can begin. Without any it begins in the village.
    #[serde(default)]
    begins: Vec<Begin>,
}

/// A beginning of the story (assets/story/beginnings.json) that this start can
/// show.
#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct Begin {
    id: String,
    /// A picture of the place with its person in it, and how far to the right
    /// in it that one stands, up to one.
    picture: PathBuf,
    #[serde(default = "half")]
    middle: f32,
    /// What the game is started with, if it is something else than for the
    /// village.
    #[serde(default)]
    args: Vec<String>,
}

fn half() -> f32 {
    0.5
}

impl Begin {
    fn story(&self) -> Option<&'static parish::Beginning> {
        let ready = |it: &&parish::Beginning| it.id == self.id && it.is_ready();
        parish::beginnings().iter().find(ready)
    }
}

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct Demo {
    name: String,
    about: String,
    args: Vec<String>,
}

impl Play {
    pub fn read() -> Result<Option<Self>> {
        let file = env::current_exe()?.with_file_name("play.json");
        if !file.is_file() {
            return Ok(None);
        }
        let mut it: Self = serde_json::from_slice(&fs::read(&file)?).context("play.json")?;
        it.folder = file.with_file_name(&it.folder);
        for begin in &mut it.begins {
            begin.picture = it.folder.join(&begin.picture);
        }
        it.begins.retain(|begin| begin.story().is_some());
        Ok(Some(it))
    }
}

/// A game that somebody has saved.
struct Saved {
    file: PathBuf,
    changed: SystemTime,
    label: String,
    value: String,
    /// Its day and its money can be read. Without them nobody can choose it.
    whole: bool,
}

/// The few things that the list tells of a saved village.
#[derive(Deserialize)]
struct Glance {
    now: Moment,
    man: Has,
}

#[derive(Deserialize)]
struct Has {
    purse: Purse,
}

fn money(farthings: u32) -> String {
    let (shillings, pence) = (farthings / 48, farthings % 48);
    let part = ["", "¼", "½", "¾"][pence as usize % 4];
    let pence = pence / 4;
    match (shillings, pence, part) {
        (0, 0, "") => "no money".into(),
        (0, 0, part) => format!("{part}d"),
        (0, _, _) => format!("{pence}{part}d"),
        _ => format!("{shillings}s {pence}{part}d"),
    }
}

fn ago(changed: SystemTime) -> String {
    let minutes = changed.elapsed().map_or(0, |t| t.as_secs() / 60);
    let some = |n: u64, what: &str| format!("{n} {what}{} ago", if n == 1 { "" } else { "s" });
    match minutes {
        0 => "just now".into(),
        1..60 => some(minutes, "minute"),
        60..1440 => some(minutes / 60, "hour"),
        _ => some(minutes / 1440, "day"),
    }
}

impl Saved {
    /// Nothing if there is no such file. A damaged one stands in the list too,
    /// so that nobody thinks it has vanished.
    fn read(file: PathBuf) -> Option<Self> {
        let changed = fs::metadata(&file).ok()?.modified().ok()?;
        let glance = fs::read(&file).ok();
        let glance = glance.and_then(|text| serde_json::from_slice::<Glance>(&text).ok());
        let glance = glance.filter(|it| it.now.is_sound());
        let whole = glance.is_some();
        let (label, value) = if let Some(it) = glance {
            let hour = it.now.hour();
            let clock = format!("{}:{:02}", hour as u32, (hour.fract() * 60.) as u32);
            let label = format!("{}, {clock}", it.now.day_name());
            (label, money(it.man.purse.sum()))
        } else {
            let name = file.file_name()?.to_string_lossy().into_owned();
            ("A game that cannot be read".into(), name)
        };
        Some(Self {
            file,
            changed,
            label,
            value: format!("{value}  ·  {}", ago(changed)),
            whole,
        })
    }

    /// Whether he can go on from it. If not, the error says to him which one it
    /// is and why. The file stays as it is.
    fn opens(&self) -> Result<()> {
        let (name, file) = (&self.label, self.file.display());
        ensure!(
            parish::hold(&self.file)?,
            "{name} is being played in another window. Close that one first."
        );
        let read = Kinds::read().and_then(|kinds| Parish::load(&self.file, &kinds));
        match read {
            Ok(it) => it.map(drop).with_context(|| {
                format!("{name} is no longer there. Somebody has taken away the file {file}")
            }),
            Err(reason) => {
                bail!("{name} cannot be read: {reason}. The file stays where it is: {file}")
            }
        }
    }

    /// All of them, the last one first, and behind them those that cannot be
    /// read. The first game lies in the folder itself, as it always did.
    fn all(folder: &Path) -> Vec<Self> {
        let more = fs::read_dir(folder.join("saves")).into_iter().flatten();
        let more = more.flatten().map(|entry| entry.path());
        let more = more.filter(|p| p.extension().is_some_and(|e| e == "json"));
        let mut all: Vec<_> = [folder.join("parish.json")]
            .into_iter()
            .chain(more)
            .filter_map(Self::read)
            .collect();
        all.sort_by_key(|it| (!it.whole, std::cmp::Reverse(it.changed)));
        all
    }

    /// A new game takes nobody's place, not even that of one which has begun in
    /// another window and is not saved yet.
    fn fresh(folder: &Path) -> Result<PathBuf> {
        for n in 1.. {
            let file = folder.join("saves").join(format!("{n:03}.json"));
            let free = || !file.exists() && !file.with_extension("unread").exists();
            if free() && parish::hold(&file)? && free() {
                return Ok(file);
            }
        }
        bail!("no number is left for a new game")
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Act {
    Continue,
    New,
    /// He begins there.
    Begin(usize),
    Open(Page),
    Load(usize),
    Demo(usize),
    Change(Setting),
    Defaults,
    Back,
    Quit,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Setting {
    Display,
    Size,
    Quality,
    Generation,
    Sensitivity,
    Invert,
    Volume,
}

/// Goes on by `by` in a list, and from the end to the beginning.
fn next<T: PartialEq + Copy>(all: &[T], now: T, by: i32) -> T {
    let at = all.iter().position(|it| *it == now).unwrap_or(0) as i32;
    all[(at + by).rem_euclid(all.len() as i32) as usize]
}

/// The pages and what is on them, without a window.
struct Pages {
    page: Page,
    focus: usize,
    /// The first saved game in sight.
    top: usize,
    saves: Vec<Saved>,
    demos: Vec<Demo>,
    begins: Vec<Begin>,
    settings: Preferences,
    grief: Option<String>,
}

impl Pages {
    fn new(demos: Vec<Demo>, saves: Vec<Saved>, settings: Preferences) -> Self {
        let mut it = Self {
            page: Page::Title,
            focus: 0,
            top: 0,
            saves,
            demos,
            begins: vec![],
            settings,
            grief: None,
        };
        it.open(Page::Title);
        it
    }

    fn open(&mut self, page: Page) {
        (self.page, self.top) = (page, 0);
        let lines = self.lines();
        self.focus = lines.iter().position(|(_, line)| line.enabled).unwrap_or(0);
    }

    fn lines(&self) -> Vec<(Act, Line)> {
        let line = |act, label: &str| (act, Line::new(label, ""));
        let back = line(Act::Back, "Back");
        match self.page {
            Page::Title => {
                let last = self.saves.first().filter(|it| it.whole);
                let some = last.is_some();
                let about = last.map_or(String::new(), |it| it.label.clone());
                vec![
                    (
                        Act::Continue,
                        Line::new("Continue", &about).enabled(some).sign("sunrise"),
                    ),
                    (Act::New, Line::new("New Game", "").sign("letter")),
                    (
                        Act::Open(Page::Load),
                        Line::new("Load Game", "")
                            .enabled(!self.saves.is_empty())
                            .sign("tally-bundle"),
                    ),
                    (
                        Act::Open(Page::Settings),
                        Line::new("Settings", "").sign("key"),
                    ),
                    (Act::Quit, Line::new("Quit", "").sign("night")),
                ]
            }
            Page::Load => (self.saves.iter().enumerate())
                .skip(self.top)
                .take(ROWS)
                .map(|(i, it)| {
                    let line = Line::new(&it.label, &it.value).enabled(it.whole);
                    (Act::Load(i), line)
                })
                .chain([back])
                .collect(),
            Page::Settings => {
                let p = self.settings;
                let (n, set) = (p.nvidia, Act::Change);
                let value = |setting, label, value: &str| (set(setting), Line::new(label, value));
                let quality = match n.reconstruction.quality {
                    ScaleMode::Quality => "Quality",
                    ScaleMode::Balanced => "Balanced",
                    ScaleMode::Performance => "Performance",
                    ScaleMode::UltraPerformance => "Ultra Performance",
                    ScaleMode::Dlaa => "DLAA",
                };
                let frames = match n.presentation.generation {
                    _ if p.automatic.presentation => "Automatic".to_owned(),
                    Generation::Off => "Off".to_owned(),
                    Generation::Dynamic => "Dynamic".to_owned(),
                    more => format!("{}x", more as u32),
                };
                let display = if p.fullscreen { "Fullscreen" } else { "Window" };
                let invert = if p.invert_y { "On" } else { "Off" };
                let size = format!("{} × {}", p.width, p.height);
                vec![
                    value(Setting::Display, "Display", display),
                    value(Setting::Size, "Resolution", &size),
                    value(Setting::Quality, "DLSS", quality),
                    value(Setting::Generation, "Frame Generation", &frames),
                    value(
                        Setting::Sensitivity,
                        "Mouse speed",
                        &format!("{}%", p.sensitivity),
                    ),
                    value(Setting::Invert, "Invert mouse up and down", invert),
                    value(Setting::Volume, "Volume", &format!("{}%", p.audio.master)),
                    line(Act::Defaults, "Restore defaults"),
                    (
                        Act::Open(Page::Dev),
                        Line::new("Dev", "Demo scenes").enabled(!self.demos.is_empty()),
                    ),
                    back,
                ]
            }
            Page::Begin => (self.begins.iter().enumerate())
                .filter_map(|(i, it)| {
                    let story = it.story()?;
                    Some((Act::Begin(i), Line::new(&story.town, &story.line)))
                })
                .collect(),
            Page::Dev => (self.demos.iter().enumerate())
                .map(|(i, it)| (Act::Demo(i), Line::new(&it.name, &it.about)))
                .chain([back])
                .collect(),
        }
    }

    fn view(&self) -> View {
        let broken = self.saves.iter().find(|it| !it.whole);
        let note = match (&self.grief, self.page, broken) {
            (Some(grief), ..) => grief.clone(),
            (_, Page::Title, Some(_)) => {
                "A saved game cannot be read. It stands at the end of the list under Load Game.".into()
            }
            (_, Page::Load, Some(it)) => {
                format!("A file that cannot be read stays where it is: {}", it.file.display())
            }
            (_, Page::Title, _) => "A new game never replaces one that you have saved.".into(),
            (_, Page::Settings, _) if pad::hints() => {
                "Use left and right to change a setting. Start opens more options in the game.".into()
            }
            (_, Page::Settings, _) => {
                "Click or use the left and right arrows. More graphics options are in the game's own menu, behind Esc.".into()
            }
            _ => String::new(),
        };
        View {
            page: self.page,
            lines: self.lines().into_iter().map(|(_, line)| line).collect(),
            focus: self.focus,
            note,
            loading: None,
            pictures: if self.page == Page::Begin {
                let all = self.begins.iter();
                all.map(|it| (it.picture.clone(), it.middle)).collect()
            } else {
                vec![]
            },
        }
    }

    fn step(&mut self, by: i32) {
        let lines = self.lines();
        if self.page == Page::Load {
            // The list goes on beyond the page, and the way back comes last.
            let (all, shown) = (self.saves.len(), lines.len() - 1);
            let mut at = self.top + self.focus;
            if self.focus == shown {
                at = all;
            }
            loop {
                at = (at as i32 + by).rem_euclid(all as i32 + 1) as usize;
                if self.saves.get(at).is_none_or(|it| it.whole) {
                    break;
                }
            }
            let last = all - shown;
            self.top = if at == all {
                last
            } else {
                self.top.clamp((at + 1).saturating_sub(shown), at)
            };
            self.focus = if at == all { shown } else { at - self.top };
            return;
        }
        let n = lines.len() as i32;
        let mut at = self.focus as i32;
        for _ in 0..n {
            at = (at + by).rem_euclid(n);
            if lines[at as usize].1.enabled {
                break;
            }
        }
        self.focus = at as usize;
    }

    fn turn_page(&mut self, by: i32) {
        if self.page == Page::Load {
            self.scroll(by * ROWS as i32);
            if !self.lines()[self.focus].1.enabled {
                self.step(by);
            }
        }
    }

    fn scroll(&mut self, by: i32) {
        if self.page == Page::Load {
            let most = self.saves.len().saturating_sub(ROWS) as i32;
            self.top = (self.top as i32 + by).clamp(0, most) as usize;
        } else {
            self.step(by);
        }
    }

    fn change(&mut self, setting: Setting, by: i32) {
        let p = &mut self.settings;
        let n = &mut p.nvidia;
        match setting {
            Setting::Display => p.fullscreen ^= true,
            Setting::Invert => p.invert_y ^= true,
            Setting::Size => {
                let now = [p.width, p.height];
                let mut all = SIZES.to_vec();
                if !all.contains(&now) {
                    all.push(now);
                    all.sort();
                }
                [p.width, p.height] = next(&all, now, by);
            }
            Setting::Quality => {
                use ScaleMode::*;
                let all = [UltraPerformance, Performance, Balanced, Quality, Dlaa];
                let quality = &mut n.reconstruction.quality;
                *quality = next(&all, *quality, by);
            }
            Setting::Generation => {
                use Generation::*;
                let it = &mut n.presentation;
                let open = &mut p.automatic.presentation;
                let all = [None, Some(Off)].into_iter();
                let all: Vec<_> = all.chain([X2, X3, X4, X5, X6].map(Some)).collect();
                let now = (!*open).then_some(it.generation);
                let Some(chosen) = next(&all, now, by) else {
                    (*it, *open) = (Default::default(), true);
                    return;
                };
                if std::mem::take(open) {
                    // It was on as well, and he does not turn that off here.
                    it.reflex = Reflex::On;
                }
                it.generation = chosen;
                if chosen != Off {
                    it.vsync = false;
                    if it.reflex == Reflex::Off {
                        it.reflex = Reflex::On;
                    }
                }
            }
            Setting::Sensitivity => {
                p.sensitivity = (i32::from(p.sensitivity) + 5 * by).clamp(25, 200) as u16;
            }
            Setting::Volume => {
                p.audio.master = (i32::from(p.audio.master) + 5 * by).clamp(0, 100) as u8;
            }
        }
    }
}

/// The way from the menu to the first picture of the game.
struct Loading {
    began: Instant,
    /// The sheet that he sees first (menu/art/loading.rs).
    first: usize,
    /// What was done, and after how many seconds.
    marks: BTreeMap<String, f32>,
    /// How far the last start was at each of them.
    pace: Pace,
    share: f32,
    folder: PathBuf,
    /// While the card gets the village nobody else can draw the page.
    window: isize,
    size: [u32; 2],
    drawer: thread::ThreadId,
}

/// So many seconds he sees one sheet.
const SHEET: f32 = 8.;

impl Loading {
    fn view(&self) -> View {
        let gone = (self.began.elapsed().as_secs_f32() / SHEET) as usize;
        View::loading(self.share, self.first + gone)
    }
}

static LOADING: Mutex<Option<Loading>> = Mutex::new(None);

/// The game says what it has done while it loads.
pub fn mark(stage: &impl std::fmt::Display) {
    let mut now = LOADING.lock().unwrap_or_else(|e| e.into_inner());
    let Some(it) = now.as_mut() else { return };
    let stage = stage.to_string();
    let at = it.began.elapsed().as_secs_f32();
    if stage == SHOWN {
        let share = |(k, t): (&String, &f32)| (k.clone(), t / at);
        let pace = Pace(it.marks.iter().map(share).collect());
        if let Ok(text) = serde_json::to_vec(&pace) {
            let _ = fs::write(it.folder.join("loading.json"), text);
        }
        *now = None;
        return;
    }
    let share = it.pace.0.get(&stage).copied().unwrap_or(0.);
    it.marks.entry(stage).or_insert(at);
    if share > it.share + 0.004 {
        it.share = share;
        #[cfg(windows)]
        if it.window != 0 && thread::current().id() == it.drawer {
            let view = it.view();
            if let Ok(pixels) = view.paint(it.size) {
                screen::draw(it.window, &pixels, it.size);
            }
        }
    }
}

/// The game ends and could not be saved. Whoever has come from here has no
/// console and hears it now, while the window is still there. False if he has
/// not come from here.
pub fn mourns(reason: &anyhow::Error) -> bool {
    let text = format!(
        "The game could not be saved. What has happened since it was saved last is lost.\n\n{reason:#}"
    );
    eprintln!("{text}");
    let called = env::var_os(CALLED).is_some();
    #[cfg(windows)]
    if called {
        screen::tell(&text);
    }
    called
}

/// Opens the menu anew, over the game that ends.
pub fn again() {
    let Ok(program) = env::current_exe() else {
        return;
    };
    let Ok(_menu) = Command::new(program).spawn() else {
        return;
    };
    #[cfg(windows)]
    screen::let_forward(_menu.id());
    thread::sleep(Duration::from_millis(700));
}

/// Another number for each start.
fn any() -> usize {
    let now = SystemTime::now().duration_since(SystemTime::UNIX_EPOCH);
    now.map_or(0, |it| it.as_secs() as usize)
}

/// How far the last start was at each mark, up to one.
#[derive(Clone, Default, Serialize, Deserialize)]
struct Pace(BTreeMap<String, f32>);

struct App {
    play: Play,
    folder: PathBuf,
    pages: Pages,
    pad: pad::Pad,
    window: Option<Window>,
    pointer: [f64; 2],
    /// The village, while it is read from the disk.
    reads: Option<JoinHandle<Result<(Options, Scene)>>>,
    pace: Pace,
    game: Option<viewer::App>,
}

impl App {
    fn start(&mut self, args: &[String]) -> Result<()> {
        self.pages.grief = None;
        *LOADING.lock().unwrap_or_else(|e| e.into_inner()) = Some(Loading {
            began: Instant::now(),
            first: any(),
            marks: BTreeMap::new(),
            pace: self.pace.clone(),
            share: 0.,
            folder: self.folder.clone(),
            window: 0,
            size: [0; 2],
            drawer: thread::current().id(),
        });
        let mut args = args.to_vec();
        if args.first().is_some_and(|a| a == "--showroom") {
            args = crate::showroom(args);
        }
        let settings = self.pages.settings;
        let read = move || {
            let mut o = Options::parse(args.into_iter())?;
            o.go_on_where_saved()?;
            // The display and all else are as he sees them in the menu.
            o.restore_display = true;
            o.menu = Some(settings);
            crate::load_mark("options");
            let scene = crate::read_scene(&o)?;
            Ok((o, scene))
        };
        let name = "village".to_owned();
        self.reads = Some(thread::Builder::new().name(name).spawn(read)?);
        Ok(())
    }

    /// He goes on with a saved game, or hears on this page why he cannot.
    fn goes_on(&mut self, i: usize) -> Result<()> {
        let Some(it) = self.pages.saves.get(i).filter(|it| it.whole) else {
            return Ok(());
        };
        let file = it.file.clone();
        if let Err(reason) = it.opens() {
            parish::let_go();
            self.pages.grief = Some(format!("{reason:#}"));
            return Ok(());
        }
        self.village(&file)
    }

    fn village(&mut self, file: &Path) -> Result<()> {
        let mut args = self.play.village.clone();
        args.extend(["--live-state".into(), file.to_string_lossy().into_owned()]);
        self.start(&args)
    }

    /// A new game begins there. It is saved at once, so that it goes on there
    /// like any other.
    fn begin(&mut self, i: usize) -> Result<()> {
        let file = Saved::fresh(&self.folder)?;
        let begin = self.pages.begins.get(i).cloned();
        let story = begin.as_ref().and_then(Begin::story);
        let story = story.or(parish::beginnings().first());
        // What is before it is played first, if this start can show the place.
        let args = begin.as_ref().map_or(&self.play.village, |it| {
            if it.args.is_empty() {
                &self.play.village
            } else {
                &it.args
            }
        });
        let shows = |place: Place| {
            args.windows(2)
                .any(|it| it[0] == "--place" && Place::of(&it[1]) == Some(place))
        };
        let before = story.and_then(parish::Beginning::before);
        let before = before.filter(|(_, place)| shows(*place)).map(|(it, _)| it);
        let story = before.or(story);
        let kinds = Kinds::read()?;
        if let Some(parish) = story.and_then(|it| Parish::begins(&kinds, it)) {
            parish.save(&file)?;
        }
        match begin.filter(|it| !it.args.is_empty()) {
            Some(it) => {
                let state = ["--live-state".into(), file.to_string_lossy().into_owned()];
                self.start(&[it.args, state.into()].concat())
            }
            None => self.village(&file),
        }
    }

    fn act(&mut self, act: Act, by: i32, el: &ActiveEventLoop) -> Result<()> {
        let pages = &mut self.pages;
        match act {
            Act::Continue => return self.goes_on(0),
            Act::Load(i) => return self.goes_on(i),
            // With only one beginning there is nothing to choose.
            Act::New if pages.begins.len() > 1 => pages.open(Page::Begin),
            Act::New => return self.begin(0),
            Act::Begin(i) => return self.begin(i),
            Act::Demo(i) => {
                let args = pages.demos[i].args.clone();
                return self.start(&args);
            }
            Act::Open(page) => pages.open(page),
            Act::Change(setting) => {
                pages.change(setting, by);
                pages.settings.save()?;
                if setting == Setting::Display {
                    self.fit();
                }
            }
            Act::Defaults => {
                let (w, h) = (pages.settings.width, pages.settings.height);
                let upscaler = pages.settings.upscaler;
                pages.settings = Preferences::new(w, h, true, upscaler);
                pages.settings.save()?;
                self.fit();
            }
            Act::Back => self.back(el),
            Act::Quit => el.exit(),
        }
        Ok(())
    }

    fn fit(&self) {
        let full = (self.pages.settings.fullscreen).then_some(Fullscreen::Borderless(None));
        if let Some(window) = &self.window {
            window.set_fullscreen(full);
        }
    }

    fn back(&mut self, el: &ActiveEventLoop) {
        match self.pages.page {
            Page::Title => el.exit(),
            Page::Dev => self.pages.open(Page::Settings),
            _ => self.pages.open(Page::Title),
        }
    }

    fn choose(&mut self, by: i32, el: &ActiveEventLoop) {
        let lines = self.pages.lines();
        let Some((act, _)) = lines.get(self.pages.focus).filter(|(_, l)| l.enabled) else {
            return;
        };
        if let Err(reason) = self.act(*act, by, el) {
            self.pages.grief = Some(format!("That did not work: {reason:#}"));
        }
    }

    fn controller(&mut self, el: &ActiveEventLoop) {
        let mut redraw = false;
        loop {
            let change = self.pad.next();
            let at = change.map_or_else(Instant::now, |c| c.at);
            if let Some([x, y]) = self.pad.direction(at) {
                if y != 0 || self.pages.page == Page::Begin {
                    self.pages.step(if y != 0 { y } else { x });
                } else if matches!(
                    self.pages.lines().get(self.pages.focus),
                    Some((Act::Change(_), _))
                ) {
                    self.choose(x, el);
                }
                redraw = true;
            }
            let Some(change) = change else { break };
            if change.pressed(pad::B) {
                self.back(el);
            } else if change.pressed(pad::A | pad::START) {
                self.choose(1, el);
            } else if change.pressed(pad::LB | pad::RB) {
                self.pages
                    .turn_page(if change.pressed(pad::RB) { 1 } else { -1 });
            } else {
                continue;
            }
            redraw = true;
            if self.reads.is_some() || el.exiting() {
                break;
            }
        }
        if redraw && let Some(window) = &self.window {
            window.request_redraw();
        }
    }

    fn under(&self) -> Option<usize> {
        let size = self.window.as_ref()?.inner_size();
        self.pages
            .view()
            .under([size.width, size.height], self.pointer)
    }

    /// He has put the window away. The card has nothing to draw into until he
    /// comes back.
    fn is_away(&self) -> bool {
        let size = self.window.as_ref().map(Window::inner_size);
        size.is_some_and(|size| size.width == 0 || size.height == 0)
    }

    /// Once the village is read the game takes over the window.
    fn watch(&mut self, el: &ActiveEventLoop) -> Result<()> {
        if !self.reads.as_ref().is_some_and(JoinHandle::is_finished) || self.is_away() {
            return Ok(());
        }
        let read = self.reads.take().context("a village")?.join();
        let read = read.unwrap_or_else(|_| bail!("reading the village has stopped"));
        let (o, scene) = match read {
            Ok(both) => both,
            Err(reason) => {
                *LOADING.lock().unwrap_or_else(|e| e.into_inner()) = None;
                parish::let_go();
                self.pages.open(Page::Title);
                return Err(reason);
            }
        };
        let window = self.window.take().context("the window")?;
        #[cfg(windows)]
        if let Some(it) = &mut *LOADING.lock().unwrap_or_else(|e| e.into_inner()) {
            let size = window.inner_size();
            it.window = screen::handle(&window).unwrap_or(0);
            it.size = [size.width, size.height];
        }
        viewer::priority::goes_first();
        let game = self.game.insert(viewer::App::new(o, scene, Some(window)));
        game.resumed(el);
        Ok(())
    }
}

impl ApplicationHandler for App {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        if self.window.is_some() || self.game.is_some() {
            return;
        }
        let p = self.pages.settings;
        let screen = el.primary_monitor().map(|m| m.size());
        let screen = screen.unwrap_or(PhysicalSize::new(1920, 1080));
        // A window may not be larger than the desktop.
        let scale = (0.96 * f64::from(screen.width) / f64::from(p.width))
            .min(0.90 * f64::from(screen.height) / f64::from(p.height))
            .min(1.);
        let [w, h] = [p.width, p.height].map(|n| (f64::from(n) * scale).round() as u32);
        let look = Window::default_attributes()
            .with_title("EnglandRPG")
            .with_inner_size(PhysicalSize::new(w, h))
            .with_fullscreen(p.fullscreen.then_some(Fullscreen::Borderless(None)));
        match el.create_window(viewer::place::open(look, el)) {
            Ok(window) => self.window = Some(window),
            Err(reason) => {
                eprintln!("No window for the menu: {reason}");
                el.exit();
            }
        }
    }

    fn device_event(&mut self, el: &ActiveEventLoop, id: DeviceId, event: DeviceEvent) {
        if let Some(game) = &mut self.game {
            game.device_event(el, id, event);
        }
    }

    fn exiting(&mut self, el: &ActiveEventLoop) {
        if let Some(game) = &mut self.game {
            game.exiting(el);
        } else if let Some(window) = &self.window {
            let _ = viewer::place::keep(window);
        }
    }

    fn window_event(&mut self, el: &ActiveEventLoop, id: WindowId, event: WindowEvent) {
        if let Some(game) = &mut self.game {
            game.window_event(el, id, event);
            return;
        }
        let busy = self.reads.is_some();
        match event {
            WindowEvent::RedrawRequested => {
                let loads = || {
                    let now = LOADING.lock().unwrap_or_else(|e| e.into_inner());
                    now.as_ref().map_or(View::loading(0., 0), Loading::view)
                };
                let view = if busy { loads() } else { self.pages.view() };
                if let Some(window) = &self.window {
                    let size = window.inner_size();
                    if size.width > 0
                        && size.height > 0
                        && let Ok(pixels) = view.paint([size.width, size.height])
                    {
                        #[cfg(windows)]
                        screen::show(window, &pixels, [size.width, size.height]);
                        #[cfg(not(windows))]
                        let _ = pixels;
                    }
                }
                return;
            }
            WindowEvent::CloseRequested => el.exit(),
            WindowEvent::Resized(_) => {}
            WindowEvent::Focused(_) => self.pad.reset(),
            _ if busy => return,
            WindowEvent::CursorMoved { position, .. } => {
                pad::mouse((position.x - self.pointer[0], position.y - self.pointer[1]));
                self.pointer = [position.x, position.y];
                let Some(at) = self.under() else { return };
                if at == self.pages.focus || !self.pages.lines()[at].1.enabled {
                    return;
                }
                self.pages.focus = at;
            }
            WindowEvent::MouseWheel { delta, .. } => {
                pad::keyboard();
                let up = match delta {
                    MouseScrollDelta::LineDelta(_, y) => y,
                    MouseScrollDelta::PixelDelta(p) => p.y as f32,
                };
                self.pages.scroll(if up > 0. { -1 } else { 1 });
            }
            WindowEvent::MouseInput {
                state: ElementState::Pressed,
                button,
                ..
            } => {
                pad::keyboard();
                let by = match button {
                    MouseButton::Left => 1,
                    MouseButton::Right => -1,
                    _ => return,
                };
                let Some(at) = self.under() else { return };
                self.pages.focus = at;
                let sets = matches!(self.pages.lines()[at].0, Act::Change(_));
                if by > 0 || sets {
                    self.choose(by, el);
                }
            }
            WindowEvent::KeyboardInput { event, .. } if event.state.is_pressed() => {
                pad::keyboard();
                let PhysicalKey::Code(key) = event.physical_key else {
                    return;
                };
                let at = self.pages.focus;
                let sets = matches!(self.pages.lines().get(at), Some((Act::Change(_), _)));
                match key {
                    K::ArrowUp | K::KeyW => self.pages.step(-1),
                    K::ArrowDown | K::KeyS => self.pages.step(1),
                    K::ArrowLeft | K::KeyA if self.pages.page == Page::Begin => self.pages.step(-1),
                    K::ArrowRight | K::KeyD if self.pages.page == Page::Begin => self.pages.step(1),
                    K::ArrowLeft | K::KeyA if sets => self.choose(-1, el),
                    K::ArrowRight | K::KeyD if sets => self.choose(1, el),
                    K::Enter | K::NumpadEnter | K::Space if !event.repeat => self.choose(1, el),
                    K::Escape if !event.repeat => self.back(el),
                    _ => return,
                }
            }
            _ => return,
        }
        if let Some(window) = &self.window {
            window.request_redraw();
        }
    }

    fn about_to_wait(&mut self, el: &ActiveEventLoop) {
        if let Some(game) = &mut self.game {
            game.about_to_wait(el);
            return;
        }
        if let Err(reason) = self.watch(el) {
            self.pages.grief = Some(format!("That did not work: {reason:#}"));
        }
        if self.game.is_some() {
            return;
        }
        let flow = if self.reads.is_some() {
            if let Some(window) = &self.window {
                window.request_redraw();
            }
            ControlFlow::WaitUntil(Instant::now() + Duration::from_millis(60))
        } else if self.window.as_ref().is_some_and(Window::has_focus) {
            self.controller(el);
            let delay = if self.pad.connected { 16 } else { 200 };
            ControlFlow::WaitUntil(Instant::now() + Duration::from_millis(delay))
        } else {
            ControlFlow::Wait
        };
        el.set_control_flow(if el.exiting() {
            ControlFlow::Poll
        } else {
            flow
        });
    }
}

pub fn run(play: Play) -> Result<()> {
    let folder = preferences::folder()?;
    // No other thread is there yet that could read them.
    for (name, value) in play.env.iter().map(|(k, v)| (k.as_str(), v)) {
        unsafe { env::set_var(name, value) };
    }
    unsafe { env::set_var(CALLED, "1") };
    env::set_current_dir(&play.folder).context("the folder of the game")?;
    #[cfg(windows)]
    screen::never_ghost();
    let (settings, grief) = match Preferences::load() {
        Ok(settings) => (settings, None),
        Err(reason) => {
            eprintln!("Ignoring unreadable settings. {reason:#}");
            let told = "Your settings could not be read, so these are new ones";
            (None, Some(told.to_owned()))
        }
    };
    let settings =
        settings.unwrap_or_else(|| Preferences::new(1920, 1080, true, Default::default()));
    let pace = fs::read(folder.join("loading.json")).ok();
    let pace = pace.and_then(|text| serde_json::from_slice(&text).ok());
    let mut app = App {
        pages: Pages {
            begins: play.begins.clone(),
            grief,
            ..Pages::new(play.demos.clone(), Saved::all(&folder), settings)
        },
        pad: pad::Pad::new(),
        play,
        folder,
        window: None,
        pointer: [0.; 2],
        reads: None,
        pace: pace.unwrap_or_default(),
        game: None,
    };
    let mut builder = EventLoop::builder();
    #[cfg(streamline)]
    crate::nvidia::presentation::listen(&mut builder);
    builder.build()?.run_app(&mut app)?;
    match app.game.and_then(|mut game| game.err.take()) {
        Some(reason) => Err(reason),
        None => Ok(()),
    }
}

#[cfg(windows)]
pub mod screen {
    use std::{ffi::c_void, os::windows::io::AsRawHandle, ptr::null_mut};
    use winit::{
        raw_window_handle::{HasWindowHandle, RawWindowHandle},
        window::Window,
    };

    #[repr(C)]
    struct Header {
        size: u32,
        width: i32,
        height: i32,
        planes: u16,
        bits: u16,
        rest: [u32; 6],
    }

    #[link(name = "user32")]
    unsafe extern "system" {
        fn GetDC(window: *mut c_void) -> *mut c_void;
        fn ReleaseDC(window: *mut c_void, dc: *mut c_void) -> i32;
        fn DisableProcessWindowsGhosting();
        fn AllowSetForegroundWindow(process: u32) -> i32;
        fn MessageBoxW(owner: *mut c_void, text: *const u16, title: *const u16, kind: u32) -> i32;
    }
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn AttachConsole(process: u32) -> i32;
    }
    #[link(name = "gdi32")]
    unsafe extern "system" {
        fn SetDIBitsToDevice(
            dc: *mut c_void,
            x: i32,
            y: i32,
            w: u32,
            h: u32,
            from_x: i32,
            from_y: i32,
            start: u32,
            lines: u32,
            bits: *const c_void,
            info: *const Header,
            usage: u32,
        ) -> i32;
    }

    /// The new window of that program may come to the front.
    pub fn let_forward(process: u32) {
        unsafe { AllowSetForegroundWindow(process) };
    }

    /// While the card gets the village the window stands still for some
    /// seconds. Windows shall not call that dead.
    pub fn never_ghost() {
        unsafe { DisableProcessWindowsGhosting() };
    }

    /// Whoever starts the game from a console reads there what it says. A
    /// program with a window of its own has to ask for that. Where its output
    /// already goes into a file or to another program it stays so.
    pub fn join_console() {
        const PARENT: u32 = u32::MAX;
        unsafe { AttachConsole(PARENT) };
    }

    /// Whether anybody can read what goes to the error output.
    pub fn is_heard() -> bool {
        let out = std::io::stderr().as_raw_handle();
        !out.is_null() && out as isize != -1
    }

    /// Says what went wrong to somebody who has no console.
    pub fn tell(text: &str) {
        let wide = |s: &str| s.encode_utf16().chain([0]).collect::<Vec<u16>>();
        let (text, title) = (wide(text), wide("EnglandRPG"));
        unsafe { MessageBoxW(null_mut(), text.as_ptr(), title.as_ptr(), 0x10) };
    }

    pub fn handle(window: &Window) -> Option<isize> {
        match window.window_handle().ok()?.as_raw() {
            RawWindowHandle::Win32(handle) => Some(handle.hwnd.get()),
            _ => None,
        }
    }

    pub fn show(window: &Window, pixels: &[[u8; 4]], size: [u32; 2]) {
        if let Some(window) = handle(window) {
            draw(window, pixels, size);
        }
    }

    /// `pixels` are blue, green, red and nothing, from the top row down.
    pub fn draw(window: isize, pixels: &[[u8; 4]], [w, h]: [u32; 2]) {
        assert_eq!(pixels.len(), (w * h) as usize);
        let owner = window as *mut c_void;
        let info = Header {
            size: 40,
            width: w as i32,
            height: -(h as i32),
            planes: 1,
            bits: 32,
            rest: [0; 6],
        };
        unsafe {
            let dc = GetDC(owner);
            let bits = pixels.as_ptr().cast();
            SetDIBitsToDevice(dc, 0, 0, w, h, 0, 0, 0, h, bits, &info, 0);
            ReleaseDC(owner, dc);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn pages() -> Pages {
        let saved = |n: u64| Saved {
            file: format!("{n}.json").into(),
            changed: SystemTime::now() - Duration::from_secs(4000 * n),
            label: format!("Monday the {}th of September, 9:49", 11 + n),
            value: format!("{}  ·  {n} hours ago", money(30 + 17 * n as u32)),
            whole: true,
        };
        let demo = |name: &str| Demo {
            name: name.into(),
            about: "Two men with swords".into(),
            args: vec![],
        };
        let settings = Preferences::new(2560, 1440, true, Default::default());
        Pages::new(
            vec![demo("Fight in the village")],
            (1..11).map(saved).collect(),
            settings,
        )
    }

    #[test]
    fn without_a_saved_game_he_begins_with_a_new_one() {
        let it = Pages::new(vec![], vec![], pages().settings);
        assert_eq!(it.lines()[it.focus].0, Act::New);
        assert!(!it.lines()[0].1.enabled);
        assert_eq!(pages().focus, 0);
    }

    #[test]
    fn controller_pages_past_a_broken_save() {
        let mut it = pages();
        it.saves[3].whole = false;
        it.open(Page::Load);
        it.turn_page(1);
        assert_eq!(it.lines()[it.focus].0, Act::Load(4));
        it.turn_page(-1);
        assert_eq!(it.top, 0);
        assert!(it.lines()[it.focus].1.enabled);
    }

    #[test]
    fn he_chooses_where_it_begins_and_goes_back() {
        let begin = |id: &str| Begin {
            id: id.into(),
            picture: PathBuf::from("no such picture.png"),
            middle: 0.5,
            args: vec![],
        };
        let mut it = pages();
        it.begins = ["wharram", "york"].map(begin).into();
        assert!(it.begins.iter().all(|it| it.story().is_some()));
        // Nobody can begin in a place that is not there.
        assert!(begin("atlantis").story().is_none());
        it.open(Page::Begin);
        let acts = |it: &Pages| {
            it.lines()
                .into_iter()
                .map(|(act, _)| act)
                .collect::<Vec<_>>()
        };
        assert_eq!(acts(&it), [Act::Begin(0), Act::Begin(1)]);
        it.step(1);
        assert_eq!(it.focus, 1);
        it.step(1);
        assert_eq!(it.focus, 0);
        // Each picture is as high as the window, and the one before him wider.
        let view = it.view();
        assert_eq!(view.lines[0].label, "Wharram Percy");
        for size in [[1280, 720], [2560, 1440], [3440, 1440]] {
            let [w, h] = size.map(f64::from);
            assert_eq!(view.under(size, [0.1 * w, 0.5 * h]), Some(0));
            assert_eq!(view.under(size, [0.95 * w, 0.1 * h]), Some(1));
            assert_eq!(view.under(size, [0.55 * w, 0.9 * h]), Some(0));
            assert_eq!(
                view.paint(size).unwrap().len(),
                (size[0] * size[1]) as usize
            );
        }
        // With pictures of the places in that folder one can see the page.
        if let Some(folder) = env::var_os("TITLE_PICTURES") {
            for begin in &mut it.begins {
                begin.picture = Path::new(&folder).join(format!("{}.png", begin.id));
            }
            for (i, name) in ["Begin-first", "Begin-second"].into_iter().enumerate() {
                it.focus = i;
                draw(&it.view(), [1920, 1080], name);
            }
        }
    }

    #[test]
    fn he_reaches_every_saved_game_and_the_way_back() {
        let mut it = pages();
        it.open(Page::Load);
        let mut seen = vec![];
        for _ in 0..11 {
            seen.push(it.lines()[it.focus].0);
            it.step(1);
        }
        assert!((0..10).all(|i| seen.contains(&Act::Load(i))));
        assert_eq!(seen[10], Act::Back);
        // And up again.
        for i in [Act::Back].into_iter().chain((0..10).rev().map(Act::Load)) {
            it.step(-1);
            assert_eq!(it.lines()[it.focus].0, i);
        }
        // Those that cannot be read are there, and he goes past them.
        for broken in &mut it.saves[8..] {
            broken.whole = false;
        }
        for i in (1..8).map(Act::Load).chain([Act::Back]) {
            it.step(1);
            assert_eq!(it.lines()[it.focus].0, i);
        }
        let lines = it.lines();
        assert_eq!(lines[ROWS - 1].0, Act::Load(9));
        assert!(!lines[ROWS - 1].1.enabled && !lines[ROWS - 2].1.enabled);
        it.step(1);
        assert_eq!(it.lines()[it.focus].0, Act::Load(0));
    }

    /// Only games that cannot be read are left. He can look at the list.
    #[test]
    fn a_game_that_cannot_be_read_stands_in_the_list_and_cannot_be_chosen() {
        let mut it = pages();
        it.saves.truncate(2);
        it.saves.iter_mut().for_each(|saved| saved.whole = false);
        it.open(Page::Title);
        assert!(!it.lines()[0].1.enabled && it.lines()[2].1.enabled);
        assert!(it.view().note.starts_with("A saved game cannot be read."));
        it.open(Page::Load);
        for _ in 0..3 {
            assert_eq!(it.lines()[it.focus].0, Act::Back);
            it.step(1);
        }
        assert!(it.view().note.ends_with("1.json"));
    }

    #[test]
    fn he_hears_on_the_title_page_which_game_he_cannot_open_and_why() -> Result<()> {
        let folder = env::temp_dir().join(format!("england-opens-{}", std::process::id()));
        let file = Saved::fresh(&folder)?;
        let village = Parish::begin(&Kinds::read()?, &["linen-shirt".to_owned()]);
        village.save(&file)?;
        parish::let_go();
        let day = "Tuesday the 5th of September, 5:00";
        let why = || Saved::all(&folder)[0].opens().unwrap_err().to_string();
        assert!(Saved::all(&folder)[0].opens().is_ok());
        parish::let_go();
        // Another program plays it, or has written it.
        let other = fs::File::create(file.with_extension("lock"))?;
        other.try_lock()?;
        assert_eq!(
            why(),
            format!("{day} is being played in another window. Close that one first.")
        );
        drop(other);
        let text = fs::read_to_string(&file)?;
        let newer = text.replacen('{', "{ \"weather\": 3,", 1);
        fs::write(&file, &newer)?;
        let said = why();
        assert!(said.starts_with(&format!(
            "{day} cannot be read: it seems to come from a newer"
        )));
        assert!(said.ends_with("001.json") && fs::read_to_string(&file)? == newer);
        parish::let_go();
        fs::remove_dir_all(&folder)?;
        Ok(())
    }

    #[test]
    fn a_new_game_takes_nobodys_place() -> Result<()> {
        let folder = env::temp_dir().join(format!("england-title-{}", std::process::id()));
        let first = Saved::fresh(&folder)?;
        fs::write(&first, "{}")?;
        // The next one has begun in another window and is not saved yet.
        let other = fs::File::create(first.with_file_name("002.lock"))?;
        other.try_lock()?;
        let second = Saved::fresh(&folder)?;
        assert!(second.ends_with("003.json") && !second.exists());
        // What the game writes itself is there, also from the time before.
        let village = Parish::begin(&Kinds::read()?, &["linen-shirt".to_owned()]);
        village.save(&folder.join("parish.json"))?;
        village.save(&second)?;
        let all = Saved::all(&folder);
        assert_eq!(all.len(), 3);
        assert!(all[0].label.starts_with("Tuesday the 5th of September"));
        // The one that cannot be read is there too, behind the others.
        assert!(all[0].whole && all[1].whole && !all[2].whole);
        assert!(all[2].value.starts_with("001.json"));
        parish::let_go();
        drop(other);
        fs::remove_dir_all(&folder)?;
        Ok(())
    }

    #[test]
    fn every_setting_goes_round_and_stays_sound() {
        let mut it = pages();
        use Setting::*;
        for setting in [
            Display,
            Size,
            Quality,
            Generation,
            Sensitivity,
            Invert,
            Volume,
        ] {
            for by in [1, 1, 1, -1, 1, 1, 1, 1] {
                it.change(setting, by);
                it.settings.nvidia.presentation.validate().unwrap();
                assert!(Preferences::supports_size(
                    it.settings.width,
                    it.settings.height
                ));
            }
        }
    }

    /// It runs by itself, for a program gets only one loop of events.
    #[cfg(windows)]
    #[test]
    #[ignore = "makes a hidden window"]
    fn the_game_waits_for_a_window_that_was_put_away() {
        use winit::platform::windows::EventLoopBuilderExtWindows;

        struct Probe(App, bool);
        impl ApplicationHandler for Probe {
            fn resumed(&mut self, el: &ActiveEventLoop) {
                let Self(app, checked) = self;
                let look = Window::default_attributes().with_visible(false);
                let window = el.create_window(look.with_active(false)).unwrap();
                let read = thread::spawn(|| bail!("the village was read"));
                while !read.is_finished() {
                    thread::yield_now();
                }
                window.set_minimized(true);
                (app.window, app.reads) = (Some(window), Some(read));
                assert!(app.watch(el).is_ok() && app.reads.is_some());
                app.window.as_ref().unwrap().set_minimized(false);
                assert!(app.watch(el).is_err() && app.reads.is_none());
                *checked = true;
                el.exit();
            }

            fn window_event(&mut self, _: &ActiveEventLoop, _: WindowId, _: WindowEvent) {}
        }
        let app = App {
            play: Play {
                folder: PathBuf::new(),
                env: BTreeMap::new(),
                village: vec![],
                demos: vec![],
                begins: vec![],
            },
            folder: PathBuf::new(),
            pages: pages(),
            pad: pad::Pad::default(),
            window: None,
            pointer: [0.; 2],
            reads: None,
            pace: Pace::default(),
            game: None,
        };
        let events = EventLoop::builder().with_any_thread(true).build().unwrap();
        let mut probe = Probe(app, false);
        events.run_app(&mut probe).unwrap();
        assert!(probe.1);
    }

    #[test]
    fn frame_generation_stays_open_until_its_own_line_is_changed() {
        let mut it = pages();
        it.open(Page::Settings);
        let frames = |it: &Pages| {
            let lines = it.lines().into_iter();
            let mut lines = lines.filter(|(act, _)| *act == Act::Change(Setting::Generation));
            lines.next().unwrap().1.value
        };
        let open = it.settings.automatic;
        assert!(open.presentation && open.neural);
        for setting in [Setting::Volume, Setting::Size, Setting::Quality] {
            it.change(setting, 1);
        }
        assert_eq!(it.settings.automatic, open);
        assert_eq!(frames(&it), "Automatic");
        // His own choice says nothing about Neural Rendering.
        it.change(Setting::Generation, -1);
        assert_eq!(frames(&it), "6x");
        assert!(!it.settings.automatic.presentation && it.settings.automatic.neural);
        it.change(Setting::Generation, 1);
        assert_eq!(it.settings.automatic, open);
        it.change(Setting::Generation, 1);
        assert_eq!(frames(&it), "Off");
        assert_eq!(it.settings.nvidia.presentation.reflex, Reflex::On);
    }

    /// Every line is under the pointer where it is drawn. TITLE_PICTURES
    /// names a folder for pictures of all pages.
    #[test]
    fn the_pages_can_be_seen_and_pointed_at() {
        for size in [[2560, 1440], [1280, 720], [640, 360]] {
            let mut it = pages();
            for page in [Page::Title, Page::Load, Page::Settings, Page::Dev] {
                it.open(page);
                let view = it.view();
                let found: Vec<_> = (0..size[1])
                    .filter_map(|y| view.under(size, [0.1 * f64::from(size[0]), f64::from(y)]))
                    .collect();
                for i in 0..view.lines.len() {
                    assert!(found.contains(&i), "{page:?} {i} at {size:?}");
                }
                draw(&view, size, &format!("{page:?}"));
            }
            it.open(Page::Title);
            for turn in 0..if size[0] == 1280 { 13 } else { 2 } {
                draw(
                    &View::loading(0.4, turn),
                    size,
                    &format!("Loading-{turn:02}"),
                );
            }
        }
    }

    fn draw(view: &View, [w, h]: [u32; 2], name: &str) {
        let pixels = view.paint([w, h]).unwrap();
        assert_eq!(pixels.len(), (w * h) as usize);
        let Some(folder) = env::var_os("TITLE_PICTURES") else {
            return;
        };
        let file = PathBuf::from(folder).join(format!("{name}-{w}.png"));
        let mut png = png::Encoder::new(fs::File::create(file).unwrap(), w, h);
        png.set_color(png::ColorType::Rgb);
        let rgb: Vec<u8> = pixels.iter().flat_map(|&[b, g, r, _]| [r, g, b]).collect();
        let mut png = png.write_header().unwrap();
        png.write_image_data(&rgb).unwrap();
    }
}
