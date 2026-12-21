//! NVIDIA reconstruction and presentation choices. Quality/M remains the
//! default. A raw reference film never passes through either component.
pub mod layers;
mod neural;
pub mod presentation;
pub mod runtime;
pub use neural::{Mask, Neural, NeuralStage};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Capabilities {
    pub ray: bool,
    pub max_multiplier: u32,
    pub dynamic: bool,
    pub sync_generation: bool,
    pub vsync: bool,
    pub reflex: bool,
    pub neural: runtime::Runtime,
}

use anyhow::{Result, bail, ensure};
use serde::{Deserialize, Serialize};

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
#[repr(u32)]
pub enum ScaleMode {
    #[default]
    Quality,
    Balanced,
    Performance,
    UltraPerformance,
    Dlaa,
}

impl Nvidia {
    pub const DEFAULT: Self = Self {
        reconstruction: Reconstruction::DEFAULT,
        presentation: Presentation {
            generation: Generation::Off,
            reflex: Reflex::Off,
            target_fps: 0,
            vsync: false,
        },
    };
}

impl ScaleMode {
    pub const ALL: [Self; 5] = [
        Self::Dlaa,
        Self::Quality,
        Self::Balanced,
        Self::Performance,
        Self::UltraPerformance,
    ];

    pub fn label(self) -> &'static str {
        match self {
            Self::Quality => "Quality",
            Self::Balanced => "Balanced",
            Self::Performance => "Performance",
            Self::UltraPerformance => "Ultra Performance",
            Self::Dlaa => "DLAA",
        }
    }

    pub fn resolution(self, output: [u32; 2]) -> [u32; 2] {
        let (num, den) = match self {
            Self::Quality => (2, 3),
            Self::Balanced => (58, 100),
            Self::Performance => (1, 2),
            Self::UltraPerformance => (1, 3),
            Self::Dlaa => (1, 1),
        };
        output.map(|n| ((num * u64::from(n) + den / 2) / den).max(1) as u32)
    }
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
#[repr(u32)]
pub enum Model {
    Auto = 0,
    J = 10,
    K = 11,
    L = 12,
    #[default]
    M = 13,
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
#[repr(u32)]
pub enum Ray {
    #[default]
    Off = 0,
    Auto = 1,
    D = 4,
    E = 5,
    F = 6,
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Reconstruction {
    pub quality: ScaleMode,
    pub model: Model,
    pub ray: Ray,
    pub neural: Neural,
}

impl Reconstruction {
    pub const DEFAULT: Self = Self {
        quality: ScaleMode::Quality,
        model: Model::M,
        ray: Ray::Off,
        neural: Neural::DEFAULT,
    };
    pub fn neural_first(self) -> bool {
        // Ray Reconstruction needs the unfiltered Monte Carlo signal.
        self.neural.enabled && self.neural.stage == NeuralStage::Before && !self.denoises()
    }
    pub fn denoises(self) -> bool {
        self.ray != Ray::Off
    }
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
#[repr(u32)]
pub enum Reflex {
    #[default]
    Off,
    On,
    Boost,
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[repr(u32)]
pub enum Generation {
    #[default]
    #[serde(rename = "off")]
    Off = 0,
    #[serde(rename = "dynamic")]
    Dynamic = 1,
    #[serde(rename = "2x")]
    X2 = 2,
    #[serde(rename = "3x")]
    X3 = 3,
    #[serde(rename = "4x")]
    X4 = 4,
    #[serde(rename = "5x")]
    X5 = 5,
    #[serde(rename = "6x")]
    X6 = 6,
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Presentation {
    pub reflex: Reflex,
    pub generation: Generation,
    /// Zero lets Streamline follow the display refresh rate.
    pub target_fps: u16,
    pub vsync: bool,
}

impl Presentation {
    pub fn validate(self) -> Result<()> {
        ensure!(
            self.generation == Generation::Off || self.reflex != Reflex::Off,
            "Frame Generation requires NVIDIA Reflex"
        );
        ensure!(
            self.target_fps == 0 || (30..=1000).contains(&self.target_fps),
            "Dynamic target must be auto or 30 to 1000 FPS"
        );
        Ok(())
    }
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Nvidia {
    pub reconstruction: Reconstruction,
    pub presentation: Presentation,
}

#[derive(Clone, Copy, Default, PartialEq, Eq)]
pub struct Overrides {
    quality: Option<ScaleMode>,
    model: Option<Model>,
    ray: Option<Ray>,
    neural: neural::Adjust,
    reflex: Option<Reflex>,
    generation: Option<Generation>,
    target_fps: Option<u16>,
    vsync: Option<bool>,
}

fn choice<'a, T: Deserialize<'a>>(flag: &str, value: &'a str) -> Result<T> {
    use serde::de::{IntoDeserializer, value::Error};
    let parsed: Result<T, Error> = T::deserialize(value.into_deserializer());
    parsed.map_err(|e| anyhow::anyhow!("{flag} {value}: {e}"))
}

fn toggle(flag: &str, value: &str) -> Result<bool> {
    match value {
        "on" => Ok(true),
        "off" => Ok(false),
        _ => bail!("use {flag} on or off"),
    }
}

impl Overrides {
    pub fn set(&mut self, flag: &str, value: &str) -> Result<()> {
        let name = value.to_ascii_lowercase();
        let s = name.as_str();
        match flag {
            "--dlss" => self.quality = Some(choice(flag, s)?),
            "--dlss-model" => self.model = Some(choice(flag, s)?),
            "--ray-reconstruction" => {
                self.ray = Some(choice(flag, if s == "on" { "auto" } else { s })?)
            }
            "--reflex" => self.reflex = Some(choice(flag, s)?),
            "--frame-generation" => self.generation = Some(choice(flag, s)?),
            "--dynamic-fps" => self.target_fps = Some(if s == "auto" { 0 } else { s.parse()? }),
            "--vsync" => self.vsync = Some(toggle(flag, s)?),
            "--dlss-nr" => return self.neural.set(flag, s),
            option if option.starts_with("--nr-") => return self.neural.set(flag, s),
            _ => bail!("unknown NVIDIA option {flag}"),
        }
        Ok(())
    }

    pub fn for_window(self) -> bool {
        self.reflex.is_some()
            || self.generation.is_some()
            || self.target_fps.is_some()
            || self.vsync.is_some()
    }

    pub(crate) fn permits_generation(self) -> bool {
        self.generation != Some(Generation::Off)
            && self.reflex != Some(Reflex::Off)
            && self.vsync != Some(true)
    }

    pub(crate) fn check_window(self, caps: Capabilities) -> Result<()> {
        ensure!(
            self.target_fps.is_none() || caps.dynamic,
            "--dynamic-fps requires Dynamic Frame Generation support"
        );
        // Validate only requested changes strictly. A saved multiplier can
        // outlive a GPU upgrade or a driver change during another override.
        self.presentation(Presentation::default())?
            .resolve(caps, true)?;
        Ok(())
    }

    pub fn apply(self, mut n: Nvidia) -> Result<Nvidia> {
        let r = &mut n.reconstruction;
        r.quality = self.quality.unwrap_or(r.quality);
        r.model = self.model.unwrap_or(r.model);
        r.ray = self.ray.unwrap_or(r.ray);
        self.neural.apply(&mut r.neural)?;
        n.presentation = self.presentation(n.presentation)?;
        Ok(n)
    }

    pub(crate) fn presentation(self, mut p: Presentation) -> Result<Presentation> {
        p.reflex = self.reflex.unwrap_or(p.reflex);
        p.generation = self.generation.unwrap_or(p.generation);
        p.vsync = self.vsync.unwrap_or(p.vsync);
        p.target_fps = self.target_fps.unwrap_or(p.target_fps);
        if self.generation.is_none()
            && (self.reflex == Some(Reflex::Off) || self.vsync == Some(true))
        {
            p.generation = Generation::Off;
        } else if self.reflex.is_none()
            && p.generation != Generation::Off
            && p.reflex == Reflex::Off
        {
            p.reflex = Reflex::On;
        }
        if p.generated() && self.vsync.is_none() {
            p.vsync = false;
        }
        p.validate()?;
        Ok(p)
    }
}
