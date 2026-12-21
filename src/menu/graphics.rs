//! NVIDIA controls share the same hit regions, trial and save path as resolution.
use super::{Action, Button, Kind, Page, Rect, grid, size_text};
use crate::nvidia::{
    Capabilities, Generation, Model, Nvidia, Presentation, Ray, Reflex, ScaleMode,
};

/// Graphics buttons carry only the fields this page can edit. Keep the
/// user's neural layer mix out of every button and every hit test.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Choice {
    quality: ScaleMode,
    model: Model,
    ray: Ray,
    pub(super) presentation: Presentation,
}

impl From<Nvidia> for Choice {
    fn from(n: Nvidia) -> Self {
        Self {
            quality: n.reconstruction.quality,
            model: n.reconstruction.model,
            ray: n.reconstruction.ray,
            presentation: n.presentation,
        }
    }
}

impl Choice {
    pub fn apply(self, n: &mut Nvidia) {
        n.reconstruction.quality = self.quality;
        n.reconstruction.model = self.model;
        n.reconstruction.ray = self.ray;
        n.presentation = self.presentation;
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Graphics {
    Quality,
    Model,
    Ray,
    Generation,
    Target,
    Reflex,
    Vsync,
}

impl Graphics {
    pub const ALL: [Self; 7] = [
        Self::Quality,
        Self::Model,
        Self::Ray,
        Self::Generation,
        Self::Target,
        Self::Reflex,
        Self::Vsync,
    ];

    pub fn name(self) -> &'static str {
        match self {
            Self::Quality => "Image quality",
            Self::Model => "DLSS model",
            Self::Ray => "Ray Reconstruction",
            Self::Generation => "Frame Generation",
            Self::Target => "Target frame rate",
            Self::Reflex => "NVIDIA Reflex",
            Self::Vsync => "Vertical sync",
        }
    }

    fn value(self, r: Choice) -> String {
        let p = r.presentation;
        match self {
            Self::Quality => r.quality.label().into(),
            Self::Model if r.ray != Ray::Off => "Uses ray model".into(),
            Self::Model if r.model == Model::Auto => "Automatic".into(),
            Self::Model => format!("Preset {:?}", r.model),
            Self::Ray => match r.ray {
                Ray::Off => "Off".into(),
                Ray::Auto => "Automatic".into(),
                ray => format!("Preset {ray:?}"),
            },
            Self::Generation => match p.generation {
                Generation::Off => "Off".into(),
                Generation::Dynamic => "Dynamic".into(),
                g => format!("{}×", g as u32),
            },
            Self::Reflex => match p.reflex {
                Reflex::Off => "Off",
                Reflex::On => "On",
                Reflex::Boost => "On + Boost",
            }
            .into(),
            Self::Target if p.generation != Generation::Dynamic => "Dynamic only".into(),
            Self::Target if p.target_fps == 0 => "Display refresh".into(),
            Self::Target => format!("{} FPS", p.target_fps),
            Self::Vsync => if p.vsync { "On" } else { "Off" }.into(),
        }
    }

    pub(super) fn rows(config: Nvidia, caps: Capabilities, buttons: &mut Vec<Button>) {
        for (i, key) in Self::ALL.into_iter().enumerate() {
            let enabled = match key {
                Self::Model => !config.reconstruction.denoises(),
                Self::Ray => caps.ray,
                Self::Generation => caps.max_multiplier >= 2,
                Self::Target => {
                    caps.dynamic && config.presentation.generation == Generation::Dynamic
                }
                Self::Reflex => caps.reflex,
                Self::Vsync => {
                    caps.vsync
                        && (config.presentation.generation == Generation::Off
                            || caps.sync_generation)
                }
                Self::Quality => true,
            };
            let value = if !enabled && !matches!(key, Self::Target | Self::Model) {
                "Unavailable".into()
            } else {
                key.value(config.into())
            };
            buttons.push(
                Button::new(
                    Action::Open(Page::Graphics(key)),
                    Rect(10, 135 + i as i32 * 44, 500, 43),
                    key.name(),
                    Kind::Setting,
                )
                .detail(value)
                .enabled(enabled),
            );
        }
    }

    pub(super) fn choices(
        self,
        n: Nvidia,
        caps: Capabilities,
        display: [u32; 2],
        buttons: &mut Vec<Button>,
    ) {
        let n = Choice::from(n);
        let mut choice = |settings: Choice, label: &'static str, detail: String| {
            let i = buttons.len();
            let button = if label.is_empty() {
                Button::new(Action::Configure(settings), grid(i), "", Kind::Place)
            } else {
                Button::new(
                    Action::Configure(settings),
                    Rect(10, 134 + i as i32 * 80, 500, 78),
                    label,
                    Kind::Choice,
                )
            };
            buttons.push(button.detail(detail).checked(settings == n));
        };
        match self {
            Self::Quality => {
                for quality in ScaleMode::ALL {
                    let mut v = n;
                    v.quality = quality;
                    let size = size_text(quality.resolution(display));
                    let hint = if quality == ScaleMode::Dlaa {
                        "Native resolution"
                    } else {
                        "Render resolution"
                    };
                    choice(v, quality.label(), format!("{hint}   ·   {size}"));
                }
            }
            Self::Model => {
                for (model, title, description) in [
                    (
                        Model::Auto,
                        "Automatic",
                        "Let the NVIDIA driver select a model.",
                    ),
                    (
                        Model::M,
                        "Preset M",
                        "Second generation   ·   EnglandRPG default",
                    ),
                    (
                        Model::L,
                        "Preset L",
                        "Second generation   ·   Ultra Performance",
                    ),
                    (
                        Model::K,
                        "Preset K",
                        "First generation   ·   Prioritise stability",
                    ),
                    (
                        Model::J,
                        "Preset J",
                        "First generation   ·   Reduce trailing edges",
                    ),
                ] {
                    let mut v = n;
                    v.model = model;
                    choice(v, title, description.into());
                }
            }
            Self::Ray => {
                for (ray, title, description) in [
                    (Ray::Off, "Off", "Use the EnglandRPG denoiser."),
                    (Ray::Auto, "Automatic", "Let NVIDIA select the ray model."),
                    (Ray::F, "Preset F", "Second generation ray reconstruction"),
                    (Ray::E, "Preset E", "Transformer ray model E"),
                    (Ray::D, "Preset D", "Transformer ray model D"),
                ] {
                    let mut v = n;
                    v.ray = ray;
                    choice(v, title, description.into());
                }
            }
            Self::Generation => {
                for generation in [
                    Generation::Off,
                    Generation::Dynamic,
                    Generation::X2,
                    Generation::X3,
                    Generation::X4,
                    Generation::X5,
                    Generation::X6,
                ] {
                    if generation == Generation::Dynamic && !caps.dynamic
                        || generation as u32 > caps.max_multiplier
                    {
                        continue;
                    }
                    let mut v = n;
                    v.presentation.generation = generation;
                    if generation != Generation::Off {
                        if v.presentation.reflex == Reflex::Off {
                            v.presentation.reflex = Reflex::On;
                        }
                        if !caps.sync_generation {
                            v.presentation.vsync = false;
                        }
                    }
                    choice(v, "", self.value(v));
                }
            }
            Self::Target => {
                for target in [0, 60, 75, 90, 100, 120, 144, 165, 180, 240, 360, 480] {
                    let mut v = n;
                    v.presentation.target_fps = target;
                    choice(v, "", self.value(v));
                }
            }
            Self::Reflex => {
                for (reflex, title, description) in [
                    (Reflex::Off, "Off", "Also switches off Frame Generation."),
                    (
                        Reflex::On,
                        "On",
                        "Limit the render queue to reduce latency.",
                    ),
                    (
                        Reflex::Boost,
                        "On + Boost",
                        "Keep GPU clocks high at a higher power cost.",
                    ),
                ] {
                    let mut v = n;
                    v.presentation.reflex = reflex;
                    if reflex == Reflex::Off {
                        v.presentation.generation = Generation::Off;
                    }
                    choice(v, title, description.into());
                }
            }
            Self::Vsync => {
                for (vsync, title, description) in [
                    (false, "Off", "Allow presentation between refreshes."),
                    (true, "On", "Synchronise presentation with the display."),
                ] {
                    let mut v = n;
                    v.presentation.vsync = vsync;
                    choice(v, title, description.into());
                }
            }
        }
    }
}
