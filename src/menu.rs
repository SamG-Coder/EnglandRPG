//! The paint list and hit testing share one set of logical rectangles.
//! Only a changed page, selection or confirmation timer needs rasterizing.
use crate::{
    nvidia::{Capabilities, Nvidia},
    viewer::preferences::Preferences,
};
mod graphics;
mod neural;
pub use graphics::Graphics;
pub use neural::{Edit as NeuralEdit, Editor, Field};
mod art;
#[cfg(test)]
mod tests;
pub use art::raster;

pub const TRIAL_SECS: u8 = 15;
const WIDTH: i32 = 520;
const HEIGHT: i32 = 640;
pub const BYTES: u64 = (WIDTH * HEIGHT * 4 * 4) as u64;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Page {
    Pause,
    Options,
    Audio,
    Resolution,
    Upscaler,
    Graphics(Graphics),
    Neural(Editor),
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
}

impl Bus {
    fn adjust(self, levels: &mut crate::sound::Levels) -> &mut u8 {
        match self {
            Self::Master => &mut levels.master,
            Self::Rain => &mut levels.rain,
            Self::Steps => &mut levels.steps,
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
pub enum Action {
    Resume,
    Back,
    Quit,
    Open(Page),
    WindowMode,
    Resolution([u32; 2]),
    Configure(Nvidia),
    Neural(NeuralEdit),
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
    Reverted,
    Saved,
    Applied,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct SceneState {
    pub capabilities: Capabilities,
    pub village: bool,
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
    pub fn new([w, h]: [u32; 2]) -> Self {
        let scale = (h as f32 / 840.).min(w as f32 / 650.).min(2.);
        let size = [WIDTH, HEIGHT].map(|n| ((n as f32) * scale).round().max(1.) as u32);
        let indent = ((w as f32 * 0.074).min(144. * scale)) as u32;
        Self {
            origin: [
                indent.min(w.saturating_sub(size[0]) / 2),
                h.saturating_sub(size[1]) / 2,
            ],
            size,
            scale,
        }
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
    Place,
    Choice,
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

fn audio_rows(v: crate::sound::Levels) -> [(Bus, &'static str, u8); 3] {
    [
        (Bus::Master, "Master volume", v.master),
        (Bus::Rain, "Rain", v.rain),
        (Bus::Steps, "Footsteps", v.steps),
    ]
}

fn on(value: bool) -> &'static str {
    if value { "On" } else { "Off" }
}

fn size_text([w, h]: [u32; 2]) -> String {
    format!("{w} × {h}")
}

impl Panel {
    pub fn target(self, size: [u32; 2], point: [u32; 2]) -> Option<Action> {
        let g = Geometry::new(size);
        let p = std::array::from_fn(|i| (point[i] as f32 + 0.5 - g.origin[i] as f32) / g.scale);
        self.buttons()
            .into_iter()
            .find(|b| b.enabled && b.bounds.contains(p))
            .map(|b| b.action)
    }

    pub(crate) fn center(self, size: [u32; 2], action: Action) -> [u32; 2] {
        let g = Geometry::new(size);
        let Rect(x, y, w, h) = self
            .buttons()
            .into_iter()
            .find(|b| b.action == action)
            .unwrap()
            .bounds;
        let [dx, dy] = [x + w / 2, y + h / 2].map(|n| (n as f32 * g.scale).round() as u32);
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
                let mut y = 164;
                for (action, name) in [
                    (Resume, "Resume"),
                    (Open(Page::Options), "Options"),
                    (Open(Page::Viewpoints), "Viewpoints"),
                    (Open(Page::Scene), "Scene controls"),
                    (Open(Page::Quit), "Quit to desktop"),
                ] {
                    if action == Open(Page::Viewpoints) && state.visits == 0 {
                        continue;
                    }
                    if action == Open(Page::Quit) {
                        y += 24;
                    }
                    out.push(Button::new(action, Rect(10, y, 480, 65), name, Link));
                    y += 69;
                }
            }
            Page::Options => {
                let method = opts.upscaler.mode(opts.nvidia.reconstruction).label();
                for (y, action, label, value) in [
                    (
                        161,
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
                        220,
                        Open(Page::Resolution),
                        "Resolution",
                        size_text(selected),
                    ),
                    (279, Open(Page::Upscaler), "Graphics", method.to_owned()),
                    (
                        456,
                        Invert,
                        "Invert vertical look",
                        on(opts.invert_y).to_owned(),
                    ),
                ] {
                    out.push(
                        Button::new(action, Rect(10, y, 500, 57), label, Setting).detail(value),
                    );
                }
                if state.village {
                    let detail = if state.audio {
                        format!("{}%", opts.audio.master)
                    } else {
                        "Off".to_string()
                    };
                    out.push(
                        Button::new(Open(Page::Audio), Rect(10, 338, 500, 57), "Audio", Setting)
                            .detail(detail),
                    );
                }
                for (x, delta) in [(303, -5), (454, 5)] {
                    out.push(
                        Button::new(
                            Sensitivity(delta),
                            Rect(x, 400, 56, 49),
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
            Page::Audio => {
                for (i, (bus, _, value)) in audio_rows(opts.audio).into_iter().enumerate() {
                    let y = 165 + 71 * i as i32;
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
