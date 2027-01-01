//! The paint list and hit testing share one set of logical rectangles.
//! Only a changed page, selection or confirmation timer needs rasterizing.
use crate::{nvidia::Capabilities, viewer::preferences::Preferences};
mod fight;
mod graphics;
mod keys;
mod neural;
mod pack;
mod scale;
pub use fight::{Edit as FightEdit, Man, Pair, Part, Sheet};
pub use graphics::Graphics;
pub use neural::{Edit as NeuralEdit, Editor, Field};
pub use pack::{
    COINS, ROWS as PACK_ROWS, Row as PackRow, Shelf, Stage as PackStage, Stock, View as PackView,
};
mod art;
pub mod book;
mod chart;
pub use book::{Picture, Sign, Wears};
pub use chart::Chart;
#[cfg(test)]
mod tests;
pub use art::{Line, TitlePage, View, raster};
#[cfg(test)]
pub use {book::width, keys::named};

pub const TRIAL_SECS: u8 = 15;
const WIDTH: i32 = 520;
const HEIGHT: i32 = 640;
/// The leaf round that (assets/book/menu.png), and how far its edge is away.
const LEAF: [f32; 2] = [620., 775.];
const MARGIN: [f32; 2] = [50., 67.5];
pub const BYTES: u64 = (WIDTH * HEIGHT * 4 * 4) as u64;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[expect(
    clippy::large_enum_variant,
    reason = "there is one of them at a time, and a map is a few hundred bytes"
)]
pub enum Page {
    Pause,
    Options,
    Keys,
    Audio,
    Resolution,
    Upscaler,
    Graphics(Graphics),
    Neural(Editor),
    Fight(Sheet),
    Pack(PackView),
    /// The map, over the whole picture. It knows itself what lies under the
    /// pointer.
    Map(Chart),
    Viewpoints,
    Weather,
    Scene,
    Confirm,
    Quit,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Bus {
    Master,
    Rain,
    Steps,
    Music,
}

impl Bus {
    fn adjust(self, levels: &mut crate::sound::Levels) -> &mut u8 {
        match self {
            Self::Master => &mut levels.master,
            Self::Rain => &mut levels.rain,
            Self::Steps => &mut levels.steps,
            Self::Music => &mut levels.music,
        }
    }

    pub fn change(self, levels: &mut crate::sound::Levels, delta: i8) {
        let value = self.adjust(levels);
        *value = value.saturating_add_signed(delta).min(100);
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Control {
    Motion,
    Wind,
    Power,
    Camera,
    Follow,
    Home,
    KeyLight,
    FillLight,
    Fire,
    Prop,
    Shake,
    Shutter,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[expect(
    clippy::large_enum_variant,
    reason = "there is one of them at a time, and a map is a few hundred bytes"
)]
pub enum Action {
    Resume,
    Back,
    Quit,
    /// Leaves the game for the start menu.
    Title,
    Open(Page),
    WindowMode,
    Resolution([u32; 2]),
    Configure(graphics::Choice),
    Neural(NeuralEdit),
    Fight(FightEdit),
    RestartFight,
    /// Puts on or takes off the thing in this row of the whole shelf.
    Use(u8),
    /// The quest in this row is followed before all others, or else it is shown
    /// on the map, and the other way round.
    Mark(u8, bool),
    Scroll(i8),
    /// He points at this mark of the map, which only tells its name.
    Look(u8),
    /// The next map.
    Turn,
    Readout(Field),
    Sensitivity(i16),
    Volume(Bus, i8),
    RestoreAudio,
    PreviewStep,
    Invert,
    Apply,
    Keep,
    Revert,
    Visit(u8),
    Scene(Control),
    SetWeather(crate::weather::Weather),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Feedback {
    #[default]
    None,
    SaveFailed,
    CouldNotApply,
    CouldNotRestart,
    Reverted,
    Saved,
    Applied,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct SceneState {
    pub capabilities: Capabilities,
    pub village: bool,
    /// The village goes on by the clock and he lives there.
    pub living: bool,
    /// The start menu waits behind the game.
    pub titled: bool,
    pub audio: bool,
    pub studio: bool,
    pub running: bool,
    pub wind: bool,
    pub weather: crate::weather::Weather,
    pub power: bool,
    pub walking: bool,
    pub follow: bool,
    pub visits: u16,
    pub studio_lights: [bool; 3],
    pub prop: bool,
    pub has_floor: bool,
    pub free: bool,
    /// Present only while two men are loaded.
    pub fight: Option<Pair>,
    /// Present only while the pack is open.
    pub stock: Option<Stock>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Panel {
    pub page: Page,
    pub current: Preferences,
    pub proposed: Preferences,
    pub desktop: [u32; 2],
    pub scene: SceneState,
    pub seconds: u8,
    pub hover: Option<Action>,
    pub pressed: Option<Action>,
    pub feedback: Feedback,
}

#[derive(Clone, Copy, Debug)]
pub struct Geometry {
    pub origin: [u32; 2],
    pub size: [u32; 2],
    scale: f32,
}

impl Geometry {
    /// Where this page lies. The leaves of the book are measured by their own
    /// plan.
    pub fn of(page: Page, output: [u32; 2]) -> Self {
        if !matches!(page, Page::Pack(_)) {
            return Self::new(output);
        }
        let (origin, size, scale) = book::place(output);
        Self {
            origin,
            size,
            scale,
        }
    }

    pub fn new([w, h]: [u32; 2]) -> Self {
        let scale = (h as f32 / 840.).min(w as f32 / 690.).min(2.);
        let size = [WIDTH, HEIGHT].map(|n| ((n as f32) * scale).round().max(1.) as u32);
        let least = MARGIN[0] * scale + 2.;
        let indent = (w as f32 * 0.074).min(144. * scale).max(least).ceil() as u32;
        Self {
            origin: [
                indent.min(w.saturating_sub(size[0]) / 2),
                h.saturating_sub(size[1]) / 2,
            ],
            size,
            scale,
        }
    }

    /// The corner of the leaf on which the page stands, and how large that is.
    pub fn leaf(self) -> ([u32; 2], [u32; 2]) {
        let wide = |n: f32| (n * self.scale).round() as u32;
        let corner = [0, 1].map(|i| self.origin[i].saturating_sub(wide(MARGIN[i])));
        (corner, LEAF.map(wide))
    }
}

#[derive(Copy, Clone)]
struct Rect(i32, i32, i32, i32);

impl Rect {
    fn contains(self, p: [f32; 2]) -> bool {
        let Self(x, y, w, h) = self;
        (x as f32..(x + w) as f32).contains(&p[0]) && (y as f32..(y + h) as f32).contains(&p[1])
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Kind {
    Link,
    Setting,
    Step,
    Readout,
    Swatch(crate::nvidia::layers::Layer),
    Slider,
    Tab,
    Place,
    Choice,
    /// A line of the book.
    Thing,
    Primary,
    Secondary,
}

struct Button {
    action: Action,
    bounds: Rect,
    label: &'static str,
    detail: String,
    kind: Kind,
    checked: bool,
    enabled: bool,
    /// Differs from its default. Drawn as a diamond in the margin.
    marked: bool,
}

impl Button {
    fn new(action: Action, bounds: Rect, label: &'static str, kind: Kind) -> Self {
        Self {
            action,
            bounds,
            label,
            detail: String::new(),
            kind,
            checked: false,
            enabled: true,
            marked: false,
        }
    }
    fn detail(mut self, text: impl Into<String>) -> Self {
        self.detail = text.into();
        self
    }
    fn enabled(mut self, enabled: bool) -> Self {
        self.enabled = enabled;
        self
    }
    fn checked(mut self, checked: bool) -> Self {
        self.checked = checked;
        self
    }
    fn marked(mut self, marked: bool) -> Self {
        self.marked = marked;
        self
    }
}

pub const PLACES: [&str; 12] = [
    "West Row",
    "South cart",
    "Bread board",
    "Common oven",
    "Churchyard",
    "Nave",
    "Pond",
    "Garden",
    "North house",
    "East house",
    "North Manor barn",
    "Yard gate",
];

fn audio_rows(v: crate::sound::Levels) -> [(Bus, &'static str, u8); 4] {
    [
        (Bus::Master, "Master volume", v.master),
        (Bus::Rain, "Rain", v.rain),
        (Bus::Steps, "Footsteps", v.steps),
        (Bus::Music, "Music", v.music),
    ]
}

fn on(value: bool) -> &'static str {
    if value { "On" } else { "Off" }
}

fn size_text([w, h]: [u32; 2]) -> String {
    format!("{w} × {h}")
}

/// Top edges of the Options rows. A loaded fight adds a seventh row and
/// closes the others up. Without one the page keeps its usual spacing.
struct Rows {
    display: i32,
    resolution: i32,
    graphics: i32,
    audio: i32,
    sensitivity: i32,
    invert: i32,
    fight: i32,
    height: i32,
}

impl Rows {
    fn new(state: SceneState) -> Self {
        if state.fight.is_none() {
            return Self {
                display: 161,
                resolution: 220,
                graphics: 279,
                audio: 338,
                sensitivity: 400,
                invert: 456,
                fight: 0,
                height: 57,
            };
        }
        let row = |i| 156 + 52 * i;
        let next = 3 + i32::from(state.village);
        Self {
            display: row(0),
            resolution: row(1),
            graphics: row(2),
            audio: row(3),
            sensitivity: row(next),
            invert: row(next + 1),
            fight: row(next + 2),
            height: 50,
        }
    }
}

impl Action {
    /// Follow the two step buttons of this row, including their step size.
    pub fn step(self, side: i8) -> Option<Self> {
        use Action::*;
        Some(match self {
            Fight(edit) => {
                let (man, part) = edit.part()?;
                Fight(FightEdit::Step(man, part, side))
            }
            Volume(bus, by) => Volume(bus, by.abs() * side),
            Sensitivity(by) => Sensitivity(by.abs() * i16::from(side)),
            Neural(NeuralEdit::Step(field, by)) => Neural(NeuralEdit::Step(field, by.abs() * side)),
            _ => return None,
        })
    }

    /// A slider stays the same control while its value moves.
    fn same(self, other: Self) -> bool {
        use FightEdit::Set;
        match (self, other) {
            (Self::Fight(a @ Set(..)), Self::Fight(b @ Set(..))) => a.part() == b.part(),
            _ => self == other,
        }
    }
}

impl Panel {
    fn logical(self, size: [u32; 2], point: [u32; 2]) -> [f32; 2] {
        let g = Geometry::of(self.page, size);
        std::array::from_fn(|i| (point[i] as f32 + 0.5 - g.origin[i] as f32) / g.scale)
    }

    pub fn target(self, size: [u32; 2], point: [u32; 2]) -> Option<Action> {
        if let Page::Map(chart) = self.page {
            return chart.under(size, point);
        }
        let p = self.logical(size, point);
        self.buttons()
            .into_iter()
            .find(|b| b.enabled && b.bounds.contains(p))
            .map(|b| match b.action {
                Action::Fight(edit) => Action::Fight(edit.slide(p[0])),
                action => action,
            })
    }

    /// Follow a pointer which may have left the slider it pressed.
    pub fn drag(self, size: [u32; 2], point: [u32; 2], held: Action) -> Option<FightEdit> {
        match held {
            Action::Fight(edit @ FightEdit::Set(..)) => {
                Some(edit.slide(self.logical(size, point)[0]))
            }
            _ => None,
        }
    }

    /// The control under the keyboard, if this page still offers it.
    pub fn focus(self, action: Action) -> Option<Action> {
        self.buttons()
            .into_iter()
            .find(|b| b.enabled && b.action.same(action))
            .map(|b| b.action)
    }

    /// Look ahead in a right angle. Use the width of a long row so that
    /// both buttons below it can be reached. The boxes of a quest have keys of
    /// their own.
    pub fn neighbour(self, from: Action, [dx, dy]: [i32; 2]) -> Option<Action> {
        let buttons = self.buttons();
        let start = buttons.iter().find(|b| b.action.same(from))?;
        let Rect(x, y, w, h) = start.bounds;
        buttons
            .iter()
            .filter_map(|b| {
                if !b.enabled
                    || matches!(
                        b.action,
                        Action::Fight(FightEdit::Step(..)) | Action::Scroll(_) | Action::Mark(..)
                    )
                {
                    return None;
                }
                let Rect(l, t, width, height) = b.bounds;
                let a = l + width / 2 - (x + w / 2);
                let b_y = t + height / 2 - (y + h / 2);
                let ahead = a * dx + b_y * dy;
                let across = if dy == 0 {
                    b_y.abs()
                } else {
                    (a.abs() - (w - width).abs() / 2).max(0)
                };
                (ahead > 0 && across <= ahead)
                    .then_some(((ahead * ahead + across * across, a.abs()), b.action))
            })
            .min_by_key(|(distance, _)| *distance)
            .map(|(_, action)| action)
    }

    pub fn tab(self, by: i32) -> Option<Action> {
        let buttons = self.buttons();
        let tabs: Vec<_> = buttons
            .iter()
            .filter(|b| b.kind == Kind::Tab && b.enabled)
            .collect();
        let here = tabs.iter().position(|b| b.checked)?;
        let next = (here as i32 + by).rem_euclid(tabs.len() as i32);
        Some(tabs[next as usize].action)
    }

    /// Nearest enabled control one row up or down, or along the same row.
    /// Leaving the last row returns to the first. The arrows move a slider
    /// themselves, so its two step buttons are for the pointer alone.
    pub fn travel(self, from: Option<Action>, [dx, dy]: [i32; 2]) -> Option<Action> {
        let middle = |b: &Button| {
            let Rect(x, y, w, h) = b.bounds;
            [x + w / 2, y + h / 2]
        };
        let buttons = self.buttons();
        let start = from.and_then(|a| buttons.iter().find(|b| b.action.same(a)));
        let open = || {
            use Action::{Fight, Mark, Scroll};
            (buttons.iter()).filter(|b| {
                let aside = matches!(b.action, Fight(FightEdit::Step(..)) | Scroll(_) | Mark(..));
                b.enabled && !aside
            })
        };
        // In the pack the list comes first and then the tabs above it.
        let list = matches!(self.page, Page::Pack(_));
        let reading = |b: &&Button| {
            let [x, y] = middle(b);
            // What is done is a part of its own, as behind a tab.
            let tab = b.kind == Kind::Tab || matches!(b.action, Action::Open(Page::Pack(_)));
            (list && tab, y, x)
        };
        let Some(start) = start else {
            return open().min_by_key(reading).map(|b| b.action);
        };
        let [x, y] = middle(start);
        if dy == 0 {
            return open()
                .filter(|b| (middle(b)[1] - y).abs() < 8 && (middle(b)[0] - x) * dx > 0)
                .min_by_key(|b| (middle(b)[0] - x).abs())
                .or_else(|| start.enabled.then_some(start))
                .map(|b| b.action);
        }
        // An open tab is the way into its row from anywhere below it.
        let across = |b: &Button| {
            if b.kind == Kind::Tab && b.checked {
                -1
            } else {
                (middle(b)[0] - x).abs()
            }
        };
        open()
            .filter(|b| (middle(b)[1] - y) * dy >= 8)
            .min_by_key(|b| ((middle(b)[1] - y).abs(), across(b)))
            .or_else(|| open().min_by_key(|b| (middle(b)[1] * dy, across(b))))
            .map(|b| b.action)
    }

    /// What a control does that is on the page under this name.
    pub(crate) fn named(self, label: &str) -> Option<Action> {
        if let Page::Map(chart) = self.page {
            return chart.named(label);
        }
        let mut buttons = self.buttons().into_iter();
        buttons.find(|b| b.label == label).map(|b| b.action)
    }

    pub(crate) fn center(self, size: [u32; 2], action: Action) -> [u32; 2] {
        if let Page::Map(chart) = self.page {
            return chart.center(size, action);
        }
        let g = Geometry::of(self.page, size);
        let Rect(x, y, w, h) = self
            .buttons()
            .into_iter()
            .find(|b| b.action.same(action))
            .unwrap()
            .bounds;
        let x = match action {
            Action::Fight(FightEdit::Set(_, _, value)) => fight::position(value),
            _ => x + w / 2,
        };
        let [dx, dy] = [x, y + h / 2].map(|n| (n as f32 * g.scale).round() as u32);
        [g.origin[0] + dx, g.origin[1] + dy]
    }

    fn buttons(self) -> Vec<Button> {
        use Action::*;
        use Kind::*;
        let opts = self.proposed;
        let selected = [opts.width, opts.height];
        let state = self.scene;
        let mut out = Vec::with_capacity(14);
        let footer = |action, label, primary| {
            Button::new(
                action,
                if primary {
                    Rect(270, 559, 240, 58)
                } else {
                    Rect(10, 559, 240, 58)
                },
                label,
                if primary { Primary } else { Secondary },
            )
        };
        match self.page {
            Page::Pause => {
                // One more line has to fit above the rule.
                let high = if state.titled { 58 } else { 65 };
                let mut y = 164;
                for (action, name) in [
                    (Resume, "Resume"),
                    (Open(Page::Options), "Options"),
                    (Open(Page::Keys), "Keys"),
                    (Open(Page::Viewpoints), "Viewpoints"),
                    (Open(Page::Scene), "Scene controls"),
                    (Title, "Main menu"),
                    (Open(Page::Quit), "Quit to desktop"),
                ] {
                    let there = match action {
                        Open(Page::Keys) => state.living,
                        Title => state.titled,
                        Open(Page::Viewpoints) => state.visits != 0,
                        _ => true,
                    };
                    if !there {
                        continue;
                    }
                    if action == Open(Page::Quit) {
                        y += 24;
                    }
                    out.push(Button::new(action, Rect(10, y, 480, high), name, Link));
                    y += high + 4;
                }
            }
            Page::Options => {
                let method = opts.upscaler.mode(opts.nvidia.reconstruction).label();
                let rows = Rows::new(state);
                for (y, action, label, value) in [
                    (
                        rows.display,
                        WindowMode,
                        "Display mode",
                        if opts.fullscreen {
                            "Borderless fullscreen"
                        } else {
                            "Windowed"
                        }
                        .to_owned(),
                    ),
                    (
                        rows.resolution,
                        Open(Page::Resolution),
                        "Resolution",
                        size_text(selected),
                    ),
                    (
                        rows.graphics,
                        Open(Page::Upscaler),
                        "Graphics",
                        method.to_owned(),
                    ),
                    (
                        rows.invert,
                        Invert,
                        "Invert vertical look",
                        on(opts.invert_y).to_owned(),
                    ),
                ] {
                    out.push(
                        Button::new(action, Rect(10, y, 500, rows.height), label, Setting)
                            .detail(value),
                    );
                }
                if state.village {
                    let detail = if state.audio {
                        format!("{}%", opts.audio.master)
                    } else {
                        "Off".to_string()
                    };
                    out.push(
                        Button::new(
                            Open(Page::Audio),
                            Rect(10, rows.audio, 500, rows.height),
                            "Audio",
                            Setting,
                        )
                        .detail(detail),
                    );
                }
                if let Some(bout) = state.fight {
                    out.push(
                        Button::new(
                            Open(Page::Fight(Sheet::START)),
                            Rect(10, rows.fight, 500, rows.height),
                            "Fight physics",
                            Setting,
                        )
                        .detail(bout.summary())
                        .marked(bout.changed()),
                    );
                }
                for (x, delta) in [(303, -5), (454, 5)] {
                    out.push(
                        Button::new(
                            Sensitivity(delta),
                            Rect(x, rows.sensitivity, 56, 49),
                            if delta > 0 { "+" } else { "−" },
                            Step,
                        )
                        .enabled(if delta > 0 {
                            opts.sensitivity < 200
                        } else {
                            opts.sensitivity > 25
                        }),
                    );
                }
                out.push(footer(Back, "Back", false));
                out.push(
                    footer(Apply, "Apply", true)
                        .enabled(opts != self.current || self.feedback == Feedback::SaveFailed),
                );
            }
            // It is long, so the button lies lower than elsewhere.
            Page::Keys => out.push(Button::new(
                Back,
                Rect(10, keys::END, 240, HEIGHT - keys::END),
                "Back",
                Secondary,
            )),
            Page::Audio => {
                for (i, (bus, _, value)) in audio_rows(opts.audio).into_iter().enumerate() {
                    let y = 160 + 57 * i as i32;
                    for (x, delta) in [(303, -5), (454, 5)] {
                        out.push(
                            Button::new(
                                Volume(bus, delta),
                                Rect(x, y, 56, 49),
                                if delta > 0 { "+" } else { "−" },
                                Step,
                            )
                            .enabled(if delta > 0 {
                                value < 100
                            } else {
                                value > 0
                            }),
                        );
                    }
                }
                out.push(
                    Button::new(
                        PreviewStep,
                        Rect(10, 394, 240, 53),
                        "Test footstep",
                        Secondary,
                    )
                    .enabled(
                        state.audio
                            && state.walking
                            && opts.audio.master > 0
                            && opts.audio.steps > 0,
                    ),
                );
                out.push(
                    Button::new(
                        RestoreAudio,
                        Rect(270, 394, 240, 53),
                        "Restore defaults",
                        Secondary,
                    )
                    .enabled(opts.audio != crate::sound::Levels::FULL),
                );
                out.push(footer(Back, "Back", false));
                out.push(
                    footer(Apply, "Apply", true)
                        .enabled(opts != self.current || self.feedback == Feedback::SaveFailed),
                );
            }
            Page::Resolution => {
                let mut sizes = vec![
                    [1280, 720],
                    [1600, 900],
                    [1920, 1080],
                    [1920, 1200],
                    [2560, 1440],
                    [2560, 1600],
                    [3200, 1504],
                    [3440, 1440],
                    [3840, 2160],
                    self.desktop,
                    selected,
                    [self.current.width, self.current.height],
                ];
                sizes.retain(|&[w, h]| Preferences::supports_size(w, h));
                sizes.sort_unstable();
                sizes.dedup();
                for (i, size) in sizes.into_iter().enumerate() {
                    let label = if size == self.desktop { "Desktop" } else { "" };
                    out.push(
                        Button::new(Resolution(size), grid(i), label, Place)
                            .detail(size_text(size))
                            .checked(selected == size),
                    );
                }
                out.push(footer(Back, "Back", false));
            }
            Page::Upscaler => {
                Graphics::rows(opts.nvidia, state.capabilities, &mut out);
                let n = opts.nvidia.reconstruction.neural;
                use crate::nvidia::runtime::Runtime;
                let (hint, available) = match state.capabilities.neural {
                    Runtime::Signed(_) => (on(n.enabled), true),
                    Runtime::Missing => ("Missing runtime", false),
                    Runtime::Unverified => ("Unverified", false),
                };
                out.push(
                    Button::new(
                        Open(Page::Neural(Editor::Main)),
                        Rect(10, 443, 500, 43),
                        "Neural Rendering",
                        Setting,
                    )
                    .detail(hint)
                    .enabled(available || n.enabled),
                );
                out.push(footer(Back, "Back", false));
                out.push(footer(Apply, "Apply", true).enabled(opts != self.current));
            }
            Page::Neural(editor) => {
                editor.controls(opts.nvidia.reconstruction.neural, &mut out);
                out.push(footer(Back, "Back", false));
                out.push(
                    footer(Apply, "Apply", true)
                        .enabled(opts != self.current || self.feedback == Feedback::SaveFailed),
                );
            }
            Page::Fight(sheet) => {
                if let Some(bout) = state.fight {
                    sheet.controls(bout, &mut out);
                    for (x, w, action, label, kind) in [
                        (180, 160, RestartFight, "Restart fight", Secondary),
                        (350, 160, Resume, "Resume", Primary),
                    ] {
                        out.push(Button::new(action, Rect(x, 559, w, 58), label, kind));
                    }
                }
                out.push(Button::new(Back, Rect(10, 559, 160, 58), "Back", Secondary));
            }
            Page::Map(_) => {}
            Page::Pack(view) => {
                if let Some(stock) = state.stock {
                    view.controls(stock, &mut out);
                }
                out.push(Button::new(Back, PackView::close(), "Close", Primary));
            }
            Page::Graphics(key) => {
                key.choices(opts.nvidia, state.capabilities, selected, &mut out);
                out.push(footer(Back, "Back", false));
            }
            Page::Viewpoints => {
                for (i, label) in PLACES.iter().enumerate() {
                    if state.visits & (1 << i) != 0 {
                        out.push(
                            Button::new(Visit(i as u8), grid(i), label, Place).enabled(state.free),
                        );
                    }
                }
                out.push(footer(Back, "Back", false));
            }
            Page::Weather => {
                for (i, (kind, _, label)) in
                    crate::weather::Weather::CHOICES.into_iter().enumerate()
                {
                    out.push(
                        Button::new(
                            SetWeather(kind),
                            Rect(10, 136 + 56 * i as i32, 500, 54),
                            label,
                            Choice,
                        )
                        .checked(state.weather == kind),
                    );
                }
                out.push(footer(Back, "Back", false));
            }
            Page::Scene => {
                use Control::*;
                let step = if state.village && state.studio {
                    51
                } else {
                    56
                };
                if state.village {
                    out.push(
                        Button::new(
                            Open(Page::Weather),
                            Rect(10, 136, 500, step - 2),
                            "Weather",
                            Setting,
                        )
                        .detail(state.weather.label()),
                    );
                }
                let mut add = |control, label, value, enabled| {
                    let y = 136 + out.len() as i32 * step;
                    out.push(
                        Button::new(Scene(control), Rect(10, y, 500, step - 2), label, Setting)
                            .detail(value)
                            .enabled(enabled),
                    );
                };
                if state.studio && !state.village {
                    add(KeyLight, "Warm panel", on(state.studio_lights[0]), true);
                    add(FillLight, "Cool panel", on(state.studio_lights[1]), true);
                    add(Fire, "Hearth", on(state.studio_lights[2]), true);
                    add(Prop, "Moving jug", on(state.prop), true);
                    add(Shake, "Shake camera", "Start", true);
                    add(Shutter, "Shutter", "Move", true);
                } else {
                    add(Motion, "World motion", on(state.running), true);
                    if state.village {
                        add(Wind, "Wind", on(state.wind), true);
                    }
                    add(Power, "Lighting", on(state.power), true);
                    if state.has_floor {
                        add(
                            Camera,
                            "Camera",
                            if state.walking {
                                "Walking"
                            } else {
                                "Free flight"
                            },
                            state.free,
                        );
                    }
                    add(Follow, "Guided walk", on(state.follow), state.free);
                    if state.studio {
                        add(Shake, "Shake camera", "Start", true);
                    }
                }
                add(Home, "Return to start", "Reset", true);
                out.push(footer(Back, "Back", false));
            }
            Page::Confirm => {
                out.push(footer(Revert, "Revert", false));
                out.push(footer(Keep, "Keep settings", true));
            }
            Page::Quit => {
                out.push(footer(Back, "Cancel", false));
                out.push(footer(Quit, "Quit", true));
            }
        }
        out
    }
}

fn grid(i: usize) -> Rect {
    Rect(
        10 + 255 * (i as i32 % 2),
        138 + 62 * (i as i32 / 2),
        245,
        60,
    )
}
