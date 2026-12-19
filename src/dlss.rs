//! Optional NVIDIA Ray Reconstruction for the live path. The raw reference
//! integrator and image analysis still run at their requested film size.
use crate::{
    gpu::{Gpu, Queue},
    scene::Camera,
};
use anyhow::{Result, bail};
use ash::vk;
use glam::Vec4;
use std::rc::Rc;

#[cfg(ngx)]
mod driver;
#[cfg(ngx)]
pub use driver::extensions;

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub enum Mode {
    #[default]
    Off,
    Auto,
    Dlaa,
    Quality,
    Balanced,
    Performance,
}
impl Mode {
    pub fn parse(s: &str) -> Result<Self> {
        Ok(match s {
            "off" => Self::Off,
            "auto" => Self::Auto,
            "dlaa" => Self::Dlaa,
            "quality" => Self::Quality,
            "balanced" => Self::Balanced,
            "performance" => Self::Performance,
            _ => bail!("--dlss expects auto, off, dlaa, quality, balanced or performance"),
        })
    }
    pub fn label(self) -> &'static str {
        match self {
            Self::Off => "Native",
            Self::Auto | Self::Quality => "DLSS RR Quality",
            Self::Dlaa => "DLSS RR DLAA",
            Self::Balanced => "DLSS RR Balanced",
            Self::Performance => "DLSS RR Performance",
        }
    }
    fn resolution(self, output: [u32; 2]) -> [u32; 2] {
        let scale = match self {
            Self::Off | Self::Dlaa => 1.,
            Self::Auto | Self::Quality => 2. / 3.,
            Self::Balanced => 0.58,
            Self::Performance => 0.5,
        };
        output.map(|n| ((n as f32 * scale).round() as u32).max(1))
    }
}

pub struct Evaluation {
    pub set: vk::DescriptorSet,
    pub camera: Camera,
    pub jitter: Vec4,
    pub reset: bool,
    pub milliseconds: f32,
}

pub struct Dlss {
    pub input: [u32; 2],
    pub mode: Mode,
    #[cfg(ngx)]
    driver: driver::Driver,
}

impl Dlss {
    pub fn create(
        g: &Rc<Gpu>,
        q: &mut Queue,
        layout: vk::DescriptorSetLayout,
        mode: Mode,
        output: [u32; 2],
    ) -> Result<Option<Self>> {
        if mode == Mode::Off {
            return Ok(None);
        }
        let input = mode.resolution(output);
        #[cfg(ngx)]
        let initialize =
            driver::Driver::new(g, q, layout, mode, input, output).map(|driver| Self {
                driver,
                input,
                mode,
            });
        #[cfg(not(ngx))]
        let initialize: Result<Self> = {
            let _ = (g, q, layout, input);
            Err(anyhow::anyhow!("binary built without the NVIDIA NGX SDK"))
        };
        match initialize {
            Ok(dlss) => {
                println!(
                    "{}    {} x {} -> {} x {}",
                    mode.label(),
                    input[0],
                    input[1],
                    output[0],
                    output[1]
                );
                Ok(Some(dlss))
            }
            Err(e) if mode == Mode::Auto => {
                eprintln!("DLSS unavailable ({e:#}). Using native reconstruction.");
                Ok(None)
            }
            Err(e) => Err(e),
        }
    }
    pub fn evaluate(&self, q: &Queue, frame: Evaluation) -> Result<()> {
        #[cfg(ngx)]
        return self.driver.evaluate(q, frame);
        #[cfg(not(ngx))]
        {
            let Evaluation {
                camera,
                set,
                jitter,
                reset,
                milliseconds,
            } = frame;
            let _ = (q, camera, set, jitter, reset, milliseconds);
            bail!("no NGX in this build")
        }
    }
    pub fn display(&self, q: &Queue, set: vk::DescriptorSet) {
        #[cfg(ngx)]
        self.driver.display(q, set);
        #[cfg(not(ngx))]
        let _ = (q, set);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn quality_is_two_thirds_on_each_axis() {
        assert_eq!(Mode::Quality.resolution([1920, 1080]), [1280, 720]);
        assert_eq!(Mode::Dlaa.resolution([2560, 1440]), [2560, 1440]);
        assert_eq!(Mode::Auto.resolution([1600, 900]), [1067, 600]);
        assert!(Mode::parse("5").is_err());
    }
}
