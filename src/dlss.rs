//! NVIDIA Super Resolution and Ray Reconstruction for displayed frames.
//! reference integrator and numerical exports retain raw film coordinates.
use crate::gpu::{Gpu, Queue};
use crate::nvidia::{Reconstruction, ScaleMode};
use anyhow::Result;
#[cfg(not(ngx))]
use anyhow::bail;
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
    Reference,
    Dlss(Reconstruction),
}

impl Mode {
    pub const QUALITY: Self = Self::Dlss(Reconstruction::DEFAULT);

    pub fn label(self) -> &'static str {
        match self {
            Self::Reference => "Offline reference",
            Self::Dlss(r) => match r.quality {
                ScaleMode::Dlaa => "NVIDIA DLAA",
                ScaleMode::Quality => "DLSS 4.5 Quality",
                ScaleMode::Balanced => "DLSS 4.5 Balanced",
                ScaleMode::Performance => "DLSS 4.5 Performance",
                ScaleMode::UltraPerformance => "DLSS 4.5 Ultra Performance",
            },
        }
    }

    pub fn mask(self) -> crate::nvidia::Mask {
        match self {
            Self::Dlss(r) if r.neural.enabled => r.neural.mask,
            _ => crate::nvidia::Mask::Full,
        }
    }

    pub fn denoises(self) -> bool {
        matches!(self, Self::Dlss(r) if r.denoises())
    }

    pub(crate) fn resolution(self, output: [u32; 2]) -> [u32; 2] {
        match self {
            Self::Reference => output,
            Self::Dlss(r) => r.quality.resolution(output),
        }
    }
}

pub struct Evaluation {
    pub set: vk::DescriptorSet,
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
        map_bias: u32,
    ) -> Result<Option<Self>> {
        let Mode::Dlss(profile) = mode else {
            return Ok(None);
        };
        let input = mode.resolution(output);
        #[cfg(ngx)]
        let initialize =
            driver::Driver::new(g, q, layout, input, output, map_bias, profile).map(|driver| {
                Self {
                    driver,
                    input,
                    mode,
                }
            });
        #[cfg(not(ngx))]
        let initialize: Result<Self> = {
            let _ = (g, q, layout, input, map_bias);
            Err(anyhow::anyhow!(
                "DLSS is required for gameplay. Rebuild with the NVIDIA NGX SDK."
            ))
        };
        let dlss = initialize?;
        println!(
            "{}    {} x {} -> {} x {}    NGX {}",
            mode.label(),
            input[0],
            input[1],
            output[0],
            output[1],
            if profile.denoises() {
                format!("Ray Reconstruction, preset {:?} requested", profile.ray)
            } else {
                format!("Super Resolution, preset {:?} requested", profile.model)
            }
        );
        if profile.neural.enabled {
            println!("Neural Rendering   {:?}", profile.neural);
        }
        Ok(Some(dlss))
    }
    pub(crate) fn ray_available(&self) -> bool {
        #[cfg(ngx)]
        return self.driver.ray_available;
        #[cfg(not(ngx))]
        false
    }

    pub fn evaluate(&self, q: &Queue, frame: Evaluation) -> Result<()> {
        #[cfg(ngx)]
        return self.driver.evaluate(q, frame);
        #[cfg(not(ngx))]
        {
            let Evaluation {
                set,
                jitter,
                reset,
                milliseconds,
            } = frame;
            let _ = (q, set, jitter, reset, milliseconds);
            bail!("no NGX in this build")
        }
    }
    /// Input HDR, depth, motion and output HDR, in shader binding order.
    pub(crate) fn diagnostic_images(&self) -> Result<[vk::Image; 4]> {
        #[cfg(ngx)]
        return Ok(self.driver.diagnostic_images());
        #[cfg(not(ngx))]
        bail!("no NGX in this build")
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
        assert_eq!(Mode::QUALITY.resolution([1920, 1080]), [1280, 720]);
        assert_eq!(Mode::QUALITY.resolution([2560, 1440]), [1707, 960]);
        assert_eq!(Mode::QUALITY.resolution([1600, 900]), [1067, 600]);
        assert_eq!(ScaleMode::Dlaa.resolution([2560, 1440]), [2560, 1440]);
        assert_eq!(ScaleMode::Balanced.resolution([2560, 1440]), [1485, 835]);
        assert_eq!(ScaleMode::Performance.resolution([2560, 1440]), [1280, 720]);
        assert_eq!(
            ScaleMode::UltraPerformance.resolution([2560, 1440]),
            [853, 480]
        );
    }
}
