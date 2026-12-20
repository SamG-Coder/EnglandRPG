//! Playable upscalers. A raw reference film is never a menu option.
use crate::dlss::Mode;
use anyhow::{Result, bail};
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub(crate) enum Upscaler {
    #[default]
    Dlss,
}

impl Upscaler {
    pub const AVAILABLE: [Self; 1] = [Self::Dlss];

    pub fn mode(self, profile: crate::nvidia::Reconstruction) -> Mode {
        match self {
            Self::Dlss => Mode::Dlss(profile),
        }
    }

    pub fn parse(name: &str) -> Result<Self> {
        use serde::de::{IntoDeserializer, value::Error};
        let result: Result<Self, Error> = Self::deserialize(name.into_deserializer());
        match result {
            Ok(method) if Self::AVAILABLE.contains(&method) => Ok(method),
            _ => bail!("unsupported upscaler '{name}'. Use --upscaler dlss"),
        }
    }
}
