//! Local DLSS Neural Rendering runs on either side of Super Resolution. Percentages
//! keep settings files exact and are normalised only at the driver boundary.
use super::layers::{self, Layers};
use anyhow::{Result, ensure};
use serde::{Deserialize, Serialize};

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
#[repr(u32)]
pub enum Mask {
    #[default]
    Full,
    Surfaces,
    Opaque,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Neural {
    pub enabled: bool,
    pub stage: NeuralStage,
    pub style: u8,
    pub preset: u8,
    pub intensity: u8,
    pub tone: u8,
    pub structure: u8,
    pub skin: u8,
    pub auto_mask: bool,
    pub mask: Mask,
    pub layers: Layers,
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum NeuralStage {
    Before,
    #[default]
    After,
}

impl Neural {
    pub const DEFAULT: Self = Self {
        enabled: false,
        stage: NeuralStage::After,
        style: 0,
        preset: 0,
        intensity: 100,
        tone: 100,
        structure: 100,
        skin: 0,
        auto_mask: false,
        mask: Mask::Full,
        layers: Layers::NATURAL,
    };

    pub fn validate(self) -> Result<()> {
        ensure!(self.style <= 2, "Neural Rendering style must be 0, 1 or 2");
        ensure!(self.preset <= 7, "NGX preset hint must be between 0 and 7");
        ensure!(
            [self.intensity, self.tone, self.structure, self.skin]
                .into_iter()
                .all(|x| x <= 100),
            "Neural Rendering strengths must be percentages from 0 to 100"
        );
        self.layers.validate()
    }

    pub fn uses_mask(self) -> bool {
        self.mask != Mask::Full || self.layers.enabled
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nvidia::{Nvidia, Overrides};

    #[test]
    fn restoring_older_profiles_does_not_enable_synthesis() {
        let old: Nvidia =
            serde_json::from_str(r#"{"reconstruction":{"quality":"quality"}}"#).unwrap();
        assert_eq!(old, Nvidia::DEFAULT);
        let mut cli = Overrides::default();
        cli.set("--nr-style", "2").unwrap();
        cli.set("--nr-mask", "opaque").unwrap();
        cli.set("--nr-preset", "b").unwrap();
        let n = cli.apply(old).unwrap().reconstruction.neural;
        assert!(!n.enabled);
        assert_eq!(n.mask, Mask::Opaque);
        assert_eq!((n.style, n.preset), (2, 2));
    }

    #[test]
    fn early_processing_is_opt_in_and_keeps_ray_reconstruction_first() {
        let mut cli = Overrides::default();
        assert!(cli.set("--nr-stage", "invalid").is_err());
        cli.set("--nr-stage", "before").unwrap();
        let profile = cli.apply(Nvidia::DEFAULT).unwrap().reconstruction;
        assert!(!profile.neural_first());
        cli.set("--dlss-nr", "on").unwrap();
        let before = cli.apply(Nvidia::DEFAULT).unwrap();
        assert!(before.reconstruction.neural_first());
        let encoded = serde_json::to_string(&before).unwrap();
        assert_eq!(serde_json::from_str::<Nvidia>(&encoded).unwrap(), before);
        cli.set("--ray-reconstruction", "auto").unwrap();
        let rr = cli.apply(Nvidia::DEFAULT).unwrap().reconstruction;
        assert!(rr.neural.enabled && rr.denoises());
        assert!(!rr.neural_first());
        assert_eq!(rr.neural.stage, NeuralStage::Before);
        assert_eq!(Neural::DEFAULT.stage, NeuralStage::After);
    }

    #[test]
    fn validate_neural_controls_before_calling_the_driver() {
        for (key, bad) in [
            ("--nr-style", "3"),
            ("--nr-preset", "8"),
            ("--nr-tone", "101"),
            ("--nr-structure", "101"),
            ("--nr-intensity", "101"),
            ("--nr-skin", "101"),
        ] {
            let mut cli = Overrides::default();
            cli.set(key, bad).unwrap();
            assert!(cli.apply(Nvidia::DEFAULT).is_err());
        }
    }
}

impl Default for Neural {
    fn default() -> Self {
        Self::DEFAULT
    }
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub(super) struct Adjust {
    enabled: Option<bool>,
    stage: Option<NeuralStage>,
    style: Option<u8>,
    preset: Option<u8>,
    intensity: Option<u8>,
    tone: Option<u8>,
    structure: Option<u8>,
    skin: Option<u8>,
    auto_mask: Option<bool>,
    mask: Option<Mask>,
    layers: layers::Adjust,
}

impl Adjust {
    pub fn set(&mut self, flag: &str, value: &str) -> Result<()> {
        match flag {
            "--dlss-nr" => self.enabled = Some(super::toggle(flag, value)?),
            "--nr-stage" => self.stage = Some(super::choice(flag, value)?),
            "--nr-style" => self.style = Some(value.parse()?),
            "--nr-preset" => {
                self.preset = Some(match value {
                    "auto" => 0,
                    "a" | "b" | "c" | "d" | "e" | "f" | "g" => value.as_bytes()[0] - b'a' + 1,
                    _ => value.parse()?,
                })
            }
            "--nr-intensity" => self.intensity = Some(value.parse()?),
            "--nr-tone" => self.tone = Some(value.parse()?),
            "--nr-structure" => self.structure = Some(value.parse()?),
            "--nr-skin" => self.skin = Some(value.parse()?),
            "--nr-auto-mask" => self.auto_mask = Some(super::toggle(flag, value)?),
            "--nr-mask" => self.mask = Some(super::choice(flag, value)?),
            _ => return self.layers.set(flag, value),
        }
        Ok(())
    }
    pub fn apply(self, n: &mut Neural) -> Result<()> {
        n.enabled = self.enabled.unwrap_or(n.enabled);
        n.stage = self.stage.unwrap_or(n.stage);
        n.style = self.style.unwrap_or(n.style);
        n.preset = self.preset.unwrap_or(n.preset);
        n.intensity = self.intensity.unwrap_or(n.intensity);
        n.tone = self.tone.unwrap_or(n.tone);
        n.structure = self.structure.unwrap_or(n.structure);
        n.skin = self.skin.unwrap_or(n.skin);
        n.auto_mask = self.auto_mask.unwrap_or(n.auto_mask);
        n.mask = self.mask.unwrap_or(n.mask);
        self.layers.apply(&mut n.layers);
        n.validate()
    }
}
